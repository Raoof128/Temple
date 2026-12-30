// How each kind of job looks. A view returns fresh nodes from the job's state; the caller puts them on screen and
// keeps the keyboard focus on the same control. Everything works with buttons. A mouse can also drag.
import { cubits, h, mark, metres, shortRef } from '../app/ui-dom.js';
import { CUBITS, resolveRef } from '../core/schema.js';
import { KINDS, SIDES, WINDOW, inCubits, leftOf, weightOf } from './jobs.js';

const svg = (inner, box, cls) => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('viewBox', box); s.setAttribute('class', cls); s.setAttribute('aria-hidden', 'true'); s.innerHTML = inner; return s; };
const btn = (k, props, ...kids) => h(`button${props.cls ?? ''}`, { type: 'button', 'data-k': k, ...props, cls: undefined }, ...kids);
const n = (x) => x.toLocaleString('en-AU');
const SHUFFLE = [4, 0, 7, 2, 5, 1, 6, 3]; // the sticks are handed over in no useful order

export const views = {
  order({ def, s, move }) {
    const left = SHUFFLE.map((i) => def.items[i]).filter((x) => x && !s.placed.includes(x.id));
    return [h('div.two', h('section', h('h3', def.from), h('div.sticks', left.map((x) => btn(x.id, { cls: '.stick', 'data-drag': x.id, onclick: () => move({ place: x.id }) }, x.label)))),
      h('section', { 'data-drop': 'place' }, h('h3', def.to), s.placed.length ? h('ol.placed', s.placed.map((id, i) => h('li', h('b', String(i + 1)), h('span', def.items[i].label), h('span.fine', shortRef(def.items[i].ref))))) : h('p.fine.empty', 'Bare ground.')))];
  },

  load({ def, s, move, mem }) {
    const open = def.loads.filter((l) => leftOf(def, s, l.id)); if (!open.some((l) => l.id === mem.pick)) mem.pick = open[0]?.id;
    return [h('div.yard', { role: 'group', 'aria-label': 'Still on the ground' }, open.map((l) => btn(l.id, { cls: '.crate', 'data-drag': l.id, 'aria-pressed': String(mem.pick === l.id), onclick: () => { mem.pick = l.id; move(null); } }, h('span', l.plural), h('span.fine', `${l.weight} talents${l.n > 1 ? ` each, ${leftOf(def, s, l.id)} left` : ''}`)))),
      h('ol.wagons', s.wagons.map((w, i) => { const kg = weightOf(def, w); return h('li', { 'data-drop': `on:${i}` },
        h('div.bed', { style: `--limit:${def.limit}` }, w.map((id, k) => { const l = def.loads.find((x) => x.id === id); return btn(`t${i}.${k}`, { cls: '.block', style: `--w:${l.weight}`, title: `Take off: ${l.label}`, 'aria-label': `Take ${l.label.toLowerCase()} off wagon ${i + 1}`, onclick: () => move({ take: id, from: i }) }, h('span', l.label)); })),
        h('div.wagon-row', h('span.wheel'), btn(`w${i}`, { onclick: () => mem.pick && move({ put: mem.pick, on: i }) }, `Put on wagon ${i + 1}`), h('span.fine', `${kg} of ${def.limit}`), h('span.wheel'))); }))];
  },

  tally({ def, s, move }) {
    return [h('div.sherds', Object.entries(def.uses).map(([use, label]) => h('fieldset', h('legend', label), def.sherds.filter((x) => x.use === use).map((x) => btn(x.id, { cls: '.sherd', 'aria-pressed': String(s.picked[use] === x.id), 'aria-label': `${label}, ${x.amount} shekels`, onclick: () => move({ pick: x.id }) }, h('span', n(x.amount))))))),
      h('p.sum', { role: 'status' }, h('b', n(KINDS.tally.sum(def, s.picked))), ` of ${n(def.total)} shekels`)];
  },

  guess({ def, s, move, mem, facts, app, verse }) {
    const r = def.rounds[s.i], m = CUBITS[app.view.cubit].m, step = `Number ${s.i + 1} of ${def.rounds.length}`;
    if (s.last) {
      const last = s.last, d = last.silent ? null : facts.dim(r);
      return [h('p.fine', step), h('dl.verdict', last.guess !== null && [h('dt', 'You said'), h('dd', inCubits(last.guess))], h('dt', last.silent ? 'The text says' : 'It is'), h('dd', last.silent ? 'Nothing about its size' : [`${inCubits(d.cubits)}, ${metres(d.cubits, m)} m `, mark(d.basis, { label: true }), ' ', verse(d.ref)], last.silent && [' ', verse(r.ref)])),
        h('div.actions', btn('next', { cls: '.primary', onclick: () => { mem.n = null; move({ next: true }); } }, s.i === def.rounds.length - 1 ? 'Done' : 'Next one'))];
    }
    mem.n ??= 1; const say = () => `${inCubits(mem.n)}, ${metres(mem.n, m)} m`, out = h('output', { for: 'guess' }, say());
    const input = h('input', { id: 'guess', 'data-k': 'range', type: 'range', min: 1, max: def.max, step: 1, value: mem.n, 'aria-valuetext': say(), oninput: () => set(+input.value) });
    const set = (v) => { mem.n = Math.max(1, Math.min(def.max, v)); input.value = mem.n; input.setAttribute('aria-valuetext', say()); out.textContent = say(); };
    return [h('p.fine', step), h('div.guess', h('label', { for: 'guess' }, def.prompt), out, btn('less', { 'aria-label': 'One cubit less', onclick: () => set(mem.n - 1) }, '−'), input, btn('more', { 'aria-label': 'One cubit more', onclick: () => set(mem.n + 1) }, '+')),
      h('div.actions', btn('say', { cls: '.primary', onclick: () => move({ guess: mem.n }) }, 'That’s my guess'), btn('unsaid', { onclick: () => move({ unsaid: true }) }, 'The text doesn’t say'))];
  },

  find({ def, s, move, facts, mem }) {
    const cap = (x) => x.replace(/^the /, '').replace(/^./, (c) => c.toUpperCase());
    return [h('p', { role: 'status' }, h('span.fine', `${s.i + 1} of ${def.targets.length}. `), def.prompt),
      h('details.alt', { open: mem.open, ontoggle: (e) => (mem.open = e.currentTarget.open) }, h('summary', { 'data-k': 'alt' }, 'Choose from a list'), h('div.sticks.wide', def.list.map((id) => btn(id, { cls: '.stick', onclick: () => move({ pick: id }) }, cap(facts.name(id))))))];
  },

  ask({ def, s, move, person }) {
    const all = s.asked.length === def.people.length;
    return [h('div.sticks.wide', def.people.map(({ who }) => btn(who, { cls: '.stick', onclick: () => move({ ask: who }) }, `Ask ${person(who).short}`, s.asked.includes(who) && h('span.fine', 'Asked')))),
      h('fieldset.answers', h('legend', all ? 'Tell Ithamar' : 'Hear all three before you tell Ithamar'), def.answers.map((a, i) => btn(`a${i}`, { cls: '.option-say', disabled: !all, onclick: () => move({ answer: i }) }, a.say)))];
  },

  room({ def, s, move }) {
    const lit = KINDS.room.lit(s), faces = ['the table', 'the door', 'the wall behind it', 'the veil']; // clockwise from north: north, east, south, west
    if (!lit) return [h('p', def.prompt), h('div.lamps', h('p.fine', 'North, the table'), h('div', s.lamps.map((o, i) => btn(`l${i}`, { cls: '.lamp', 'aria-label': `Lamp ${i + 1} faces ${faces[o]}. Turn it`, onclick: () => move({ turn: i }) },
      svg(`<g transform="rotate(${o * 90} 20 20)"><path class="beam" d="M20 16 8-2h24z"/><path class="bowl" d="M20 7c3 5 9 8 9 15a9 9 0 0 1-18 0c0-7 6-10 9-15z"/><circle class="wick" cx="20" cy="12" r="1.8"/></g>`, '0 0 40 40', o === 0 ? 'on' : '')))), h('p.fine', 'South, the wall'))];
    const row = (side, label) => h('div.row', { 'data-drop': `lay:${side}` }, h('span', label), h('span.loaves', { role: 'img', 'aria-label': `${s[side]} loaves` }, Array.from({ length: Math.max(6, s[side]) }, (_, i) => h(i < s[side] ? 'i.loaf' : 'i.gap'))), btn(`lay${side}`, { onclick: () => move({ lay: side }), disabled: !KINDS.room.hand(s), 'aria-label': `Lay a loaf in the ${label.toLowerCase()}` }, 'Lay one'), btn(`lift${side}`, { onclick: () => move({ lift: side }), disabled: !s[side], 'aria-label': `Take a loaf from the ${label.toLowerCase()}` }, 'Take one'));
    return [h('p', def.prompt2), h('div.table', row('left', 'First row'), row('right', 'Second row')), h('p.sum', { role: 'status' }, h('b', String(KINDS.room.hand(s))), ' still in the basket')];
  },

  ring({ def, s, move }) {
    const hand = KINDS.ring.hand(def, s), turn = { north: 0, east: 90, south: 180, west: 270 };
    const ox = (side) => svg(`<g transform="rotate(${turn[side] + (s.out ? 0 : 180)} 20 20)"><path class="horns" d="M8 6c0 7 6 8 12 8s12-1 12-8"/><path class="ox" d="M14 12h12l2 7-3 4v11a5 5 0 0 1-10 0V23l-3-4z"/></g>`, '0 0 40 40', 'ox-mark');
    const side = (k) => h(`div.side.${k}`, { 'data-drop': `put:${k}` }, h('span.herd', { role: 'img', 'aria-label': `${s.sides[k].length ? s.sides[k].join(', ') : 'None'}` }, s.sides[k].map(() => ox(k))), h('span.ox-row', btn(`p${k}`, { onclick: () => move({ put: k }), disabled: !hand.length, 'aria-label': `Stand one on the ${k}` }, k.replace(/^./, (c) => c.toUpperCase())), btn(`t${k}`, { onclick: () => move({ take: k }), disabled: !s.sides[k].length, 'aria-label': `Take one off the ${k}` }, '−')));
    return [h('p', { role: 'status' }, hand.length ? ['In your hand: ', h('b', hand[0]), `. ${hand.length} to go.`] : 'All twelve are down.'),
      h('div.ring', SIDES.map(side), h('div.sea', h('span', 'The sea'))),
      h('div.actions', btn('show', { cls: '.primary', disabled: !!hand.length, onclick: () => move({ show: true }) }, 'Show Huram'), btn('turn', { onclick: () => move({ turn: true }) }, s.out ? 'Turn them to face in' : 'Turn them to face out'))];
  },

  wicks({ def, s, move, mem }) {
    const kept = KINDS.wicks.kept(def, s);
    return [h('p', def.prompt, ' ', h('span.fine', 'Choose one, then the one to swap it with.')),
      h('div.wicks', s.row.map((x, i) => btn(`k${i}`, { cls: '.wick-slot', 'data-drag': String(i), 'data-drop': `swap:${i}`, 'aria-pressed': String(mem.from === i), 'aria-label': `Place ${i + 1}, ${x} finger${x > 1 ? 's' : ''} long`, onclick: () => { if (mem.from === undefined) { mem.from = i; return move(null); } const a = mem.from; mem.from = undefined; if (a === i) move(null); else move({ swap: [a, i] }); } }, h('i', { style: `--len:${x}` }), h('b', String(x))))),
      h('ul.opinions', def.opinions.map((o, i) => h('li', { 'data-kept': kept[i] ? 'yes' : null }, h('span.tick', { 'aria-hidden': 'true' }), h('span', o.say), h('span.fine', kept[i] ? 'Settled' : 'Not yet'))))];
  },

  match({ def, s, move, scripture }) {
    const t = def.troubles[s.i];
    return [h('p.trouble', h('b', `${t.from}. `), t.text), h('p.fine', `${s.i + 1} of ${def.troubles.length}. ${def.prompt}`),
      h('div.cards', def.cards.filter((c) => !s.given.includes(c)).map((c) => btn(c, { cls: '.card', onclick: () => move({ give: c }) }, h('span', resolveRef(scripture, c)[0].text), h('cite', shortRef(c)))))];
  },

  sign({ def, s, move, mem, sound }) {
    const cues = def.rounds[s.round], how = h('label.toggle', h('input', { type: 'checkbox', 'data-k': 'timed', checked: !!mem.timed, onchange: (e) => { mem.stop?.(); mem.timed = e.currentTarget.checked; move(null); } }), h('span', 'Play it in time', h('span.fine', 'You have about half a second. The words only way has no clock.')));
    const count = h('p.fine', `Time ${s.round + 1} of ${def.rounds.length}. ${def.prompt}`);
    if (!mem.timed) return [count, h('p.cue', { role: 'status' }, cues[s.cue]), h('div.actions', btn('nod', { cls: '.primary', onclick: () => move({ nod: true }) }, 'Nod'), btn('wait', { onclick: () => move({ wait: true }) }, 'Wait')), how];
    // One beat a cue. The marker reaches the line on the last beat, which is when to nod
    const beat = 1000, cue = h('p.cue', { role: 'status' }, 'Ready when you are.'), dot = h('i'), bar = h('div.beat', { 'aria-hidden': 'true' }, dot);
    let at = 0, raf = 0;
    const finish = (ms) => { cancelAnimationFrame(raf); mem.stop = null; at = 0; move({ hit: ms }); };
    const go = btn('beat', { cls: '.primary', onclick: () => (at ? finish(Math.round(performance.now() - at)) : begin()) }, 'Start');
    const begin = () => {
      const t0 = performance.now(); at = t0 + beat * (cues.length - 1); go.textContent = 'Nod'; let shown = -1; mem.stop = () => { cancelAnimationFrame(raf); mem.stop = null; };
      const tick = (now) => { const k = Math.min(cues.length - 1, Math.max(0, Math.floor((now - t0) / beat))); if (k !== shown) { shown = k; cue.textContent = cues[k]; } dot.style.left = `${Math.min(1.12, (now - t0) / (at - t0)) * 84}%`; if (now - at > WINDOW * 2.4) return finish(Math.round(now - at)); raf = requestAnimationFrame(tick); };
      raf = requestAnimationFrame(tick);
    };
    return [count, cue, bar, h('div.actions', go), how];
  },
};

