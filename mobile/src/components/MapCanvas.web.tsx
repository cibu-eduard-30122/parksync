// Harta pentru browser: MapLibre GL cu plăci vectoriale OpenFreeMap (gratuite, fără cheie), recolorate în
// paleta ParkSync, cu clădiri 3D, perspectivă și zboruri animate. Acele sunt elemente HTML (pastile cu preț),
// ca să arate la fel ca în restul aplicației. Pe telefon se folosește MapCanvas.tsx (react-native-maps).
import 'maplibre-gl/dist/maplibre-gl.css';

import { Map as MLMap, Marker, NavigationControl } from 'maplibre-gl';
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Text, View, type StyleProp, type ViewStyle } from 'react-native';

import { useMood, type Mood } from '@/lib/mood';
import { c, font, deepOf } from '@/lib/theme';

import { brandStyle, MAP_BG, MAP_STYLE_URL } from './mapStyle';
import { cluster, clusterFace, type Cluster, declutter, isCluster } from './mapUtil';

export type PinTone = 'ok' | 'warn' | 'bad' | 'private' | 'dest' | 'muted';

export interface Pin {
  id: string;
  lat: number;
  lon: number;
  label: string;
  tone: PinTone;
  selected?: boolean;
  /** Culoarea tipului de loc (punctul din pastilă). */
  dot?: string;
  /** Locuri libere acum, la parcările publice (bulele le adună). */
  free?: number;
}

export interface MapHandle {
  flyTo: (lat: number, lon: number, delta?: number) => void;
}

export interface MapProps {
  pins: Pin[];
  center: { latitude: number; longitude: number };
  delta?: number;
  showUser?: boolean;
  interactive?: boolean;
  onPinPress?: (id: string) => void;
  onMapPress?: (lat: number, lon: number) => void;
  style?: StyleProp<ViewStyle>;
  /** Înclinarea camerei în grade (0 = de sus). Cu înclinare, clădirile apar în 3D. */
  pitch?: number;
  /** Zbor de deschidere: de la orașul văzut de sus până la zona aleasă, în perspectivă. */
  intro?: boolean;
  /** Spațiu ocupat de panouri peste hartă (px), ca centrul să cadă în zona liberă. */
  padding?: { top?: number; bottom?: number; left?: number; right?: number };
  /** Zi sau noapte; implicit, starea comună a aplicației (ora sau butonul lună/soare). */
  mood?: Mood;
}

// Pe hartă, nuanța spune un singur lucru: tipul locului (legenda e în filtre). Parcările publice au semnul „P”
// albastru și numărul de locuri libere; una (aproape) plină se stinge în gri. (La fel ca în MapCanvas.tsx.)
export const PIN_LINE = '#C9D1E6';
export const publicMark = (tone: string) => (tone === 'bad' ? c.faint : c.brand);
export const PIN_COLORS: Record<PinTone, { bg: string; fg: string; border: string }> = {
  ok: { bg: '#FFFFFF', fg: c.text, border: PIN_LINE },
  warn: { bg: '#FFFFFF', fg: c.text, border: PIN_LINE },
  bad: { bg: c.sunken, fg: c.sub, border: PIN_LINE },
  private: { bg: c.ink, fg: c.onInk, border: c.ink },
  dest: { bg: c.time, fg: c.onTime, border: c.time },
  muted: { bg: c.sunken, fg: c.sub, border: c.sunken },
};

/** Acul ca element React (folosit în liste/legende); pe hartă se desenează ca HTML, mai jos. */
export function PinView({ pin }: { pin: Pin }) {
  const col = PIN_COLORS[pin.tone];
  return (
    <View style={{ minWidth: 30, height: 26, paddingHorizontal: 8, borderRadius: 13, alignItems: 'center', justifyContent: 'center', backgroundColor: col.bg, borderWidth: 2, borderColor: col.border }}>
      <Text style={{ fontFamily: font.num, fontSize: 14, color: col.fg }}>{pin.label}</Text>
    </View>
  );
}

const zoomOf = (delta: number) => Math.max(11, Math.min(18, Math.log2(360 / delta) - 0.4));

