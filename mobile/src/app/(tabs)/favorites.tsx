import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { FlatList, StyleSheet, Text, View } from 'react-native';

import { LotCard } from '@/components/ui';
import { colors } from '@/lib/format';
import { useParkSync } from '@/lib/store';

export default function FavoritesScreen() {
  const router = useRouter();
  const { lots, favorites } = useParkSync();
  const data = lots.filter((l) => favorites.includes(l.id));
  return (
    <FlatList
      data={data}
      keyExtractor={(l) => l.id}
      contentContainerStyle={{ padding: 12, gap: 8, flexGrow: 1 }}
      renderItem={({ item }) => <LotCard lot={item} favorite onPress={() => router.push(`/lot/${item.id}`)} />}
      ListEmptyComponent={
        <View style={s.empty}>
          <Ionicons name="star-outline" size={40} color={colors.muted} />
          <Text style={s.emptyTitle}>Nicio parcare favorită</Text>
          <Text style={s.emptyText}>Deschide o parcare și apasă steaua ca s-o urmărești aici (de exemplu cea de lângă facultate).</Text>
        </View>
      }
    />
  );
}

const s = StyleSheet.create({
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 32, gap: 8 },
  emptyTitle: { fontSize: 16, fontWeight: '600', color: colors.ink },
  emptyText: { color: colors.muted, textAlign: 'center' },
});
