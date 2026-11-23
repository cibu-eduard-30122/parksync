// Explorează: harta orașului cu parcări publice (număr de locuri libere) și locuri private (preț),
// plus recomandările calculate pentru poziția ta de acum.
import { Ionicons } from '@expo/vector-icons';
import { Redirect, useRouter } from 'expo-router';
import { useMemo, useRef, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { OptionCard } from '@/components/cards';
import { MapCanvas, type MapHandle, type Pin } from '@/components/MapCanvas';
import { Chip, IconButton, Press, Rise, T, useLoad, useNow } from '@/components/ui';
import { api, type Booking, type MatchOption } from '@/lib/api';
import { hhmm, shortLei } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { availabilityColor, c, font, lift, r, sp } from '@/lib/theme';

type Filter = 'toate' | 'private' | 'publice';

export default function ExploreScreen() {
  const router = useRouter();
  const map = useRef<MapHandle>(null);
  const { lots, pins, summary, conn, error, reload, position, locationGranted, refreshLocation, baseUrl, token, user, ready, mode } = useParkSync();
  const [filter, setFilter] = useState<Filter>('toate');
  const now = useNow(30000);

  // recomandări pentru „aici și acum, două ore”: aceeași potrivire ca la căutare, cu destinația = poziția ta
  const picks = useLoad(
    () => (ready && conn === 'online'
      ? api.match(baseUrl, token, { lat: position.latitude, lon: position.longitude, duration_min: 120, priority: 0.5, max_walk_min: 10, covered: false, ev: false })
      : Promise.resolve(null)),
    [ready, conn, baseUrl, token, position.latitude, position.longitude, Math.floor(now / 120)],
  );
  const mine = useLoad(() => (token ? api.bookings(baseUrl, token) : Promise.resolve(null)), [token, baseUrl, Math.floor(now / 60)]);
  const current: Booking | undefined = mine.data?.as_driver.find((b) => b.status === 'active' || (b.status === 'confirmed' && b.start_ts - now < 3 * 3600));

  const mapPins = useMemo<Pin[]>(() => {
    const out: Pin[] = [];
    if (filter !== 'private') {
      for (const l of lots) {
        if (!l.live) continue;
        const col = availabilityColor(l.free, l.cap);
        out.push({ id: `L:${l.id}`, lat: l.lat, lon: l.lon, label: String(l.free), tone: col === c.ok ? 'ok' : col === c.warn ? 'warn' : 'bad' });
      }
    }
    if (filter !== 'publice') {
      for (const p of pins) out.push({ id: `S:${p.id}`, lat: p.lat, lon: p.lon, label: `${shortLei(p.price)} lei`, tone: 'private' });
    }
    return out;
  }, [lots, pins, filter]);

  const open = (id: string) => {
    const [kind, key] = id.split(':');
    router.push(kind === 'S' ? `/spot/${key}` : `/lot/${key}`);
  };
  const openOption = (o: MatchOption) => router.push(o.type === 'private' ? `/spot/${o.id}?dur=120` : `/lot/${o.id}`);

  const locate = async () => {
    const p = await refreshLocation();
    map.current?.flyTo(p.latitude, p.longitude, 0.012);
  };

  const options = picks.data?.options ?? [];
  const status = conn === 'online' && summary
    ? `${summary.free.toLocaleString('ro-RO')} locuri publice libere, ${pins.length} private`
    : conn === 'offline' ? (error ?? 'Fără conexiune la server') : 'Se conectează…';

  if (mode === 'host') return <Redirect href="/host" />;
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <MapCanvas ref={map} style={StyleSheet.absoluteFill} pins={mapPins} center={position} delta={0.028} showUser={locationGranted} onPinPress={open} />

      <SafeAreaView edges={['top']} pointerEvents="box-none" style={s.top}>
        <Press onPress={() => router.push('/search')} label="Caută o destinație" style={s.search}>
          <View style={s.sign}><Text style={s.signText}>P</Text></View>
          <View style={{ flex: 1 }}>
            <T v="h">Unde mergi?</T>
            <T v="sub" numberOfLines={1} color={conn === 'offline' ? c.bad : c.sub}>{status}</T>
          </View>
          <Ionicons name="search" size={20} color={c.sub} />
        </Press>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Chip floating label="Toate" active={filter === 'toate'} onPress={() => setFilter('toate')} />
          <Chip floating label="Private" active={filter === 'private'} onPress={() => setFilter('private')} />
          <Chip floating label="Publice" active={filter === 'publice'} onPress={() => setFilter('publice')} />
        </View>
        {conn === 'offline' ? (
          <Press onPress={reload} style={s.offline}>
            <Ionicons name="refresh" size={16} color={c.bad} />
            <T v="sub" color={c.text} style={{ flex: 1 }}>Nu pot ajunge la server. Atinge ca să reîncerc sau schimbă adresa din Profil.</T>
          </Press>
        ) : null}
      </SafeAreaView>

      <View style={s.bottom} pointerEvents="box-none">
        <View style={{ alignItems: 'flex-end', paddingHorizontal: sp(4) }}>
          <IconButton floating icon="locate" label="Poziția mea" onPress={locate} />
        </View>

        {current ? (
          <Press onPress={() => router.push(`/booking/${current.id}`)} outerStyle={{ paddingHorizontal: sp(4) }} style={s.current}>
            <View style={{ flex: 1 }}>
              <T v="sub" color={c.onTime}>{current.status === 'active' ? 'Ești parcat. Pleacă până la' : 'Ai o rezervare la'}</T>
              <Text style={s.currentTime}>{hhmm(current.status === 'active' ? current.end_ts : current.start_ts)}</Text>
            </View>
            <View style={{ alignItems: 'flex-end', maxWidth: '55%' }}>
              <T v="strong" color={c.onTime} numberOfLines={1}>{current.spot.title}</T>
              <T v="sub" color={c.onTime}>Deschide rezervarea</T>
            </View>
          </Press>
        ) : null}

        {options.length ? (
          <Rise style={s.sheet}>
            <View style={s.handle} />
            <View style={s.sheetHead}>
              <View style={{ flex: 1 }}>
                <T v="title" style={{ fontSize: 21, lineHeight: 25 }}>Pentru tine, acum</T>
                <T v="sub" numberOfLines={1}>{locationGranted ? 'Lângă tine' : 'Lângă Piața Unirii'}, pentru două ore</T>
              </View>
              {!user ? <IconButton icon="person" label="Intră în cont" tone="ink" onPress={() => router.push('/auth')} /> : null}
            </View>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: sp(3), paddingHorizontal: sp(4), paddingBottom: sp(1) }}>
              {options.slice(0, 6).map((o) => (
                <OptionCard key={`${o.type}-${o.id}`} opt={o} onPress={() => openOption(o)} />
              ))}
            </ScrollView>
          </Rise>
        ) : null}
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  top: { paddingHorizontal: sp(4), paddingTop: sp(2), gap: sp(2.5) },
  search: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.surface, borderRadius: r.l, paddingHorizontal: sp(3), height: 62, ...lift(2) },
  // semnul de parcare: pătrat bleumarin cu „P” alb
  sign: { width: 38, height: 38, borderRadius: 9, backgroundColor: c.brand, alignItems: 'center', justifyContent: 'center' },
  signText: { fontFamily: font.headBold, fontSize: 24, lineHeight: 28, color: c.onBrand },
  offline: { flexDirection: 'row', gap: 8, alignItems: 'center', backgroundColor: c.surface, borderRadius: r.m, padding: sp(3), ...lift(1) },
  bottom: { position: 'absolute', left: 0, right: 0, bottom: 0, gap: sp(3) },
  current: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.time, borderRadius: r.l, paddingHorizontal: sp(4), paddingVertical: sp(2.5), ...lift(1) },
  currentTime: { fontFamily: font.num, fontSize: 34, lineHeight: 36, color: c.onTime, fontVariant: ['tabular-nums'] },
  sheet: { backgroundColor: c.surface, borderTopLeftRadius: r.sheet, borderTopRightRadius: r.sheet, paddingTop: sp(2), paddingBottom: sp(4), gap: sp(3), ...lift(2) },
  handle: { alignSelf: 'center', width: 36, height: 4, borderRadius: 2, backgroundColor: c.line },
  sheetHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: sp(3), paddingHorizontal: sp(4) },
});
