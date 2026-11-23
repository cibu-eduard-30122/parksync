// Planifică parcarea: unde mergi, când ajungi, cât stai și ce contează mai mult pentru tine.
import { Ionicons } from '@expo/vector-icons';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { Button, Chip, FadeIn, Segmented, T, tap, WEB_NO_OUTLINE } from '@/components/ui';
import { api, type Place } from '@/lib/api';
import { distance, duration } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, font, r, sp } from '@/lib/theme';

const KEY_RECENT = 'parksync.recentPlaces';
const WHEN = [{ v: 0, label: 'Acum' }, { v: 30, label: 'În 30 min' }, { v: 60, label: 'Într-o oră' }, { v: 180, label: 'În 3 ore' }];
const DURATIONS = [60, 120, 180, 240, 480];
type Icon = keyof typeof Ionicons.glyphMap;
const KIND_ICON: Record<string, Icon> = {
  mall: 'bag-handle', supermarket: 'cart', magazin: 'bag', universitate: 'school', facultate: 'school', 'clădire universitară': 'school',
  'cămin studențesc': 'bed', școală: 'school', spital: 'medkit', clinică: 'medkit', farmacie: 'medkit', gară: 'train', autogară: 'bus',
  'stație de autobuz': 'bus', aeroport: 'airplane', piață: 'storefront', stadion: 'football', sport: 'football', teatru: 'ticket',
  cinema: 'ticket', birouri: 'briefcase', restaurant: 'restaurant', cafenea: 'cafe', hotel: 'bed', parc: 'leaf', cartier: 'map',
  biserică: 'business', bancă: 'card', benzinărie: 'speedometer', parcare: 'car',
};
const iconFor = (p: Place): Icon => (p.type === 'street' ? 'trail-sign' : p.type === 'address' ? 'home' : KIND_ICON[p.kind] ?? 'location-outline');

export default function SearchScreen() {
  const router = useRouter();
  const { baseUrl, position, locationGranted } = useParkSync();
  const [q, setQ] = useState('');
  const [dest, setDest] = useState<Place | null>(null);
  const [found, setFound] = useState<{ q: string; places: Place[] } | null>(null);
  const [recent, setRecent] = useState<Place[]>([]);
  const [when, setWhen] = useState(0);
  const [dur, setDur] = useState(120);
  const [priority, setPriority] = useState(0.5);
  const [covered, setCovered] = useState(false);
  const [ev, setEv] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(KEY_RECENT).then((v) => v && setRecent(JSON.parse(v) as Place[]), () => undefined);
  }, []);

  // căutare la fiecare tastă, cu o mică întârziere; răspunsurile vechi sunt ignorate
  useEffect(() => {
    let alive = true;
    const t = setTimeout(() => {
      api.places(baseUrl, q, position.latitude, position.longitude).then((p) => alive && setFound({ q, places: p }), () => alive && setFound({ q, places: [] }));
    }, q ? 140 : 0);
    return () => {
      alive = false;
      clearTimeout(t);
    };
  }, [q, baseUrl, position.latitude, position.longitude]);

  const pick = (p: Place, remember = true) => {
    setDest(p);
    if (!remember) return;
    const next = [p, ...recent.filter((x) => x.name !== p.name)].slice(0, 6);
    setRecent(next);
    AsyncStorage.setItem(KEY_RECENT, JSON.stringify(next)).catch(() => undefined);
  };

  const here: Place = { name: locationGranted ? 'Poziția mea' : 'Piața Unirii (centru)', kind: 'aici', sub: 'caută în jurul tău', lat: position.latitude, lon: position.longitude };
  const go = () => {
    const d = dest ?? here;
    router.replace({ pathname: '/results', params: { name: d.name, lat: String(d.lat), lon: String(d.lon), when: String(when), dur: String(dur), prio: String(priority), cov: covered ? '1' : '0', ev: ev ? '1' : '0' } });
  };

  const typing = q.trim().length > 0;
  const places = found?.places ?? [];
  const waiting = typing && found?.q !== q;

  return (
    <ScrollView style={{ flex: 1, backgroundColor: c.bg }} contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
      <FadeIn style={{ gap: sp(2.5) }}>
        <T v="label">Destinație</T>
        {dest ? (
          <View style={s.picked}>
            <Ionicons name="location" size={20} color={c.brand} />
            <View style={{ flex: 1 }}>
              <T v="strong" numberOfLines={1}>{dest.name}</T>
              <T v="sub" numberOfLines={1}>{dest.sub ?? dest.kind}{dest.dist_m !== undefined ? `, la ${distance(dest.dist_m)} de tine` : ''}</T>
            </View>
            <Pressable accessibilityLabel="Schimbă destinația" hitSlop={10} onPress={() => {
              tap();
              setDest(null);
            }}><Ionicons name="close-circle" size={22} color={c.faint} /></Pressable>
          </View>
        ) : (
          <>
            <View style={s.inputWrap}>
              <Ionicons name="search" size={18} color={c.faint} />
              <TextInput value={q} onChangeText={setQ} autoFocus autoCorrect={false} returnKeyType="search"
                placeholder="Stradă și număr, cămin, facultate, firmă…" placeholderTextColor={c.faint}
                selectionColor={c.brand} style={[s.input, WEB_NO_OUTLINE]} />
              {waiting ? <ActivityIndicator size="small" color={c.faint} /> : null}
              {typing ? (
                <Pressable accessibilityLabel="Șterge textul" hitSlop={10} onPress={() => setQ('')}>
                  <Ionicons name="close-circle" size={20} color={c.faint} />
                </Pressable>
              ) : null}
            </View>
            <View style={s.list}>
              {!typing ? <PlaceRow p={here} icon="navigate" onPress={() => pick(here, false)} /> : null}
              {!typing && recent.length ? <T v="label" style={s.section}>Căutate recent</T> : null}
              {!typing ? recent.map((p) => <PlaceRow key={`r-${p.name}`} p={p} icon="time-outline" onPress={() => pick(p)} />) : null}
              {!typing && places.length ? <T v="label" style={s.section}>În apropiere</T> : null}
              {places.filter((p) => typing || !recent.some((x) => x.name === p.name)).slice(0, typing ? 8 : 5).map((p) => (
                <PlaceRow key={`${p.name}-${p.lat}`} p={p} icon={iconFor(p)} onPress={() => pick(p)} />
              ))}
              {typing && !waiting && !places.length ? (
                <View style={{ padding: sp(4), gap: 4 }}>
                  <T v="strong">Nimic pentru „{q.trim()}”</T>
                  <T v="sub">Încearcă numele străzii cu număr (ex. „Observatorului 34”), un cuvânt mai scurt sau alege poziția ta.</T>
                </View>
              ) : null}
            </View>
          </>
        )}
      </FadeIn>

      <FadeIn delay={60} style={{ gap: sp(2.5) }}>
        <T v="label">Când ajungi</T>
        <View style={s.chips}>{WHEN.map((w) => <Chip key={w.v} label={w.label} active={when === w.v} onPress={() => setWhen(w.v)} />)}</View>
      </FadeIn>

      <FadeIn delay={120} style={{ gap: sp(2.5) }}>
        <T v="label">Cât stai</T>
        <View style={s.chips}>{DURATIONS.map((d) => <Chip key={d} label={duration(d)} active={dur === d} onPress={() => setDur(d)} />)}</View>
      </FadeIn>

      <FadeIn delay={180} style={{ gap: sp(2.5) }}>
        <T v="label">Ce contează mai mult</T>
        <Segmented value={priority} onChange={setPriority} options={[{ value: 0.1, label: 'Preț mic' }, { value: 0.5, label: 'Echilibrat' }, { value: 0.9, label: 'Aproape' }]} />
        <T v="sub">
          {priority < 0.3 ? 'Accepți să mergi mai mult pe jos ca să plătești mai puțin.' : priority > 0.7 ? 'Vrei să parchezi cât mai aproape, chiar dacă e mai scump.' : 'Compromis între distanță și preț.'}
        </T>
        <View style={s.chips}>
          <Chip label="Acoperit" icon="umbrella" active={covered} onPress={() => setCovered(!covered)} />
          <Chip label="Încărcare EV" icon="flash" active={ev} onPress={() => setEv(!ev)} />
        </View>
      </FadeIn>

      <Button label={dest ? 'Găsește parcare aici' : 'Găsește parcare lângă mine'} icon="sparkles" onPress={go} />
    </ScrollView>
  );
}

