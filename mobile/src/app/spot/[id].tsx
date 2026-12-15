// Un loc privat: cine îl închiriază, când e liber, cât costă și până când trebuie să pleci.
// De aici se rezervă o dată sau se face abonament (același loc, în aceleași zile și ore, plătit la 4 săptămâni).
import { Ionicons } from '@expo/vector-icons';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { HostRow } from '@/components/cards';
import { MapThumb } from '@/components/MapThumb';
import { MapCanvas } from '@/components/MapCanvas';
import { Gallery } from '@/components/Photos';
import { PayPicker, PriceBreakdown, type PayChoice } from '@/components/pay';
import { Button, Card, Chip, errorText, FadeIn, IconTile, Loading, Notice, Row, Segmented, Stepper, success, T, Tag, tap, useLoad, type IconName } from '@/components/ui';
import { api, type Spot, type SubQuote } from '@/lib/api';
import { dayLabel, daysLabel, duration, hhmm, KIND_LABEL, lei } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, KIND_COLOR, lift, r, sp } from '@/lib/theme';

const DURATIONS = [60, 120, 180, 240, 480];
const STARTS = [{ v: 0, label: 'Acum' }, { v: 30, label: 'În 30 min' }, { v: 60, label: 'Într-o oră' }, { v: 180, label: 'În 3 ore' }];
const DAYS = ['L', 'M', 'M', 'J', 'V', 'S', 'D'];
const toMin = (t: string) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
const toStr = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;

const KIND_ICON: Record<string, IconName> = { curte: 'home', alee: 'git-commit', garaj: 'cube', teren: 'leaf', bloc: 'business', subteran: 'layers', firma: 'briefcase' };

function Fact({ icon, label, color }: { icon: IconName; label: string; color: string }) {
  return (
    <View style={s.fact}>
      <IconTile icon={icon} color={color} size={44} />
      <T v="sub" style={{ fontSize: 12.5, lineHeight: 16, textAlign: 'center', color: c.text }}>{label}</T>
    </View>
  );
}

function Know({ icon, title, text, color }: { icon: IconName; title: string; text: string; color: string }) {
  return (
    <View style={{ flexDirection: 'row', gap: sp(3) }}>
      <IconTile icon={icon} color={color} size={36} />
      <View style={{ flex: 1, gap: 2 }}>
        <T v="strong">{title}</T>
        <T v="sub">{text}</T>
      </View>
    </View>
  );
}

export default function SpotScreen() {
  const p = useLocalSearchParams<{ id: string; start?: string; dur?: string; sub?: string }>();
  const id = Number(p.id);
  const { baseUrl, token } = useParkSync();
  const [opened] = useState(() => Date.now() / 1000);
  const fixedStart = p.start ? Number(p.start) : null;
  const [offset, setOffset] = useState(0);
  const [dur, setDur] = useState(Number(p.dur) || 120);
  const startTs = fixedStart ?? opened + offset * 60;
  const spot = useLoad(() => api.spot(baseUrl, token, id, startTs, dur), [baseUrl, token, id, startTs, dur]);
  const d = spot.data;

  if (!d) return <View style={{ flex: 1, backgroundColor: c.bg }}>{spot.error ? <View style={{ padding: sp(5) }}><Notice text={spot.error} /></View> : <Loading />}</View>;
  return <SpotBody d={d} startTs={startTs} fixedStart={fixedStart} offset={offset} setOffset={setOffset} dur={dur} setDur={setDur} initialSub={p.sub === '1'} />;
}

function defaultDays(d: Spot): number[] {
  const w = d.windows[0];
  if (!w) return [0, 1, 2, 3, 4];
  const weekdays = w.days.filter((x) => x < 5);
  return weekdays.length ? weekdays : w.days;
}

