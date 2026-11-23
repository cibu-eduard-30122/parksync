// Rezervările tale: ca șofer și ca gazdă, cu cele în curs sus.
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { RefreshControl, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { BookingRow } from '@/components/cards';
import { Button, Empty, Group, Loading, Notice, Segmented, T, useLoad } from '@/components/ui';
import { api, type Booking } from '@/lib/api';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

const LIVE = (b: Booking) => b.status === 'confirmed' || b.status === 'active';

export default function BookingsScreen() {
  const router = useRouter();
  const { baseUrl, token, user } = useParkSync();
  const [role, setRole] = useState<'driver' | 'host'>('driver');
  const res = useLoad(() => (token ? api.bookings(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const { reload } = res;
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
  const open = (b: Booking) => router.push(`/booking/${b.id}`);

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <ScrollView contentContainerStyle={s.wrap} refreshControl={<RefreshControl refreshing={res.loading && Boolean(res.data)} onRefresh={reload} tintColor={c.brand} />}>
        <T v="display">Rezervări</T>
        <Segmented value={role} onChange={setRole} options={[{ value: 'driver', label: 'Parchez' }, { value: 'host', label: 'Împrumut locul' }]} />
        {res.error ? <Notice text={res.error} /> : null}
        {res.loading && !res.data ? <Loading /> : null}

        {res.data && !list.length ? (
          <Empty icon={role === 'driver' ? 'car-outline' : 'key-outline'}
            title={role === 'driver' ? 'Nicio rezervare încă' : 'Nimeni n-a rezervat încă locul tău'}
            text={role === 'driver' ? 'Caută o destinație și alege un loc privat: îl ai garantat până la ora stabilită.' : 'Adaugă un loc și un orar din fila „Locul meu”.'}
            action={role === 'driver' ? <Button small label="Planifică o parcare" icon="search" onPress={() => router.push('/search')} /> : undefined} />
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

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(4), maxWidth: 640, width: '100%', alignSelf: 'center', flexGrow: 1 },
  section: { gap: sp(2.5) },
});