// stilurile acelor (o singură dată pe pagină): pastilă cu vârf, intrare cu arc, puls pentru ce e liber acum
const CSS = `
.ps-pin{cursor:pointer;filter:drop-shadow(0 3px 6px rgba(11,21,51,.22))}
.ps-pin .w{display:flex;flex-direction:column;align-items:center}
.ps-pin .b{font-family:${font.num},system-ui;font-size:14px;line-height:16px;padding:5px 9px;border-radius:999px;white-space:nowrap;
  border:2px solid;transition:transform .18s cubic-bezier(.3,1.6,.5,1),background .18s,color .18s;display:flex;gap:5px;align-items:center}
.ps-pin .t{width:8px;height:8px;margin-top:-5px;transform:rotate(45deg);border-right:2px solid;border-bottom:2px solid}
.ps-pin .d{width:7px;height:7px;border-radius:50%}
.ps-pin .p{display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:4px;background:${c.brand};color:#fff;font-family:${font.headBold},system-ui;font-size:11px;line-height:1}
.ps-pin .p.off{background:${c.faint}}
.ps-pin.in .w{animation:ps-pop .26s cubic-bezier(.23,1,.32,1) both;animation-delay:inherit}
.ps-pin:hover .b{transform:scale(1.05)}
.ps-mini{cursor:pointer;width:13px;height:13px;border-radius:50%;border:2.5px solid #fff;box-shadow:0 1px 4px rgba(11,21,51,.3)}
.ps-mini.in{animation:ps-fade .4s ease-out both}
/* grup de parcări publice: bulă albă cu inel în culoarea disponibilității și numărul lor */
.ps-cl{cursor:pointer;display:flex;align-items:center;justify-content:center;border-radius:50%;background:#fff;border:3px solid;
  font-family:${font.num},system-ui;font-size:14px;color:${c.text};box-shadow:0 2px 8px rgba(11,21,51,.22);transition:transform .15s cubic-bezier(.23,1,.32,1)}
.ps-cl:hover{transform:scale(1.08)}
.ps-cl.in{animation:ps-fade .3s ease-out both}
@keyframes ps-fade{from{opacity:0}to{opacity:1}}
/* ordinea, ca pe telefon: punctele parcărilor de departe sub bule, bulele sub acele cu preț, acul ales deasupra */
.ps-mini{z-index:0}.ps-cl{z-index:1}.ps-pin{z-index:2}.ps-pin.pv{z-index:3}
.ps-pin.sel{z-index:5}.ps-pin.sel .b{transform:scale(1.2)}
/* acul ales: două inele care se lărgesc la bază, ca ținta selectată pe o hartă „live” */
.ps-pin.sel::before,.ps-pin.sel::after{content:'';position:absolute;left:50%;bottom:-7px;width:30px;height:12px;margin-left:-15px;border-radius:50%;
  border:2px solid ${c.time};animation:ps-ring 1.8s ease-out infinite;pointer-events:none}
.ps-pin.sel::after{animation-delay:.9s}
@keyframes ps-ring{from{transform:scale(.4);opacity:.95}to{transform:scale(2.1);opacity:0}}
@keyframes ps-pop{from{opacity:0;transform:translateY(6px) scale(.85)}to{opacity:1;transform:none}}
.ps-me{width:16px;height:16px;border-radius:50%;background:${c.brand};border:3px solid #fff;box-shadow:0 0 0 0 rgba(12,30,82,.45);animation:ps-pulse 2s infinite}
@keyframes ps-pulse{0%{box-shadow:0 0 0 0 rgba(12,30,82,.4)}70%{box-shadow:0 0 0 18px rgba(12,30,82,0)}100%{box-shadow:0 0 0 0 rgba(12,30,82,0)}}
.ps-night .ps-cl{background:#0E1B42;color:#fff;box-shadow:0 0 12px 2px var(--g)}
@media (prefers-reduced-motion: reduce){.ps-cl,.ps-pin .w,.ps-mini,.ps-me,.ps-pin.sel::before,.ps-pin.sel::after{animation:none!important}}
.maplibregl-ctrl-attrib{font-size:10px;background:rgba(255,255,255,.7)!important}
/* noaptea (ca la hărțile „live”): acele strălucesc în culoarea lor pe harta bleumarin */
.ps-night .ps-pin{filter:drop-shadow(0 0 8px var(--g))}
.ps-night .ps-pin.pv .b,.ps-night .ps-pin.pv .t{background:#FFFFFF!important;color:${c.brand}!important;border-color:${c.time}!important}
.ps-night .ps-pin.pub .b,.ps-night .ps-pin.pub .t{background:#0E1B42!important;color:#FFFFFF!important}
.ps-night .ps-pin.sel .b,.ps-night .ps-pin.sel .t{background:${c.time}!important;color:${c.onTime}!important;border-color:${c.time}!important}
.ps-night .ps-mini{border-color:#081229;box-shadow:0 0 10px 2px var(--g)}
.ps-night .ps-me{background:#5B8CFF;animation-name:ps-pulse-n}
@keyframes ps-pulse-n{0%{box-shadow:0 0 0 0 rgba(91,140,255,.7)}70%{box-shadow:0 0 0 22px rgba(91,140,255,0)}100%{box-shadow:0 0 0 0 rgba(91,140,255,0)}}
.ps-night .maplibregl-ctrl-attrib{background:rgba(8,18,41,.7)!important;color:#8C9BC4}
.ps-night .maplibregl-ctrl-attrib a{color:#A9B8E0!important}
.maplibregl-ctrl-group{border-radius:12px!important;box-shadow:0 2px 10px rgba(11,21,51,.12)!important}
`;
function injectCss() {
  if (typeof document === 'undefined' || document.getElementById('ps-map-css')) return;
  const el = document.createElement('style');
  el.id = 'ps-map-css';
  el.textContent = CSS;
  document.head.appendChild(el);
}

