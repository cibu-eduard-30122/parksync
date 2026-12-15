// Profil: comutatorul șofer / gazdă, scorul de încredere explicat, soldul, plățile, verificările contului și conexiunea.
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { Linking, ScrollView, StyleSheet, Switch, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Avatar, Button, Card, errorText, FadeIn, Field, IconTile, Notice, Press, Row, ScoreRing, Segmented, success, T, Tag, type IconName } from '@/components/ui';
import { api, defaultBaseUrl, type User } from '@/lib/api';
import { lei, minutes } from '@/lib/format';
import { setMood, useMoodChoice, type Mood } from '@/lib/mood';
import { LEAD_MIN, remindersEnabled, remindersSupported, setRemindersEnabled, syncReminders } from '@/lib/reminders';
import { useParkSync } from '@/lib/store';
import { c, KIND_COLOR, scoreColor, sp } from '@/lib/theme';

export default function ProfileScreen() {
  const router = useRouter();
  const { user, refreshUser } = useParkSync();
  useFocusEffect(useCallback(() => {
    refreshUser().catch(() => undefined);
  }, [refreshUser]));

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <ScrollView contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
        <T v="display">Profil</T>
        {user ? <ModeCard /> : null}
        {user ? <Account user={user} /> : (
          <Card style={{ gap: sp(4) }}>
            <View style={{ gap: sp(1) }}>
              <T v="h">Intră în cont</T>
              <T v="sub">Harta și parcările publice merg și fără cont. Cu un cont ai în plus:</T>
            </View>
            <Perk icon="shield-checkmark" color={c.brand} title="Locuri private garantate" text="Rezervi în curți, garaje și parcări de firmă." />
            <Perk icon="time" color={c.amber} title="Plătești doar cât stai" text="Prețul total îl vezi înainte să rezervi." />
            <Perk icon="key" color={KIND_COLOR.curte} title="Câștigi din locul tău gol" text="Îl pui pe hartă în câteva minute." />
            <Button label="Intră în cont sau creează unul" onPress={() => router.push('/auth')} />
          </Card>
        )}
        {user && remindersSupported ? <Reminders /> : null}
        <MapMood />
        <Server key={user?.id ?? 0} />
        <T v="sub" style={{ textAlign: 'center' }}>
          ParkSync, proiect la Rețele de Calculatoare, UTCN.{'\n'}Ocuparea parcărilor publice e simulată. Date hartă © OpenStreetMap.
        </T>
        <View style={{ height: sp(6) }} />
      </ScrollView>
    </SafeAreaView>
  );
}

