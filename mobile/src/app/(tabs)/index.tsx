// Acasă, cu harta în centru (ca Uber/Airbnb): orașul în perspectivă, cu clădiri 3D și prețurile locurilor
// pe hartă. Deasupra, căutarea pe sticlă și filtrele; jos, o foaie cu locurile din apropiere, sincronizată cu
// acele (glisezi cardul → harta zboară la loc; atingi acul → cardul lui vine în față).
// Pe ecran lat (site): panou în stânga cu căutarea și lista, harta în restul ecranului.
import { Ionicons } from '@expo/vector-icons';
import { BlurView } from 'expo-blur';
import { Redirect, useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState, type ComponentRef, type ReactNode } from 'react';
import { Animated, Easing, Platform, ScrollView, StyleSheet, Text, useWindowDimensions, View, type NativeScrollEvent, type NativeSyntheticEvent, type ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { MarkBay, Wordmark } from '@/components/brand';
import { ListingCard } from '@/components/cards';
import { FocusCarousel } from '@/components/FocusCarousel';
import { MapCanvas, type MapHandle, type Pin } from '@/components/MapCanvas';
import { Sheet } from '@/components/Sheet';
import { Button, IconButton, Press, T, tap, useLoad, useNow, useReducedMotion, type IconName } from '@/components/ui';
import { api, type Booking, type MatchOption } from '@/lib/api';
import { hhmm, shortLei } from '@/lib/format';
import { useMood } from '@/lib/mood';
import { useParkSync } from '@/lib/store';
import { availabilityColor, c, font, KIND_COLOR, lift, r, sp, night as NIGHT, deepOf } from '@/lib/theme';

type Filter = 'toate' | 'curte' | 'garaj' | 'bloc' | 'firma' | 'acoperit' | 'ev' | 'abonament' | 'publice';
const FILTERS: { v: Filter; label: string; icon?: IconName; color?: string }[] = [
  { v: 'toate', label: 'Toate' },
  { v: 'curte', label: 'Curți', icon: 'home', color: KIND_COLOR.curte },
  { v: 'garaj', label: 'Garaje', icon: 'cube', color: KIND_COLOR.garaj },
  { v: 'bloc', label: 'La bloc', icon: 'business', color: KIND_COLOR.bloc },
  { v: 'firma', label: 'Firme', icon: 'briefcase', color: KIND_COLOR.firma },
  { v: 'abonament', label: 'Abonament', icon: 'repeat' },
  { v: 'acoperit', label: 'Acoperit', icon: 'umbrella-outline' },
  { v: 'ev', label: 'EV', icon: 'flash-outline' },
  { v: 'publice', label: 'Publice', icon: 'car', color: c.brand },
];

function keep(f: Filter, x: { kind?: string | null; covered?: boolean; ev?: boolean; subs?: boolean }, isPublic: boolean): boolean {
  if (f === 'toate') return true;
  if (f === 'publice') return isPublic;
  if (isPublic) return f === 'acoperit' ? Boolean(x.covered) : false;
  if (f === 'acoperit') return Boolean(x.covered);
  if (f === 'ev') return Boolean(x.ev);
  if (f === 'abonament') return Boolean(x.subs);
  return x.kind === f;
}
const keyOf = (o: MatchOption) => `${o.type === 'private' ? 'S' : 'L'}:${o.id}`;

export default function HomeScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  const wide = width >= 900;
  const map = useRef<MapHandle>(null);
  const carousel = useRef<ComponentRef<typeof ScrollView>>(null);
  const { lots, pins, summary, conn, position, locationGranted, refreshLocation, baseUrl, token, user, ready, mode, setMode, reload } = useParkSync();
  const [filter, setFilter] = useState<Filter>('toate');
  const [selected, setSelected] = useState<string | null>(null);
  // pe ecran lat: acul atins pe hartă (nu cel peste care trece mouse-ul în listă), arătat ca card plutitor
  const [tapped, setTapped] = useState<string | null>(null);
  const [sheet, setSheet] = useState(1);
  const now = useNow(30000);

  const picks = useLoad(
    () => (ready && conn === 'online'
      ? api.match(baseUrl, token, { lat: position.latitude, lon: position.longitude, duration_min: 120, priority: 0.5, max_walk_min: 15, covered: false, ev: false })
      : Promise.resolve(null)),
    [ready, conn, baseUrl, token, position.latitude, position.longitude, Math.floor(now / 120)],
  );
  const mine = useLoad(() => (token ? api.bookings(baseUrl, token) : Promise.resolve(null)), [token, baseUrl, Math.floor(now / 60)]);
  const current: Booking | undefined = mine.data?.as_driver.find((b) => b.status === 'active' || (b.status === 'confirmed' && b.start_ts - now < 3 * 3600));

  // întâi locurile oamenilor, apoi parcările publice
  const options = useMemo(() => {
    const all = (picks.data?.options ?? []).filter((o) => keep(filter, o, o.type !== 'private'));
    return [...all.filter((o) => o.type === 'private'), ...all.filter((o) => o.type !== 'private')].slice(0, 12);
  }, [picks.data, filter]);

  const mapPins = useMemo<Pin[]>(() => {
    const out: Pin[] = [];
    for (const p of pins) {
      if (!keep(filter, p, false)) continue;
      const id = `S:${p.id}`;
      out.push({ id, lat: p.lat, lon: p.lon, label: `${shortLei(p.price)}\u00A0lei`, tone: 'private', dot: KIND_COLOR[p.kind], selected: id === selected });
    }
    if (filter === 'toate' || filter === 'publice' || filter === 'acoperit') {
      for (const l of lots) {
        if (!l.live) continue;
        const id = `L:${l.id}`;
        const col = availabilityColor(l.free, l.cap);
        out.push({ id, lat: l.lat, lon: l.lon, label: String(l.free), free: l.free, tone: col === c.bad ? 'bad' : 'ok', selected: id === selected });
      }
    }
    return out;
  }, [pins, lots, filter, selected]);

  // câte locuri are fiecare filtru acum (ca numărătorile de lângă straturile unei hărți „live”)
  const counts = useMemo(() => {
    const n: Partial<Record<Filter, number>> = { publice: lots.filter((l) => l.live).length };
    for (const f of FILTERS) if (f.v !== 'publice' && f.v !== 'toate') n[f.v] = pins.filter((p) => keep(f.v, p, false)).length;
    n.toate = pins.length + (n.publice ?? 0);
    return n;
  }, [pins, lots]);
  const night = useMood() === 'night';
  const calm = useReducedMotion();

  const cardW = wide ? 0 : Math.round(Math.min(340, width * 0.8));
  const step = cardW + sp(3);
  const focus = useCallback((o: MatchOption) => {
    setSelected(keyOf(o));
    map.current?.flyTo(o.lat, o.lon, 0.006);
  }, []);
  const onCarousel = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    const i = Math.round(e.nativeEvent.contentOffset.x / step);
    const o = options[Math.max(0, Math.min(options.length - 1, i))];
    if (o && keyOf(o) !== selected) {
      tap();
      focus(o);
    }
  };
  const picked = wide && tapped ? options.find((o) => keyOf(o) === tapped) : undefined;
  const open = (o: MatchOption) => router.push(o.type === 'private' ? `/spot/${o.id}?dur=120` : `/lot/${o.id}`);
  const onPin = (id: string) => {
    const i = options.findIndex((o) => keyOf(o) === id);
    if (i >= 0) {
      focus(options[i]);
      if (wide) setTapped(id);
      // pe telefon, cardul trebuie să se vadă: foaia vine la mijloc (caruselul nu există când e deschisă complet sau
      // strânsă) și abia după ce s-a așezat derulăm la card. Pe ecran lat, cardul apare plutind peste hartă (mai jos).
      if (!wide) {
        const settle = sheet === 1 ? 0 : 380;
        if (sheet !== 1) setSheet(1);
        setTimeout(() => carousel.current?.scrollTo({ x: i * step, animated: true }), settle);
      }
      return;
    }
    const [kind, key] = id.split(':');
    router.push(kind === 'S' ? `/spot/${key}` : `/lot/${key}`);
  };
  const becomeHost = () => {
    if (!user) return router.push('/auth');
    setMode('host');
    router.push('/host');
  };
  const locate = async () => {
    const p = await refreshLocation();
    map.current?.flyTo(p.latitude, p.longitude, 0.012);
  };

  if (mode === 'host') return <Redirect href="/host" />;

  const liveLine = summary
    ? pins.length
      ? `${pins.length} locuri private, ${summary.free.toLocaleString('ro-RO')} publice libere acum`
      : `Locurile gazdelor sunt închise acum. ${summary.free.toLocaleString('ro-RO')} publice libere`
    : conn === 'offline' ? 'Fără conexiune. Reîncerc singur.' : 'Se conectează…';

  // ------------------------------------------------------------ site (ecran lat)
  if (wide) {
    return (
      <View style={{ flex: 1, flexDirection: 'row', backgroundColor: c.bg }}>
        <View style={s.panel}>
          <ScrollView contentContainerStyle={{ padding: sp(6), gap: sp(5) }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(2.5) }}>
              <Logo />
              <Wordmark size={26} />
              <View style={{ flex: 1 }} />
              <Press onPress={becomeHost} label="Pune-ți locul" style={s.hostLink}><T v="strong" color={c.brand}>Pune-ți locul</T></Press>
            </View>
            <View style={{ gap: sp(1.5) }}>
              <Text style={s.panelTitle}>Parchează la oamenii din cartier.</Text>
              <T v="sub">Curți, alei, garaje și parcări de firmă din Cluj, rezervate în câteva secunde.</T>
            </View>
            <View style={s.searchBox}>
              <Field icon="search" label="Unde mergi?" value="Adresă, loc sau cartier" muted onPress={() => router.push('/search')} />
              <View style={{ flexDirection: 'row' }}>
                <Field icon="calendar-outline" label="De la" value={`Azi, ${hhmm(now)}`} onPress={() => router.push('/search')} flex />
                <Field icon="flag-outline" label="Până la" value={`Azi, ${hhmm(now + 7200)}`} onPress={() => router.push('/search')} flex />
              </View>
              <Button label="Caută" icon="search" onPress={() => router.push('/search')} style={{ margin: 3 }} />
            </View>
            <Filters value={filter} onChange={setFilter} counts={counts} wrap />
            {current ? <Current b={current} onPress={() => router.push(`/booking/${current.id}`)} /> : null}
            <View style={{ gap: 2 }}>
              <T v="title" style={{ fontSize: 22, lineHeight: 26 }}>{locationGranted ? 'Lângă tine' : 'În centru'}, pentru două ore</T>
              <LiveLine text={liveLine} offline={conn === 'offline'} onRetry={reload} />
            </View>
            {!options.length && picks.data ? <Empty filter={filter} onReset={() => setFilter('toate')} /> : null}
            {options.map((o) => (
              <View key={keyOf(o)} onPointerEnter={() => focus(o)}>
                <ListingCard opt={o} active={keyOf(o) === selected} cover={176} onPress={() => open(o)} />
              </View>
            ))}
            <HostPromo onPress={becomeHost} />
          </ScrollView>
        </View>
        <View style={{ flex: 1 }}>
          <MapCanvas ref={map} style={StyleSheet.absoluteFill} pins={mapPins} center={position} delta={0.02} pitch={48} intro={!calm} showUser={locationGranted} onPinPress={onPin} />
          {/* acul atins: cardul lui plutește peste hartă (în listă ar putea fi în afara ecranului) */}
          {picked ? (
            <View style={s.mapCard}>
              <ListingCard opt={picked} width={340} active onPress={() => open(picked)} />
              <View style={s.mapCardClose}><IconButton floating icon="close" label="Închide cardul" onPress={() => setTapped(null)} /></View>
            </View>
          ) : null}
        </View>
        </View>
    );
  }

  // ------------------------------------------------------------ telefon
  // poziția de mijloc: cât un card plus titlul (fără gol alb dedesubt), dar niciodată peste 42% din ecran
  const snaps = [112, Math.min(Math.round(height * 0.42), 318), Math.round(height * 0.88)];
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <MapCanvas ref={map} style={StyleSheet.absoluteFill} pins={mapPins} center={position} delta={0.016} pitch={45} intro={!calm}
        showUser={locationGranted} onPinPress={onPin} padding={{ top: insets.top + 120, bottom: snaps[Math.min(sheet, 1)] }} />

      <View style={[s.top, { paddingTop: insets.top + sp(2) }]} pointerEvents="box-none">
        <Press onPress={() => router.push('/search')} label="Caută o destinație" scaleTo={0.985}>
          <Glass style={s.search} night={night}>
            {/* lupa la începutul barei (acolo unde o caută ochiul); semnul mărcii stă pe pornire și pe iconiță */}
            <View style={s.searchIcon}><Ionicons name="search" size={19} color={c.onBrand} /></View>
            <View style={{ flex: 1 }}>
              <T v="h" color={night ? '#FFFFFF' : undefined}>Unde mergi?</T>
              <T v="sub" numberOfLines={1} color={night ? NIGHT.sub : undefined}>Azi, {hhmm(now)} – {hhmm(now + 7200)}, două ore</T>
            </View>
          </Glass>
        </Press>
        <Filters value={filter} onChange={setFilter} counts={counts} night={night} />
      </View>

      <View style={[s.locate, { bottom: snaps[Math.min(sheet, 1)] + sp(3) }]} pointerEvents="box-none">
        <IconButton floating icon="locate" label="Poziția mea" onPress={locate} />
      </View>

      <Sheet snaps={snaps} index={sheet} onIndexChange={setSheet}
        header={(
          <View style={s.sheetHead}>
            <View style={{ flex: 1, gap: 2 }}>
              <T v="title" style={{ fontSize: 20, lineHeight: 24 }}>{locationGranted ? 'Lângă tine' : 'În centru'}, pentru două ore</T>
              <LiveLine text={liveLine} offline={conn === 'offline'} onRetry={reload} />
            </View>
          </View>
        )}>
        {sheet < 2 ? (
          <View style={{ gap: sp(3) }}>
            {current ? <View style={{ paddingHorizontal: sp(4) }}><Current b={current} onPress={() => router.push(`/booking/${current.id}`)} /></View> : null}
            <FocusCarousel ref={carousel} step={step} onSettle={onCarousel} contentContainerStyle={{ gap: sp(3), paddingHorizontal: sp(4) }}>
              {options.map((o) => <ListingCard key={keyOf(o)} opt={o} width={cardW} active={keyOf(o) === selected} onPress={() => open(o)} />)}
              {!options.length && picks.data ? <Empty filter={filter} onReset={() => setFilter('toate')} width={width - sp(8)} /> : null}
            </FocusCarousel>
          </View>
        ) : (
          <ScrollView contentContainerStyle={{ padding: sp(4), paddingTop: 0, gap: sp(3), paddingBottom: sp(10) }}>
            {options.map((o) => <ListingCard key={keyOf(o)} opt={o} cover={170} onPress={() => open(o)} />)}
            <HostPromo onPress={becomeHost} />
          </ScrollView>
        )}
      </Sheet>
    </View>
  );
}