function paintCluster(el: HTMLElement, cl: Cluster) {
  const { label, size } = clusterFace(cl);
  el.style.width = el.style.height = `${size}px`;
  el.style.borderColor = publicMark(cl.tone);
  el.style.setProperty('--g', publicMark(cl.tone));
  el.textContent = label;
  el.setAttribute('aria-label', `${label} locuri libere în ${cl.count} parcări publice`);
}

function paintPin(el: HTMLElement, pin: Pin) {
  const base = PIN_COLORS[pin.selected ? 'dest' : pin.tone];
  // ziua, fiecare loc privat are culoarea adâncă a tipului său (curte, garaj, bloc...): harta devine colorată
  const deep = pin.tone === 'private' && !pin.selected ? deepOf(pin.dot) : undefined;
  const col = deep ? { bg: deep, fg: '#FFFFFF', border: deep } : base;
  // marker > .w (animat; transformul markerului e al MapLibre) > .b (pastila) + .t (vârful)
  const w = el.firstElementChild as HTMLElement;
  const b = w.firstElementChild as HTMLElement, t = w.lastElementChild as HTMLElement;
  b.style.background = col.bg;
  b.style.color = col.fg;
  b.style.borderColor = col.border;
  t.style.background = col.bg;
  t.style.borderColor = col.border;
  const isPublic = pin.tone === 'ok' || pin.tone === 'warn' || pin.tone === 'bad';
  // parcările publice: semnul „P” (gri dacă e plină), apoi numărul de locuri libere; locurile gazdelor: punctul tipului
  b.innerHTML = isPublic ? `<span class="p${pin.tone === 'bad' ? ' off' : ''}">P</span>${pin.label}`
    : pin.dot ? `<span class="d" style="background:${pin.dot}"></span>${pin.label}` : pin.label;
  el.classList.toggle('sel', Boolean(pin.selected));
  el.classList.toggle('pub', isPublic);
  el.classList.toggle('pv', pin.tone === 'private');
  el.style.setProperty('--g', pin.selected ? 'rgba(255,184,28,.8)' : pin.tone === 'private' ? (pin.dot ?? 'rgba(255,184,28,.75)') : col.border);
}

