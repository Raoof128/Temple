// The game: is every quotation exact, does every reference resolve, and can every job be finished from anywhere?
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { scripture, componentIds, rootOf } from './helpers.js';
import { resolveRef } from '../src/core/schema.js';
import { byId } from '../src/data/index.js';
import { chapters, facts } from '../src/game/index.js';
import { createGame } from '../src/game/engine.js';
import { KINDS } from '../src/game/jobs.js';

const read = (p) => JSON.parse(readFileSync(new URL(p, import.meta.url), 'utf8'));
const cast = read('../src/game/cast.json'), stations = read('../studio/stations.json');
const scenes = chapters.flatMap((c) => c.scenes.map((s) => ({ c, s, name: `${c.id}/${s.id}` })));

/** Every step anywhere in the story, choices and job replies included. */
function* steps(x, path = '') {
  if (Array.isArray(x)) for (const [i, y] of x.entries()) yield* steps(y, `${path}[${i}]`);
  else if (x && typeof x === 'object') { yield { step: x, path }; for (const [k, v] of Object.entries(x)) yield* steps(v, `${path}.${k}`); }
}
const all = chapters.flatMap((c) => [...steps(c, c.id)]);
const texts = (x) => (typeof x === 'string' ? [x] : x && typeof x === 'object' ? Object.values(x).flatMap(texts) : []);
/** A small repeatable random source, so a failure can be run again. */
const dice = (seed) => () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);

test('every reference in the story resolves', () => {
  let n = 0;
  for (const { step, path } of all) for (const r of [step.quote, step.ref, step.date, step.answer, ...(step.refs ?? []), ...(step.cards ?? [])]) if (typeof r === 'string') { assert.doesNotThrow(() => resolveRef(scripture, r), `${path}: ${r}`); n++; }
  assert.ok(n > 80, `only ${n} references found`);
});

test('quoted scripture is the exact text, and is only ever taken from the scripture file', () => {
  for (const { step, path } of all) if (step.quote) {
    assert.match(step.quote, /^\w+ \d+:\d+$/, `${path}: one verse at a time`);
    const [{ text }] = resolveRef(scripture, step.quote);
    if (step.part) assert.ok(text.includes(step.part), `${path}: not in ${step.quote}: ${step.part}`);
    assert.equal(step.say, undefined, `${path}: a quotation carries no invented words`);
  }
});

test('invented lines do not pass for scripture', () => {
  const verses = Object.values(scripture).flatMap((b) => Object.values(b).flatMap((c) => Object.values(c))).join(' ').toLowerCase();
  for (const { step, path } of all) if (step.say && step.say.split(' ').length > 7) assert.ok(!verses.includes(step.say.toLowerCase().replace(/[.!?]$/, '')), `${path}: quote it properly: ${step.say}`);
});

test('every person in the cast has work, words and a place to stand', () => {
  for (const c of chapters) {
    const ids = cast[c.id].map((p) => p.id), speakers = new Set([...steps(c)].map(({ step }) => step.by).filter(Boolean));
    for (const p of cast[c.id]) {
      assert.ok(c.scenes.some((s) => s.who === p.id), `${p.id} has no job`); assert.ok(speakers.has(p.id), `${p.id} never speaks`); assert.equal(c.chat[p.id]?.length, 3, `${p.id} small talk`);
      assert.ok(stations[c.id].some((s) => s.id === p.station), `${p.id} stands nowhere`); resolveRef(scripture, p.ref);
    }
    for (const id of speakers) assert.ok(ids.includes(id), `${id} is not in the cast of ${c.id}`);
  }
});

test('standing points, parts and measurements the story uses all exist', () => {
  for (const c of chapters) {
    const at = new Set(stations[c.id].map((s) => s.id)), parts = componentIds(rootOf(c.id === 'tabernacle' ? 'tab.' : 'tmp.')), people = new Set(cast[c.id].map((p) => p.id));
    for (const { step, path } of steps(c, c.id)) for (const s of [step.go, step.at]) if (s) assert.ok(at.has(s), `${path}: ${s}`);
    for (const { job } of c.scenes) {
      for (const id of [...(job.list ?? []), ...(job.targets ?? []).map((t) => t.id), ...(job.rounds ?? []).map((r) => r.of).filter(Boolean)]) { assert.ok(parts.has(id), `${id} is not modelled`); assert.ok(byId.has(id), `${id} has no entry`); }
      for (const id of Object.keys(job.wrong ?? {})) if (isNaN(id)) assert.ok(parts.has(id) || people.has(id), `${id} is neither a part nor a person`);
      if (job.kind === 'find') for (const t of job.targets) assert.ok(job.list.includes(t.id), `${t.id} is missing from the list alternative`);
      if (job.kind === 'guess') for (const r of job.rounds) if (!r.silent) { const d = facts.dim(r); assert.ok(d, `${r.of}: no measurement called ${r.dim}`); assert.ok(d.cubits > 0 && d.cubits <= job.max && Number.isInteger(d.cubits), `${r.of}: ${d.cubits} is outside the slider`); assert.ok(d.ref, `${r.of}: needs a verse to show`); }
    }
  }
});

