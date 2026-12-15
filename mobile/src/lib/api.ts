// Client pentru backend-ul ParkSync: parcări publice live (backend.py) și piața de locuri private (market_api.py).
import Constants from 'expo-constants';
import { Platform } from 'react-native';

// ---------------------------------------------------------------- parcări publice
export type Source = 'senzor' | 'bariera' | 'satelit';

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
  mount: 'stalp' | 'sol' | null;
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
  /** Serverul rulează cu date și comenzi demo (mașina simulată de pe locurile private). */
  demo?: boolean;
}

/** Senzorul ultrasonic al unui loc privat. */
export interface SensorInfo {
  id: number;
  label: string;
  occupied: boolean | null;
  obstructed: boolean;
  age_s: number | null;
  healthy: boolean;
  since_ts: number | null;
}

export interface SpotEvent {
  kind: 'sosire' | 'plecare' | 'ocupat_fara_rezervare' | 'senzor_acoperit';
  ts: number;
  text: string;
  booking_id: number | null;
}

export interface WsMessage {
  lots: Record<string, LotLive>;
  summary?: Summary;
}

// ---------------------------------------------------------------- piața de locuri private
export interface Trust {
  score: number;
  level: string;
  on_time_pct: number | null;
  completed: number;
  late: number;
  noshow: number;
  avg_late_min: number;
  rating: number | null;
  rating_n: number;
  verified: number;
  buffer_min: number;
  late_prob_pct: number;
  next_level_tip: string;
}

export interface User {
  id: number;
  name: string;
  email: string;
  plate: string;
  phone: string;
  wallet: number;
  member_since: number;
  driver_score: number;
  driver_level: string;
  host_score: number;
  host_rating: number | null;
  host_rating_n: number;
  hosted: number;
  trips: number;
  verified: { email: boolean; phone: boolean; plate: boolean };
  trust: Trust;
}

export interface HostCard {
  id: number;
  name: string;
  host_score: number;
  host_rating: number | null;
  host_rating_n: number;
  hosted: number;
  verified: { email: boolean; phone: boolean; plate: boolean };
  member_since: number;
}

export interface Window {
  days: number[];
  start: string;
  end: string;
}

export interface Quote {
  ok: boolean;
  reason?: string;
  start_ts: number;
  end_ts: number;
  /** Prețul gazdei pentru interval (cu plafonul zilnic). */
  price: number;
  service_fee: number;
  total: number;
  /** Rezervarea depășește plafonul zilnic: se plătesc doar primele ore. */
  capped: boolean;
  host_returns_ts?: number;
  buffer_min?: number;
  latest_end_ts?: number;
}

// ---------------------------------------------------------------- plăți, prețuri, abonamente
export type MethodKind = 'card' | 'google_pay' | 'apple_pay';
export type PayMethodKind = MethodKind | 'sold' | 'abonament';

export interface PayMethod {
  id: number;
  kind: MethodKind;
  brand: string | null;
  last4: string | null;
  label: string;
  default: boolean;
  test: boolean;
}

export interface Payment {
  id: string;
  purpose: string;
  method: string | null;
  status: 'authorized' | 'captured' | 'voided' | 'refunded' | 'partially_refunded';
  authorized: number;
  captured: number;
  refunded: number;
  ts: number;
  booking_id: number | null;
  subscription_id: number | null;
}

export interface PriceRange {
  min: number;
  max: number;
  recommended: number;
  reference: { name: string; short_h: number; long_h: number; dist_m: number | null; src: string; fallback: boolean; max_h?: number };
  demand: { index: number; occupancy: number; occupancy_live: boolean; searches_7d: number; event: string | null; quiet_day: boolean };
  why: string[];
  day_cap_hours: number;
  fees: { host: number; driver: number };
}

export interface SubQuote {
  spot_id: number;
  days: number[];
  start: string;
  end: string;
  occurrences: number;
  skipped: string[];
  first_ts: number;
  period_start: number;
  period_end: number;
  per_day: number;
  gross: number;
  discount: number;
  capped: boolean;
  subtotal: number;
  driver_fee: number;
  total: number;
  payout: number;
  /** Cât ar costa aceleași zile rezervate la bucată, cu taxa inclusă. */
  vs_hourly: number;
}

