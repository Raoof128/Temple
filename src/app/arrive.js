// The way into the city: the years run back, then the street is there. Also the small bar that stays while the visitor is in the streets.
import { h } from './ui-dom.js';
import { createSound } from '../game/sound.js';
import { TIMES } from './ui-controls.js';

const THEN = -950; // Solomon's reign is usually put in the middle of the tenth century BC; the text gives no year of ours
const yearText = (y) => (y > 0 ? String(Math.round(y)) : `${Math.max(1, Math.round(-y))} BC`);

export function createCityVisit(app) {
  const year = h('p.arrive-year', { 'aria-hidden': 'true' }), verse = h('blockquote'), skip = h('button.quiet', { type: 'button', onclick: () => (done = true) }, 'Skip');
  const page = h('div.arrive', { role: 'dialog', 'aria-label': 'Travelling to Jerusalem in the days of Solomon', hidden: true }, h('div', year, h('p.arrive-place', 'Jerusalem, in the days of Solomon'), verse, h('p.fine', 'A reconstruction. The text gives no plan of the city: its streets, houses and people are invented, and the year is approximate.'), skip));
  document.body.append(page);
  const sound = createSound(false); let done = false, busy = false, inside = false;

  const soundBtn = h('button.quiet', { type: 'button', 'aria-pressed': 'false', onclick: () => { sound.set(!sound.on); sound.street(sound.on); bar.sync(); } }, 'Sound off');
  const times = h('div.seg', { role: 'group', 'aria-label': 'Time of day' }, h('div', Object.entries(TIMES).map(([k, label]) => h('button', { type: 'button', 'data-time': k, onclick: () => app.setView({ time: k }) }, label))));
  const bar = { root: h('div.streetbar.cloth', { role: 'group', 'aria-label': 'In the city', hidden: true }, times, soundBtn, h('button.quiet', { type: 'button', onclick: () => leave() }, 'Back to the Temple')),
    sync() { for (const b of times.querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.time === app.view.time)); soundBtn.textContent = sound.on ? 'Sound on' : 'Sound off'; soundBtn.setAttribute('aria-pressed', String(sound.on)); const on = inside && app.view.mode === 'walk' && app.structure === 'temple'; if (inside && !on) { inside = false; sound.set(false); sound.street(false); delete document.body.dataset.city; } bar.root.hidden = !on; } };
  function leave() { inside = false; sound.set(false); sound.street(false); delete document.body.dataset.city; app.preferPhoto(); app.hasPhotos() ? app.enterPhoto() : app.setView({ mode: 'orbit' }); bar.sync(); }

  async function enter({ quick = false } = {}) {
    if (busy || app.world.flat) return app.world.flat ? app.say('The city needs the 3D view, which is not available here') : undefined; busy = true; done = false; const back = document.activeElement;
    const v = app.scripture['1KI'][8][2]; verse.replaceChildren(h('p', `“${v}”`), h('footer.fine', '1 Kings 8:2, World English Bible')); const now = new Date().getFullYear(), still = !app.motion() || quick; year.textContent = still ? `about ${-THEN} BC` : String(now);
    page.hidden = false; requestAnimationFrame(() => page.classList.add('on')); skip.focus({ preventScroll: true }); app.say('Travelling to Jerusalem in the days of Solomon');
    const run = new Promise((r) => { const t0 = performance.now(), long = still ? 1800 : 5200; const f = (t) => { const k = Math.min(1, (t - t0) / long), e = k < 0.5 ? 4 * k ** 3 : 1 - (2 - 2 * k) ** 3 / 2; if (!still) year.textContent = k < 1 ? yearText(now + (THEN - now) * e) : `about ${-THEN} BC`; if (k < 1 && !done) requestAnimationFrame(f); else { year.textContent = `about ${-THEN} BC`; setTimeout(r, done ? 0 : 700); } }; requestAnimationFrame(f); });
    try {
      app.stopTour(); app.closeAll(); if (app.structure !== 'temple') await app.switchTo('temple', { fly: false }); app.preferModel();
      const [, there] = await Promise.all([run, app.world.visitCity({ along: 214, look: 'temple' })]);
      if (there) { inside = true; document.body.dataset.city = ''; bar.sync(); app.layout(); app.say('You are in the street. Walk with W A S D or the arrows, or the pad on a touch screen.'); } else app.say('The city could not be loaded');
    } catch (e) { console.warn('city', e); app.say('The city could not be loaded'); }
    page.classList.remove('on'); setTimeout(() => (page.hidden = true), app.dur(1100)); busy = false; bar.sync(); (inside ? document.getElementById('scene') : back)?.focus?.({ preventScroll: true });
  }
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && !page.hidden) { done = true; e.stopPropagation(); } }, true);
  return { enter, bar, get inside() { return inside; } };
}
