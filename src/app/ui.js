// Builds the chrome and keeps it in step with app state. One panel slot on the left, one entry slot on the
// right; on narrow screens both become a single sheet, so nothing can overlap.
import { h, icon, isSheet, mark, store } from './ui-dom.js';
import { createSearchBox, STRUCTURES } from './ui-search.js';
import { closeButton, componentPanel, versePanel } from './ui-panel.js';
import { createDock, createPad, introPanel, itemsPanel, legend, panelHead, placesPanel, stationNow, viewPanel } from './ui-controls.js';
import { createDialogs } from './ui-dialogs.js';
import { createTour } from './tour.js';
import { personOf, personPanel } from '../game/ui-game.js';

const TITLE = document.title;
const PANELS = { items: itemsPanel, view: viewPanel, places: placesPanel, intro: introPanel, work: (app) => app.game.workPanel((t) => panelHead(app, t)), found: (app) => app.game.foundPanel((t) => panelHead(app, t)) };

export function createUI(app) {
  const $ = (id) => document.getElementById(id), body = document.body;
  const [bar, left, float, detail, dock, tip, scene] = ['bar', 'left', 'float', 'detail', 'dock', 'tip', 'scene'].map($);
  const dialogs = createDialogs(), search = createSearchBox(app);
  let panel = null, entry = null, opener = null;

  // ---- header: the two names are the switch
  const names = Object.entries(STRUCTURES).map(([k, label]) => h('button', { type: 'button', 'data-s': k, onclick: () => app.switchTo(k) }, label));
  bar.append(h('h1.vh', 'Tabernacle and Temple'), h('div.switch', { role: 'group', 'aria-label': 'Building' }, names), search.root,
    h('div.links', h('button.quiet.play', { type: 'button', onclick: () => app.play() }, 'Play'), h('button.quiet', { type: 'button', onclick: dialogs.about }, 'About'), h('button.quiet', { type: 'button', onclick: dialogs.help }, 'Controls')));
  const docked = createDock(app, dock);
  const pad = createPad(app), hint = h('p.hint.cloth', h('span.for-mouse', 'Click the view, then walk with W A S D or the arrows. Drag to look. Esc to stop.'), h('span.for-touch', 'Pad to walk, drag to look.'));
  const key = legend(app), caption = h('p.caption.cloth');
  float.append(hint, pad, key, caption, app.city.bar.root);
  if (app.world.flat) float.append(h('p.hint.cloth.flat', 'The 3D view needs WebGL, which is not available here. Search and the entries still work.'));

  // ---- sheet handle: half height or tall
  for (const el of [left, detail]) {
    const grip = h('button.grip', { type: 'button', 'aria-label': 'Make the panel taller or shorter', 'aria-expanded': 'false' }, h('i'));
    let y0 = null, moved = false;
    const size = (tall) => { el.classList.toggle('tall', tall); grip.setAttribute('aria-expanded', String(tall)); ui.layout(); };
    grip.addEventListener('pointerdown', (e) => { y0 = e.clientY; moved = false; grip.setPointerCapture(e.pointerId); });
    grip.addEventListener('pointermove', (e) => { if (y0 === null || Math.abs(e.clientY - y0) < 24) return; const up = e.clientY < y0; y0 = null; moved = true; if (!up && !el.classList.contains('tall')) return el === left ? ui.toggleLeft(null) : app.close(); size(up); });
    grip.addEventListener('click', () => { if (moved) return (moved = false); size(!el.classList.contains('tall')); });
    el.append(grip, h('div.scroll'));
  }
  const fill = (el, node) => { const s = el.querySelector('.scroll'); s.replaceChildren(node); s.scrollTop = 0; };

  const ui = {
    /** Tells the camera which part of the window is free. */
    layout() {
      const W = innerWidth, H = innerHeight, r = (el) => (el.hidden || !el.offsetParent && getComputedStyle(el).display === 'none' ? null : el.getBoundingClientRect());
      const L = r(left), D = r(detail), T = r($('game')) ?? r($('tour')), K = r(dock), side = T && !isSheet() && T.right / W < (H - T.top) / H, far = L && L.left > W / 2, low = [K, side ? null : T, ...(isSheet() ? [L, D] : [])].filter((x) => x?.height).map((x) => H - x.top);
      app.world.setInsets?.({ top: bar.getBoundingClientRect().bottom, bottom: Math.max(0, ...low), left: side ? T.right : !isSheet() && L && !far ? L.right : 0, right: isSheet() ? 0 : D ? W - D.left : far ? W - L.left : 0 }); // in the game the list of work opens on the right
    },
    sync(changed) {
      for (const b of names) b.setAttribute('aria-pressed', String(b.dataset.s === app.structure));
      docked.sync(); app.city.bar.sync(); panel?.sync(); app.game?.paintBar();
      body.dataset.time = app.timeShown(); body.dataset.mode = app.view.mode; body.toggleAttribute('data-evidence', app.view.evidence);
      if (app.view.mode === 'photo') { const s = stationNow(app); caption.replaceChildren(s ? h('b', `${s.name}. `) : '', 'Path-traced render of the reconstruction, not a photograph.'); }
      else if (app.left === 'places') ui.toggleLeft(null, { focus: false });
      if (changed?.includes('mode') && app.view.mode === 'walk') {
        if (isSheet()) ui.closeAll();
        if (!document.activeElement?.matches(':focus-visible')) scene.focus({ preventScroll: true });
      }
      if (changed?.some((k) => ['cubit', 'boards', 'porch'].includes(k)) && entry && !detail.hidden) { const s = detail.querySelector('.scroll'), y = s.scrollTop; ui.showComponent(entry, {}); s.scrollTop = y; }
    },
    refresh() { if (app.left) ui.toggleLeft(app.left, { force: true, focus: false }); ui.sync(); },
    toggleLeft(name, { focus = true, force = false } = {}) {
      if (app.left === 'intro') store.set('seen', '1');
      if (name === app.left && !force) name = null;
      const was = app.left; app.left = name; left.hidden = !name; body.toggleAttribute('data-left', !!name); left.classList.remove('tall');
      if (name) {
        if ((isSheet() || app.game?.active) && !detail.hidden) app.close();
        panel = PANELS[name](app); fill(left, panel.root);
        left.setAttribute('aria-label', panel.root.querySelector('h2').textContent);
        if (focus) panel.root.querySelector('h2').focus({ preventScroll: true });
      } else { panel = null; if (was && was !== 'intro' && focus) [...dock.querySelectorAll('.tab')].at({ items: 0, places: 2 }[was] ?? -1).focus({ preventScroll: true }); }
      ui.sync(); ui.layout();
    },
    present(made, focus) {
      if ((isSheet() || innerWidth < 1200 || app.game?.active) && app.left) ui.toggleLeft(null, { focus: false }); else if (app.left === 'intro') ui.toggleLeft(null, { focus: false });
      if (detail.hidden) { detail.classList.remove('tall'); opener = document.activeElement; }
      detail.hidden = false; body.dataset.detail = 'on'; fill(detail, made.root);
      detail.setAttribute('aria-label', made.heading.textContent); document.title = `${made.heading.textContent}, ${TITLE}`;
      ui.sync(); ui.layout();
      if (focus) made.heading.focus({ preventScroll: true });
      made.after?.();
      app.say(`${made.heading.textContent} opened`);
    },
    showComponent(c, { focus, verse }) { entry = c; ui.present(componentPanel(app, c, { verse }), focus); },
    showPerson(id, { focus } = {}) { entry = null; ui.present(personPanel(app, id, closeButton(app)), focus); },
    showVerse(ref, ids, { focus }) { entry = null; ui.present(versePanel(app, ref, ids), focus); },
    closeDetail() {
      if (detail.hidden) return;
      const had = detail.contains(document.activeElement);
      detail.hidden = true; entry = null; document.title = TITLE; delete body.dataset.detail; ui.sync(); ui.layout();
      if (had) (opener?.isConnected && opener !== body ? opener : scene).focus({ preventScroll: true });
    },
    closeAll() { if (app.left) ui.toggleLeft(null, { focus: false }); if (!detail.hidden) app.close(); },
    hover(hit) {
      const who = personOf(hit?.id), hide = !who && app.game?.playing && app.game.game.state.phase === 'job', c = !hide && hit?.id && app.byId.get(hit.id), go = !hide && hit?.station; tip.hidden = !c && !go && !who; if (tip.hidden) return; // a name would give a job away
      tip.replaceChildren(...(who ? [who.name] : go ? [`Go to ${go.name.replace(/^\w/, (x) => x.toLowerCase())}`] : [mark(c.evidence), h('span', c.name)]));
      tip.style.transform = `translate(${Math.min(hit.x + 14, innerWidth - tip.offsetWidth - 8)}px, ${Math.min(hit.y + 16, innerHeight - tip.offsetHeight - 8)}px)`;
    },
  };
  ui.tour = createTour(app, $('tour'));

  addEventListener('keydown', (e) => {
    if (dialogs.open || e.ctrlKey || e.metaKey || e.altKey) return;
    const typing = e.target.closest?.('input:not([type=radio],[type=checkbox],[type=range]), textarea');
    if (app.game.key(e)) return;
    if (e.key === '/' && !typing && !app.game.active) { e.preventDefault(); search.focus(); }
    else if (e.key === '?' && !typing) { e.preventDefault(); dialogs.help(); }
    else if (e.key === 'Escape' && !typing) {
      if (!detail.hidden) app.close(); else if (app.left) ui.toggleLeft(null); else if (ui.tour.active) ui.tour.stop(); else if (app.view.mode === 'walk') app.setView({ mode: app.hasPhotos() ? 'photo' : 'orbit' });
    }
  });
  addEventListener('resize', () => ui.layout());
  ui.sync();
  return ui;
}