// ---------------------------------------------------------------- piese

/** Niciun loc pentru filtrul ales: spunem de ce și oferim un singur pas înainte. */
function Empty({ filter, onReset, width }: { filter: Filter; onReset: () => void; width?: number }) {
  const label = FILTERS.find((f) => f.v === filter)?.label.toLowerCase() ?? '';
  return (
    <View style={[s.empty, width ? { width } : null]}>
      <T v="h">{filter === 'toate' ? 'Niciun loc liber în jur acum' : `Niciun loc liber acum la ${label}`}</T>
      <T v="sub">Gazdele își deschid locurile după programul lor; parcările publice se văd mereu pe hartă.</T>
      {filter !== 'toate' ? <Button kind="ghost" label="Arată toate locurile" onPress={onReset} style={{ alignSelf: 'flex-start', marginTop: sp(1) }} /> : null}
    </View>
  );
}

/** Semnul, într-un View: pe web un <svg> simplu s-ar desena sub stratul de sticlă (BlurView) al barei de căutare. */
function Logo() {
  return <View><MarkBay size={38} /></View>;
}

/** Sticlă mată peste hartă: blur pe telefon, `backdrop-filter` pe web. */
function Glass({ children, style, night }: { children: ReactNode; style?: ViewStyle; night?: boolean }) {
  return (
    <View style={[s.glassWrap, style, night && s.glassNight]}>
      <BlurView intensity={40} tint={night ? 'dark' : 'light'} style={StyleSheet.absoluteFill} />
      <View style={[StyleSheet.absoluteFill, { backgroundColor: night ? 'rgba(8,18,41,0.72)' : 'rgba(255,255,255,0.78)' }]} />
      {children}
    </View>
  );
}

