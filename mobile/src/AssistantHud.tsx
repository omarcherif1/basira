// Habillage de l'écran de l'assistant, par-dessus la caméra : titre, « Bonjour {prénom} »,
// grand rond central qui montre l'état (écoute, regarde, guide) et la dernière réponse.
// Purement visuel : aucun élément ne capte le toucher (toute la surface reste le bouton de App.tsx)
// et TalkBack lit seulement le libellé du bouton.
import { useEffect, useState } from 'react';
import { ActivityIndicator, Animated, StyleSheet, Text, View } from 'react-native';

import { C, Logo, Mic } from './ui';

export type HudPhase = 'idle' | 'listening' | 'thinking' | 'scanning' | 'guiding';

const STATE: Record<HudPhase, { fr: string; ar: string }> = {
  idle: { fr: 'Appui long n’importe où pour parler', ar: 'اضغط مطوّل وين تحب باش تحكي' },
  listening: { fr: 'Je t’écoute… relâche quand tu as fini', ar: 'نسمع فيك… سيّب كي تكمّل' },
  thinking: { fr: 'Je regarde…', ar: 'نشوف…' },
  scanning: { fr: 'Tourne doucement, puis tape l’écran', ar: 'دور بالشوية، ومبعد انقر على الشاشة' },
  guiding: { fr: 'Je te guide · tape pour arrêter', ar: 'نوجّهك · انقر باش نوقفو' },
};

export default function AssistantHud({ phase, name, answer }: { phase: HudPhase; name?: string; answer: string }) {
  const [pulse] = useState(() => new Animated.Value(1));

  // Le rond « respire » pendant l'écoute et le guidage, pour montrer que Basira est active.
  useEffect(() => {
    if (phase !== 'listening' && phase !== 'guiding') {
      pulse.setValue(1);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1.12, duration: 600, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 1, duration: 600, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [phase, pulse]);

  const active = phase === 'listening' || phase === 'guiding';
  const state = STATE[phase];

  return (
    <View style={styles.layer} pointerEvents="none" importantForAccessibility="no-hide-descendants">
      <View style={styles.top}>
        <Logo size={46} />
        <View style={styles.topText}>
          <Text style={styles.brand}>
            Basira <Text style={styles.brandAr}>بصيرة</Text>
          </Text>
          {name ? <Text style={styles.hello}>Bonjour {name} 👋</Text> : null}
        </View>
      </View>

      <View style={styles.center}>
        <View style={styles.halo}>
          <Animated.View
            style={[styles.circle, active && styles.circleActive, { transform: [{ scale: pulse }] }]}
          >
            {phase === 'thinking' ? <ActivityIndicator size="large" color={C.bg} /> : <Mic size={64} color={C.bg} />}
          </Animated.View>
        </View>
        <View style={styles.stateCard}>
          <Text style={styles.stateFr}>{state.fr}</Text>
          <Text style={styles.stateAr}>{state.ar}</Text>
        </View>
      </View>

      <View style={styles.bottom}>
        {answer !== '' && <Text style={styles.answer}>{answer}</Text>}
        <Text style={styles.footer}>Tout se fait à la voix · TalkBack compatible</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  layer: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, paddingTop: 48, paddingHorizontal: 20, paddingBottom: 24 },
  top: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: 12,
    backgroundColor: 'rgba(14,14,18,0.78)',
    borderRadius: 20,
    paddingVertical: 10,
    paddingHorizontal: 14,
  },
  topText: { gap: 2 },
  brand: { color: C.text, fontSize: 22, fontWeight: '800' },
  brandAr: { color: C.accent, fontSize: 20, fontWeight: '700' },
  hello: { color: C.muted, fontSize: 16, fontWeight: '600' },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 20 },
  halo: {
    width: 190,
    height: 190,
    borderRadius: 95,
    backgroundColor: C.accentHalo,
    alignItems: 'center',
    justifyContent: 'center',
  },
  circle: {
    width: 136,
    height: 136,
    borderRadius: 68,
    backgroundColor: C.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  circleActive: { backgroundColor: C.orange },
  stateCard: {
    backgroundColor: 'rgba(14,14,18,0.82)',
    borderRadius: 18,
    paddingVertical: 12,
    paddingHorizontal: 18,
    alignItems: 'center',
    gap: 4,
    maxWidth: '100%',
  },
  stateFr: { color: C.text, fontSize: 20, fontWeight: '700', textAlign: 'center' },
  stateAr: { color: C.accent, fontSize: 19, fontWeight: '600', textAlign: 'center', writingDirection: 'rtl' },
  bottom: { gap: 10 },
  // Texte gros et contrasté pour les personnes malvoyantes.
  answer: {
    fontSize: 24,
    lineHeight: 32,
    color: C.text,
    backgroundColor: 'rgba(14,14,18,0.88)',
    borderLeftWidth: 4,
    borderLeftColor: C.accent,
    padding: 16,
    borderRadius: 14,
  },
  footer: { color: C.faint, fontSize: 13, textAlign: 'center' },
});
