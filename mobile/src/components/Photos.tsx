// Pozele unui loc privat: gazda le alege (galerie sau cameră), șoferul le vede pe card, pe pagina locului și pe tot ecranul.
// Înainte de trimitere, fiecare poză e micșorată la cel mult 1600 px și salvată din nou ca JPEG: devine ~200-400 KB și
// pierde metadatele (inclusiv coordonatele GPS, care ar da adresa exactă înainte de rezervare). Serverul le curăță și el.
import { Ionicons } from '@expo/vector-icons';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { Image, Modal, Platform, Pressable, ScrollView, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, photoUrl, type Photo } from '@/lib/api';
import { c, r, sp } from '@/lib/theme';

import { IconButton, T, tap } from './ui';

export const PHOTO_MAX = 8;
const MAX_SIDE = 1600;

/** O poză din formularul gazdei: deja pe server (`key`) sau aleasă acum și încă netrimisă (`b64`). */
export interface DraftPhoto { id: string; uri: string; key?: string; b64?: string }

export const draftFrom = (base: string, photos: Photo[] = []): DraftPhoto[] =>
  photos.map((p) => ({ id: p.key, key: p.key, uri: photoUrl(base, p.url) }));

async function shrink(a: ImagePicker.ImagePickerAsset): Promise<DraftPhoto> {
  const ctx = ImageManipulator.manipulate(a.uri);
  if (Math.max(a.width, a.height) > MAX_SIDE) ctx.resize(a.width >= a.height ? { width: MAX_SIDE } : { height: MAX_SIDE });
  const img = await ctx.renderAsync();
  const out = await img.saveAsync({ format: SaveFormat.JPEG, compress: 0.8, base64: true });
  return { id: `n${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`, uri: out.uri, b64: out.base64 };
}

/** Deschide galeria (sau camera) și întoarce pozele pregătite pentru trimitere. */
export async function pickPhotos(camera: boolean, room: number): Promise<DraftPhoto[]> {
  if (room <= 0) return [];
  if (camera) {
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) throw new Error('Permite accesul la cameră din setările telefonului ca să faci o poză.');
  }
  const res = camera
    ? await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 1 })
    : await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 1, allowsMultipleSelection: true, selectionLimit: room });
  if (res.canceled) return [];
  return Promise.all(res.assets.slice(0, room).map(shrink));
}

/** Aduce pozele de pe server la ce e în formular: șterge ce a scos gazda, trimite pozele noi, apoi fixează ordinea. */
export async function syncPhotos(base: string, token: string, spotId: number, before: Photo[], draft: DraftPhoto[]): Promise<Photo[]> {
  const keep = new Set(draft.filter((d) => d.key).map((d) => d.key));
  let now = before;
  for (const p of before) if (!keep.has(p.key)) now = (await api.removePhoto(base, token, spotId, p.key)).photos;
  const keyOf = new Map<string, string>();
  for (const d of draft) {
    if (d.key || !d.b64) continue;
    const res = await api.addPhoto(base, token, spotId, d.b64);
    const fresh = res.photos.find((p) => !now.some((q) => q.key === p.key));
    if (fresh) keyOf.set(d.id, fresh.key);
    now = res.photos;
  }
  const order = draft.map((d) => d.key ?? keyOf.get(d.id)).filter((k): k is string => Boolean(k));
  if (order.join() !== now.map((p) => p.key).join()) now = (await api.orderPhotos(base, token, spotId, order)).photos;
  return now;
}

/** Editorul din formularul gazdei: rândul de poze, „Adaugă”, coperta și ștergerea. */
export function PhotoEditor({ value, onChange, onError }: { value: DraftPhoto[]; onChange: (v: DraftPhoto[]) => void; onError: (e: string | null) => void }) {
  const [busy, setBusy] = useState(false);
  const room = PHOTO_MAX - value.length;
  const add = async (camera: boolean) => {
    onError(null);
    setBusy(true);
    try {
      const got = await pickPhotos(camera, room);
      if (got.length) onChange([...value, ...got]);
    } catch (e) {
      onError(e instanceof Error ? e.message : 'Poza nu s-a putut deschide.');
    } finally {
      setBusy(false);
    }
  };
  return (
    <View style={{ gap: sp(2.5) }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: sp(2.5) }}>
        {value.map((p, i) => (
          <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={i === 0 ? 'Coperta locului' : `Poza ${i + 1}, fă-o copertă`}
            onPress={() => { if (i > 0) { tap(); onChange([p, ...value.filter((x) => x.id !== p.id)]); } }} style={s.tile}>
            <Image source={{ uri: p.uri }} style={StyleSheet.absoluteFill} resizeMode="cover" />
            {i === 0 ? <View style={s.coverTag}><T v="strong" color={c.text} style={{ fontSize: 11.5 }}>Copertă</T></View> : null}
            <Pressable accessibilityRole="button" accessibilityLabel={`Scoate poza ${i + 1}`} hitSlop={8} style={s.remove}
              onPress={() => { tap(); onChange(value.filter((x) => x.id !== p.id)); }}>
              <Ionicons name="close" size={15} color="#FFFFFF" />
            </Pressable>
          </Pressable>
        ))}
        {room > 0 ? (
          <Pressable accessibilityRole="button" accessibilityLabel="Adaugă poze din galerie" disabled={busy} onPress={() => add(false)} style={[s.tile, s.addTile]}>
            <Ionicons name={busy ? 'hourglass' : 'images'} size={24} color={c.brand} />
            <T v="strong" color={c.brand} style={{ fontSize: 13 }}>{busy ? 'Se pregătesc…' : value.length ? 'Mai adaugă' : 'Adaugă poze'}</T>
          </Pressable>
        ) : null}
        {room > 0 && Platform.OS !== 'web' ? (
          <Pressable accessibilityRole="button" accessibilityLabel="Fă o poză cu camera" disabled={busy} onPress={() => add(true)} style={[s.tile, s.addTile]}>
            <Ionicons name="camera" size={24} color={c.brand} />
            <T v="strong" color={c.brand} style={{ fontSize: 13 }}>Fă o poză</T>
          </Pressable>
        ) : null}
      </ScrollView>
      <T v="sub">
        {value.length > 1 ? 'Atinge o poză ca să devină coperta. ' : ''}Arată intrarea și locul liber, ziua. Fără numărul casei și fără
        numere de mașini: adresa exactă o află doar cine rezervă.
      </T>
    </View>
  );
}