function Filters({ value, onChange, wrap, counts, night }: { value: Filter; onChange: (f: Filter) => void; wrap?: boolean; counts?: Partial<Record<Filter, number>>; night?: boolean }) {
  const chips = FILTERS.map((f) => {
    const on = f.v === value;
    const n = counts?.[f.v];
    const fg = on ? c.onBrand : night && !wrap ? '#FFFFFF' : c.text;
    // legenda hărții: iconița filtrului are exact culoarea acelor de acel tip (nuanța adâncă, care ține și textul alb)
    const tint = f.color ? deepOf(f.color) ?? f.color : undefined;
    return (
      <Press key={f.v} label={f.label} scaleTo={0.95} hitSlop={4} onPress={() => onChange(f.v)}
        style={[s.chip, !wrap && s.chipFloat, !wrap && night && s.chipNight, on && s.chipOn, on && tint ? { backgroundColor: tint, borderColor: tint } : null]}>
        {f.icon ? <Ionicons name={f.icon} size={14} color={on ? c.onBrand : tint ?? fg} /> : null}
        <Text style={[s.chipText, { color: fg }]}>{f.label}</Text>
        {n !== undefined && f.v !== 'toate' ? <Text style={[s.chipCount, { color: on ? 'rgba(255,255,255,.85)' : night && !wrap ? NIGHT.sub : c.sub }]}>{n}</Text> : null}
      </Press>
    );
  });
  if (wrap) return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: sp(2) }}>{chips}</View>;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -sp(4) }}
      contentContainerStyle={{ gap: sp(2), paddingHorizontal: sp(4), paddingVertical: 4 }}>
      {chips}
    </ScrollView>
  );
}

