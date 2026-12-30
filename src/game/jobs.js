// The rules of each kind of job, as pure functions: no DOM, no clock, no randomness. The state is plain JSON.
//   begin(def, facts)   the first state
//   act(def, s, move, facts) -> { s, done?, reply?, steps?, mood? }   reply is a line for the person whose job it is
//   solve(def, s, facts) -> the next right move from any state, so no job can trap a player ("Show me")
//   hint(def, s, facts) -> which set of hints applies, already filled in
// facts.answer(round) reads a size from the registry, facts.name(id) a component's name.

const pick = (list, n) => list[Math.min(n, list.length - 1)];
const turnBy = (list, n) => list[n % list.length];
const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
export const word = (n) => WORDS[n] ?? n.toLocaleString('en-AU');
export const inCubits = (n) => { const w = Math.floor(n), half = n - w === 0.5; return half ? (w ? `${word(w)} and a half cubits` : 'half a cubit') : `${word(n)} cubit${n === 1 ? '' : 's'}`; };
const cap = (s) => s.replace(/^./, (c) => c.toUpperCase());
const fill = (s, o) => cap(s.replace(/\{(\w+)\}/g, (_, k) => o[k]));

// ---- order: things go down one after another ------------------------------------------------------
const order = {
  begin: () => ({ placed: [], misses: 0 }),
  act(def, s, { place }) {
    if (!def.items.some((i) => i.id === place) || s.placed.includes(place)) return { s };
    const next = def.items[s.placed.length].id;
    if (place !== next) { const lines = def.early[place]; return { s: { ...s, misses: s.misses + 1 }, reply: lines[next] ?? lines.any, mood: 'react' }; }
    const placed = [...s.placed, place];
    return { s: { ...s, placed }, reply: def.right[place], done: placed.length === def.items.length };
  },
  solve: (def, s) => ({ place: def.items[s.placed.length].id }),
};

// ---- load: share weights over wagons ----------------------------------------------------------------
export const weightOf = (def, wagon) => wagon.reduce((t, id) => t + def.loads.find((l) => l.id === id).weight, 0);
export const leftOf = (def, s, id) => def.loads.find((l) => l.id === id).n - s.wagons.flat().filter((x) => x === id).length;
/** Fills in what is left, or says that this start cannot be finished. */
function finishLoad(def, wagons) {
  const rest = def.loads.flatMap((l) => Array(leftOf(def, { wagons }, l.id)).fill(l.id)).sort((a, b) => weightOf(def, [b]) - weightOf(def, [a]));
  const put = [], room = wagons.map((w) => def.limit - weightOf(def, w)), dead = new Set();
  const go = (i) => {
    if (i === rest.length) return true;
    const key = `${i}:${[...room].sort((a, b) => a - b)}`; if (dead.has(key)) return false;
    const w = weightOf(def, [rest[i]]), tried = new Set();
    for (let k = 0; k < room.length; k++) { if (room[k] < w || tried.has(room[k])) continue; tried.add(room[k]); room[k] -= w; put.push({ put: rest[i], on: k }); if (go(i + 1)) return true; put.pop(); room[k] += w; }
    dead.add(key); return false;
  };
  return go(0) ? put : null;
}
const load = {
  begin: (def) => ({ wagons: Array.from({ length: def.wagons }, () => []), broken: 0, half: false }),
  act(def, s, m) {
    const wagons = s.wagons.map((w) => [...w]);
    if (m.take !== undefined) { const i = wagons[m.from]?.lastIndexOf(m.take) ?? -1; if (i < 0) return { s }; wagons[m.from].splice(i, 1); return { s: { ...s, wagons } }; }
    if (!def.loads.some((l) => l.id === m.put) || !wagons[m.on] || !leftOf(def, s, m.put)) return { s };
    wagons[m.on].push(m.put);
    if (weightOf(def, wagons[m.on]) > def.limit) return { s: { ...s, broken: s.broken + 1 }, reply: turnBy(def.breaks, s.broken), mood: 'react', broke: m.on };
    const on = wagons.flat().length, all = def.loads.reduce((t, l) => t + l.n, 0), half = s.half || on * 2 >= all;
    return { s: { ...s, wagons, half }, reply: half && !s.half ? def.half : undefined, done: on === all };
  },
  solve(def, s) {
    const plan = finishLoad(def, s.wagons); if (plan) return plan[0];
    for (let i = 0; i < s.wagons.length; i++) for (const id of new Set(s.wagons[i])) { const w = s.wagons.map((x) => [...x]); w[i].splice(w[i].lastIndexOf(id), 1); if (finishLoad(def, w)) return { take: id, from: i }; }
    const i = s.wagons.reduce((b, w, k) => (w.length > s.wagons[b].length ? k : b), 0); return { take: s.wagons[i].at(-1), from: i };
  },
};

