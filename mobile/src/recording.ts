// Réglages d'enregistrement de la voix, partagés par l'écran principal et la création du compte.
import { RecordingPresets, type RecordingOptions } from 'expo-audio';

// Mono et 64 kb/s : largement suffisant pour la voix, fichier deux fois plus léger.
// Metering : niveau sonore pendant l'enregistrement, pour ne jamais envoyer un silence à Whisper.
export const RECORDING: RecordingOptions = {
  ...RecordingPresets.HIGH_QUALITY, numberOfChannels: 1, bitRate: 64000, isMeteringEnabled: true,
};