/** Punctul verde care „respiră”: datele sunt live, de la senzori. */
function Pulse() {
  const [v] = useState(() => new Animated.Value(0));
  const calm = useReducedMotion();
  useEffect(() => {
    if (calm) return;
    const loop = Animated.loop(Animated.timing(v, { toValue: 1, duration: 2400, easing: Easing.out(Easing.sin), useNativeDriver: Platform.OS !== 'web' }));
    loop.start();
    return () => loop.stop();
  }, [v, calm]);
  return (
    <View style={{ width: 8, height: 8, alignItems: 'center', justifyContent: 'center' }}>
      <Animated.View style={[s.liveRing, { opacity: v.interpolate({ inputRange: [0, 1], outputRange: [0.55, 0] }), transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [1, 2.8] }) }] }]} />
      <View style={s.live} />
    </View>
  );
}

/** Starea datelor sub titlul foii; fără conexiune, spune ce se întâmplă și oferă reîncercarea imediată. */
function LiveLine({ text, offline, onRetry }: { text: string; offline?: boolean; onRetry?: () => void }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
      {offline ? <View style={[s.live, { backgroundColor: c.faint }]} /> : <Pulse />}
      <T v="sub" numberOfLines={1} style={{ flexShrink: 1 }}>{text}</T>
      {offline && onRetry ? (
        <Press onPress={onRetry} label="Reîncearcă acum" hitSlop={12}><T v="strong" color={c.brandText}>Reîncearcă</T></Press>
      ) : null}
    </View>
  );
}

