// Connexion, à chaque ouverture : empreinte, visage ou code du téléphone.
// Règle clé : la connexion ne bloque JAMAIS la sécurité. « Plus tard » ou « Continuer sans me connecter »
// ouvrent l'assistant (description, lecture, billets, dangers) ; seules les préférences restent verrouillées.
import { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import * as Haptics from 'expo-haptics';

import type { Account } from './account';
import { authenticate } from './auth';
import type { Language } from './config';
import { say } from './speech';
import {
  C, DarkButton, EyeLogo, Fingerprint, OutlineButton, PrimaryButton, SafeNote, Screen, Spacer,
} from './ui';

const SPOKEN: Record<Language, { hello: (name: string) => string; failed: string }> = {
  derja: {
    hello: (name) => `أهلا${name ? ` ${name}` : ''}. حط صبعك ولا شوف للتليفون.`,
    failed: 'ما عرفتش البصمة، ما يهمّكش. بصيرة ديما تنبّهك للخطر. عاود، ولا استعمل الكود، ولا كمّل من غير حساب.',
  },
  ar: {
    hello: (name) => `أهلا${name ? ` ${name}` : ''}. ضع إصبعك أو انظر إلى الهاتف.`,
    failed: 'لم أتعرّف على البصمة، لا بأس. بصيرة تنبّهك دائما إلى الخطر. أعد المحاولة، أو استعمل الرمز، أو تابع بدون حساب.',
  },
  fr: {
    hello: (name) => `Bonjour${name ? ` ${name}` : ''}. Pose ton doigt ou regarde le téléphone.`,
    failed: "Empreinte non reconnue, ce n'est pas grave. Basira t'alerte toujours des dangers. Réessaie, utilise le code, ou continue sans te connecter.",
  },
};

export default function Login({ account, onSuccess, onSkip }: {
  account: Account | null; // null : « J'ai déjà un compte » sur un téléphone sans compte enregistré
  onSuccess: () => void;
  onSkip: () => void;
}) {
  const [failed, setFailed] = useState(false);
  const language = account?.language ?? 'derja';
  const name = account?.name ?? '';
  const t = SPOKEN[language];

  async function unlock(allowCode: boolean) {
    const result = await authenticate('Basira', allowCode || account?.protection === 'code');
    if (result === 'ok') {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
      onSuccess();
    } else if (result !== 'cancelled') {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
      setFailed(true);
    }
  }

  // À l'ouverture : salut à la voix, puis la fenêtre d'empreinte du téléphone s'ouvre d'elle-même.
  useEffect(() => {
    if (failed) {
      say(t.failed, language);
      return;
    }
    say(t.hello(name), language).then(() => unlock(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- seulement à l'ouverture et après « Réessayer »
  }, [failed]);

  if (failed) {
    return (
      <Screen top={48}>
        <View style={{ alignItems: 'center', gap: 12, marginTop: 16 }}>
          <View style={{ width: 112, height: 112, borderRadius: 56, borderWidth: 4, borderColor: C.orange, alignItems: 'center', justifyContent: 'center' }}>
            <Fingerprint size={60} color={C.orange} />
          </View>
          <Text style={{ color: C.text, fontSize: 28, fontWeight: '800', textAlign: 'center' }} accessibilityRole="header">
            Empreinte non reconnue
          </Text>
          <Text style={{ color: C.orange, fontSize: 20, fontWeight: '700', marginTop: -6, writingDirection: 'rtl' }}>
            ما عرفتش البصمة، ما يهمّكش
          </Text>
        </View>
        <SafeNote>
          Tu es toujours protégé : Basira décrit, lit, compte tes billets et{' '}
          <Text style={{ fontWeight: '800' }}>t’alerte des dangers</Text>. Seules tes données personnelles restent verrouillées.
        </SafeNote>
        <Spacer />
        <View style={{ gap: 12 }}>
          <PrimaryButton fr="Réessayer" ar="عاود جرّب" onPress={() => setFailed(false)} />
          <OutlineButton fr="Code du téléphone" ar="الكود متاع التليفون" onPress={() => unlock(true)} />
          <DarkButton fr="Continuer sans me connecter" ar="نكمّل من غير حساب" onPress={onSkip} />
        </View>
      </Screen>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: C.bg }}>
      <View style={{ paddingTop: 48, paddingHorizontal: 24, gap: 18 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <EyeLogo size={52} ring={3} />
          <View>
            <Text style={{ color: C.text, fontSize: 26, fontWeight: '800' }}>{name ? `Bonjour ${name}` : 'Bonjour'}</Text>
            <Text style={{ color: C.accent, fontSize: 18, fontWeight: '700' }}>{name ? `أهلا ${name}` : 'أهلا'}</Text>
          </View>
        </View>
        <SafeNote>
          Alertes de danger et description <Text style={{ fontWeight: '800' }}>déjà actives</Text>, même avant la connexion.
        </SafeNote>
      </View>
      <View style={{ position: 'absolute', top: 0, bottom: 0, left: 0, right: 0, backgroundColor: 'rgba(0,0,0,0.65)' }} />
      <View
        accessibilityViewIsModal
        style={{
          position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: C.sheet, borderTopLeftRadius: 28,
          borderTopRightRadius: 28, paddingTop: 26, paddingHorizontal: 24, paddingBottom: 28, alignItems: 'center', gap: 14,
        }}
      >
        <View style={{ width: 44, height: 5, borderRadius: 3, backgroundColor: '#55555F' }} />
        <Text style={{ color: C.text, fontSize: 24, fontWeight: '800', marginTop: 4 }} accessibilityRole="header">Basira</Text>
        <Text style={{ color: C.muted, fontSize: 16, marginTop: -6 }}>Déverrouille tes données personnelles</Text>
        <Text style={{ color: C.accent, fontSize: 19, fontWeight: '700', marginTop: -4, writingDirection: 'rtl' }}>حط صبعك ولا شوف للتليفون</Text>
        <View style={{ width: 152, height: 152, borderRadius: 76, backgroundColor: C.accentHalo, alignItems: 'center', justifyContent: 'center', marginVertical: 4 }}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Toucher le capteur d'empreinte"
            onPress={() => unlock(false)}
            style={{ width: 128, height: 128, borderRadius: 64, borderWidth: 4, borderColor: C.accent, backgroundColor: C.card2, alignItems: 'center', justifyContent: 'center' }}
          >
            <Fingerprint size={70} />
          </Pressable>
        </View>
        <Text style={{ color: C.muted, fontSize: 16 }}>Empreinte ou visage</Text>
        <View style={{ flexDirection: 'row', gap: 10, width: '100%', marginTop: 8 }}>
          <OutlineButton fr="Code du téléphone" height={60} style={{ flex: 1, borderRadius: 18 }} onPress={() => unlock(true)} />
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Plus tard"
            onPress={onSkip}
            style={{ flex: 1, minHeight: 60, borderRadius: 18, backgroundColor: C.border, alignItems: 'center', justifyContent: 'center' }}
          >
            <Text style={{ color: C.text, fontSize: 17, fontWeight: '700' }}>Plus tard</Text>
          </Pressable>
        </View>
      </View>
    </View>
  );
}
