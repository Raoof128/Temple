// Small dependency-free search over components and verses. Shared by the page, WebMCP and the MCP server.
import { refLabel, resolveRef, BOOKS } from './schema.js';

const norm = (s) => s.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f’']/g, '').replace(/\blamp stand/g, 'lampstand').replace(/[^a-z0-9:]+/g, ' ').trim();
const stem = (w) => (w.length > 4 ? w.replace(/(ies)$/, 'y').replace(/(es|s)$/, '') : w);
const STOP = new Set(['the', 'of', 'a', 'an', 'and', 'in', 'to', 'for', 'is', 'was', 'what', 'where', 'how', 'show', 'me', 'size', 'big', 'many', 'who', 'did', 'does', 'were', 'tall', 'long', 'wide']);
const near = (a, b) => { // edit distance of at most one
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0, j = 0, e = 0;
  while (i < a.length && j < b.length) { if (a[i] === b[j]) { i++; j++; continue; } if (++e > 1) return false; if (a.length > b.length) i++; else if (b.length > a.length) j++; else { i++; j++; } }
  return e + (a.length - i) + (b.length - j) <= 1;
};

export function createSearch(components, scripture) {
  const docs = components.map((c) => {
    const f = (w, t) => [w, new Set(norm(t).split(' ').map(stem))];
    return { c, name: norm(c.name), alias: (c.aliases ?? []).map(norm), fields: [f(10, c.name), f(7, [...(c.aliases ?? []), c.original ?? ''].join(' ')), f(4, `${c.materials ?? ''} ${c.group}`), f(2, `${c.summary} ${(c.dims ?? []).map((d) => d.label).join(' ')} ${(c.disputes ?? []).map((d) => `${d.question} ${d.chosen}`).join(' ')}`)], refs: new Set(c.refs.flatMap((r) => resolveRef(scripture, r).map((v) => norm(v.ref)))) };
  });
  const verses = Object.entries(scripture).flatMap(([b, cs]) => Object.entries(cs).flatMap(([c, vs]) => Object.entries(vs).map(([v, text]) => ({ ref: `${b} ${c}:${v}`, text, words: new Set(norm(text).split(' ').map(stem)) }))));
  const byRef = new Map();
  for (const d of docs) for (const r of d.refs) byRef.set(r, [...(byRef.get(r) ?? []), d.c.id]);

  const refQuery = (q) => {
    const m = /^([1-3]?\s?[a-z]+)\.?\s+(\d+)(?::(\d+))?/.exec(norm(q).replace(/^(i{1,3})\s+(?=[a-z])/, (_, r) => `${r.length} `).replace(/\bkgs\b/, 'kings').replace(/\bchr\b/, 'chronicles'));
    if (!m) return null;
    const want = m[1].replace(/\s/g, ''), code = Object.entries(BOOKS).find(([k, n]) => k.toLowerCase() === want || norm(n).replace(/ /g, '').startsWith(want));
    return code ? { prefix: m[3] ? `${code[0]} ${m[2]}:${m[3]}` : `${code[0]} ${m[2]}:`, exact: !!m[3] } : null;
  };

  return function search(query, { structure, limit = 12, verseLimit = 8 } = {}) {
    const nq = norm(query);
    if (!nq) return { components: [], verses: [] };
    const rq = refQuery(query);
    if (rq) {
      const vs = verses.filter((v) => (rq.exact ? v.ref === rq.prefix : v.ref.startsWith(rq.prefix))).slice(0, verseLimit);
      const hit = (d) => [...d.refs].filter((r) => (rq.exact ? r === norm(rq.prefix) : r.startsWith(norm(rq.prefix)))).length;
      const cs = docs.map((d) => ({ d, s: hit(d) })).filter((x) => x.s && (!structure || x.d.c.structure === structure)).sort((a, b) => b.s - a.s).slice(0, limit);
      return { components: cs.map((x) => ({ ...brief(x.d.c), score: x.s })), verses: vs.map(vout) };
    }
    const words = nq.split(' ').filter((w) => !STOP.has(w)).map(stem);
    const score = (d) => {
      let s = 0, matched = 0;
      for (const w of words) {
        let best = 0;
        for (const [wt, set] of d.fields) for (const t of set) { const k = t === w ? 1 : w.length > 2 && t.startsWith(w) ? 0.7 : w.length > 4 && near(t, w) ? 0.45 : 0; if (k * wt > best) best = k * wt; }
        if (best) matched++; s += best;
      }
      if (d.name === nq || d.alias.includes(nq)) s += 30;
      const named = d.name.split(' ').map(stem); s += 3 * words.filter((w) => named.includes(w)).length / named.length; // ties go to the closer name
      return matched === words.length ? s : matched ? s * 0.25 * (matched / words.length) : 0;
    };
    const cs = docs.map((d) => ({ d, s: score(d) })).filter((x) => x.s > 0 && (!structure || x.d.c.structure === structure)).sort((a, b) => b.s - a.s);
    const top = cs[0]?.s ?? 0;
    const vs = words.length ? verses.filter((v) => words.every((w) => v.words.has(w) || (w.length > 3 && [...v.words].some((t) => t.startsWith(w))))).slice(0, verseLimit) : [];
    return { components: cs.filter((x) => x.s >= top * 0.12).slice(0, limit).map((x) => ({ ...brief(x.d.c), score: +x.s.toFixed(1) })), verses: vs.map(vout) };
  };
  function brief(c) { return { id: c.id, name: c.name, structure: c.structure, group: c.group, evidence: c.evidence, summary: c.summary }; }
  function vout(v) { return { ref: v.ref, label: refLabel(v.ref), text: v.text, components: byRef.get(norm(v.ref)) ?? [] }; }
}
