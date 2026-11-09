// Ecranul principal: harta Clujului cu parcările colorate după locurile libere + „Găsește loc”.
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useRef } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import MapView, { Marker } from 'react-native-maps';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ConnBanner } from '@/components/ui';
import { colors, formatDistance, hhmm, lotColor, lotTitle } from '@/lib/format';
import { CLUJ_CENTER, nearestFree, useParkSync } from '@/lib/store';

export default function MapScreen() {
  const router = useRouter();
  const map = useRef<MapView>(null);
  const { lots, summary, conn, error, reload, position, locationGranted, refreshLocation } = useParkSync();
  const live = lots.filter((l) => l.live);
  const best = nearestFree(lots);

  const findSpot = async () => {
    await refreshLocation();
    if (!best) return;
    map.current?.animateToRegion(
      { latitude: best.lat, longitude: best.lon, latitudeDelta: 0.006, longitudeDelta: 0.006 },
      500,
    );
    router.push(`/lot/${best.id}`);
  };

  return (
    <View style={{ flex: 1 }}>
      <MapView
        ref={map}
        style={StyleSheet.absoluteFill}
        initialRegion={{ ...CLUJ_CENTER, latitudeDelta: 0.03, longitudeDelta: 0.03 }}
        showsUserLocation={locationGranted}
        showsMyLocationButton={false}
        toolbarEnabled={false}>
        {live.map((l) => (
          // cheia include valoarea afișată: markerul se redesenează doar când se schimbă (tracksViewChanges=false)
          <Marker
            key={`${l.id}-${l.free}-${lotColor(l)}`}
            coordinate={{ latitude: l.lat, longitude: l.lon }}
            tracksViewChanges={false}
            onPress={() => router.push(`/lot/${l.id}`)}>
            <View style={[s.pin, { backgroundColor: lotColor(l) }]}>
              <Text style={s.pinText}>{l.free}</Text>
            </View>
          </Marker>
        ))}
      </MapView>

      <SafeAreaView edges={['top']} pointerEvents="box-none">
        <View style={s.header}>
          <View style={{ flex: 1 }}>
            <Text style={s.title}>ParkSync Cluj</Text>
            <Text style={s.sub}>
              {summary
                ? `${summary.free.toLocaleString('ro-RO')} locuri libere · ${summary.lots_live} parcări · ora ${hhmm(summary.sim_t)}`
                : 'Se încarcă…'}
            </Text>
          </View>
          <View style={[s.dot, { backgroundColor: conn === 'online' ? colors.free : conn === 'offline' ? colors.full : colors.mid }]} />
        </View>
        <ConnBanner conn={conn} error={error} onRetry={reload} />
        {!locationGranted ? (
          <Text style={s.hint}>Fără acces la locație: distanțele sunt calculate față de Piața Unirii.</Text>
        ) : null}
      </SafeAreaView>

      <View style={s.bottom} pointerEvents="box-none">
        <Pressable
          style={({ pressed }) => [s.locate, pressed && { opacity: 0.8 }]}
          onPress={() => map.current?.animateToRegion({ ...position, latitudeDelta: 0.01, longitudeDelta: 0.01 }, 400)}>
          <Ionicons name="locate" size={22} color={colors.ink} />
        </Pressable>
        <Pressable
          disabled={!best}
          style={({ pressed }) => [s.cta, !best && { backgroundColor: colors.none }, pressed && { opacity: 0.85 }]}
          onPress={findSpot}>
          <Ionicons name="car" size={22} color="#fff" />
          <View>
            <Text style={s.ctaText}>Găsește loc</Text>
            {best ? (
              <Text style={s.ctaSub} numberOfLines={1}>
                {lotTitle(best)} · {best.free} libere · {formatDistance(best.dist_m)}
              </Text>
            ) : null}
          </View>
        </Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  header: {
    flexDirection: 'row', alignItems: 'center', margin: 12, marginBottom: 0, padding: 12, borderRadius: 16,
    backgroundColor: 'rgba(255,255,255,0.96)', elevation: 3,
  },
  title: { fontSize: 18, fontWeight: '700', color: colors.ink },
  sub: { color: colors.muted, fontSize: 13, marginTop: 2 },
  dot: { width: 10, height: 10, borderRadius: 5 },
  hint: { marginHorizontal: 16, marginTop: 6, color: colors.ink, fontSize: 12, backgroundColor: 'rgba(255,255,255,0.9)', padding: 6, borderRadius: 8 },
  pin: { minWidth: 30, height: 26, paddingHorizontal: 6, borderRadius: 13, alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: '#fff' },
  pinText: { color: '#fff', fontWeight: '800', fontSize: 12 },
  bottom: { position: 'absolute', left: 16, right: 16, bottom: 16, flexDirection: 'row', alignItems: 'center', gap: 12 },
  locate: { width: 52, height: 52, borderRadius: 26, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center', elevation: 4 },
  cta: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: colors.accent, borderRadius: 26, paddingVertical: 10, paddingHorizontal: 18, elevation: 4 },
  ctaText: { color: '#fff', fontWeight: '700', fontSize: 16 },
  ctaSub: { color: '#DBEAFE', fontSize: 12, maxWidth: 240 },
});
