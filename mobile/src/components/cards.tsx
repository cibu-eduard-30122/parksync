// Rânduri reutilizate pe mai multe ecrane: o potrivire, o rezervare, o gazdă.
import { Ionicons } from '@expo/vector-icons';
import { Image, StyleSheet, Text, View } from 'react-native';

import { photoUrl, type Booking, type HostCard, type MatchOption } from '@/lib/api';
import { lei, duration, interval, KIND_LABEL } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, font, lift, r, sp, KIND_DEEP } from '@/lib/theme';

import { LinearGradient } from 'expo-linear-gradient';

import { SpotCover } from './SpotCover';
import { Avatar, Press, T, Tag, type Tone } from './ui';

export function priceText(o: MatchOption): string {
  return o.price_total === 0 ? 'gratuit' : `${o.price_estimated ? '~' : ''}${lei(o.price_total)}`;
}

/** Cele două cifre după care alegi: cât mergi pe jos și cât costă. Aliniate la dreapta, ca într-un tabel de plecări. */
function Figures({ opt }: { opt: MatchOption }) {
  return (
    <View style={{ alignItems: 'flex-end' }}>
      <Text style={s.figure}>{opt.walk_min} min</Text>
      <T v="sub">{priceText(opt)}</T>
    </View>
  );
}

function reasonTone(x: string): Tone {
  return x.startsWith('S-ar putea') || x.startsWith('Un singur') ? 'warn' : x === 'Loc garantat' ? 'brand' : 'muted';
}

/** O potrivire ca rând de listă (în rezultate). Cea mai bună e marcată printr-o bandă galbenă, nu printr-un chenar. */
export function OptionRow({ opt, onPress, index }: { opt: MatchOption; onPress: () => void; index: number }) {
  const isPrivate = opt.type === 'private';
  const reasons = opt.reasons.filter((x) => !x.includes('pe jos') && x !== 'Gratuit' && !x.includes('locuri libere') && !x.includes('loc liber')).slice(0, 2);
  return (
    <Press onPress={onPress} label={opt.title} scaleTo={0.99} style={s.row}>
      {index === 0 ? <View style={s.best} /> : null}
      <Text style={s.rank}>{index + 1}</Text>
      <View style={{ flex: 1, gap: 3 }}>
        <T v="h" numberOfLines={1}>{opt.title}</T>
        <T v="sub" numberOfLines={1}>
          {isPrivate ? 'Loc privat, rezervat pentru tine' : `Parcare publică, ${opt.free === 1 ? 'un loc liber' : `${opt.free} locuri libere`}`}
        </T>
        {reasons.length || index === 0 ? (
          <View style={s.tags}>
            {index === 0 ? <Tag label="Cea mai bună potrivire" tone="time" /> : null}
            {reasons.map((x) => <Tag key={x} label={x} tone={reasonTone(x)} />)}
          </View>
        ) : null}
      </View>
      <Figures opt={opt} />
    </Press>
  );
}

/** Varianta compactă, pentru caruselul „Pentru tine, acum” de pe ecranul principal. */
export function OptionCard({ opt, onPress }: { opt: MatchOption; onPress: () => void }) {
  const isPrivate = opt.type === 'private';
  return (
    <Press onPress={onPress} label={opt.title} outerStyle={{ width: 232 }} style={s.mini}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
        <View style={[s.kindDot, { backgroundColor: isPrivate ? c.ink : c.ok }]} />
        <T v="label">{isPrivate ? 'Loc privat' : 'Parcare publică'}</T>
      </View>
      <T v="h" numberOfLines={1}>{opt.title}</T>
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between' }}>
        <Text style={s.figure}>{opt.walk_min} min <Text style={s.figureUnit}>pe jos</Text></Text>
        <T v="strong">{priceText(opt)}</T>
      </View>
    </Press>
  );
}

/**
 * Cardul de anunț: sus, locul real pe hartă (în perspectivă, cu clădiri 3D) și peste el, pe un gradient
 * bleumarin, prețul total și cât mergi pe jos; jos, titlul și faptele. Când gazdele vor avea poze,
 * fotografia ia locul hărții.
 */
