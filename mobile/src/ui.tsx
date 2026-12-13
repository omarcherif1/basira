// Briques visuelles des écrans de compte (design « Basira – Connexion et création du compte »).
// Fond sombre, texte très contrasté, grands boutons (68 à 76 px), chaque libellé en français et en derja.
// Les icônes sont dessinées avec des formes simples (aucun module d'icônes) et masquées à TalkBack.
import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';

export const C = {
  bg: '#0E0E12',
  text: '#F5F3EE',
  muted: '#C9C6BF',
  faint: '#A9A69F',
  card: '#1B1B22',
  card2: '#16161C',
  border: '#34343F',
  sheet: '#23232B',
  accent: '#FFD23F',
  accentHalo: 'rgba(255,210,63,0.15)',
  accentHalo2: 'rgba(255,210,63,0.07)',
  orange: '#FF9F5A',
  blue: '#7CC4FF',
  okBg: '#11281D',
  okBorder: '#3FB47A',
  okText: '#DDF7E9',
};

const AR = { writingDirection: 'rtl' as const };

export function Screen({ children, top = 40 }: { children: ReactNode; top?: number }) {
  return <View style={[s.screen, { paddingTop: top }]}>{children}</View>;
}

export function Spacer() {
  return <View style={{ flexGrow: 1 }} />;
}

// Retour + « Étape n sur 3 » + barre de progression.
export function StepHeader({ step, onBack }: { step: number; onBack: () => void }) {
  return (
    <View style={{ gap: 16 }}>
      <View style={s.headerRow}>
        <Pressable onPress={onBack} accessibilityRole="button" accessibilityLabel="Retour" style={s.back} hitSlop={8}>
          <Text style={s.backGlyph} importantForAccessibility="no">‹</Text>
        </Pressable>
        <Text style={s.step}>Étape {step} sur 3</Text>
        <View style={{ width: 52 }} />
      </View>
      <View style={s.progress} accessible accessibilityLabel={`Étape ${step} sur 3`}>
        {[1, 2, 3].map((i) => (
          <View key={i} style={[s.bar, { backgroundColor: i <= step ? C.accent : C.border }]} />
        ))}
      </View>
    </View>
  );
}

export function Title({ fr, ar, size = 30, center = false }: { fr: string; ar: string; size?: number; center?: boolean }) {
  return (
    <View style={{ gap: 4 }} accessible accessibilityRole="header">
      <Text style={[s.h1, { fontSize: size, textAlign: center ? 'center' : 'left' }]}>{fr}</Text>
      <Text style={[s.h1ar, AR, { textAlign: center ? 'center' : 'right', fontSize: Math.round(size * 0.72) }]}>{ar}</Text>
    </View>
  );
}

// « Basira parle » : ce que la voix vient de dire, aussi à l'écran.
export function SaysBox({ text, label }: { text: string; label?: string }) {
  return (
    <View style={s.says} accessibilityLiveRegion="polite">
      <Speaker />
      <View style={{ flex: 1, gap: 4 }}>
        {label && <Text style={s.saysLabel}>{label}</Text>}
        <Text style={[s.saysText, AR]}>{text}</Text>
      </View>
    </View>
  );
}

// Encadré vert : la sécurité reste active, même sans connexion.
export function SafeNote({ children }: { children: ReactNode }) {
  return (
    <View style={s.safe} accessibilityLiveRegion="polite">
      <Shield color="#6FE0A6" />
      <Text style={s.safeText}>{children}</Text>
    </View>
  );
}

type ButtonProps = {
  fr: string;
  ar?: string;
  onPress: () => void;
  height?: number;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
};

export function PrimaryButton({ fr, ar, onPress, height = 72, disabled, style }: ButtonProps) {
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled}
      accessibilityRole="button"
      accessibilityLabel={ar ? `${fr}. ${ar}` : fr}
      accessibilityState={{ disabled }}
      style={({ pressed }) => [s.btn, { minHeight: height, backgroundColor: C.accent, opacity: disabled ? 0.4 : pressed ? 0.85 : 1 }, style]}
    >
      <Text style={[s.btnFr, { color: C.bg }]}>{fr}</Text>
      {ar && <Text style={[s.btnAr, AR, { color: C.bg }]}>{ar}</Text>}
    </Pressable>
  );
}

