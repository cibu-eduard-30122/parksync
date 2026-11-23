// Credite: soldul și fiecare mișcare (rezervări, câștiguri, taxe de întârziere).
import { ScrollView, StyleSheet, View } from 'react-native';

import { Card, Empty, FadeIn, Loading, Notice, T, useLoad } from '@/components/ui';
import { api } from '@/lib/api';
import { credits, dayLabel, hhmm } from '@/lib/format';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

export default function WalletScreen() {
  const { baseUrl, token } = useParkSync();
  const res = useLoad(() => (token ? api.wallet(baseUrl, token) : Promise.resolve(null)), [baseUrl, token]);
  if (!res.data) return <View style={s.screen}>{res.error ? <View style={{ padding: sp(5) }}><Notice text={res.error} /></View> : <Loading />}</View>;
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.wrap}>
      <FadeIn>
        <Card pad={5} style={{ gap: 4 }}>
          <T v="label">Sold</T>
          <T v="display" color={c.brand}>{credits(res.data.balance)}</T>
          <T v="sub">Un credit valorează cam cât un leu de parcare. Creditele circulă doar între membri: le câștigi când cineva parchează la tine și le cheltui când parchezi la altcineva.</T>
        </Card>
      </FadeIn>
      <T v="label">Mișcări</T>
      {!res.data.history.length ? <Empty icon="swap-vertical" title="Nicio mișcare încă" text="Aici apar rezervările, câștigurile și eventualele taxe de întârziere." /> : null}
      <Card pad={0}>
        {res.data.history.map((h, i) => (
          <View key={`${h.ts}-${i}`} style={[s.item, i > 0 && { borderTopWidth: 1, borderTopColor: c.line }]}>
            <View style={{ flex: 1 }}>
              <T v="strong">{h.reason[0].toUpperCase() + h.reason.slice(1)}</T>
              <T v="sub">{dayLabel(h.ts)}, {hhmm(h.ts)}</T>
            </View>
            <T v="h" color={h.amount >= 0 ? c.brand : c.text} style={{ fontVariant: ['tabular-nums'] }}>{h.amount >= 0 ? '+' : '−'}{credits(Math.abs(h.amount))}</T>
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
