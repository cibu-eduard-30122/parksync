// Galeria de design (/dev): piesele vizuale pe un singur ecran, ca să le verificăm rapid pe telefon și în
// capturile automate. Nu apare în meniuri.
import { ScrollView, View } from 'react-native';

import { MapThumb } from '@/components/MapThumb';
import { T } from '@/components/ui';
import { c, sp } from '@/lib/theme';

const PLACES = [
  { name: 'Piața Unirii', lat: 46.7699, lon: 23.5899 },
  { name: 'Mărăști', lat: 46.7781, lon: 23.6145 },
  { name: 'Zorilor', lat: 46.7553, lon: 23.5732 },
  { name: 'Gheorgheni', lat: 46.7672, lon: 23.6286 },
];

export default function DevGallery() {
  return (
    <ScrollView style={{ flex: 1, backgroundColor: c.bg }} contentContainerStyle={{ padding: sp(4), gap: sp(4) }}>
      <T v="title">Decupaje de hartă</T>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: sp(3) }}>
        {PLACES.map((p, i) => (
          <View key={p.name} style={{ width: 300, gap: 4 }}>
            <MapThumb lat={p.lat} lon={p.lon} seed={i} style={{ height: 170, borderRadius: 18 }} />
            <T v="strong">{p.name}</T>
          </View>
        ))}
      </View>
    </ScrollView>
  );
}
