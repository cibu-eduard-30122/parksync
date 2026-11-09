// Client pentru API-ul backend-ului ParkSync (parksync_live/backend.py).
import Constants from 'expo-constants';

export type Source = 'senzor' | 'bariera' | 'satelit';
export type Mount = 'stalp' | 'sol' | null;

/** Partea care se schimbă în timp real (vine și prin WebSocket). */
export interface LotLive {
  free: number;
  cap: number;
  live: boolean;
  age_s: number | null;
  sim_t: number | null;
  defect: number;
  unknown: number;
}

export interface Lot extends LotLive {
  id: string;
  name: string;
  lat: number;
  lon: number;
  src: Source;
  mount: Mount;
  kind: string;
  fee: string;
  zone: string;
  dist_m?: number;
}

export type SpotState = 'liber' | 'ocupat' | 'defect' | 'necunoscut';

export interface LotDetail extends Lot {
  spots: { n: number; sid: number; state: SpotState; dist_cm: number | null; bat_mv: number | null }[];
  history: { sim_t: number; free: number; cap: number }[];
}

export interface Summary {
  sim_t: number;
  speed: number;
  free: number;
  cap: number;
  lots_live: number;
  lots_total: number;
  alerts: number;
}

export interface WsMessage {
  lots: Record<string, LotLive>;
  summary?: Summary;
}

/**
 * Adresa implicită a backend-ului. În Expo Go, `hostUri` e IP-ul laptopului care rulează serverul Expo
 * (ex. "192.168.1.23:8081"), iar backend-ul ParkSync rulează pe același laptop pe portul 8080.
 * Pe emulatorul Android, laptopul e 10.0.2.2.
 */
export function defaultBaseUrl(): string {
  const host = Constants.expoConfig?.hostUri?.split(':')[0];
  return host ? `http://${host}:8080` : 'http://10.0.2.2:8080';
}

export function wsUrl(base: string): string {
  return base.replace(/^http/, 'ws').replace(/\/$/, '') + '/ws';
}

async function getJson<T>(base: string, path: string, timeoutMs = 6000): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(base.replace(/\/$/, '') + path, { signal: ctrl.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  summary: (base: string) => getJson<Summary>(base, '/api/summary'),
  lots: (base: string) => getJson<Lot[]>(base, '/api/lots'),
  lot: (base: string, id: string) => getJson<LotDetail>(base, `/api/lots/${encodeURIComponent(id)}`),
};
