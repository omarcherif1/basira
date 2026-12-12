// Source des images : TOUTE l'appli passe par getFrame(), jamais directement par la caméra.
// P0 : caméra du téléphone uniquement. P1 : les lunettes se brancheront ici (avec bascule
// sur le téléphone si aucune image n'arrive pendant 3 s), sans rien changer ailleurs.
import type { CameraView } from 'expo-camera';

export type CameraSource = 'phone' | 'glasses';

export type Frame = {
  uri: string; // fichier JPEG local, envoyé tel quel au backend
  source: CameraSource;
};

let phoneCamera: CameraView | null = null;

// Appelé par le <CameraView ref={setPhoneCamera} /> de l'écran principal.
export function setPhoneCamera(camera: CameraView | null) {
  phoneCamera = camera;
}

// quality : 0.5 pour une question (lecture de texte possible), plus bas pour la boucle de guidage.
export async function getFrame(quality = 0.5): Promise<Frame> {
  if (!phoneCamera) throw new Error('camera-not-ready');
  const photo = await phoneCamera.takePictureAsync({ quality, shutterSound: false });
  return { uri: photo.uri, source: 'phone' };
}
