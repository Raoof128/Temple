// Wires the 3D world, the registry and the interface together. Holds the only copy of view state.
import './style.css';
import scripture from '../../data/scripture.json';
import { components, byId, sources } from '../data/index.js';
import { createSearch } from '../core/search.js';
import { createWorld } from './world.js';
import { createUI } from './ui.js';
import { STRUCTURES } from './ui-search.js';
import { reducedMotion, store } from './ui-dom.js';
import { registerTools } from './webmcp.js';

const SETTERS = { mode: 'setMode', peel: 'setPeel', section: 'setSection', time: 'setTime', cubit: 'setCubit', evidence: 'setEvidence', dimensions: 'setDimensions', camp: 'setCamp' };
// Peeling this far hides the item, so opening it puts its layer back.
const HIDDEN_AT = { 'tab.tachash': 1, 'tab.ram': 2, 'tab.goat': 3, 'tab.linen': 4, 'tab.boards': 5, 'tab.sockets': 5, 'tab.bars': 5, 'tmp.roof': 1, 'tmp.upper': 2, 'tmp.chambers': 3, 'tmp.walls': 4, 'tmp.windows': 4, 'tmp.porch': 4, 'tmp.hekhal': 5, 'tmp.debir': 5, 'tmp.doorsDebir': 5, 'tmp.doorsHekhal': 5, 'tmp.veil': 5, 'tmp.chains': 5 };

/** Stands in when WebGL is missing: search, entries and scripture still work. */
const flatWorld = () => new Proxy({ state: {}, flat: true }, { get: (t, k) => t[k] ?? (k === 'then' ? undefined : k === 'load' ? async () => {} : k === 'exportGLB' ? async () => { throw new Error('no 3D'); } : () => () => {}) });

const $ = (id) => document.getElementById(id);
let world, ui, loads = 0, statusTimer;

const app = {
  components, byId, sources, scripture, search: createSearch(components, scripture),
  structure: 'tabernacle', selected: null, verse: null, left: null,
  view: { mode: 'orbit', peel: 0, section: false, time: 'day', cubit: store.get('cubit') === 'royal' ? 'royal' : 'common', evidence: false, dimensions: true, camp: true, boards: 'plank', porch: 'house' },
  get world() { return world; },
  motion: () => !reducedMotion(),
  dur: (ms) => (reducedMotion() ? 0 : ms),
  say(text) { clearTimeout(statusTimer); $('status').textContent = ''; statusTimer = setTimeout(() => ($('status').textContent = text), 60); },
  layout: () => ui.layout(),
  fly(id) { if (app.view.mode === 'walk') app.setView({ mode: 'orbit' }); world.flyTo(id, { duration: app.dur(id === 'overview' ? 1800 : 1600) }); },

  async build() {
    const n = ++loads; $('cover').hidden = false;
    await new Promise((r) => setTimeout(r, 30)); // let the cover paint: building blocks the main thread
    if (n !== loads) return false;
    await world.load(app.structure, { boards: app.view.boards, porch: app.view.porch });
    if (n !== loads) return false;
    for (const [k, f] of Object.entries(SETTERS)) if (k !== 'mode' && world.state[k] !== app.view[k]) world[f](app.view[k]);
    if (app.selected) world.select(app.selected);
    $('cover').hidden = true;
    return true;
  },
  /** Applies only what changed. Variants change the geometry, so they rebuild. */
  async setView(patch) {
    const changed = Object.keys(patch).filter((k) => k in app.view && app.view[k] !== patch[k]);
    for (const k of changed) app.view[k] = patch[k];
    if (changed.includes('cubit')) store.set('cubit', app.view.cubit);
    for (const k of changed) if (SETTERS[k]) world[SETTERS[k]](app.view[k]);
    ui.sync(changed);
    if ((changed.includes('boards') && app.structure === 'tabernacle') || (changed.includes('porch') && app.structure === 'temple')) await app.build();
  },
  async switchTo(structure, { fly = true, push = true } = {}) {
    if (structure === app.structure && world.state.structure) return;
    ui.tour.stop({ fly: false });
    app.structure = structure; app.selected = app.verse = null; app.view.peel = 0; app.view.mode = 'orbit'; world.setMode('orbit');
    ui.closeDetail(); ui.refresh();
    if (push) route(true);
    if (await app.build() && fly) { ui.layout(); world.flyTo('overview', { duration: 0 }); }
    app.say(`Showing the ${STRUCTURES[structure].toLowerCase()}`);
  },
  async open(id, { fly = true, focus = false, push = true, verse } = {}) {
    const c = byId.get(id);
    if (!c) return app.say('There is no entry for this part yet');
    if (c.structure !== app.structure) await app.switchTo(c.structure, { fly: false, push: false });
    if (HIDDEN_AT[id] <= app.view.peel) app.setView({ peel: HIDDEN_AT[id] - 1 });
    if (id === 'tab.camp' || id === 'tab.standards') app.setView({ camp: true });
    app.selected = id; app.verse = null;
    ui.showComponent(c, { focus, verse });
    world.select(id);
    if (fly) app.fly(id);
    if (push) route(true);
  },
  async openVerse(ref, { focus = false, push = true } = {}) {
    const ids = components.filter((c) => c.refs.some((r) => { const m = /^(\w+ \d+):(\d+)(?:-(\d+))?$/.exec(r), [ch, v] = ref.split(':'); return m?.[1] === ch && +v >= +m[2] && +v <= +(m[3] ?? m[2]); })).map((c) => c.id);
    const first = ids.find((i) => byId.get(i).structure === app.structure) ?? ids[0];
    if (first && byId.get(first).structure !== app.structure) await app.switchTo(byId.get(first).structure, { fly: false, push: false });
    app.selected = first ?? null; app.verse = ref;
    if (first && HIDDEN_AT[first] <= app.view.peel) app.setView({ peel: HIDDEN_AT[first] - 1 });
    ui.showVerse(ref, ids, { focus });
    world.select(first ?? null);
    if (first) app.fly(first);
    if (push) route(true);
  },
  closeDetail() { app.selected = app.verse = null; ui.closeDetail(); route(false); },
  close() { app.closeDetail(); world.select(null); },
  toggleLeft: (panel) => ui.toggleLeft(panel),
  startTour() { ui.closeAll(); ui.tour.start(app.structure); },

  async copyLink(id) {
    const base = /^(https?|file):/.test(location.protocol) ? location.href.split('#')[0] : '', link = `${base}#${byId.get(id).structure}/${id}`;
    try { await navigator.clipboard.writeText(link); return 'Link copied'; } catch { /* no clipboard permission: fall through */ }
    const t = Object.assign(document.createElement('textarea'), { value: link }); document.body.append(t); t.select();
    let ok = false; try { ok = document.execCommand('copy'); } catch { /* refused */ } t.remove();
    return ok ? 'Link copied' : `Copy this: ${link}`;
  },
  async download(id) {
    try {
      const blob = await world.exportGLB(id), url = URL.createObjectURL(blob), a = Object.assign(document.createElement('a'), { href: url, download: `${id.replace('.', '-')}.glb` });
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 60000);
      return `Saved as ${a.download}, ${Math.max(1, Math.round(blob.size / 1024)).toLocaleString('en-AU')} KB, in metres`;
    } catch { return 'The model could not be exported here'; }
  },
};

