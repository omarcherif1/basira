// Mesures de performance : une ligne par requête dans le terminal de `npx expo start`.
// Aucun contenu (ni image, ni texte), seulement des durées et des tailles.
import { File } from 'expo-file-system';

export function perfLog(route: string, data: Record<string, number | string | boolean>) {
  console.log(`[perf] ${JSON.stringify({ route, ts: Date.now(), ...data })}`);
}

export function fileKb(uri: string | null): number {
  if (!uri) return 0;
  try {
    return Math.round(new File(uri).size / 1024);
  } catch {
    return -1;
  }
}
