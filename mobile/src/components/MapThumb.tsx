// Decupaj de hartă pentru carduri și pagina locului (Android/iOS): locul real, în perspectivă, fără interacțiune.
// Pe Android folosim „lite mode” (o imagine statică), ca o listă cu multe carduri să rămână fluidă.
import { Platform, View, type StyleProp, type ViewStyle } from 'react-native';
import MapView from 'react-native-maps';

import { useMood } from '@/lib/mood';
import { c, night } from '@/lib/theme';

import { MAP_STYLES } from './MapCanvas';

export function MapThumb({ lat, lon, zoom = 16.3, pitch = 55, bearing = -18, style, seed = 0 }: {
  lat: number; lon: number; zoom?: number; pitch?: number; bearing?: number; style?: StyleProp<ViewStyle>; seed?: number;
}) {
  const mood = useMood();
  return (
    <View style={[{ overflow: 'hidden', backgroundColor: mood === 'night' ? night.thumb : c.mapDay }, style]} pointerEvents="none">
      <MapView
        style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }}
        liteMode={Platform.OS === 'android'}
        key={mood}
        customMapStyle={MAP_STYLES[mood]}
        userInterfaceStyle={mood === 'night' ? 'dark' : 'light'}
        mapType={Platform.OS === 'ios' ? 'mutedStandard' : 'standard'}
        initialCamera={{ center: { latitude: lat, longitude: lon }, zoom, pitch, heading: bearing + ((seed * 37) % 50) - 25, altitude: 600 }}
        showsBuildings
        showsPointsOfInterests={false}
        scrollEnabled={false}
        zoomEnabled={false}
        rotateEnabled={false}
        pitchEnabled={false}
        toolbarEnabled={false}
      />
    </View>
  );
}
