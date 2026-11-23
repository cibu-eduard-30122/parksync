// Starea aplicației: adresa serverului, sesiunea utilizatorului, parcările publice (WebSocket),
// locurile private disponibile și poziția.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Location from 'expo-location';
import * as SecureStore from 'expo-secure-store';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Platform } from 'react-native';

import { api, ApiError, defaultBaseUrl, wsUrl, type Lot, type MarketPin, type Summary, type User, type WsMessage } from './api';
import { haversineM } from './format';

const KEY_BASE = 'parksync.baseUrl';
const KEY_TOKEN = 'parksync.token';
const KEY_MODE = 'parksync.mode';
/** Piața Unirii: folosită când utilizatorul nu dă acces la locație. */
export const CLUJ_CENTER = { latitude: 46.7694, longitude: 23.5899 };

export type Conn = 'connecting' | 'online' | 'offline';
/** Ca la Airbnb: aceeași aplicație, două interfețe. Șoferul caută și plătește; gazda își administrează locurile. */
export type Mode = 'driver' | 'host';
export interface LatLng {
  latitude: number;
  longitude: number;
}

// Tokenul de sesiune stă în Keystore-ul Android (SecureStore); pe web, doar pentru previzualizare, în localStorage.
const tokenStore = {
  get: async (): Promise<string | null> =>
    Platform.OS === 'web' ? (typeof localStorage !== 'undefined' ? localStorage.getItem(KEY_TOKEN) : null) : SecureStore.getItemAsync(KEY_TOKEN),
  set: async (v: string | null): Promise<void> => {
    if (Platform.OS === 'web') {
      if (typeof localStorage === 'undefined') return;
      if (v) localStorage.setItem(KEY_TOKEN, v);
      else localStorage.removeItem(KEY_TOKEN);
    } else if (v) await SecureStore.setItemAsync(KEY_TOKEN, v);
    else await SecureStore.deleteItemAsync(KEY_TOKEN);
  },
};

interface Ctx {
  ready: boolean;
  baseUrl: string;
  setBaseUrl: (url: string) => Promise<void>;
  conn: Conn;
  error: string | null;
  reload: () => void;
  // sesiune
  user: User | null;
  token: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (name: string, email: string, password: string, plate: string) => Promise<void>;
  signInDemo: () => Promise<void>;
  signOut: () => Promise<void>;
  refreshUser: () => Promise<void>;
  setUser: (u: User) => void;
  mode: Mode;
  setMode: (m: Mode) => void;
  // date
  lots: Lot[];
  summary: Summary | null;
  pins: MarketPin[];
  position: LatLng;
  locationGranted: boolean;
  refreshLocation: () => Promise<LatLng>;
}

const ParkSyncContext = createContext<Ctx | null>(null);

async function readLocation(): Promise<{ granted: boolean; coords?: LatLng }> {
  try {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return { granted: false };
    const loc = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
    // în afara Clujului (ex. previzualizare de pe alt calculator) rămânem pe centrul orașului
    const inCluj = Math.abs(loc.coords.latitude - CLUJ_CENTER.latitude) < 0.12 && Math.abs(loc.coords.longitude - CLUJ_CENTER.longitude) < 0.2;
    return { granted: true, coords: inCluj ? { latitude: loc.coords.latitude, longitude: loc.coords.longitude } : undefined };
  } catch {
    return { granted: false };
  }
}

