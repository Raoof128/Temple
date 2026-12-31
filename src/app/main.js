// Wires the 3D world, the registry and the interface together. Holds the only copy of view state.
import './style.css';
import scripture from '../../data/scripture.json';
import { best } from '../../studio/stations.json';
import { components, byId, sources } from '../data/index.js';
import { createSearch } from '../core/search.js';
import { createWorld } from './world.js';
import { createUI } from './ui.js';
import { STRUCTURES } from './ui-search.js';
import { reducedMotion, store } from './ui-dom.js';
import { createCityVisit } from './arrive.js';
import { registerTools } from './webmcp.js';
import { createGameUI, personOf } from '../game/ui-game.js';

const SETTERS = { mode: 'setMode', peel: 'setPeel', section: 'setSection', time: 'setTime', cubit: 'setCubit', evidence: 'setEvidence', dimensions: 'setDimensions', camp: 'setCamp', people: 'setPeople' };
// Peeling this far hides the item, so opening it puts its layer back.
const HIDDEN_AT = { 'tab.tachash': 1, 'tab.ram': 2, 'tab.goat': 3, 'tab.linen': 4, 'tab.boards': 5, 'tab.sockets': 5, 'tab.bars': 5, 'tmp.roof': 1, 'tmp.upper': 2, 'tmp.chambers': 3, 'tmp.walls': 4, 'tmp.windows': 4, 'tmp.porch': 4, 'tmp.hekhal': 5, 'tmp.debir': 5, 'tmp.doorsDebir': 5, 'tmp.doorsHekhal': 5, 'tmp.veil': 5, 'tmp.chains': 5 };

/** Stands in when WebGL is missing: search, entries and scripture still work. */
const flatWorld = () => new Proxy({ state: {}, flat: true, stations: [], photoTimes: () => [], hasPhotos: () => false }, { get: (t, k) => t[k] ?? (k === 'then' ? undefined : k === 'load' ? async () => {} : k === 'exportGLB' ? async () => { throw new Error('no 3D'); } : () => () => {}) });

// These only mean something on the live model, so using one leaves the rendered viewpoints.
const MODEL_ONLY = ['peel', 'section', 'evidence', 'camp', 'boards', 'porch'];

const $ = (id) => document.getElementById(id);
let world, ui, loads = 0, statusTimer, wantPhoto = true;

