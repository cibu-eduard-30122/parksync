import type { Lot, LotLive, Mount, Source } from './api';

export const colors = {
  bg: '#F6F7F9',
  card: '#FFFFFF',
  ink: '#1D2330',
  muted: '#667085',
  line: '#E4E7EC',
  accent: '#2563EB',
  free: '#16A34A',
  mid: '#F59E0B',
  full: '#DC2626',
  none: '#CBD5E1',
  defect: '#111827',
};

/** Aceleași praguri ca pe dashboard-ul web: >30% liber verde, 10-30% galben, <10% roșu. */
export function lotColor(v: Pick<LotLive, 'free' | 'cap' | 'live'> | undefined): string {
  if (!v || !v.live) return colors.none;
  const r = v.free / Math.max(v.cap, 1);
  return r > 0.3 ? colors.free : r >= 0.1 ? colors.mid : colors.full;
}

export function haversineM(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371000;
  const rad = (d: number) => (d * Math.PI) / 180;
  const a =
    Math.sin(rad(lat2 - lat1) / 2) ** 2 +
    Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

export function formatDistance(m: number | undefined): string {
  if (m === undefined) return '';
  return m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`;
}

export function hhmm(simT: number): string {
  const s = ((simT % 86400) + 86400) % 86400;
  return `${String(Math.floor(s / 3600)).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}`;
}

export function ago(ageS: number | null): string {
  if (ageS === null) return 'fără date';
  if (ageS < 5) return 'acum';
  if (ageS < 60) return `acum ${Math.round(ageS)} s`;
  return `acum ${Math.round(ageS / 60)} min`;
}

export function sourceLabel(src: Source, mount: Mount): string {
  if (src === 'bariera') return 'Contor la barieră';
  if (src === 'satelit') return 'Imagine satelitară (actualizată la ~95 min)';
  return mount === 'sol' ? 'Senzori ultrasonici în carosabil' : 'Senzori ultrasonici pe stâlp';
}

export function lotTitle(l: Pick<Lot, 'name'>): string {
  return l.name && l.name !== 'Parcare fără nume' ? l.name : 'Parcare fără nume';
}
