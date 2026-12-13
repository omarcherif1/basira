// Création du compte, une seule fois : Bienvenue -> Prénom (à la voix) -> Langue et voix -> Empreinte -> Prêt.
// Chaque écran est annoncé à la voix ; tout est utilisable avec TalkBack.
import { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { requestRecordingPermissionsAsync, setAudioModeAsync, useAudioRecorder } from 'expo-audio';
import * as Haptics from 'expo-haptics';

import { type Account, extractName, type Protection, saveAccount } from './account';
import { ApiError, transcribe } from './api';
import { authenticate } from './auth';
import type { Language } from './config';
import { rateOf, setPrefs, type VoiceSpeed } from './prefs';
import { RECORDING } from './recording';
import { say, sayNext, stopSpeaking } from './speech';
import {
  C, Check, Fingerprint, Lock, Logo, Mic, OutlineButton, PrimaryButton, s, SaysBox, Screen, Shield,
  Spacer, StepHeader, Title,
} from './ui';

type Step = 'welcome' | 'name' | 'language' | 'fingerprint' | 'ready';

const SAMPLE: Record<Language, string> = {
  derja: 'أهلا، أنا بصيرة. هكّا باش نحكي معاك.',
  ar: 'مرحبا، أنا بصيرة. هكذا سأتحدث معك.',
  fr: 'Bonjour, je suis Basira. Voici comment je vais te parler.',
};

const LANGS: { id: Language; fr: string; ar: string }[] = [
  { id: 'derja', fr: 'Derja tunisienne', ar: 'الدارجة التونسية' },
  { id: 'ar', fr: 'Arabe', ar: 'العربية' },
  { id: 'fr', fr: 'Français', ar: 'الفرنسية' },
];
const SPEEDS: { id: VoiceSpeed; label: string }[] = [
  { id: 'slow', label: 'Lente' },
  { id: 'normal', label: 'Normale' },
  { id: 'fast', label: 'Rapide' },
];

// Annonces des écrans après le choix de la langue.
const SPOKEN: Record<Language, { fingerprint: string; ready: (name: string) => string; failed: string; noLock: string }> = {
  derja: {
    fingerprint: 'حط صبعك على الكابتور باش تحمي معلوماتك. بلا بصمة، بصيرة ديما تنبّهك للخطر.',
    ready: (name) => `${name ? `${name}، ` : ''}حسابك جاهز. باش تسألني، اضغط طويل على الشاشة واحكي. أنا معاك.`,
    failed: 'ما خدمتش. عاود، ولا استعمل الكود متاع التليفون.',
    noLock: 'التليفون ما عندوش لا بصمة لا كود. نكمّلو من غير حماية.',
  },
  ar: {
    fingerprint: 'ضع إصبعك على المستشعر لحماية بياناتك. بدون بصمة، تنبّهك بصيرة دائما إلى الخطر.',
    ready: (name) => `${name ? `${name}، ` : ''}حسابك جاهز. لتسألني، اضغط مطوّلا على الشاشة وتكلّم. أنا معك.`,
    failed: 'لم ينجح ذلك. أعد المحاولة، أو استعمل رمز الهاتف.',
    noLock: 'الهاتف بلا بصمة ولا رمز. نكمل بدون حماية.',
  },
  fr: {
    fingerprint: "Pose ton doigt sur le capteur pour protéger tes données. Sans empreinte, Basira t'alerte toujours des dangers.",
    ready: (name) => `C'est prêt${name ? `, ${name}` : ''}. Pour me poser une question, appui long sur l'écran et parle. Je suis avec toi.`,
    failed: "Ça n'a pas marché. Réessaie, ou utilise le code du téléphone.",
    noLock: "Le téléphone n'a ni empreinte ni code. On continue sans protection.",
  },
};

export default function Onboarding({ onDone, onHaveAccount }: {
  onDone: (account: Account) => void;
  onHaveAccount: () => void;
}) {
  const [step, setStep] = useState<Step>('welcome');
  const [name, setName] = useState('');
  const [language, setLanguage] = useState<Language>('derja');
  const [speed, setSpeed] = useState<VoiceSpeed>('normal');
  const [protection, setProtection] = useState<Protection>('none');

  async function finish() {
    const account: Account = { name, language, speed, protection };
    await saveAccount(account);
    setPrefs(account);
    onDone(account);
  }

  if (step === 'welcome') return <Welcome onCreate={() => setStep('name')} onHaveAccount={onHaveAccount} />;
  if (step === 'name') {
    return <NameStep name={name} setName={setName} onBack={() => setStep('welcome')} onNext={() => setStep('language')} />;
  }
  if (step === 'language') {
    return (
      <LanguageStep
        name={name} language={language} speed={speed} setLanguage={setLanguage} setSpeed={setSpeed}
        onBack={() => setStep('name')}
        onNext={() => {
          setPrefs({ language, speed }); // les écrans suivants parlent dans la langue choisie
          setStep('fingerprint');
        }}
      />
    );
  }
  if (step === 'fingerprint') {
    return (
      <FingerprintStep
        language={language} onBack={() => setStep('language')}
        onNext={(p) => {
          setProtection(p);
          setStep('ready');
        }}
      />
    );
  }
  return <Ready name={name} language={language} speed={speed} protection={protection} onStart={finish} />;
}

// 1 · Bienvenue
function Welcome({ onCreate, onHaveAccount }: { onCreate: () => void; onHaveAccount: () => void }) {
  const text = 'عسلامة، أنا بصيرة. باش نعملو حسابك في دقيقة.';
  useEffect(() => {
    say(text, 'derja');
  }, []);
  return (
    <Screen top={56}>
      <View style={{ alignItems: 'center', gap: 14, marginTop: 36 }}>
        <Logo size={128} />
        <Text style={{ color: C.text, fontSize: 44, fontWeight: '800' }} accessibilityRole="header">Basira</Text>
        <Text style={{ color: C.accent, fontSize: 30, fontWeight: '700', marginTop: -10 }}>بصيرة</Text>
        <Text style={{ color: C.muted, fontSize: 17, lineHeight: 25, textAlign: 'center', maxWidth: 300 }}>
          Ton assistant pour voir ce qui t’entoure, en sécurité et en toute autonomie.
        </Text>
      </View>
      <SaysBox label="Basira parle" text={text} />
      <Spacer />
      <View style={{ gap: 14 }}>
        <PrimaryButton fr="Créer mon compte" ar="نعمل حسابي" height={76} onPress={onCreate} />
        <OutlineButton fr="J'ai déjà un compte" ar="عندي حساب" onPress={onHaveAccount} />
        <Text style={{ color: C.faint, fontSize: 14, textAlign: 'center', marginTop: 4 }}>
          Tout se fait à la voix · TalkBack compatible
        </Text>
      </View>
    </Screen>
  );
}

// 2 · Ton prénom (à la voix) : maintenir le gros bouton et dire son prénom.
function NameStep({ name, setName, onBack, onNext }: {
  name: string; setName: (n: string) => void; onBack: () => void; onNext: () => void;
}) {
  const recorder = useAudioRecorder(RECORDING);
  const [state, setState] = useState<'idle' | 'recording' | 'thinking'>('idle');
  const started = useRef<Promise<boolean> | null>(null);
  const startedAt = useRef(0);
  const [hint, setHint] = useState('اضغط على الزر الكبير وقول اسمك');

  useEffect(() => {
    say('شنوّة اسمك؟ اضغط مطوّل على الزر الكبير وقول اسمك، وسيّب كي تكمّل.', 'derja');
  }, []);

  async function start(): Promise<boolean> {
    try {
      if (!(await requestRecordingPermissionsAsync()).granted) {
        say('لازمني الميكرو باش نسمع اسمك.', 'derja');
        return false;
      }
      await stopSpeaking();
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
      startedAt.current = Date.now();
      setState('recording');
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      return true;
    } catch {
      return false;
    }
  }

  async function stop() {
    const ok = started.current && (await started.current);
    started.current = null;
    if (!ok) return;
    const heldMs = Date.now() - startedAt.current;
    setState('thinking');
    try {
      await recorder.stop();
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });
      const heard = heldMs < 400 || !recorder.uri ? '' : extractName(await transcribe(recorder.uri));
      if (!heard) {
        setHint('ما سمعتكش، عاود');
        say('ما سمعتكش. اضغط مطوّل وقول اسمك.', 'derja');
      } else {
        setName(heard);
        setHint(`اسمك ${heard}، صحيح؟`);
        say(`اسمك ${heard}، صحيح؟`, 'derja');
      }
    } catch (e) {
      const network = e instanceof ApiError && e.kind === 'network';
      setHint(network ? 'ما نجّمتش نوصل للسيرفور' : 'صار مشكل، عاود');
      say(network ? 'ما نجّمتش نوصل للسيرفور. ثبّت في الويفي وعاود.' : 'صار مشكل، عاود.', 'derja');
    } finally {
      setState('idle');
    }
  }

  return (
    <Screen>
      <StepHeader step={1} onBack={onBack} />
      <Title fr="Comment tu t'appelles ?" ar="شنوّة اسمك؟" size={32} />
      <SaysBox text={hint} />
      <View style={{ alignItems: 'center', gap: 14, marginTop: 4 }}>
        <View style={{ width: 200, height: 200, borderRadius: 100, backgroundColor: C.accentHalo2, alignItems: 'center', justifyContent: 'center' }}>
          <View style={{ width: 168, height: 168, borderRadius: 84, backgroundColor: C.accentHalo, alignItems: 'center', justifyContent: 'center' }}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Maintenir pour dire ton prénom"
              accessibilityHint="Appui long, dis ton prénom, puis relâche"
              onPressIn={() => {
                if (state === 'idle') started.current = start();
              }}
              onPressOut={stop}
              style={{ width: 140, height: 140, borderRadius: 70, backgroundColor: state === 'recording' ? C.orange : C.accent, alignItems: 'center', justifyContent: 'center' }}
            >
              <Mic />
            </Pressable>
          </View>
        </View>
        <Text style={{ color: C.muted, fontSize: 16 }}>
          {state === 'recording' ? "Je t'écoute…" : state === 'thinking' ? 'Un instant…' : 'Maintiens et parle'}
        </Text>
      </View>
      {name !== '' && (
        <View style={{ backgroundColor: C.card2, borderWidth: 2, borderColor: C.accent, borderRadius: 18, padding: 16, gap: 4 }} accessible
          accessibilityLabel={`J'ai compris ${name}`}>
          <Text style={{ color: C.faint, fontSize: 13, fontWeight: '600', letterSpacing: 0.8, textTransform: 'uppercase' }}>J’ai compris</Text>
          <Text style={{ color: C.text, fontSize: 30, fontWeight: '800' }}>{name}</Text>
          <Text style={{ color: C.muted, fontSize: 17, writingDirection: 'rtl', textAlign: 'right' }}>اسمك {name}، صحيح؟</Text>
        </View>
      )}
      <Spacer />
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <OutlineButton fr="Redire" ar="عاود" style={{ flex: 1 }} onPress={() => {
          setName('');
          setHint('اضغط على الزر الكبير وقول اسمك');
          say('باهي، اضغط مطوّل وقول اسمك من جديد.', 'derja');
        }} />
        <PrimaryButton fr="Oui, c'est ça" ar="إيه، صحيح" height={68} style={{ flex: 1.4 }} disabled={name === ''} onPress={onNext} />
      </View>
    </Screen>
  );
}