export interface Subscription {
  id: number;
  role: 'driver' | 'host';
  status: 'active' | 'cancelled' | 'ended';
  days: number[];
  start: string;
  end: string;
  period_start: number;
  period_end: number;
  renews: boolean;
  price: number;
  driver_fee: number;
  total: number;
  payout: number;
  pay_method: PayMethodKind;
  next_booking_id: number | null;
  next_ts: number | null;
  days_left: number;
  spot: { id: number; title: string; address: string; kind: string; lat: number; lon: number };
  other: { id: number; name: string };
  plate: string | null;
}

export interface Spot {
  id: number;
  title: string;
  kind: string;
  covered: boolean;
  ev: boolean;
  price: number;
  min_trust: number;
  active: boolean;
  lat: number;
  lon: number;
  exact: boolean;
  address: string;
  access_notes: string | null;
  windows: Window[];
  host: HostCard;
  mine: boolean;
  /** Gazda acceptă abonamente lunare pe acest loc, cu reducerea dată (0..0,6). */
  subs: boolean;
  sub_discount: number;
  day_cap_hours: number;
  quote?: Quote;
  reviews?: { stars: number; comment: string; ts: number; by: string }[];
  /** Pozele încărcate de gazdă, în ordinea aleasă de ea (prima e coperta). `url` e relativ la server. */
  photos?: Photo[];
}

export interface Photo { key: string; url: string; w: number; h: number }

export interface MySpot extends Spot {
  completed: number;
  earned: number;
  subscribers: number;
  next_booking: Booking | null;
  sensor: SensorInfo | null;
  events: SpotEvent[];
}

export type BookingStatus = 'confirmed' | 'active' | 'completed' | 'cancelled' | 'cancelled_host' | 'no_show' | 'skipped';

export interface Booking {
  id: number;
  role: 'driver' | 'host';
  status: BookingStatus;
  phase: BookingStatus | 'overdue';
  start_ts: number;
  end_ts: number;
  host_returns_ts: number;
  buffer_min: number;
  price: number;
  late_fee: number;
  late_min: number;
  driver_fee: number;
  total: number;
  host_fee: number;
  payout: number;
  pay_method: PayMethodKind;
  subscription_id: number | null;
  checkin_ts: number | null;
  checkout_ts: number | null;
  checkin_src: 'senzor' | 'manual' | null;
  checkout_src: 'senzor' | 'manual' | null;
  sensor: SensorInfo | null;
  can_review: boolean;
  can_cancel: boolean;
  free_cancel: boolean;
  plate?: string;
  spot: { id: number; title: string; kind: string; lat: number; lon: number; address: string; access_notes: string | null; price: number };
  other: { id: number; name: string; score: number; rating: number | null };
}

export interface MatchOption {
  type: 'private' | 'public';
  id: number | string;
  title: string;
  kind: string | null;
  lat: number;
  lon: number;
  walk_min: number;
  dist_m: number;
  price_total: number;
  price_hour: number;
  price_estimated?: boolean;
  price_subtotal?: number;
  service_fee?: number;
  subs?: boolean;
  certainty: number;
  cost_min: number;
  score: number;
  reasons: string[];
  badge?: string;
  buffer_min?: number;
  latest_end_ts?: number;
  host_returns_ts?: number;
  host?: { name: string; score: number; rating: number | null; hosted: number };
  free?: number;
  cap?: number;
  covered?: boolean;
  ev?: boolean;
  /** Coperta locului privat (prima poză a gazdei), relativă la server; lipsește dacă gazda n-a pus poze. */
  photo?: string | null;
}

export interface MatchResult {
  start_ts: number;
  end_ts: number;
  options: MatchOption[];
  your_buffer_min: number;
  private_count: number;
}

export interface Place {
  name: string;
  kind: string;
  /** „fel · cartier” sau „fel · adresă”, gata de afișat. */
  sub?: string;
  type?: 'place' | 'street' | 'address';
  lat: number;
  lon: number;
  dist_m?: number;
}

export interface MarketPin {
  id: number;
  lat: number;
  lon: number;
  price: number;
  kind: string;
  until_ts: number;
  covered: boolean;
  ev: boolean;
}