// ---- tally: one figure for each use, to a total ------------------------------------------------------
const sum = (def, picked) => Object.values(picked).reduce((t, id) => t + def.sherds.find((x) => x.id === id).amount, 0);
const tally = {
  begin: () => ({ picked: {}, misses: 0 }), sum,
  act(def, s, { pick: id }) {
    const sh = def.sherds.find((x) => x.id === id); if (!sh) return { s };
    const picked = { ...s.picked }; if (picked[sh.use] === id) delete picked[sh.use]; else picked[sh.use] = id;
    if (Object.keys(picked).length < Object.keys(def.uses).length) return { s: { ...s, picked } };
    const d = sum(def, picked) - def.total; if (!d) return { s: { ...s, picked }, done: true };
    return { s: { picked, misses: s.misses + 1 }, reply: fill(turnBy(d > 0 ? def.over : def.under, s.misses), { n: Math.abs(d).toLocaleString('en-AU') }), mood: 'react' };
  },
  solve(def, s) {
    const uses = Object.keys(def.uses), sets = uses.reduce((acc, u) => acc.flatMap((a) => def.sherds.filter((x) => x.use === u).map((x) => [...a, x])), [[]]);
    const right = sets.find((a) => a.reduce((t, x) => t + x.amount, 0) === def.total);
    return { pick: right.find((x) => s.picked[x.use] !== x.id).id };
  },
};

// ---- guess: a size by eye, against the registry ---------------------------------------------------------
const guess = {
  begin: () => ({ i: 0, last: null, marks: [] }),
  act(def, s, m, facts) {
    const r = def.rounds[s.i];
    if (m.next) { if (!s.last) return { s }; return s.i === def.rounds.length - 1 ? { s, done: true } : { s: { ...s, i: s.i + 1, last: null } }; }
    if (s.last) return { s };
    if (r.silent) return { s: { ...s, last: { silent: true, guess: m.guess ?? null }, marks: [...s.marks, m.unsaid ? 'exact' : 'far'] }, reply: m.unsaid ? r.unsaid : r.guessed, mood: 'talk' };
    if (m.unsaid) return { s, reply: def.saysSo, mood: 'react' };
    const answer = facts.answer(r), d = Math.abs(m.guess - answer), size = !d ? 'exact' : d <= Math.max(1, answer * 0.15) ? 'near' : d <= Math.max(2, answer * 0.5) ? 'off' : 'far';
    return { s: { ...s, last: { guess: m.guess, answer, d }, marks: [...s.marks, size] }, reply: (size === 'exact' && r.exact) || fill(turnBy(def[size], s.marks.filter((x) => x === size).length), { n: inCubits(d) }), mood: size === 'exact' ? 'talk' : 'react' };
  },
  solve: (def, s, facts) => (s.last ? { next: true } : def.rounds[s.i].silent ? { unsaid: true } : { guess: facts.answer(def.rounds[s.i]) }),
  hint: (def, s, facts) => { const r = def.rounds[s.i]; return r.silent ? def.hintSilent : def.hints.map((x) => fill(x, { answer: word(facts.answer(r)) })); },
};

