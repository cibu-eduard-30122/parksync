// Metode de plată și istoricul plăților. Procesatorul e simulat: cardurile sunt de test și nu se încasează nimic real.
import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';

import { METHOD_ICON, useMethods, WALLET_KINDS } from '@/components/pay';
import { Button, Card, Empty, errorText, FadeIn, IconButton, Notice, Press, success, T, Tag, useLoad } from '@/components/ui';
import { api, type MethodKind, type Payment } from '@/lib/api';
import { dayLabel, hhmm, lei, METHOD_LABEL } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

const STATUS: Record<Payment['status'], { label: string; tone: 'muted' | 'brand' | 'ok' | 'warn' }> = {
  authorized: { label: 'Blocat', tone: 'warn' },
  captured: { label: 'Plătit', tone: 'ok' },
  voided: { label: 'Eliberat', tone: 'muted' },
  refunded: { label: 'Restituit', tone: 'brand' },
  partially_refunded: { label: 'Restituit parțial', tone: 'brand' },
};

export default function PaymentsScreen() {
  const { baseUrl, token } = useParkSync();
  const methods = useMethods();
  const history = useLoad(() => (token ? api.payments(baseUrl, token) : Promise.resolve([] as Payment[])), [baseUrl, token]);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const list = methods.data ?? [];

  const run = async (key: string, fn: () => Promise<unknown>) => {
    if (!token) return;
    setBusy(key);
    setErr(null);
    try {
      await fn();
      success();
      methods.reload();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(null);
    }
  };
  const add = (kind: MethodKind, brand?: string) => run(`add-${kind}-${brand ?? ''}`, () => api.addMethod(baseUrl, token!, kind, brand));
  const missing = WALLET_KINDS.filter((k) => !list.some((m) => m.kind === k));

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.wrap}>
      <FadeIn>
        <Notice tone="info" icon="flask" text="Prototip: plățile trec printr-un procesator simulat. Nu introduci date de card și nu se încasează bani reali. În aplicația publicată, cardul se adaugă în formularul securizat al procesatorului (Stripe), iar ParkSync nu vede niciodată numărul cardului." />
      </FadeIn>

      <T v="label">Metodele tale</T>
      {!list.length && !methods.loading ? (
        <Empty icon="card-outline" title="Nicio metodă de plată" text="Adaugă un card de test sau Google Pay / Apple Pay ca să plătești rezervările și abonamentele." />
      ) : null}
      {list.map((m) => (
        <Card key={m.id} pad={3.5} style={s.method}>
          <View style={s.icon}><Ionicons name={METHOD_ICON[m.kind]} size={18} color={c.text} /></View>
          <View style={{ flex: 1, gap: 2 }}>
            <T v="strong">{m.label}</T>
            <View style={{ flexDirection: 'row', gap: 6 }}>
              {m.default ? <Tag label="Implicită" tone="brand" /> : null}
              {m.test ? <Tag label="De test" /> : null}
            </View>
          </View>
          {!m.default ? <Button small kind="ghost" label="Implicită" loading={busy === `def-${m.id}`} onPress={() => run(`def-${m.id}`, () => api.defaultMethod(baseUrl, token!, m.id))} /> : null}
          <IconButton icon="trash" label={`Șterge ${m.label}`} onPress={() => run(`del-${m.id}`, () => api.removeMethod(baseUrl, token!, m.id))} />
        </Card>
      ))}

      <T v="label">Adaugă</T>
      <View style={{ gap: sp(2) }}>
        {missing.map((k) => (
          <Press key={k} onPress={() => add(k)} label={`Adaugă ${METHOD_LABEL[k]}`} style={s.add}>
            <Ionicons name={METHOD_ICON[k]} size={18} color={c.text} />
            <T v="strong" style={{ flex: 1 }}>{METHOD_LABEL[k]}</T>
            <Ionicons name="add" size={20} color={c.brand} />
          </Press>
        ))}
        <Press onPress={() => add('card', 'visa')} label="Adaugă card Visa de test" style={s.add}>
          <Ionicons name="card" size={18} color={c.text} />
          <T v="strong" style={{ flex: 1 }}>Card Visa de test (•••• 4242)</T>
          <Ionicons name="add" size={20} color={c.brand} />
        </Press>
        <Press onPress={() => add('card', 'mastercard')} label="Adaugă card Mastercard de test" style={s.add}>
          <Ionicons name="card" size={18} color={c.text} />
          <T v="strong" style={{ flex: 1 }}>Card Mastercard de test (•••• 4444)</T>
          <Ionicons name="add" size={20} color={c.brand} />
        </Press>
      </View>
      {err ? <Notice text={err} /> : null}

      <T v="label" style={{ marginTop: sp(2) }}>Plăți</T>
      {history.data && !history.data.length ? <T v="sub">Încă nicio plată cu cardul. Rezervările plătite din sold apar în Sold.</T> : null}
      {history.data?.length ? (
        <Card pad={0}>
          {history.data.map((p, i) => (
            <View key={p.id} style={[s.item, i > 0 && { borderTopWidth: 1, borderTopColor: c.line }]}>
              <View style={{ flex: 1, gap: 2 }}>
                <T v="strong">{p.purpose[0].toUpperCase() + p.purpose.slice(1)}</T>
                <T v="sub">{dayLabel(p.ts)}, {hhmm(p.ts)}{p.method ? ` · ${p.method}` : ''}</T>
              </View>
              <View style={{ alignItems: 'flex-end', gap: 4 }}>
                <T v="h" style={{ fontVariant: ['tabular-nums'] }}>{lei(p.captured || p.authorized)}</T>
                <Tag label={STATUS[p.status].label} tone={STATUS[p.status].tone} />
              </View>
            </View>
          ))}
        </Card>
      ) : null}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(3.5), paddingBottom: sp(12), maxWidth: 640, width: '100%', alignSelf: 'center' },
  method: { flexDirection: 'row', alignItems: 'center', gap: sp(3) },
  icon: { width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center', backgroundColor: c.sunken },
  add: { flexDirection: 'row', alignItems: 'center', gap: sp(3), padding: sp(3.5), borderRadius: 14, borderWidth: 1, borderColor: c.line, backgroundColor: c.surface },
  item: { flexDirection: 'row', alignItems: 'center', gap: sp(3), paddingHorizontal: sp(4), paddingVertical: sp(3.5) },
});
