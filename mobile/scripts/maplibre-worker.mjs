// Copiază worker-ul MapLibre în public/, de unde îl servește aplicația web (Metro nu știe să împacheteze
// worker-ele). Rulează singur după `npm install` (postinstall).
import { copyFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const app = join(dirname(fileURLToPath(import.meta.url)), '..');
mkdirSync(join(app, 'public'), { recursive: true });
copyFileSync(join(app, 'node_modules', 'maplibre-gl', 'dist', 'maplibre-gl-worker.mjs'), join(app, 'public', 'maplibre-gl-worker.mjs'));
