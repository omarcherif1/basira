// Au lancement : création du compte (une seule fois), puis connexion (empreinte) à chaque ouverture,
// puis l'écran de l'assistant. La connexion ne bloque jamais l'assistant (« Plus tard »).
//
// Écran de l'assistant : toute la surface est un bouton.
// Appui long = on écoute ; relâcher = photo, envoi au backend, réponse lue à voix haute.
// Appui court = couper la voix (ou arrêter le guidage).
// Si la demande nécessite d'aller vers quelque chose (« je veux sortir »), on enchaîne sur le
// guidage temps réel : une image par seconde, la voix seulement quand c'est utile.
import { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { requestRecordingPermissionsAsync, setAudioModeAsync, useAudioRecorder } from 'expo-audio';
import * as Haptics from 'expo-haptics';

import {
  ApiError, askAssistantStream, backendReachable, getProfile, guideScan, guideTick, newRequestId, sendFrame,
  type Guide,
} from './src/api';
import {
  GUIDE_MAX_MS, GUIDE_REPEAT_MS, Language, MAX_FRAME_RETRIES, MIN_SPEECH_MS, SILENCE_DB,
} from './src/config';
import { type Account, connectAccount, loadAccount } from './src/account';
import AssistantHud from './src/AssistantHud';
import { getFrame, setPhoneCamera, type Frame } from './src/frame';
import Login from './src/Login';
import Onboarding from './src/Onboarding';
import { preferredLanguage, setPrefs } from './src/prefs';
import { RECORDING } from './src/recording';
import { fileKb, perfLog } from './src/perf';
import { runScan } from './src/scan';
import { isSpeaking, message, say, sayNext, stopSpeaking } from './src/speech';
import { startWaiting, stopWaiting } from './src/waiting';

type Phase = 'idle' | 'listening' | 'thinking' | 'scanning' | 'guiding';

// Photo prise à l'appui. state : pending = capture ou envoi en cours, sent = sur le serveur, failed = à reprendre.
type EarlyPhoto = { requestId: string; frame: Frame | null; state: 'pending' | 'sent' | 'failed'; uploadMs: number };

type Stage = 'loading' | 'onboarding' | 'login' | 'assistant';

export default function App() {
  const [stage, setStage] = useState<Stage>('loading');
  const [account, setAccount] = useState<Account | null>(null);
  const [unlocked, setUnlocked] = useState(false); // prénom affiché seulement après connexion
  // Connexion au compte du serveur (jeton, base SQLite) : l'accueil attend qu'elle soit finie.
  const [connection, setConnection] = useState<Promise<void>>(Promise.resolve());

  // Connexion réussie (ou compte sans protection) : préférences, jeton, puis l'assistant.
  function unlock(acc: Account) {
    setPrefs(acc);
    setUnlocked(true);
    setConnection(connectAccount(acc).then(setAccount));
    setStage('assistant');
  }

  useEffect(() => {
    loadAccount().then((saved) => {
      setAccount(saved);
      // Pas de compte : création. Compte sans protection (téléphone sans code) : directement l'assistant.
      if (!saved) setStage('onboarding');
      else if (saved.protection === 'none') unlock(saved);
      else setStage('login');
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (stage === 'loading') return <View style={styles.screen} />;
  if (stage === 'onboarding') {
    return (
      <>
        <Onboarding
          onDone={(created) => {
            setAccount(created);
            unlock(created);
          }}
          onHaveAccount={() => setStage('login')}
        />
        <StatusBar style="light" />
      </>
    );
  }
  if (stage === 'login') {
    return (
      <>
        <Login
          account={account}
          onSuccess={() => {
            if (account) unlock(account); // préférences et jeton déverrouillés
            else {
              setUnlocked(true);
              setStage('assistant');
            }
          }}
          // Sans connexion : l'assistant marche quand même, avec les réglages par défaut.
          onSkip={() => setStage('assistant')}
        />
        <StatusBar style="light" />
      </>
    );
  }
  return <Assistant name={unlocked ? account?.name : undefined} connection={connection} />;
}

function Assistant({ name, connection }: { name?: string; connection: Promise<void> }) {
  const [cameraPermission, requestCameraPermission] = useCameraPermissions();
  const recorder = useAudioRecorder(RECORDING);
  const [phase, setPhaseState] = useState<Phase>('idle');
  const [lastAnswer, setLastAnswer] = useState('');
  // Les gestes arrivent plus vite que les re-rendus : la phase réelle vit dans une ref.
  const phaseRef = useRef<Phase>('idle');
  const recordingStart = useRef<Promise<boolean> | null>(null);
  const guiding = useRef(false); // passe à false pour arrêter la boucle de guidage
  const scanning = useRef(false); // passe à false pour finir le tour de la salle (tap)
  const scanStartedAt = useRef(0);
  const answering = useRef<AbortController | null>(null); // réponse en cours (flux), à couper si besoin
  const earlyPhoto = useRef<EarlyPhoto | null>(null); // photo de la question en cours, partie dès l'appui
  const voice = useRef({ startedAt: 0, peakDb: -160, metered: false }); // enregistrement en cours
  const meterTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  function setPhase(next: Phase) {
    phaseRef.current = next;
    setPhaseState(next);
  }

  // Au démarrage : permissions, puis vérification que le backend répond.
  useEffect(() => {
    (async () => {
      const camera = await requestCameraPermission();
      const mic = await requestRecordingPermissionsAsync();
      if (!camera.granted || !mic.granted) {
        say(message('permissions'));
        return;
      }
      if (!(await backendReachable())) {
        say(message('network'));
        return;
      }
      // Compte connecté : « عسلامة أمين، أنا بصيرة. آخر مرة كنت في قاعة درس، البارح. », puis la consigne.
      await connection;
      const welcome = await getProfile().then((p) => p.welcome).catch(() => null);
      if (welcome) {
        say(welcome);
        sayNext(message('howTo'), preferredLanguage());
      } else say(message('ready'));
    })();
  }, []);

  async function startListening(): Promise<boolean> {
    // Une nouvelle question interrompt le guidage ou la réponse en cours.
    if (phaseRef.current === 'guiding') guiding.current = false;
    else if (answering.current) answering.current.abort();
    else if (phaseRef.current !== 'idle') return false;
    setPhase('listening');
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    sendPhotoEarly();
    try {
      await interruptAnswer();
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      startVoiceMeter();
      return true;
    } catch {
      setPhase('idle');
      say(message('permissions'));
      return false;
    }
  }

  // Dès l'appui, pendant que la personne parle : photo, puis envoi au serveur qui la prépare.
  // Au relâchement, il ne restera que l'audio à envoyer.
  function sendPhotoEarly() {
    const pressedAt = Date.now();
    const photo: EarlyPhoto = { requestId: newRequestId(), frame: null, state: 'pending', uploadMs: -1 };
    earlyPhoto.current = photo;
    getFrame()
      .then((frame) => {
        photo.frame = frame;
        return sendFrame(frame, photo.requestId);
      })
      .then(
        () => {
          photo.state = 'sent';
          photo.uploadMs = Date.now() - pressedAt;
        },
        () => {
          photo.state = 'failed';
        },
      );
  }

  // Pendant l'enregistrement : durée et niveau sonore maximal (dB, 0 = maximum).
  function startVoiceMeter() {
    const stats = { startedAt: Date.now(), peakDb: -160, metered: false };
    voice.current = stats;
    meterTimer.current = setInterval(() => {
      const level = recorder.getStatus().metering;
      if (level === undefined) return;
      stats.metered = true;
      stats.peakDb = Math.max(stats.peakDb, level);
    }, 100);
  }

  function stopVoiceMeter() {
    if (meterTimer.current) clearInterval(meterTimer.current);
    meterTimer.current = null;
  }

  async function finishListening() {
    const released = Date.now();
    stopVoiceMeter();
    const started = recordingStart.current;
    recordingStart.current = null;
    // Relâché avant la fin du démarrage : on attend qu'il soit prêt avant d'arrêter.
    if (!started || !(await started)) return;

    // Enregistrement trop court ou silencieux : on n'envoie rien, on demande de répéter.
    const speechMs = released - voice.current.startedAt;
    const peakDb = Math.round(voice.current.peakDb);
    const tooShort = speechMs < MIN_SPEECH_MS;
    const silent = voice.current.metered && peakDb < SILENCE_DB;

    setPhase('thinking');
    Haptics.selectionAsync();
    let guide: Guide | null = null;
    let guideLanguage: Language = 'derja';
    let guideQuestion = '';
    let stopMs = -1;
    let firstSoundMs = -1;
    let abort: AbortController | null = null;
    try {
      // Le son d'attente part dès que le micro est coupé (pour ne pas l'enregistrer).
      const stopped = recorder.stop().then(() => {
        stopMs = Date.now() - released;
        if (tooShort || silent) return;
        startWaiting(() => {
          firstSoundMs = Date.now() - released;
        });
      });
      await stopped;
      const audioUri = recorder.uri;
      if (tooShort || silent) {
        await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });
        perfLog('ask', { skipped: tooShort ? 'too_short' : 'silent', speech_ms: speechMs, peak_db: peakDb });
        say(message('notHeard'));
        return;
      }
      // La photo est partie dès l'appui (si elle est encore en route, le serveur l'attend).
      // Seulement si sa capture ou son envoi a échoué, on en prend une maintenant.
      const early = earlyPhoto.current;
      earlyPhoto.current = null;
      const photoState = early?.state ?? 'none';
      let photo: Frame | string = early && early.state !== 'failed' ? early.requestId : await getFrame();
      const captureMs = Date.now() - released;
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });
      // À partir d'ici, un nouvel appui long ou un tap coupe la réponse (voir interruptAnswer).
      const ctrl = new AbortController();
      abort = ctrl;
      answering.current = ctrl;

      for (let attempt = 0; ; attempt++) {
        const sent = Date.now();
        const imageUri = typeof photo === 'string' ? early?.frame?.uri : photo.uri;
        const perf: Record<string, string | number | boolean> = {
          capture_ms: captureMs, img_kb: imageUri ? fileKb(imageUri) : -1, audio_kb: fileKb(audioUri), attempt,
          recorder_stop_ms: stopMs, first_sound_ms: firstSoundMs, stream: true, speech_ms: speechMs, peak_db: peakDb,
          // sent = photo déjà sur le serveur au relâchement ; pending = encore en route ; failed/none = prise au relâchement
          photo_state: attempt === 0 ? photoState : 'retry',
        };
        // Une ligne [perf] quand on a les deux : le début de la voix et la réponse complète.
        let missing = 2;
        const logWhenComplete = () => --missing === 0 && perfLog('ask', perf);
        const onFirstAudio = () => {
          perf.first_audio_ms = Date.now() - released;
          logWhenComplete();
        };

        // Chaque phrase est lue dès qu'elle arrive ; les suivantes se mettent à la file.
        let sentences = 0;
        let speech: Promise<void> = Promise.resolve();
        const answer = await askAssistantStream(photo, audioUri, (text, language) => {
          if (ctrl.signal.aborted) return; // réponse coupée : plus rien ne doit être lu
          const first = sentences++ === 0;
          if (first) perf.first_sentence_ms = Date.now() - released;
          speech = sayNext(text, language, first ? onFirstAudio : undefined);
        }, ctrl.signal);
        const requestMs = Date.now() - sent;
        Object.assign(perf, {
          request_ms: requestMs, server_ms: answer.latency_ms, network_ms: requestMs - answer.latency_ms,
          frame_ok: answer.frame_ok, sentences, photo_upload_ms: early?.uploadMs ?? -1,
        });
        logWhenComplete();
        // Pas de phrase en flux (image floue, audio non compris…) : on lit la réponse complète.
        if (sentences === 0) speech = say(answer.spoken_response, answer.language, onFirstAudio);

        // Photo floue ou sombre : on lit le conseil de cadrage, on reprend une photo
        // et on renvoie la même question.
        if (!answer.frame_ok && attempt < MAX_FRAME_RETRIES) {
          await speech;
          if (ctrl.signal.aborted) return;
          startWaiting();
          photo = await getFrame();
          continue;
        }
        setLastAnswer(answer.display_text ?? answer.spoken_response);
        if (answer.guide) {
          // On laisse finir la phrase (« je te guide, tourne lentement ») avant de commencer.
          await speech;
          guide = answer.guide;
          guideLanguage = answer.language;
          guideQuestion = answer.transcript ?? '';
        }
        break;
      }
    } catch (e) {
      if (abort?.signal.aborted) return; // coupé volontairement : pas de message d'erreur
      if (e instanceof ApiError) {
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
        say(message(e.kind));
      } else {
        say(message('camera'));
      }
    } finally {
      if (answering.current === abort) answering.current = null;
      // Coupé par un nouvel appui : la phase (« listening ») appartient déjà à la nouvelle question.
      if (phaseRef.current === 'thinking') setPhase('idle');
    }
    if (guide && !abort?.signal.aborted) exploreThenGuide(guide, guideQuestion, guideLanguage);
  }

  // Coupe la réponse en cours : la voix, les phrases encore à venir du serveur et le son d'attente.
  // À appeler aussi pour toute alerte prioritaire (elle passe avant la réponse).
  function interruptAnswer() {
    answering.current?.abort();
    answering.current = null;
    stopWaiting();
    return stopSpeaking();
  }

  // D'abord le tour de la salle (Basira se tait et filme), puis le résumé du lieu, puis le guidage.
  async function exploreThenGuide(guide: Guide, question: string, language: Language) {
    scanning.current = true;
    scanStartedAt.current = Date.now();
    setPhase('scanning');
    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success); // « vas-y, tourne »
    try {
      const frames = await runScan(() => !scanning.current);
      scanning.current = false;
      if (frames.length === 0) throw new Error('no-frames');
      setPhase('thinking');
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success); // « c'est fini »
      startWaiting();
      const sent = Date.now();
      const summary = await guideScan(frames, guide, question, language);
      const requestMs = Date.now() - sent;
      perfLog('scan', {
        views: frames.length, request_ms: requestMs, server_ms: summary.latency_ms,
        network_ms: requestMs - summary.latency_ms, img_kb: frames.reduce((s, f) => s + fileKb(f.uri), 0),
      });
      setLastAnswer(summary.display_text ?? summary.spoken_response);
      await say(summary.spoken_response, summary.language);
      setPhase('idle');
      if (summary.guide) runGuidance(summary.guide, summary.language);
    } catch (e) {
      scanning.current = false;
      setPhase('idle');
      say(message(e instanceof ApiError ? e.kind : 'camera'));
    }
  }

  async function runGuidance(guide: Guide, language: Language) {
    guiding.current = true;
    setPhase('guiding');
    const started = Date.now();
    let lastSpoken = '';
    let lastSpokenAt = 0;
    let failures = 0;
    while (guiding.current) {
      if (Date.now() - started > GUIDE_MAX_MS) {
        say(message('guideStop'));
        break;
      }
      try {
        const t0 = Date.now();
        const frame = await getFrame(0.3);
        const t1 = Date.now();
        const tick = await guideTick(frame, guide, language);
        const t2 = Date.now();
        perfLog('tick', {
          capture_ms: t1 - t0, request_ms: t2 - t1, server_ms: tick.latency_ms,
          network_ms: t2 - t1 - tick.latency_ms, camera_to_result_ms: t2 - t0, img_kb: fileKb(frame.uri), event: tick.event,
        });
        if (!guiding.current) break;
        failures = 0;
        if (tick.event === 'arrived') {
          Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
          await say(tick.spoken, language);
          break;
        }
        if (tick.interrupt) Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning);
        const now = Date.now();
        const changed = tick.spoken !== lastSpoken && now - lastSpokenAt > 1500;
        const repeat = now - lastSpokenAt > GUIDE_REPEAT_MS && !(await isSpeaking());
        // Obstacle : on coupe tout de suite. Sinon on parle si l'info change, ou pour rappeler.
        if (tick.interrupt || changed || repeat) {
          say(tick.spoken, language);
          lastSpoken = tick.spoken;
          lastSpokenAt = now;
        }
      } catch (e) {
        if (++failures >= 3) {
          say(message(e instanceof ApiError ? e.kind : 'camera'));
          break;
        }
      }
    }
    guiding.current = false;
    if (phaseRef.current === 'guiding') setPhase('idle');
  }

  function onTap() {
    // Pendant le tour : un tap = « j'ai fini de tourner » (ignoré les 3 premières secondes,
    // le pouce peut toucher l'écran par erreur en commençant à tourner).
    if (phaseRef.current === 'scanning') {
      if (Date.now() - scanStartedAt.current > 3000) scanning.current = false;
    } else if (phaseRef.current === 'guiding') {
      guiding.current = false;
      say(message('guideStop'));
    } else {
      interruptAnswer();
    }
  }

  return (
    <View style={styles.screen}>
      {cameraPermission?.granted && (
        <CameraView ref={setPhoneCamera} style={StyleSheet.absoluteFill} facing="back" animateShutter={false} />
      )}
      <Pressable
        style={styles.surface}
        accessible
        accessibilityRole="button"
        accessibilityLabel={message('label')}
        accessibilityHint={message('hint')}
        delayLongPress={300}
        onLongPress={() => {
          recordingStart.current = startListening();
        }}
        onPressOut={finishListening}
        onPress={onTap}
      >
        <AssistantHud phase={phase} name={name} answer={lastAnswer} />
      </Pressable>
      <StatusBar style="light" />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#000' },
  surface: { flex: 1 },
});