function Field({ icon, label, value, onPress, muted, flex }: { icon: IconName; label: string; value: string; onPress: () => void; muted?: boolean; flex?: boolean }) {
  return (
    <Press onPress={onPress} label={label} scaleTo={0.99} outerStyle={[{ margin: 3 }, flex && { flex: 1 }]} style={s.field}>
      <Ionicons name={icon} size={19} color={c.text} />
      <View style={{ flex: 1 }}>
        <T v="label" style={{ fontSize: 12, lineHeight: 15 }}>{label}</T>
        <T v="strong" numberOfLines={1} color={muted ? c.faint : c.text}>{value}</T>
      </View>
    </Press>
  );
}

function Current({ b, onPress }: { b: Booking; onPress: () => void }) {
  return (
    <Press onPress={onPress} style={s.current}>
      <View style={{ flex: 1 }}>
        <T v="sub" color={c.onTime}>{b.status === 'active' ? 'Ești parcat. Pleacă până la' : 'Ai o rezervare la'}</T>
        <Text style={s.currentTime}>{hhmm(b.status === 'active' ? b.end_ts : b.start_ts)}</Text>
      </View>
      <View style={{ alignItems: 'flex-end', maxWidth: '55%' }}>
        <T v="strong" color={c.onTime} numberOfLines={1}>{b.spot.title}</T>
        <T v="sub" color={c.onTime}>Deschide rezervarea</T>
      </View>
    </Press>
  );
}