/** Mouse and pen dragging, for anything marked data-drag onto anything marked data-drop. Touch keeps scrolling and taps. */
export function enableDrag(root, drop) {
  let from = null, ghost = null, x0 = 0, y0 = 0, was = false;
  root.addEventListener('pointerdown', (e) => { was = false; const el = e.target.closest('[data-drag]'); if (el && e.pointerType !== 'touch' && e.button === 0) { from = el; x0 = e.clientX; y0 = e.clientY; } });
  addEventListener('pointermove', (e) => {
    if (!from) return;
    if (!ghost && Math.hypot(e.clientX - x0, e.clientY - y0) > 7) { const r = from.getBoundingClientRect(); ghost = from.cloneNode(true); ghost.removeAttribute('data-k'); ghost.classList.add('ghost'); ghost.style.width = `${r.width}px`; ghost.style.height = `${r.height}px`; document.body.append(ghost); was = true; }
    if (ghost) ghost.style.transform = `translate(${e.clientX - ghost.offsetWidth / 2}px, ${e.clientY - ghost.offsetHeight / 2}px)`;
  });
  const end = (e) => { const f = from, g = ghost; from = ghost = null; if (!g) return; g.remove(); const to = e.type === 'pointerup' && document.elementFromPoint(e.clientX, e.clientY)?.closest('[data-drop]'); if (to && root.contains(to)) drop(f.dataset.drag, to.dataset.drop); };
  addEventListener('pointerup', end); addEventListener('pointercancel', end);
  root.addEventListener('click', (e) => { if (was) { was = false; e.stopPropagation(); e.preventDefault(); } }, true); // the click that ends a drag is not a click
}
/** What a drop means in each kind of job. */
export const dropped = { order: (d) => ({ place: d }), load: (d, t) => ({ put: d, on: +t.split(':')[1] }), wicks: (d, t) => (d === t.split(':')[1] ? null : { swap: [+d, +t.split(':')[1]] }) };
