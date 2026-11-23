// Locul meu: locurile pe care le împrumuți, cât ai câștigat și cine vine.
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, Switch, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, Card, Empty, errorText, FadeIn, Loading, Notice, Press, T, Tag, useLoad } from '@/components/ui';
import { api, type MySpot } from '@/lib/api';
import { credits, daysLabel, hhmm, KIND_LABEL } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, r, sp } from '@/lib/theme';

export default function HostScreen() {
  const router = useRouter();
  const { baseUrl, token, user } = useParkSync();
  const res = useLoad(() => (token ? api.mySpots(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const { reload } = res;
  const [err, setErr] = useState<string | null>(null);
  useFocusEffect(useCallback(() => reload(), [reload]));

  if (!user) {
    return (
      <SafeAreaView style={s.screen} edges={['top']}>
        <Empty icon="key-outline" title="Locul tău stă gol cât ești la muncă?"
          text="Împrumută-l pe orele în care nu-l folosești și câștigă credite cu care parchezi în altă parte."
          action={<Button small label="Intră în cont" onPress={() => router.push('/auth')} />} />
      </SafeAreaView>
    );
  }
  const spots = res.data ?? [];
  const earned = spots.reduce((a, x) => a + x.earned, 0);
  const done = spots.reduce((a, x) => a + x.completed, 0);

  const toggle = async (spot: MySpot, active: boolean) => {
    if (!token) return;
    setErr(null);
    try {
      await api.updateSpot(baseUrl, token, spot.id, { active });
      reload();
    } catch (e) {
      setErr(errorText(e));
    }
  };

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <ScrollView contentContainerStyle={s.wrap} refreshControl={<RefreshControl refreshing={res.loading && Boolean(res.data)} onRefresh={reload} tintColor={c.brand} />}>
        <T v="display">Locul meu</T>

        <FadeIn style={{ flexDirection: 'row', gap: sp(3) }}>
          <Card pad={3.5} style={{ flex: 1, gap: 2 }}><T v="label">Câștigat</T><T v="num" color={c.brand} style={s.stat}>{credits(earned)}</T></Card>
          <Card pad={3.5} style={{ flex: 1, gap: 2 }}><T v="label">Rezervări</T><T v="num" style={s.stat}>{done}</T></Card>
          <Card pad={3.5} style={{ flex: 1, gap: 2 }}><T v="label">Scor</T><T v="num" style={s.stat}>{user.host_score}</T></Card>
        </FadeIn>

        {err ? <Notice text={err} /> : null}
        {res.error ? <Notice text={res.error} /> : null}
        {res.loading && !res.data ? <Loading /> : null}

        {res.data && !spots.length ? (
          <Empty icon="add-circle-outline" title="Adaugă primul tău loc"
            text="Durează un minut: unde e, când e liber și cât ceri pe oră. Tu hotărăști cine poate rezerva." />
        ) : null}

        {spots.map((x, i) => (
          <FadeIn key={x.id} delay={i * 60}>
            <Card style={{ gap: sp(3) }}>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
                <View style={{ flex: 1, gap: 2 }}>
                  <T v="h" numberOfLines={1}>{x.title}</T>
                  <T v="sub" numberOfLines={1}>{KIND_LABEL[x.kind] ?? x.kind}, {credits(x.price)} pe oră</T>
                  <T v="sub" numberOfLines={1}>{x.address}</T>
                </View>
                <Switch value={x.active} onValueChange={(v) => toggle(x, v)} trackColor={{ true: c.brand, false: c.line }} thumbColor={c.text} />
              </View>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                {x.windows.map((w) => <Tag key={`${w.days.join()}-${w.start}`} label={`${daysLabel(w.days)} ${w.start}–${w.end}`} icon="time" />)}
                {x.min_trust ? <Tag label={`Scor minim ${x.min_trust}`} icon="shield" /> : <Tag label="Oricine poate rezerva" />}
                {!x.active ? <Tag label="Pus pe pauză" tone="warn" /> : null}
              </View>
              {x.sensor ? (
                <View style={s.sensorRow}>
                  <View style={[s.dot, { backgroundColor: !x.sensor.healthy ? c.warn : x.sensor.occupied ? c.brand : c.ok }]} />
                  <T v="sub" style={{ flex: 1 }}>
                    Senzorul {x.sensor.label}{' '}
                    {!x.sensor.healthy ? (x.sensor.obstructed ? 'pare acoperit' : 'nu răspunde') : x.sensor.occupied ? 'vede o mașină pe loc' : 'vede locul liber'}
                  </T>
                </View>
              ) : null}
              {x.events.length ? (
                <View style={{ gap: 6 }}>
                  {x.events.slice(0, 3).map((e) => (
                    <View key={`${e.ts}-${e.kind}`} style={{ flexDirection: 'row', gap: sp(2) }}>
                      <T v="sub" color={c.faint} style={{ width: 42 }}>{hhmm(e.ts)}</T>
                      <T v="sub" color={e.kind === 'ocupat_fara_rezervare' || e.kind === 'senzor_acoperit' ? c.warn : c.text} style={{ flex: 1 }}>{e.text}</T>
                    </View>
                  ))}
                </View>
              ) : null}
              {x.next_booking ? (
                <Press onPress={() => router.push(`/booking/${x.next_booking?.id}`)} style={s.next}>
                  <Ionicons name="car-sport" size={18} color={c.brand} />
                  <T v="sub" color={c.text} style={{ flex: 1 }}>
                    {x.next_booking.other.name} vine între {hhmm(x.next_booking.start_ts)} și {hhmm(x.next_booking.end_ts)}, cu {x.next_booking.plate}
                  </T>
                  <Ionicons name="chevron-forward" size={16} color={c.faint} />
                </Press>
              ) : null}
              <Button small kind="secondary" icon="create" label="Editează orarul și detaliile" onPress={() => router.push(`/host/spot?id=${x.id}`)} />
            </Card>
          </FadeIn>
        ))}

        <Button icon="add" label="Adaugă un loc" kind={spots.length ? 'ghost' : 'primary'} onPress={() => router.push('/host/spot')} />
        <View style={{ height: sp(6) }} />
      </ScrollView>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(3.5), maxWidth: 640, width: '100%', alignSelf: 'center', flexGrow: 1 },
  stat: { fontSize: 22, lineHeight: 28 },
  sensorRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  next: { flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: c.brandTint, borderRadius: r.s, padding: sp(3) },
});
