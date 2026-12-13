// Appels au backend (contrat complet dans docs/API.md).
import { BACKEND_URL, Language, REQUEST_TIMEOUT_MS, SCAN_TIMEOUT_MS } from './config';
import { preferredLanguage } from './prefs';
import { File } from 'expo-file-system';
import type { Frame } from './frame';

// Seuls les champs utilisés par l'appli pour l'instant.
export type AskResult = {
  success: boolean;
  language: Language;
  frame_ok: boolean;
  spoken_response: string;
  display_text: string | null;
  latency_ms: number;
  transcript: string | null;
  // Non null : la demande nécessite d'aller vers quelque chose -> guidage temps réel.
  guide: Guide | null;
};

export type Guide = { target: string; name: string };

export type GuideTickResult = {
  event: 'searching' | 'turn' | 'ahead' | 'arrived' | 'obstacle';
  spoken: string;
  interrupt: boolean;
  latency_ms: number;
};

// 'network' : backend injoignable ou trop lent. 'server' : le backend a répondu une erreur.
export class ApiError extends Error {
  constructor(public kind: 'network' | 'server', public status?: number) {
    super(kind);
  }
}

// Fichier local à mettre dans un FormData. Depuis Expo SDK 58, le fetch global est expo/fetch :
// il refuse l'ancien format React Native { uri, name, type } mais accepte un File d'expo-file-system
// (nom et type MIME déduits du fichier).
function localFile(uri: string) {
  return new File(uri) as unknown as Blob;
}

// Jeton du compte (après connexion seulement) : le serveur mémorise alors le dernier lieu.
// Sans jeton, tout marche pareil, sans mémoire.
let authToken: string | null = null;

export function setAuthToken(token: string | null) {
  authToken = token;
}

async function request(path: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const headers = { ...(init.headers as Record<string, string>), ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}) };
  try {
    const res = await fetch(`${BACKEND_URL}${path}`, { ...init, headers, signal: controller.signal });
    if (!res.ok) throw new ApiError('server', res.status);
    return res;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    // Visible dans le terminal de `npx expo start` (aucun contenu, juste l'erreur technique).
    console.warn(`[api] ${path} a échoué :`, String(e));
    throw new ApiError('network');
  } finally {
    clearTimeout(timer);
  }
}

export async function askAssistant(frame: Frame, audioUri: string | null): Promise<AskResult> {
  const form = new FormData();
  form.append('image', localFile(frame.uri));
  if (audioUri) form.append('audio', localFile(audioUri));
  form.append('language', preferredLanguage());
  form.append('camera_source', frame.source);
  // Pas d'en-tête Content-Type : fetch le calcule lui-même (avec la frontière multipart).
  const res = await request('/api/assistant/ask', { method: 'POST', body: form }, REQUEST_TIMEOUT_MS);
  return res.json();
}

// Identifiant qui relie la photo (envoyée dès l'appui) à l'audio (envoyé au relâchement).
export function newRequestId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

// Une session par lancement de l'appli : le serveur garde les 3 derniers échanges pour comprendre
// « zid » (plus de détails), « 3awed » (répète) et « w ba3d ? » (et après ?).
const SESSION_ID = newRequestId();

// Photo envoyée pendant que la personne parle : le serveur la prépare en attendant l'audio.
export async function sendFrame(frame: Frame, requestId: string): Promise<void> {
  const form = new FormData();
  form.append('image', localFile(frame.uri));
  form.append('request_id', requestId);
  form.append('camera_source', frame.source);
  await request('/api/assistant/frame', { method: 'POST', body: form }, REQUEST_TIMEOUT_MS);
}

