// Adaugă sau editează un loc: unde e, când e liber, cât ceri și cine are voie să rezerve.
import { Ionicons } from '@expo/vector-icons';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { MapCanvas, type MapHandle } from '@/components/MapCanvas';
import { Button, Card, Chip, errorText, Field, IconButton, Loading, Notice, Segmented, Stepper, success, T, tap, useLoad } from '@/components/ui';
import { api, type MySpot, type Window } from '@/lib/api';
import { credits, KIND_LABEL } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, font, r, sp } from '@/lib/theme';

const KINDS = ['curte', 'bloc', 'garaj', 'subteran', 'firma'];
const DAYS = ['L', 'M', 'M', 'J', 'V', 'S', 'D'];
const PRESETS: { label: string; w: Window }[] = [
  { label: 'Cât sunt la muncă', w: { days: [0, 1, 2, 3, 4], start: '08:00', end: '17:00' } },
  { label: 'Weekend', w: { days: [5, 6], start: '09:00', end: '20:00' } },
  { label: 'Zilnic, ziua', w: { days: [0, 1, 2, 3, 4, 5, 6], start: '07:00', end: '22:00' } },
];
const toMin = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
const toStr = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;

export default function HostSpotScreen() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const { baseUrl, token } = useParkSync();
  const mine = useLoad(() => (token && id ? api.mySpots(baseUrl, token) : Promise.resolve(null)), [baseUrl, token, id]);
  if (id && !mine.data) return <View style={{ flex: 1, backgroundColor: c.bg }}>{mine.error ? <View style={{ padding: sp(5) }}><Notice text={mine.error} /></View> : <Loading />}</View>;
  const spot = id ? mine.data?.find((x) => x.id === Number(id)) : undefined;
  return <SpotForm key={spot?.id ?? 'new'} spot={spot} />;
}

