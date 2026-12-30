// The entry panel: one component set out like an entry in a scholarly edition, doubts included.
import { CUBITS, EVIDENCE, resolveRef } from '../core/schema.js';
import { BOARD_VARIANTS } from '../model/tabernacle.js';
import { PORCH_VARIANTS } from '../model/temple.js';
import { cubits, h, icon, longRef, mark, metres, shortRef } from './ui-dom.js';
import { STRUCTURES } from './ui-search.js';

const READ = { full: 'Read in full', part: 'Read in part: the passages cited', summary: 'Not read directly: known from a summary or index' };
const VARIANTS = { 'tab.boards': ['boards', 'plank', BOARD_VARIANTS], 'tmp.porch': ['porch', 'house', PORCH_VARIANTS] };
/** Says so when the model shows a reading other than the one the measurements describe. */
const variantNote = (app, id) => { const [key, usual, all] = VARIANTS[id] ?? [], now = key && app.view[key]; return now && now !== usual ? h('p.variant', h('b', 'Showing another reading. '), `${all[now].label}. The measurements below describe the default: ${all[usual].label.replace(/^\w/, (s) => s.toLowerCase())}.`) : null; };
const verses = (app, ref) => { try { return resolveRef(app.scripture, ref); } catch { return null; } };
const covers = (ref, one) => {
  const [a, b] = [ref, one].map((r) => /^(\w+) (\d+):(\d+)(?:-(\d+))?$/.exec(r));
  return a && b && a[1] === b[1] && a[2] === b[2] && +b[3] >= +a[3] && +b[3] <= +(a[4] ?? a[3]);
};
export const closeButton = (app) => h('button.quiet.close', { type: 'button', 'aria-label': 'Close', onclick: () => app.close() }, icon('close'));

