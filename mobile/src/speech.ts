// Synthèse vocale + messages de l'appli.
import * as Speech from 'expo-speech';
import type { Language } from './config';
import { preferredLanguage, voiceRate } from './prefs';
import { stopWaiting } from './waiting';

// La derja est écrite en lettres arabes : elle est lue par la voix arabe d'Android.
const VOICE_LANGUAGE: Record<Language, string> = { derja: 'ar', ar: 'ar', fr: 'fr-FR' };

// Coupe ce qui est en cours, puis parle. La promesse se résout quand la phrase est finie
// (ou interrompue), pour pouvoir enchaîner.
// onStart : appelé quand le son commence vraiment (mesure du « temps jusqu'au premier son »).
// Le son d'attente continue jusqu'à ce que la voix démarre, puis s'arrête.
export async function say(text: string, language: Language = preferredLanguage(), onStart?: () => void): Promise<void> {
  await Speech.stop();
  return sayNext(text, language, onStart);
}

// Ajoute une phrase à la suite de ce qui est en train d'être dit, sans le couper
// (réponse en streaming : la 2e phrase arrive pendant que la 1re est lue).
// La promesse se résout quand CETTE phrase est finie (ou que la voix a été coupée).
// rate : vitesse de la voix (celle du compte par défaut).
export function sayNext(text: string, language: Language, onStart?: () => void, rate = voiceRate()): Promise<void> {
  return new Promise((resolve) => {
    const end = () => {
      stopWaiting();
      resolve();
    };
    Speech.speak(text, {
      language: VOICE_LANGUAGE[language],
      rate,
      onStart: () => {
        stopWaiting();
        onStart?.();
      },
      onDone: end,
      onStopped: end,
      onError: end,
    });
  });
}

export function isSpeaking(): Promise<boolean> {
  return Speech.isSpeakingAsync();
}

export function stopSpeaking(): Promise<void> {
  return Speech.stop();
}

type Message =
  | 'ready' | 'howTo' | 'notHeard' | 'network' | 'server' | 'permissions' | 'camera' | 'label' | 'hint' | 'guideStop';

const MESSAGES: Record<Language, Record<Message, string>> = {
  derja: {
    ready: 'عسلامة، أنا بصيرة. اضغط مطوّل على الشاشة باش تحكي.',
    howTo: 'اضغط مطوّل على الشاشة باش تحكي.', // après l'accueil avec le dernier lieu
    notHeard: 'ما سمعتكش. اضغط مطوّل واحكي، وسيّب كي تكمّل.',
    network: 'ما نجّمتش نوصل للسيرفور. ثبّت في الويفي وعاود.',
    server: 'صار مشكل، عاود بعد شوية.',
    permissions: 'لازمني الكاميرا والميكرو باش نخدم.',
    camera: 'الكاميرا ما خدمتش، عاود.',
    label: 'بصيرة',
    hint: 'اضغط مطوّل باش تحكي، وسيّب باش نشوف.',
    guideStop: 'وقّفت الإرشاد.',
  },
  ar: {
    ready: 'مرحبا، أنا بصيرة. اضغط مطوّلًا على الشاشة للتحدّث.',
    howTo: 'اضغط مطوّلًا على الشاشة للتحدّث.',
    notHeard: 'لم أسمعك. اضغط مطوّلًا وتكلّم، ثم اترك عندما تنتهي.',
    network: 'تعذّر الاتصال بالخادم. تحقّق من الويفي وأعد المحاولة.',
    server: 'حدث خطأ، أعد المحاولة بعد قليل.',
    permissions: 'أحتاج إلى الكاميرا والميكروفون لأعمل.',
    camera: 'تعذّر تشغيل الكاميرا، أعد المحاولة.',
    label: 'بصيرة',
    hint: 'اضغط مطوّلًا للتحدّث، ثم اترك لألتقط الصورة.',
    guideStop: 'أوقفت الإرشاد.',
  },
  fr: {
    ready: "Bonjour, je suis Basira. Appui long sur l'écran pour parler.",
    howTo: "Appui long sur l'écran pour parler.",
    notHeard: "Je ne t'ai pas entendu. Appui long, parle, puis relâche quand tu as fini.",
    network: "Je n'arrive pas à joindre le serveur. Vérifie le Wi-Fi et réessaie.",
    server: 'Un problème est survenu, réessaie dans un instant.',
    permissions: "J'ai besoin de la caméra et du micro pour fonctionner.",
    camera: "La caméra n'a pas marché, réessaie.",
    label: 'Basira',
    hint: 'Appui long pour parler, relâche pour que je regarde.',
    guideStop: "J'arrête le guidage.",
  },
};

export function message(key: Message): string {
  return MESSAGES[preferredLanguage()][key];
}
