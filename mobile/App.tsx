// Écran unique de Basira : toute la surface est un bouton.
// Appui long = on écoute ; relâcher = photo, envoi au backend, réponse lue à voix haute.
// Appui court = couper la voix (ou arrêter le guidage).
// Si la demande nécessite d'aller vers quelque chose (« je veux sortir »), on enchaîne sur le
// guidage temps réel : une image par seconde, la voix seulement quand c'est utile.
import { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { CameraView, useCameraPermissions } from 'expo-camera';
import {
  RecordingPresets,
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioRecorder,
  type RecordingOptions,
} from 'expo-audio';
import * as Haptics from 'expo-haptics';

import { ApiError, askAssistant, backendReachable, guideScan, guideTick, type Guide } from './src/api';
import { GUIDE_MAX_MS, GUIDE_REPEAT_MS, Language, MAX_FRAME_RETRIES } from './src/config';
import { getFrame, setPhoneCamera } from './src/frame';
import { fileKb, perfLog } from './src/perf';
import { runScan } from './src/scan';
import { isSpeaking, message, say, stopSpeaking } from './src/speech';
import { startWaiting, stopWaiting } from './src/waiting';

// Mono et 64 kb/s : largement suffisant pour la voix, fichier deux fois plus léger.
const RECORDING: RecordingOptions = { ...RecordingPresets.HIGH_QUALITY, numberOfChannels: 1, bitRate: 64000 };

type Phase = 'idle' | 'listening' | 'thinking' | 'scanning' | 'guiding';

export default function App() {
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
      say(message((await backendReachable()) ? 'ready' : 'network'));
    })();
  }, []);

  async function startListening(): Promise<boolean> {
    // Une nouvelle question interrompt le guidage en cours.
    if (phaseRef.current === 'guiding') guiding.current = false;
    else if (phaseRef.current !== 'idle') return false;
    setPhase('listening');
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    try {
      stopWaiting();
      await stopSpeaking();
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      return true;
    } catch {
      setPhase('idle');
      say(message('permissions'));
      return false;
    }
  }

  async function finishListening() {
    const released = Date.now();
    const started = recordingStart.current;
    recordingStart.current = null;
    // Relâché avant la fin du démarrage : on attend qu'il soit prêt avant d'arrêter.
    if (!started || !(await started)) return;

    setPhase('thinking');
    Haptics.selectionAsync();
    let guide: Guide | null = null;
    let guideLanguage: Language = 'derja';
    let guideQuestion = '';
    let stopMs = -1;
    let firstSoundMs = -1;
    try {
      // Le son d'attente part dès que le micro est coupé (pour ne pas l'enregistrer),
      // pendant que la photo se prend en parallèle.
      const stopped = recorder.stop().then(() => {
        stopMs = Date.now() - released;
        startWaiting(() => {
          firstSoundMs = Date.now() - released;
        });
      });
      const [, firstFrame] = await Promise.all([stopped, getFrame()]);
      const audioUri = recorder.uri;
      const captureMs = Date.now() - released;
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });

      let frame = firstFrame;
      for (let attempt = 0; ; attempt++) {
        const sent = Date.now();
        const answer = await askAssistant(frame, audioUri);
        const requestMs = Date.now() - sent;
        const perf = {
          capture_ms: captureMs, request_ms: requestMs, server_ms: answer.latency_ms,
          network_ms: requestMs - answer.latency_ms, img_kb: fileKb(frame.uri), audio_kb: fileKb(audioUri),
          attempt, frame_ok: answer.frame_ok, recorder_stop_ms: stopMs, first_sound_ms: firstSoundMs,
        };
        const logFirstAudio = () => perfLog('ask', { ...perf, first_audio_ms: Date.now() - released });
        // Photo floue ou sombre : on lit le conseil de cadrage, on reprend une photo
        // et on renvoie la même question.
        if (!answer.frame_ok && attempt < MAX_FRAME_RETRIES) {
          await say(answer.spoken_response, answer.language, logFirstAudio);
          startWaiting();
          frame = await getFrame();
          continue;
        }
        setLastAnswer(answer.display_text ?? answer.spoken_response);
        if (answer.guide) {
          // On laisse finir la phrase (« je te guide, tourne lentement ») avant de commencer.
          await say(answer.spoken_response, answer.language, logFirstAudio);
          guide = answer.guide;
          guideLanguage = answer.language;
          guideQuestion = answer.transcript ?? '';
        } else {
          say(answer.spoken_response, answer.language, logFirstAudio);
        }
        break;
      }
    } catch (e) {
      if (e instanceof ApiError) {
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
        say(message(e.kind));
      } else {
        say(message('camera'));
      }
    } finally {
      setPhase('idle');
    }
    if (guide) exploreThenGuide(guide, guideQuestion, guideLanguage);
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
      stopSpeaking();
    }
  }

  const statusText = { idle: '', listening: '🎙', thinking: '…', scanning: '🔄', guiding: '🧭' }[phase];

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
        <Text style={styles.status}>{statusText}</Text>
        {lastAnswer !== '' && <Text style={styles.answer}>{lastAnswer}</Text>}
      </Pressable>
      <StatusBar style="light" />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#000' },
  surface: { flex: 1, justifyContent: 'flex-end', padding: 24 },
  status: { fontSize: 64, color: '#FFD400', textAlign: 'center', marginBottom: 16 },
  // Texte gros et contrasté pour les personnes malvoyantes.
  answer: {
    fontSize: 26,
    lineHeight: 34,
    color: '#FFF',
    backgroundColor: 'rgba(0,0,0,0.75)',
    padding: 16,
    borderRadius: 12,
  },
});
