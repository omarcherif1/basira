// Préférences en cours (langue, vitesse de la voix) : celles du compte, sinon celles de config.ts.
import { Language, PREFERRED_LANGUAGE } from './config';

export type VoiceSpeed = 'slow' | 'normal' | 'fast';

const RATES: Record<VoiceSpeed, number> = { slow: 0.8, normal: 1.0, fast: 1.25 };

let language: Language = PREFERRED_LANGUAGE;
let speed: VoiceSpeed = 'normal';

export function preferredLanguage(): Language {
  return language;
}

export function voiceRate(): number {
  return RATES[speed];
}

export function rateOf(s: VoiceSpeed): number {
  return RATES[s];
}

export function setPrefs(next: { language: Language; speed: VoiceSpeed }) {
  language = next.language;
  speed = next.speed;
}