// ---- find: choose the real thing in the scene, or in a list ------------------------------------------------
const find = {
  begin: () => ({ i: 0, misses: 0 }),
  act(def, s, { pick: id }, facts) {
    const t = def.targets[s.i];
    if (id !== t.id) {
      const known = def.targets.slice(0, s.i).find((x) => x.id === id);
      return { s: { ...s, misses: s.misses + 1 }, reply: !id ? def.nothing : def.wrong[id] ?? (known || facts.name(id) ? fill(def.wrongAny, { name: facts.name(id) }) : def.nothing), mood: 'react' };
    }
    const i = s.i + 1; return { s: { ...s, i }, reply: t.found, steps: t.more, done: i === def.targets.length };
  },
  solve: (def, s) => ({ pick: def.targets[s.i].id }),
};

// ---- ask: hear everybody, then say what you think -----------------------------------------------------------
const ask = {
  begin: () => ({ asked: [] }),
  act(def, s, m) {
    if (m.ask) { const p = def.people.find((x) => x.who === m.ask); return p ? { s: { asked: [...new Set([...s.asked, m.ask])] }, steps: p.then } : { s }; }
    const a = def.answers[m.answer]; if (!a || s.asked.length < def.people.length) return { s };
    return { s, said: a.say, steps: a.then, done: !!a.right };
  },
  solve: (def, s) => { const p = def.people.find((x) => !s.asked.includes(x.who)); return p ? { ask: p.who } : { answer: def.answers.findIndex((a) => a.right) }; },
};

// ---- room: seven lamps to face the table, then twelve loaves in two rows ---------------------------------------
const LOAVES = 12;
const room = {
  begin: (def) => ({ lamps: [...def.start], left: 0, right: 0, crowded: false }),
  lit: (s) => s.lamps.every((x) => x === 0), hand: (s) => LOAVES - s.left - s.right,
  act(def, s, m) {
    if (m.turn !== undefined && !room.lit(s)) { const lamps = s.lamps.map((x, i) => (i === m.turn ? (x + 1) % 4 : x)), n = { ...s, lamps }; return { s: n, reply: room.lit(n) ? def.turned : undefined }; }
    if (!room.lit(s)) return { s };
    if (m.lift && s[m.lift]) return { s: { ...s, [m.lift]: s[m.lift] - 1 } };
    if (!['left', 'right'].includes(m.lay) || !room.hand(s)) return { s };
    const n = { ...s, [m.lay]: s[m.lay] + 1 };
    if (n[m.lay] === 7 && !s.crowded) return { s: { ...n, crowded: true }, reply: def.crowded, mood: 'react' };
    return { s: n, done: n.left === 6 && n.right === 6 };
  },
  solve: (def, s) => (!room.lit(s) ? { turn: s.lamps.findIndex((x) => x !== 0) } : s.left > 6 ? { lift: 'left' } : s.right > 6 ? { lift: 'right' } : { lay: s.left < 6 ? 'left' : 'right' }),
};

// ---- ring: twelve oxen round the sea -----------------------------------------------------------------------------
export const SIDES = ['north', 'west', 'south', 'east'];
const ring = {
  begin: () => ({ sides: { north: [], west: [], south: [], east: [] }, out: false }),
  hand: (def, s) => def.names.filter((n) => !SIDES.some((k) => s.sides[k].includes(n))),
  act(def, s, m) {
    const hand = ring.hand(def, s), sides = Object.fromEntries(SIDES.map((k) => [k, [...s.sides[k]]]));
    if (m.turn) return { s: { ...s, out: !s.out } };
    if (m.take && sides[m.take]?.length) { sides[m.take].pop(); return { s: { ...s, sides } }; }
    if (m.put && sides[m.put] && hand.length) { sides[m.put].push(hand[0]); return { s: { ...s, sides } }; }
    if (!m.show || hand.length) return { s };
    const n = (k) => sides[k].length, over = SIDES.find((k) => n(k) > 3), under = SIDES.find((k) => n(k) < 3);
    if (under && !n(under)) return { s, reply: fill(def.none, { side: under }), mood: 'react' };
    if (over) return { s, reply: fill(def.many, { n: cap(word(n(over))), side: over }), mood: 'react' };
    return s.out ? { s, done: true } : { s, reply: def.inward, mood: 'react' };
  },
  solve(def, s) {
    const over = SIDES.find((k) => s.sides[k].length > 3); if (over) return { take: over };
    const under = SIDES.find((k) => s.sides[k].length < 3); return under ? { put: under } : s.out ? { show: true } : { turn: true };
  },
};

