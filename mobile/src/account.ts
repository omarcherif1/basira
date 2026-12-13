// Compte local : prénom et préférences, gardés dans le stockage chiffré du téléphone (expo-secure-store).
// Le serveur garde le compte (prénom, préférences, derniers lieux) dans sa base SQLite et donne un jeton
// secret, gardé ici. L'empreinte ne quitte jamais le téléphone : l'appli reçoit seulement
// « réussi / échoué » (voir auth.ts), puis utilise le jeton. Sans connexion, l'assistant marche quand même
// (sécurité d'abord), sans mémoire.
import * as SecureStore from 'expo-secure-store';
import { ApiError, getProfile, registerAccount, setAuthToken } from './api';
import type { Language } from './config';
import type { VoiceSpeed } from './prefs';

export type Protection = 'biometric' | 'code' | 'none';

export type Account = {
  name: string; // vide si inconnu (« J'ai déjà un compte » sur un nouveau téléphone)
  language: Language;
  speed: VoiceSpeed;
  protection: Protection;
  // Jeton secret du compte sur le serveur (base SQLite) : absent si le serveur était injoignable
  // à la création ; on réessaie alors à la connexion suivante (connectAccount).
  token?: string;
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

// Après la connexion (empreinte, code) : le jeton est utilisé pour les questions. S'il manque, ou si le
// serveur ne le reconnaît plus (base vidée, autre serveur), le compte est recréé sur le serveur maintenant.
// Jamais bloquant : sans serveur, l'assistant marche sans mémoire.
export async function connectAccount(account: Account): Promise<Account> {
  if (account.token) {
    setAuthToken(account.token);
    try {
      await getProfile();
      return account; // jeton reconnu
    } catch (e) {
      // Serveur injoignable : on garde le jeton. Jeton refusé (401) : on recrée le compte ci-dessous.
      if (!(e instanceof ApiError && e.status === 401)) return account;
    }
  }
  setAuthToken(null);
  try {
    const connected = { ...account, token: await registerAccount(account.name, account.language, account.speed) };
    await saveAccount(connected);
    setAuthToken(connected.token);
    return connected;
  } catch {
    return account; // on réessaiera à la prochaine ouverture
  }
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