function PlaceRow({ p, icon, onPress }: { p: Place; icon: Icon; onPress: () => void }) {
  return (
    <Pressable style={({ pressed }) => [s.place, pressed && { backgroundColor: c.sunken }]} onPress={() => {
      tap();
      onPress();
    }}>
      <View style={s.placeIcon}><Ionicons name={icon} size={16} color={c.sub} /></View>
      <View style={{ flex: 1 }}>
        <T v="strong" numberOfLines={1}>{p.name}</T>
        <T v="sub" numberOfLines={1}>{p.sub ?? p.kind}</T>
      </View>
      {p.dist_m !== undefined && p.kind !== 'aici' ? <T v="sub" color={c.faint}>{distance(p.dist_m)}</T> : null}
    </Pressable>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(5), gap: sp(6), paddingBottom: sp(12), maxWidth: 560, width: '100%', alignSelf: 'center' },
  inputWrap: { flexDirection: 'row', alignItems: 'center', gap: 10, height: 54, borderRadius: r.m, borderWidth: 1, borderColor: c.brand, backgroundColor: c.surface, paddingHorizontal: sp(4) },
  input: { flex: 1, color: c.text, fontFamily: font.medium, fontSize: 16, height: 52 },
  list: { backgroundColor: c.surface, borderRadius: r.m, borderWidth: 1, borderColor: c.line, overflow: 'hidden' },
  section: { paddingHorizontal: sp(3.5), paddingTop: sp(3), paddingBottom: sp(1) },
  place: { flexDirection: 'row', alignItems: 'center', gap: sp(3), paddingHorizontal: sp(3.5), paddingVertical: sp(3) },
  placeIcon: { width: 34, height: 34, borderRadius: 17, backgroundColor: c.sunken, alignItems: 'center', justifyContent: 'center' },
  picked: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.surface, borderRadius: r.m, borderWidth: 1, borderColor: c.line, padding: sp(3.5) },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
});