test('a guess that "the text does not say" is only right where the registry agrees', () => {
  for (const { s } of scenes) for (const r of s.job.rounds ?? []) if (r.silent) assert.ok(!byId.get(r.of).dims.some((d) => d.basis === 'stated'), `${r.of} has a stated size`);
});

test('every job can be finished by the help alone', () => {
  for (const { s, name } of scenes) {
    const K = KINDS[s.job.kind]; let st = K.begin(s.job, facts), done = false, n = 0;
    while (!done) { assert.ok(n++ < 80, `${name} never ends`); const r = K.act(s.job, st, K.solve(s.job, st, facts), facts); st = r.s; done = !!r.done; }
  }
});

test('no job can dead-end: after any muddle the help still finishes it', () => {
  const some = (r, list) => list[Math.floor(r() * list.length)];
  const moves = { // legal and illegal moves alike
    order: (j, r) => ({ place: some(r, j.items).id }), load: (j, r) => (r() < 0.75 ? { put: some(r, j.loads).id, on: Math.floor(r() * 5) } : { take: some(r, j.loads).id, from: Math.floor(r() * 4) }),
    tally: (j, r) => ({ pick: some(r, j.sherds).id }), guess: (j, r) => some(r, [{ guess: 1 + Math.floor(r() * j.max) }, { unsaid: true }, { next: true }]), find: (j, r) => ({ pick: some(r, [...j.list, null, 'ppl.porter', 'nonsense']) }),
    ask: (j, r) => some(r, [{ ask: some(r, j.people).who }, { answer: Math.floor(r() * 4) }]), room: (j, r) => some(r, [{ turn: Math.floor(r() * 7) }, { lay: 'left' }, { lay: 'right' }, { lift: 'left' }]),
    ring: (j, r) => some(r, [{ put: some(r, ['north', 'west', 'south', 'east']) }, { put: 'north' }, { take: 'east' }, { turn: true }, { show: true }]), wicks: (j, r) => ({ swap: [Math.floor(r() * 7), Math.floor(r() * 8)] }),
    match: (j, r) => ({ give: some(r, j.cards) }), sign: (j, r) => some(r, [{ wait: true }, { nod: true }, { hit: Math.round((r() - 0.5) * 1600) }]),
  };
  for (const { s, name } of scenes) for (let seed = 1; seed <= 60; seed++) {
    const K = KINDS[s.job.kind], r = dice(seed); let st = K.begin(s.job, facts), done = false;
    for (let i = 0; i < 25 && !done; i++) { const x = K.act(s.job, st, moves[s.job.kind](s.job, r), facts); assert.deepEqual(JSON.parse(JSON.stringify(x.s)), x.s, `${name}: state must be plain data`); st = x.s; done = !!x.done; }
    for (let i = 0; !done; i++) { assert.ok(i < 120, `${name} is stuck, seed ${seed}: ${JSON.stringify(st)}`); const x = K.act(s.job, st, K.solve(s.job, st, facts), facts); st = x.s; done = !!x.done; }
  }
});

test('puzzles have the answers they claim', () => {
  const job = (id) => scenes.find((x) => x.name === id).s.job;
  const t = job('tabernacle/tally'), by = (u) => t.sherds.filter((x) => x.use === u);
  assert.equal(by('hooks').flatMap((a) => by('capitals').flatMap((b) => by('fillets').map((c) => a.amount + b.amount + c.amount))).filter((n) => n === t.total).length, 1, 'one way to reach 1,775');
  assert.equal(603550 / 2, 100 * 3000 + t.total, 'the half shekels of Exodus 38:25-26');
  const w = job('temple/wicks'), rows = (l) => (l.length < 2 ? [l] : l.flatMap((x, i) => rows(l.toSpliced(i, 1)).map((r) => [x, ...r])));
  assert.equal(rows([1, 2, 3, 4, 5, 6, 7]).filter((row) => KINDS.wicks.kept(w, { row }).every(Boolean)).length, 1, 'one arrangement of wicks');
  const l = job('tabernacle/wagons'), boards = l.loads.find((x) => x.id === 'boards'), kg = 10 * 1.5 * (1 / 6) * 0.445 ** 3 * 750;
  assert.ok(Math.abs((kg * 8) / 34 - boards.weight) < 2, `eight boards come to ${((kg * 8) / 34).toFixed(1)} talents`);
  assert.equal(l.loads.find((x) => x.id === 'sockets').weight * 4, 100, 'a hundred talents of sockets');
  assert.equal(boards.n * 8, 48);
  const total = l.loads.reduce((s, x) => s + x.weight * x.n, 0) * 34; assert.ok(Math.abs(total / 4 / 1000 - 4) < 0.15, 'four tonnes a wagon, as the note says');
});

