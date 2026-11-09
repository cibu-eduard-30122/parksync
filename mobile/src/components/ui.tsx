import { Ionicons } from '@expo/vector-icons';
import { Linking, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import type { Lot, LotDetail } from '@/lib/api';
import { ago, colors, formatDistance, hhmm, lotColor, lotTitle, sourceLabel } from '@/lib/format';
import type { Conn } from '@/lib/store';

export function FreeBadge({ lot, size = 'md' }: { lot: Pick<Lot, 'free' | 'cap' | 'live'>; size?: 'md' | 'lg' }) {
  const big = size === 'lg';
  return (
    <View style={[styles.badge, { backgroundColor: lotColor(lot) }, big && styles.badgeLg]}>
      <Text style={[styles.badgeNum, big && styles.badgeNumLg]}>{lot.live ? lot.free : '–'}</Text>
      <Text style={[styles.badgeCap, big && { fontSize: 13 }]}>{lot.live ? `din ${lot.cap}` : 'fără date'}</Text>
    </View>
  );
}

export function LotCard({ lot, onPress, favorite }: { lot: Lot; onPress: () => void; favorite?: boolean }) {
  return (
    <Pressable onPress={onPress} style={({ pressed }) => [styles.card, pressed && { opacity: 0.7 }]}>
      <FreeBadge lot={lot} />
      <View style={{ flex: 1, gap: 2 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <Text style={styles.cardTitle} numberOfLines={1}>{lotTitle(lot)}</Text>
          {favorite ? <Ionicons name="star" size={14} color={colors.mid} /> : null}
        </View>
        <Text style={styles.muted} numberOfLines={1}>
          {formatDistance(lot.dist_m)} · {sourceLabel(lot.src, lot.mount)}
        </Text>
        <Text style={styles.muted}>
          {lot.fee === 'yes' ? 'cu plată · ' : lot.fee === 'no' ? 'gratuit · ' : ''}actualizat {ago(lot.age_s)}
          {lot.defect ? ` · ${lot.defect} senzor(i) defect` : ''}
        </Text>
      </View>
      <Ionicons name="chevron-forward" size={18} color={colors.muted} />
    </Pressable>
  );
}

export function ConnBanner({ conn, error, onRetry }: { conn: Conn; error: string | null; onRetry: () => void }) {
  if (conn === 'online') return null;
  return (
    <Pressable onPress={onRetry} style={[styles.banner, conn === 'offline' ? styles.bannerBad : styles.bannerWait]}>
      <Ionicons name={conn === 'offline' ? 'cloud-offline' : 'sync'} size={16} color={colors.ink} />
      <Text style={{ flex: 1, color: colors.ink, fontSize: 13 }}>
        {conn === 'offline' ? error ?? 'Fără conexiune la server. Atinge pentru a reîncerca.' : 'Se conectează la ParkSync…'}
      </Text>
    </Pressable>
  );
}

const SPOT_COLOR = { liber: colors.free, ocupat: colors.full, defect: colors.defect, necunoscut: colors.none };

export function SpotGrid({ spots }: { spots: LotDetail['spots'] }) {
  const count = (s: keyof typeof SPOT_COLOR) => spots.filter((x) => x.state === s).length;
  return (
    <View>
      <View style={styles.grid}>
        {spots.map((s) => (
          <View key={s.sid} style={[styles.cell, { backgroundColor: SPOT_COLOR[s.state] }]} />
        ))}
      </View>
      <View style={styles.legend}>
        {(['liber', 'ocupat', 'defect', 'necunoscut'] as const).map((k) =>
          count(k) || k === 'liber' || k === 'ocupat' ? (
            <View key={k} style={styles.legendItem}>
              <View style={[styles.legendDot, { backgroundColor: SPOT_COLOR[k] }]} />
              <Text style={styles.muted}>{k} {count(k)}</Text>
            </View>
          ) : null,
        )}
      </View>
    </View>
  );
}

export function HistoryBars({ history }: { history: LotDetail['history'] }) {
  if (history.length < 2) return <Text style={styles.muted}>Istoricul se adună la fiecare 15 minute simulate.</Text>;
  const first = history[0], last = history[history.length - 1];
  return (
    <View>
      <View style={styles.bars}>
        {history.map((h) => (
          <View key={h.sim_t} style={[styles.bar, { height: `${Math.max(3, (100 * h.free) / Math.max(h.cap, 1))}%` }]} />
        ))}
      </View>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <Text style={styles.muted}>{hhmm(first.sim_t)}</Text>
        <Text style={styles.muted}>{hhmm(last.sim_t)}</Text>
      </View>
    </View>
  );
}

export function openNavigation(lat: number, lon: number) {
  const url = Platform.OS === 'android' ? `google.navigation:q=${lat},${lon}` : `maps://?daddr=${lat},${lon}`;
  Linking.openURL(url).catch(() =>
    Linking.openURL(`https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}&travelmode=driving`),
  );
}

export const styles = StyleSheet.create({
  muted: { color: colors.muted, fontSize: 13 },
  card: {
    flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: colors.card, borderRadius: 14,
    padding: 12, borderWidth: StyleSheet.hairlineWidth, borderColor: colors.line,
  },
  cardTitle: { fontSize: 16, fontWeight: '600', color: colors.ink, flexShrink: 1 },
  badge: { width: 56, height: 56, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  badgeLg: { width: 96, height: 96, borderRadius: 20 },
  badgeNum: { color: '#fff', fontWeight: '800', fontSize: 20, fontVariant: ['tabular-nums'] },
  badgeNumLg: { fontSize: 40 },
  badgeCap: { color: '#fff', fontSize: 11, opacity: 0.9 },
  banner: { flexDirection: 'row', alignItems: 'center', gap: 8, padding: 10, borderRadius: 12, margin: 12, marginBottom: 0 },
  bannerBad: { backgroundColor: '#FEE2E2' },
  bannerWait: { backgroundColor: '#E0F2FE' },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 4 },
  cell: { width: 16, height: 16, borderRadius: 4 },
  legend: { flexDirection: 'row', flexWrap: 'wrap', gap: 12, marginTop: 10 },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: 4 },
  legendDot: { width: 10, height: 10, borderRadius: 3 },
  bars: { flexDirection: 'row', alignItems: 'flex-end', gap: 2, height: 64, marginBottom: 4 },
  bar: { flex: 1, backgroundColor: '#93C5FD', borderTopLeftRadius: 2, borderTopRightRadius: 2 },
});
