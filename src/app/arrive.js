// The way into the city or the camp: the years run back, then the street is there. Also the small bar that stays while the visitor walks in it.
import { h } from './ui-dom.js';
import { createSound } from '../game/sound.js';
import { TIMES } from './ui-controls.js';

const PLACES = { // the text gives no year of ours for either
  city: { structure: 'temple', then: -950, year: 'about 950 BC', verse: ['1KI', 8, 2, '1 Kings 8:2'], title: 'Jerusalem, in the days of Solomon', travel: 'Travelling to Jerusalem in the days of Solomon', // Solomon's reign is usually put in the middle of the tenth century BC
    fine: 'A reconstruction. The text gives no plan of the city: its streets, houses and people are invented, and the year is approximate.', label: 'In the city', back: 'Back to the Temple', here: 'You are in the street.', visit: { along: 214, look: 'temple' } },
  camp: { structure: 'tabernacle', then: -1300, year: 'the second year', verse: ['NUM', 2, 34, 'Numbers 2:34'], title: 'The wilderness of Sinai, in the second year after Egypt', travel: 'Travelling to the camp in the wilderness of Sinai',
    fine: 'A reconstruction. Numbers says which tribe camped on which side. The number of tents is a sample, the paths and the people are invented, and proposals for the year run from the fifteenth to the thirteenth century BC.', label: 'In the camp', back: 'Back to the Tabernacle', here: 'You are in the camp.', visit: { along: 82, look: 'house', camp: true } },
};
const yearText = (y) => (y > 0 ? String(Math.round(y)) : `${Math.max(1, Math.round(-y))} BC`);

export function createCityVisit(app) {
  const year = h('p.arrive-year', { 'aria-hidden': 'true' }), verse = h('blockquote'), title = h('p.arrive-place'), fine = h('p.fine'), back = h('button.quiet', { type: 'button', onclick: () => leave() }), skip = h('button.quiet', { type: 'button', onclick: () => (done = true) }, 'Skip');
  const page = h('div.arrive', { role: 'dialog', 'aria-label': PLACES.city.travel, hidden: true }, h('div', year, title, verse, fine, skip));
  document.body.append(page);
  const sound = createSound(false); let done = false, busy = false, inside = null; // where the visitor is walking: city, camp or nowhere

  const soundBtn = h('button.quiet', { type: 'button', 'aria-pressed': 'false', onclick: () => { sound.set(!sound.on); sound.street(sound.on); bar.sync(); } }, 'Sound off');
  const times = h('div.seg', { role: 'group', 'aria-label': 'Time of day' }, h('div', Object.entries(TIMES).map(([k, label]) => h('button', { type: 'button', 'data-time': k, onclick: () => app.setView({ time: k }) }, label))));
  const bar = { root: h('div.streetbar.cloth', { role: 'group', 'aria-label': 'In the city', hidden: true }, times, soundBtn, back),
    sync() { for (const b of times.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.time === app.view.time)); soundBtn.textContent = sound.on ? 'Sound on' : 'Sound off'; soundBtn.setAttribute('aria-pressed', String(sound.on)); const on = inside && app.view.mode === 'walk' && app.structure === PLACES[inside].structure; if (inside && !on) { inside = null; sound.set(false); sound.street(false); delete document.body.dataset.city; } if (on) { back.textContent = PLACES[inside].back; bar.root.setAttribute('aria-label', PLACES[inside].label); } bar.root.hidden = !on; } };
  function leave() { inside = null; sound.set(false); sound.street(false); delete document.body.dataset.city; app.preferPhoto(); app.hasPhotos() ? app.enterPhoto() : app.setView({ mode: 'orbit' }); bar.sync(); }

  async function enter({ quick = false, to = 'city' } = {}) {
    if (busy || app.world.flat) return app.world.flat ? app.say(`The ${to} needs the 3D view, which is not available here`) : undefined; busy = true; done = false; const before = document.activeElement, P = PLACES[to];
    const [book, ch, v, ref] = P.verse; verse.replaceChildren(h('p', `“${app.scripture[book][ch][v]}”`), h('footer.fine', `${ref}, World English Bible`)); title.textContent = P.title; fine.textContent = P.fine; page.setAttribute('aria-label', P.travel); const now = new Date().getFullYear(), still = !app.motion() || quick; year.textContent = still ? P.year : String(now);
    page.hidden = false; requestAnimationFrame(() => page.classList.add('on')); skip.focus({ preventScroll: true }); app.say(P.travel);
    const run = new Promise((r) => { const t0 = performance.now(), long = still ? 1800 : 5200; const f = (t) => { const k = Math.min(1, (t - t0) / long), e = k < 0.5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2; if (!still) year.textContent = k < 1 ? yearText(now + (P.then - now) * e) : P.year; if (k < 1 && !done) requestAnimationFrame(f); else { year.textContent = P.year; setTimeout(r, done ? 0 : 700); } }; requestAnimationFrame(f); });
    try {
      app.stopTour(); app.closeAll(); if (app.structure !== P.structure) await app.switchTo(P.structure, { fly: false }); app.preferModel();
      const [, there] = await Promise.all([run, app.world.visitCity(P.visit)]);
      if (there) { inside = to; if (!app.view.camp && to === 'camp') app.setView({ camp: true }); document.body.dataset.city = ''; bar.sync(); app.layout(); app.say(`${P.here} Walk with W A S D or the arrows, or the pad on a touch screen.`); } else app.say(`The ${to} could not be loaded`);
    } catch (e) { console.warn(to, e); app.say(`The ${to} could not be loaded`); }
    page.classList.remove('on'); setTimeout(() => (page.hidden = true), app.dur(1100)); busy = false; bar.sync(); (inside ? document.getElementById('scene') : before)?.focus?.({ preventScroll: true });
  }
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && !page.hidden) { done = true; e.stopPropagation(); } }, true);
  return { enter, bar, get inside() { return !!inside; }, get place() { return inside; } };
}
