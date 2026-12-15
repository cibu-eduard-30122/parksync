// Pagină de lucru: cele trei direcții propuse pentru semn și ecranul de pornire, una lângă alta, ca să alegem.
// Se deschide la /brand (pe web) sau din ecranul /dev. Nu face parte din aplicația finală.
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { MarkBay, MarkPin, SplashA, SplashB, SplashC } from '@/components/brand';
import { c, font, sp } from '@/lib/theme';

const OPTIONS = [
  { key: 'A', title: 'Varianta A, „Senzorul”', text: 'Luminoasă, ca restul aplicației. Semnul: locul de parcare văzut de sus, cu punctul verde al locului liber. La pornire, din punct pornesc inelele senzorului, o dată.', Splash: SplashA },
  { key: 'B', title: 'Varianta B, „Electric”', text: 'Tot ecranul în albastrul mărcii, curajoasă. Același semn, alb cu punct galben. Încărcarea e o bordură vopsită galben-alb care se umple.', Splash: SplashB },
  { key: 'C', title: 'Varianta C, „Harta vie”', text: 'Cea mai colorată: o hartă a Clujului cu ace în culorile tipurilor de loc. Semnul: un ac de hartă cu locul liber în el.', Splash: SplashC },
];

export default function BrandScreen() {
  return (
    <ScrollView contentContainerStyle={s.wrap}>
      <View style={s.marks}>
        <MarkBay size={64} />
        <MarkBay size={64} tile={c.text} dot={c.time} />
        <MarkPin size={64} />
        <MarkBay size={40} />
        <MarkPin size={40} />
      </View>
      <View style={s.row}>
        {OPTIONS.map(({ key, title, text, Splash }) => (
          <View key={key} style={s.option}>
            <Splash />
            <Text style={s.title}>{title}</Text>
            <Text style={s.text}>{text}</Text>
          </View>
        ))}
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  wrap: { padding: sp(6), gap: sp(6), backgroundColor: c.bg, alignItems: 'center' },
  marks: { flexDirection: 'row', gap: sp(5), alignItems: 'center', flexWrap: 'wrap', justifyContent: 'center' },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: sp(8), justifyContent: 'center' },
  option: { width: 340, gap: sp(2) },
  title: { fontFamily: font.headBold, fontSize: 20, color: c.text, marginTop: sp(2) },
  text: { fontFamily: font.body, fontSize: 14, lineHeight: 20, color: c.sub },
});