export function ParkSyncProvider({ children }: { children: ReactNode }) {
  const [baseUrl, setBase] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [conn, setConn] = useState<Conn>('connecting');
  const [error, setError] = useState<string | null>(null);
  const [lotsById, setLotsById] = useState<Record<string, Lot>>({});
  const [summary, setSummary] = useState<Summary | null>(null);
  const [pins, setPins] = useState<MarketPin[]>([]);
  const [position, setPosition] = useState<LatLng>(CLUJ_CENTER);
  const [locationGranted, setLocationGranted] = useState(false);
  const [epoch, setEpoch] = useState(0);
  const [mode, setModeState] = useState<Mode>('driver');
  const wsRef = useRef<WebSocket | null>(null);

  // pornire: adresa salvată + sesiunea salvată
  useEffect(() => {
    let alive = true;
    (async () => {
      const [b, t, m] = await Promise.all([AsyncStorage.getItem(KEY_BASE), tokenStore.get().catch(() => null),
        AsyncStorage.getItem(KEY_MODE).catch(() => null)]);
      const base = b || defaultBaseUrl();
      let u: User | null = null;
      if (t) {
        try {
          u = await api.me(base, t);
        } catch (e) {
          if (e instanceof ApiError && e.status === 401) await tokenStore.set(null);   // sesiune expirată
        }
      }
      if (!alive) return;
      setBase(base);
      setToken(u ? t : null);
      setUser(u);
      if (m === 'host' && u) setModeState('host');
      setReady(true);
    })();
    return () => {
      alive = false;
    };
  }, []);

  const refreshLocation = useCallback(async () => {
    const r = await readLocation();
    setLocationGranted(r.granted);
    if (r.coords) setPosition(r.coords);
    return r.coords ?? CLUJ_CENTER;
  }, []);

  useEffect(() => {
    let alive = true;
    readLocation().then((r) => {
      if (!alive) return;
      setLocationGranted(r.granted);
      if (r.coords) setPosition(r.coords);
    });
    return () => {
      alive = false;
    };
  }, []);

  // parcări publice: REST la pornire, apoi WebSocket cu reconectare; locuri private: la 30 s
  useEffect(() => {
    if (!baseUrl) return;
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const loadPins = () => api.marketPins(baseUrl).then((p) => !cancelled && setPins(p), () => undefined);
    const pinTimer = setInterval(loadPins, 30000);

    const connect = async () => {
      setConn('connecting');
      try {
        const [lots, sum] = await Promise.all([api.lots(baseUrl), api.summary(baseUrl)]);
        if (cancelled) return;
        setLotsById(Object.fromEntries(lots.map((l) => [l.id, l])));
        setSummary(sum);
        setError(null);
        loadPins();
      } catch {
        if (cancelled) return;
        setConn('offline');
        setError(`Nu găsesc serverul la ${baseUrl}.`);
        retry = setTimeout(connect, 5000);
        return;
      }
      const ws = new WebSocket(wsUrl(baseUrl));
      wsRef.current = ws;
      ws.onopen = () => !cancelled && setConn('online');
      ws.onmessage = (ev) => {
        const msg = JSON.parse(String(ev.data)) as WsMessage;
        if (msg.summary) setSummary(msg.summary);
        const ids = Object.keys(msg.lots);
        if (!ids.length) return;
        setLotsById((prev) => {
          const next = { ...prev };
          for (const id of ids) if (next[id]) next[id] = { ...next[id], ...msg.lots[id] };
          return next;
        });
      };
      ws.onclose = () => {
        if (cancelled) return;
        setConn('offline');
        retry = setTimeout(connect, 3000);
      };
      ws.onerror = () => ws.close();
    };
    connect();
    return () => {
      cancelled = true;
      clearInterval(pinTimer);
      if (retry) clearTimeout(retry);
      wsRef.current?.close();
    };
  }, [baseUrl, epoch]);

  const adopt = useCallback(async (r: { token: string; user: User }) => {
    await tokenStore.set(r.token);
    setToken(r.token);
    setUser(r.user);
  }, []);

  const base = baseUrl ?? '';
  const signIn = useCallback(async (email: string, password: string) => adopt(await api.login(base, { email, password })), [adopt, base]);
  const signUp = useCallback(
    async (name: string, email: string, password: string, plate: string) => adopt(await api.register(base, { name, email, password, plate })),
    [adopt, base],
  );
  const signInDemo = useCallback(async () => adopt(await api.demo(base)), [adopt, base]);
  const signOut = useCallback(async () => {
    if (token) api.logout(base, token).catch(() => undefined);
    await tokenStore.set(null);
    setToken(null);
    setUser(null);
    setModeState('driver');
  }, [base, token]);
  const refreshUser = useCallback(async () => {
    if (token) setUser(await api.me(base, token));
  }, [base, token]);

  const setMode = useCallback((m: Mode) => {
    setModeState(m);
    AsyncStorage.setItem(KEY_MODE, m).catch(() => undefined);
  }, []);

  const setBaseUrl = useCallback(async (url: string) => {
    const clean = url.trim().replace(/\/$/, '');
    await AsyncStorage.setItem(KEY_BASE, clean);
    await tokenStore.set(null);          // sesiunea aparține serverului vechi
    setToken(null);
    setUser(null);
    setLotsById({});
    setSummary(null);
    setPins([]);
    setBase(clean);
  }, []);

  const lots = useMemo(
    () =>
      Object.values(lotsById)
        .map((l) => ({ ...l, dist_m: haversineM(position.latitude, position.longitude, l.lat, l.lon) }))
        .sort((a, b) => a.dist_m - b.dist_m),
    [lotsById, position],
  );

  const value: Ctx = {
    ready, baseUrl: base, setBaseUrl, conn, error, reload: () => setEpoch((e) => e + 1),
    user, token, signIn, signUp, signInDemo, signOut, refreshUser, setUser, mode: user ? mode : 'driver', setMode,
    lots, summary, pins, position, locationGranted, refreshLocation,
  };
  return <ParkSyncContext.Provider value={value}>{children}</ParkSyncContext.Provider>;
}

export function useParkSync(): Ctx {
  const ctx = useContext(ParkSyncContext);
  if (!ctx) throw new Error('useParkSync trebuie folosit în ParkSyncProvider');
  return ctx;
}