export function OutlineButton({ fr, ar, onPress, height = 68, style }: ButtonProps) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={ar ? `${fr}. ${ar}` : fr}
      style={({ pressed }) => [s.btn, { minHeight: height, borderWidth: 3, borderColor: C.text, opacity: pressed ? 0.7 : 1 }, style]}
    >
      <Text style={[s.btnFr, { color: C.text, fontSize: 18 }]}>{fr}</Text>
      {ar && <Text style={[s.btnAr, AR, { color: C.text, fontWeight: '400' }]}>{ar}</Text>}
    </Pressable>
  );
}

export function DarkButton({ fr, ar, onPress, height = 68, style }: ButtonProps) {
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={ar ? `${fr}. ${ar}` : fr}
      style={({ pressed }) => [s.btn, { minHeight: height, backgroundColor: C.card, borderWidth: 2, borderColor: C.border, opacity: pressed ? 0.7 : 1 }, style]}
    >
      <Text style={[s.btnFr, { color: C.text, fontSize: 18 }]}>{fr}</Text>
      {ar && <Text style={[s.btnAr, AR, { color: C.text, fontWeight: '400' }]}>{ar}</Text>}
    </Pressable>
  );
}

// --- Icônes (formes simples, décoratives) ---

export function EyeLogo({ size = 112, ring = 4 }: { size?: number; ring?: number }) {
  return (
    <View
      importantForAccessibility="no-hide-descendants"
      style={{ width: size, height: size, borderRadius: size / 2, borderWidth: ring, borderColor: C.accent, alignItems: 'center', justifyContent: 'center' }}
    >
      <View style={{ width: size * 0.56, height: size * 0.34, borderRadius: size, borderWidth: Math.max(2, ring - 1), borderColor: C.accent, alignItems: 'center', justifyContent: 'center' }}>
        <View style={{ width: size * 0.17, height: size * 0.17, borderRadius: size, borderWidth: Math.max(2, ring - 1), borderColor: C.accent }} />
      </View>
    </View>
  );
}

// Empreinte stylisée : anneaux concentriques.
export function Fingerprint({ size = 64, color = C.accent }: { size?: number; color?: string }) {
  const rings = [1, 0.74, 0.5, 0.26];
  return (
    <View importantForAccessibility="no-hide-descendants" style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      {rings.map((r) => (
        <View
          key={r}
          style={{
            position: 'absolute', width: size * r, height: size * r * 1.15, borderRadius: size,
            borderWidth: 2.5, borderColor: color, borderBottomColor: r === 1 ? 'transparent' : color,
          }}
        />
      ))}
    </View>
  );
}

export function Mic({ size = 60, color = C.bg }: { size?: number; color?: string }) {
  return (
    <View importantForAccessibility="no-hide-descendants" style={{ alignItems: 'center' }}>
      <View style={{ width: size * 0.36, height: size * 0.56, borderRadius: size, borderWidth: 4, borderColor: color }} />
      <View style={{ width: size * 0.62, height: size * 0.3, marginTop: -size * 0.2, borderBottomLeftRadius: size, borderBottomRightRadius: size, borderWidth: 4, borderTopWidth: 0, borderColor: color }} />
      <View style={{ width: 4, height: size * 0.14, backgroundColor: color }} />
    </View>
  );
}

export function Check({ size = 140 }: { size?: number }) {
  return (
    <View importantForAccessibility="no-hide-descendants" style={{ width: size, height: size, borderRadius: size / 2, backgroundColor: C.accent, alignItems: 'center', justifyContent: 'center' }}>
      <View style={{ width: size * 0.5, height: size * 0.26, borderLeftWidth: 10, borderBottomWidth: 10, borderColor: C.bg, transform: [{ rotate: '-45deg' }], marginTop: -size * 0.08 }} />
    </View>
  );
}

