// Écran unique de Basira : toute la surface est un bouton.
// Appui long = on écoute ; relâcher = photo, envoi au backend, réponse lue à voix haute.
// Appui court = couper la voix.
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

import { ApiError, askAssistant, backendReachable } from './src/api';
import { MAX_FRAME_RETRIES } from './src/config';
import { getFrame, setPhoneCamera } from './src/frame';
import { message, say, stopSpeaking } from './src/speech';

// Mono et 64 kb/s : largement suffisant pour la voix, fichier deux fois plus léger.
const RECORDING: RecordingOptions = { ...RecordingPresets.HIGH_QUALITY, numberOfChannels: 1, bitRate: 64000 };

type Phase = 'idle' | 'listening' | 'thinking';

export default function App() {
  const [cameraPermission, requestCameraPermission] = useCameraPermissions();
  const recorder = useAudioRecorder(RECORDING);
  const [phase, setPhaseState] = useState<Phase>('idle');
  const [lastAnswer, setLastAnswer] = useState('');
  // Les gestes arrivent plus vite que les re-rendus : la phase réelle vit dans une ref.
  const phaseRef = useRef<Phase>('idle');
  const recordingStart = useRef<Promise<boolean> | null>(null);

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
    if (phaseRef.current !== 'idle') return false;
    setPhase('listening');
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
    try {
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
    const started = recordingStart.current;
    recordingStart.current = null;
    // Relâché avant la fin du démarrage : on attend qu'il soit prêt avant d'arrêter.
    if (!started || !(await started)) return;

    setPhase('thinking');
    try {
      const [, firstFrame] = await Promise.all([recorder.stop(), getFrame()]);
      const audioUri = recorder.uri;
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });
      Haptics.selectionAsync();
      say(message('looking'));

      let frame = firstFrame;
      for (let attempt = 0; ; attempt++) {
        const answer = await askAssistant(frame, audioUri);
        // Photo floue ou sombre : on lit le conseil de cadrage, on reprend une photo
        // et on renvoie la même question.
        if (!answer.frame_ok && attempt < MAX_FRAME_RETRIES) {
          await say(answer.spoken_response, answer.language);
          frame = await getFrame();
          continue;
        }
        setLastAnswer(answer.display_text ?? answer.spoken_response);
        say(answer.spoken_response, answer.language);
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
  }

  const statusText = { idle: '', listening: '🎙', thinking: '…' }[phase];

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
        onPress={() => stopSpeaking()}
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
