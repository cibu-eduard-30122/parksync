// Harta pentru Android/iOS (react-native-maps, cu stil întunecat). Varianta pentru browser e în MapCanvas.web.tsx.
import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react';
import { Dimensions, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import MapView, { Marker } from 'react-native-maps';

import { c, font } from '@/lib/theme';

import { declutter } from './mapUtil';

export type PinTone = 'ok' | 'warn' | 'bad' | 'private' | 'dest' | 'muted';

export interface Pin {
  id: string;
  lat: number;
  lon: number;
  label: string;
  tone: PinTone;
  selected?: boolean;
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
}

export const PIN_COLORS: Record<PinTone, { bg: string; fg: string; border: string }> = {
  ok: { bg: c.ok, fg: '#FFFFFF', border: '#FFFFFF' },
  warn: { bg: c.warn, fg: '#FFFFFF', border: '#FFFFFF' },
  bad: { bg: c.bad, fg: '#FFFFFF', border: '#FFFFFF' },
  private: { bg: c.ink, fg: c.onInk, border: '#FFFFFF' },
  dest: { bg: c.time, fg: c.onTime, border: '#FFFFFF' },
  muted: { bg: c.sunken, fg: c.sub, border: '#FFFFFF' },
};

export function PinView({ pin }: { pin: Pin }) {
  const col = PIN_COLORS[pin.tone];
  return (
    <View style={[s.pin, { backgroundColor: col.bg, borderColor: col.border }, pin.tone === 'private' && s.pinPrivate, pin.selected && s.pinSelected]}>
      <Text style={[s.pinText, { color: col.fg }]}>{pin.label}</Text>
    </View>
  );
}

// Stil Google Maps: hartă deschisă și liniștită, fără puncte de interes, ca acele să fie singurul lucru colorat.
const MAP_STYLE = [
  { elementType: 'geometry', stylers: [{ color: '#EEF1F6' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#6B7590' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#FFFFFF' }] },
  { elementType: 'labels.icon', stylers: [{ visibility: 'off' }] },
  { featureType: 'poi', stylers: [{ visibility: 'off' }] },
  { featureType: 'transit', stylers: [{ visibility: 'off' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#FFFFFF' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#DCE2EE' }] },
  { featureType: 'road', elementType: 'geometry.stroke', stylers: [{ color: '#E2E6EF' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#CFDDF2' }] },
  { featureType: 'landscape.natural', elementType: 'geometry', stylers: [{ color: '#E7EDE9' }] },
  { featureType: 'administrative', elementType: 'geometry', stylers: [{ visibility: 'off' }] },
];

/**
 * Pe Android, un marker cu conținut propriu e „fotografiat” o singură dată când `tracksViewChanges` e false. Dacă
 * fotografia se face înainte ca textul să fie desenat, acul rămâne gol. Îl lăsăm să se redeseneze 0,7 s, apoi îl
 * înghețăm, ca harta să rămână fluidă cu zeci de ace.
 */
function PinMarker({ pin, onPress }: { pin: Pin; onPress?: (id: string) => void }) {
  const [tracking, setTracking] = useState(true);
  useEffect(() => {
    const t = setTimeout(() => setTracking(false), 700);
    return () => clearTimeout(t);
  }, []);
  return (
    <Marker
      coordinate={{ latitude: pin.lat, longitude: pin.lon }}
      tracksViewChanges={tracking}
      anchor={{ x: 0.5, y: 0.5 }}
      zIndex={pin.selected ? 10 : pin.tone === 'dest' ? 9 : pin.tone === 'private' ? 5 : 1}
      onPress={(e) => {
        e.stopPropagation();
        onPress?.(pin.id);
      }}>
      {/* margine în jurul acului: fără ea, Android îi taie colțurile și bordura */}
      <View style={{ padding: 4 }}>
        <PinView pin={pin} />
      </View>
    </Marker>
  );
}

export const MapCanvas = forwardRef<MapHandle, MapProps>(function MapCanvas(
  { pins, center, delta = 0.03, showUser, interactive = true, onPinPress, onMapPress, style },
  ref,
) {
  const map = useRef<MapView>(null);
  const [region, setRegion] = useState({ lat: center.latitude, lonDelta: delta });
  // o celulă ≈ 58 px: câte încap pe lățimea ecranului la zoom-ul curent
  const shown = useMemo(
    () => declutter(pins, region.lonDelta / (Dimensions.get('window').width / 58), region.lat),
    [pins, region],
  );
  useImperativeHandle(ref, () => ({
    flyTo: (lat, lon, d = 0.012) => map.current?.animateToRegion({ latitude: lat, longitude: lon, latitudeDelta: d, longitudeDelta: d }, 450),
  }));
  return (
    <MapView
      ref={map}
      style={style}
      customMapStyle={MAP_STYLE}
      userInterfaceStyle="light"
      initialRegion={{ ...center, latitudeDelta: delta, longitudeDelta: delta }}
      showsUserLocation={showUser}
      showsMyLocationButton={false}
      showsCompass={false}
      toolbarEnabled={false}
      scrollEnabled={interactive}
      zoomEnabled={interactive}
      rotateEnabled={false}
      pitchEnabled={false}
      onRegionChangeComplete={(rg) => setRegion({ lat: rg.latitude, lonDelta: rg.longitudeDelta })}
      onPress={(e) => onMapPress?.(e.nativeEvent.coordinate.latitude, e.nativeEvent.coordinate.longitude)}>
      {shown.map((p) => (
        // cheia include eticheta: markerul e recreat doar când se schimbă ce afișează
        <PinMarker key={`${p.id}|${p.label}|${p.tone}|${p.selected ? 1 : 0}`} pin={p} onPress={onPinPress} />
      ))}
    </MapView>
  );
});

const s = StyleSheet.create({
  pin: { minWidth: 30, height: 26, paddingHorizontal: 7, borderRadius: 13, alignItems: 'center', justifyContent: 'center', borderWidth: 2 },
  pinPrivate: { borderRadius: 7 },
  pinSelected: { transform: [{ scale: 1.18 }], borderColor: c.time },
  pinText: { fontFamily: font.num, fontSize: 14, fontVariant: ['tabular-nums'] },
});
