// Identitatea ParkSync: semnul, numele și cele trei variante de ecran de pornire propuse (12 dec 2026).
// Semnul pornește de la ce e specific proiectului, nu de la „P”-ul generic al parcărilor:
//   - locul de parcare văzut de sus (liniile albe vopsite pe asfalt, cu intrarea deschisă),
//   - punctul verde: locul e liber,
//   - două unde galbene: senzorul ultrasonic care îl vede (miezul proiectului de Rețele/IoT).
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path, Rect } from 'react-native-svg';

import { c, font, KIND_COLOR, KIND_DEEP } from '@/lib/theme';

/**
 * Semnul: un rând de locuri de parcare văzut de sus, cu cel din mijloc liber (punctul verde). Locurile vecine,
 * mai stinse, îl feresc de citirea ca litera „U” (12 dec 2026). Locul: mai lung decât lat, cu intrarea deschisă, și punctul verde
 * al locului liber. Undele senzorului nu sunt desenate în semn (ar semăna cu simbolul Wi-Fi): apar doar în
 * animație, ca inele care pornesc din punct.
 */
export function MarkBay({ size = 64, tile = c.brand, line = '#FFFFFF', dot = c.ok, ring }: {
  size?: number; tile?: string | null; line?: string; dot?: string; ring?: string;
}) {
  return (
    <Svg width={size} height={size} viewBox="0 0 64 64">
      {tile ? <Rect x={0} y={0} width={64} height={64} rx={19} fill={tile} /> : null}
      {/* locurile vecine (mai stinse), legate de linia din spate: se citește „un rând de locuri”, nu litera U */}
      <Path d="M7 20 V50 H57 V20" stroke={line} strokeOpacity={0.5} strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" fill="none" />
      <Path d="M19 13 V50 H45 V13" stroke={line} strokeWidth={5.5} strokeLinecap="round" strokeLinejoin="round" fill="none" />
      {ring ? <Circle cx={32} cy={33} r={10} fill={ring} /> : null}
      <Circle cx={32} cy={33} r={7.5} fill={dot} />
    </Svg>
  );
}

/** Inelele „ping” ale senzorului, desenate static (în aplicație pornesc din punct și se lărgesc o dată). */
function Ping({ size, color }: { size: number; color: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 100 100" style={StyleSheet.absoluteFill}>
      <Circle cx={50} cy={50} r={30} stroke={color} strokeWidth={1.2} fill="none" opacity={0.22} />
      <Circle cx={50} cy={50} r={44} stroke={color} strokeWidth={1} fill="none" opacity={0.1} />
    </Svg>
  );
}

/** Semnul „Pinul”: un ac de hartă cu locul de parcare și punctul liber în el. */
export function MarkPin({ size = 64, fill = c.brand }: { size?: number; fill?: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 64 64">
      <Path d="M32 4 C19.3 4 9 14.1 9 26.6 C9 42.6 32 60 32 60 C32 60 55 42.6 55 26.6 C55 14.1 44.7 4 32 4 Z" fill={fill} />
      <Path d="M24 14 V38 H40 V14" stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" strokeLinejoin="round" fill="none" />
      <Circle cx={32} cy={27} r={5} fill={c.ok} />
    </Svg>
  );
}

/** Numele, scris mic și strâns, ca pe un indicator. O singură culoare: fără cuvânt evidențiat. */
export function Wordmark({ size = 32, color = c.text }: { size?: number; color?: string }) {
  return <Text style={{ fontFamily: font.headBold, fontSize: size, lineHeight: size * 1.1, letterSpacing: -0.4, color }}>parksync</Text>;
}

// ---------- cele trei variante de ecran de pornire, desenate static (starea de la final), pentru comparat

const FRAME = { width: 340, height: 640 };

/** A. „Senzorul”: luminos, ca restul aplicației; senzorul „ping”-uiește o dată în loc de bară de încărcare. */
export function SplashA() {
  return (
    <View style={[f.frame, { backgroundColor: '#FFFFFF' }]}>
      <View style={f.center}>
        <View style={f.pingBox}>
          <Ping size={300} color={c.brand} />
          <MarkBay size={96} />
        </View>
        <Wordmark size={38} />
        <Text style={[f.tag, { color: c.sub }]}>Locuri libere în Cluj, văzute de senzori.</Text>
      </View>
      <View style={f.status}>
        <View style={[f.statusDot, { backgroundColor: c.ok }]} />
        <Text style={[f.statusText, { color: c.text }]}>7.774 locuri libere acum</Text>
      </View>
    </View>
  );
}

