// Sistemul vizual ParkSync: alb luminos, albastru electric pentru acțiuni, galben floarea-soarelui pentru evidențieri
// și câte o culoare vie pentru fiecare tip de loc. Textul rămâne bleumarin închis, ca să se citească ușor.
//   alb          -> suprafețele (foi, liste, câmpuri), pe un fundal foarte deschis, rece
//   bleumarin    -> marca: butoanele principale, ce e selectat, ce e garantat
//   galben-chihlimbar -> timpul: ora până la care trebuie să pleci (și doar ea), ca vopseaua de pe bordură
// Verdele, portocaliul și roșul spun exclusiv cât de liberă e o parcare sau dacă ceva a mers prost.
import { Platform, type ViewStyle } from 'react-native';

export const c = {
  bg: '#F4F6FA',          // fundalul aplicației
  surface: '#FFFFFF',     // foi, liste, câmpuri
  sunken: '#ECEFF6',      // zone apăsate, piste de progres, avatare
  line: '#DFE4EE',        // linii despărțitoare
  text: '#0B1533',        // bleumarin foarte închis, în loc de negru
  sub: '#55607A',
  faint: '#636B80',       // text secundar mic: 4,5:1 și pe fundal
  ink: '#2B47F5',         // butonul principal: albastru electric (alb pe el: 6:1)
  onInk: '#FFFFFF',
  onInkSub: '#E3E9FF',     // text secundar pe albastru (5,2:1)
  brand: '#2B47F5',
  onBrand: '#FFFFFF',
  brandTint: '#E8ECFF',
  brandText: '#2B47F5',
  time: '#FFC21A',        // galben floarea-soarelui
  onTime: '#231700',
  timeTint: '#FFF4D1',
  ok: '#12B76A',
  okTint: '#DDF7EA',
  okText: '#067A48',      // verdele vii e pentru puncte și iconițe; pentru text, varianta închisă (4,5:1)
  warn: '#F79009',
  warnTint: '#FFEDD5',
  warnText: '#B54708',
  bad: '#F04438',
  badTint: '#FCE4E1',
  badText: '#C4271B',
  scrim: 'rgba(11,21,51,0.45)',
  amber: '#F59E0B',       // soare, timp, stele: iconițe calde (nu text)
  handle: '#CDD3EA',      // mânerul foii de jos
  cardLine: '#E8ECF3',
  mapDay: '#F2F6EF',      // pământul hărții de zi, cât se încarcă (la fel ca în mapStyle.ts)    // marginea cardurilor de pe hartă
} as const;

/** Culorile modului de noapte (harta „live” pe bleumarin). */
export const night = {
  bg: '#081229',          // ecranul de pornire, fundalul hărții
  surface: '#0E1B42',     // butoane și pastile pe hartă
  thumb: '#0B1734',       // fundalul decupajelor de hartă
  sub: '#A9B8E0',         // text secundar pe bleumarin (7:1)
  live: '#7FE3B8',        // eticheta LIVE
} as const;

export const font = {
  body: 'Barlow_400Regular',
  medium: 'Barlow_500Medium',
  semi: 'Barlow_600SemiBold',
  head: 'BarlowSemiCondensed_600SemiBold',
  headBold: 'BarlowSemiCondensed_700Bold',
  num: 'BarlowCondensed_600SemiBold',       // ore, prețuri, numere mari: ca pe un indicator
} as const;

/** Rotunjiri diferite după rol, nu aceeași peste tot. */
export const r = { xs: 6, s: 10, m: 14, l: 20, sheet: 28, pill: 999 } as const;
export const sp = (n: number) => n * 4;

/** Umbre pentru elementele care plutesc peste hartă. Suprafețele din liste nu au umbră, doar linii. */
export const lift = (level: 1 | 2 = 1): ViewStyle =>
  Platform.select<ViewStyle>({
    web: { boxShadow: level === 1 ? '0 1px 2px rgba(11,21,51,.06), 0 4px 14px rgba(11,21,51,.08)' : '0 2px 6px rgba(11,21,51,.08), 0 14px 36px rgba(11,21,51,.14)' } as ViewStyle,
    default: { elevation: level === 1 ? 3 : 10, shadowColor: '#0B1533', shadowOpacity: level === 1 ? 0.1 : 0.16, shadowRadius: level === 1 ? 8 : 20, shadowOffset: { width: 0, height: level === 1 ? 2 : 8 } },
  }) as ViewStyle;

/**
 * O culoare pentru fiecare tip de loc privat, ca straturile unei hărți „live”: o vezi pe ac, pe filtru și în legendă.
 * Evită verdele, portocaliul și roșul, care rămân pentru cât de liberă e o parcare publică.
 */
export const KIND_COLOR: Record<string, string> = {
  curte: '#14C2A3',
  garaj: '#8B5CF6',
  bloc: '#3B82F6',
  subteran: '#06B6D4',
  firma: '#F0468C',
};

/** Varianta adâncă a fiecărei culori de tip, pentru gradientul de pe coperta cardului (text alb lizibil). */
export const KIND_DEEP: Record<string, string> = {
  curte: '#08705F', garaj: '#4C1FC7', bloc: '#1D4ED8', subteran: '#0E6E86', firma: '#B3125A', public: '#087A4B',
};

/** Culoarea unei parcări publice după cât de liberă e. */
export function availabilityColor(free: number, cap: number, live = true): string {
  if (!live) return c.faint;
  const ratio = free / Math.max(cap, 1);
  return ratio > 0.3 ? c.ok : ratio >= 0.1 ? c.warn : c.bad;
}

export function scoreColor(score: number): string {
  return score >= 70 ? c.brand : score >= 50 ? c.warn : c.bad;
}

/** Pentru o culoare de tip (din KIND_COLOR), varianta ei adâncă (din KIND_DEEP); altfel undefined. */
export function deepOf(color?: string): string | undefined {
  if (!color) return undefined;
  const k = Object.keys(KIND_COLOR).find((x) => KIND_COLOR[x] === color);
  return k ? KIND_DEEP[k] : undefined;
}
