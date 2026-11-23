// Soldul ParkSync: câștigurile din locurile închiriate, plățile din sold și virările în cont.
import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';

import { Button, Card, Empty, errorText, FadeIn, Loading, Notice, success, T, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { lei, dayLabel, hhmm } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

export default function WalletScreen() {
  const { baseUrl, token, refreshUser } = useParkSync();
  const res = useLoad(() => (token ? api.wallet(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const payout = async () => {
    if (!token) return;
    setBusy(true);
    setMsg(null);
    try {
      const r = await api.payout(baseUrl, token);
      success();
      setMsg({ ok: true, text: `Virare de ${lei(r.amount)} trimisă (simulat). Într-o versiune publică, banii ajung în contul tău în 1–2 zile lucrătoare.` });
      res.reload();
      refreshUser().catch(() => undefined);
    } catch (e) {
      setMsg({ ok: false, text: errorText(e) });
    } finally {
      setBusy(false);
    }
  };
  if (!res.data) return <View style={s.screen}>{res.error ? <View style={{ padding: sp(5) }}><Notice text={res.error} /></View> : <Loading />}</View>;
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.wrap}>
      <FadeIn>
        <Card pad={5} style={{ gap: 4 }}>
          <T v="label">Sold</T>
          <T v="display" color={c.brand}>{lei(res.data.balance)}</T>
          <T v="sub">Aici intră banii din locurile tale, după comisionul ParkSync. Îi poți vira în cont de la 20 de lei sau îi poți folosi la propriile rezervări.</T>
          <Button small style={{ marginTop: sp(2) }} icon="arrow-up-circle" label="Virează în cont" loading={busy} disabled={res.data.balance < 20} onPress={payout} />
        </Card>
        {msg ? <Notice tone={msg.ok ? 'info' : 'bad'} text={msg.text} /> : null}
      </FadeIn>
      <T v="label">Mișcări</T>
      {!res.data.history.length ? <Empty icon="swap-vertical" title="Nicio mișcare încă" text="Aici apar câștigurile, plățile din sold și virările." /> : null}
      <Card pad={0}>
        {res.data.history.map((h, i) => (
          <View key={`${h.ts}-${i}`} style={[s.item, i > 0 && { borderTopWidth: 1, borderTopColor: c.line }]}>
            <View style={{ flex: 1 }}>
              <T v="strong">{h.reason[0].toUpperCase() + h.reason.slice(1)}</T>
              <T v="sub">{dayLabel(h.ts)}, {hhmm(h.ts)}</T>
            </View>
            <T v="h" color={h.amount >= 0 ? c.brand : c.text} style={{ fontVariant: ['tabular-nums'] }}>{h.amount >= 0 ? '+' : '−'}{lei(Math.abs(h.amount))}</T>
          </View>
        ))}
      </Card>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.bg },
  wrap: { padding: sp(4), gap: sp(3.5), paddingBottom: sp(12), maxWidth: 640, width: '100%', alignSelf: 'center' },
  item: { flexDirection: 'row', alignItems: 'center', gap: sp(3), paddingHorizontal: sp(4), paddingVertical: sp(3.5) },
});