/** B. „Electric”: tot ecranul în albastrul mărcii; bara de încărcare e o bordură vopsită galben-alb. */
export function SplashB() {
  return (
    <View style={[f.frame, { backgroundColor: c.brand }]}>
      <View style={f.center}>
        <MarkBay size={112} tile={null} dot={c.time} />
        <Wordmark size={40} color="#FFFFFF" />
        <Text style={[f.tag, { color: c.onInkSub }]}>Parcarea din cartier, rezervată în câteva secunde.</Text>
      </View>
      <View style={f.curb}>
        {Array.from({ length: 12 }, (_, i) => <View key={i} style={[f.curbSeg, { backgroundColor: i % 2 ? '#FFFFFF' : c.time }]} />)}
      </View>
    </View>
  );
}

const PINS: { x: number; y: number; k: string; label: string }[] = [
  { x: 36, y: 96, k: 'curte', label: '2,5 lei' }, { x: 210, y: 70, k: 'garaj', label: '3 lei' },
  { x: 250, y: 190, k: 'bloc', label: '2,5 lei' }, { x: 24, y: 230, k: 'firma', label: '6,5 lei' },
  { x: 200, y: 450, k: 'curte', label: '1,5 lei' }, { x: 40, y: 500, k: 'bloc', label: '2 lei' },
  { x: 236, y: 548, k: 'garaj', label: '4 lei' }, { x: 120, y: 584, k: 'subteran', label: '3,5 lei' },
];

/** C. „Harta vie”: fundalul e o hartă stilizată a Clujului cu ace colorate; semnul stă pe un card alb. */
export function SplashC() {
  return (
    <View style={[f.frame, { backgroundColor: c.mapDay }]}>
      <Svg width={FRAME.width} height={FRAME.height} style={StyleSheet.absoluteFill}>
        <Path d="M-20 300 C 80 270, 160 340, 360 300" stroke="#6EC3FF" strokeWidth={16} fill="none" strokeLinecap="round" />
        <Path d="M60 -10 L 120 660" stroke="#FFD966" strokeWidth={12} fill="none" />
        <Path d="M-10 140 L 350 180" stroke="#FFFFFF" strokeWidth={9} fill="none" />
        <Path d="M-10 420 L 350 380" stroke="#FFFFFF" strokeWidth={9} fill="none" />
        <Path d="M260 -10 L 230 660" stroke="#FFFFFF" strokeWidth={9} fill="none" />
        <Path d="M-10 560 L 350 520" stroke="#FFD966" strokeWidth={10} fill="none" />
        <Rect x={150} y={470} width={70} height={46} rx={10} fill="#B5E3A1" />
        <Rect x={270} y={250} width={60} height={30} rx={8} fill="#B5E3A1" />
      </Svg>
      {PINS.map((p, i) => (
        <View key={i} style={[f.pin, { left: p.x, top: p.y, backgroundColor: KIND_DEEP[p.k] }]}>
          <View style={[f.pinDot, { backgroundColor: KIND_COLOR[p.k] }]} />
          <Text style={f.pinText}>{p.label}</Text>
        </View>
      ))}
      <View style={f.card}>
        <MarkPin size={72} />
        <Wordmark size={34} />
        <Text style={[f.tag, { color: c.sub, marginTop: 0 }]}>Parcarea din Cluj, live.</Text>
      </View>
    </View>
  );
}

const f = StyleSheet.create({
  frame: { width: FRAME.width, height: FRAME.height, borderRadius: 36, overflow: 'hidden', borderWidth: 1, borderColor: c.line },
  pingBox: { width: 300, height: 300, alignItems: 'center', justifyContent: 'center', marginVertical: -102 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 14, paddingHorizontal: 32 },
  tag: { fontFamily: font.medium, fontSize: 15, lineHeight: 21, textAlign: 'center', marginTop: -4 },
  status: { position: 'absolute', bottom: 56, alignSelf: 'center', flexDirection: 'row', alignItems: 'center', gap: 8 },
  statusDot: { width: 8, height: 8, borderRadius: 4 },
  statusText: { fontFamily: font.semi, fontSize: 14 },
  curb: { position: 'absolute', bottom: 64, alignSelf: 'center', width: 168, height: 8, borderRadius: 4, overflow: 'hidden', flexDirection: 'row' },
  curbSeg: { flex: 1 },
  pin: { position: 'absolute', flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 9, height: 26, borderRadius: 13 },
  pinDot: { width: 7, height: 7, borderRadius: 4 },
  pinText: { fontFamily: font.num, fontSize: 14, color: '#FFFFFF' },
  card: {
    position: 'absolute', left: 50, right: 50, top: 230, backgroundColor: '#FFFFFF', borderRadius: 28, paddingVertical: 28, alignItems: 'center', gap: 10,
    shadowColor: c.text, shadowOpacity: 0.16, shadowRadius: 24, shadowOffset: { width: 0, height: 10 }, elevation: 10,
  },
});