const app = {
  components, byId, sources, scripture, search: createSearch(components, scripture),
  structure: 'tabernacle', selected: null, verse: null, left: null,
  // mode is 'photo' (path-traced viewpoints), 'orbit' or 'walk'
  view: { mode: 'orbit', peel: 0, section: false, time: 'day', cubit: store.get('cubit') === 'royal' ? 'royal' : 'common', evidence: false, dimensions: true, camp: true, boards: 'plank', porch: 'house', people: true },
  get world() { return world; },
  motion: () => !reducedMotion(),
  dur: (ms) => (reducedMotion() ? 0 : ms),
  say(text) { clearTimeout(statusTimer); $('status').textContent = ''; statusTimer = setTimeout(() => ($('status').textContent = text), 60); },
  layout: () => ui.layout(),
  hasPhotos: () => !!world.hasPhotos?.(app.structure),
  /** The light actually on screen: a viewpoint may not be rendered for every time of day. */
  timeShown() { const t = app.view.mode === 'photo' ? world.photoTimes?.() ?? [] : []; return !t.length || t.includes(app.view.time) ? app.view.time : t[0]; },
  preferPhoto() { wantPhoto = true; },
  preferModel() { wantPhoto = false; },
  enterCity: (o) => app.city.enter(o),
  enterCamp: (o) => app.city.enter({ ...o, to: 'camp' }),
  /** The rendered viewpoint that shows an item, if this build has it. */
  photoFor(id) { const s = world.stations ?? []; return id === 'overview' ? s.find((t) => t.place === 'outside' && !t.removed) : s.find((t) => t.id === best[id]); },
  /** Travels to an item: through the renders where one shows it, otherwise in the 3D model. */
  async fly(id, ms = 1600) {
    const spot = wantPhoto && app.photoFor(id);
    if (spot && app.view.mode !== 'photo') return app.enterPhoto(spot, id);
    if (!spot && app.view.mode !== 'orbit') await app.setView({ mode: 'orbit' }, { auto: true });
    return world.flyTo(id, { duration: app.dur(ms) });
  },
  goStation: (id) => world.goStation(id, { duration: app.dur(1500) }).catch(() => app.say('That viewpoint could not be loaded')),
  /** Steps into a rendered viewpoint (the nearest unless one is given), then turns to an item. */
  async enterPhoto(spot, look = app.selected) {
    wantPhoto = true; app.view.mode = 'photo'; ui.sync(['mode']);
    const from = world.camera.position, far = (s) => Math.hypot(...s.position.map((v, i) => v - from[i]));
    const near = spot ?? (look && app.photoFor(look)) ?? [...world.stations].sort((a, b) => far(a) - far(b))[0];
    try {
      if (!near || !(await world.goStation(near.id, { duration: 0 }))) return;
      if (look && wantPhoto) world.flyTo(look, { duration: app.dur(1600) });
    } catch (e) { console.warn('viewpoint', e); if (world.state.mode !== 'photo') { app.setView({ mode: 'orbit' }); app.say('The rendered viewpoints could not be loaded. Showing the 3D model.'); } }
  },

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
  async setView(patch, { auto = false } = {}) {
    if (!auto && app.view.mode === 'photo' && !patch.mode && MODEL_ONLY.some((k) => k in patch && patch[k] !== app.view[k])) { patch = { ...patch, mode: 'orbit' }; app.say('Switched to the 3D model'); }
    if (patch.mode === 'photo') { const { mode, ...rest } = patch; await app.setView(rest, { auto: true }); return app.view.mode === 'photo' || !app.hasPhotos() ? undefined : app.enterPhoto(); }
    if (patch.mode && !auto) wantPhoto = false;
    const changed = Object.keys(patch).filter((k) => k in app.view && app.view[k] !== patch[k]);
    for (const k of changed) app.view[k] = patch[k];
    if (changed.includes('cubit')) store.set('cubit', app.view.cubit);
    for (const k of changed) if (SETTERS[k]) world[SETTERS[k]](app.view[k]);
    ui.sync(changed);
    if ((changed.includes('boards') && app.structure === 'tabernacle') || (changed.includes('porch') && app.structure === 'temple')) await app.build();
  },
  async switchTo(structure, { fly = true, push = true, playing = false } = {}) {
    if (structure === app.structure && world.state.structure) return;
    if (!playing) app.game.leave({ quiet: true });
    ui.tour.stop({ fly: false });
    app.structure = structure; app.selected = app.verse = null; app.view.peel = 0; app.view.mode = 'orbit'; world.setMode('orbit');
    ui.closeDetail(); ui.refresh();
    if (push) route(true);
    if (await app.build() && fly) { ui.layout(); world.flyTo('overview', { duration: 0 }); if (wantPhoto && app.hasPhotos()) await app.enterPhoto(); }
    app.say(`Showing the ${STRUCTURES[structure].toLowerCase()}`);
  },
  uncover(id) {
    if (HIDDEN_AT[id] <= app.view.peel) app.setView({ peel: HIDDEN_AT[id] - 1 }, { auto: true });
    if (id === 'tab.camp' || id === 'tab.standards') app.setView({ camp: true }, { auto: true });
  },
  async open(id, { fly = true, focus = false, push = true, verse } = {}) {
    if (personOf(id)) return ui.showPerson(id, { focus });
    const c = byId.get(id);
    if (!c) return app.say('There is no entry for this part yet');
    if (app.game.active) { fly = push = false; if (c.structure !== app.structure) return app.say(`${c.name} is in the other building. Leave the game to see it.`); }
    if (c.structure !== app.structure) await app.switchTo(c.structure, { fly: false, push: false });
    app.uncover(id);
    app.selected = id; app.verse = null;
    ui.showComponent(c, { focus, verse });
    world.select(id);
    if (fly) app.fly(id);
    if (push) route(true);
  },
  /** stay: read the verse without moving the camera or changing building, as the game does. */
  async openVerse(ref, { focus = false, push = true, stay = false } = {}) {
    const ids = components.filter((c) => c.refs.some((r) => { const m = /^(\w+ \d+):(\d+)(?:-(\d+))?$/.exec(r), [ch, v] = ref.split(':'); return m?.[1] === ch && +v >= +m[2] && +v <= +(m[3] ?? m[2]); })).map((c) => c.id);
    if (stay) return ui.showVerse(ref, ids, { focus });
    const first = ids.find((i) => byId.get(i).structure === app.structure) ?? ids[0];
    if (first && byId.get(first).structure !== app.structure) await app.switchTo(byId.get(first).structure, { fly: false, push: false });
    app.selected = first ?? null; app.verse = ref;
    if (first) app.uncover(first);
    ui.showVerse(ref, ids, { focus });
    world.select(first ?? null);
    if (first) app.fly(first);
    if (push) route(true);
  },
  closeDetail() { app.selected = app.verse = null; ui.closeDetail(); route(false); },
  close() { app.closeDetail(); world.select(null); },
  toggleLeft: (panel) => ui.toggleLeft(panel),
  stopTour: () => ui.tour.stop({ fly: false }),
  closeAll: () => ui.closeAll(),
  syncAll: () => ui.sync(),
  play() { app.game.open(); },
  route: (push) => route(push),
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
  if (location.hash === hash || app.game?.playing) return;
  try { history[push ? 'pushState' : 'replaceState'](null, '', hash); } catch { /* sandboxed frame */ }
}
function parse() {
  const [s, rest = ''] = decodeURIComponent(location.hash.slice(1)).split('/'), v = /^(\w+)\.(\d+)\.(\d+)$/.exec(rest);
  return { structure: STRUCTURES[s] ? s : byId.get(rest)?.structure, id: byId.has(rest) ? rest : null, verse: v && scripture[v[1]]?.[v[2]]?.[v[3]] ? `${v[1]} ${v[2]}:${v[3]}` : null };
}
async function follow() {
  const r = parse();
  if (location.hash === '#temple/city') return app.enterCity();
  if (location.hash === '#tabernacle/camp') return app.enterCamp();
  if (r.id) return app.open(r.id, { push: false });
  if (r.verse) return app.openVerse(r.verse, { push: false });
  if (r.structure && r.structure !== app.structure) return app.switchTo(r.structure, { push: false });
  if (app.selected || app.verse) { app.selected = app.verse = null; ui.closeDetail(); world.select(null); }
}