export function componentPanel(app, c, { verse } = {}) {
  const m = CUBITS[app.view.cubit].m, passages = [];
  const verseLink = (ref) => (ref ? h('button.ref', { type: 'button', 'aria-label': `Read ${longRef(ref)}`, onclick: () => showVerse(ref) }, shortRef(ref)) : null);

  // --- measurements: number, basis, verse, and the reason whenever the text does not give it
  const basisNote = (d) => d.note && h('tr.note', h('td', { colspan: 4 }, d.note));
  const dims = c.dims?.length ? h('section', h('h3', 'Measurements'),
    h('table.dims', h('thead', h('tr', h('th', { scope: 'col' }, 'Part'), h('th.n', { scope: 'col' }, 'Cubits'), h('th.n', { scope: 'col' }, 'Metres'), h('th', { scope: 'col' }, 'Verse'))),
      c.dims.map((d) => { const sq = d.measure?.axis === 'area'; return h('tbody', h('tr', h('th', { scope: 'row' }, h('div', mark(d.basis), h('span', d.label))), h('td.n', cubits(d.cubits), sq && h('span.unit', ' sq')), h('td.n', metres(d.cubits, m, sq), sq && h('span.unit', ' m²')), h('td', verseLink(d.ref))), basisNote(d)); })),
    h('p.fine', `Metres use the ${CUBITS[app.view.cubit].label.replace(/^\w/, (s) => s.toLowerCase())}. `, h('button.link', { type: 'button', onclick: () => app.setView({ cubit: app.view.cubit === 'royal' ? 'common' : 'royal' }) }, `Use the ${app.view.cubit === 'royal' ? 'common' : 'royal'} cubit`))) : null;
  const counts = c.counts?.length ? h('section', h('h3', 'How many'),
    h('table.dims', c.counts.map((d) => h('tbody', h('tr', h('th', { scope: 'row' }, h('div', mark(d.basis), h('span', d.label))), h('td.n', { colspan: 2 }, cubits(d.n)), h('td', verseLink(d.ref))), basisNote(d))))) : null;

  const disputes = c.disputes?.length ? h('section.debate', h('h3', 'What is debated'), c.disputes.map((d) => h('div.dispute', h('h4', d.question),
    h('dl', h('dt', 'Shown here'), h('dd', d.chosen), d.others?.length ? [h('dt', d.others.length > 1 ? 'Other readings' : 'Other reading'), d.others.map((o) => h('dd', o))] : null, d.why && [h('dt', 'Why'), h('dd', d.why)])))) : null;

  // --- the text itself, verse numbers in the margin
  const passage = (ref, open) => {
    const vs = verses(app, ref);
    if (!vs) return null;
    const list = h('ol.verses', vs.map((v) => h('li', { 'data-ref': v.ref }, h('span.vn', { 'aria-hidden': 'true' }, v.ref.split(':')[1]), h('span', v.text))));
    const el = h('details', { open }, h('summary', h('span', longRef(ref)), h('span.fine', vs.length > 1 ? `${vs.length} verses` : '1 verse')), list);
    passages.push({ ref, el });
    return el;
  };
  const text = h('section', h('h3', 'The text'), c.refs.map((r, i) => passage(r, i === 0 && (verses(app, r)?.length ?? 9) <= 5)));
  const extra = h('div'); text.append(extra, h('p.fine', 'World English Bible, public domain.'));

  const sources = c.sources?.length ? h('section', h('h3', 'Sources'), h('ul.sources', c.sources.map((id) => {
    const s = app.sources[id];
    return s && h('li', s.cite, ' ', s.url && h('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer' }, 'Open source'), h('span.fine', `${READ[s.read] ?? ''}${s.note ? `. ${s.note}` : ''}`));
  }))) : null;

  const copyNote = h('span.fine', { role: 'status' });
  const heading = h('h2', { tabIndex: -1 }, c.name);
  const root = h('article.entry',
    h('header', closeButton(app), heading,
      c.original && h('p.original', { lang: 'he-Latn' }, c.original),
      h('p.where-line', `${STRUCTURES[c.structure]}, ${c.group.toLowerCase()}`)),
    h('p.summary', c.summary),
    h(`p.badge.badge-${c.evidence}`, mark(c.evidence, { label: true }), h('span', { stated: 'The form shown follows a verse directly.', inferred: 'The form shown follows from verses, geometry or an ancient source.', conjecture: 'The form shown is a reasoned guess. The text is silent.' }[c.evidence] ?? EVIDENCE[c.evidence]?.hint)),
    variantNote(app, c.id),
    h('div.actions',
      h('button.primary', { type: 'button', onclick: () => app.fly(c.id) }, 'Fly to it'),
      h('button', { type: 'button', onclick: async () => { copyNote.textContent = await app.copyLink(c.id); } }, 'Copy link'),
      h('button', { type: 'button', onclick: async (e) => { const b = e.currentTarget; b.disabled = true; copyNote.textContent = 'Preparing the model'; copyNote.textContent = await app.download(c.id); b.disabled = false; } }, 'Download 3D model'),
      copyNote),
    c.materials && h('section', h('h3', 'Made of'), h('p', c.materials)),
    dims, counts, disputes, text, sources);

  function showVerse(ref) {
    let hit = passages.find((p) => covers(p.ref, ref.replace(/-\d+$/, '')));
    if (!hit) { const el = passage(ref, true); if (!el) return; extra.append(el); hit = passages.at(-1); }
    hit.el.open = true;
    const first = ref.replace(/-\d+$/, '');
    let li = null;
    for (const x of root.querySelectorAll('.verses li')) { const on = covers(ref, x.dataset.ref); x.classList.toggle('hit', on); if (x.dataset.ref === first && hit.el.contains(x)) li = x; }
    (li ?? hit.el).scrollIntoView({ block: 'center', behavior: app.motion() ? 'smooth' : 'auto' });
    if (li) { li.tabIndex = -1; li.focus({ preventScroll: true }); }
  }
  return { root, heading, after: () => verse && showVerse(verse) };
}

/** A verse on its own: read it in place, then choose the items built from it. */
export function versePanel(app, ref, ids) {
  const [, b, c, v] = /^(\w+) (\d+):(\d+)$/.exec(ref), around = [], text = app.scripture[b][c];
  for (let i = +v - 2; i <= +v + 2; i++) { const t = text[i]; if (t) around.push(h(i === +v ? 'li.hit' : 'li', h('span.vn', { 'aria-hidden': 'true' }, String(i)), h('span', t))); }
  const heading = h('h2', { tabIndex: -1 }, longRef(ref));
  return { heading, root: h('article.entry', h('header', closeButton(app), heading, h('p.where-line', 'World English Bible, public domain')),
    h('p.summary', text[v]),
    h('section', h('h3', ids.length ? 'Built from this verse' : 'Not tied to an item'),
      ids.length ? h('ul.items', ids.map((id) => app.byId.get(id)).filter(Boolean).map((x) => itemRow(app, x, { where: true, verse: ref }))) : h('p', 'No item in the model cites this verse.')),
    h('section', h('h3', 'In context'), h('ol.verses', around))) };
}

export const itemRow = (app, c, { where, verse } = {}) => h('li', h('button.item', { type: 'button', 'data-id': c.id, onclick: () => app.open(c.id, { focus: true, verse }) }, mark(c.evidence), h('span', c.name), where && h('span.fine', STRUCTURES[c.structure])));