// 3 · Langue et voix
function LanguageStep({ name, language, speed, setLanguage, setSpeed, onBack, onNext }: {
  name: string; language: Language; speed: VoiceSpeed;
  setLanguage: (l: Language) => void; setSpeed: (s: VoiceSpeed) => void; onBack: () => void; onNext: () => void;
}) {
  useEffect(() => {
    say('بأما لغة نحكيو؟ اختار اللغة وسرعة الصوت.', 'derja');
  }, []);

  function sample(l: Language, sp: VoiceSpeed) {
    stopSpeaking().then(() => sayNext(SAMPLE[l], l, undefined, rateOf(sp)));
  }

  return (
    <Screen>
      <StepHeader step={2} onBack={onBack} />
      <Title fr={name ? `Ta langue, ${name}` : 'Ta langue'} ar="بأما لغة نحكيو؟" />
      <View accessibilityRole="radiogroup" accessibilityLabel="Langue" style={{ gap: 10 }}>
        {LANGS.map((l) => {
          const on = l.id === language;
          return (
            <Pressable
              key={l.id}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              accessibilityLabel={`${l.fr}. ${l.ar}`}
              onPress={() => {
                setLanguage(l.id);
                sample(l.id, speed); // on entend tout de suite la langue choisie
              }}
              style={{
                minHeight: 70, borderRadius: 18, paddingHorizontal: 18, paddingVertical: 10, flexDirection: 'row',
                alignItems: 'center', justifyContent: 'space-between', borderWidth: 3,
                backgroundColor: on ? C.accent : C.card2, borderColor: on ? C.accent : C.border,
              }}
            >
              <View style={{ gap: 2 }}>
                <Text style={{ fontSize: 19, fontWeight: '800', color: on ? C.bg : C.text }}>{l.fr}</Text>
                <Text style={{ fontSize: 16, color: on ? C.bg : C.text, writingDirection: 'rtl' }}>{l.ar}</Text>
              </View>
              <View style={{ width: 26, height: 26, borderRadius: 13, borderWidth: on ? 8 : 3, borderColor: on ? C.bg : '#8E8B85', backgroundColor: on ? C.text : 'transparent' }} />
            </Pressable>
          );
        })}
      </View>
      <View style={{ gap: 10 }}>
        <Text style={{ color: C.text, fontSize: 17, fontWeight: '700' }}>
          Vitesse de la voix <Text style={{ color: C.muted, fontWeight: '600' }}>· سرعة الصوت</Text>
        </Text>
        <View accessibilityRole="radiogroup" accessibilityLabel="Vitesse de la voix" style={{ flexDirection: 'row', gap: 8 }}>
          {SPEEDS.map((sp) => {
            const on = sp.id === speed;
            return (
              <Pressable
                key={sp.id}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                accessibilityLabel={`Vitesse ${sp.label}`}
                onPress={() => {
                  setSpeed(sp.id);
                  sample(language, sp.id);
                }}
                style={{
                  flex: 1, minHeight: 56, borderRadius: 14, borderWidth: 3, alignItems: 'center', justifyContent: 'center',
                  backgroundColor: on ? C.accent : C.card2, borderColor: on ? C.accent : C.border,
                }}
              >
                <Text style={{ fontSize: 16, fontWeight: '700', color: on ? C.bg : C.text }}>{sp.label}</Text>
              </Pressable>
            );
          })}
        </View>
      </View>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Écouter un exemple"
        onPress={() => sample(language, speed)}
        style={{ minHeight: 56, borderRadius: 16, borderWidth: 2, borderColor: C.border, backgroundColor: C.card, alignItems: 'center', justifyContent: 'center' }}
      >
        <Text style={{ color: C.text, fontSize: 17, fontWeight: '600' }}>🔊  Écouter un exemple</Text>
      </Pressable>
      <Spacer />
      <PrimaryButton fr="Continuer" ar="نكمّلو" onPress={onNext} />
    </Screen>
  );
}

