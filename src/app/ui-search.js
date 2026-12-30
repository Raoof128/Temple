// Search: a combobox over components and verses. Results are grouped, keyboard driven and announced.
import { h, icon, longRef, mark } from './ui-dom.js';

const EXAMPLES = { tabernacle: ['ark of the covenant', 'boards', 'blue purple scarlet', 'Exodus 26:14'], temple: ['molten sea', 'boaz', 'cherubim', '1 Kings 6:20'] };
export const STRUCTURES = { tabernacle: 'Tabernacle', temple: 'Temple' };

/** Splits text around the query words so matches can be marked. */
function marked(text, query) {
  const words = query.toLowerCase().match(/[a-z]{3,}/g);
  if (!words) return [text];
  return text.split(new RegExp(`(\\b(?:${words.join('|')})\\w*)`, 'gi')).map((s, i) => (i % 2 ? h('mark', s) : s));
}

export function createSearchBox(app) {
  const list = h('div.results', { id: 'results', role: 'listbox', 'aria-label': 'Search results', hidden: true });
  const input = h('input', {
    id: 'search-input', type: 'search', role: 'combobox', autocomplete: 'off', autocapitalize: 'off', spellcheck: 'false', enterkeyhint: 'search',
    placeholder: 'Search an item or a verse', 'aria-label': 'Search items and verses', 'aria-controls': 'results', 'aria-expanded': 'false', 'aria-autocomplete': 'list',
  });
  const root = h('div.search', { role: 'search' }, icon('search'), input, h('kbd', { 'aria-hidden': 'true' }, '/'), list);
  let options = [], active = -1, announceTimer;

  const setActive = (i) => {
    options[active]?.el.setAttribute('aria-selected', 'false');
    active = i;
    const o = options[i];
    if (!o) return input.removeAttribute('aria-activedescendant');
    o.el.setAttribute('aria-selected', 'true');
    input.setAttribute('aria-activedescendant', o.el.id);
    o.el.scrollIntoView({ block: 'nearest' });
  };
  const option = (run, ...kids) => {
    const i = options.length;
    const el = h('div.option', { role: 'option', id: `opt-${i}`, 'aria-selected': 'false', onclick: () => { setActive(i); choose(); }, onpointermove: () => active !== i && setActive(i) }, kids);
    options.push({ el, run });
    return el;
  };
  const show = (nodes) => { list.replaceChildren(...nodes); list.hidden = false; input.setAttribute('aria-expanded', 'true'); list.scrollTop = 0; };
  const hide = () => { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); active = -1; };
  const choose = () => {
    const o = options[active] ?? options[0];
    if (!o) return;
    if (o.keep) return o.run();
    hide(); input.blur(); o.run();
  };
  const announce = (text) => { clearTimeout(announceTimer); announceTimer = setTimeout(() => app.say(text), 500); };

  function render() {
    const q = input.value.trim(), here = app.structure;
    options = []; active = -1;
    if (!q) {
      const ex = EXAMPLES[here].map((t) => { const el = option(() => { input.value = t; render(); }, t); options.at(-1).keep = true; return el; });
      return show([h('div', { role: 'group', 'aria-label': 'Try one of these' }, h('p.group', { 'aria-hidden': 'true' }, 'Try'), h('div.examples', ex))]);
    }
    const found = app.search(q, { limit: 14, verseLimit: 8 });
    // ties between the two buildings go to the one being viewed
    const things = found.components.map((c, i) => ({ c, s: (c.score ?? 1) * (c.structure === here ? 1.15 : 1), i })).sort((a, b) => b.s - a.s || a.i - b.i).map((x) => x.c);
    const nodes = [];
    if (things.length) nodes.push(h('div', { role: 'group', 'aria-label': 'Things' }, h('p.group', { 'aria-hidden': 'true' }, 'Things'),
      things.map((c) => option(() => app.open(c.id, { focus: true }), h('span.opt-name', mark(c.evidence), h('span', marked(c.name, q))), h(`span.where.where-${c.structure}`, STRUCTURES[c.structure]), h('span.opt-sub', c.summary)))));
    if (found.verses.length) nodes.push(h('div', { role: 'group', 'aria-label': 'Verses' }, h('p.group', { 'aria-hidden': 'true' }, 'Verses'),
      found.verses.map((v) => {
        const names = [...new Set(v.components.map((id) => app.byId.get(id)?.name).filter(Boolean))];
        return option(() => app.openVerse(v.ref, { focus: true }), h('span.opt-name', longRef(v.ref)), h('span.opt-verse', marked(v.text, q)),
          h('span.opt-sub', names.length ? `Used for: ${names.slice(0, 4).join(', ')}${names.length > 4 ? ` and ${names.length - 4} more` : ''}` : 'Not tied to a modelled item'));
      })));
    if (!nodes.length) nodes.push(h('p.none', `Nothing matches “${q}”. Try a plain word such as “laver”, or a reference such as “Exodus 30”.`));
    show(nodes);
    if (options.length) setActive(0);
    announce(options.length ? `${things.length} things and ${found.verses.length} verses` : 'No results');
  }

  input.addEventListener('input', render);
  input.addEventListener('focus', render);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (list.hidden) return render();
      if (options.length) setActive((active + (e.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length);
    } else if (e.key === 'Enter') { e.preventDefault(); if (list.hidden) render(); else choose(); }
    else if (e.key === 'Escape') {
      e.preventDefault(); e.stopPropagation();
      if (!list.hidden && input.value) { input.value = ''; render(); } else { hide(); input.blur(); }
    } else if (e.key === 'Tab') hide();
  });
  list.addEventListener('pointerdown', (e) => { if (e.pointerType === 'mouse') e.preventDefault(); }); // keep focus in the field
  document.addEventListener('pointerdown', (e) => { if (!root.contains(e.target)) hide(); });
  // the on-screen keyboard shrinks the visual viewport only
  const vv = window.visualViewport;
  const fit = () => document.documentElement.style.setProperty('--vvh', `${Math.round(vv?.height ?? innerHeight)}px`);
  vv?.addEventListener('resize', fit); fit();
  return { root, focus: () => { input.focus(); input.select(); }, setQuery: (q) => { input.value = q; input.focus(); render(); } };
}
