// Shared by check_game.mjs and check_explorer.mjs: serves dist/ and opens one page in Chromium at a time.
// Needs a build first (npm run build) and Playwright (npm install --no-save playwright && npx playwright install chromium).
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { existsSync, mkdirSync, readFileSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');
const DIST = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist');
export const SHOTS = process.env.SHOTS || join(tmpdir(), 'temple-shots');
export const SIZES = { desktop: [1440, 900], tablet: [820, 1180], phone: [390, 844], landscape: [844, 390], laptop: [1024, 768] };
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.woff2': 'font/woff2', '.wasm': 'application/wasm' };
const server = createServer((q, r) => {
  const f = join(DIST, normalize(decodeURIComponent(q.url.split('?')[0])).replace(/\/$/, '/index.html'));
  if (!f.startsWith(DIST) || !existsSync(f) || !statSync(f).isFile()) return r.writeHead(404).end();
  r.writeHead(200, { 'content-type': TYPES[extname(f)] ?? 'application/octet-stream' }).end(readFileSync(f));
});

let failed = 0;
export const ok = (name, good, seen = '') => { if (!good) failed += 1; console.log(good ? 'ok  ' : 'FAIL', name, good ? '' : JSON.stringify(seen).slice(0, 400)); };
export const finish = () => { server.close(); console.log(failed ? `${failed} failed` : 'all passed', `(pictures in ${SHOTS})`); process.exitCode = failed ? 1 : 0; };

/** motion: let things move, as for a visitor who has not asked for less. flat: no WebGL, which is quick and also a case the page must survive. storage: what localStorage holds at the start. */
export async function run(name, size, hash, steps, { flat = false, storage = {}, init, motion = false } = {}) {
  if (!existsSync(join(DIST, 'index.html'))) throw new Error('Run npm run build first');
  if (!server.listening) await new Promise((r) => server.listen(0, '127.0.0.1', r));
  mkdirSync(SHOTS, { recursive: true });
  const b = await chromium.launch(process.platform === 'linux' ? { args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] } : process.platform === 'darwin' ? { args: ['--use-angle=metal'] } : {}); // on a Mac the headless browser draws on the processor unless told otherwise
  try {
    const [width, height] = SIZES[size], small = size === 'phone' || size === 'landscape';
    const c = await b.newContext({ viewport: { width, height }, hasTouch: small || size === 'tablet', isMobile: small, reducedMotion: motion ? 'no-preference' : 'reduce' }), p = await c.newPage(); p.setDefaultTimeout(60000);
    p.on('pageerror', (e) => ok(`${name}: no page errors`, false, e.message));
    p.on('console', (m) => { if (m.type() === 'error' && !/WebGL|status of 404/.test(m.text())) ok(`${name}: no console errors`, false, m.text()); });
    await p.addInitScript(({ flat, storage }) => { if (flat) HTMLCanvasElement.prototype.getContext = () => null; try { for (const [k, v] of Object.entries(storage)) localStorage.setItem(k, v); } catch { /* no storage */ } }, { flat, storage: { seen: '1', ...storage } });
    if (init) await p.addInitScript(init);
    await p.goto(`http://127.0.0.1:${server.address().port}/index.html${hash}`); await p.waitForFunction(() => document.getElementById('cover').hidden, null, { timeout: 120000 }); await p.waitForTimeout(500);
    await steps(p, (shot) => p.screenshot({ path: join(SHOTS, `${name}-${shot}.png`), timeout: 120000 }));
  } catch (e) { ok(name, false, e.message); } finally { await b.close(); }
}

/** Nothing may run off the side, and no two panels may overlap. */
export async function tidy(p, name) {
  const bad = await p.evaluate(() => {
    const out = [], seen = (e) => !e.hidden && getComputedStyle(e).display !== 'none';
    for (const el of document.querySelectorAll('#app *, dialog[open] *')) { const r = el.getBoundingClientRect(); if (r.width && (r.right > innerWidth + 1 || r.left < -1) && getComputedStyle(el).position !== 'absolute') out.push(`${el.tagName}.${el.className} off the side`); }
    const all = [...document.querySelectorAll('#bar, #left, #detail, #tour, #game, #dock, .hint, .pad, .legend, .caption')].filter(seen).map((e) => [e.id || e.className, e.getBoundingClientRect()]);
    all.forEach(([a, x], i) => all.slice(i + 1).forEach(([b, y]) => { if (Math.min(x.right, y.right) - Math.max(x.left, y.left) > 1 && Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 1) out.push(`${a} overlaps ${b}`); }));
    return out.slice(0, 5);
  });
  if (bad.length) ok(`${name}: layout`, false, bad); return !bad.length;
}