/** Pozele pe pagina locului: se derulează una câte una; atinse, se deschid pe tot ecranul. */
export function Gallery({ base, photos, style, children }: { base: string; photos: Photo[]; style?: StyleProp<ViewStyle>; children?: React.ReactNode }) {
  const [w, setW] = useState(0);
  const [at, setAt] = useState(0);
  const [open, setOpen] = useState<number | null>(null);
  return (
    <View style={style} onLayout={(e) => setW(e.nativeEvent.layout.width)}>
      {w ? (
        <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} style={StyleSheet.absoluteFill}
          onMomentumScrollEnd={(e) => setAt(Math.round(e.nativeEvent.contentOffset.x / w))}
          onScroll={Platform.OS === 'web' ? (e) => setAt(Math.round(e.nativeEvent.contentOffset.x / w)) : undefined} scrollEventThrottle={64}>
          {photos.map((p, i) => (
            <Pressable key={p.key} accessibilityRole="imagebutton" accessibilityLabel={`Poza ${i + 1} din ${photos.length}, deschide mare`}
              onPress={() => setOpen(i)} style={{ width: w, height: '100%' }}>
              <Image source={{ uri: photoUrl(base, p.url) }} style={StyleSheet.absoluteFill} resizeMode="cover" />
            </Pressable>
          ))}
        </ScrollView>
      ) : null}
      {children}
      {photos.length > 1 ? (
        <View style={s.count} pointerEvents="none"><T v="strong" color="#FFFFFF" style={{ fontSize: 12.5 }}>{at + 1} / {photos.length}</T></View>
      ) : null}
      <Viewer base={base} photos={photos} start={open} onClose={() => setOpen(null)} />
    </View>
  );
}

function Viewer({ base, photos, start, onClose }: { base: string; photos: Photo[]; start: number | null; onClose: () => void }) {
  const insets = useSafeAreaInsets();
  const [size, setSize] = useState({ w: 0, h: 0 });
  return (
    <Modal visible={start !== null} animationType="fade" onRequestClose={onClose} supportedOrientations={['portrait', 'landscape']}>
      <View style={s.viewer} onLayout={(e) => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })}>
        {size.w && start !== null ? (
          <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} contentOffset={{ x: start * size.w, y: 0 }}>
            {photos.map((p) => (
              <Image key={p.key} source={{ uri: photoUrl(base, p.url) }} style={{ width: size.w, height: size.h }} resizeMode="contain"
                accessibilityIgnoresInvertColors />
            ))}
          </ScrollView>
        ) : null}
        <View style={[s.viewerClose, { top: insets.top + sp(3) }]}>
          <IconButton floating icon="close" label="Închide pozele" onPress={onClose} />
        </View>
      </View>
    </Modal>
  );
}

const s = StyleSheet.create({
  tile: { width: 132, height: 99, borderRadius: r.m, overflow: 'hidden', backgroundColor: c.sunken },
  addTile: { alignItems: 'center', justifyContent: 'center', gap: 4, borderWidth: 1.5, borderStyle: 'dashed', borderColor: c.brand, backgroundColor: c.brandTint },
  coverTag: { position: 'absolute', left: 6, bottom: 6, backgroundColor: 'rgba(255,255,255,0.94)', borderRadius: 8, paddingHorizontal: 7, paddingVertical: 2 },
  remove: { position: 'absolute', right: 6, top: 6, width: 24, height: 24, borderRadius: 12, backgroundColor: 'rgba(11,21,51,0.72)', alignItems: 'center', justifyContent: 'center' },
  count: { position: 'absolute', right: sp(4), bottom: sp(3), backgroundColor: 'rgba(11,21,51,0.66)', borderRadius: 10, paddingHorizontal: 9, paddingVertical: 3 },
  viewer: { flex: 1, backgroundColor: '#05070D' },
  viewerClose: { position: 'absolute', right: sp(4) },
});