// 4 · Activer l'empreinte
function FingerprintStep({ language, onBack, onNext }: {
  language: Language; onBack: () => void; onNext: (p: Protection) => void;
}) {
  const t = SPOKEN[language];
  useEffect(() => {
    say(t.fingerprint, language);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- annonce une seule fois, à l'ouverture de l'écran
  }, []);

  async function activate(allowCode: boolean) {
    const result = await authenticate(allowCode ? 'Code du téléphone' : 'Activer l\'empreinte pour Basira', allowCode);
    if (result === 'ok') {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      onNext(allowCode ? 'code' : 'biometric');
    } else if (result === 'unavailable') {
      if (!allowCode) return activate(true); // pas d'empreinte enregistrée : le code du téléphone
      await say(t.noLock, language);
      onNext('none');
    } else {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      say(t.failed, language);
    }
  }

  return (
    <Screen>
      <StepHeader step={3} onBack={onBack} />
      <Title fr="Protège tes données" ar="حط صبعك على الكابتور" />
      <View style={{ alignItems: 'center', gap: 10 }}>
        <View style={{ width: 144, height: 144, borderRadius: 72, backgroundColor: C.accentHalo, alignItems: 'center', justifyContent: 'center' }}>
          <View style={{ width: 116, height: 116, borderRadius: 58, borderWidth: 4, borderColor: C.accent, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' }}>
            <Fingerprint />
          </View>
        </View>
        <Text style={{ color: C.muted, fontSize: 16, textAlign: 'center' }}>
          Ton empreinte ou ton visage,{'\n'}comme pour déverrouiller ton téléphone
        </Text>
      </View>
      <View style={{ gap: 10 }}>
        <View style={s.info}>
          <Lock />
          <Text style={s.infoText}>Ton empreinte <Text style={{ fontWeight: '800' }}>ne quitte jamais ton téléphone</Text>.</Text>
        </View>
        <View style={s.info}>
          <Shield />
          <Text style={s.infoText}>Sans empreinte, Basira t’<Text style={{ fontWeight: '800' }}>alerte toujours des dangers</Text>.</Text>
        </View>
      </View>
      <Spacer />
      <View style={{ gap: 10 }}>
        <PrimaryButton fr="Activer l'empreinte" ar="نفعّل البصمة" onPress={() => activate(false)} />
        <Pressable accessibilityRole="button" onPress={() => activate(true)} style={{ minHeight: 52, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={{ color: C.text, fontSize: 17, fontWeight: '600' }}>Utiliser le code du téléphone</Text>
        </Pressable>
      </View>
    </Screen>
  );
}

// 5 · Compte créé
const PROTECTION_LABEL: Record<Protection, string> = {
  biometric: 'Empreinte activée', code: 'Code du téléphone', none: 'Aucune',
};

function Ready({ name, language, speed, protection, onStart }: {
  name: string; language: Language; speed: VoiceSpeed; protection: Protection; onStart: () => void;
}) {
  const t = SPOKEN[language];
  useEffect(() => {
    say(t.ready(name), language);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- annonce une seule fois, à l'ouverture de l'écran
  }, []);
  return (
    <Screen top={56}>
      <View style={{ alignItems: 'center', gap: 16, marginTop: 40 }}>
        <Check />
        <Text style={{ color: C.text, fontSize: 34, fontWeight: '800', textAlign: 'center' }} accessibilityRole="header">
          {name ? `C'est prêt, ${name}` : "C'est prêt"}
        </Text>
        <Text style={{ color: C.accent, fontSize: 24, fontWeight: '700', marginTop: -8 }}>حسابك جاهز</Text>
      </View>
      <SaysBox text="باش تسألني، اضغط طويل على الشاشة واحكي. أنا معاك." />
      <View style={{ gap: 10 }}>
        <View style={s.row} accessible><Text style={s.rowLabel}>Langue</Text><Text style={s.rowValue}>{LANGS.find((l) => l.id === language)?.fr}</Text></View>
        <View style={s.row} accessible><Text style={s.rowLabel}>Voix</Text><Text style={s.rowValue}>{SPEEDS.find((x) => x.id === speed)?.label}</Text></View>
        <View style={s.row} accessible><Text style={s.rowLabel}>Protection</Text><Text style={s.rowValue}>{PROTECTION_LABEL[protection]}</Text></View>
      </View>
      <Spacer />
      <PrimaryButton fr="Commencer" ar="يلّا نبداو" height={76} onPress={onStart} />
    </Screen>
  );
}