export function ListingCard({ opt, onPress, width, active, cover = 150 }: { opt: MatchOption; onPress: () => void; width?: number; active?: boolean; cover?: number }) {
  const isPrivate = opt.type === 'private';
  // coperta: locul văzut de sus, în culoarea tipului său (aceeași ca acul de pe hartă și filtrul)
  const { baseUrl } = useParkSync();
  const deep = KIND_DEEP[isPrivate ? opt.kind ?? '' : 'public'] ?? KIND_DEEP.bloc;
  const rating = opt.host?.rating;
  // tipul locului nu se repetă în subtitlu dacă titlul îl spune deja („Curte în Centru” / „Curte. Gazdă: ...”)
  const kindLabel = isPrivate ? KIND_LABEL[opt.kind ?? ''] ?? 'Loc privat' : null;
  const titleSaysKind = kindLabel ? opt.title.toLowerCase().includes(kindLabel.toLowerCase()) : false;
  const facts = [
    isPrivate ? (titleSaysKind ? null : kindLabel) : opt.free === 1 ? 'un loc liber' : `${opt.free ?? 0} locuri libere`,
    opt.covered ? 'acoperit' : null,
    opt.ev ? 'încărcare EV' : null,
  ].filter(Boolean).join(', ');
  return (
    <Press onPress={onPress} label={opt.title} scaleTo={0.985} outerStyle={width ? { width } : null} style={[s.listing, active && s.listingActive]}>
      <View style={{ height: cover }}>
        {opt.photo ? (
          <Image source={{ uri: photoUrl(baseUrl, opt.photo) }} style={StyleSheet.absoluteFill} resizeMode="cover" accessibilityIgnoresInvertColors />
        ) : (
          <SpotCover color={deep} seed={Number(String(opt.id).replace(/\D/g, '')) || 0} covered={opt.covered} ev={opt.ev}
            free={isPrivate ? 1 : opt.free ?? 0} style={StyleSheet.absoluteFill} />
        )}
        {/* pe poze (cu luminozitate oarecare) umbra e mai puternică, ca prețul alb să rămână lizibil */}
        <LinearGradient colors={['rgba(0,0,0,0)', opt.photo ? 'rgba(0,0,0,0.58)' : 'rgba(0,0,0,0.28)']} locations={[opt.photo ? 0.3 : 0.55, 1]} style={s.shade} />
        <View style={s.coverTop}>
          <View style={s.glassTag}>
            <View style={[s.liveDot, { backgroundColor: isPrivate ? c.time : c.ok }]} />
            <Text style={s.glassText}>{isPrivate ? 'Loc garantat' : 'Parcare publică'}</Text>
          </View>
          {opt.subs ? <View style={s.glassTag}><Text style={s.glassText}>Abonament</Text></View> : null}
        </View>
        <View style={s.coverBottom}>
          <View>
            <Text style={s.coverPrice}>{priceText(opt)}</Text>
            <Text style={s.coverSub}>{opt.price_total ? 'total, cu taxe' : 'fără plată'}</Text>
          </View>
          <View style={{ alignItems: 'flex-end' }}>
            <Text style={s.coverWalk}>{opt.walk_min} min</Text>
            <Text style={s.coverSub}>pe jos</Text>
          </View>
        </View>
      </View>
      <View style={{ paddingHorizontal: sp(3.5), paddingVertical: sp(3), gap: 3 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(2) }}>
          <T v="h" numberOfLines={1} style={{ flex: 1 }}>{opt.title}</T>
          {rating ? (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 3 }}>
              <Ionicons name="star" size={13} color={c.text} />
              <T v="strong" style={{ fontSize: 14 }}>{rating.toFixed(1).replace('.', ',')}</T>
            </View>
          ) : null}
        </View>
        <T v="sub" numberOfLines={1}>{isPrivate && opt.host ? [facts && `${facts[0].toUpperCase()}${facts.slice(1)}`, `Gazdă: ${opt.host.name}`].filter(Boolean).join('. ') : facts}</T>
      </View>
    </Press>
  );
}

const STATUS: Record<string, { label: string; tone: Tone }> = {
  confirmed: { label: 'Confirmată', tone: 'brand' },
  active: { label: 'Ești parcat', tone: 'ok' },
  overdue: { label: 'Timp depășit', tone: 'bad' },
  completed: { label: 'Încheiată', tone: 'muted' },
  cancelled: { label: 'Anulată', tone: 'muted' },
  cancelled_host: { label: 'Anulată de gazdă', tone: 'warn' },
  no_show: { label: 'Neprezentare', tone: 'bad' },
  skipped: { label: 'Zi nefolosită', tone: 'muted' },
};

export function statusOf(b: Booking): { label: string; tone: Tone } {
  if (b.role === 'host' && b.phase === 'active') return { label: 'Mașină pe loc', tone: 'ok' };
  if (b.role === 'host' && b.phase === 'overdue') return { label: 'Întârzie să plece', tone: 'bad' };
  return STATUS[b.phase] ?? STATUS.completed;
}