function Account({ user }: { user: User }) {
  const router = useRouter();
  const { baseUrl, token, setUser, signOut } = useParkSync();
  const t = user.trust;
  const [plate, setPlate] = useState(user.plate);
  const [phone, setPhone] = useState(user.phone);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const update = async (name: string, body: Parameters<typeof api.updateMe>[2]) => {
    if (!token) return;
    setBusy(name);
    setErr(null);
    try {
      setUser(await api.updateMe(baseUrl, token, body));
      success();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(null);
    }
  };

  const checks: { key: 'email' | 'phone' | 'plate'; label: string; value: string }[] = [
    { key: 'email', label: 'Email', value: user.email },
    { key: 'phone', label: 'Telefon', value: user.phone || 'necompletat' },
    { key: 'plate', label: 'Număr de înmatriculare', value: user.plate || 'necompletat' },
  ];

  return (
    <>
      <FadeIn>
        <Card pad={5} style={{ gap: sp(4) }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3.5) }}>
            <Avatar name={user.name} size={56} />
            <View style={{ flex: 1 }}>
              <T v="title">{user.name}</T>
              <T v="sub">{user.email}</T>
            </View>
          </View>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(5) }}>
            <ScoreRing ticks value={t.score} size={120} stroke={8} />
            <View style={{ flex: 1, gap: 4 }}>
              <T v="label">Scor de încredere</T>
              <T v="title" color={scoreColor(t.score)}>{t.level}</T>
              <T v="sub">Pleci cu {minutes(t.buffer_min)} înainte de întoarcerea gazdei.</T>
            </View>
          </View>
          <View>
            <Row k="Plecări la timp" v={t.on_time_pct === null ? 'încă nicio rezervare' : `${t.on_time_pct}% din ${t.completed}`} />
            <Row k="Întârzieri" v={t.late ? `${t.late} (în medie ${t.avg_late_min} min)` : 'niciuna'} vColor={t.late ? c.warn : undefined} />
            <Row k="Neprezentări" v={String(t.noshow)} vColor={t.noshow ? c.bad : undefined} />
            <Row k="Nota de la gazde" v={t.rating ? `${t.rating.toFixed(1)} din 5 (${t.rating_n} note)` : 'fără note încă'} />
            <Row k="Verificări" v={`${t.verified} din 3`} />
          </View>
          <View style={s.tip}>
            <Ionicons name="trending-up" size={16} color={c.brand} />
            <T v="sub" style={{ flex: 1 }}>{t.next_level_tip}</T>
          </View>
        </Card>
      </FadeIn>

      <FadeIn delay={60} style={{ flexDirection: 'row', gap: sp(3) }}>
        <Press onPress={() => router.push('/wallet')} outerStyle={{ flex: 1 }}>
          <Card style={{ gap: 2 }}>
            <T v="label">Sold</T>
            <T v="num" color={c.brand}>{lei(user.wallet)}</T>
            <T v="sub">Câștiguri și virări</T>
          </Card>
        </Press>
        <Press onPress={() => router.push('/payments')} outerStyle={{ flex: 1 }}>
          <Card style={{ gap: 2 }}>
            <T v="label">Plăți</T>
            <Ionicons name="card" size={26} color={c.text} style={{ marginVertical: 2 }} />
            <T v="sub">Card, Google Pay, Apple Pay</T>
          </Card>
        </Press>
      </FadeIn>

      <FadeIn delay={120}>
        <Card style={{ gap: sp(3.5) }}>
          <T v="h">Verificarea contului</T>
          <T v="sub">Fiecare verificare adaugă puncte la scor și îi arată gazdei că ești cine spui că ești.</T>
          {checks.map((ch) => (
            <View key={ch.key} style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
              <Ionicons name={user.verified[ch.key] ? 'checkmark-circle' : 'ellipse-outline'} size={22} color={user.verified[ch.key] ? c.brand : c.faint} />
              <View style={{ flex: 1 }}>
                <T v="strong">{ch.label}</T>
                <T v="sub" numberOfLines={1}>{ch.value}</T>
              </View>
              {user.verified[ch.key] ? <Tag label="Verificat" tone="brand" /> : (
                <Button small kind="secondary" label="Verifică" loading={busy === ch.key} onPress={() => update(ch.key, { verify: [ch.key] })} />
              )}
            </View>
          ))}
          <Field label="Număr de înmatriculare" value={plate} onChangeText={setPlate} autoCapitalize="characters" placeholder="CJ 01 ABC" />
          <Field label="Telefon" value={phone} onChangeText={setPhone} keyboardType="phone-pad" placeholder="07xx xxx xxx" />
          {err ? <Notice text={err} /> : null}
          <Button small kind="secondary" label="Salvează datele" loading={busy === 'save'} disabled={plate === user.plate && phone === user.phone}
            onPress={() => update('save', { ...(plate !== user.plate ? { plate } : {}), ...(phone !== user.phone ? { phone } : {}) })} />
          <T v="sub">În acest prototip verificarea se face dintr-o apăsare; într-o versiune publică ar fi cod pe email/SMS și talonul mașinii.</T>
        </Card>
      </FadeIn>

      <Button kind="ghost" icon="log-out" label="Ieși din cont" onPress={signOut} />
    </>
  );
}

