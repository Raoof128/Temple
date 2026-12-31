// View controls: the dock along the bottom and the fuller view panel. Both read from app.view and repaint in sync().
import { CUBITS, EVIDENCE, GROUPS } from '../core/schema.js';
import { BOARD_VARIANTS } from '../model/tabernacle.js';
import { PORCH_VARIANTS } from '../model/temple.js';
import { h, icon, mark } from './ui-dom.js';
import { itemRow } from './ui-panel.js';
import { STRUCTURES } from './ui-search.js';

// Each step takes off the outermost layer still in place. Swatch colours follow the materials themselves.
export const PEEL = {
  tabernacle: { steps: ['Fully covered', 'Outer skins off', 'Ram skins off', 'Goat hair off', 'Linen off', 'Gold boards off'], swatches: ['tachash', 'ram', 'goat', 'linen', 'gold'] },
  temple: { steps: ['Complete', 'Roofs off', 'Ceilings and upper room off', 'Side chambers off', 'Stone walls off', 'Gold panelling and doors off'], swatches: ['cedar', 'cypress', 'chamber', 'stone', 'gold'] },
};
export const MODES = { photo: 'Photoreal', orbit: 'Model', walk: 'Walk' };
export const TIMES = { day: 'Day', dusk: 'Dusk', night: 'Night' };
let uid = 0;

function peelControl(app) {
  const id = `peel-${++uid}`, out = h('output', { for: id }), cloth = h('span.swatches', { 'aria-hidden': 'true' });
  const input = h('input', { id, type: 'range', min: 0, max: 5, step: 1, oninput: () => app.setView({ peel: +input.value }) });
  const root = h('div.peel', h('div.peel-head', h('label', { for: id }, 'Peel back'), out), h('div.peel-track', cloth, input));
  let shown;
  return { root, sync() {
    const { steps, swatches } = PEEL[app.structure], n = app.view.peel;
    if (shown !== app.structure) { shown = app.structure; cloth.replaceChildren(...swatches.map((s) => h(`i.sw-${s}`))); }
    input.value = n; input.setAttribute('aria-valuetext', steps[n]); out.textContent = steps[n];
    [...cloth.children].forEach((c, i) => c.classList.toggle('off', i < n));
  } };
}
function radios(app, key, legend, options, { list = false, hideLegend = false } = {}) {
  const name = `${key}-${++uid}`;
  const inputs = Object.entries(options).map(([value, label]) => { const el = h('input', { type: 'radio', name, value, onchange: () => app.setView({ [key]: value }) }); return { el, value, row: h('label', el, h('span', label)) }; });
  return { root: h(`fieldset.${list ? 'choices' : 'seg'}`, h(hideLegend ? 'legend.vh' : 'legend', legend), h('div', inputs.map((i) => i.row))), inputs, sync: () => inputs.forEach((i) => (i.el.checked = app.view[key] === i.value)) };
}
function toggle(app, key, label, hint) {
  const el = h('input', { type: 'checkbox', onchange: () => app.setView({ [key]: el.checked }) });
  return { root: h('label.toggle', el, h('span', label, hint && h('span.fine', hint))), sync: () => (el.checked = !!app.view[key]) };
}

export function createDock(app, dock) {
  const mode = radios(app, 'mode', 'Move by', MODES, { hideLegend: true });
  const peel = peelControl(app);
  const tab = (panel, label, ic) => h('button.tab', { type: 'button', 'aria-expanded': 'false', 'aria-controls': 'left', onclick: () => app.toggleLeft(panel) }, icon(ic), h('span', label));
  const items = tab('items', 'All items', 'list'), view = tab('view', 'View', 'view');
  const tour = h('button.tab', { type: 'button', onclick: () => app.startTour() }, icon('walk'), h('span', 'Guided walk'));
  const city = h('button.tab.to-city', { type: 'button', onclick: () => (app.structure === 'temple' ? app.enterCity() : app.enterCamp()) }, icon('eye'), h('span', 'Into the city'));
  const place = h('span.fine'), places = tab('places', 'Viewpoints', 'eye'); places.lastChild.append(place);
  dock.append(h('div.dock-mode', mode.root), items, tour, city, places, h('div.dock-peel', peel.root), view);
  return { sync() {
    mode.sync(); peel.sync(); mode.inputs[0].row.hidden = !app.hasPhotos(); city.lastChild.textContent = app.structure === 'temple' ? 'Into the city' : 'Into the camp'; city.hidden = !!app.world.flat || app.city.inside || !!app.game?.active;
    const photo = app.view.mode === 'photo'; places.hidden = !photo; dock.querySelector('.dock-peel').hidden = photo;
    place.textContent = photo ? stationNow(app)?.name ?? '' : ''; places.setAttribute('aria-expanded', String(app.left === 'places'));
    items.setAttribute('aria-expanded', String(app.left === 'items')); view.setAttribute('aria-expanded', String(app.left === 'view')); } };
}

export const stationNow = (app) => app.world.stations?.find((s) => s.id === app.world.state.station);
export const panelHead = (app, title) => h('header', h('button.quiet.close', { type: 'button', 'aria-label': 'Close', onclick: () => app.toggleLeft(null) }, icon('close')), h('h2', { tabIndex: -1 }, title));

