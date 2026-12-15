// Potrivirile pentru o căutare: hartă cu opțiunile numerotate + lista ordonată după costul generalizat.
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useMemo, useRef, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';

import { OptionRow } from '@/components/cards';
import { MapCanvas, type MapHandle, type Pin } from '@/components/MapCanvas';
import { Button, Empty, Group, Loading, Notice, T, useLoad } from '@/components/ui';
import { api, type MatchOption } from '@/lib/api';
import { duration, hhmm, minutes } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

export default function ResultsScreen() {
  const router = useRouter();
  const map = useRef<MapHandle>(null);
  const p = useLocalSearchParams<{ name: string; lat: string; lon: string; when: string; dur: string; prio: string; cov: string; ev: string; kind?: string }>();
  const { baseUrl, token, user } = useParkSync();
  const lat = Number(p.lat), lon = Number(p.lon), dur = Number(p.dur) || 120;
  const [startTs] = useState(() => Date.now() / 1000 + (Number(p.when) || 0) * 60);
  const [selected, setSelected] = useState<string | null>(null);

  const res = useLoad(
    () => api.match(baseUrl, token, { lat, lon, start_ts: startTs, duration_min: dur, priority: Number(p.prio) || 0.5, max_walk_min: 15, covered: p.cov === '1', ev: p.ev === '1' }),
    [baseUrl, token, lat, lon, startTs, dur, p.prio, p.cov, p.ev],
  );
  // din ecranul principal se poate căuta direct un tip de loc (curte, garaj, teren...)
  const options = useMemo(() => (res.data?.options ?? []).filter((o) => !p.kind || o.kind === p.kind), [res.data, p.kind]);
  const key = (o: MatchOption) => `${o.type}:${o.id}`;
  const start = res.data?.start_ts ?? startTs;

  const pins = useMemo<Pin[]>(
    () => [
      { id: 'dest', lat, lon, label: '★', tone: 'dest' },
      ...options.map((o, i): Pin => ({ id: key(o), lat: o.lat, lon: o.lon, label: String(i + 1), tone: o.type === 'private' ? 'private' : 'ok', selected: key(o) === selected })),
    ],
    [options, lat, lon, selected],
  );

  const open = (o: MatchOption) => router.push(o.type === 'private' ? `/spot/${o.id}?start=${Math.round(start)}&dur=${dur}` : `/lot/${o.id}`);

  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <Stack.Screen options={{ title: p.name ?? 'Potriviri' }} />
      <MapCanvas ref={map} style={{ height: 220 }} pins={pins} center={{ latitude: lat, longitude: lon }} delta={0.016}
        onPinPress={(id) => {
          const o = options.find((x) => key(x) === id);
          if (o) {
            setSelected(id);
            map.current?.flyTo(o.lat, o.lon, 0.008);
          }
        }} />
      <ScrollView contentContainerStyle={s.wrap}>
        <View style={{ gap: 2, paddingHorizontal: sp(1) }}>
          <T v="title">{res.data ? (options.length === 1 ? 'O singură opțiune' : `${options.length} opțiuni`) : 'Caut parcare…'}</T>
          <T v="sub" style={{ fontSize: 15 }}>
            Între {hhmm(start)} și {hhmm(start + dur * 60)} ({duration(dur)}){res.data && res.data.private_count ? `, dintre care ${res.data.private_count} locuri private` : ''}
          </T>
        </View>

        {res.data && user && res.data.private_count ? (
          <Notice tone="info" icon="shield-checkmark"
            text={`La locurile private pleci cu ${minutes(res.data.your_buffer_min)} înainte să se întoarcă gazda. Marja scade cu fiecare plecare la timp.`} />
        ) : null}
        {res.data && !user ? <Notice tone="info" icon="person" text="Poți vedea locurile private și fără cont. Ca să rezervi unul, intră în cont." /> : null}
        {res.error ? <Notice text={res.error} /> : null}
        {res.loading && !res.data ? <Loading /> : null}

        {res.data && !options.length ? (
          <Empty icon="search" title="Nimic la 15 minute de mers pe jos"
            text="Încearcă alt interval, o durată mai scurtă sau o destinație mai aproape de centru."
            action={<Button small kind="secondary" label="Schimbă căutarea" onPress={() => router.replace('/search')} />} />
        ) : null}

        {options.length ? (
          <Group>
            {options.map((o, i) => <OptionRow key={key(o)} opt={o} index={i} onPress={() => open(o)} />)}
          </Group>
        ) : null}

        {options.length ? (
          <T v="sub" style={{ paddingHorizontal: sp(1) }}>
            Ordinea ține cont de mersul pe jos dus-întors, de preț, de timpul pierdut căutând un loc și de siguranța că locul mai există când ajungi.
          </T>
        ) : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(4), gap: sp(3.5), paddingBottom: sp(12), maxWidth: 640, width: '100%', alignSelf: 'center' },
});