export function BookingRow({ b, onPress }: { b: Booking; onPress: () => void }) {
  const st = statusOf(b);
  // șoferul vede cât plătește (cu taxa); gazda vede cât primește (după comision)
  const amount = b.role === 'host' ? b.payout : b.total + b.late_fee;
  const sub = b.pay_method === 'abonament';
  return (
    <Press onPress={onPress} label={b.spot.title} scaleTo={0.99} style={s.row}>
      <View style={{ flex: 1, gap: 3 }}>
        <T v="h" numberOfLines={1}>{b.spot.title}</T>
        <T v="sub">{interval(b.start_ts, b.end_ts)} ({duration((b.end_ts - b.start_ts) / 60)})</T>
        <T v="sub" numberOfLines={1}>
          {b.role === 'host' ? `${b.other.name}${b.plate ? `, ${b.plate}` : ''}` : `Gazdă: ${b.other.name}`}
        </T>
        <View style={s.tags}>
          <Tag label={st.label} tone={st.tone} />
          {sub ? <Tag label="Abonament" tone="brand" icon="repeat" /> : null}
          {b.can_review ? <Tag label="Lasă o notă" tone="time" icon="star" /> : null}
        </View>
      </View>
      <View style={{ alignItems: 'flex-end', gap: 6 }}>
        <Text style={s.figure}>{sub && b.role === 'driver' ? '' : `${b.role === 'host' ? '+' : ''}${lei(amount)}`}</Text>
        <Ionicons name="chevron-forward" size={16} color={c.faint} />
      </View>
    </Press>
  );
}

export function HostRow({ host, kind }: { host: HostCard; kind?: string }) {
  const v = host.verified;
  const verified = [v.email, v.phone, v.plate].filter(Boolean).length;
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: sp(3) }}>
      <Avatar name={host.name} size={48} />
      <View style={{ flex: 1, gap: 2 }}>
        <T v="h">{host.name}</T>
        <T v="sub">
          {host.host_rating ? `${host.host_rating.toFixed(1)} din 5, ${host.host_rating_n} note` : 'Gazdă nouă, fără note încă'}
          {kind ? `. ${KIND_LABEL[kind] ?? kind}.` : ''}
        </T>
        {verified ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
            <Ionicons name="shield-checkmark" size={13} color={c.ok} />
            <T v="sub" color={c.okText}>{verified === 3 ? 'Cont verificat complet' : `${verified} din 3 verificări`}</T>
          </View>
        ) : null}
      </View>
      <View style={{ alignItems: 'flex-end' }}>
        <Text style={s.figure}>{host.host_score}</Text>
        <T v="sub">scor gazdă</T>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: sp(3), paddingHorizontal: sp(4), paddingVertical: sp(3.5), backgroundColor: c.surface },
  best: { position: 'absolute', left: 0, top: 0, bottom: 0, width: 4, backgroundColor: c.time },
  rank: { width: 18, fontFamily: font.num, fontSize: 20, lineHeight: 24, color: c.faint, fontVariant: ['tabular-nums'] },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 5 },
  figure: { fontFamily: font.num, fontSize: 22, lineHeight: 24, color: c.text, fontVariant: ['tabular-nums'] },
  figureUnit: { fontFamily: font.body, fontSize: 13.5, color: c.sub },
  mini: { backgroundColor: c.surface, borderRadius: r.l, padding: sp(3.5), gap: 6, borderWidth: 1, borderColor: c.line, ...lift(1) },
  kindDot: { width: 8, height: 8, borderRadius: 4 },
  listing: { backgroundColor: c.surface, borderRadius: 20, overflow: 'hidden', borderWidth: 1, borderColor: c.cardLine },
  listingActive: { borderColor: c.brand, borderWidth: 1.5 },
  shade: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 120 },
  coverTop: { position: 'absolute', left: sp(2.5), top: sp(2.5), flexDirection: 'row', gap: 6 },
  glassTag: { flexDirection: 'row', alignItems: 'center', gap: 5, backgroundColor: 'rgba(255,255,255,.88)', borderRadius: 999, paddingHorizontal: 9, paddingVertical: 4 },
  glassText: { fontFamily: font.semi, fontSize: 12, color: c.text },
  liveDot: { width: 7, height: 7, borderRadius: 4 },
  coverBottom: { position: 'absolute', left: sp(3.5), right: sp(3.5), bottom: sp(2.5), flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between' },
  coverPrice: { fontFamily: font.num, fontSize: 26, lineHeight: 28, color: '#FFFFFF', fontVariant: ['tabular-nums'] },
  coverWalk: { fontFamily: font.num, fontSize: 20, lineHeight: 22, color: '#FFFFFF', fontVariant: ['tabular-nums'] },
  coverSub: { fontFamily: font.medium, fontSize: 12, color: 'rgba(255,255,255,.82)' },
});
