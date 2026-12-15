// Generează iconițele aplicației din semnul ParkSync (locul de parcare văzut de sus + punctul liber).
// Rulează: node scripts/icons.mjs   (scrie în assets/, folosește Playwright-ul din proiect)
import { chromium } from 'playwright';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const BLUE = '#2B47F5', YELLOW = '#FFC21A', GREEN = '#12B76A', WHITE = '#FFFFFF';
const out = (f) => path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'assets', f);

// semnul pe viewBox 64; `scale` îl micșorează în jurul centrului (zona sigură a iconițelor Android)
const mark = ({ line = WHITE, dot = GREEN, scale = 1 }) =>
  `<g transform="translate(32 32) scale(${scale}) translate(-32 -32)">
     <path d="M7 20 V50 H57 V20" stroke="${line}" stroke-opacity="0.5" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
     <path d="M19 13 V50 H45 V13" stroke="${line}" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
     <circle cx="32" cy="33" r="7.5" fill="${dot}"/></g>`;
const svg = (size, inner, bg = '') =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 64 64">${bg}${inner}</svg>`;

const ICONS = [
  ['icon.png', 1024, svg(1024, mark({ scale: 0.82 }), `<rect width="64" height="64" fill="${BLUE}"/>`)],
  ['favicon.png', 48, svg(48, mark({}), `<rect width="64" height="64" rx="14" fill="${BLUE}"/>`)],
  ['android-icon-background.png', 512, svg(512, '', `<rect width="64" height="64" fill="${BLUE}"/>`)],
  ['android-icon-foreground.png', 512, svg(512, mark({ scale: 0.6 }))],
  ['android-icon-monochrome.png', 432, svg(432, mark({ dot: WHITE, scale: 0.6 }))],
  ['splash-icon.png', 1024, svg(1024, mark({ dot: YELLOW, scale: 0.7 }))],
];

const browser = await chromium.launch();
const page = await browser.newPage();
for (const [file, size, s] of ICONS) {
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(`<html><body style="margin:0;background:transparent">${s}</body></html>`);
  await page.locator('svg').screenshot({ path: out(file), omitBackground: true });
  console.log('ok', file, size);
}
await browser.close();
