// Compte local : prénom et préférences, gardés dans le stockage chiffré du téléphone (expo-secure-store).
// Rien n'est envoyé à un serveur. L'empreinte ne quitte jamais le téléphone : l'appli reçoit seulement
// « réussi / échoué » (voir auth.ts). Sans connexion, l'assistant marche quand même (sécurité d'abord).
import * as SecureStore from 'expo-secure-store';
import type { Language } from './config';
import type { VoiceSpeed } from './prefs';

export type Protection = 'biometric' | 'code' | 'none';

export type Account = {
  name: string; // vide si inconnu (« J'ai déjà un compte » sur un nouveau téléphone)
  language: Language;
  speed: VoiceSpeed;
  protection: Protection;
};

const KEY = 'basira.account';

export async function loadAccount(): Promise<Account | null> {
  try {
    const raw = await SecureStore.getItemAsync(KEY);
    return raw ? (JSON.parse(raw) as Account) : null;
  } catch {
    return null; // stockage illisible : on refait le compte
  }
}

export async function saveAccount(account: Account): Promise<void> {
  await SecureStore.setItemAsync(KEY, JSON.stringify(account));
}

// « اسمي أمين », « ana Amine », « je m'appelle Amine » -> « أمين » / « Amine ».
const INTRO = /^(?:(?:اسمي|إسمي|أسمي|انا|أنا|اني|ismi|esmi|asmi|ana|je\s+m'?\s*appelle|moi\s+c'?\s*est|mon\s+nom\s+(?:c'?\s*)?est|c'?\s*est)\s+)+/i;

export function extractName(text: string): string {
  const cleaned = text
    .replace(/[.,!?؟،:;"«»]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .replace(INTRO, '')
    .split(' ')
    .slice(0, 3)
    .join(' ');
  // Prénom en lettres latines : majuscule au début de chaque mot.
  return cleaned.replace(/(^|\s)([a-zà-ÿ])/g, (_, space: string, letter: string) => space + letter.toUpperCase());
}
