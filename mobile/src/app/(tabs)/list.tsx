// Parcările din apropiere, sortate după distanță, cu filtre și căutare.
import { useRouter } from 'expo-router';
import { useMemo, useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { ConnBanner, LotCard } from '@/components/ui';
import { colors, lotTitle } from '@/lib/format';
import { useParkSync } from '@/lib/store';

type Filter = 'toate' | 'libere' | 'gratuite';

export default function ListScreen() {
  const router = useRouter();
  const { lots, conn, error, reload, favorites } = useParkSync();
  const [filter, setFilter] = useState<Filter>('libere');
  const [q, setQ] = useState('');

  const data = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return lots.filter(
      (l) =>
        l.live &&
        (filter !== 'libere' || l.free > 0) &&
        (filter !== 'gratuite' || l.fee === 'no') &&
        (!needle || lotTitle(l).toLowerCase().includes(needle)),
    );
  }, [lots, filter, q]);

  return (
    <View style={{ flex: 1 }}>
      <ConnBanner conn={conn} error={error} onRetry={reload} />
      <View style={s.controls}>
        <TextInput placeholder="Caută o parcare…" value={q} onChangeText={setQ} style={s.search} placeholderTextColor={colors.muted} />
        <View style={s.chips}>
          {(['libere', 'toate', 'gratuite'] as Filter[]).map((f) => (
            <Pressable key={f} onPress={() => setFilter(f)} style={[s.chip, filter === f && s.chipOn]}>
              <Text style={[s.chipText, filter === f && { color: '#fff' }]}>
                {f === 'libere' ? 'Cu locuri libere' : f === 'toate' ? 'Toate' : 'Gratuite'}
              </Text>
            </Pressable>
          ))}
        </View>
      </View>
      <FlatList
        data={data}
        keyExtractor={(l) => l.id}
        contentContainerStyle={{ padding: 12, gap: 8 }}
        renderItem={({ item }) => (
          <LotCard lot={item} favorite={favorites.includes(item.id)} onPress={() => router.push(`/lot/${item.id}`)} />
        )}
        ListEmptyComponent={<Text style={s.empty}>{conn === 'online' ? 'Nicio parcare nu corespunde filtrului.' : ''}</Text>}
      />
    </View>
  );
}

const s = StyleSheet.create({
  controls: { padding: 12, paddingBottom: 0, gap: 10 },
  search: { backgroundColor: colors.card, borderRadius: 12, paddingHorizontal: 14, paddingVertical: 10, borderWidth: StyleSheet.hairlineWidth, borderColor: colors.line, color: colors.ink },
  chips: { flexDirection: 'row', gap: 8 },
  chip: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 16, backgroundColor: colors.card, borderWidth: StyleSheet.hairlineWidth, borderColor: colors.line },
  chipOn: { backgroundColor: colors.accent, borderColor: colors.accent },
  chipText: { color: colors.ink, fontSize: 13 },
  empty: { textAlign: 'center', color: colors.muted, marginTop: 40 },
});
