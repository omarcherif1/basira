// Tour de la salle : la personne tourne sur elle-même, on prend une photo tous les 45°.
// La fin du tour est détectée par le gyroscope (sens de rotation sans importance),
// ou par un tap, ou au bout de SCAN_MAX_MS.
import { Gyroscope } from 'expo-sensors';
import * as Haptics from 'expo-haptics';
import { getFrame, type Frame } from './frame';

const STEP_DEG = 45; // une photo tous les 45° -> 8 vues pour un tour complet
const FULL_TURN_DEG = 330; // un peu moins de 360 : personne ne tourne exactement d'un tour
const SCAN_MAX_MS = 25000;
const NO_GYRO_INTERVAL_MS = 1500; // sans gyroscope : une photo toutes les 1,5 s

const RAD_TO_DEG = 180 / Math.PI;

export async function runScan(stopped: () => boolean): Promise<Frame[]> {
  const frames: Frame[] = [];
  // Téléphone tenu debout : tourner sur soi fait tourner autour de l'axe y (et un peu z s'il est
  // incliné). On intègre les deux avec leur signe, ce qui annule les tremblements, puis on prend
  // la norme : seule l'amplitude du tour compte.
  let turnY = 0;
  let turnZ = 0;
  let lastTimestamp: number | null = null;
  const hasGyro = await Gyroscope.isAvailableAsync();
  Gyroscope.setUpdateInterval(50);
  const subscription = hasGyro
    ? Gyroscope.addListener(({ y, z, timestamp }) => {
        if (lastTimestamp !== null) {
          const dt = timestamp - lastTimestamp;
          turnY += y * dt * RAD_TO_DEG;
          turnZ += z * dt * RAD_TO_DEG;
        }
        lastTimestamp = timestamp;
      })
    : null;
  const turned = () => Math.hypot(turnY, turnZ);

  const started = Date.now();
  let nextCapture = 0; // prochain angle (ou instant sans gyroscope) où prendre une photo
  try {
    while (!stopped() && Date.now() - started < SCAN_MAX_MS) {
      const progress = hasGyro ? turned() : Date.now() - started;
      if (hasGyro && progress >= FULL_TURN_DEG) break;
      if (progress >= nextCapture) {
        frames.push(await getFrame(0.4));
        Haptics.selectionAsync();
        nextCapture += hasGyro ? STEP_DEG : NO_GYRO_INTERVAL_MS;
      } else {
        await new Promise((resolve) => setTimeout(resolve, 50));
      }
    }
  } finally {
    subscription?.remove();
  }
  // Visible dans le terminal de `npx expo start`, pour vérifier le gyroscope.
  console.log(`[scan] ${frames.length} photos, rotation mesurée ${Math.round(turned())}°, gyroscope=${hasGyro}`);
  return frames;
}
