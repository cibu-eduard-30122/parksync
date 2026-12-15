// Coperta unui card: locul văzut de sus, ca semnul ParkSync, în culoarea tipului său.
// Liniile vopsite ale locurilor, locul tău liber cu punctul verde al senzorului, mașini în locurile vecine
// (ocupate), acoperișul punctat dacă e acoperit și fulgerul dacă are încărcare electrică.
// Înlocuiește mini-harta 3D de pe fiecare card: harta e deja în spatele foii, iar o hartă pe card nu spunea nimic
// despre loc (și cerea câte o hartă nativă pentru fiecare card).
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Circle, G, Path, Rect } from 'react-native-svg';

import { c } from '@/lib/theme';

const W = 300;          // viewBox; desenul se taie centrat (slice) pe orice lățime de card
const BAY = 46;         // lățimea unui loc
const TOP = 22, BACK = 100; // intrarea și linia din spate a locurilor (textul cardului stă dedesubt)

/** O mașină văzută de sus: caroserie, parbriz și lunetă. */
function Car({ x, flip }: { x: number; flip?: boolean }) {
  const y = flip ? 36 : 40;
  return (
    <G opacity={0.9}>
      <Rect x={x - 15} y={y} width={30} height={54} rx={9} fill="rgba(0,0,0,0.28)" />
      <Rect x={x - 11} y={y + 12} width={22} height={9} rx={3} fill="rgba(255,255,255,0.16)" />
      <Rect x={x - 11} y={y + 37} width={22} height={7} rx={3} fill="rgba(255,255,255,0.1)" />
    </G>
  );
}

export function SpotCover({ color, seed = 0, covered, ev, free = 1, style }: {
  /** Culoarea adâncă a tipului de loc (KIND_DEEP). */
  color: string; seed?: number; covered?: boolean; ev?: boolean;
  /** Câte locuri libere arată desenul (o parcare publică poate avea mai multe; maximum 3 desenate). */
  free?: number;
  style?: StyleProp<ViewStyle>;
}) {
  const mid = W / 2;
  const xs = [-3, -2, -1, 0, 1, 2, 3].map((k) => mid + k * BAY);          // centrele locurilor
  const freeSet = new Set([0, ...(free > 1 ? [2] : []), ...(free > 2 ? [-2] : [])]);
  return (
    <View style={[{ backgroundColor: color, overflow: 'hidden' }, style]} pointerEvents="none">
      <Svg width="100%" height="100%" viewBox={`0 0 ${W} 150`} preserveAspectRatio="xMidYMid slice" style={StyleSheet.absoluteFill}>
        {/* asfaltul: o lumină slabă de sus, ca să nu fie o pată plată */}
        <Rect x={0} y={0} width={W} height={150} fill="rgba(255,255,255,0.06)" />
        {/* liniile vopsite: separatoarele și linia din spate */}
        {xs.map((x, i) => (
          <Path key={i} d={`M${x - BAY / 2} ${TOP} V${BACK}`} stroke="#FFFFFF" strokeOpacity={0.4} strokeWidth={3} strokeLinecap="round" />
        ))}
        <Path d={`M${xs[6] + BAY / 2} ${TOP} V${BACK}`} stroke="#FFFFFF" strokeOpacity={0.4} strokeWidth={3} strokeLinecap="round" />
        <Path d={`M0 ${BACK} H${W}`} stroke="#FFFFFF" strokeOpacity={0.4} strokeWidth={3} />
        {/* locurile vecine: ocupate, cu mașini (alese după loc, ca fiecare card să arate puțin altfel) */}
        {[-3, -2, -1, 1, 2, 3].map((k, i) => (freeSet.has(k) || (seed + i) % 4 === 3 ? null : <Car key={k} x={mid + k * BAY} flip={(seed + k) % 2 === 0} />))}
        {/* locul tău: conturul mărcii, plin */}
        <Path d={`M${mid - BAY / 2} ${TOP} V${BACK} H${mid + BAY / 2} V${TOP}`} stroke="#FFFFFF" strokeWidth={4.5} strokeLinecap="round" strokeLinejoin="round" fill="none" />
        {covered ? (
          <Rect x={mid - BAY / 2 - 10} y={TOP - 10} width={BAY + 20} height={BACK - TOP + 18} rx={8}
            stroke="#FFFFFF" strokeOpacity={0.55} strokeWidth={2} strokeDasharray="5 5" fill="rgba(255,255,255,0.06)" />
        ) : null}
        {/* celelalte locuri libere (la parcările publice) */}
        {[...freeSet].filter((k) => k !== 0).map((k) => <Circle key={k} cx={mid + k * BAY} cy={60} r={6} fill={c.ok} stroke="#FFFFFF" strokeWidth={2} />)}
        {/* punctul senzorului: locul e liber */}
        <Circle cx={mid} cy={60} r={14} fill="#FFFFFF" fillOpacity={0.18} />
        <Circle cx={mid} cy={60} r={8.5} fill={c.ok} stroke="#FFFFFF" strokeWidth={2.5} />
        {ev ? (
          <Path d={`M${mid + 3} ${TOP + 4} L${mid - 5} ${TOP + 17} H${mid + 1} L${mid - 3} ${TOP + 28} L${mid + 7} ${TOP + 13} H${mid + 1} Z`} fill={c.time} />
        ) : null}
      </Svg>
    </View>
  );
}