/** Plays a chapter through the engine alone, taking choices with `pick`. */
function playThrough(game, { pick = () => 0, how = 'show' } = {}) {
  let guard = 0; const seen = [];
  while (game.state.phase !== 'end') {
    assert.ok(guard++ < 3000, `stuck in ${game.state.chapter} scene ${game.state.scene}, ${game.state.phase}`);
    const now = game.now();
    if (game.state.phase === 'roam') game.meet(); else if (now?.you) { seen.push(now); game.choose(pick(now.you)); } else if (now) { seen.push(now); game.next(); } else if (how === 'skip') game.skip(); else game.show();
  }
  return seen;
}

test('both chapters play to the end, by help or by skipping', () => {
  for (const how of ['show', 'skip']) for (const pick of [() => 0, (o) => o.length - 1, (o) => (o.length > 1 ? 1 : 0)]) {
    const game = createGame({ chapters, facts });
    for (const c of chapters) {
      game.begin(c.id); const seen = playThrough(game, { pick, how });
      assert.deepEqual(seen.slice(-c.ending.length), c.ending, 'the ending always plays in full');
      assert.ok(game.work().every((w) => w.how === (how === 'skip' ? 'skipped' : 'helped'))); assert.equal(game.rank(), c.ranks.at(-1));
    }
  }
});

test('hints: three for every job, then the help', () => {
  for (const { c, s, name } of scenes) {
    const game = createGame({ chapters, facts }); game.begin(c.id, c.scenes.indexOf(s)); game.meet();
    while (game.state.phase === 'talk') game.now().you ? game.choose(game.now().you.length - 1) : game.next();
    assert.equal(game.state.phase, 'job', name); const h = [game.hint(), game.hint(), game.hint()];
    assert.equal(new Set(h).size, 3, name); for (const x of h) assert.ok(x && !/[{}]|undefined/.test(x), `${name}: ${x}`); assert.equal(game.hintsLeft, 0);
  }
});

test('a save comes back, and a damaged one is ignored', () => {
  const game = createGame({ chapters, facts }); game.begin('temple', 3); game.meet(); while (game.now() && !game.now().you) game.next(); game.choose(0);
  const back = createGame({ chapters, facts }, JSON.parse(JSON.stringify(game.save()))); assert.equal(back.scene.id, 'proverbs'); assert.ok(back.state.verses.includes('PRO 27:2'));
  for (const bad of [null, 7, 'x', {}, { chapter: 'nowhere' }, { chapter: 'temple', scene: 99, done: { 'temple/oxen': 'done', 'x/y': 'done' }, verses: [null, 'junk'] }]) { const g = createGame({ chapters, facts }, bad); g.resume(); assert.ok(g.scene); g.meet(); assert.ok(g.now()); assert.ok(!g.state.done['x/y']); }
});

test('manners: how the story is allowed to speak', () => {
  for (const c of chapters) {
    for (const t of texts(c)) { assert.doesNotMatch(t, /[\u2014\u2013]/, `dash: ${t}`); assert.doesNotMatch(t, /['"]/, `straight quote: ${t}`); assert.doesNotMatch(t, /\p{Extended_Pictographic}/u, `emoji: ${t}`); }
    for (const { step } of steps(c)) if (step.say && step.by) assert.ok(step.say.length <= 190, `too long for one line: ${step.say}`);
    for (const s of c.ending) assert.ok(!s.by && !s.say && !s.you, 'nobody speaks at the end of a chapter');
    for (const s of c.scenes) assert.ok(!['t-most', 's-debir'].includes(s.job.at), 'no job is set in the Most Holy Place');
  }
  assert.ok(!Object.values(cast).flat().filter?.((p) => ['t-most', 's-debir'].includes(p.station)).length);
  for (const { step, path } of steps(chapters[1])) if (step.by === 'ppl.solomon') { if (step.quote) assert.match(step.quote, /^PRO /, path); else assert.ok(step.say.split(' ').length <= 9, `the king is brief: ${step.say}`); }
});
