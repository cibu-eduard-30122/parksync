// Starea globală a aplicației: adresa serverului, parcările (actualizate prin WebSocket), poziția, favoritele.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Location from 'expo-location';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import { api, defaultBaseUrl, wsUrl, type Lot, type Summary, type WsMessage } from './api';
import { haversineM } from './format';

const KEY_BASE = 'parksync.baseUrl';
const KEY_FAVS = 'parksync.favorites';
/** Piața Unirii: folosită când utilizatorul nu dă acces la locație. */
export const CLUJ_CENTER = { latitude: 46.77, longitude: 23.5895 };

export type Conn = 'connecting' | 'online' | 'offline';

interface Ctx {
  baseUrl: string;
  setBaseUrl: (url: string) => Promise<void>;
  conn: Conn;
  error: string | null;
  lots: Lot[];
  lotsById: Record<string, Lot>;
  summary: Summary | null;
  position: { latitude: number; longitude: number };
  locationGranted: boolean;
  refreshLocation: () => Promise<void>;
  favorites: string[];
  toggleFavorite: (id: string) => void;
  reload: () => void;
}

const ParkSyncContext = createContext<Ctx | null>(null);

/** Cere permisiunea și citește poziția; nu atinge starea React (ca efectele să nu facă setState sincron). */
async function readLocation(): Promise<{ granted: boolean; coords?: { latitude: number; longitude: number } }> {
  try {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return { granted: false };
    const loc = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
    return { granted: true, coords: { latitude: loc.coords.latitude, longitude: loc.coords.longitude } };
  } catch {
    return { granted: false };
  }
}

export function ParkSyncProvider({ children }: { children: ReactNode }) {
  const [baseUrl, setBase] = useState<string | null>(null);
  const [conn, setConn] = useState<Conn>('connecting');
  const [error, setError] = useState<string | null>(null);
  const [lotsById, setLotsById] = useState<Record<string, Lot>>({});
  const [summary, setSummary] = useState<Summary | null>(null);
  const [position, setPosition] = useState(CLUJ_CENTER);
  const [locationGranted, setLocationGranted] = useState(false);
  const [favorites, setFavorites] = useState<string[]>([]);
  const [epoch, setEpoch] = useState(0);
  const wsRef = useRef<WebSocket | null>(null);

  // setări salvate
  useEffect(() => {
    (async () => {
      const [b, f] = await Promise.all([AsyncStorage.getItem(KEY_BASE), AsyncStorage.getItem(KEY_FAVS)]);
      setBase(b || defaultBaseUrl());
      if (f) setFavorites(JSON.parse(f) as string[]);
    })();
  }, []);

  const applyLocation = useCallback((r: Awaited<ReturnType<typeof readLocation>>) => {
    setLocationGranted(r.granted);
    if (r.coords) setPosition(r.coords);
  }, []);

  const refreshLocation = useCallback(async () => applyLocation(await readLocation()), [applyLocation]);

  useEffect(() => {
    let alive = true;
    readLocation().then((r) => alive && applyLocation(r));
    return () => {
      alive = false;
    };
  }, [applyLocation]);

  // date: încărcare inițială prin REST, apoi actualizări prin WebSocket (cu reconectare)
  useEffect(() => {
    if (!baseUrl) return;
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout> | undefined;

    const connect = async () => {
      setConn('connecting');
      try {
        const [lots, sum] = await Promise.all([api.lots(baseUrl), api.summary(baseUrl)]);
        if (cancelled) return;
        setLotsById(Object.fromEntries(lots.map((l) => [l.id, l])));
        setSummary(sum);
        setError(null);
      } catch {
        if (cancelled) return;
        setConn('offline');
        setError(`Nu mă pot conecta la ${baseUrl}. Verifică adresa din Setări și că telefonul e în aceeași rețea Wi-Fi cu laptopul.`);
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
      if (retry) clearTimeout(retry);
      wsRef.current?.close();
    };
  }, [baseUrl, epoch]);

  const setBaseUrl = useCallback(async (url: string) => {
    const clean = url.trim().replace(/\/$/, '');
    await AsyncStorage.setItem(KEY_BASE, clean);
    setLotsById({});
    setSummary(null);
    setBase(clean);
  }, []);

  const toggleFavorite = useCallback((id: string) => {
    setFavorites((prev) => {
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id];
      AsyncStorage.setItem(KEY_FAVS, JSON.stringify(next));
      return next;
    });
  }, []);

  // distanța față de utilizator se calculează local, ca lista să nu depindă de server când te miști
  const lots = useMemo(
    () =>
      Object.values(lotsById)
        .map((l) => ({ ...l, dist_m: haversineM(position.latitude, position.longitude, l.lat, l.lon) }))
        .sort((a, b) => a.dist_m - b.dist_m),
    [lotsById, position],
  );

  const value: Ctx = {
    baseUrl: baseUrl ?? '',
    setBaseUrl,
    conn,
    error,
    lots,
    lotsById,
    summary,
    position,
    locationGranted,
    refreshLocation,
    favorites,
    toggleFavorite,
    reload: () => setEpoch((e) => e + 1),
  };
  return <ParkSyncContext.Provider value={value}>{children}</ParkSyncContext.Provider>;
}

export function useParkSync(): Ctx {
  const ctx = useContext(ParkSyncContext);
  if (!ctx) throw new Error('useParkSync trebuie folosit în ParkSyncProvider');
  return ctx;
}

/** Cea mai apropiată parcare cu cel puțin `minFree` locuri libere. */
export function nearestFree(lots: Lot[], minFree = 3): Lot | undefined {
  return lots.find((l) => l.live && l.free >= minFree);
}
