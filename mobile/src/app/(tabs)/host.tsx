// Modul gazdă: locurile pe care le închiriezi, cât ai câștigat, abonații și cine vine.
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, Switch, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, Card, Chip, Empty, errorText, FadeIn, Loading, Notice, Press, T, Tag, useLoad } from '@/components/ui';
import { api, type MySpot } from '@/lib/api';
import { daysLabel, hhmm, KIND_LABEL, lei } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, r, sp } from '@/lib/theme';

export default function HostScreen() {
  const router = useRouter();
  const { baseUrl, token, user, setMode, refreshUser } = useParkSync();
  const res = useLoad(() => (token ? api.mySpots(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const subsRes = useLoad(() => (token ? api.subscriptions(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const { reload: reloadSpots } = res;
  const { reload: reloadSubs } = subsRes;
  const reload = useCallback(() => {
    reloadSpots();
    reloadSubs();
    refreshUser().catch(() => undefined);
  }, [reloadSpots, reloadSubs, refreshUser]);
  const [err, setErr] = useState<string | null>(null);
  useFocusEffect(useCallback(() => reload(), [reload]));

  if (!user) {
    return (
      <SafeAreaView style={s.screen} edges={['top']}>
        <Empty icon="key-outline" title="Locul tău stă gol cât ești la muncă?"
          text="Închiriază-l pe orele în care nu-l folosești. Tu alegi prețul, în intervalul pe care ți-l recomandăm."
          action={<Button small label="Intră în cont" onPress={() => router.push('/auth')} />} />
      </SafeAreaView>
    );
  }
  const spots = res.data ?? [];
  const earned = spots.reduce((a, x) => a + x.earned, 0);
  const subscribers = spots.reduce((a, x) => a + (x.subscribers ?? 0), 0);
  const hostSubs = subsRes.data?.as_host.filter((x) => x.status === 'active') ?? [];
  const toDriver = () => {
    setMode('driver');
    router.replace('/');
  };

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
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <T v="display">Locurile mele</T>
          <Chip label="Mod șofer" icon="car-sport" onPress={toDriver} />
        </View>

        <FadeIn style={{ flexDirection: 'row', gap: sp(3) }}>
          <Card pad={3.5} style={{ flex: 1.3, gap: 2 }}><T v="label">Câștigat</T><T v="num" color={c.brand} style={s.stat}>{lei(earned)}</T></Card>
          <Card pad={3.5} style={{ flex: 1, gap: 2 }}><T v="label">Abonați</T><T v="num" style={s.stat}>{subscribers}</T></Card>
          <Card pad={3.5} style={{ flex: 1, gap: 2 }}><T v="label">Scor</T><T v="num" style={s.stat}>{user.host_score}</T></Card>
        </FadeIn>

        <Press onPress={() => router.push('/wallet')} label="Sold și virări" style={s.balance}>
          <Ionicons name="wallet" size={20} color={c.brand} />
          <View style={{ flex: 1 }}>
            <T v="strong">Sold: {lei(user.wallet)}</T>
            <T v="sub">După comisionul ParkSync de 10%. Îl poți vira în cont de la 20 de lei.</T>
          </View>
          <Ionicons name="chevron-forward" size={16} color={c.faint} />
        </Press>

        {hostSubs.length ? (
          <View style={{ gap: sp(2) }}>
            <T v="label">Abonați</T>
            {hostSubs.map((x) => (
              <Card key={x.id} pad={3.5} style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
                <Ionicons name="repeat" size={18} color={c.brand} />
                <View style={{ flex: 1 }}>
                  <T v="strong" numberOfLines={1}>{x.other.name}{x.plate ? `, ${x.plate}` : ''}</T>
                  <T v="sub" numberOfLines={1}>{daysLabel(x.days)} {x.start}–{x.end}, {x.spot.title}</T>
                </View>
                <T v="strong" color={c.brand}>+{lei(x.payout)}</T>
              </Card>
            ))}
            <T v="sub">Suma e pe 4 săptămâni, după comision. Ajunge în sold pe măsură ce trec zilele.</T>
          </View>
        ) : null}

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
                  <T v="sub" numberOfLines={1}>{KIND_LABEL[x.kind] ?? x.kind}, {lei(x.price)} pe oră · {lei(x.earned)} câștigat</T>
                  <T v="sub" numberOfLines={1}>{x.address}</T>
                </View>
                <Switch value={x.active} onValueChange={(v) => toggle(x, v)} trackColor={{ true: c.brand, false: c.line }} thumbColor={c.text} />
              </View>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                {x.windows.map((w) => <Tag key={`${w.days.join()}-${w.start}`} label={`${daysLabel(w.days)} ${w.start}–${w.end}`} icon="time" />)}
                {x.min_trust ? <Tag label={`Scor minim ${x.min_trust}`} icon="shield" /> : <Tag label="Oricine poate rezerva" />}
                {x.subs ? <Tag label={`Abonament −${Math.round(x.sub_discount * 100)}%`} icon="repeat" tone="brand" /> : null}
                {x.subscribers ? <Tag label={`${x.subscribers} ${x.subscribers === 1 ? 'abonat' : 'abonați'}`} tone="ok" /> : null}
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
  balance: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.surface, borderRadius: r.m, padding: sp(3.5), borderWidth: 1, borderColor: c.line },
});