// ---- Addresses: #temple/tmp.sea for an item, #temple/1KI.7.23 for a verse ------------------------
function route(push) {
  const hash = `#${app.structure}${app.verse ? `/${app.verse.replace(/[ :]/g, '.')}` : app.selected ? `/${app.selected}` : ''}`;
  if (location.hash === hash) return;
  try { history[push ? 'pushState' : 'replaceState'](null, '', hash); } catch { /* sandboxed frame */ }
}
function parse() {
  const [s, rest = ''] = decodeURIComponent(location.hash.slice(1)).split('/'), v = /^(\w+)\.(\d+)\.(\d+)$/.exec(rest);
  return { structure: STRUCTURES[s] ? s : byId.get(rest)?.structure, id: byId.has(rest) ? rest : null, verse: v && scripture[v[1]]?.[v[2]]?.[v[3]] ? `${v[1]} ${v[2]}:${v[3]}` : null };
}
async function follow() {
  const r = parse();
  if (r.id) return app.open(r.id, { push: false });
  if (r.verse) return app.openVerse(r.verse, { push: false });
  if (r.structure && r.structure !== app.structure) return app.switchTo(r.structure, { push: false });
  if (app.selected || app.verse) { app.selected = app.verse = null; ui.closeDetail(); world.select(null); }
}

async function start() {
  const first = parse();
  app.structure = first.structure ?? 'tabernacle';
  try { world = await createWorld($('scene'), { components }); } catch (e) { console.warn('3D view unavailable', e); world = flatWorld(); document.body.dataset.flat = 'on'; }
  ui = createUI(app);
  world.on('pick', (id) => { if (ui.tour.active && !id) return; if (id) app.open(id, { fly: false }); else if (app.selected) app.close(); });
  world.on('hover', (hit) => ui.hover(hit));
  world.on('mode', (mode) => { if (app.view.mode !== mode) { app.view.mode = mode; ui.sync(['mode']); } });
  addEventListener('popstate', follow); addEventListener('hashchange', follow);
  await app.build();
  if (!first.id && !first.verse && !store.get('seen')) ui.toggleLeft('intro', { focus: false });
  ui.layout(); world.flyTo('overview', { duration: 0 });
  if (first.id || first.verse) follow();
  registerTools(app);
}
start();
