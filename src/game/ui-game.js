// Puts the game on screen: the conversation, the jobs, the list of work and the verses found. The rules live in
// engine.js and jobs.js; this file only shows them, moves the camera and remembers progress.
import './game.css';
import cast from './cast.json';
import stationList from '../../studio/stations.json';
import { chapters, facts } from './index.js';
import { createGame } from './engine.js';
import { dropped, enableDrag, views } from './ui-jobs.js';
import { KINDS } from './jobs.js';
import { createSound } from './sound.js';
import { h, isSheet, longRef, mark, shortRef, store } from '../app/ui-dom.js';
import { HEAD } from '../model/people.js';
import { STRUCTURES } from '../app/ui-search.js';
import { resolveRef } from '../core/schema.js';

export const NOTICE = 'The people speak lines written for this game. When someone quotes scripture, it is the exact text of the World English Bible, set apart and with its reference.';
const SHORT = { 'ppl.porter': 'the porter', 'ppl.ithamar': 'Ithamar', 'ppl.mirror': 'the woman at the basin', 'ppl.oholiab': 'Oholiab', 'ppl.bezalel': 'Bezalel', 'ppl.huram': 'Huram', 'ppl.trumpeter': 'the trumpeter', 'ppl.solomon': 'the king', 'ppl.lamps': 'the keeper of the lamps' };
const people = Object.fromEntries(Object.values(cast).filter(Array.isArray).flat().map((p) => [p.id, { ...p, short: SHORT[p.id] ?? p.name }]));
export const personOf = (id) => people[id] ?? null;
const SOUNDS = { order: 'tap', load: 'tap', room: 'cloth', tally: 'tap', wicks: 'cloth' };

