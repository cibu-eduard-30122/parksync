// Foaia de jos peste hartă, cu trei poziții (ca la Uber/Airbnb): doar titlul, jumătate, aproape tot ecranul.
// Se trage de mâner/antet; la eliberare se oprește la cea mai apropiată poziție, ținând cont de viteză.
// Reanimated + Gesture Handler: gestul și animația rulează pe firul interfeței, nu pe cel de JavaScript,
// deci foaia urmărește degetul fără sacadări chiar dacă ecranul încarcă date în același timp. Ambele sunt în Expo Go.
import { useEffect, useMemo, type ReactNode } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, { useAnimatedStyle, useSharedValue, withSpring } from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

import { c, sp } from '@/lib/theme';

import { tap } from './ui';

// arcul pentru foi (Emil Kowalski: 300 ms, amortizare 0,8): rigiditate (2π/T)², amortizare 4π·0,8/T
const SPRING = { stiffness: 439, damping: 33.5, mass: 1 };

export function Sheet({ snaps, index, onIndexChange, header, children, style }: {
  /** Înălțimile vizibile (px), de la cea mai mică la cea mai mare. */
  snaps: number[];
  index: number;
  onIndexChange: (i: number) => void;
  header: ReactNode;
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
}) {
  const max = snaps[snaps.length - 1];
  const target = max - snaps[index];
  const y = useSharedValue(target);
  const start = useSharedValue(0);

  // se mișcă doar când se schimbă poziția cerută sau înălțimile (nu la fiecare redesenare a ecranului)
  useEffect(() => {
    y.set(withSpring(target, SPRING));
  }, [target, y]);

  const pan = useMemo(() => {
    const offsets = snaps.map((h) => max - h);
    const hi = offsets[0];
    const done = (i: number) => {
      tap();
      onIndexChange(i);
    };
    return Gesture.Pan()
      // doar vertical: o tragere în lateral rămâne pentru carusel, o atingere scurtă pentru butoanele din antet
      .activeOffsetY([-6, 6])
      .failOffsetX([-14, 14])
      .onBegin(() => {
        // apuci foaia din mișcare: o oprești acolo unde e, nu sare înapoi
        start.set(y.get());
        y.set(y.get());
      })
      .onUpdate((e) => {
        const raw = start.get() + e.translationY;
        // peste margini, foaia se lasă trasă doar puțin, ca un elastic (constanta 0,55 din iOS)
        const over = raw < 0 ? raw : raw > hi ? raw - hi : 0;
        y.set(over ? (over < 0 ? 0 : hi) + over * 0.55 * (1 / (1 + Math.abs(over) / 400)) : raw);
      })
      .onEnd((e) => {
        // poziția proiectată după un mic avânt: o tragere rapidă trece la poziția următoare
        const projected = start.get() + e.translationY + e.velocityY * 0.3;
        let best = 0;
        for (let i = 1; i < offsets.length; i++) if (Math.abs(offsets[i] - projected) < Math.abs(offsets[best] - projected)) best = i;
        y.set(withSpring(offsets[best], {
          ...SPRING, velocity: e.velocityY, overshootClamping: best === 0 || best === offsets.length - 1,
        }));
        scheduleOnRN(done, best);
      });
  }, [snaps, max, onIndexChange, start, y]);

  const moved = useAnimatedStyle(() => ({ transform: [{ translateY: y.get() }] }));

  return (
    <Animated.View style={[s.sheet, { height: max }, moved, style]}>
      <GestureDetector gesture={pan}>
        <View style={s.grab} collapsable={false}>
          <View style={s.handle} />
          {header}
        </View>
      </GestureDetector>
      <View style={{ flex: 1 }}>{children}</View>
    </Animated.View>
  );
}

const s = StyleSheet.create({
  sheet: {
    position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: c.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28,
    shadowColor: c.brand, shadowOpacity: 0.14, shadowRadius: 28, shadowOffset: { width: 0, height: -8 }, elevation: 16,
  },
  grab: { paddingTop: sp(2), paddingBottom: sp(2) },
  handle: { alignSelf: 'center', width: 40, height: 5, borderRadius: 3, backgroundColor: c.handle, marginBottom: sp(2) },
});
