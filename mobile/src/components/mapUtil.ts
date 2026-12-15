// Rărirea acelor de pe hartă: păstrăm cel mult un ac pe celulă de ecran, ales după importanță,
// ca harta să rămână lizibilă la orice zoom. Când te apropii, celulele se micșorează și apar toate.
export interface Clutterable {
  lat: number;
  lon: number;
  label: string;
  tone: string;
  selected?: boolean;
  /** Locuri libere acum (doar la parcările publice). */
  free?: number;
}

function weight(p: Clutterable): number {
  if (p.selected || p.tone === 'dest') return 100;
  if (p.tone === 'private') return 14;
  const free = Number(p.label);
  return 10 + (Number.isFinite(free) ? Math.min(free, 50) / 5 : 0);     // parcările mari bat locurile private
}

/** `lonCell` = lățimea unei celule în grade de longitudine (≈ lățimea unui ac pe ecran). */
export function declutter<P extends Clutterable>(pins: P[], lonCell: number, lat0: number): P[] {
  const latCell = lonCell * Math.cos((lat0 * Math.PI) / 180) * 0.62;      // acul e mai lat decât înalt
  const taken = new Map<string, P>();
  for (const p of [...pins].sort((a, b) => weight(b) - weight(a))) {
    const key = `${Math.floor(p.lon / lonCell)}:${Math.floor(p.lat / latCell)}`;
    if (!taken.has(key)) taken.set(key, p);
  }
  return [...taken.values()];
}

/** Un grup de parcări publice apropiate, desenat ca o bulă cu locurile lor libere (ca la Apple Maps / Airbnb). */
export interface Cluster {
  id: string;
  lat: number;
  lon: number;
  count: number;
  /** Locurile libere din toate parcările grupului: bula arată acest număr, ca acele publice. */
  free: number;
  /** `bad` doar când tot grupul e plin (bula se stinge); altfel `ok`. */
  tone: 'ok' | 'bad';
}

export const isCluster = (x: object): x is Cluster => 'count' in x;

/** Eticheta și diametrul unei bule: crește cu numărul de cifre, ca „1.240” să încapă. */
export function clusterFace(cl: Cluster): { label: string; size: number } {
  const label = cl.free.toLocaleString('ro-RO');
  return { label, size: label.length <= 2 ? 32 : label.length === 3 ? 38 : 48 };
}

/**
 * Grupează parcările publice văzute de departe, după distanță (ca aplicațiile de hărți): fiecare parcare intră
 * în primul grup al cărui centru e mai aproape de `lonCell` (≈ diametrul unei bule pe ecran); altfel pornește
 * un grup nou. O parcare singură rămâne punct. Când te apropii, raza scade și bulele se sparg.
 */
export function cluster<P extends Clutterable>(pins: P[], lonCell: number, lat0: number): (P | Cluster)[] {
  const k = Math.cos((lat0 * Math.PI) / 180);      // un grad de longitudine e mai scurt decât unul de latitudine
  const groups: { lat: number; lon: number; items: P[] }[] = [];
  for (const p of pins) {
    let best: (typeof groups)[number] | undefined;
    let bestD = lonCell;
    for (const g of groups) {
      const d = Math.hypot(p.lon - g.lon, (p.lat - g.lat) / k);
      if (d < bestD) {
        bestD = d;
        best = g;
      }
    }
    if (!best) {
      groups.push({ lat: p.lat, lon: p.lon, items: [p] });
      continue;
    }
    best.items.push(p);
    const n = best.items.length;
    best.lat += (p.lat - best.lat) / n;
    best.lon += (p.lon - best.lon) / n;
  }
  return groups.map((g): P | Cluster => {
    if (g.items.length === 1) return g.items[0];
    const free = g.items.reduce((sum, p) => sum + (p.free ?? 0), 0);
    return {
      id: `cl:${g.items[0].lat.toFixed(5)}:${g.items[0].lon.toFixed(5)}`,
      lat: g.lat,
      lon: g.lon,
      count: g.items.length,
      free,
      tone: free > 0 ? 'ok' : 'bad',
    };
  });
}
