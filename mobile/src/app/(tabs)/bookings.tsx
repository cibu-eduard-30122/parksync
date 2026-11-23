// Rezervările și abonamentele tale: ca șofer și ca gazdă (implicit cele ale modului curent), cu cele în curs sus.
import { useFocusEffect, useRouter } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { useCallback, useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { BookingRow } from '@/components/cards';
import { Button, Card, Empty, errorText, Group, Loading, Notice, Press, Segmented, T, Tag, useLoad } from '@/components/ui';
import { api, type Booking, type Subscription } from '@/lib/api';
import { dayLabel, daysLabel, hhmm, lei, METHOD_LABEL } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

const LIVE = (b: Booking) => b.status === 'confirmed' || b.status === 'active';

export default function BookingsScreen() {
  const router = useRouter();
  const { baseUrl, token, user, mode } = useParkSync();
  // implicit, rezervările modului curent; utilizatorul poate comuta oricând
  const [picked, setRole] = useState<'driver' | 'host' | null>(null);
  const role = picked ?? mode;
  const res = useLoad(() => (token ? api.bookings(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const subsRes = useLoad(() => (token ? api.subscriptions(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const { reload: reloadB } = res;
  const { reload: reloadS } = subsRes;
  const reload = useCallback(() => {
    reloadB();
    reloadS();
  }, [reloadB, reloadS]);
  const [subErr, setSubErr] = useState<string | null>(null);
  useFocusEffect(useCallback(() => reload(), [reload]));

  if (!user) {
    return (
      <SafeAreaView style={s.screen} edges={['top']}>
        <Empty icon="time-outline" title="Rezervările tale apar aici"
          text="Intră în cont ca să rezervi locuri private și să vezi cât mai ai până la plecare."
          action={<Button small label="Intră în cont" onPress={() => router.push('/auth')} />} />
      </SafeAreaView>
    );
  }
  const list = (role === 'driver' ? res.data?.as_driver : res.data?.as_host) ?? [];
  const live = list.filter(LIVE).sort((a, b) => a.start_ts - b.start_ts);
  const past = list.filter((b) => !LIVE(b));
  const subs = (role === 'driver' ? subsRes.data?.as_driver : subsRes.data?.as_host) ?? [];
  const stopSub = async (x: Subscription) => {
    if (!token) return;
    setSubErr(null);
    try {
      await api.cancelSub(baseUrl, token, x.id);
      reload();
    } catch (e) {
      setSubErr(errorText(e));
    }
  };
  const open = (b: Booking) => router.push(`/booking/${b.id}`);

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <ScrollView contentContainerStyle={s.wrap} refreshControl={<RefreshControl refreshing={res.loading && Boolean(res.data)} onRefresh={reload} tintColor={c.brand} />}>
        <T v="display">Rezervări</T>
        <Segmented value={role} onChange={setRole} options={[{ value: 'driver', label: 'Parchez' }, { value: 'host', label: 'Închiriez' }]} />
        {res.error ? <Notice text={res.error} /> : null}
        {res.loading && !res.data ? <Loading /> : null}

        {res.data && !list.length ? (
          <Empty icon={role === 'driver' ? 'car-outline' : 'key-outline'}
            title={role === 'driver' ? 'Nicio rezervare încă' : 'Nimeni n-a rezervat încă locul tău'}
            text={role === 'driver' ? 'Caută o destinație și alege un loc privat: îl ai garantat până la ora stabilită.' : 'Adaugă un loc și un orar din fila „Locul meu”.'}
            action={role === 'driver' ? <Button small label="Planifică o parcare" icon="search" onPress={() => router.push('/search')} /> : undefined} />
        ) : null}

        {subs.length ? (
          <View style={s.section}>
            <T v="h">Abonamente</T>
            {subs.map((x) => <SubCard key={x.id} x={x} onOpen={() => (x.next_booking_id ? router.push(`/booking/${x.next_booking_id}`) : undefined)} onStop={() => stopSub(x)} />)}
            {subErr ? <Notice text={subErr} /> : null}
          </View>
        ) : null}

        {live.length ? (
          <View style={s.section}>
            <T v="h">În curs și următoarele</T>
            <Group>{live.map((b) => <BookingRow key={b.id} b={b} onPress={() => open(b)} />)}</Group>
          </View>
        ) : null}
        {past.length ? (
          <View style={s.section}>
            <T v="h">Istoric</T>
            <Group>{past.map((b) => <BookingRow key={b.id} b={b} onPress={() => open(b)} />)}</Group>
          </View>
        ) : null}
        <View style={{ height: sp(6) }} />
      </ScrollView>
    </SafeAreaView>
  );
}

function SubCard({ x, onOpen, onStop }: { x: Subscription; onOpen: () => void; onStop: () => void }) {
  const driver = x.role === 'driver';
  return (
    <Card style={{ gap: sp(2.5) }}>
      <Press onPress={onOpen} label={x.spot.title} style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
        <View style={s.subIcon}><Ionicons name="repeat" size={18} color={c.onBrand} /></View>
        <View style={{ flex: 1, gap: 2 }}>
          <T v="h" numberOfLines={1}>{x.spot.title}</T>
          <T v="sub">{daysLabel(x.days)}, {x.start}–{x.end}</T>
          <T v="sub" numberOfLines={1}>{driver ? `Gazdă: ${x.other.name}` : `${x.other.name}${x.plate ? `, ${x.plate}` : ''}`}</T>
        </View>
        <View style={{ alignItems: 'flex-end', gap: 2 }}>
          <T v="h" color={driver ? c.text : c.brand}>{driver ? lei(x.total) : `+${lei(x.payout)}`}</T>
          <T v="sub">la 4 săptămâni</T>
        </View>
      </Press>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <Tag label={x.status === 'active' ? 'Activ' : x.status === 'cancelled' ? 'Oprit, nu se mai reînnoiește' : 'Încheiat'} tone={x.status === 'active' ? 'ok' : 'muted'} />
        {x.next_ts ? <Tag label={`Următoarea zi: ${dayLabel(x.next_ts)}, ${hhmm(x.next_ts)}`} icon="calendar" /> : null}
        <Tag label={`${x.days_left} zile rămase`} />
        {driver ? <Tag label={METHOD_LABEL[x.pay_method] ?? x.pay_method} icon="card" /> : null}
      </View>
      {driver && x.status === 'active' ? (
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
          <T v="sub" style={{ flex: 1 }}>Se reînnoiește pe {dayLabel(x.period_end)}.</T>
          <Button small kind="ghost" label="Oprește reînnoirea" onPress={onStop} />
        </View>
      ) : null}
    </Card>
  );
}

const s = StyleSheet.create({
  subIcon: { width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center', backgroundColor: c.brand },
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(4), maxWidth: 640, width: '100%', alignSelf: 'center', flexGrow: 1 },
  section: { gap: sp(2.5) },
});
