// Harta pentru browser (previzualizare): plăci raster întunecate + ace poziționate cu proiecția Web Mercator.
// Suportă tragere și zoom din butoane. Pe telefon se folosește MapCanvas.tsx (react-native-maps).
import { forwardRef, useImperativeHandle, useMemo, useState } from 'react';
import { Image, PanResponder, Pressable, StyleSheet, Text, View, type ImageStyle, type StyleProp, type ViewStyle } from 'react-native';

import { c, font, lift } from '@/lib/theme';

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

const TILE = 256;
// plăcile OSM sunt destul de colorate; le estompăm, ca acele să fie singurul lucru colorat de pe hartă
const DARKEN = { filter: 'grayscale(0.6) brightness(1.05) contrast(0.94)' } as unknown as ImageStyle;
const worldX = (lon: number, z: number) => ((lon + 180) / 360) * TILE * 2 ** z;
const worldY = (lat: number, z: number) => {
  const rad = (lat * Math.PI) / 180;
  return ((1 - Math.log(Math.tan(rad) + 1 / Math.cos(rad)) / Math.PI) / 2) * TILE * 2 ** z;
};
const lonOf = (x: number, z: number) => (x / (TILE * 2 ** z)) * 360 - 180;
const latOf = (y: number, z: number) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / (TILE * 2 ** z)))) * 180) / Math.PI;
const zoomOf = (delta: number) => Math.max(11, Math.min(18, Math.round(Math.log2(360 / delta) - 0.6)));

export const MapCanvas = forwardRef<MapHandle, MapProps>(function MapCanvas(
  { pins, center, delta = 0.03, interactive = true, onPinPress, onMapPress, style },
  ref,
) {
  // `from` = poziția de la începutul tragerii; ținută în aceeași stare, ca gestul să nu depindă de ref-uri
  const [view, setView] = useState<{ lat: number; lon: number; z: number; from: { lat: number; lon: number } | null }>(
    { lat: center.latitude, lon: center.longitude, z: zoomOf(delta), from: null });
  const [size, setSize] = useState({ w: 0, h: 0 });

  useImperativeHandle(ref, () => ({
    flyTo: (lat, lon, d = 0.012) => setView({ lat, lon, z: zoomOf(d), from: null }),
  }));

  const pan = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => interactive && Math.abs(g.dx) + Math.abs(g.dy) > 6,
        onPanResponderGrant: () => setView((v) => ({ ...v, from: { lat: v.lat, lon: v.lon } })),
        onPanResponderMove: (_, g) =>
          setView((v) => (v.from ? { ...v, lon: lonOf(worldX(v.from.lon, v.z) - g.dx, v.z), lat: latOf(worldY(v.from.lat, v.z) - g.dy, v.z) } : v)),
        onPanResponderRelease: () => setView((v) => ({ ...v, from: null })),
      }),
    [interactive],
  );

  const cx = worldX(view.lon, view.z), cy = worldY(view.lat, view.z);
  const left = Math.round(cx - size.w / 2), top = Math.round(cy - size.h / 2);     // întregi: fără rosturi între plăci
  const tiles: { key: string; x: number; y: number; uri: string }[] = [];
  if (size.w > 0) {
    for (let tx = Math.floor(left / TILE); tx <= Math.floor((left + size.w) / TILE); tx++) {
      for (let ty = Math.floor(top / TILE); ty <= Math.floor((top + size.h) / TILE); ty++) {
        tiles.push({ key: `${view.z}/${tx}/${ty}`, x: tx * TILE - left, y: ty * TILE - top,
          uri: `https://tile.openstreetmap.org/${view.z}/${tx}/${ty}.png` });
      }
    }
  }
  const lonCell = (58 * 360) / (TILE * 2 ** view.z);                    // ~58 px de ecran
  const sorted = declutter(pins, lonCell, view.lat).sort((a, b) => Number(a.selected ?? false) - Number(b.selected ?? false));

  return (
    <View style={[style, { overflow: 'hidden', backgroundColor: '#EEF1F6' }]} onLayout={(e) => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })} {...pan.panHandlers}>
      <Pressable style={StyleSheet.absoluteFill} onPress={(e) => {
        const { locationX, locationY } = e.nativeEvent;
        onMapPress?.(latOf(top + locationY, view.z), lonOf(left + locationX, view.z));
      }}>
        {tiles.map((t) => (
          <Image key={t.key} source={{ uri: t.uri }} style={[{ position: 'absolute', left: t.x, top: t.y, width: TILE + 1, height: TILE + 1 }, DARKEN]} />
        ))}
      </Pressable>
      {sorted.map((p) => {
        const x = worldX(p.lon, view.z) - left, y = worldY(p.lat, view.z) - top;
        if (x < -40 || y < -40 || x > size.w + 40 || y > size.h + 40) return null;
        return (
          <Pressable key={p.id} onPress={() => onPinPress?.(p.id)} style={{ position: 'absolute', left: x, top: y, transform: [{ translateX: '-50%' }, { translateY: '-50%' }] }}>
            <PinView pin={p} />
          </Pressable>
        );
      })}
      {interactive ? (
        <View style={s.zoom}>
          <Pressable style={s.zoomBtn} onPress={() => setView((v) => ({ ...v, z: Math.min(18, v.z + 1) }))}><Text style={s.zoomText}>+</Text></Pressable>
          <Pressable style={s.zoomBtn} onPress={() => setView((v) => ({ ...v, z: Math.max(11, v.z - 1) }))}><Text style={s.zoomText}>−</Text></Pressable>
        </View>
      ) : null}
      <Text style={s.attr}>© OpenStreetMap contributors</Text>
    </View>
  );
});

const s = StyleSheet.create({
  pin: { minWidth: 30, height: 26, paddingHorizontal: 7, borderRadius: 13, alignItems: 'center', justifyContent: 'center', borderWidth: 2 },
  pinPrivate: { borderRadius: 7 },
  pinSelected: { transform: [{ scale: 1.18 }], borderColor: c.time },
  pinText: { fontFamily: font.num, fontSize: 14, fontVariant: ['tabular-nums'] },
  zoom: { position: 'absolute', right: 12, top: '42%', gap: 6 },
  zoomBtn: { width: 36, height: 36, borderRadius: 10, backgroundColor: c.surface, alignItems: 'center', justifyContent: 'center', ...lift(1) },
  zoomText: { color: c.text, fontSize: 20, fontFamily: font.medium, lineHeight: 22 },
  attr: { position: 'absolute', right: 6, bottom: 4, color: c.faint, fontSize: 9, fontFamily: font.medium },
});