export function viewPanel(app) {
  const tab = app.structure === 'tabernacle';
  const strip = (o) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v.label]));
  const time = radios(app, 'time', 'Time of day', TIMES), model = h('p.fine', 'These belong to the 3D model. Using one leaves the photoreal view.');
  const parts = [
    time,
    radios(app, 'cubit', 'Length of the cubit', strip(CUBITS), { list: true }),
    toggle(app, 'dimensions', 'Dimension lines on the selected item'),
    { root: model, sync: () => (model.hidden = app.view.mode !== 'photo') },
    peelControl(app),
    toggle(app, 'section', 'Cut away the south side'),
    toggle(app, 'evidence', 'Colour by evidence', 'Shows what a verse states and what is inferred or guessed'),
    toggle(app, 'people', 'People of the story'),
    tab && toggle(app, 'camp', 'Camp of Israel'),
    tab ? radios(app, 'boards', 'How thick were the boards?', strip(BOARD_VARIANTS), { list: true }) : radios(app, 'porch', 'How high was the porch?', strip(PORCH_VARIANTS), { list: true }),
  ].filter(Boolean);
  return { root: h('div.view-panel', panelHead(app, 'View'), parts.map((p) => p.root), h('button.link', { type: 'button', onclick: () => app.fly('overview') }, 'Return to the overview')), sync() {
    parts.forEach((p) => p.sync());
    const shown = app.view.mode === 'photo' ? app.world.photoTimes?.() ?? [] : null, now = app.timeShown();
    for (const i of time.inputs) { i.el.checked = i.value === now; i.el.disabled = !!shown && !shown.includes(i.value); i.row.title = i.el.disabled ? 'Not rendered from this viewpoint' : ''; }
  } };
}

/** Every rendered standing point, as a list, so none of them depends on finding a ring on the ground. */
export function placesPanel(app) {
  const rows = [], row = (s) => { const here = h('span.fine'), b = h('button.item', { type: 'button', onclick: () => app.goStation(s.id) }, h('span', s.name), here); rows.push({ s, b, here }); return h('li', b); };
  const all = app.world.stations ?? [], group = (place, title) => { const g = all.filter((s) => (s.place === 'inside') === (place === 'inside')); return g.length ? h('section', h('h3', title), h('ul.items', g.map(row))) : null; };
  return { root: h('div.items-panel', panelHead(app, 'Viewpoints'), h('p.fine', 'Or choose a ring on the ground in the picture.'), group('outside', 'Outside'), group('inside', 'Inside')),
    sync: () => rows.forEach(({ s, b, here }) => { const on = s.id === app.world.state.station; if (on) b.setAttribute('aria-current', 'location'); else b.removeAttribute('aria-current'); here.textContent = on ? 'You are here' : ''; }) };
}

export function itemsPanel(app) {
  const mine = app.components.filter((c) => c.structure === app.structure);
  return { root: h('div.items-panel', panelHead(app, `In the ${STRUCTURES[app.structure].toLowerCase()}`),
    GROUPS.map((g) => { const cs = mine.filter((c) => c.group === g); return cs.length ? h('section', h('h3', g), h('ul.items', cs.map((c) => itemRow(app, c)))) : null; }),
    h('p.key', Object.entries(EVIDENCE).map(([k]) => mark(k, { label: true })))),
  sync() { document.querySelectorAll('.items-panel .item').forEach((b) => (b.dataset.id === app.selected ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'))); } };
}

export function introPanel(app) {
  return { root: h('div.intro-panel', panelHead(app, 'Built from the text'),
    h('p', 'Search any part of the Tabernacle or Solomon’s Temple, or walk in from the eastern gate. Every measurement cites its verse and says how sure it is.'),
    h('p', 'Or put on an apron. In the story you are the newest apprentice, first at the tent and then at the temple, and the people who built them have work for you.'),
    h('ul.key-list', Object.entries(EVIDENCE).map(([k, e]) => h('li', mark(k, { label: true }), h('span.fine', e.hint)))),
    h('div.actions', h('button.primary', { type: 'button', onclick: () => app.play() }, 'Play the story'), h('button', { type: 'button', onclick: () => app.toggleLeft(null) }, 'Explore'), h('button', { type: 'button', onclick: () => app.startTour() }, 'Guided walk'), !app.world.flat && h('button', { type: 'button', onclick: () => app.enterCity() }, 'Travel to the city'), !app.world.flat && h('button', { type: 'button', onclick: () => app.enterCamp() }, 'Travel to the camp'))), sync() {} };
}

/** Legend for the evidence tint: same hue and same pattern as the model. */
export function legend(app) {
  return h('div.legend.cloth', { role: 'note', 'aria-label': 'Evidence colours' }, Object.keys(EVIDENCE).map((k) => { const s = h(`i.tint-${k}`); s.style.backgroundColor = app.world.evidenceColors?.[k] ?? ''; return h('span', s, mark(k, { label: true })); }));
}

/** Thumb pad for walking on touch screens. */
export function createPad(app) {
  const knob = h('i'), pad = h('div.pad', { 'aria-hidden': 'true' }, knob);
  let id = null;
  const move = (e) => {
    const r = pad.getBoundingClientRect(), R = r.width / 2;
    let x = (e.clientX - r.left - R) / (R * 0.72), y = (e.clientY - r.top - R) / (R * 0.72);
    const d = Math.hypot(x, y); if (d > 1) { x /= d; y /= d; }
    knob.style.transform = `translate(${x * R * 0.55}px, ${y * R * 0.55}px)`;
    app.world.setMove(x, -y);
  };
  const end = (e) => { if (e.pointerId !== id) return; id = null; knob.style.transform = ''; app.world.setMove(0, 0); };
  pad.addEventListener('pointerdown', (e) => { e.preventDefault(); id = e.pointerId; pad.setPointerCapture(id); move(e); });
  pad.addEventListener('pointermove', (e) => { if (e.pointerId === id) move(e); });
  pad.addEventListener('pointerup', end); pad.addEventListener('pointercancel', end);
  return pad;
}