function Reminders() {
  const { baseUrl, token } = useParkSync();
  const [on, setOn] = useState<boolean | null>(null);
  const [blocked, setBlocked] = useState(false);
  useEffect(() => {
    remindersEnabled().then(setOn);
  }, []);
  const toggle = async (v: boolean) => {
    setOn(v);
    const granted = await setRemindersEnabled(v);
    setBlocked(v && !granted);
    // reprogramează (sau anulează) imediat, fără să aștepte sincronizarea de la minut
    if (token) api.bookings(baseUrl, token).then((r) => syncReminders(r.as_driver), () => undefined);
  };
  return (
    <Card style={{ gap: sp(3) }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
        <View style={{ flex: 1, gap: 2 }}>
          <T v="h">Notificări de plecare</T>
          <T v="sub">Cu {LEAD_MIN} minute înainte de începutul și de sfârșitul rezervării, la ora de plecare și dacă ai întârziat.</T>
        </View>
        <Switch value={Boolean(on)} disabled={on === null} onValueChange={toggle} trackColor={{ true: c.brand, false: c.line }} thumbColor="#FFFFFF" />
      </View>
      {blocked ? (
        <>
          <Notice tone="bad" text="Telefonul blochează notificările pentru aplicație. Le poți porni din setările sistemului." />
          <Button small kind="secondary" label="Deschide setările" onPress={() => Linking.openSettings()} />
        </>
      ) : null}
    </Card>
  );
}

/** Harta de noapte: implicit automat, după oră (19:00–07:00); aici se poate fixa zi sau noapte. */
function MapMood() {
  const choice = useMoodChoice();
  return (
    <Card style={{ gap: sp(3) }}>
      <View style={{ gap: 2 }}>
        <T v="h">Harta de noapte</T>
        <T v="sub">Automat, harta se întunecă între 19:00 și 07:00, ca să nu te orbească la volan.</T>
      </View>
      <Segmented<'auto' | Mood> value={choice ?? 'auto'} onChange={(v) => setMood(v === 'auto' ? null : v)}
        options={[{ value: 'auto', label: 'Automat' }, { value: 'day', label: 'Zi' }, { value: 'night', label: 'Noapte' }]} />
    </Card>
  );
}

/** Comutatorul dintre cele două interfețe, ca „Treci la găzduire” de la Airbnb. */
function ModeCard() {
  const router = useRouter();
  const { mode, setMode } = useParkSync();
  const host = mode === 'host';
  const flip = () => {
    setMode(host ? 'driver' : 'host');
    router.replace(host ? '/' : '/host');
  };
  return (
    <Press onPress={flip} label={host ? 'Treci pe modul șofer' : 'Treci pe modul gazdă'} style={s.mode}>
      <View style={s.modeIcon}><Ionicons name={host ? 'car-sport' : 'key'} size={20} color={c.onBrand} /></View>
      <View style={{ flex: 1 }}>
        <T v="strong" color={c.onBrand}>{host ? 'Treci pe modul șofer' : 'Treci pe modul gazdă'}</T>
        <T v="sub" color={c.onBrand} style={{ opacity: 0.8 }}>
          {host ? 'Caută și rezervă locuri în oraș.' : 'Închiriază-ți locul cât nu-l folosești și vezi cât câștigi.'}
        </T>
      </View>
      <Ionicons name="swap-horizontal" size={20} color={c.onBrand} />
    </Press>
  );
}

function Server() {
  const { baseUrl, setBaseUrl, conn } = useParkSync();
  const [url, setUrl] = useState(baseUrl);
  const [test, setTest] = useState<{ ok: boolean; text: string } | null>(null);
  const check = async () => {
    setTest({ ok: true, text: 'Se verifică…' });
    try {
      const sum = await api.summary(url.trim());
      setTest({ ok: true, text: `Merge: ${sum.lots_live} parcări publice live.` });
    } catch (e) {
      setTest({ ok: false, text: errorText(e) });
    }
  };
  return (
    <Card style={{ gap: sp(3) }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
          <IconTile icon="server" color={c.sub} size={36} />
          <T v="h">Server</T>
        </View>
        <Tag label={conn === 'online' ? 'Conectat' : conn === 'offline' ? 'Deconectat' : 'Se conectează'} tone={conn === 'online' ? 'ok' : conn === 'offline' ? 'bad' : 'warn'} />
      </View>
      <Field label="Adresa backend-ului" value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url"
        hint="Laptopul pe care rulează run_live.py --lan, în aceeași rețea Wi-Fi cu telefonul." />
      {test ? <Notice tone={test.ok ? 'info' : 'bad'} text={test.text} /> : null}
      <View style={{ flexDirection: 'row', gap: sp(2.5) }}>
        <Button small kind="secondary" style={{ flex: 1 }} label="Testează" onPress={check} />
        <Button small kind="secondary" style={{ flex: 1 }} label="Implicit" onPress={() => setUrl(defaultBaseUrl())} />
        <Button small style={{ flex: 1 }} label="Salvează" disabled={url.trim() === baseUrl} onPress={() => setBaseUrl(url)} />
      </View>
    </Card>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(3.5), maxWidth: 640, width: '100%', alignSelf: 'center' },
  tip: { flexDirection: 'row', gap: 10, backgroundColor: c.brandTint, borderRadius: 14, padding: sp(3.5) },
  mode: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.ink, borderRadius: 18, padding: sp(4) },
  modeIcon: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,0.14)' },
});

/** Un avantaj al contului: iconiță colorată, titlu și o frază. */
function Perk({ icon, color, title, text }: { icon: IconName; color: string; title: string; text: string }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
      <IconTile icon={icon} color={color} />
      <View style={{ flex: 1, gap: 1 }}>
        <T v="strong">{title}</T>
        <T v="sub">{text}</T>
      </View>
    </View>
  );
}
