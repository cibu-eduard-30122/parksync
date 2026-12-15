// Ecranul de pornire (varianta B „Electric”, aleasă pe 12 dec 2026): tot ecranul în albastrul mărcii, semnul alb cu
// punctul galben, sloganul și o bordură vopsită galben-alb care se umple, apoi se estompează peste
// aplicație. Stă peste tot (inclusiv peste bara de jos), o singură dată pe sesiune, și dispare imediat ce sosesc
// datele (fără așteptare minimă, maxim 1,8 s). Cu „Reduce motion” pornit nu apare deloc.
import { useEffect, useState } from 'react';
import { Animated, Platform, StyleSheet, Text, View } from 'react-native';

import { useParkSync } from '@/lib/store';
import { c, font, sp } from '@/lib/theme';

import { MarkBay, Wordmark } from './brand';

import { EASE_OUT, useReducedMotion } from './ui';

// ecranul de pornire se arată o singură dată pe sesiune
let splashShown = false;

/** Ecranul de pornire: semnul, sloganul și încărcarea ca bordură vopsită, apoi se estompează peste hartă. */
export function Splash() {
  const { summary, pins } = useParkSync();
  const skip = useReducedMotion();
  const free = summary?.free;
  const spots = pins.length;
  const [show, setShow] = useState(() => !splashShown && !skip);
  const [fade] = useState(() => new Animated.Value(1));
  const [bar] = useState(() => new Animated.Value(0));
  const [step, setStep] = useState(0);
  const ready = free !== undefined;
  useEffect(() => {
    if (!show) return;
    splashShown = true;
    Animated.timing(bar, { toValue: 1, duration: 1400, easing: EASE_OUT, useNativeDriver: Platform.OS !== 'web' }).start();
    const t1 = setTimeout(() => setStep(1), 450);
    const t3 = setTimeout(() => setStep(2), 1800); // plasă de siguranță: nu ținem omul mai mult de 1,8 s
    return () => [t1, t3].forEach(clearTimeout);
  }, [show, bar]);
  // fără așteptare minimă: cum sosesc datele, bordura se umple în 200 ms și ecranul se estompează
  const done = show && (ready || step === 2);
  useEffect(() => {
    if (!done) return;
    const native = Platform.OS !== 'web';
    Animated.sequence([
      Animated.timing(bar, { toValue: 1, duration: 200, easing: EASE_OUT, useNativeDriver: native }),
      Animated.timing(fade, { toValue: 0, duration: 260, easing: EASE_OUT, useNativeDriver: native }),
    ]).start(() => setShow(false));
  }, [done, bar, fade]);
  // „Reduce motion” se află asincron, după prima desenare: dacă e pornit, ecranul dispare imediat
  if (!show || skip) return null;
  const steps = ['Conectare la senzori…', 'Se încarcă harta Clujului…',
    ready ? `${free.toLocaleString('ro-RO')} locuri libere, ${spots} la gazde` : 'Aproape gata…'];
  // semnul intră o dată, de la 0,94 și transparent (niciodată de la zero), în ritmul barei
  const markIn = { opacity: bar.interpolate({ inputRange: [0, 0.25], outputRange: [0, 1], extrapolate: 'clamp' }),
    transform: [{ scale: bar.interpolate({ inputRange: [0, 0.35], outputRange: [0.94, 1], extrapolate: 'clamp' }) }] };
  return (
    <Animated.View style={[StyleSheet.absoluteFill, s.splash, { opacity: fade }]} pointerEvents={done ? 'none' : 'auto'}>
      <Animated.View style={markIn}><MarkBay size={152} tile={null} dot={c.time} /></Animated.View>
      <Wordmark size={40} color={c.onInk} />
      <Text style={s.tag}>Parcarea din cartier, rezervată în câteva secunde.</Text>
      {/* încărcarea: o bordură vopsită galben-alb care se „vopsește” de la stânga, prin scaleX (pe GPU) */}
      <View style={s.curb}>
        <Animated.View style={[s.curbFill, { transform: [{ scaleX: bar }] }]}>
          {Array.from({ length: 12 }, (_, i) => <View key={i} style={[s.curbSeg, { backgroundColor: i % 2 ? c.onInk : c.time }]} />)}
        </Animated.View>
      </View>
      <Text style={s.step}>{ready ? steps[2] : steps[step]}</Text>
    </Animated.View>
  );
}

const s = StyleSheet.create({
  splash: { backgroundColor: c.brand, alignItems: 'center', justifyContent: 'center', zIndex: 50, gap: sp(3.5), paddingHorizontal: sp(8) },
  tag: { fontFamily: font.medium, fontSize: 15, lineHeight: 21, textAlign: 'center', color: c.onInkSub, marginTop: -sp(1) },
  curb: { position: 'absolute', bottom: 88, alignSelf: 'center', width: 168, height: 8, borderRadius: 4, overflow: 'hidden', backgroundColor: 'rgba(255,255,255,.18)' },
  curbFill: { flex: 1, flexDirection: 'row', transformOrigin: 'left' },
  curbSeg: { flex: 1 },
  step: { position: 'absolute', bottom: 56, alignSelf: 'center', fontFamily: font.medium, fontSize: 13, color: c.onInkSub },
});