function SpotForm({ spot }: { spot?: MySpot }) {
  const router = useRouter();
  const map = useRef<MapHandle>(null);
  const { baseUrl, token, position, refreshLocation } = useParkSync();
  const [title, setTitle] = useState(spot?.title ?? '');
  const [address, setAddress] = useState(spot?.address ?? '');
  const [kind, setKind] = useState(spot?.kind ?? 'curte');
  const [pos, setPos] = useState({ lat: spot?.lat ?? position.latitude, lon: spot?.lon ?? position.longitude });
  const [price, setPrice] = useState(spot?.price ?? 4);
  const [windows, setWindows] = useState<Window[]>(spot?.windows ?? [PRESETS[0].w]);
  const [minTrust, setMinTrust] = useState(spot?.min_trust ?? 0);
  const [covered, setCovered] = useState(spot?.covered ?? false);
  const [ev, setEv] = useState(spot?.ev ?? false);
  const [notes, setNotes] = useState(spot?.access_notes ?? '');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const patch = (i: number, w: Partial<Window>) => setWindows((ws) => ws.map((x, j) => (j === i ? { ...x, ...w } : x)));
  const useMine = async () => {
    const p = await refreshLocation();
    setPos({ lat: p.latitude, lon: p.longitude });
    map.current?.flyTo(p.latitude, p.longitude, 0.005);
  };

  const save = async () => {
    if (!token) return router.push('/auth');
    setBusy(true);
    setErr(null);
    const body = { title, address, kind, lat: pos.lat, lon: pos.lon, price, windows, covered, ev, min_trust: minTrust, access_notes: notes };
    try {
      if (spot) await api.updateSpot(baseUrl, token, spot.id, body);
      else await api.createSpot(baseUrl, token, body);
      success();
      router.back();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScrollView style={{ flex: 1, backgroundColor: c.bg }} contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
      <Stack.Screen options={{ title: spot ? 'Editează locul' : 'Loc nou' }} />

      <View style={{ gap: sp(3.5) }}>
        <Field label="Cum îi spui" value={title} onChangeText={setTitle} placeholder="Curte pe Dorobanților" />
        <Field label="Adresa" value={address} onChangeText={setAddress} placeholder="Strada și numărul"
          hint="Numărul și instrucțiunile de acces le vede doar cine a rezervat." />
        <View style={{ gap: 6 }}>
          <T v="label">Ce fel de loc</T>
          <View style={s.chips}>{KINDS.map((k) => <Chip key={k} label={KIND_LABEL[k]} active={kind === k} onPress={() => setKind(k)} />)}</View>
        </View>
      </View>

      <View style={{ gap: sp(2.5) }}>
        <T v="label">Unde e pe hartă</T>
        <View style={s.mapWrap}>
          <MapCanvas ref={map} style={{ height: 210 }} center={{ latitude: pos.lat, longitude: pos.lon }} delta={0.006}
            pins={[{ id: 'spot', lat: pos.lat, lon: pos.lon, label: 'P', tone: 'dest' }]} onMapPress={(lat, lon) => setPos({ lat, lon })} />
        </View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
          <T v="sub" style={{ flex: 1 }}>Atinge harta ca să muți acul exact pe locul tău.</T>
          <Button small kind="secondary" icon="locate" label="Sunt acolo" onPress={useMine} />
        </View>
      </View>

      <View style={{ gap: sp(3) }}>
        <T v="label">Când e liber</T>
        <View style={s.chips}>
          {PRESETS.map((p) => <Chip key={p.label} label={p.label} icon="add" onPress={() => setWindows((ws) => (ws.length === 1 && ws[0] === PRESETS[0].w && !spot ? [p.w] : [...ws, p.w]))} />)}
        </View>
        {windows.map((w, i) => (
          <Card key={i} pad={3.5} style={{ gap: sp(3) }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
              {DAYS.map((d, di) => {
                const on = w.days.includes(di);
                return (
                  <Pressable key={di} accessibilityLabel={`Ziua ${di + 1}`} style={[s.day, on && s.dayOn]} onPress={() => {
                    tap();
                    patch(i, { days: on ? w.days.filter((x) => x !== di) : [...w.days, di].sort((a, b) => a - b) });
                  }}>
                    <T v="strong" color={on ? c.onBrand : c.sub} style={{ fontSize: 13 }}>{d}</T>
                  </Pressable>
                );
              })}
              <View style={{ flex: 1 }} />
              {windows.length > 1 ? <IconButton icon="trash" label="Șterge intervalul" onPress={() => setWindows((ws) => ws.filter((_, j) => j !== i))} /> : null}
            </View>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <T v="sub">Plec la</T>
              <Stepper value={toMin(w.start)} min={0} max={toMin(w.end) - 60} step={30} format={toStr} onChange={(v) => patch(i, { start: toStr(v) })} />
            </View>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <T v="sub">Mă întorc la</T>
              <Stepper value={toMin(w.end)} min={toMin(w.start) + 60} max={1440} step={30} format={toStr} onChange={(v) => patch(i, { end: toStr(v) })} />
            </View>
          </Card>
        ))}
        <View style={s.tip}>
          <Ionicons name="shield-checkmark" size={16} color={c.brand} />
          <T v="sub" style={{ flex: 1 }}>
            Pune ora la care chiar te întorci. ParkSync îi obligă pe șoferi să plece mai devreme, cu o marjă care depinde de cât de punctuali s-au dovedit.
          </T>
        </View>
      </View>

      <View style={{ gap: sp(2.5) }}>
        <T v="label">Preț pe oră</T>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <T v="sub" style={{ flex: 1 }}>În centru se cer de obicei 5–7 credite, în cartiere 2–4.</T>
          <Stepper value={price} min={0} max={20} step={0.5} format={(v) => credits(v)} onChange={setPrice} />
        </View>
      </View>

      <View style={{ gap: sp(2.5) }}>
        <T v="label">Cine poate rezerva</T>
        <Segmented value={minTrust} onChange={setMinTrust} options={[{ value: 0, label: 'Oricine' }, { value: 55, label: 'Cu istoric' }, { value: 70, label: 'De încredere' }]} />
        <T v="sub">
          {minTrust === 0 ? 'Inclusiv conturile noi. Marja de plecare îi ține oricum departe de ora ta de întoarcere.'
            : minTrust === 55 ? 'Doar șoferi cu scor de cel puțin 55: conturile cu neprezentări sau întârzieri repetate sunt excluse.'
              : 'Doar șoferi cu scor de cel puțin 70: au câteva rezervări încheiate la timp și contul verificat.'}
        </T>
        <View style={s.chips}>
          <Chip label="Acoperit" icon="umbrella" active={covered} onPress={() => setCovered(!covered)} />
          <Chip label="Încărcare EV" icon="flash" active={ev} onPress={() => setEv(!ev)} />
        </View>
      </View>

      <Field label="Instrucțiuni de acces" value={notes} onChangeText={setNotes} multiline placeholder="Poarta, codul, pe ce parte se parchează…"
        style={{ height: 96, paddingTop: 14, textAlignVertical: 'top', fontFamily: font.medium }} hint="Vizibile doar după rezervare." />

      {err ? <Notice text={err} /> : null}
      <Button label={spot ? 'Salvează modificările' : 'Publică locul'} icon="checkmark" loading={busy} onPress={save} />
    </ScrollView>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(4), gap: sp(6), paddingBottom: sp(14), maxWidth: 640, width: '100%', alignSelf: 'center' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  mapWrap: { borderRadius: 18, overflow: 'hidden', borderWidth: 1, borderColor: c.line },
  day: { width: 34, height: 34, borderRadius: 17, alignItems: 'center', justifyContent: 'center', backgroundColor: c.sunken },
  dayOn: { backgroundColor: c.brand },
  tip: { flexDirection: 'row', gap: 10, backgroundColor: c.brandTint, borderRadius: r.m, padding: sp(3.5) },
});
