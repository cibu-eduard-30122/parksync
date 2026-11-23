// Sistemul vizual ParkSync: alb, bleumarin și un singur accent cald.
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
  faint: '#8A93A8',
  ink: '#0C1E52',         // butonul principal: bleumarin
  onInk: '#FFFFFF',
  brand: '#0C1E52',
  onBrand: '#FFFFFF',
  brandTint: '#E6EBF7',
  brandText: '#0C1E52',
  time: '#FFB81C',        // galben-chihlimbar
  onTime: '#231700',
  timeTint: '#FFF2CF',
  ok: '#0E9F6E',
  okTint: '#DCF4EA',
  warn: '#D97706',
  warnTint: '#FFEDD5',
  bad: '#D92D20',
  badTint: '#FCE4E1',
  scrim: 'rgba(11,21,51,0.45)',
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

/** Culoarea unei parcări publice după cât de liberă e. */
export function availabilityColor(free: number, cap: number, live = true): string {
  if (!live) return c.faint;
  const ratio = free / Math.max(cap, 1);
  return ratio > 0.3 ? c.ok : ratio >= 0.1 ? c.warn : c.bad;
}

export function scoreColor(score: number): string {
  return score >= 70 ? c.brand : score >= 50 ? c.warn : c.bad;
}
