// Harta pentru Android/iOS (react-native-maps; stil de zi cald sau de noapte bleumarin). Varianta pentru browser e în MapCanvas.web.tsx.
import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react';
import { Dimensions, Platform, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import MapView, { Marker, type MapStyleElement } from 'react-native-maps';

import { useMood, type Mood } from '@/lib/mood';
import { c, font, deepOf } from '@/lib/theme';

import { cluster, type Cluster, clusterFace, declutter, isCluster } from './mapUtil';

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
  /** Spațiu ocupat de panouri peste hartă (px). */
  padding?: { top?: number; bottom?: number; left?: number; right?: number };
  /** Zi sau noapte; implicit, starea comună a aplicației. */
  mood?: Mood;
}

// Pe hartă, nuanța spune un singur lucru: tipul locului (curte, garaj, bloc... , legenda e în filtre).
// Parcările publice nu primesc nuanță de disponibilitate: au semnul „P” albastru (ca indicatorul rutier) și
// numărul de locuri libere; una (aproape) plină se stinge în gri. Disponibilitatea se citește, nu se ghicește.
export const PIN_LINE = '#C9D1E6';
export const PIN_COLORS: Record<PinTone, { bg: string; fg: string; border: string }> = {
  ok: { bg: '#FFFFFF', fg: c.text, border: PIN_LINE },
  warn: { bg: '#FFFFFF', fg: c.text, border: PIN_LINE },
  bad: { bg: c.sunken, fg: c.sub, border: PIN_LINE },
  private: { bg: c.ink, fg: c.onInk, border: c.ink },
  dest: { bg: c.time, fg: c.onTime, border: c.time },
  muted: { bg: c.sunken, fg: c.sub, border: c.sunken },
};

/** Pastilă cu preț (sau cu numărul de locuri libere, la parcările publice) și un vârf spre loc. */
/** Culoarea punctului unei parcări publice văzute de departe și a inelului unei bule: albastru „P”, gri dacă e plină. */
export const publicMark = (tone: string) => (tone === 'bad' ? c.faint : c.brand);

/** Semnul „P” al parcărilor publice, ca pe indicatorul rutier. */
function PBadge({ dim }: { dim?: boolean }) {
  return <View style={[s.pBadge, dim && { backgroundColor: c.faint }]}><Text style={s.pBadgeText}>P</Text></View>;
}

export function PinView({ pin, mini, night }: { pin: Pin; mini?: boolean; night?: boolean }) {
  const isPublic = pin.tone === 'ok' || pin.tone === 'warn' || pin.tone === 'bad';
  const base = PIN_COLORS[pin.selected ? 'dest' : pin.tone];
  // noaptea: locurile private albe cu margine galbenă, parcările publice pe bleumarin, toate cu strălucire
  const deep = pin.tone === 'private' && !pin.selected ? deepOf(pin.dot) : undefined;
  const col = !night || pin.selected ? (deep ? { bg: deep, fg: '#FFFFFF', border: deep } : base)
    : pin.tone === 'private' ? { bg: '#FFFFFF', fg: c.brand, border: c.time }
      : isPublic ? { bg: '#0E1B42', fg: '#FFFFFF', border: base.border } : base;
  const glow = night ? { shadowColor: col.border, shadowOpacity: 0.9, shadowRadius: 8, shadowOffset: { width: 0, height: 0 } } : null;
  // de departe, parcările publice sunt doar puncte colorate după cât de libere sunt
  if (mini) return <View style={[s.mini, { backgroundColor: publicMark(pin.tone) }, night && { borderColor: '#081229' }, glow]} />;
  return (
    <View style={{ alignItems: 'center' }}>
      <View style={[s.pin, { backgroundColor: col.bg, borderColor: col.border }, pin.selected && s.pinSelected, glow]}>
        {isPublic ? <PBadge dim={pin.tone === 'bad'} /> : pin.dot ? <View style={[s.dot, { backgroundColor: pin.dot }]} /> : null}
        <Text style={[s.pinText, { color: col.fg }]}>{pin.label}</Text>
      </View>
      <View style={[s.tail, { backgroundColor: col.bg, borderColor: col.border }]} />
    </View>
  );
}

