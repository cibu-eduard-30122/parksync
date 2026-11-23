// Intrare în cont: autentificare, cont nou sau contul demo (fără parolă, pentru prezentări).
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, errorText, FadeIn, Field, IconButton, Notice, Segmented, success, T } from '@/components/ui';
import { useParkSync } from '@/lib/store';
import { c, sp } from '@/lib/theme';

const POINTS: { icon: keyof typeof Ionicons.glyphMap; title: string; text: string }[] = [
  { icon: 'key', title: 'Locuri private, cu oră de plecare', text: 'Parchezi în curtea cuiva cât e la muncă și pleci înainte să se întoarcă.' },
  { icon: 'shield-checkmark', title: 'Încrederea se câștigă', text: 'Fiecare plecare la timp îți deschide mai multe locuri. Întârzierile costă.' },
  { icon: 'cash', title: 'Câștigi din locul tău', text: 'Îl închiriezi cât ești plecat. Tu alegi prețul, noi îți arătăm cât cer parcările din jur.' },
];

export default function AuthScreen() {
  const router = useRouter();
  const { signIn, signUp, signInDemo } = useParkSync();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [plate, setPlate] = useState('');
  const [busy, setBusy] = useState<'form' | 'demo' | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const run = async (which: 'form' | 'demo') => {
    setBusy(which);
    setErr(null);
    try {
      if (which === 'demo') await signInDemo();
      else if (mode === 'login') await signIn(email, password);
      else await signUp(name, email, password, plate);
      success();
      router.back();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.bg }}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={s.wrap} keyboardShouldPersistTaps="handled">
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
            <View style={s.mark}><T v="title" color={c.onBrand}>P</T></View>
            <IconButton icon="close" label="Închide" onPress={() => router.back()} />
          </View>

          <FadeIn style={{ gap: sp(2) }}>
            <T v="display">Parchează unde{'\n'}chiar e loc.</T>
            <T v="body" color={c.sub}>Parcări publice în timp real și locuri private împrumutate de vecinii tăi din Cluj.</T>
          </FadeIn>

          <FadeIn delay={80} style={{ gap: sp(3.5) }}>
            {POINTS.map((p) => (
              <View key={p.title} style={{ flexDirection: 'row', gap: sp(3) }}>
                <Ionicons name={p.icon} size={20} color={c.brand} style={{ marginTop: 2 }} />
                <View style={{ flex: 1 }}>
                  <T v="strong">{p.title}</T>
                  <T v="sub">{p.text}</T>
                </View>
              </View>
            ))}
          </FadeIn>

          <FadeIn delay={160} style={{ gap: sp(3.5) }}>
            <Segmented value={mode} onChange={setMode} options={[{ value: 'login', label: 'Am cont' }, { value: 'register', label: 'Cont nou' }]} />
            {mode === 'register' ? <Field label="Nume" value={name} onChangeText={setName} placeholder="Cum te strigă lumea" autoComplete="name" /> : null}
            <Field label="Email" value={email} onChangeText={setEmail} placeholder="nume@exemplu.ro" autoCapitalize="none" keyboardType="email-address" autoComplete="email" />
            <Field label="Parolă" value={password} onChangeText={setPassword} placeholder={mode === 'register' ? 'Minimum 8 caractere' : 'Parola ta'} secureTextEntry autoComplete={mode === 'register' ? 'new-password' : 'current-password'} />
            {mode === 'register' ? (
              <Field label="Număr de înmatriculare" value={plate} onChangeText={setPlate} placeholder="CJ 01 ABC" autoCapitalize="characters"
                hint="Gazda îl vede când rezervi, ca să-ți recunoască mașina. Îl poți adăuga și mai târziu." />
            ) : null}
            {err ? <Notice text={err} /> : null}
            <Button label={mode === 'login' ? 'Intră în cont' : 'Creează contul'} onPress={() => run('form')} loading={busy === 'form'} disabled={busy !== null} />
            <Button kind="ghost" icon="flash" label="Încearcă cu contul demo" onPress={() => run('demo')} loading={busy === 'demo'} disabled={busy !== null} />
            <T v="sub" style={{ textAlign: 'center' }}>Poți explora harta și fără cont. Contul e necesar doar ca să rezervi sau să-ți împrumuți locul.</T>
          </FadeIn>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(5), gap: sp(7), paddingBottom: sp(10), maxWidth: 520, width: '100%', alignSelf: 'center' },
  mark: { width: 44, height: 44, borderRadius: 10, backgroundColor: c.brand, alignItems: 'center', justifyContent: 'center' },
});