/** La finalul listei (nu în fața șoferului): alb, cu butonul galben al mărcii ca singură culoare. */
function HostPromo({ onPress }: { onPress: () => void }) {
  return (
    <View style={s.promo}>
      <Text style={s.promoTitle}>Locul tău stă gol ziua sau noaptea? Închiriază-l pe ore sau lunar.</Text>
      <T v="body" color={c.sub}>Tu alegi orele și prețul, noi îți arătăm intervalul corect pentru zonă. Senzorul confirmă sosirea și plecarea, iar banii vin în cont după fiecare parcare.</T>
      <Button kind="time" label="Pune-ți locul" icon="add-circle-outline" onPress={onPress} style={{ alignSelf: 'flex-start', marginTop: sp(1) }} />
    </View>
  );
}

const shadow = (web: string, level: 1 | 2): ViewStyle => (Platform.OS === 'web' ? ({ boxShadow: web } as ViewStyle) : lift(level));

const s = StyleSheet.create({
  top: { position: 'absolute', left: 0, right: 0, top: 0, paddingHorizontal: sp(4), gap: sp(2.5) },
  glassWrap: { overflow: 'hidden', borderWidth: 1, borderColor: 'rgba(255,255,255,0.7)' },
  search: { flexDirection: 'row', alignItems: 'center', gap: sp(3), height: 62, borderRadius: 31, paddingLeft: sp(2.5), paddingRight: sp(5), ...shadow('0 10px 30px rgba(12,30,82,.16)', 2) },
  searchIcon: { width: 42, height: 42, borderRadius: 21, backgroundColor: c.brand, alignItems: 'center', justifyContent: 'center' },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, height: 40, paddingHorizontal: sp(3.5), borderRadius: r.pill, backgroundColor: c.surface, borderWidth: 1, borderColor: c.line },
  chipFloat: { borderColor: 'rgba(12,30,82,0.06)', ...shadow('0 4px 14px rgba(12,30,82,.12)', 1) },
  chipOn: { backgroundColor: c.brand, borderColor: c.brand },
  chipText: { fontFamily: font.semi, fontSize: 14, color: c.text },
  chipCount: { fontFamily: font.num, fontSize: 14, fontVariant: ['tabular-nums'] },
  chipNight: { backgroundColor: 'rgba(8,18,41,0.82)', borderColor: 'rgba(255,184,28,0.22)', ...shadow('0 4px 14px rgba(0,0,0,.35), inset 0 0 12px rgba(255,184,28,.06)', 1) },
  glassNight: { borderColor: 'rgba(255,184,28,0.28)', ...shadow('0 10px 30px rgba(0,0,0,.45), inset 0 0 22px rgba(255,184,28,.07)', 2) },
  locate: { position: 'absolute', right: sp(4), gap: sp(2.5) },
  liveRing: { position: 'absolute', width: 8, height: 8, borderRadius: 4, backgroundColor: c.ok },
  sheetHead: { flexDirection: 'row', alignItems: 'center', gap: sp(3), paddingHorizontal: sp(4) },
  live: { width: 8, height: 8, borderRadius: 4, backgroundColor: c.ok },
  current: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.time, borderRadius: r.l, paddingHorizontal: sp(4), paddingVertical: sp(2.5) },
  currentTime: { fontFamily: font.num, fontSize: 30, lineHeight: 32, color: c.onTime, fontVariant: ['tabular-nums'] },
  empty: { backgroundColor: c.bg, borderRadius: r.l, padding: sp(4), gap: sp(1.5) },
  promo: { backgroundColor: c.surface, borderRadius: 24, padding: sp(5), gap: sp(2.5), borderWidth: 1, borderColor: c.cardLine },
  promoTitle: { fontFamily: font.headBold, fontSize: 22, lineHeight: 26, color: c.text },
  // site
  mapCard: { position: 'absolute', left: sp(5), bottom: sp(5) },
  mapCardClose: { position: 'absolute', top: -sp(3), right: -sp(3) },
  panel: { width: 452, backgroundColor: c.surface, borderRightWidth: 1, borderRightColor: c.line, zIndex: 2 },
  panelTitle: { fontFamily: font.headBold, fontSize: 34, lineHeight: 38, color: c.text },
  hostLink: { paddingHorizontal: sp(3), paddingVertical: sp(2), borderRadius: r.pill, borderWidth: 1, borderColor: c.line },
  searchBox: { backgroundColor: c.time, borderRadius: r.m + 2, padding: 1 },
  field: { flexDirection: 'row', alignItems: 'center', gap: sp(3), backgroundColor: c.surface, borderRadius: r.s, paddingHorizontal: sp(3.5), height: 58 },
});