// Stil Google Maps: hartă deschisă și liniștită, fără puncte de interes, ca acele să fie singurul lucru colorat.
const gstyle = (land: string, text: string, halo: string, road: string, roadLine: string, artery: string, highway: string, water: string, park: string): MapStyleElement[] => [
  { elementType: 'geometry', stylers: [{ color: land }] },
  { elementType: 'labels.text.fill', stylers: [{ color: text }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: halo }] },
  { elementType: 'labels.icon', stylers: [{ visibility: 'off' }] },
  { featureType: 'poi', stylers: [{ visibility: 'off' }] },
  { featureType: 'poi.park', stylers: [{ visibility: 'on' }] },
  { featureType: 'poi.park', elementType: 'geometry', stylers: [{ color: park }] },
  { featureType: 'poi.park', elementType: 'labels', stylers: [{ visibility: 'off' }] },
  { featureType: 'transit', stylers: [{ visibility: 'off' }] },
  { featureType: 'road', elementType: 'geometry.fill', stylers: [{ color: road }] },
  { featureType: 'road', elementType: 'geometry.stroke', stylers: [{ color: roadLine }] },
  { featureType: 'road.arterial', elementType: 'geometry.fill', stylers: [{ color: artery }] },
  { featureType: 'road.highway', elementType: 'geometry.fill', stylers: [{ color: highway }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: water }] },
  { featureType: 'landscape.natural', elementType: 'geometry', stylers: [{ color: park }] },
  { featureType: 'administrative', elementType: 'geometry', stylers: [{ visibility: 'off' }] },
];

// Stil Google Maps fără puncte de interes, ca acele să fie ce iese în evidență.
// Ziua: verde proaspăt, apă albastru-cer, bulevarde galbene. Noaptea: bleumarin cu bulevarde chihlimbar.
export const MAP_STYLES: Record<Mood, MapStyleElement[]> = {
  day: gstyle('#F2F6EF', '#59607A', '#FFFFFF', '#FFFFFF', '#DFE5DC', '#FFD966', '#FFC23D', '#6EC3FF', '#B5E3A1'),
  night: gstyle('#0B1734', '#A9B8E0', '#081229', '#1B2B58', '#0B1734', '#B07D25', '#E5A333', '#030A1B', '#0C2B2C'),
};
export const MAP_STYLE = MAP_STYLES.day;

/**
 * Pe Android, un marker cu conținut propriu e „fotografiat” o singură dată când `tracksViewChanges` e false. Dacă
 * fotografia se face înainte ca textul să fie desenat, acul rămâne gol. Îl lăsăm să se redeseneze 0,7 s, apoi îl
 * înghețăm, ca harta să rămână fluidă cu zeci de ace.
 */
/** Bulă pentru un grup de parcări publice; atingerea apropie harta de ea. */
function ClusterMarker({ cl, night, onPress }: { cl: Cluster; night: boolean; onPress: (cl: Cluster) => void }) {
  const [tracking, setTracking] = useState(true);
  useEffect(() => {
    const t = setTimeout(() => setTracking(false), 700);
    return () => clearTimeout(t);
  }, []);
  const { label, size } = clusterFace(cl);
  const ring = publicMark(cl.tone);
  return (
    <Marker coordinate={{ latitude: cl.lat, longitude: cl.lon }} tracksViewChanges={tracking} anchor={{ x: 0.5, y: 0.5 }} zIndex={2}
      onPress={(e) => {
        e.stopPropagation();
        onPress(cl);
      }}>
      <View style={{ padding: 6 }}>
        <View style={[s.cluster, { width: size, height: size, borderRadius: size / 2, borderColor: ring },
          night && { backgroundColor: '#0E1B42', shadowColor: ring, shadowOpacity: 0.9, shadowRadius: 8 }]}>
          <Text style={[s.pinText, { color: night ? '#FFFFFF' : c.text }]}>{label}</Text>
        </View>
      </View>
    </Marker>
  );
}

function PinMarker({ pin, onPress, mini, night }: { pin: Pin; onPress?: (id: string) => void; mini?: boolean; night?: boolean }) {
  const [tracking, setTracking] = useState(true);
  useEffect(() => {
    const t = setTimeout(() => setTracking(false), 700);
    return () => clearTimeout(t);
  }, []);
  return (
    <Marker
      coordinate={{ latitude: pin.lat, longitude: pin.lon }}
      tracksViewChanges={tracking}
      anchor={{ x: 0.5, y: mini ? 0.5 : 1 }}
      zIndex={pin.selected ? 10 : pin.tone === 'dest' ? 9 : pin.tone === 'private' ? 5 : 1}
      onPress={(e) => {
        e.stopPropagation();
        onPress?.(pin.id);
      }}>
      {/* margine în jurul acului: fără ea, Android îi taie colțurile și bordura */}
      <View style={{ padding: 4 }}>
        <PinView pin={pin} mini={mini} night={night} />
      </View>
    </Marker>
  );
}