export function createGameUI(app, root) {
  const body = document.body, bar = document.getElementById('bar'), scene = document.getElementById('scene');
  const load = () => { try { return JSON.parse(store.get('game')); } catch { return null; } };
  const game = createGame({ chapters, facts }, load()), sound = createSound(false);
  let on = false, menu = false, busy = false, spoken = null, answer = null, mem = {}, before = null, talkTimer = 0, face = null, rodFrame = 0, token = 0, travel = 0, staying = false, drawn = {}; // staying: a step has turned the camera to a place, so talk does not turn it back
  const save = () => store.set('game', JSON.stringify(game.save()));
  const stationsOf = () => stationList[app.structure];

  // ---- top bar while playing
  const title = h('span.game-title'), rank = h('span.fine', { role: 'status' });
  const soundBtn = h('button.quiet', { type: 'button', 'aria-pressed': 'false', onclick: () => { sound.set(!sound.on); paintBar(); } }, 'Sound off');
  const workBtn = h('button.quiet', { type: 'button', 'aria-controls': 'left', onclick: () => app.toggleLeft('work') }, 'Work'), foundBtn = h('button.quiet', { type: 'button', 'aria-controls': 'left', onclick: () => app.toggleLeft('found') }, 'Verses');
  bar.append(h('div.gamebar', h('div', title, rank), h('div.links', workBtn, foundBtn, soundBtn, h('button.quiet', { type: 'button', onclick: () => ui.leave() }, 'Leave'))));
  function paintBar() {
    title.textContent = menu ? 'The new apprentice' : game.chapter.title; rank.textContent = menu || game.state.phase === 'end' ? '' : game.rank();
    soundBtn.textContent = sound.on ? 'Sound on' : 'Sound off'; soundBtn.setAttribute('aria-pressed', String(sound.on));
    for (const [b, k] of [[workBtn, 'work'], [foundBtn, 'found']]) { b.hidden = menu; b.setAttribute('aria-expanded', String(app.left === k)); }
  }

  // ---- the panel: one selvedge, a speaking part that never jumps, and a working part under it
  const who = h('h2', { tabIndex: -1 }), about = h('span.fine'), line = h('div.line', { 'aria-live': 'polite' }), you = h('p.you'), part = h('div.part'), foot = h('div.actions.foot');
  const next = h('button.primary.next', { type: 'button', onclick: () => advance() }, 'Continue');
  root.append(h('div.selvedge', { 'aria-hidden': 'true' }), h('div.game-body', h('header.speaker', who, about), you, line, part, foot));
  line.addEventListener('click', (e) => { if (!e.target.closest('button') && game.now() && !game.now().you && !menu) advance(); });
  enableDrag(root, (d, t) => { const f = dropped[game.scene?.job.kind], m = f?.(d, t); if (m) move(m); });

  const verseButton = (ref) => h('button.ref', { type: 'button', 'aria-label': `Read ${longRef(ref)} in the reader`, onclick: () => app.openVerse(ref, { stay: true, focus: true }) }, longRef(ref));
  const smallVerse = (ref) => h('button.ref', { type: 'button', 'aria-label': `Read ${longRef(ref)} in the reader`, onclick: () => app.openVerse(ref.replace(/-\d+$/, ''), { stay: true, focus: true }) }, shortRef(ref));
  const words = (s) => { const t = resolveRef(app.scripture, s.quote)[0].text; if (!s.part) return t.replace(/^“(?!.*”)/, ''); return `${t.startsWith(s.part) ? '' : '… '}${s.part}${t.endsWith(s.part) ? '' : ' …'}`; };

  function speaker(id, note) {
    const p = people[id]; root.dataset.who = id?.slice(4) ?? ''; who.hidden = !p && !note; who.textContent = p?.name ?? note ?? '';
    about.replaceChildren(...(p ? [p.invented ? 'Invented, after ' : 'Named in ', shortRef(p.ref)] : [])); about.hidden = !p;
  }
  /** Puts one spoken or quoted step in the speaking part. */
  function show(step) {
    if (step.quote) { line.className = 'line quoted'; line.replaceChildren(h('blockquote', words(step)), h('p.cite', verseButton(step.quote), h('span.fine', 'World English Bible'))); }
    else { line.className = step.by ? 'line' : 'line told'; line.replaceChildren(h('p', step.say ?? step.note ?? '')); }
  }

  // ---- people and camera
  const pose = (id, how, ms) => { clearTimeout(talkTimer); app.world.setPose?.(id, how); if (how !== 'idle') talkTimer = setTimeout(() => app.world.setPose?.(id, 'idle'), ms); };
  const speakFor = (step) => { if (step.by && people[step.by]) pose(step.by, step.mood === 'react' ? 'react' : 'talk', 700 + (step.say ?? words(step)).length * 48); else clearTimeout(talkTimer); };
  /** To a person: in the renders when the person is in them, otherwise in the model. */
  async function look(id) {
    if (face === id || !people[id]) return; face = id; const p = people[id], mine = ++token; travel += 1;
    app.layout(); const spot = drawn[p.station]?.[id] && app.world.stations?.find((s) => s.id === p.station);
    try { if (spot && app.view.mode !== 'photo') await app.enterPhoto(spot, null); if (!spot && app.view.mode === 'photo') await app.setView({ mode: 'orbit' }, { auto: true }); if (mine === token) { if (app.view.mode === 'photo') { framed = seen(); await app.world.focusPerson(id, { duration: app.dur(1200) }); } else await frame(id, 1200); } } catch (e) { console.warn('person', e); }
    travel -= 1;
  }
  /** In the model we choose the distance, so that a short view above a tall sheet still holds the whole head. */
  const seen = () => (app.view.mode === 'photo' ? app.world.openHeight : (isSheet() ? root.getBoundingClientRect().top : innerHeight) - bar.getBoundingClientRect().bottom);
  let framed = 0, framing = 0;
  async function frame(id, ms) {
    const p = people[id], s = stationsOf().find((x) => x.id === p.station), f = [p.at[0], p.at[1] + HEAD - 0.32, p.at[2]], d = s.position.map((v, i) => v - f[i]), l = Math.hypot(...d);
    framed = seen(); const far = 3.4 * Math.min(1.9, Math.max(1, (0.44 * innerHeight) / framed)); return app.world.goTo({ position: f.map((v, i) => v + (d[i] / l) * far), target: f }, app.dur(ms));
  }
  function reframe() { clearTimeout(framing); const wide = game.state.phase === 'job' && game.scene.job.kind === 'sign'; if (people[face] && (isSheet() || app.view.mode === 'photo') && !wide && Math.abs(seen() - framed) > 40) { const id = face; framing = setTimeout(() => { if (!on || face !== id || travel) return; if (app.view.mode === 'photo') { framed = seen(); app.world.focusPerson(id, { duration: app.dur(500) }); } else frame(id, 500); }, 60); } }
  async function stand(id) { // to a standing point
    if (face === `at:${id}`) return; face = `at:${id}`; token += 1; travel += 1; const s = stationsOf().find((x) => x.id === id); app.layout();
    try {
      if (app.world.stations?.some((x) => x.id === id)) { if (app.view.mode === 'photo') await app.world.goStation(id, { duration: app.dur(1500) }); else await app.enterPhoto(app.world.stations.find((x) => x.id === id), null); }
      else { await app.setView({ mode: 'orbit' }, { auto: true }); await app.world.goTo({ position: s.position, target: s.look }, app.dur(1500)); }
    } catch (e) { console.warn('standing point', e); }
    travel -= 1;
  }
  /** Turns to the thing being guessed: from its standing point, so the rod and the thing are both in view. */
  async function regard(r) { await stand(r.at); if (!on || game.state.phase !== 'job') return; if (app.world.stations?.some((x) => x.id === r.at)) return r.look ? app.world.goStation(r.at, { look: r.look, duration: app.dur(900) }) : app.world.flyTo(r.of, { duration: app.dur(900) }); const s = stationsOf().find((x) => x.id === r.at), b = r.look ?? r.rod[0].map((v, i) => v + (i === 1 ? 2 : 0)); return app.world.goTo({ position: s.position, target: b }, app.dur(900)); }

  // the rod: one cubit, drawn at the place where it stands
  const rod = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); rod.id = 'rod'; rod.setAttribute('aria-hidden', 'true'); rod.innerHTML = '<path class="under"/><path class="over"/><text>One cubit</text>'; rod.style.display = 'none'; document.getElementById('app').before(rod);
  function drawRod(ends) {
    cancelAnimationFrame(rodFrame); rod.style.display = 'none'; if (!ends || !app.world.projectPoint) return;
    const tick = () => {
      const [a, b] = ends.map((p) => app.world.projectPoint(p)), ok = a?.visible && b?.visible; rod.style.display = ok ? '' : 'none';
      if (ok) { const d = Math.hypot(b.x - a.x, b.y - a.y) || 1, nx = ((b.y - a.y) / d) * 5, ny = ((a.x - b.x) / d) * 5, path = `M${a.x - nx} ${a.y - ny}l${2 * nx} ${2 * ny}M${a.x} ${a.y}L${b.x} ${b.y}M${b.x - nx} ${b.y - ny}l${2 * nx} ${2 * ny}`; for (const p of rod.querySelectorAll('path')) p.setAttribute('d', path); const t = rod.querySelector('text'), flat = Math.abs(b.y - a.y) < Math.abs(b.x - a.x); t.setAttribute('x', flat ? (a.x + b.x) / 2 : Math.max(a.x, b.x) + 10); t.setAttribute('y', flat ? Math.max(a.y, b.y) + 24 : (a.y + b.y) / 2 + 5); t.setAttribute('text-anchor', flat ? 'middle' : 'start'); }
      rodFrame = requestAnimationFrame(tick);
    };
    tick();
  }

  // ---- drawing
  function paint({ focus } = {}) {
    if (!on) return; const st = game.state, now = game.now(), held = root.contains(document.activeElement) ? document.activeElement.dataset.k ?? 'panel' : document.activeElement === body || !document.activeElement ? 'none' : null;
    mem.stop?.(); paintBar(); body.dataset.game = menu ? 'menu' : st.phase; root.dataset.phase = menu ? 'menu' : st.phase; const kind = !menu && st.phase === 'job' ? game.scene.job.kind : ''; root.dataset.kind = kind;
    part.replaceChildren(); foot.replaceChildren(); you.hidden = true; let target = next;
    if (menu) target = paintMenu(); else if (st.phase === 'talk') target = paintTalk(now); else if (st.phase === 'job') target = paintJob(); else if (st.phase === 'roam') target = paintRoam(); else target = paintEnd();
    if (kind !== 'guess') drawRod(null);
    app.layout(); reframe();
    if (focus === false || held === null) return;
    const same = held && root.querySelector(`[data-k="${CSS.escape(held)}"]:not(:disabled)`);
    (focus ?? same ?? target)?.focus({ preventScroll: true });
  }

  function paintMenu() {
    speaker(null, 'The new apprentice'); line.className = 'line told'; line.replaceChildren(h('p', 'Two days’ work, a long way apart. Meet the people who made the tent and the temple, and try to be of use.'));
    const saved = Object.keys(game.state.done).length || game.state.scene > 0 || game.state.chapter !== chapters[0].id;
    part.append(h('p.notice', NOTICE), h('ol.chapters', chapters.map((c) => h('li', h('div', h('h3', c.title), h('p.fine', `${STRUCTURES[c.id]}. ${c.blurb}`)), h('button', { type: 'button', 'data-k': c.id, onclick: () => enter(c.id) }, game.state.ended[c.id] ? 'Play again' : saved && game.state.chapter === c.id ? 'Start over' : 'Start')))));
    const go = h('button.primary', { type: 'button', 'data-k': 'go', onclick: () => (saved ? enter(game.state.chapter, game.state.scene) : enter(chapters[0].id)) }, saved ? `Carry on: ${(chapters.find((c) => c.id === game.state.chapter).scenes[game.state.scene] ?? game.chapter.scenes[0]).title}` : 'Begin with the first day');
    foot.append(go, h('span.fine', 'No clocks, no score. Any job can be skipped.')); return go;
  }

  function paintTalk(step) {
    if (step.you) { // the last line stays up while the player chooses
      if (spoken) show(spoken); const opts = step.you.map((o, i) => h('button.option-say', { type: 'button', 'data-k': `say${i}`, onclick: () => choose(i) }, h('span', o.quiet ? h('i', o.say) : o.say)));
      part.append(h('div.options', { role: 'group', 'aria-label': 'What you say' }, opts)); return opts[0];
    }
    speaker(step.by, null); show(step); if (answer) { you.textContent = `You: ${answer}`; you.hidden = false; }
    foot.append(next); next.textContent = 'Continue'; if (!body.hasAttribute('data-hush')) foot.append(h('span.fine.for-mouse', 'or press space')); return next;
  }

  function paintJob() {
    const s = game.scene, ctx = { def: s.job, s: game.state.job, move, mem, facts, app, sound, scripture: app.scripture, verse: smallVerse, person: (id) => people[id] };
    speaker(spoken?.by ?? s.who); if (spoken) show(spoken); else { line.className = 'line told'; line.replaceChildren(h('p', s.job.prompt2 && KINDS.room.lit(game.state.job) ? s.job.prompt2 : s.job.prompt)); }
    if (s.job.kind === 'guess') { const r = s.job.rounds[game.state.job.i]; if (!game.state.job.last) show({ by: s.who, say: `${spoken ? `${spoken.say} ` : ''}${r.ask}` }); drawRod(r.rod); }
    part.append(...views[s.job.kind](ctx).flat());
    const left = game.hintsLeft;
    foot.append(...[h('button', { type: 'button', 'data-k': 'hint', disabled: !left, onclick: hint }, left ? `Hint, ${left} left` : 'No hints left'), !left && h('button', { type: 'button', 'data-k': 'showme', onclick: showMe }, 'Show me the next step'), h('button.link', { type: 'button', 'data-k': 'skip', onclick: skip }, 'Skip this job')].filter(Boolean));
    return who; // not the first control: someone tapping space through the talk would set it off
  }

  function paintRoam() {
    const s = game.scene, p = people[s.who], prev = game.state.scene > 0 ? game.chapter.scenes[game.state.scene - 1] : null;
    speaker(null, s.title); line.className = 'line told'; line.replaceChildren(h('p', `${s.task}.`, prev ? '' : ` ${game.chapter.blurb}`));
    if (prev && game.state.done[`${game.state.chapter}/${prev.id}`]) part.append(factOf(prev));
    const go = h('button.primary', { type: 'button', 'data-k': 'go', onclick: () => meet() }, `Go to ${p.short}`);
    foot.append(go, h('span.fine', 'Or look around first. Anyone will stop for a word.')); return go;
  }
  const factOf = (s) => h('aside.fact', h('h3', 'What the text says'), h('p', s.fact.text), h('p.fine', mark(s.fact.basis, { label: true }), ...s.fact.refs.flatMap((r) => [' ', smallVerse(r)])));

  function paintEnd() {
    const i = chapters.indexOf(game.chapter), after = chapters[i + 1]; speaker(null, 'Here the chapter ends'); line.className = 'line told'; line.replaceChildren();
    const go = after && h('button.primary', { type: 'button', 'data-k': 'go', onclick: () => enter(after.id) }, `Go on to the ${STRUCTURES[after.id].toLowerCase()}`), stay = h('button', { type: 'button', 'data-k': 'stay', onclick: () => ui.leave() }, 'Leave the game');
    foot.append(...[go, stay].filter(Boolean)); return go || stay;
  }

  // ---- doing
  /** Carries out the steps that are not words, then shows the first one that is. */
  function run() {
    let step = game.now();
    while (step && (step.go || step.hush || 'cloud' in step)) {
      if (step.go) { stand(step.go); staying = true; } if (step.hush) { sound.wind(false); body.dataset.hush = ''; spoken = answer = null; clearTimeout(talkTimer); if (app.left) app.toggleLeft(null); } if ('cloud' in step) app.world.effect?.('cloud', step.cloud);
      game.next(); step = game.now();
    }
    if (step && !step.you) { spoken = step; if (step.by && !staying) look(step.by); speakFor(step); }
    if (game.state.phase === 'job') { const j = game.scene.job; if (!mem.begun) { mem = { begun: true }; opened(); } else if (j.kind === 'find') ask(j, game.state.job.i); else if (j.kind !== 'ask') spoken = null; }
    if (game.state.phase === 'roam') { spoken = null; mem = {}; staying = false; }
    save(); paint();
  }
  function opened() { // the camera for the job that has just begun
    const j = game.scene.job; spoken = null; answer = null; app.world.select(null);
    if (j.kind === 'guess') return regard(j.rounds[0]);
    if (j.kind === 'find') { spoken = { by: game.scene.who, say: j.targets[0].ask }; return stand(j.targets[0].at ?? j.at); }
    if (j.kind === 'sign') return app.world.wideShot?.();
  }
  function advance() { if (busy || !game.now() || game.now().you) return; answer = null; game.next(); run(); }
  function choose(i) { const o = game.choose(i); answer = o && !o.quiet ? o.say : null; run(); }
  async function meet() { spoken = answer = null; mem = {}; staying = false; if (app.left) app.toggleLeft(null); app.closeDetail(); game.meet(); look(game.scene.who); run(); }
  function say(who, text, mood) { spoken = { by: who, say: text, mood }; speakFor(spoken); }

  function move(m) {
    if (!m) return paint(); if (busy) return; const s = game.scene, j = s.job, was = game.state.job, r = game.move(m); after(s, j, was, m, r);
  }
  function after(s, j, was, m, r) {
    const now = game.state.job, changed = now !== was || r.done;
    if (r.mood === 'react' && j.kind === 'load' && r.broke !== undefined) sound.play('crack'); else if (j.kind === 'sign' && !r.mood && (m.nod || m.hit !== undefined)) sound.play('horn'); else if (changed && !r.mood) sound.play(s.id === 'layers' ? 'cloth' : app.structure === 'temple' ? 'cloth' : SOUNDS[j.kind]); // no hammer is heard at the temple
    if (r.said) answer = r.said;
    if (r.done || r.steps) { if (j.kind === 'find') app.world.select(j.targets[was.i]?.id ?? null); if (j.kind === 'guess') app.world.select(null); return run(); }
    if (r.reply) say(s.who, r.reply, r.mood); else if (changed) spoken = null;
    if (j.kind === 'guess') { if (now.last && !was.last) app.world.select(j.rounds[now.i].of); if (now.i !== was.i) { app.world.select(null); regard(j.rounds[now.i]); } }
    if (j.kind === 'find' && now.i !== was.i) { app.world.select(j.targets[was.i].id); ask(j, now.i, r.reply); }
    if (j.kind !== 'guess' && j.kind !== 'find' && r.reply) look(s.who);
    paint();
  }
  /** After a find, the reply and the next request share the speaking part. */
  function ask(j, i, reply) { const t = j.targets[i]; spoken = { by: game.scene.who, say: `${reply ? `${reply} ` : ''}${t.ask}` }; stand(t.at ?? j.at); }
  function hint() { const text = game.hint(); say(game.scene.who, text); paint(); }
  function showMe() { const s = game.scene, was = game.state.job, r = game.show(); after(s, s.job, was, {}, r); }
  function skip() { mem.stop?.(); game.skip(); app.world.select(null); spoken = answer = null; run(); }

  /** Goes into a chapter: right building, nothing peeled or cut, people on. */
  async function enter(id, at = 0) {
    if (busy) return; busy = true; menu = false; clearHush(); mem = {}; face = null; spoken = answer = null; app.closeDetail(); if (app.left) app.toggleLeft(null);
    if (at >= chapters.find((c) => c.id === id).scenes.length) at = 0;
    if (at === 0) for (const k of Object.keys(game.state.done)) if (k.startsWith(`${id}/`)) delete game.state.done[k];
    game.state.noticed = true; game.begin(id, at); save(); paint();
    if (app.structure !== id) { await app.switchTo(id, { fly: false, push: true, playing: true }); if (!on) return; }
    await app.setView({ peel: 0, section: false, evidence: false, people: true }, { auto: true }); sound.wind(true); busy = false;
    const s = game.scene; paint(); await stand(people[s.who].station);
  }
  function clearHush() { delete body.dataset.hush; app.world.effect?.('cloud', 0); }

  const ui = {
    get active() { return on; }, get playing() { return on && !menu; }, game, notice: NOTICE, person: personOf,
    open() {
      if (on) return; app.stopTour(); on = true; menu = true; before = { peel: app.view.peel, section: app.view.section, evidence: app.view.evidence, people: app.view.people };
      if (!drawn.asked) { drawn.asked = true; fetch(`${import.meta.env.BASE_URL}photo/poses.json`).then((r) => r.ok && r.json()).then((d) => Object.assign(drawn, d)).catch(() => {}); }
      root.hidden = false; app.closeAll(); paint({ focus: who });
    },
    leave({ quiet } = {}) { // back to exploring, standing where you are
      if (!on) return; mem.stop?.(); clearTimeout(talkTimer); token++; save(); on = menu = busy = false; clearHush(); drawRod(null); sound.wind(false); if (face?.startsWith('ppl.')) app.world.setPose?.(face, 'idle'); face = null;
      game.resume(); root.hidden = true; delete body.dataset.game; app.world.select(null); if (['work', 'found'].includes(app.left)) app.toggleLeft(null); app.setView(before, { auto: true }); app.layout(); app.syncAll(); app.route(false);
      if (!quiet) { scene.focus({ preventScroll: true }); app.say('You have left the game. The model is yours to explore.'); }
    },
    /** Something in the scene was chosen. Returns true when the game has dealt with it. */
    pick(id) {
      if (!on || menu || busy) return on; const st = game.state, who = people[id];
      if (st.phase === 'talk') { advance(); return true; }
      if (st.phase === 'job') { const j = game.scene.job; if (j.kind === 'find') { move({ pick: id }); return true; } if (j.kind === 'ask' && j.people.some((p) => p.who === id)) { move({ ask: id }); return true; } if (!who) return true; }
      if (st.phase === 'end') return true;
      if (who) { if (st.phase === 'roam' && id === game.scene.who) { meet(); return true; } answer = null; if (game.chat(id)) { look(id); run(); } return true; }
      if (id) app.open(id, { fly: false, push: false }); else app.closeDetail(); return true;
    },
    moved() { if (!busy && !travel) face = null; }, // the player walked off to another standing point
    jump(i) { mem = {}; spoken = answer = null; app.world.select(null); game.jump(i); save(); if (app.left) app.toggleLeft(null); paint(); meet(); },
    /** Space or Enter turns the page. Numbers choose what to say. */
    key(e) {
      if (!on || menu) return false; const now = game.now(), onControl = e.target.closest?.('button, input, summary, a, select, textarea');
      if ((e.key === ' ' || e.key === 'Enter') && now && !now.you && !onControl && !document.getElementById('detail').contains(e.target)) { e.preventDefault(); if (!e.repeat) advance(); return true; }
      if (now?.you && /^[1-9]$/.test(e.key) && now.you[e.key - 1] && !onControl?.matches('input')) { e.preventDefault(); choose(e.key - 1); return true; }
      return false;
    },
    workPanel(head) {
      const list = game.work(), state = { done: 'Done', helped: 'Done, with help', skipped: 'Skipped' };
      return { root: h('div.items-panel', head('Today’s work'), h('p', 'You are known as: ', h('b', game.rank().replace(/^./, (c) => c.toLowerCase())), '.'),
        h('ol.work', list.map((w) => h('li', h('button.item', { type: 'button', 'aria-current': w.now ? 'step' : null, onclick: () => ui.jump(w.i) }, h('span', w.task), h('span.fine', w.now ? 'Now' : state[w.how] ?? '')), w.how && h('details', h('summary', 'What the text says'), h('p', w.fact.text), h('p.fine', mark(w.fact.basis, { label: true }), ...w.fact.refs.flatMap((r) => [' ', smallVerse(r)])))))),
        h('p.fine', 'Choose any job to go straight to it.')), sync() {} };
    },
    foundPanel(head) {
      const all = game.state.verses;
      return { root: h('div.items-panel', head('Verses found'), all.length ? h('ol.found', all.map((r) => h('li', h('blockquote', resolveRef(app.scripture, r)[0].text), h('p.cite', verseButton(r))))) : h('p', 'None yet. People here quote things.'), h('p.fine', 'World English Bible, public domain.')), sync() {} };
    },
    paintBar,
  };
  return ui;
}

/** While exploring, choosing a person says who they are and which words about them come from the text. */
export function personPanel(app, id, close) {
  const p = people[id], heading = h('h2', { tabIndex: -1 }, p.name);
  return { heading, root: h('article.entry', h('header', close, heading, h('p.where-line', 'One of the people in the story')),
    h('p.summary', p.nature), h('p.badge', mark(p.invented ? 'conjecture' : 'stated'), h('span', p.invented ? `Invented for the story, and standing for people the text mentions in ${longRef(p.ref)}.` : `Named in ${longRef(p.ref)}. The character and the words here are invented.`)),
    h('div.actions', h('button.primary', { type: 'button', onclick: () => app.play() }, 'Play the story')),
    h('section', h('h3', 'The text'), h('ol.verses', resolveRef(app.scripture, p.ref).map((v) => h('li', h('span.vn', { 'aria-hidden': 'true' }, v.ref.split(':')[1]), h('span', v.text)))), h('p.fine', 'World English Bible, public domain.'))) };
}
