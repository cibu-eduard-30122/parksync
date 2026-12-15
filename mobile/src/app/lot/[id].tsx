// O parcare publică: locuri libere în timp real, fiecare loc cu senzorul lui și evoluția din ziua curentă.
import { Stack, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Linking, Platform, ScrollView, StyleSheet, View } from 'react-native';

import { Button, Card, FadeIn, Loading, Notice, Row, T, Tag, useLoad, useNow } from '@/components/ui';
import { api, type LotDetail, type SpotState } from '@/lib/api';
import { ago, distance, KIND_LABEL, simClock, sourceLabel } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { availabilityColor, c, sp } from '@/lib/theme';

const SPOT_COLOR: Record<SpotState, string> = { liber: c.ok, ocupat: c.bad, defect: c.text, necunoscut: c.line };

function navigate(lat: number, lon: number) {
  const web = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}&travelmode=driving`;
  if (Platform.OS === 'android') Linking.openURL(`google.navigation:q=${lat},${lon}`).catch(() => Linking.openURL(web));
  else Linking.openURL(web);
}

export default function LotScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { baseUrl, lots } = useParkSync();
  const now = useNow(5000);
  const [first] = useState(() => Date.now());
  const detail = useLoad<LotDetail>(() => api.lot(baseUrl, id), [baseUrl, id, Math.floor((now * 1000 - first) / 5000)]);
  const live = lots.find((l) => l.id === id);
  const lot = live ?? detail.data;
  if (!lot) return <View style={s.screen}>{detail.error ? <View style={{ padding: sp(5) }}><Notice text={detail.error} /></View> : <Loading />}</View>;

  const col = availabilityColor(lot.free, lot.cap, lot.live);
  const pct = lot.cap ? Math.round((100 * (lot.cap - lot.free)) / lot.cap) : 0;
  const spots = detail.data?.spots ?? [];
  const history = detail.data?.history ?? [];
  const count = (st: SpotState) => spots.filter((x) => x.state === st).length;

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.wrap}>
      <Stack.Screen options={{ title: 'Parcare publică' }} />
      <FadeIn style={{ gap: sp(2) }}>
        <T v="title">{lot.name}</T>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          <Tag label={KIND_LABEL[lot.kind] ?? lot.kind} />
          <Tag label={lot.fee === 'yes' ? 'Cu plată' : lot.fee === 'no' ? 'Gratuit' : 'Tarif necunoscut'} />
          {live?.dist_m !== undefined ? <Tag label={distance(live.dist_m)} icon="walk" /> : null}
        </View>
      </FadeIn>

      <FadeIn delay={60}>
        <Card pad={5} style={{ flexDirection: 'row', alignItems: 'center', gap: sp(5) }}>
          <View>
            <T v="display" color={col} style={{ fontSize: 56, lineHeight: 60 }}>{lot.live ? lot.free : '–'}</T>
            <T v="label">locuri libere</T>
          </View>
          <View style={{ flex: 1, gap: 6 }}>
            <View style={s.track}><View style={[s.fill, { width: `${pct}%`, backgroundColor: col }]} /></View>
            <T v="sub">{lot.live ? `${pct}% ocupat din ${lot.cap} de locuri` : 'Fără date live'}</T>
            <T v="sub">Actualizat {ago(lot.age_s)}</T>
            {lot.defect ? <T v="sub" color={c.warnText}>{lot.defect} senzor(i) acoperiți, excluși din numărătoare</T> : null}
          </View>
        </Card>
      </FadeIn>

      <Button icon="navigate" label="Navighează aici" onPress={() => navigate(lot.lat, lot.lon)} />

      {spots.length ? (
        <FadeIn delay={120}>
          <Card style={{ gap: sp(3) }}>
            <T v="h">Fiecare loc</T>
            <View style={s.grid}>{spots.map((x) => <View key={x.sid} style={[s.cell, { backgroundColor: SPOT_COLOR[x.state] }]} />)}</View>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: sp(3) }}>
              {(['liber', 'ocupat', 'defect', 'necunoscut'] as const).filter((k) => count(k) || k === 'liber').map((k) => (
                <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
                  <View style={[s.legend, { backgroundColor: SPOT_COLOR[k] }]} />
                  <T v="sub">{k} {count(k)}</T>
                </View>
              ))}
            </View>
          </Card>
        </FadeIn>
      ) : null}

      {history.length > 1 ? (
        <FadeIn delay={180}>
          <Card style={{ gap: sp(3) }}>
            <T v="h">Locuri libere azi</T>
            <View style={s.bars}>
              {history.map((h) => <View key={h.sim_t} style={[s.bar, { height: `${Math.max(4, (100 * h.free) / Math.max(h.cap, 1))}%` }]} />)}
            </View>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
              <T v="sub">{simClock(history[0].sim_t)}</T>
              <T v="sub">{simClock(history[history.length - 1].sim_t)}</T>
            </View>
          </Card>
        </FadeIn>
      ) : null}

      <FadeIn delay={240}>
        <Card style={{ gap: sp(1) }}>
          <Row k="Sursa datelor" v={sourceLabel(lot.src, lot.mount)} />
          <Row k="Zonă" v={lot.zone} />
          {lot.src === 'satelit' ? <T v="sub">Numărătoarea vine din imagini satelitare, deci poate fi veche de până la ~95 de minute.</T> : null}
        </Card>
      </FadeIn>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(4), paddingBottom: sp(12), maxWidth: 640, width: '100%', alignSelf: 'center' },
  track: { height: 8, borderRadius: 4, backgroundColor: c.sunken, overflow: 'hidden' },
  fill: { height: 8, borderRadius: 4 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 4 },
  cell: { width: 15, height: 15, borderRadius: 4 },
  legend: { width: 10, height: 10, borderRadius: 3 },
  bars: { flexDirection: 'row', alignItems: 'flex-end', gap: 2, height: 72 },
  bar: { flex: 1, backgroundColor: c.brand, opacity: 0.75, borderTopLeftRadius: 2, borderTopRightRadius: 2 },
});
