// Alegerea metodei de plată la rezervare și la abonament: card, Google Pay, Apple Pay sau soldul ParkSync.
// Procesatorul e simulat: nicio sumă nu se încasează cu adevărat. Cu Stripe, aici ar apărea PaymentSheet.
import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useMemo } from 'react';
import { Platform, StyleSheet, View } from 'react-native';

import { Press, T, Tag, tap, useLoad, type IconName } from '@/components/ui';
import { api, type PayMethod, type PayMethodKind } from '@/lib/api';
import { lei } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, r, sp } from '@/lib/theme';

/** Metoda aleasă: id-ul unei metode salvate sau „sold”. */
export type PayChoice = number | 'sold';

export const METHOD_ICON: Record<PayMethodKind, IconName> = {
  card: 'card', google_pay: 'logo-google', apple_pay: 'logo-apple', sold: 'wallet', abonament: 'repeat',
};

/** Metodele de plată „rapide” pe care le arătăm pe platforma curentă. */
export const WALLET_KINDS = Platform.OS === 'ios' ? (['apple_pay'] as const) : Platform.OS === 'android' ? (['google_pay'] as const) : (['google_pay', 'apple_pay'] as const);

export function useMethods() {
  const { baseUrl, token } = useParkSync();
  const res = useLoad(() => (token ? api.methods(baseUrl, token) : Promise.resolve([] as PayMethod[])), [baseUrl, token]);
  const { reload } = res;
  useFocusEffect(useCallback(() => reload(), [reload]));
  return res;
}

export function PayPicker({ value, onChange, total }: { value: PayChoice | null; onChange: (v: PayChoice) => void; total: number }) {
  const router = useRouter();
  const { user } = useParkSync();
  const loaded = useMethods().data;
  const methods = useMemo(() => loaded ?? [], [loaded]);
  const balance = user?.wallet ?? 0;
  const enough = balance >= total;

  // alegerea implicită: metoda marcată implicită, altfel soldul (dacă ajunge)
  useEffect(() => {
    if (value === null || (value !== 'sold' && !methods.some((m) => m.id === value))) {
      const def = methods.find((m) => m.default) ?? methods[0];
      if (def) onChange(def.id);
      else if (enough) onChange('sold');
    } else if (value === 'sold' && !enough && methods.length) {
      onChange((methods.find((m) => m.default) ?? methods[0]).id);
    }
  }, [methods, value, enough, onChange]);

  const row = (key: string, icon: IconName, label: string, sub: string | null, selected: boolean, disabled: boolean, onPress: () => void) => (
    <Press key={key} onPress={disabled ? undefined : () => { tap(); onPress(); }} disabled={disabled} label={label}
      style={[s.row, selected && s.rowOn, disabled && { opacity: 0.45 }]}>
      <View style={[s.icon, selected && { backgroundColor: c.brand }]}>
        <Ionicons name={icon} size={17} color={selected ? c.onBrand : c.text} />
      </View>
      <View style={{ flex: 1 }}>
        <T v="strong">{label}</T>
        {sub ? <T v="sub">{sub}</T> : null}
      </View>
      <Ionicons name={selected ? 'radio-button-on' : 'radio-button-off'} size={20} color={selected ? c.brand : c.faint} />
    </Press>
  );

  return (
    <View style={{ gap: sp(2) }}>
      {methods.map((m) => row(String(m.id), METHOD_ICON[m.kind], m.label, m.test ? 'de test, fără bani reali' : null, value === m.id, false, () => onChange(m.id)))}
      {row('sold', 'wallet', 'Sold ParkSync', enough ? `ai ${lei(balance)}` : `ai doar ${lei(balance)}`, value === 'sold', !enough, () => onChange('sold'))}
      <Press onPress={() => router.push('/payments')} label="Adaugă o metodă de plată" style={s.add}>
        <Ionicons name="add-circle" size={18} color={c.brand} />
        <T v="strong" color={c.brand}>Adaugă card, Google Pay sau Apple Pay</T>
      </Press>
    </View>
  );
}

/** Rândurile „preț / taxă de serviciu / total” dintr-un devis. */
export function PriceBreakdown({ price, fee, total, note, feePct = 7 }: { price: number; fee: number; total: number; note?: string | null; feePct?: number }) {
  return (
    <View style={{ gap: 6 }}>
      <View style={s.line}><T v="sub">Prețul gazdei</T><T v="body">{lei(price)}</T></View>
      <View style={s.line}><T v="sub">Taxă de serviciu ({feePct}%)</T><T v="body">{lei(fee)}</T></View>
      <View style={[s.line, s.total]}><T v="strong">Total</T><T v="h" color={c.brand}>{lei(total)}</T></View>
      {note ? <Tag label={note} tone="time" icon="pricetag" /> : null}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: sp(3), padding: sp(3), borderRadius: r.m, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface },
  rowOn: { borderColor: c.brand, backgroundColor: c.brandTint },
  icon: { width: 34, height: 34, borderRadius: 17, alignItems: 'center', justifyContent: 'center', backgroundColor: c.sunken },
  add: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: sp(2), paddingHorizontal: sp(1) },
  line: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  total: { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: c.line, paddingTop: 8, marginTop: 2 },
});
