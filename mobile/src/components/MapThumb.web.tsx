// Decupaj de hartă pentru carduri și pagina locului (web): locul real, în perspectivă, cu clădiri 3D.
// Ține locul pozelor până le încarcă gazdele. Harta se creează doar când cardul intră pe ecran și se
// distruge când iese, ca să nu depășim numărul de contexte WebGL al browserului.
import { Map as MLMap } from 'maplibre-gl';
import { useEffect, useRef, useState } from 'react';
import { View, type StyleProp, type ViewStyle } from 'react-native';

import { useMood } from '@/lib/mood';

import { brandStyle, MAP_BG, MAP_STYLE_URL } from './mapStyle';

export function MapThumb({ lat, lon, zoom = 16.3, pitch = 55, bearing = -18, style, seed = 0 }: {
  lat: number; lon: number; zoom?: number; pitch?: number; bearing?: number; style?: StyleProp<ViewStyle>; seed?: number;
}) {
  const host = useRef<HTMLElement | null>(null);
  const [visible, setVisible] = useState(false);
  const mood = useMood();

  useEffect(() => {
    const el = host.current;
    if (!el || typeof IntersectionObserver === 'undefined') return setVisible(true);
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { rootMargin: '200px' });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    const el = host.current;
    if (!el || !visible) return;
    const m = new MLMap({
      container: el, style: MAP_STYLE_URL, center: [lon, lat], zoom, pitch,
      // un unghi puțin diferit pentru fiecare loc, ca acoperirile să nu arate la fel
      bearing: bearing + ((seed * 37) % 50) - 25,
      interactive: false, attributionControl: false, fadeDuration: 0,
    });
    m.on('load', () => brandStyle(m, { labels: false, mood }));
    return () => m.remove();
  }, [visible, lat, lon, zoom, pitch, bearing, seed, mood]);

  return (
    <View style={[{ overflow: 'hidden', backgroundColor: MAP_BG[mood] }, style]}>
      <View ref={(n) => { host.current = n as unknown as HTMLElement | null; }} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }} />
    </View>
  );
}
