// Tour de la salle : la personne tourne sur elle-même, on prend une photo tous les 45°.
// La fin du tour est détectée par un capteur (sens de rotation sans importance),
// ou par un tap, ou au bout de SCAN_MAX_MS.
// Capteur utilisé, dans l'ordre : gyroscope ; sinon boussole (magnétomètre + accéléromètre),
// présente sur presque tous les téléphones ; sinon une photo toutes les 2,5 s.
import { Accelerometer, Gyroscope, Magnetometer } from 'expo-sensors';
import * as Haptics from 'expo-haptics';
import { getFrame, type Frame } from './frame';

const STEP_DEG = 45; // une photo tous les 45° -> 8 vues pour un tour complet
const FULL_TURN_DEG = 330; // un peu moins de 360 : personne ne tourne exactement d'un tour
const SCAN_MAX_MS = 25000;
const NO_SENSOR_INTERVAL_MS = 2500; // sans capteur : 10 photos en 25 s
const MAX_FRAMES = 10; // limite du serveur (/api/guide/scan)
// Photos légères : elles partent toutes d'un coup à la fin (le serveur les réduit à 1024 px de toute façon).
const SCAN_QUALITY = 0.2;
const SENSOR_INTERVAL_MS = 50;

const RAD_TO_DEG = 180 / Math.PI;
type Vec = { x: number; y: number; z: number };
type Sensor = 'gyroscope' | 'compass' | 'none';

const cross = (a: Vec, b: Vec): Vec => ({
  x: a.y * b.z - a.z * b.y,
  y: a.z * b.x - a.x * b.z,
  z: a.x * b.y - a.y * b.x,
});
const norm = (a: Vec) => Math.hypot(a.x, a.y, a.z);

// Mesure la rotation totale (en degrés, toujours positive) pendant le tour.
async function startRotationMeter(): Promise<{ sensor: Sensor; turned: () => number; stop: () => void }> {
  if (await Gyroscope.isAvailableAsync()) {
    // Téléphone tenu debout : tourner sur soi fait tourner autour de l'axe y (et z s'il est incliné).
    // Intégration signée (les tremblements s'annulent), puis norme.
    let turnY = 0;
    let turnZ = 0;
    let last: number | null = null;
    Gyroscope.setUpdateInterval(SENSOR_INTERVAL_MS);
    const sub = Gyroscope.addListener(({ y, z, timestamp }) => {
      if (last !== null) {
        turnY += y * (timestamp - last) * RAD_TO_DEG;
        turnZ += z * (timestamp - last) * RAD_TO_DEG;
      }
      last = timestamp;
    });
    return { sensor: 'gyroscope', turned: () => Math.hypot(turnY, turnZ), stop: () => sub.remove() };
  }

  if ((await Magnetometer.isAvailableAsync()) && (await Accelerometer.isAvailableAsync())) {
    // Boussole compensée de l'inclinaison : direction visée par la caméra (axe -z du téléphone)
    // projetée sur le plan horizontal. On additionne les variations de cap (déroulées).
    let gravity: Vec | null = null;
    let field: Vec | null = null;
    let lastHeading: number | null = null;
    let total = 0;
    const smooth = (prev: Vec | null, v: Vec): Vec =>
      prev ? { x: prev.x * 0.8 + v.x * 0.2, y: prev.y * 0.8 + v.y * 0.2, z: prev.z * 0.8 + v.z * 0.2 } : v;
    const update = () => {
      if (!gravity || !field) return;
      const east = cross(field, gravity);
      const north = cross(gravity, east);
      if (norm(east) < 1e-6 || norm(north) < 1e-6) return;
      const heading = Math.atan2(-east.z / norm(east), -north.z / norm(north)) * RAD_TO_DEG;
      if (lastHeading !== null) {
        let delta = heading - lastHeading;
        if (delta > 180) delta -= 360;
        if (delta < -180) delta += 360;
        total += delta;
      }
      lastHeading = heading;
    };
    Accelerometer.setUpdateInterval(SENSOR_INTERVAL_MS);
    Magnetometer.setUpdateInterval(SENSOR_INTERVAL_MS);
    const subA = Accelerometer.addListener((v) => {
      gravity = smooth(gravity, v);
    });
    const subM = Magnetometer.addListener((v) => {
      field = smooth(field, v);
      update();
    });
    return {
      sensor: 'compass',
      turned: () => Math.abs(total),
      stop: () => {
        subA.remove();
        subM.remove();
      },
    };
  }

  return { sensor: 'none', turned: () => 0, stop: () => {} };
}

export async function runScan(stopped: () => boolean): Promise<Frame[]> {
  const frames: Frame[] = [];
  const meter = await startRotationMeter();
  const useAngle = meter.sensor !== 'none';
  const started = Date.now();
  let nextCapture = 0; // prochain angle (ou instant sans capteur) où prendre une photo
  try {
    while (!stopped() && Date.now() - started < SCAN_MAX_MS && frames.length < MAX_FRAMES) {
      const progress = useAngle ? meter.turned() : Date.now() - started;
      if (useAngle && progress >= FULL_TURN_DEG) break;
      if (progress >= nextCapture) {
        frames.push(await getFrame(SCAN_QUALITY));
        Haptics.selectionAsync();
        nextCapture += useAngle ? STEP_DEG : NO_SENSOR_INTERVAL_MS;
      } else {
        await new Promise((resolve) => setTimeout(resolve, 50));
      }
    }
  } finally {
    meter.stop();
  }
  // Visible dans le terminal de `npx expo start`, pour vérifier le capteur.
  console.log(
    `[scan] ${frames.length} photos, rotation mesurée ${Math.round(meter.turned())}°, capteur=${meter.sensor}, ` +
      `durée ${Math.round((Date.now() - started) / 1000)} s`,
  );
  return frames;
}
