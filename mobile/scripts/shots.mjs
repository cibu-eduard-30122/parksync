// Harness vizual: deschide aplicația web (Expo, :8082) pe ecran de telefon și de desktop,
// parcurge ecranele principale, face capturi pe toată lungimea (derulând lista interioară)
// și raportează erorile din consolă. Rulează după fiecare iterație de design:
//
//   node scripts/shots.mjs --build        # exportă aplicația web (dist-web), apoi capturi pe toate ecranele
//   node scripts/shots.mjs acasa map spot  # doar unele ecrane (după începutul numelui), pe exportul existent
//
// Servește singur exportul static (dist-web) pe :8090; serverul de dezvoltare e prea lent pentru capturi
// (fiecare pagină reîncarcă tot pachetul). Cere backend-ul pornit (scripts/run_live.py).
// Capturile ajung în ../docs/design/shots/auto/.
import { execSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import { homedir } from 'node:os';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const APP = join(dirname(fileURLToPath(import.meta.url)), '..');
const DIST = join(APP, 'dist-web');
const OUT = join(APP, '..', 'docs', 'design', 'shots', 'auto');
const PORT = 8090;
const BASE = process.env.SHOTS_BASE ?? `http://127.0.0.1:${PORT}`;
const VIEWPORTS = { telefon: { width: 390, height: 844 }, desktop: { width: 1280, height: 860 } };
// ruta -> un text care apare când ecranul e gata
const ROUTES = {
  '/': 'pentru două ore',
  '/?mood=noapte': 'pentru două ore',
  '/spot/121?dur=120': 'De știut',
  '/search': 'Destinație',
  '/bookings': 'Rezervări',
  '/profile': 'Profil',
  '/dev': 'Decupaje de hartă',
  '/brand': 'Varianta A',
};
const MAX_SEGMENTS = 5;

const args = process.argv.slice(2);
if (args.includes('--build') || !existsSync(join(DIST, 'index.html'))) {
  console.log('Export web…');
  try {
    execSync('npx expo export --platform web --output-dir dist-web', { cwd: APP, stdio: 'pipe' });
  } catch (e) {
    console.log(String(e.stdout ?? '').slice(-2000), String(e.stderr ?? '').slice(-2000));
    process.exit(1);
  }
}
const only = args.filter((a) => !a.startsWith('--'));

// server static cu întoarcere la index.html pentru rutele aplicației (output: "single")
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.ttf': 'font/ttf', '.json': 'application/json', '.ico': 'image/x-icon', '.svg': 'image/svg+xml' };
const server = process.env.SHOTS_BASE ? null : createServer((req, res) => {
  const path = normalize(decodeURIComponent(req.url.split('?')[0])).replace(/^([/\\])+/, '');
  let file = join(DIST, path);
  if (!file.startsWith(DIST) || !existsSync(file) || !extname(file)) file = join(DIST, 'index.html');
  res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
  res.end(readFileSync(file));
}).listen(PORT);
// numele se dau fără „/” (acasa, map, spot...): Git Bash pe Windows transformă „/map” într-o cale de fișier
const nameOf = (r) => (r === '/' ? 'acasa' : r.startsWith('/?') ? `acasa-${r.slice(2).replace(/[=&]+/g, '-')}` : r.replace(/^\//, ''));
const wanted = only.map((a) => a.replace(/^.*[\\/]Git[\\/]/, '').replace(/^\//, '') || 'acasa');
const routes = Object.entries(ROUTES).filter(([r]) => !wanted.length || wanted.some((w) => nameOf(r).startsWith(w)));
if (!routes.length) {
  console.log(`Niciun ecran nu se potrivește cu: ${only.join(' ')}. Ecrane: ${Object.keys(ROUTES).map(nameOf).join(', ')}`);
  process.exit(1);
}
mkdirSync(OUT, { recursive: true });

// dacă Chromium-ul versiunii instalate lipsește, folosim orice headless shell deja descărcat (fără download nou)
async function launch() {
  try {
    return await chromium.launch();
  } catch (e) {
    const root = join(homedir(), 'AppData', 'Local', 'ms-playwright');
    const dirs = existsSync(root) ? readdirSync(root).filter((d) => d.startsWith('chromium_headless_shell-')).sort().reverse() : [];
    for (const d of dirs) {
      const exe = join(root, d, 'chrome-headless-shell-win64', 'chrome-headless-shell.exe');
      if (existsSync(exe)) return chromium.launch({ executablePath: exe });
    }
    throw e;
  }
}
const browser = await launch();
let problems = 0;
for (const [vpName, vp] of Object.entries(VIEWPORTS)) {
  const page = await browser.newPage({ viewport: vp, deviceScaleFactor: 1 });
  const errors = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(String(e)));
  for (const [route, ready] of routes) {
    errors.length = 0;
    const slug = nameOf(route).replace(/[/?=&]+/g, '-');
    await page.goto(BASE + route, { waitUntil: 'domcontentloaded', timeout: 30000 });
    try {
      await page.getByText(ready).first().waitFor({ timeout: 20000 });
    } catch {
      console.log(`!! ${vpName} ${route}: nu a apărut „${ready}”`);
      problems++;
    }
    // ecranul de pornire acoperă orice rută la prima încărcare: așteptăm să dispară (cel mult 5 s)
    await page.getByText('Parcarea din cartier, rezervată în câteva secunde.').first().waitFor({ state: 'hidden', timeout: 5000 }).catch(() => {});
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(700);
    // harta vectorială: așteptăm plăcile și zborul de deschidere
    if (await page.locator('.maplibregl-canvas').count()) await page.waitForTimeout(7000);
    // lista care derulează: cel mai înalt element cu overflow (în React Native Web pagina nu derulează)
    const total = await page.evaluate(() => {
      const els = [...document.querySelectorAll('div')].filter((d) => d.scrollHeight > d.clientHeight + 50 && getComputedStyle(d).overflowY !== 'visible');
      els.sort((a, b) => b.scrollHeight - a.scrollHeight);
      window.__scroller = els[0] ?? null;
      return els[0] ? [els[0].scrollHeight, els[0].clientHeight] : null;
    });
    for (const f of readdirSync(OUT)) if (f.startsWith(`${slug}-${vpName}-`)) rmSync(join(OUT, f));
    const segments = total ? Math.min(MAX_SEGMENTS, Math.ceil(total[0] / total[1])) : 1;
    for (let i = 0; i < segments; i++) {
      if (total) await page.evaluate((y) => { window.__scroller.scrollTop = y; }, i * total[1] * 0.9);
      await page.waitForTimeout(250);
      await page.screenshot({ path: join(OUT, `${slug}-${vpName}-${i + 1}.png`) });
    }
    const real = errors.filter((e) => !e.includes('DevTools') && !e.includes('expo-notifications'));
    if (real.length) {
      problems++;
      console.log(`!! ${vpName} ${route}: ${real.length} erori în consolă\n   ${real.slice(0, 3).join('\n   ')}`);
    } else {
      console.log(`ok ${vpName} ${route} (${segments} capturi)`);
    }
  }
  await page.close();
}
await browser.close();
server?.close();
console.log(problems ? `\n${problems} probleme. Capturi în ${OUT}` : `\nTotul în regulă. Capturi în ${OUT}`);
process.exit(problems ? 1 : 0);