// ---- wicks: seven lengths, four opinions ----------------------------------------------------------------------------
export const RULES = {
  middle: (w) => w[3] === 7, ends: (w) => w[0] === 1 && w[6] === 2, draught: (w) => w.indexOf(6) < 3,
  neighbours: (w) => w.every((x, i) => i === 0 || Math.abs(x - w[i - 1]) !== 1),
};
const RIGHT = [1, 6, 4, 7, 3, 5, 2];
const wicks = {
  begin: (def) => ({ row: [...def.start] }),
  kept: (def, s) => def.opinions.map((o) => RULES[o.rule](s.row)),
  act(def, s, { swap }) {
    if (!swap || swap.some((i) => !(i in s.row))) return { s };
    const row = [...s.row], [a, b] = swap; [row[a], row[b]] = [row[b], row[a]];
    return { s: { row }, done: wicks.kept(def, { row }).every(Boolean) };
  },
  solve: (def, s) => { const i = s.row.findIndex((x, k) => x !== RIGHT[k]); return { swap: [i, s.row.indexOf(RIGHT[i])] }; },
};

// ---- match: one answer for each trouble --------------------------------------------------------------------------------
const match = {
  begin: () => ({ i: 0, given: [], misses: 0 }),
  act(def, s, { give }) {
    const t = def.troubles[s.i]; if (!def.cards.includes(give) || s.given.includes(give)) return { s };
    if (give !== t.answer) return { s: { ...s, misses: s.misses + 1 }, reply: def.spare[give] ?? turnBy(def.wrong, s.misses), mood: 'react' };
    const n = { ...s, i: s.i + 1, given: [...s.given, give] };
    return { s: n, steps: [{ note: t.right }], done: n.i === def.troubles.length };
  },
  solve: (def, s) => ({ give: def.troubles[s.i].answer }),
  hint: (def, s) => def.hints.map((x) => fill(x, { answer: def.troubles[s.i].answer.replace('PRO', 'Proverbs') })),
};

// ---- sign: watch, then nod. The last cue in a round is the moment. The timed way sends { hit: ms } instead ---------------
export const WINDOW = 260;
const sign = {
  begin: () => ({ round: 0, cue: 0, missed: 0 }),
  act(def, s, m) {
    const cues = def.rounds[s.round], end = cues.length - 1;
    const good = () => { const round = s.round + 1; return { s: { ...s, round, cue: 0 }, reply: pick(def.good, s.round), done: round === def.rounds.length }; };
    const bad = (list) => ({ s: { ...s, cue: 0, missed: s.missed + 1 }, reply: turnBy(list, s.missed), mood: 'react' });
    if (m.hit !== undefined) return Math.abs(m.hit) <= WINDOW ? good() : bad(m.hit < 0 ? def.early : def.late);
    if (m.wait) return s.cue < end ? { s: { ...s, cue: s.cue + 1 } } : bad(def.late);
    return m.nod ? (s.cue === end ? good() : bad(def.early)) : { s };
  },
  solve: (def, s) => (s.cue < def.rounds[s.round].length - 1 ? { wait: true } : { nod: true }),
};

export const KINDS = { order, load, tally, guess, find, ask, room, ring, wicks, match, sign };
