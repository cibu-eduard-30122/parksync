// Detaliul unei parcări: locuri libere live, fiecare loc (pentru parcările cu senzori), istoric, navigare.
import { Ionicons } from '@expo/vector-icons';
import { Stack, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { FreeBadge, HistoryBars, SpotGrid, openNavigation } from '@/components/ui';
import { api, type LotDetail } from '@/lib/api';
import { ago, colors, formatDistance, lotTitle, sourceLabel } from '@/lib/format';
import { useParkSync } from '@/lib/store';

export default function LotScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { baseUrl, lots, favorites, toggleFavorite } = useParkSync();
  const [detail, setDetail] = useState<LotDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const live = lots.find((l) => l.id === id);           // valorile live vin prin WebSocket

  useEffect(() => {
    let alive = true;
    const load = () =>
      api.lot(baseUrl, id).then(
        (d) => alive && (setDetail(d), setErr(null)),
        (e) => alive && setErr(e instanceof Error ? e.message : String(e)),
      );
    load();
    const t = setInterval(load, 5000);                  // locurile individuale și istoricul: la 5 s
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, [baseUrl, id]);

  const lot = live ?? detail;
  if (!lot) {
    return (
      <View style={s.center}>
        {err ? <Text style={s.muted}>Nu pot încărca parcarea: {err}</Text> : <ActivityIndicator color={colors.accent} />}
      </View>
    );
  }
  const fav = favorites.includes(lot.id);
  const pct = lot.cap ? Math.round((100 * (lot.cap - lot.free)) / lot.cap) : 0;

  return (
    <ScrollView contentContainerStyle={{ padding: 16, gap: 14 }}>
      <Stack.Screen
        options={{
          title: lotTitle(lot),
          headerRight: () => (
            <Pressable onPress={() => toggleFavorite(lot.id)} hitSlop={12} accessibilityLabel={fav ? 'Scoate din favorite' : 'Adaugă la favorite'}>
              <Ionicons name={fav ? 'star' : 'star-outline'} size={22} color={fav ? colors.mid : colors.ink} />
            </Pressable>
          ),
        }}
      />
      <View style={[s.card, { flexDirection: 'row', gap: 16, alignItems: 'center' }]}>
        <FreeBadge lot={lot} size="lg" />
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={s.big}>{lot.live ? `${lot.free} locuri libere` : 'Fără date live'}</Text>
          <Text style={s.muted}>{lot.live ? `${pct}% ocupat · capacitate ${lot.cap}` : `capacitate ${lot.cap}`}</Text>
          <Text style={s.muted}>{formatDistance(live?.dist_m)}{live?.dist_m !== undefined ? ' · ' : ''}actualizat {ago(lot.age_s)}</Text>
          {lot.defect ? <Text style={[s.muted, { color: colors.full }]}>{lot.defect} senzor(i) acoperiți: locurile lor nu sunt numărate</Text> : null}
        </View>
      </View>

      <Pressable style={({ pressed }) => [s.nav, pressed && { opacity: 0.85 }]} onPress={() => openNavigation(lot.lat, lot.lon)}>
        <Ionicons name="navigate" size={20} color="#fff" />
        <Text style={s.navText}>Navighează aici</Text>
      </Pressable>

      <View style={s.card}>
        <Text style={s.h}>Despre parcare</Text>
        <Row k="Sursa datelor" v={sourceLabel(lot.src, lot.mount)} />
        <Row k="Tarif" v={lot.fee === 'yes' ? 'cu plată' : lot.fee === 'no' ? 'gratuit' : 'necunoscut'} />
        <Row k="Tip" v={{ surface: 'la sol', street_side: 'pe marginea străzii', lane: 'pe bandă', 'multi-storey': 'supraetajat', underground: 'subteran' }[lot.kind] ?? lot.kind} />
        {lot.src === 'satelit' ? <Text style={s.muted}>Datele vin din imagini satelitare, deci pot fi vechi de până la ~95 de minute simulate.</Text> : null}
      </View>

      {detail && detail.spots.length ? (
        <View style={s.card}>
          <Text style={s.h}>Fiecare loc ({detail.spots.length} senzori)</Text>
          <SpotGrid spots={detail.spots} />
        </View>
      ) : null}

      {detail ? (
        <View style={s.card}>
          <Text style={s.h}>Locuri libere azi</Text>
          <HistoryBars history={detail.history} />
        </View>
      ) : null}
    </ScrollView>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <View style={s.row}>
      <Text style={s.muted}>{k}</Text>
      <Text style={{ color: colors.ink, flexShrink: 1, textAlign: 'right' }}>{v}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  card: { backgroundColor: colors.card, borderRadius: 14, padding: 14, gap: 8, borderWidth: StyleSheet.hairlineWidth, borderColor: colors.line },
  big: { fontSize: 20, fontWeight: '700', color: colors.ink },
  h: { fontSize: 15, fontWeight: '700', color: colors.ink },
  muted: { color: colors.muted, fontSize: 13 },
  row: { flexDirection: 'row', justifyContent: 'space-between', gap: 12 },
  nav: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, backgroundColor: colors.accent, borderRadius: 14, paddingVertical: 14 },
  navText: { color: '#fff', fontWeight: '700', fontSize: 16 },
});
