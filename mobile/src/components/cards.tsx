// Rânduri reutilizate pe mai multe ecrane: o potrivire, o rezervare, o gazdă.
import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import type { Booking, HostCard, MatchOption } from '@/lib/api';
import { lei, duration, interval, KIND_LABEL } from '@/lib/format';
import { c, font, lift, r, sp } from '@/lib/theme';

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
            <T v="sub" color={c.ok}>{verified === 3 ? 'Cont verificat complet' : `${verified} din 3 verificări`}</T>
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
});
