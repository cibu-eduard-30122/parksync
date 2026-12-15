// Formatări în română pentru timp, distanță și credite.
export function hhmm(ts: number): string {
  const d = new Date(ts * 1000);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

/** Ora simulată a rețelei de senzori (secunde de la miezul nopții). */
export function simClock(simT: number): string {
  const s = ((simT % 86400) + 86400) % 86400;
  return `${String(Math.floor(s / 3600)).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}`;
}

const DAYS_SHORT = ['L', 'Ma', 'Mi', 'J', 'V', 'S', 'D'];
const DAYS_LONG = ['luni', 'marți', 'miercuri', 'joi', 'vineri', 'sâmbătă', 'duminică'];
const MONTHS = ['ian', 'feb', 'mar', 'apr', 'mai', 'iun', 'iul', 'aug', 'sep', 'oct', 'nov', 'dec'];

export function dayLabel(ts: number, now = Date.now() / 1000): string {
  const d = new Date(ts * 1000), n = new Date(now * 1000);
  const mid = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((mid(d) - mid(n)) / 86400000);
  if (diff === 0) return 'azi';
  if (diff === 1) return 'mâine';
  if (diff === -1) return 'ieri';
  return `${DAYS_LONG[(d.getDay() + 6) % 7]}, ${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

export function interval(start: number, end: number): string {
  return `${dayLabel(start)}, ${hhmm(start)} – ${hhmm(end)}`;
}

export function daysLabel(days: number[]): string {
  const s = [...days].sort((a, b) => a - b);
  if (s.length === 7) return 'Zilnic';
  if (s.join() === '0,1,2,3,4') return 'Luni – vineri';
  if (s.join() === '5,6') return 'Weekend';
  const run = s.every((d, i) => i === 0 || d === s[i - 1] + 1);
  return run && s.length > 2 ? `${DAYS_SHORT[s[0]]} – ${DAYS_SHORT[s[s.length - 1]]}` : s.map((d) => DAYS_SHORT[d]).join(', ');
}

export function duration(min: number): string {
  const m = Math.max(0, Math.round(min));
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60), rest = m % 60;
  return rest ? `${h} h ${rest} min` : `${h} h`;
}

/** „10 minute”, dar „30 de minute”: în română, de la 20 în sus numeralul cere „de”. */
export function minutes(n: number): string {
  const v = Math.round(n);
  return v === 1 ? 'un minut' : v % 100 >= 20 || v % 100 === 0 ? `${v} de minute` : `${v} minute`;
}

/** Sumă în lei, cu virgulă: „8 lei”, „8,56 lei”, „1.240 lei”. */
export function lei(n: number): string {
  const v = Math.round(n * 100) / 100;
  const [int, dec] = Math.abs(v).toFixed(2).split('.');
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  // spațiu care nu se desparte: „lei” nu ajunge niciodată singur pe rândul următor
  return `${v < 0 ? '−' : ''}${grouped}${dec === '00' ? '' : `,${dec}`}\u00A0lei`;
}

/** Preț pe oră scurt, pentru ace pe hartă: „4,5”. */
export function shortLei(n: number): string {
  return n % 1 ? n.toFixed(1).replace('.', ',') : String(n);
}

export const METHOD_LABEL: Record<string, string> = {
  sold: 'Sold ParkSync', card: 'Card', google_pay: 'Google Pay', apple_pay: 'Apple Pay', abonament: 'Abonament',
};

export function distance(m: number | undefined): string {
  if (m === undefined) return '';
  return m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`;
}

export function ago(ageS: number | null): string {
  if (ageS === null) return 'fără date';
  if (ageS < 5) return 'chiar acum';
  if (ageS < 60) return `acum ${Math.round(ageS)} s`;
  return `acum ${Math.round(ageS / 60)} min`;
}

export function initials(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase()).join('');
}

export function haversineM(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371000, rad = (d: number) => (d * Math.PI) / 180;
  const a = Math.sin(rad(lat2 - lat1) / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

export const KIND_LABEL: Record<string, string> = {
  curte: 'Curte', bloc: 'Loc la bloc', garaj: 'Garaj', subteran: 'Subteran', firma: 'Parcare de firmă',
  surface: 'La sol', street_side: 'Pe stradă', lane: 'Pe bandă', 'multi-storey': 'Supraetajat', underground: 'Subteran',
};

export function sourceLabel(src: string, mount: string | null): string {
  if (src === 'bariera') return 'Contor la barieră';
  if (src === 'satelit') return 'Imagine satelitară';
  return mount === 'sol' ? 'Senzori ultrasonici în carosabil' : 'Senzori ultrasonici pe stâlp';
}