export const MapCanvas = forwardRef<MapHandle, MapProps>(function MapCanvas(
  { pins, center, delta = 0.03, showUser, interactive = true, onPinPress, onMapPress, style, pitch = 0, intro, padding, mood: moodProp },
  ref,
) {
  const shared = useMood();
  const mood = moodProp ?? shared;
  const moodRef = useRef(mood);
  const host = useRef<HTMLElement | null>(null);
  const map = useRef<MLMap | null>(null);
  const markers = useRef(new Map<string, { m: Marker; key: string }>());
  const me = useRef<Marker | null>(null);
  const cb = useRef({ onPinPress, onMapPress });
  useEffect(() => {
    cb.current = { onPinPress, onMapPress };
  }, [onPinPress, onMapPress]);
  // cu zbor de deschidere, harta pornește de departe (zoom 11,2): rărim acele pentru zoom-ul real, nu pentru țintă
  const [zoom, setZoom] = useState(intro ? 11.2 : zoomOf(delta));
  const [loaded, setLoaded] = useState(false);

  useImperativeHandle(ref, () => ({
    flyTo: (lat, lon, d = 0.012) => map.current?.flyTo({ center: [lon, lat], zoom: zoomOf(d), pitch: map.current.getPitch(), speed: 1.1, curve: 1.4, essential: true }),
  }));

  // creare o singură dată
  useEffect(() => {
    injectCss();
    const el = host.current;
    if (!el) return;
    const target = { center: [center.longitude, center.latitude] as [number, number], zoom: zoomOf(delta), pitch, bearing: intro ? -12 : 0 };
    const m = new MLMap({
      container: el,
      style: MAP_STYLE_URL,
      ...(intro ? { center: target.center, zoom: 11.2, pitch: 0, bearing: 0 } : target),
      interactive,
      attributionControl: { compact: true },
      maxPitch: 70,
      fadeDuration: 150,
    });
    map.current = m;
    if (interactive) m.addControl(new NavigationControl({ showCompass: pitch > 0, visualizePitch: true }), 'bottom-right');
    m.on('load', () => {
      brandStyle(m, { mood: moodRef.current });
      setLoaded(true);
      if (intro) m.flyTo({ ...target, duration: 2600, curve: 1.3, easing: (t: number) => 1 - Math.pow(1 - t, 3), essential: true });
    });
    m.on('zoomend', () => setZoom(m.getZoom()));
    m.on('click', (e: { lngLat: { lat: number; lng: number } }) => cb.current.onMapPress?.(e.lngLat.lat, e.lngLat.lng));
    const ro = new ResizeObserver(() => m.resize());
    ro.observe(el);
    const all = markers.current;
    return () => {
      ro.disconnect();
      all.clear();
      m.remove();
      map.current = null;
    };
    // harta se creează o dată; schimbările de centru trec prin flyTo
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // zi/noapte: recolorăm harta pe loc și comutăm stilul acelor (clasa de pe container)
  useEffect(() => {
    moodRef.current = mood;
    host.current?.classList.toggle('ps-night', mood === 'night');
    if (map.current && loaded) brandStyle(map.current, { mood });
  }, [mood, loaded]);

  useEffect(() => {
    map.current?.setPadding({ top: padding?.top ?? 0, bottom: padding?.bottom ?? 0, left: padding?.left ?? 0, right: padding?.right ?? 0 });
  }, [padding?.top, padding?.bottom, padding?.left, padding?.right]);

  // centrul se poate schimba din afară (altă căutare): zburăm acolo
  useEffect(() => {
    const m = map.current;
    if (!m || !loaded) return;
    const cur = m.getCenter();
    if (Math.abs(cur.lat - center.latitude) + Math.abs(cur.lng - center.longitude) > 0.002) {
      m.flyTo({ center: [center.longitude, center.latitude], zoom: zoomOf(delta), speed: 1.2, essential: true });
    }
  }, [center.latitude, center.longitude, delta, loaded]);

  // acele: le adăugăm/actualizăm/ștergem după id, ca să nu clipească la fiecare reîmprospătare
  useEffect(() => {
    const m = map.current;
    if (!m) return;
    // două niveluri: pastile (locurile private, ce e selectat și, de aproape, parcările publice) și puncte mici
    // (parcările publice văzute de departe); fiecare nivel e rărit separat, ca harta să nu se aglomereze
    const cell = (px: number) => (px * 360) / (512 * 2 ** zoom);
    const isMini = (p: Pin) => !p.selected && zoom < 15 && (p.tone === 'ok' || p.tone === 'warn' || p.tone === 'bad');
    const shown: (Pin | Cluster)[] = [
      ...declutter(pins.filter((p) => !isMini(p)), cell(78), center.latitude),
      // de departe, parcările publice apropiate se strâng în bule cu numărul lor
      ...cluster(pins.filter(isMini), cell(58), center.latitude),
    ];
    const seen = new Set<string>();
    let fresh = 0;
    for (const p of shown) {
      seen.add(p.id);
      const kind = isCluster(p) ? 'c' : isMini(p) ? 'm' : 'p';
      const key = isCluster(p) ? `${p.count}|${p.tone}|${p.lat}|${p.lon}|c`
        : `${p.label}|${p.tone}|${p.dot ?? ''}|${p.selected ? 1 : 0}|${p.lat}|${p.lon}|${kind}`;
      const have = markers.current.get(p.id);
      if (have && have.key.endsWith(`|${kind}`)) {
        if (have.key !== key) {
          if (isCluster(p)) paintCluster(have.m.getElement(), p);
          else if (kind === 'p') paintPin(have.m.getElement(), p);
          have.m.setLngLat([p.lon, p.lat]);
          have.key = key;
        }
        continue;
      }
      have?.m.remove();
      const el = document.createElement('div');
      if (isCluster(p)) {
        el.className = 'ps-cl in';
        paintCluster(el, p);
      } else if (kind === 'm') {
        el.className = 'ps-mini in';
        el.style.background = publicMark(p.tone);
        el.style.setProperty('--g', publicMark(p.tone));
      } else {
        el.className = 'ps-pin in';
        el.innerHTML = '<div class="w"><div class="b"></div><div class="t"></div></div>';
        paintPin(el, p);
      }
      // eșalonare scurtă (≤ 240 ms în total), doar pentru primele ace; restul apar odată cu ultimul
      el.style.animationDelay = `${Math.min(fresh++ * 30, 240)}ms`;
      el.addEventListener('click', (e) => {
        e.stopPropagation();
        // o bulă se deschide apropiind harta de ea; un ac își anunță ecranul
        if (isCluster(p)) m.easeTo({ center: [p.lon, p.lat], zoom: Math.min(16, m.getZoom() + 2), duration: 500, essential: true });
        else cb.current.onPinPress?.(p.id);
      });
      const mk = new Marker({ element: el, anchor: kind === 'p' ? 'bottom' : 'center' }).setLngLat([p.lon, p.lat]).addTo(m);
      markers.current.set(p.id, { m: mk, key });
    }
    for (const [id, v] of markers.current) {
      if (!seen.has(id)) {
        v.m.remove();
        markers.current.delete(id);
      }
    }
  }, [pins, zoom, center.latitude]);

  // poziția ta: un punct bleumarin care pulsează
  useEffect(() => {
    const m = map.current;
    if (!m) return;
    if (showUser && !me.current) {
      const el = document.createElement('div');
      el.className = 'ps-me';
      me.current = new Marker({ element: el }).setLngLat([center.longitude, center.latitude]).addTo(m);
    } else if (!showUser && me.current) {
      me.current.remove();
      me.current = null;
    }
  }, [showUser, center.latitude, center.longitude]);

  // MapLibre își pune propriul `position: relative` pe container, așa că harta stă într-un View interior
  // care umple exteriorul (cel cu stilul primit, de obicei absolut). Ref-ul unui View e chiar elementul DOM.
  return (
    <View style={[{ overflow: 'hidden', backgroundColor: MAP_BG[mood] }, style]}>
      <View ref={(n) => { host.current = n as unknown as HTMLElement | null; }} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }} />
    </View>
  );
});