function SpotBody({ d, startTs, fixedStart, offset, setOffset, dur, setDur, initialSub }: {
  d: Spot; startTs: number; fixedStart: number | null; offset: number; setOffset: (v: number) => void; dur: number; setDur: (v: number) => void; initialSub: boolean;
}) {
  const router = useRouter();
  const { baseUrl, token, user, refreshUser } = useParkSync();
  const [kind, setKind] = useState<'once' | 'sub'>(initialSub && d.subs ? 'sub' : 'once');
  const [pay, setPay] = useState<PayChoice | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const onPay = useCallback((v: PayChoice) => setPay(v), []);

  // abonament: implicit zilele și intervalul primei ferestre, cu o oră lăsată pentru întoarcerea gazdei
  const w0 = d.windows[0];
  const [days, setDays] = useState<number[]>(() => defaultDays(d));
  // o zi de lucru obișnuită (de la 8, cel mult 8 ore), în interiorul ferestrei și cu o oră înainte de întoarcerea gazdei
  const winA = w0 ? toMin(w0.start) : 480;
  const winB = w0 ? toMin(w0.end) : 1020;
  const [subStart, setSubStart] = useState(Math.min(Math.max(winA, 480), winB - 120));
  const [subEnd, setSubEnd] = useState(() => Math.max(Math.min(Math.max(winA, 480), winB - 120) + 60, Math.min(winB - 60, Math.max(winA, 480) + 480)));
  const subQ = useLoad(
    () => (token && kind === 'sub' && d.subs && !d.mine && days.length
      ? api.subQuote(baseUrl, token, { spot_id: d.id, days, start: toStr(subStart), end: toStr(subEnd) })
      : Promise.resolve(null)),
    [baseUrl, token, kind, d.id, days.join(), subStart, subEnd],
  );
  const sq: SubQuote | null = subQ.error ? null : subQ.data;
  const q = d.quote;
  const methodId = pay === 'sold' ? null : pay;

  const act = async () => {
    if (!token) return router.push('/auth');
    setBusy(true);
    setErr(null);
    try {
      if (kind === 'once') {
        const b = await api.book(baseUrl, token, { spot_id: d.id, start_ts: Math.max(startTs, Date.now() / 1000), duration_min: dur, method_id: methodId });
        success();
        refreshUser().catch(() => undefined);
        router.replace(`/booking/${b.id}`);
      } else {
        const sub = await api.subscribe(baseUrl, token, { spot_id: d.id, days, start: toStr(subStart), end: toStr(subEnd), method_id: methodId });
        success();
        refreshUser().catch(() => undefined);
        router.replace(sub.next_booking_id ? `/booking/${sub.next_booking_id}` : '/bookings');
      }
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const tags = (
    <>
      <Tag label="Loc garantat" tone="brand" icon="checkmark-circle" />
      {d.subs ? <Tag label={`Abonament −${Math.round(d.sub_discount * 100)}%`} tone="time" icon="repeat" /> : null}
    </>
  );
  const total = kind === 'once' ? q?.total ?? 0 : sq?.total ?? 0;
  const ready = kind === 'once' ? Boolean(q?.ok) : Boolean(sq);
  const canPay = Boolean(user) && ready && pay !== null && Boolean(user?.plate);

  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <Stack.Screen options={{ title: KIND_LABEL[d.kind] ?? 'Loc privat' }} />
      <ScrollView contentContainerStyle={s.wrap}>
        {/* pozele gazdei; până le pune, locul pe harta 3D */}
        <View style={s.hero}>
          {d.photos?.length ? (
            <Gallery base={baseUrl} photos={d.photos} style={{ aspectRatio: 4 / 3, maxHeight: 420 }}>
              <View style={s.heroTags} pointerEvents="none">{tags}</View>
            </Gallery>
          ) : (
            <>
              <MapThumb lat={d.lat} lon={d.lon} seed={d.id} zoom={16.6} pitch={60} style={{ aspectRatio: 16 / 9, maxHeight: 360 }} />
              <View style={s.heroMark}><View style={s.heroDot} /></View>
              <View style={s.heroTags}>{tags}</View>
            </>
          )}
        </View>

        <View style={{ gap: sp(1.5) }}>
          <T v="title" style={{ fontSize: 26, lineHeight: 30 }}>{d.title}</T>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            {d.host.host_rating ? (
              <>
                <Ionicons name="star" size={14} color={c.text} />
                <T v="strong">{d.host.host_rating.toFixed(1).replace('.', ',')}</T>
                <T v="sub" numberOfLines={1} style={{ flexShrink: 1 }}>
                  ({d.host.host_rating_n} {d.host.host_rating_n === 1 ? 'notă' : 'note'}), {d.address.split(',')[0]}
                </T>
              </>
            ) : <T v="sub" numberOfLines={1} style={{ flexShrink: 1 }}>Loc nou, {d.address.split(',')[0]}</T>}
          </View>
        </View>

        {/* faptele cheie, pe un rând */}
        <View style={s.facts}>
          <Fact icon={KIND_ICON[d.kind] ?? 'home'} color={KIND_COLOR[d.kind] ?? c.brand} label={KIND_LABEL[d.kind] ?? 'Loc privat'} />
          <Fact icon={d.covered ? 'umbrella' : 'sunny'} color={d.covered ? KIND_COLOR.subteran : c.amber} label={d.covered ? 'Acoperit' : 'Descoperit'} />
          <Fact icon={d.ev ? 'flash' : 'flash-off'} color={d.ev ? c.ok : c.faint} label={d.ev ? 'Încărcare EV' : 'Fără EV'} />
          <Fact icon="pricetag" color={KIND_COLOR.firma} label={`Max. ${d.day_cap_hours} ore plătite/zi`} />
        </View>

        <View style={s.sensor}>
          <IconTile icon="radio" color={c.brand} size={36} />
          <T v="body" style={{ flex: 1, fontSize: 14, lineHeight: 20 }}>
            <T v="strong" style={{ fontSize: 14 }}>Senzor ParkSync pe loc. </T>
            Vezi dacă locul e liber înainte să pleci, iar sosirea și plecarea se înregistrează singure.
          </T>
        </View>

        <View style={{ gap: sp(3) }}>
          <T v="h">Gazda ta</T>
          <Card><HostRow host={d.host} /></Card>
        </View>

        <View style={{ gap: sp(3) }}>
          <T v="h">Unde e</T>
          <View style={s.mapWrap}>
            <MapCanvas style={{ height: 190 }} interactive={false} center={{ latitude: d.lat, longitude: d.lon }} delta={0.006}
              pins={[{ id: 'spot', lat: d.lat, lon: d.lon, label: d.exact ? 'P' : '≈', tone: 'private' }]} />
          </View>
          <View style={{ flexDirection: 'row', gap: 8, alignItems: 'flex-start' }}>
            <Ionicons name={d.exact ? 'location' : 'lock-closed-outline'} size={16} color={d.exact ? c.brand : c.sub} style={{ marginTop: 2 }} />
            <T v="sub" style={{ flex: 1 }}>
              {d.exact ? d.address : 'Zona aproximativă. Adresa exactă, codul porții și indicațiile gazdei apar după rezervare.'}
            </T>
          </View>
        </View>

        <View style={{ gap: sp(2) }}>
          <T v="h">Când e liber</T>
          <Card style={{ gap: sp(1) }}>
            {d.windows.map((w) => <Row key={`${w.days.join()}-${w.start}`} k={daysLabel(w.days)} v={`${w.start} – ${w.end}`} />)}
          </Card>
        </View>

        {!d.mine ? (
          <FadeIn delay={240} style={{ gap: sp(3) }}>
            {d.subs ? (
              <Segmented value={kind} onChange={setKind} options={[{ value: 'once', label: 'O dată' }, { value: 'sub', label: 'Abonament' }]} />
            ) : <T v="label">Rezervarea ta</T>}

            {kind === 'once' ? (
              <>
                {fixedStart === null ? (
                  <View style={s.chips}>{STARTS.map((x) => <Chip key={x.v} label={x.label} active={offset === x.v} onPress={() => setOffset(x.v)} />)}</View>
                ) : null}
                <View style={s.chips}>{DURATIONS.map((x) => <Chip key={x} label={duration(x)} active={dur === x} onPress={() => setDur(x)} />)}</View>
                {q ? (
                  <Card style={{ gap: sp(2) }}>
                    <Row k="Interval" v={`${dayLabel(q.start_ts)}, ${hhmm(q.start_ts)} – ${hhmm(q.end_ts)}`} />
                    {q.ok && q.host_returns_ts ? (
                      <>
                        <Row k="Gazda se întoarce la" v={hhmm(q.host_returns_ts)} />
                        <Row k="Marja ta de încredere" v={`${q.buffer_min} min`} />
                        <Row k="Poți prelungi cel mult până la" v={hhmm(q.latest_end_ts ?? q.end_ts)} />
                      </>
                    ) : null}
                    <PriceBreakdown price={q.price} fee={q.service_fee} total={q.total}
                      note={q.capped ? `Plătești doar ${d.day_cap_hours} ore din ${duration(dur)}` : null} />
                  </Card>
                ) : null}
                {q && !q.ok && user ? <Notice tone="warn" text={q.reason ?? 'Locul nu poate fi rezervat în acest interval.'} /> : null}
              </>
            ) : (
              <>
                <T v="sub">Același loc, în aceleași zile și ore. Locul e al tău chiar dacă într-o zi nu vii, iar scorul nu scade.</T>
                <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap' }}>
                  {DAYS.map((x, di) => {
                    const on = days.includes(di);
                    return (
                      <Pressable key={di} accessibilityLabel={`Ziua ${di + 1}`} style={[s.day, on && s.dayOn]}
                        onPress={() => { tap(); setDays(on ? days.filter((y) => y !== di) : [...days, di].sort((a, b) => a - b)); }}>
                        <T v="strong" color={on ? c.onBrand : c.sub} style={{ fontSize: 13 }}>{x}</T>
                      </Pressable>
                    );
                  })}
                </View>
                <Card pad={3.5} style={{ gap: sp(3) }}>
                  <View style={s.between}><T v="sub">Sosesc la</T>
                    <Stepper value={subStart} min={0} max={subEnd - 60} step={30} format={toStr} onChange={setSubStart} /></View>
                  <View style={s.between}><T v="sub">Plec la</T>
                    <Stepper value={subEnd} min={subStart + 60} max={1440} step={30} format={toStr} onChange={setSubEnd} /></View>
                </Card>
                {!user ? <Notice tone="info" icon="person" text="Intră în cont ca să vezi prețul abonamentului." /> : null}
                {subQ.error && user ? <Notice tone="warn" text={subQ.error} /> : null}
                {sq ? (
                  <Card style={{ gap: sp(2) }}>
                    <Row k="Zile rezervate" v={`${sq.occurrences}, din ${dayLabel(sq.period_start)}`} />
                    <Row k="La bucată ar costa" v={lei(sq.vs_hourly)} />
                    <Row k={`Reducerea gazdei (${Math.round(sq.discount * 100)}%)${sq.capped ? ' și plafon' : ''}`} v={`−${lei(sq.gross - sq.subtotal)}`} vColor={c.ok} />
                    <PriceBreakdown price={sq.subtotal} fee={sq.driver_fee} total={sq.total}
                      note={`Economisești ${lei(sq.vs_hourly - sq.total)} față de rezervări la bucată`} />
                    {sq.skipped.length ? <T v="sub">Zile indisponibile, neincluse: {sq.skipped.join(', ')}.</T> : null}
                    <T v="sub">Se plătește la 4 săptămâni și se reînnoiește singur. Îl poți opri oricând; zilele deja plătite rămân ale tale.</T>
                  </Card>
                ) : null}
              </>
            )}

            {user && ready ? (
              <View style={{ gap: sp(2) }}>
                <T v="label">Plătești cu</T>
                <PayPicker value={pay} onChange={onPay} total={total} />
              </View>
            ) : null}
            {err ? <Notice text={err} /> : null}
            {user && !user.plate ? <Notice tone="info" icon="car" text="Adaugă numărul de înmatriculare în Profil înainte să rezervi." /> : null}
          </FadeIn>
        ) : (
          <Notice tone="info" icon="key" text="Acesta e locul tău. Îl administrezi din modul gazdă, la „Locurile mele”." />
        )}

        <View style={{ gap: sp(3) }}>
          <T v="h">De știut</T>
          <Know icon="calendar-clear" color={c.ok} title="Anulare gratuită"
            text={kind === 'once' && q ? `Până ${dayLabel(q.start_ts - 1800)} la ${hhmm(q.start_ts - 1800)} (cu 30 de minute înainte). După aceea, gazda primește jumătate.` : 'Până cu 30 de minute înainte de sosire. După aceea, gazda primește jumătate.'} />
          <Know icon="time" color={c.amber} title="Pleacă la timp" text="Minutele peste ora de plecare se plătesc dublu, pentru că gazda are nevoie de loc." />
          <Know icon="walk" color={c.bad} title="Neprezentare" text="Dacă nu ajungi în 30 de minute de la început, rezervarea se încheie și se plătește integral." />
        </View>

        {d.reviews?.length ? (
          <FadeIn delay={300} style={{ gap: sp(2.5) }}>
            <T v="label">Ce spun șoferii</T>
            {d.reviews.map((rv) => (
              <Card key={`${rv.ts}-${rv.by}`} pad={3.5} style={{ gap: 4 }}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 2 }}>
                  {[0, 1, 2, 3, 4].map((k) => <Ionicons key={k} name="star" size={13} color={k < rv.stars ? c.amber : c.line} />)}
                  <T v="sub" style={{ marginLeft: sp(1.5) }}>{rv.by}</T>
                </View>
                <T v="body">{rv.comment}</T>
              </Card>
            ))}
          </FadeIn>
        ) : null}
      </ScrollView>

      {!d.mine ? (
        <View style={s.cta}>
          <View style={s.ctaInner}>
            <View style={{ flex: 1 }}>
              <T v="num" style={{ fontSize: 22, lineHeight: 26 }}>{ready ? lei(total) : `${lei(d.price)} / oră`}</T>
              <T v="sub" numberOfLines={1}>{kind === 'sub' ? 'total la 4 săptămâni' : ready && q ? `total, ${hhmm(q.start_ts)}–${hhmm(q.end_ts)}` : 'plus taxa de serviciu de 7%'}</T>
            </View>
            <Button style={{ flex: 1.4 }} label={!user ? 'Intră în cont' : kind === 'sub' ? 'Abonează-te' : 'Plătește și rezervă'}
              icon={user ? (kind === 'sub' ? 'repeat' : 'lock-closed') : 'person'}
              onPress={act} loading={busy} disabled={Boolean(user) && !canPay} />
          </View>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(4), gap: sp(6), paddingBottom: sp(30), maxWidth: 720, width: '100%', alignSelf: 'center' },
  hero: { marginHorizontal: -sp(4), marginTop: -sp(4) },
  heroMark: { position: 'absolute', left: '50%', top: '50%', marginLeft: -16, marginTop: -16, width: 32, height: 32, borderRadius: 16, backgroundColor: 'rgba(255,255,255,.92)', alignItems: 'center', justifyContent: 'center' },
  heroDot: { width: 16, height: 16, borderRadius: 8, backgroundColor: c.brand, borderWidth: 3, borderColor: c.time },
  heroTags: { position: 'absolute', left: sp(4), top: sp(3), flexDirection: 'row', gap: 6 },
  facts: { flexDirection: 'row', borderTopWidth: 1, borderBottomWidth: 1, borderColor: c.line, paddingVertical: sp(3.5) },
  fact: { flex: 1, alignItems: 'center', gap: sp(2), paddingHorizontal: 2 },
  sensor: { flexDirection: 'row', gap: sp(3), alignItems: 'center', backgroundColor: c.brandTint, borderRadius: r.m, padding: sp(3.5) },
  mapWrap: { borderRadius: 18, overflow: 'hidden', borderWidth: 1, borderColor: c.line },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  between: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  day: { width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center', backgroundColor: c.sunken },
  dayOn: { backgroundColor: c.brand },
  ctaInner: { flexDirection: 'row', alignItems: 'center', gap: sp(4), width: '100%', maxWidth: 720, alignSelf: 'center' },
  cta: { position: 'absolute', left: 0, right: 0, bottom: 0, padding: sp(4), paddingBottom: sp(6), backgroundColor: c.surface, borderTopWidth: 1, borderTopColor: c.line, ...lift(2) },
});
