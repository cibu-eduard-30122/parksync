// Un loc privat: cine îl împrumută, când e liber, cât costă și până când trebuie să pleci. De aici se rezervă.
import { Ionicons } from '@expo/vector-icons';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';

import { HostRow } from '@/components/cards';
import { MapCanvas } from '@/components/MapCanvas';
import { Button, Card, Chip, errorText, FadeIn, Loading, Notice, Row, success, T, Tag, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { credits, dayLabel, daysLabel, duration, hhmm, KIND_LABEL } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

const DURATIONS = [60, 120, 180, 240, 480];
const STARTS = [{ v: 0, label: 'Acum' }, { v: 30, label: 'În 30 min' }, { v: 60, label: 'Într-o oră' }, { v: 180, label: 'În 3 ore' }];

export default function SpotScreen() {
  const router = useRouter();
  const p = useLocalSearchParams<{ id: string; start?: string; dur?: string }>();
  const id = Number(p.id);
  const { baseUrl, token, user, refreshUser } = useParkSync();
  const [opened] = useState(() => Date.now() / 1000);
  const fixedStart = p.start ? Number(p.start) : null;
  const [offset, setOffset] = useState(0);
  const [dur, setDur] = useState(Number(p.dur) || 120);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const startTs = fixedStart ?? opened + offset * 60;

  const spot = useLoad(() => api.spot(baseUrl, token, id, startTs, dur), [baseUrl, token, id, startTs, dur]);
  const d = spot.data;
  const q = d?.quote;

  const book = async () => {
    if (!token) return router.push('/auth');
    setBusy(true);
    setErr(null);
    try {
      const b = await api.book(baseUrl, token, { spot_id: id, start_ts: Math.max(startTs, Date.now() / 1000), duration_min: dur });
      success();
      refreshUser().catch(() => undefined);
      router.replace(`/booking/${b.id}`);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  if (!d) return <View style={{ flex: 1, backgroundColor: c.bg }}>{spot.error ? <View style={{ padding: sp(5) }}><Notice text={spot.error} /></View> : <Loading />}</View>;

  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <Stack.Screen options={{ title: KIND_LABEL[d.kind] ?? 'Loc privat' }} />
      <ScrollView contentContainerStyle={s.wrap}>
        <FadeIn style={{ gap: sp(2) }}>
          <T v="title">{d.title}</T>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
            <Tag label={`${credits(d.price)} / oră`} tone="brand" />
            {d.covered ? <Tag label="Acoperit" icon="umbrella" /> : null}
            {d.ev ? <Tag label="Încărcare EV" icon="flash" /> : null}
            {d.min_trust ? <Tag label={`Scor minim ${d.min_trust}`} icon="shield" /> : null}
          </View>
        </FadeIn>

        <FadeIn delay={60}>
          <View style={s.mapWrap}>
            <MapCanvas style={{ height: 170 }} interactive={false} center={{ latitude: d.lat, longitude: d.lon }} delta={0.006}
              pins={[{ id: 'spot', lat: d.lat, lon: d.lon, label: d.exact ? 'P' : '≈', tone: 'private' }]} />
          </View>
          <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: sp(2.5) }}>
            <Ionicons name={d.exact ? 'location' : 'lock-closed'} size={15} color={d.exact ? c.brand : c.sub} />
            <T v="sub" style={{ flex: 1 }}>
              {d.exact ? d.address : `${d.address}. Adresa exactă și instrucțiunile de acces apar după rezervare.`}
            </T>
          </View>
        </FadeIn>

        <FadeIn delay={120}><Card><HostRow host={d.host} kind={d.kind} /></Card></FadeIn>

        <FadeIn delay={180}>
          <Card style={{ gap: sp(1) }}>
            <T v="label" style={{ marginBottom: sp(1) }}>Când e liber locul</T>
            {d.windows.map((w) => <Row key={`${w.days.join()}-${w.start}`} k={daysLabel(w.days)} v={`${w.start} – ${w.end}`} />)}
          </Card>
        </FadeIn>

        {!d.mine ? (
          <FadeIn delay={240} style={{ gap: sp(3) }}>
            <T v="label">Rezervarea ta</T>
            {fixedStart === null ? (
              <View style={s.chips}>{STARTS.map((x) => <Chip key={x.v} label={x.label} active={offset === x.v} onPress={() => setOffset(x.v)} />)}</View>
            ) : null}
            <View style={s.chips}>{DURATIONS.map((x) => <Chip key={x} label={duration(x)} active={dur === x} onPress={() => setDur(x)} />)}</View>

            {q ? (
              <Card style={{ gap: sp(1) }}>
                <Row k="Interval" v={`${dayLabel(q.start_ts)}, ${hhmm(q.start_ts)} – ${hhmm(q.end_ts)}`} />
                <Row k="Total" v={credits(q.price)} vColor={c.brand} />
                {q.ok && q.host_returns_ts ? (
                  <>
                    <Row k="Gazda se întoarce la" v={hhmm(q.host_returns_ts)} />
                    <Row k="Marja ta de încredere" v={`${q.buffer_min} min`} />
                    <Row k="Poți prelungi cel mult până la" v={hhmm(q.latest_end_ts ?? q.end_ts)} />
                  </>
                ) : null}
              </Card>
            ) : null}
            {q && !q.ok && user ? <Notice tone="warn" text={q.reason ?? 'Locul nu poate fi rezervat în acest interval.'} /> : null}
            {err ? <Notice text={err} /> : null}
            {user && !user.plate ? <Notice tone="info" icon="car" text="Adaugă numărul de înmatriculare în Profil înainte să rezervi." /> : null}
          </FadeIn>
        ) : (
          <Notice tone="info" icon="key" text="Acesta e locul tău. Îl administrezi din fila „Locul meu”." />
        )}

        {d.reviews?.length ? (
          <FadeIn delay={300} style={{ gap: sp(2.5) }}>
            <T v="label">Ce spun șoferii</T>
            {d.reviews.map((rv) => (
              <Card key={`${rv.ts}-${rv.by}`} pad={3.5} style={{ gap: 4 }}>
                <T v="sub"><T v="sub" color={c.warn}>{'★'.repeat(rv.stars)}</T><T v="sub" color={c.line}>{'★'.repeat(5 - rv.stars)}</T>  {rv.by}</T>
                <T v="body">{rv.comment}</T>
              </Card>
            ))}
          </FadeIn>
        ) : null}
      </ScrollView>

      {!d.mine ? (
        <View style={s.cta}>
          <View style={{ flex: 1 }}>
            <T v="num" style={{ fontSize: 22, lineHeight: 26 }}>{q ? credits(q.price) : ''}</T>
            <T v="sub">{user ? `ai ${credits(user.wallet)}` : 'cont necesar'}</T>
          </View>
          <Button style={{ flex: 1.4 }} label={!user ? 'Intră în cont' : 'Rezervă'} icon={user ? 'shield-checkmark' : 'person'}
            onPress={book} loading={busy} disabled={Boolean(user) && !q?.ok} />
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(4), gap: sp(5), paddingBottom: sp(30), maxWidth: 640, width: '100%', alignSelf: 'center' },
  mapWrap: { borderRadius: 18, overflow: 'hidden', borderWidth: 1, borderColor: c.line },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  cta: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center', gap: sp(4), padding: sp(4), paddingBottom: sp(6), backgroundColor: c.bg, borderTopWidth: 1, borderTopColor: c.line },
});
