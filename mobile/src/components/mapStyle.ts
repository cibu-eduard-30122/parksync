// Stilul hărții ParkSync pe web (MapLibre + OpenFreeMap): recolorare în paleta aplicației și clădiri 3D. Doar pentru web.
// Folosit de harta mare (MapCanvas.web.tsx) și de decupajele de hartă din carduri (MapThumb.web.tsx).
// Două stări: ziua luminoasă și vie (verde proaspăt, apă albastru-cer, bulevarde galbene, blocuri lila-albastre) și
// noaptea, bleumarin adânc cu bulevarde chihlimbar ca luminile orașului, pe care acele strălucesc.
import { setWorkerUrl, type LayerSpecification, type Map as MLMap } from 'maplibre-gl';

import type { Mood } from '@/lib/mood';

// worker-ul MapLibre e copiat în public/ la instalare (scripts/maplibre-worker.mjs); orice hartă web trece pe aici
if (typeof window !== 'undefined') setWorkerUrl(`${window.location.origin}/maplibre-gl-worker.mjs`);

export const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/positron';

/** Culoarea de sub hartă cât se încarcă plăcile. */
export const MAP_BG: Record<Mood, string> = { day: '#F2F6EF', night: '#081229' };

type Paint = [string, string, unknown][];
const roads = (minor: string, major: string, majorCase: string, moto: string, motoCase: string): Paint => [
  ['highway_minor', 'line-color', minor],
  ['highway_path', 'line-color', minor],
  ['highway_major_casing', 'line-color', majorCase],
  ['highway_major_inner', 'line-color', major],
  ['highway_major_subtle', 'line-color', major],
  ['highway_motorway_casing', 'line-color', motoCase],
  ['highway_motorway_inner', 'line-color', moto],
  ['highway_motorway_subtle', 'line-color', moto],
  ['highway_motorway_bridge_casing', 'line-color', motoCase],
  ['highway_motorway_bridge_inner', 'line-color', moto],
];

const PAINT: Record<Mood, Paint> = {
  day: [
    ['background', 'background-color', MAP_BG.day],
    ['park', 'fill-color', '#B5E3A1'],
    ['landcover_wood', 'fill-color', '#A6DA92'],
    ['water', 'fill-color', '#6EC3FF'],
    ['waterway', 'line-color', '#6EC3FF'],
    ['landuse_residential', 'fill-color', '#ECF1EA'],
    ['building', 'fill-color', '#E4E6F5'],
    ['building', 'fill-outline-color', '#D3D7EE'],
    ['aeroway-area', 'fill-color', '#EAE6FF'],
    ['railway', 'line-color', '#C9CEDB'],
    ...roads('#FFFFFF', '#FFD966', '#F5B92E', '#FFC23D', '#F29E1F'),
  ],
  night: [
    ['background', 'background-color', MAP_BG.night],
    ['park', 'fill-color', '#0C2B2C'],
    ['landcover_wood', 'fill-color', '#0B2729'],
    ['water', 'fill-color', '#030A1B'],
    ['waterway', 'line-color', '#05112A'],
    ['landuse_residential', 'fill-color', '#0B1734'],
    ['building', 'fill-color', '#14234C'],
    ['building', 'fill-outline-color', '#1B2C5E'],
    ['aeroway-area', 'fill-color', '#101D40'],
    ['railway', 'line-color', '#22305C'],
    ...roads('#1B2B58', '#B07D25', '#3A2A0C', '#E5A333', '#4A3510'),
  ],
};

const BUILDINGS: Record<Mood, unknown> = {
  // de la crem la lavandă pe măsură ce clădirea crește: orașul capătă relief și culoare
  day: ['interpolate', ['linear'], ['coalesce', ['get', 'render_height'], 8], 0, '#EEF0FB', 18, '#CDD3FF', 45, '#9AA8FF'],
  // noaptea, blocurile înalte sunt mai luminoase, ca niște ferestre aprinse
  night: ['interpolate', ['linear'], ['coalesce', ['get', 'render_height'], 8], 0, '#16254F', 18, '#223779', 45, '#3A57B4'],
};
const LABELS: Record<Mood, [string, string]> = { day: ['#59607A', '#FFFFFF'], night: ['#C9D4F2', '#081229'] };

/** Aplică paleta (zi sau noapte) și adaugă clădirile 3D; se poate chema din nou când se schimbă starea. */
export function brandStyle(m: MLMap, opts: { labels?: boolean; mood?: Mood } = {}) {
  const mood = opts.mood ?? 'day';
  for (const [layer, prop, val] of PAINT[mood]) if (m.getLayer(layer)) m.setPaintProperty(layer, prop as never, val as never);
  const layers = m.getStyle().layers as LayerSpecification[];
  for (const l of layers) {
    if (l.type !== 'symbol') continue;
    if (opts.labels === false) m.setLayoutProperty(l.id, 'visibility', 'none');
    else {
      m.setPaintProperty(l.id, 'text-color', LABELS[mood][0]);
      m.setPaintProperty(l.id, 'text-halo-color', LABELS[mood][1]);
    }
  }
  if (!m.getLayer('ps-3d')) {
    m.addLayer({
      id: 'ps-3d', type: 'fill-extrusion', source: 'openmaptiles', 'source-layer': 'building', minzoom: 14,
      paint: {
        'fill-extrusion-color': BUILDINGS[mood] as never,
        'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 8],
        'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
        'fill-extrusion-opacity': ['interpolate', ['linear'], ['zoom'], 14, 0, 15, 0.9],
      },
    }, layers.find((l) => l.type === 'symbol')?.id);
  } else {
    m.setPaintProperty('ps-3d', 'fill-extrusion-color', BUILDINGS[mood] as never);
  }
}
