// O rezervare, desenată ca un tichet de parcare: sus discul cu timpul rămas și ora de plecare pe galben,
// sub linia perforată locul, gazda și plata.
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Linking, Platform, ScrollView, StyleSheet, Text, View } from 'react-native';

import { statusOf } from '@/components/cards';
import { MapCanvas } from '@/components/MapCanvas';
import { Avatar, Button, errorText, Loading, Notice, Row, ScoreRing, Stars, success, T, Tag, useLoad, useNow } from '@/components/ui';
import { api, type Booking } from '@/lib/api';
import { dayLabel, duration, hhmm, lei, METHOD_LABEL, minutes } from '@/lib/format';
import { LEAD_MIN, remindersEnabled, remindersSupported, syncReminders } from '@/lib/reminders';
import { useParkSync } from '@/lib/store';
import { c, font, r, sp } from '@/lib/theme';

function navigate(lat: number, lon: number) {
  const web = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}&travelmode=driving`;
  if (Platform.OS === 'android') Linking.openURL(`google.navigation:q=${lat},${lon}`).catch(() => Linking.openURL(web));
  else Linking.openURL(web);
}

export default function BookingScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { baseUrl, token, refreshUser, summary } = useParkSync();
  const now = useNow(1000);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [stars, setStars] = useState(0);

  // la fiecare 3 s: sosirea și plecarea vin de la senzor, iar ecranul trebuie să le arate imediat
  const list = useLoad(() => (token ? api.bookings(baseUrl, token) : Promise.resolve(null)), [baseUrl, token, Math.floor(now / 3)]);
  const b = list.data ? [...list.data.as_driver, ...list.data.as_host].find((x) => x.id === Number(id)) : undefined;

  // prelungire, plecare sau anulare: notificările de plecare se mută imediat, nu la următoarea sincronizare
  const drv = list.data?.as_driver;
  const sig = drv?.map((x) => `${x.id}:${x.status}:${x.end_ts}`).join();
  const [remind, setRemind] = useState(false);
  useEffect(() => {
    if (!drv) return;
    syncReminders(drv);
    remindersEnabled().then(setRemind);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig]);

  const act = async (name: string, fn: () => Promise<Booking>) => {
    if (!token) return;
    setBusy(name);
    setErr(null);
    try {
      await fn();
      success();
      refreshUser().catch(() => undefined);
      list.reload();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(null);
      setConfirmCancel(false);
    }
  };

  if (!b || !token) return <View style={{ flex: 1, backgroundColor: c.bg }}>{list.error ? <View style={{ padding: sp(5) }}><Notice text={list.error} /></View> : <Loading />}</View>;

  const driver = b.role === 'driver';
  const st = statusOf(b);
  const live = b.status === 'active';
  const overdue = live && now > b.end_ts;
  const total = b.end_ts - b.start_ts;
  const left = b.end_ts - now;
  const canArrive = now >= b.start_ts - 600;
  const open = b.status === 'confirmed' || live;
  const sensor = b.sensor;
  const sensed = Boolean(sensor?.healthy);
  const demoCar = (action: 'arrive' | 'leave') => act(action, async () => {
    await api.demoCar(baseUrl, token, b.id, action);
    return b;
  });

  return (
    <ScrollView style={{ flex: 1, backgroundColor: c.bg }} contentContainerStyle={s.wrap}>
      <View style={s.ticket}>
        <View style={s.head}>
          <Tag label={st.label} tone={st.tone} />
          {live ? (
            <ScoreRing ticks size={196} stroke={9} value={overdue ? 100 : Math.max(0, (100 * left) / total)} color={overdue ? c.bad : c.brand}>
              <View style={{ alignItems: 'center' }}>
                <T v="sub">{overdue ? 'depășit cu' : driver ? 'mai ai' : 'pleacă în'}</T>
                <Text style={[s.clock, overdue && { color: c.badText }]}>{duration(Math.abs(left) / 60)}</Text>
              </View>
            </ScoreRing>
          ) : b.status === 'confirmed' ? (
            <View style={{ alignItems: 'center', gap: 2 }}>
              <T v="sub">{dayLabel(b.start_ts) === 'azi' ? (b.start_ts > now ? `începe în ${duration((b.start_ts - now) / 60)}` : 'a început la') : `${dayLabel(b.start_ts)}, de la`}</T>
              <Text style={s.clock}>{hhmm(b.start_ts)}</Text>
            </View>
          ) : (
            <View style={{ alignItems: 'center', gap: 4 }}>
              <T v="sub">{dayLabel(b.start_ts)}</T>
              <Text style={[s.clock, { fontSize: 40, lineHeight: 44 }]}>{hhmm(b.start_ts)} – {hhmm(b.end_ts)}</Text>
              {b.status === 'completed' ? (
                <Tag label={b.late_min ? `Plecare cu ${b.late_min} min întârziere` : 'Plecare la timp'} tone={b.late_min ? 'bad' : 'ok'} icon={b.late_min ? 'alert-circle' : 'checkmark-circle'} />
              ) : null}
            </View>
          )}
        </View>

        {open ? (
          <View style={[s.leave, overdue && { backgroundColor: c.bad }]}>
            <T v="strong" color={overdue ? '#FFFFFF' : c.onTime}>{driver ? 'Pleacă până la' : 'Trebuie să plece până la'}</T>
            <Text style={[s.leaveTime, overdue && { color: '#FFFFFF' }]}>{hhmm(b.end_ts)}</Text>
          </View>
        ) : null}

        {open ? (
          <T v="sub" style={{ paddingHorizontal: sp(5), paddingTop: sp(3), textAlign: 'center' }}>
            {overdue && driver
              ? 'Întârzierea se taxează dublu și îți scade scorul de încredere. Eliberează locul cât mai repede.'
              : driver ? `Gazda se întoarce la ${hhmm(b.host_returns_ts)}. Marja ta de încredere e de ${minutes(b.buffer_min)}.`
                : `Te întorci la ${hhmm(b.host_returns_ts)}. Șoferul are o marjă de ${minutes(b.buffer_min)}.`}
          </T>
        ) : null}

        {open && driver && remindersSupported && remind && !overdue ? (
          <View style={s.remind}>
            <Ionicons name="notifications" size={14} color={c.sub} />
            <T v="sub">Te anunțăm cu {LEAD_MIN} minute înainte de plecare</T>
          </View>
        ) : null}

        <View style={s.perforation}>
          <View style={[s.notch, { left: -11 }]} />
          <View style={s.dashes} />
          <View style={[s.notch, { right: -11 }]} />
        </View>

        <View style={s.stub}>
          <View style={{ gap: 2 }}>
            <T v="h">{b.spot.title}</T>
            <T v="sub" style={{ fontSize: 15 }}>{b.spot.address}</T>
          </View>
          {b.spot.access_notes ? (
            <View style={s.access}>
              <Ionicons name="key" size={16} color={c.brand} style={{ marginTop: 2 }} />
              <T v="body" style={{ flex: 1 }}>{b.spot.access_notes}</T>
            </View>
          ) : null}
          <View style={s.mapWrap}>
            <MapCanvas style={{ height: 132 }} interactive={false} center={{ latitude: b.spot.lat, longitude: b.spot.lon }} delta={0.005}
              pins={[{ id: 'spot', lat: b.spot.lat, lon: b.spot.lon, label: 'P', tone: 'private' }]} />
          </View>
          <View>
            <Row k="Interval" v={`${hhmm(b.start_ts)} – ${hhmm(b.end_ts)} (${duration(total / 60)})`} />
            {b.checkin_ts ? <Row k="Sosire" v={`${hhmm(b.checkin_ts)}, ${b.checkin_src === 'senzor' ? 'văzută de senzor' : 'confirmată în aplicație'}`} /> : null}
            {b.checkout_ts ? <Row k="Plecare" v={`${hhmm(b.checkout_ts)}, ${b.checkout_src === 'senzor' ? 'văzută de senzor' : 'confirmată în aplicație'}`} /> : null}
            {driver ? (
              b.pay_method === 'abonament' ? <Row k="Plată" v="inclusă în abonament" /> : (
                <>
                  <Row k="Prețul gazdei" v={lei(b.price)} />
                  <Row k="Taxă de serviciu" v={lei(b.driver_fee)} />
                  <Row k={b.status === 'confirmed' || b.status === 'active' ? 'Blocat acum' : 'Total plătit'} v={lei(b.total)} vColor={c.brand} />
                  <Row k="Metoda" v={METHOD_LABEL[b.pay_method] ?? b.pay_method} />
                </>
              )
            ) : (
              <>
                <Row k="Prețul tău" v={lei(b.price + b.late_fee)} />
                <Row k="Comision ParkSync" v={`−${lei(b.host_fee)}`} />
                <Row k="Primești" v={lei(b.payout)} vColor={c.brand} />
              </>
            )}
            {b.late_fee ? <Row k={driver ? 'Taxă de depășire' : 'din care depășire'} v={lei(b.late_fee)} vColor={driver ? c.bad : undefined} /> : null}
            {b.plate ? <Row k="Mașina" v={b.plate} /> : null}
          </View>
          <View style={s.person}>
            <Avatar name={b.other.name} size={40} />
            <View style={{ flex: 1 }}>
              <T v="sub">{driver ? 'Gazda ta' : 'Șoferul'}</T>
              <T v="strong">{b.other.name}</T>
            </View>
            <View style={{ alignItems: 'flex-end' }}>
              <Text style={s.score}>{b.other.score}</Text>
              <T v="sub">scor</T>
            </View>
          </View>
        </View>
      </View>

      {err ? <Notice text={err} /> : null}

      {open && sensor ? <SensorCard sensor={sensor} driver={driver} live={live} /> : null}

      {driver && open ? (
        <View style={{ gap: sp(2.5) }}>
          {b.status === 'confirmed' ? (
            sensed ? (
              <Button kind="ghost" label={canArrive ? 'Senzorul nu mă vede: confirm sosirea' : `Poți ajunge de la ${hhmm(b.start_ts - 600)}`}
                disabled={!canArrive} loading={busy === 'in'} onPress={() => act('in', () => api.bookingAction(baseUrl, token, b.id, 'checkin'))} />
            ) : (
              <Button label={canArrive ? 'Am ajuns' : `Poți ajunge de la ${hhmm(b.start_ts - 600)}`} icon="checkmark-circle" disabled={!canArrive}
                loading={busy === 'in'} onPress={() => act('in', () => api.bookingAction(baseUrl, token, b.id, 'checkin'))} />
            )
          ) : sensed ? (
            <Button kind="ghost" label="Am plecat, dar senzorul n-a observat" loading={busy === 'out'}
              onPress={() => act('out', () => api.bookingAction(baseUrl, token, b.id, 'checkout'))} />
          ) : (
            <Button label="Am plecat" icon="exit-outline" loading={busy === 'out'} onPress={() => act('out', () => api.bookingAction(baseUrl, token, b.id, 'checkout'))} />
          )}
          <View style={{ flexDirection: 'row', gap: sp(2.5) }}>
            <Button style={{ flex: 1 }} kind="ghost" icon="navigate-outline" label="Navighează" onPress={() => navigate(b.spot.lat, b.spot.lon)} />
            {live && !overdue ? (
              <Button style={{ flex: 1 }} kind="ghost" icon="add" label="30 de minute" loading={busy === 'ext'}
                onPress={() => act('ext', () => api.extend(baseUrl, token, b.id, 30))} />
            ) : null}
          </View>
        </View>
      ) : null}

      {driver && open && sensor && summary?.demo ? (
        <View style={s.demo}>
          <T v="strong">Simulare pentru prezentare</T>
          <T v="sub">
            Nu ai o mașină pe acest loc. Mut-o pe cea simulată: senzorul {sensor.label} o detectează și trimite citirea prin gateway și MQTT,
            exact ca un senzor real.
          </T>
          <View style={{ flexDirection: 'row', gap: sp(2.5) }}>
            <Button small style={{ flex: 1 }} kind="secondary" icon="enter-outline" label="Mașina intră" loading={busy === 'arrive'}
              disabled={sensor.occupied === true || !canArrive} onPress={() => demoCar('arrive')} />
            <Button small style={{ flex: 1 }} kind="secondary" icon="exit-outline" label="Mașina pleacă" loading={busy === 'leave'}
              disabled={sensor.occupied !== true} onPress={() => demoCar('leave')} />
          </View>
        </View>
      ) : null}

      {b.can_review ? (
        <View style={s.review}>
          <T v="h">{driver ? 'Cum a fost locul?' : 'Cum a fost șoferul?'}</T>
          <Stars value={stars} onChange={setStars} />
          <Button small label="Trimite nota" disabled={!stars} loading={busy === 'rev'} onPress={() => act('rev', () => api.review(baseUrl, token, b.id, stars, ''))} />
        </View>
      ) : null}

      {b.can_cancel ? (
        <View style={{ gap: sp(2) }}>
          <Button kind={confirmCancel ? 'danger' : 'ghost'} label={confirmCancel ? 'Confirmă anularea' : 'Anulează rezervarea'} loading={busy === 'cancel'}
            onPress={() => (confirmCancel ? act('cancel', () => api.bookingAction(baseUrl, token, b.id, 'cancel')) : setConfirmCancel(true))} />
          <T v="sub" style={{ textAlign: 'center' }}>
            {driver
              ? b.free_cancel ? 'Anularea e gratuită până cu 30 de minute înainte.' : 'Cu mai puțin de 30 de minute înainte, gazda păstrează jumătate.'
              : 'Dacă anulezi tu, șoferul primește banii înapoi, iar scorul tău de gazdă scade.'}
          </T>
        </View>
      ) : null}
    </ScrollView>
  );
}

/** Starea senzorului locului: ce vede acum și ce face cu rezervarea. */
function SensorCard({ sensor, driver, live }: { sensor: NonNullable<Booking['sensor']>; driver: boolean; live: boolean }) {
  const state = !sensor.healthy
    ? sensor.obstructed ? 'pare acoperit' : 'nu răspunde'
    : sensor.occupied ? 'vede o mașină pe loc' : 'vede locul liber';
  const tone = !sensor.healthy ? c.warn : sensor.occupied ? c.brand : c.ok;
  const explain = !sensor.healthy
    ? 'Până revine, confirmă sosirea și plecarea din aplicație.'
    : live
      ? driver ? 'Când pleci, senzorul vede locul liber și rezervarea se încheie singură, cu ora exactă.' : 'Rezervarea se încheie singură când senzorul vede locul liber.'
      : driver ? 'Când parchezi, senzorul te vede și rezervarea pornește singură.' : 'Rezervarea pornește singură când senzorul vede mașina.';
  return (
    <View style={s.sensor}>
      <View style={[s.sensorDot, { backgroundColor: tone }]} />
      <View style={{ flex: 1, gap: 2 }}>
        <T v="strong">Senzorul locului {state}</T>
        <T v="sub">{explain}</T>
        <T v="sub" color={c.faint}>{sensor.label}{sensor.age_s !== null ? `, ultima citire acum ${sensor.age_s < 60 ? `${sensor.age_s} s` : `${Math.round(sensor.age_s / 60)} min`}` : ''}</T>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  remind: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, paddingTop: sp(2) },
  sensor: { flexDirection: 'row', gap: sp(3), alignItems: 'flex-start', backgroundColor: c.surface, borderRadius: r.l, padding: sp(4) },
  sensorDot: { width: 10, height: 10, borderRadius: 5, marginTop: 6 },
  demo: { gap: sp(2), borderWidth: 1, borderStyle: 'dashed', borderColor: c.line, borderRadius: r.l, padding: sp(4) },
  wrap: { padding: sp(4), gap: sp(4), paddingBottom: sp(14), maxWidth: 640, width: '100%', alignSelf: 'center' },
  ticket: { backgroundColor: c.surface, borderRadius: r.l },
  head: { alignItems: 'center', gap: sp(3), paddingTop: sp(5), paddingBottom: sp(4) },
  clock: { fontFamily: font.num, fontSize: 52, lineHeight: 54, color: c.text, fontVariant: ['tabular-nums'] },
  // ora de plecare: singurul loc din aplicație unde galbenul umple o bandă întreagă
  leave: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', backgroundColor: c.time, marginHorizontal: sp(4), borderRadius: r.m, paddingHorizontal: sp(4), paddingVertical: sp(2) },
  leaveTime: { fontFamily: font.num, fontSize: 36, lineHeight: 40, color: c.onTime, fontVariant: ['tabular-nums'] },
  perforation: { height: 22, justifyContent: 'center', marginTop: sp(4) },
  notch: { position: 'absolute', width: 22, height: 22, borderRadius: 11, backgroundColor: c.bg },
  dashes: { marginHorizontal: sp(5), borderTopWidth: 1.5, borderStyle: 'dashed', borderColor: c.line },
  stub: { padding: sp(4), paddingTop: sp(3), gap: sp(3.5) },
  access: { flexDirection: 'row', gap: 10, backgroundColor: c.brandTint, borderRadius: r.s, padding: sp(3) },
  mapWrap: { borderRadius: r.m, overflow: 'hidden' },
  person: { flexDirection: 'row', alignItems: 'center', gap: sp(3), paddingTop: sp(3), borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: c.line },
  score: { fontFamily: font.num, fontSize: 24, lineHeight: 26, color: c.text },
  review: { backgroundColor: c.surface, borderRadius: r.l, padding: sp(4), alignItems: 'center', gap: sp(3) },
});