export interface SpotInput {
  title: string;
  address: string;
  lat: number;
  lon: number;
  kind: string;
  price: number;
  windows: Window[];
  covered: boolean;
  ev: boolean;
  min_trust: number;
  access_notes: string;
  subs: boolean;
  sub_discount: number;
}

export interface SubInput {
  spot_id: number;
  days: number[];
  start: string;
  end: string;
  method_id?: number | null;
}

// ---------------------------------------------------------------- transport
export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

/**
 * Adresa implicită a backend-ului. În Expo Go, `hostUri` e IP-ul laptopului care rulează serverul Expo,
 * iar backend-ul ParkSync rulează pe același laptop, pe portul 8080. Pe emulatorul Android, laptopul e 10.0.2.2.
 */
export function defaultBaseUrl(): string {
  if (Platform.OS === 'web' && typeof window !== 'undefined') return `http://${window.location.hostname}:8080`;
  const host = Constants.expoConfig?.hostUri?.split(':')[0];
  return host ? `http://${host}:8080` : 'http://10.0.2.2:8080';
}

export function wsUrl(base: string): string {
  return base.replace(/^http/, 'ws').replace(/\/$/, '') + '/ws';
}

interface Opts {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string | null;
  timeoutMs?: number;
}

export async function request<T>(base: string, path: string, { method = 'GET', body, token, timeoutMs = 8000 }: Opts = {}): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(base.replace(/\/$/, '') + path, {
      method,
      signal: ctrl.signal,
      headers: { ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    const data: unknown = await res.json().catch(() => null);
    if (!res.ok) {
      const d = data as { error?: string; detail?: unknown } | null;
      const msg = d?.error ?? (typeof d?.detail === 'string' ? d.detail : null) ?? `Serverul a răspuns cu ${res.status}.`;
      throw new ApiError(msg, res.status);
    }
    return data as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError('Nu am putut contacta serverul ParkSync. Verifică conexiunea.', 0);
  } finally {
    clearTimeout(timer);
  }
}

/** Adresa completă a unei poze (serverul întoarce căi relative: `/api/photos/...`). */
export const photoUrl = (base: string, url: string) => (/^https?:/.test(url) ? url : base.replace(/\/$/, '') + url);

const qs = (o: Record<string, string | number | undefined>) =>
  Object.entries(o).filter(([, v]) => v !== undefined).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&');

export const api = {
  // public
  summary: (b: string) => request<Summary>(b, '/api/summary'),
  lots: (b: string) => request<Lot[]>(b, '/api/lots'),
  lot: (b: string, id: string) => request<LotDetail>(b, `/api/lots/${encodeURIComponent(id)}`),
  marketPins: (b: string) => request<MarketPin[]>(b, '/api/market/spots'),
  places: (b: string, q: string, lat?: number, lon?: number) => request<Place[]>(b, `/api/places?${qs({ q, lat, lon })}`),
  // cont
  register: (b: string, body: { name: string; email: string; password: string; plate: string }) =>
    request<{ token: string; user: User }>(b, '/api/auth/register', { method: 'POST', body }),
  login: (b: string, body: { email: string; password: string }) =>
    request<{ token: string; user: User }>(b, '/api/auth/login', { method: 'POST', body }),
  demo: (b: string) => request<{ token: string; user: User }>(b, '/api/auth/demo', { method: 'POST' }),
  logout: (b: string, token: string) => request<{ ok: boolean }>(b, '/api/auth/logout', { method: 'POST', token }),
  me: (b: string, token: string) => request<User>(b, '/api/me', { token }),
  updateMe: (b: string, token: string, body: { name?: string; plate?: string; phone?: string; verify?: string[] }) =>
    request<User>(b, '/api/me', { method: 'PATCH', token, body }),
  wallet: (b: string, token: string) =>
    request<{ balance: number; history: { amount: number; reason: string; ts: number }[] }>(b, '/api/me/wallet', { token }),
  // potrivire și rezervări
  match: (b: string, token: string | null, body: { lat: number; lon: number; start_ts?: number; duration_min: number; priority: number; max_walk_min: number; covered: boolean; ev: boolean }) =>
    request<MatchResult>(b, '/api/match', { method: 'POST', token, body }),
  spot: (b: string, token: string | null, id: number, start_ts?: number, duration_min?: number) =>
    request<Spot>(b, `/api/spots/${id}?${qs({ start_ts, duration_min })}`, { token }),
  book: (b: string, token: string, body: { spot_id: number; start_ts: number; duration_min: number; method_id?: number | null }) =>
    request<Booking>(b, '/api/bookings', { method: 'POST', token, body }),
  // plăți (procesator simulat: nicio sumă nu e reală)
  methods: (b: string, token: string) => request<PayMethod[]>(b, '/api/me/methods', { token }),
  addMethod: (b: string, token: string, kind: MethodKind, brand?: string) =>
    request<PayMethod>(b, '/api/me/methods', { method: 'POST', token, body: { kind, brand: brand ?? 'visa' } }),
  defaultMethod: (b: string, token: string, id: number) =>
    request<PayMethod[]>(b, `/api/me/methods/${id}/default`, { method: 'POST', token }),
  removeMethod: (b: string, token: string, id: number) => request<PayMethod[]>(b, `/api/me/methods/${id}`, { method: 'DELETE', token }),
  payments: (b: string, token: string) => request<Payment[]>(b, '/api/me/payments', { token }),
  payout: (b: string, token: string) => request<{ amount: number; status: string }>(b, '/api/me/payout', { method: 'POST', token }),
  priceRange: (b: string, token: string, lat: number, lon: number) =>
    request<PriceRange>(b, `/api/pricing/range?${qs({ lat, lon })}`, { token }),
  // abonamente
  subQuote: (b: string, token: string, body: SubInput) => request<SubQuote>(b, '/api/subscriptions/quote', { method: 'POST', token, body }),
  subscribe: (b: string, token: string, body: SubInput) => request<Subscription>(b, '/api/subscriptions', { method: 'POST', token, body }),
  subscriptions: (b: string, token: string) =>
    request<{ as_driver: Subscription[]; as_host: Subscription[] }>(b, '/api/subscriptions', { token }),
  cancelSub: (b: string, token: string, id: number) => request<Subscription>(b, `/api/subscriptions/${id}/cancel`, { method: 'POST', token }),
  bookings: (b: string, token: string) => request<{ as_driver: Booking[]; as_host: Booking[] }>(b, '/api/bookings', { token }),
  bookingAction: (b: string, token: string, id: number, action: 'checkin' | 'checkout' | 'cancel') =>
    request<Booking>(b, `/api/bookings/${id}/${action}`, { method: 'POST', token }),
  extend: (b: string, token: string, id: number, minutes: number) =>
    request<Booking>(b, `/api/bookings/${id}/extend`, { method: 'POST', token, body: { minutes } }),
  demoCar: (b: string, token: string, bookingId: number, action: 'arrive' | 'leave') =>
    request<{ ok: boolean; sensor: string }>(b, '/api/demo/car', { method: 'POST', token, body: { booking_id: bookingId, action } }),
  review: (b: string, token: string, id: number, stars: number, comment: string) =>
    request<Booking>(b, `/api/bookings/${id}/review`, { method: 'POST', token, body: { stars, comment } }),
  // gazdă
  addPhoto: (b: string, token: string, spotId: number, jpegBase64: string) =>
    request<{ photos: Photo[] }>(b, `/api/spots/${spotId}/photos`, { method: 'POST', token, body: { data: jpegBase64 }, timeoutMs: 30000 }),
  removePhoto: (b: string, token: string, spotId: number, key: string) =>
    request<{ photos: Photo[] }>(b, `/api/spots/${spotId}/photos/${encodeURIComponent(key)}`, { method: 'DELETE', token }),
  orderPhotos: (b: string, token: string, spotId: number, keys: string[]) =>
    request<{ photos: Photo[] }>(b, `/api/spots/${spotId}/photos`, { method: 'PUT', token, body: { keys } }),
  mySpots: (b: string, token: string) => request<MySpot[]>(b, '/api/spots/mine', { token }),
  createSpot: (b: string, token: string, body: SpotInput) => request<Spot>(b, '/api/spots', { method: 'POST', token, body }),
  updateSpot: (b: string, token: string, id: number, body: Partial<SpotInput> & { active?: boolean }) =>
    request<Spot>(b, `/api/spots/${id}`, { method: 'PATCH', token, body }),
};