async function start() {
  const first = parse();
  app.structure = first.structure ?? 'tabernacle';
  try { world = await createWorld($('scene'), { components }); } catch (e) { console.warn('3D view unavailable', e); world = flatWorld(); document.body.dataset.flat = 'on'; }
  if (window.__temple) window.__temple.world = world; // for the browser checks
  app.city = createCityVisit(app); ui = createUI(app);
  app.game = createGameUI(app, $('game'));
  world.on('pick', (id) => { if (app.game.pick(id)) return; if (ui.tour.active && !id) return; if (id) app.open(id, { fly: false }); else if (app.selected) app.close(); });
  world.on('hover', (hit) => ui.hover(hit));
  world.on('station', () => { app.game.moved(); ui.sync(['station']); });
  world.on('mode', (mode) => {
    if (mode === 'photo' && !wantPhoto) return world.setMode('orbit'); // the person moved on while it loaded
    if (app.view.mode !== mode) { app.view.mode = mode; ui.sync(['mode']); }
  });
  addEventListener('popstate', follow); addEventListener('hashchange', follow);
  await app.build();
  if (!first.id && !first.verse && !store.get('seen')) ui.toggleLeft('intro', { focus: false });
  ui.layout(); world.flyTo('overview', { duration: 0 });
  registerTools(app);
  if (location.hash === '#temple/city') await app.enterCity(); else if (location.hash === '#tabernacle/camp') await app.enterCamp(); else if (first.id || first.verse) await follow(); else if (app.hasPhotos()) await app.enterPhoto();
}
start();
