// Son d'attente : un « tic » doux joué localement dès que l'utilisateur relâche l'écran,
// répété chaque seconde tant que la réponse n'a pas commencé. Jamais d'attente dans le silence.
// Il s'arrête tout seul dès que la voix commence (voir say() dans speech.ts).
import { createAudioPlayer } from 'expo-audio';

// Chargé une seule fois au démarrage : au relâchement, il n'y a plus qu'à appuyer sur « play ».
const player = createAudioPlayer(require('../assets/sounds/wait.wav'), { updateInterval: 50 });
player.loop = true;

let active = false;
let measure: { remove: () => void } | null = null;

// Lance le son. onSound(ms) reçoit le délai entre l'appel et le moment où le lecteur joue vraiment.
export function startWaiting(onSound?: (ms: number) => void): void {
  if (active) return;
  active = true;
  const t0 = Date.now();
  if (onSound) {
    measure = player.addListener('playbackStatusUpdate', (status) => {
      if (!status.playing) return;
      stopMeasure();
      onSound(Date.now() - t0);
    });
  }
  player.seekTo(0);
  player.play();
}

export function stopWaiting(): void {
  stopMeasure();
  if (!active) return;
  active = false;
  player.pause();
}

function stopMeasure() {
  measure?.remove();
  measure = null;
}
