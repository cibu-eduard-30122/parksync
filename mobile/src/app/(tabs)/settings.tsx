import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { api, defaultBaseUrl } from '@/lib/api';
import { colors, hhmm } from '@/lib/format';
import { useParkSync } from '@/lib/store';

export default function SettingsScreen() {
  const { baseUrl } = useParkSync();
  // cheia remontează formularul când adresa salvată se schimbă (în loc de setState într-un efect)
  return <SettingsForm key={baseUrl} />;
}

function SettingsForm() {
  const { baseUrl, setBaseUrl, conn, summary, locationGranted, refreshLocation } = useParkSync();
  const [url, setUrl] = useState(baseUrl);
  const [test, setTest] = useState<string | null>(null);

  const check = async () => {
    setTest('Se verifică…');
    try {
      const s = await api.summary(url.trim());
      setTest(`OK: ${s.lots_live} parcări live, ${s.free} locuri libere.`);
    } catch (e) {
      setTest(`Eroare: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  return (
    <ScrollView contentContainerStyle={{ padding: 16, gap: 16 }}>
      <View style={s.card}>
        <Text style={s.h}>Server ParkSync</Text>
        <Text style={s.muted}>
          Adresa backend-ului de pe laptop (pornit cu run_live.py --lan). Telefonul trebuie să fie în aceeași rețea Wi-Fi.
        </Text>
        <TextInput value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url" style={s.input} />
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Pressable style={[s.btn, s.btnGhost]} onPress={check}><Text style={s.btnGhostText}>Testează</Text></Pressable>
          <Pressable style={s.btn} onPress={() => setBaseUrl(url)}><Text style={s.btnText}>Salvează</Text></Pressable>
          <Pressable style={[s.btn, s.btnGhost]} onPress={() => setUrl(defaultBaseUrl())}><Text style={s.btnGhostText}>Implicit</Text></Pressable>
        </View>
        {test ? <Text style={s.muted}>{test}</Text> : null}
        <Text style={s.muted}>Stare: {conn === 'online' ? 'conectat (timp real)' : conn === 'offline' ? 'deconectat' : 'se conectează'}</Text>
      </View>

      <View style={s.card}>
        <Text style={s.h}>Locație</Text>
        <Text style={s.muted}>{locationGranted ? 'Acces permis: parcările sunt sortate după distanța față de tine.' : 'Fără acces: distanțele se calculează față de Piața Unirii.'}</Text>
        {!locationGranted ? (
          <Pressable style={[s.btn, { alignSelf: 'flex-start' }]} onPress={refreshLocation}><Text style={s.btnText}>Permite locația</Text></Pressable>
        ) : null}
      </View>

      <View style={s.card}>
        <Text style={s.h}>Despre</Text>
        <Text style={s.muted}>
          ParkSync - proiect Rețele de Calculatoare / IoT, UTCN. Senzori ultrasonici (pe stâlp sau în carosabil) → gateway → MQTT → backend.
          Ocuparea parcărilor e simulată, rețeaua e reală. Timp simulat ×{summary?.speed ?? 60}{summary ? `, acum ${hhmm(summary.sim_t)}` : ''}.
        </Text>
        <Text style={s.muted}>Date hartă: © OpenStreetMap contributors.</Text>
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.card, borderRadius: 14, padding: 14, gap: 10, borderWidth: StyleSheet.hairlineWidth, borderColor: colors.line },
  h: { fontSize: 16, fontWeight: '700', color: colors.ink },
  muted: { color: colors.muted, fontSize: 13, lineHeight: 18 },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 8, color: colors.ink, fontFamily: 'monospace' },
  btn: { backgroundColor: colors.accent, paddingHorizontal: 14, paddingVertical: 9, borderRadius: 10 },
  btnText: { color: '#fff', fontWeight: '600' },
  btnGhost: { backgroundColor: 'transparent', borderWidth: 1, borderColor: colors.line },
  btnGhostText: { color: colors.ink, fontWeight: '600' },
});
