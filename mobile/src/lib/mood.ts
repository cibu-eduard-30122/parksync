// Ziua sau noaptea hărții. Implicit urmează ora (19:00–07:00 e noapte); din Profil se poate fixa manual.
// Stare globală mică, ca harta mare, decupajele din carduri și butonul să fie mereu de acord.
import { useSyncExternalStore } from 'react';

export type Mood = 'day' | 'night';

// pe web, `?mood=noapte` / `?mood=zi` în adresă fixează starea (pentru prezentări și capturi automate)
const fromUrl = (): Mood | null => {
  if (typeof window === 'undefined' || !window.location?.search) return null;
  const v = new URLSearchParams(window.location.search).get('mood');
  return v === 'noapte' || v === 'night' ? 'night' : v === 'zi' || v === 'day' ? 'day' : null;
};
let chosen: Mood | null = fromUrl();
const subs = new Set<() => void>();
const byClock = (): Mood => {
  const h = new Date().getHours();
  return h >= 19 || h < 7 ? 'night' : 'day';
};

export const getMood = (): Mood => chosen ?? byClock();
/** Alegerea manuală din Profil; `null` = automat, după oră. */
export const getMoodChoice = (): Mood | null => chosen;
export function setMood(m: Mood | null) {
  chosen = m;
  subs.forEach((f) => f());
}
/** Alegerea curentă (pentru controlul din Profil). */
export function useMoodChoice(): Mood | null {
  return useSyncExternalStore((f) => {
    subs.add(f);
    return () => subs.delete(f);
  }, getMoodChoice, getMoodChoice);
}
export function useMood(): Mood {
  return useSyncExternalStore((f) => {
    subs.add(f);
    return () => subs.delete(f);
  }, getMood, getMood);
}