function Speaker() {
  return (
    <View importantForAccessibility="no-hide-descendants" style={{ flexDirection: 'row', alignItems: 'center', width: 28, height: 28 }}>
      <View style={{ width: 6, height: 10, backgroundColor: C.accent }} />
      <View style={{ width: 0, height: 0, borderTopWidth: 9, borderBottomWidth: 9, borderRightWidth: 9, borderTopColor: 'transparent', borderBottomColor: 'transparent', borderRightColor: C.accent, transform: [{ scaleX: -1 }] }} />
      <View style={{ width: 9, height: 16, marginLeft: 2, borderRadius: 9, borderWidth: 2, borderColor: C.accent, borderLeftColor: 'transparent' }} />
    </View>
  );
}

export function Shield({ color = C.blue }: { color?: string }) {
  return (
    <View importantForAccessibility="no-hide-descendants" style={{ width: 24, height: 26, borderWidth: 2, borderColor: color, borderBottomLeftRadius: 12, borderBottomRightRadius: 12, borderTopLeftRadius: 3, borderTopRightRadius: 3, alignItems: 'center', justifyContent: 'center' }}>
      <View style={{ width: 9, height: 5, borderLeftWidth: 2, borderBottomWidth: 2, borderColor: color, transform: [{ rotate: '-45deg' }], marginTop: -3 }} />
    </View>
  );
}

export function Lock({ color = C.blue }: { color?: string }) {
  return (
    <View importantForAccessibility="no-hide-descendants" style={{ alignItems: 'center', width: 24 }}>
      <View style={{ width: 12, height: 9, borderWidth: 2, borderBottomWidth: 0, borderColor: color, borderTopLeftRadius: 6, borderTopRightRadius: 6 }} />
      <View style={{ width: 20, height: 13, borderRadius: 3, borderWidth: 2, borderColor: color }} />
    </View>
  );
}

export const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg, paddingHorizontal: 24, paddingBottom: 32, gap: 18 },
  headerRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  back: { width: 52, height: 52, borderRadius: 26, borderWidth: 2, borderColor: C.border, alignItems: 'center', justifyContent: 'center' },
  backGlyph: { color: C.text, fontSize: 34, lineHeight: 38, marginTop: -4 },
  step: { color: C.muted, fontSize: 16, fontWeight: '600' },
  progress: { flexDirection: 'row', gap: 8 },
  bar: { flex: 1, height: 8, borderRadius: 4 },
  h1: { color: C.text, fontWeight: '800' },
  h1ar: { color: C.accent, fontWeight: '700' },
  says: { flexDirection: 'row', gap: 12, alignItems: 'flex-start', backgroundColor: C.card, borderWidth: 2, borderColor: C.border, borderRadius: 18, padding: 16 },
  saysLabel: { color: C.accent, fontSize: 13, fontWeight: '600', letterSpacing: 0.8, textTransform: 'uppercase' },
  saysText: { color: C.text, fontSize: 19, lineHeight: 28, textAlign: 'right' },
  safe: { flexDirection: 'row', gap: 10, alignItems: 'flex-start', backgroundColor: C.okBg, borderWidth: 2, borderColor: C.okBorder, borderRadius: 16, padding: 14 },
  safeText: { flex: 1, color: C.okText, fontSize: 15, lineHeight: 21 },
  btn: { borderRadius: 20, alignItems: 'center', justifyContent: 'center', paddingVertical: 8 },
  btnFr: { fontSize: 20, fontWeight: '800' },
  btnAr: { fontSize: 16, fontWeight: '600' },
  info: { flexDirection: 'row', gap: 12, alignItems: 'flex-start', backgroundColor: C.card2, borderWidth: 2, borderColor: C.border, borderRadius: 16, padding: 12 },
  infoText: { flex: 1, color: C.text, fontSize: 15, lineHeight: 21 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', minHeight: 52, paddingHorizontal: 16, borderRadius: 14, backgroundColor: C.card2 },
  rowLabel: { color: C.muted, fontSize: 16 },
  rowValue: { color: C.text, fontSize: 16, fontWeight: '700' },
});
