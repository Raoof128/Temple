// Small DOM helpers and the shared typographic pieces: evidence marks, verse links, numbers.
import { BOOKS, EVIDENCE, refLabel } from '../core/schema.js';

/** h('button.primary', { onclick, 'aria-label': '...' }, 'text', node, [nodes]) */
export function h(sel, props = {}, ...kids) {
  if (props === null || typeof props !== 'object' || props.nodeType || Array.isArray(props)) { kids.unshift(props); props = {}; }
  const [tag, ...cls] = sel.split('.');
  const el = document.createElement(tag || 'div');
  if (cls.length) el.className = cls.join(' ');
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (['value', 'checked', 'htmlFor', 'open', 'hidden', 'textContent', 'tabIndex'].includes(k)) el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat(9).filter((c) => c !== null && c !== undefined && c !== false && c !== ''));
  return el;
}

const PATHS = {
  list: 'M4 6h1M4 12h1M4 18h1M9 6h11M9 12h11M9 18h11',
  walk: 'M5 21V9.5L12 4l7 5.5V21M9.5 21v-7h5v7',
  feet: 'M12 3v18M3 12h18M12 3l-2.5 2.5M12 3l2.5 2.5M12 21l-2.5-2.5M12 21l2.5-2.5M3 12l2.5-2.5M3 12l2.5 2.5M21 12l-2.5-2.5M21 12l-2.5 2.5',
  view: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.8v4.4M9 14.8v4.4',
  eye: 'M12 21s-6.5-6.2-6.5-11a6.5 6.5 0 0 1 13 0c0 4.8-6.5 11-6.5 11M12 7.7a2.3 2.3 0 1 0 0 4.6 2.3 2.3 0 0 0 0-4.6',
  close: 'M6 6l12 12M18 6L6 18',
  search: 'M10.5 4a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13M15.5 15.5L20 20',
  grip: 'M8 14l4-4 4 4',
};
const svg = (inner, cls, box = 24) => {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('viewBox', `0 0 ${box} ${box}`); s.setAttribute('class', cls); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
  s.innerHTML = inner;
  return s;
};
export const icon = (name) => svg(`<path d="${PATHS[name]}"/>`, 'icon');

// Three marks that differ in outline and fill, so colour is never needed to tell them apart.
const MARKS = { stated: '<circle cx="6" cy="6" r="4.4"/>', inferred: '<path d="M6 1.2 11 10.4H1z"/>', conjecture: '<path d="M6 1.3 10.7 6 6 10.7 1.3 6z"/>' };
export const mark = (level, { label = false } = {}) => {
  const e = EVIDENCE[level] ?? EVIDENCE.conjecture;
  return h(`span.ev.ev-${level}`, { title: `${e.label}: ${e.hint}` }, svg(MARKS[level] ?? MARKS.conjecture, 'ev-mark', 12), label ? h('span', e.label) : h('span.vh', e.label));
};

const SHORT = { EXO: 'Exod', LEV: 'Lev', NUM: 'Num', '1KI': '1 Kgs', '2KI': '2 Kgs', '1CH': '1 Chr', '2CH': '2 Chr', JER: 'Jer', EZK: 'Ezek', HEB: 'Heb' };
export const shortRef = (ref) => ref.replace(/^(\w+)/, (b) => SHORT[b] ?? BOOKS[b] ?? b).replace('-', '–');
export const longRef = (ref) => refLabel(ref).replace(/(\d)-(\d)/, '$1–$2');

const FRACTIONS = { 0.25: '¼', 0.5: '½', 0.75: '¾' };
export const cubits = (n) => {
  if (typeof n !== 'number') return String(n ?? '');
  const whole = Math.floor(n), f = FRACTIONS[+(n - whole).toFixed(3)];
  if (f) return `${whole || ''}${f}`;
  return (+n.toFixed(2)).toLocaleString('en-AU');
};
export const metres = (n, m, square) => {
  if (typeof n !== 'number') return '';
  const v = n * (square ? m * m : m);
  return v.toLocaleString('en-AU', { minimumFractionDigits: v < 10 ? 2 : 1, maximumFractionDigits: v < 10 ? 2 : 1 });
};

export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const isSheet = () => matchMedia('(max-width: 640px), (max-width: 1000px) and (orientation: portrait)').matches;
export const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* sandboxed: nothing is remembered */ } },
};
