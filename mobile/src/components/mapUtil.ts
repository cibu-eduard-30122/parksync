// Rărirea acelor de pe hartă: păstrăm cel mult un ac pe celulă de ecran, ales după importanță,
// ca harta să rămână lizibilă la orice zoom. Când te apropii, celulele se micșorează și apar toate.
export interface Clutterable {
  lat: number;
  lon: number;
  label: string;
  tone: string;
  selected?: boolean;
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