// Même question que askAssistant, mais la réponse arrive phrase par phrase (/api/assistant/ask/stream) :
// onSentence est appelé dès qu'une phrase est prête, la promesse rend la réponse complète à la fin.
// photo : la photo elle-même, ou le request_id d'une photo déjà partie avec sendFrame
// (si elle n'est pas encore arrivée, le serveur l'attend).
// signal : pour abandonner (nouvelle question, tap) ; le délai max couvre toute la lecture du flux.
export async function askAssistantStream(
  photo: Frame | string,
  audioUri: string | null,
  onSentence: (text: string, language: Language) => void,
  signal: AbortSignal,
): Promise<AskResult> {
  const form = new FormData();
  if (typeof photo === 'string') {
    form.append('request_id', photo);
  } else {
    form.append('image', localFile(photo.uri));
    form.append('camera_source', photo.source);
  }
  if (audioUri) form.append('audio', localFile(audioUri));
  form.append('language', preferredLanguage());
  form.append('session_id', SESSION_ID);
  if (signal.aborted) throw new ApiError('network');

  const controller = new AbortController();
  const abort = () => controller.abort();
  signal.addEventListener('abort', abort);
  const timer = setTimeout(abort, REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch(`${BACKEND_URL}/api/assistant/ask/stream`, {
      method: 'POST', body: form, signal: controller.signal,
    });
    if (!res.ok || !res.body) throw new ApiError('server', res.status);
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let final: AskResult | null = null;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      // Une ligne JSON par événement.
      for (let nl = buffer.indexOf('\n'); nl >= 0; nl = buffer.indexOf('\n')) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        if (!line) continue;
        const event = JSON.parse(line);
        if (event.type === 'sentence') onSentence(event.text, event.language);
        else if (event.type === 'final') final = event.response;
        else throw new ApiError('server');
      }
    }
    if (!final) throw new ApiError('network');
    return final;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    if (!signal.aborted) console.warn('[api] /api/assistant/ask/stream a échoué :', String(e));
    throw new ApiError('network');
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort', abort);
  }
}

// Une image de la boucle de guidage : analysée par le détecteur local du serveur (pas de quota).
export async function guideTick(frame: Frame, guide: Guide, language: Language): Promise<GuideTickResult> {
  const form = new FormData();
  form.append('image', localFile(frame.uri));
  form.append('target', guide.target);
  form.append('name', guide.name);
  form.append('language', language);
  form.append('camera_source', frame.source);
  const res = await request('/api/guide/tick', { method: 'POST', body: form }, 5000);
  return res.json();
}

// Tour de la salle : toutes les vues d'un coup, le serveur résume le lieu avant de guider.
export async function guideScan(frames: Frame[], guide: Guide, question: string, language: Language): Promise<AskResult> {
  const form = new FormData();
  for (const frame of frames) form.append('images', localFile(frame.uri));
  form.append('question', question);
  form.append('target', guide.target);
  form.append('name', guide.name);
  form.append('language', language);
  form.append('camera_source', frames[0]?.source ?? 'phone');
  const res = await request('/api/guide/scan', { method: 'POST', body: form }, SCAN_TIMEOUT_MS);
  return res.json();
}

// Création du compte : le prénom dit à voix haute -> texte ("" si rien de compris).
export async function transcribe(audioUri: string): Promise<string> {
  const form = new FormData();
  form.append('audio', localFile(audioUri));
  const res = await request('/api/transcribe', { method: 'POST', body: form }, REQUEST_TIMEOUT_MS);
  return ((await res.json()).text ?? '') as string;
}

// Création du compte sur le serveur -> jeton secret (gardé chiffré dans le téléphone, voir account.ts).
export async function registerAccount(name: string, language: Language, voiceSpeed: string): Promise<string> {
  const form = new FormData();
  form.append('name', name || '-');
  form.append('language', language);
  form.append('voice_speed', voiceSpeed);
  const res = await request('/api/auth/register', { method: 'POST', body: form }, 8000);
  return (await res.json()).token as string;
}

export type Profile = {
  name: string;
  preferred_language: Language;
  voice_speed: string;
  last_place: { place_type: string; summary: string | null; created_at: string } | null;
  welcome: string | null; // « عسلامة أمين. آخر مرة كنت في قاعة درس، البارح. » ou null
};

// Profil à l'ouverture (avec le jeton) : dernier lieu et phrase d'accueil.
export async function getProfile(): Promise<Profile> {
  const res = await request('/api/me', {}, 5000);
  return res.json();
}

// Vérifie au démarrage que le backend est joignable.
export async function backendReachable(): Promise<boolean> {
  try {
    await request('/api/health', {}, 5000);
    return true;
  } catch {
    return false;
  }
}