export const MapCanvas = forwardRef<MapHandle, MapProps>(function MapCanvas(
  { pins, center, delta = 0.03, showUser, interactive = true, onPinPress, onMapPress, style, pitch = 0, intro, padding, mood: moodProp },
  ref,
) {
  const shared = useMood();
  const mood = moodProp ?? shared;
  const map = useRef<MapView>(null);
  // zborul de deschidere: pornim de sus, de departe, și coborâm în perspectivă spre zona aleasă
  useEffect(() => {
    if (!intro) return;
    const t = setTimeout(() => map.current?.animateCamera({ center: { latitude: center.latitude, longitude: center.longitude }, pitch, heading: 0, zoom: Math.log2(360 / delta) - 0.4 }, { duration: 2200 }), 350);
    return () => clearTimeout(t);
    // doar la deschidere
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const [region, setRegion] = useState({ lat: center.latitude, lonDelta: delta });
  // o celulă ≈ 58 px: câte încap pe lățimea ecranului la zoom-ul curent
  // două niveluri, ca pe web: pastile pentru locurile private și ce e selectat, puncte pentru parcările publice văzute de departe
  const far = region.lonDelta > 0.012;
  const isMini = (p: Pin) => far && !p.selected && (p.tone === 'ok' || p.tone === 'warn' || p.tone === 'bad');
  const shown = useMemo(() => {
    const cell = (px: number) => region.lonDelta / (Dimensions.get('window').width / px);
    return [
      ...declutter(pins.filter((p) => !isMini(p)), cell(78), region.lat),
      // de departe, parcările publice apropiate se strâng în bule cu numărul lor
      ...cluster(pins.filter(isMini), cell(58), region.lat),
    ] as (Pin | Cluster)[];
    // isMini depinde doar de `far`, inclus prin region
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pins, region]);
  useImperativeHandle(ref, () => ({
    flyTo: (lat, lon, d = 0.012) => map.current?.animateToRegion({ latitude: lat, longitude: lon, latitudeDelta: d, longitudeDelta: d }, 450),
  }));
  return (
    <MapView
      ref={map}
      style={style}
      customMapStyle={MAP_STYLES[mood]}
      mapType={Platform.OS === 'ios' ? 'mutedStandard' : 'standard'}
      showsPointsOfInterests={false}
      userInterfaceStyle={mood === 'night' ? 'dark' : 'light'}
      initialCamera={{ center, pitch: intro ? 0 : pitch, heading: 0, zoom: intro ? 12 : Math.log2(360 / delta) - 0.4, altitude: 2000 }}
      mapPadding={{ top: padding?.top ?? 0, bottom: padding?.bottom ?? 0, left: padding?.left ?? 0, right: padding?.right ?? 0 }}
      showsBuildings
      pitchEnabled={interactive && pitch > 0}
      showsUserLocation={showUser}
      showsMyLocationButton={false}
      showsCompass={false}
      toolbarEnabled={false}
      scrollEnabled={interactive}
      zoomEnabled={interactive}
      rotateEnabled={false}
      onRegionChangeComplete={(rg) => setRegion({ lat: rg.latitude, lonDelta: rg.longitudeDelta })}
      onPress={(e) => onMapPress?.(e.nativeEvent.coordinate.latitude, e.nativeEvent.coordinate.longitude)}>
      {shown.map((p) => isCluster(p) ? (
        <ClusterMarker key={`${p.id}|${p.count}|${p.tone}|${mood}`} cl={p} night={mood === 'night'}
          onPress={(cl) => map.current?.animateToRegion({ latitude: cl.lat, longitude: cl.lon, latitudeDelta: region.lonDelta / 4, longitudeDelta: region.lonDelta / 4 }, 450)} />
      ) : (
        // cheia include eticheta: markerul e recreat doar când se schimbă ce afișează
        <PinMarker key={`${p.id}|${p.label}|${p.tone}|${p.dot ?? ''}|${p.selected ? 1 : 0}|${isMini(p) ? 1 : 0}|${mood}`} pin={p} mini={isMini(p)} night={mood === 'night'} onPress={onPinPress} />
      ))}
    </MapView>
  );
});

const s = StyleSheet.create({
  pin: { flexDirection: 'row', gap: 5, minWidth: 30, height: 28, paddingHorizontal: 9, borderRadius: 14, alignItems: 'center', justifyContent: 'center', borderWidth: 2 },
  pinSelected: { transform: [{ scale: 1.15 }] },
  pinText: { fontFamily: font.num, fontSize: 14, fontVariant: ['tabular-nums'] },
  dot: { width: 7, height: 7, borderRadius: 4 },
  pBadge: { width: 15, height: 15, borderRadius: 4, backgroundColor: c.brand, alignItems: 'center', justifyContent: 'center' },
  pBadgeText: { fontFamily: font.headBold, fontSize: 11, lineHeight: 13, color: '#FFFFFF' },
  cluster: { alignItems: 'center', justifyContent: 'center', backgroundColor: '#FFFFFF', borderWidth: 3, shadowColor: '#0B1533', shadowOpacity: 0.22, shadowRadius: 5, shadowOffset: { width: 0, height: 2 }, elevation: 4 },
  mini: { width: 13, height: 13, borderRadius: 7, borderWidth: 2.5, borderColor: '#FFFFFF' },
  tail: { width: 9, height: 9, marginTop: -6, transform: [{ rotate: '45deg' }], borderRightWidth: 2, borderBottomWidth: 2 },
});
