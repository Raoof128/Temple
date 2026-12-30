#!/usr/bin/env node
// Read-only MCP server over stdio for the Tabernacle and Temple model: search, verses and live measurements.
// No network, no shell, no file writes. stdout belongs to the protocol, so everything else goes to stderr.
import { readFileSync } from 'node:fs';
import { McpServer } from '@modelcontextprotocol/server';
import { serveStdio } from '@modelcontextprotocol/server/stdio';
import * as z from 'zod/v4';
import { byId, components, sources } from '../src/data/index.js';
import { BOOKS, CUBITS, EVIDENCE, GROUPS, refLabel, resolveRef } from '../src/core/schema.js';
import { count, findComponent, measure, verifyEntry } from '../src/core/measure.js';
import { createSearch } from '../src/core/search.js';
import { createMaterials } from '../src/model/materials.js';
import { buildTabernacle } from '../src/model/tabernacle.js';
import { buildTemple } from '../src/model/temple.js';

console.log = console.error;
const scripture = JSON.parse(readFileSync(new URL('../data/scripture.json', import.meta.url), 'utf8'));
const search = createSearch(components, scripture);

const builders = { tabernacle: buildTabernacle, temple: buildTemple }, built = {};
const model = (structure) => (built[structure] ??= builders[structure](createMaterials()).root); // built on first use
const round = (v, d = 3) => +v.toFixed(d);
const inMetres = (cubits, power = 1) => Object.fromEntries(Object.entries(CUBITS).map(([k, c]) => [k, round(cubits * c.m ** power)]));

class Problem extends Error {} // a mistake the caller can fix, reported as a tool error

function distance(a, b) {
  const row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) for (let j = 1, diag = row[0]++; j <= b.length; j++) { const t = row[j]; row[j] = Math.min(t + 1, row[j - 1] + 1, diag + (a[i - 1] !== b[j - 1])); diag = t; }
  return row[b.length];
}
function entry(id) {
  const key = id.trim(), hit = byId.get(key) ?? byId.get(key.toLowerCase());
  if (hit) return hit;
  const words = key.replace(/^(tab|tmp)\./, '').replace(/([a-z])([A-Z])/g, '$1 $2');
  const close = [...new Set([...search(words, { limit: 4 }).components.map((c) => c.id), ...[...byId.keys()].filter((k) => distance(k.toLowerCase(), key.toLowerCase()) <= 3)])].slice(0, 6);
  throw new Problem(`No component '${key}'. ${close.length ? `Close matches: ${close.map((k) => `${k} (${byId.get(k).name})`).join(', ')}.` : 'Use search_sanctuary or list_components to find an id.'}`);
}
function parts(c) {
  const out = new Set();
  findComponent(model(c.structure), c.id)?.traverse((o) => { if (o.isMesh) out.add(o.userData.part); });
  return [...out];
}
function verses(ref) {
  try { return resolveRef(scripture, ref); } catch (e) { throw new Problem(e.message); }
}
/** Accepts 'EXO 25:10-22', '1 Kings 7:23' or a whole chapter, 'Exodus 26'. */
function passage(ref) {
  const m = /^\s*([1-3]?\s*[a-z]+)\.?\s+(\d{1,3})(?:\s*:\s*(\d{1,3})(?:\s*[-\u2013]\s*(\d{1,3}))?)?\s*$/i.exec(ref);
  if (!m) throw new Problem(`Cannot read '${ref}' as a reference. Use a form like EXO 25:10-22, 1 Kings 7:23 or Exodus 26.`);
  const want = m[1].replace(/\s/g, '').toLowerCase();
  const code = Object.keys(BOOKS).find((k) => k.toLowerCase() === want) ?? Object.keys(BOOKS).find((k) => want.length > 2 && BOOKS[k].replace(/\s/g, '').toLowerCase().startsWith(want));
  if (!code) throw new Problem(`Book '${m[1]}' is not in this collection. Available: ${Object.values(BOOKS).join(', ')}.`);
  const chapter = scripture[code]?.[m[2]];
  if (!chapter) throw new Problem(`${BOOKS[code]} ${m[2]} is not in this collection. Chapters held: ${Object.keys(scripture[code] ?? {}).join(', ')}.`);
  const last = Object.keys(chapter).length, from = m[3] ? +m[3] : 1, to = m[3] ? +(m[4] ?? m[3]) : last;
  if (from < 1 || from > to || to > last) throw new Problem(`${BOOKS[code]} ${m[2]} has verses 1 to ${last}.`);
  return `${code} ${m[2]}:${from}${to > from ? `-${to}` : ''}`;
}
const citing = (ref) => components.filter((c) => c.refs.some((r) => verses(r).some((v) => v.ref === ref))).map((c) => c.id);
const claim = (d) => ({ label: d.label, ...(d.cubits !== undefined ? { cubits: d.cubits, metres: inMetres(d.cubits, d.measure?.axis === 'area' ? 2 : 1) } : { count: d.n }), basis: d.basis, ref: d.ref, note: d.note });
const row = (c) => ({ id: c.id, name: c.name, structure: c.structure, group: c.group, evidence: c.evidence, summary: c.summary });
function overall(c) {
  const part = parts(c);
  return Object.fromEntries([['x', 'x'], ['height', 'y'], ['z', 'z']].map(([k, axis]) => [k, round(measure(model(c.structure), c.id, { part, axis }))]));
}

const reply = (data) => ({ content: [{ type: 'text', text: JSON.stringify(data, null, 1) }], structuredContent: data });
const id = z.string().min(1).max(80).describe("Component id such as 'tab.ark' or 'tmp.sea'");
const structure = z.enum(['tabernacle', 'temple']).optional().describe('Limit to one structure');

const tools = {
  search_sanctuary: {
    title: 'Search the sanctuary',
    description: 'Find parts of the Tabernacle or Solomon\'s Temple and the verses about them. Accepts plain words, Hebrew terms in Latin letters, older English names, small misspellings, or a reference such as EXO 25:10. Start here to get component ids.',
    input: { query: z.string().trim().min(1).max(200).describe('Words or a verse reference'), structure, limit: z.number().int().min(1).max(50).default(10).describe('Most components to return') },
    run: ({ query, structure, limit }) => { const r = search(query, { structure, limit }); return { query, components: r.components, verses: r.verses }; },
  },
  get_component: {
    title: 'Get one component',
    description: 'Everything recorded about one component: summary, materials, evidence level, sizes in cubits and in metres for both cubits, counts, disputed points, full verse texts and sources. Each size says whether a verse states it, it is inferred, or it is conjecture.',
    input: { id },
    run: ({ id }) => {
      const c = entry(id);
      return { ...c, evidenceMeaning: EVIDENCE[c.evidence]?.hint, dims: (c.dims ?? []).map(claim), counts: (c.counts ?? []).map(claim), parts: parts(c), verses: c.refs.flatMap(verses), sources: (c.sources ?? []).map((s) => ({ id: s, ...sources[s] })) };
    },
  },
  list_components: {
    title: 'List components',
    description: `List components, optionally by structure, group (${GROUPS.join(', ')}) or evidence level of the modelled form.`,
    input: { structure, group: z.enum(GROUPS).optional(), evidence: z.enum(Object.keys(EVIDENCE)).optional() },
    run: ({ structure, group, evidence }) => { const list = components.filter((c) => (!structure || c.structure === structure) && (!group || c.group === group) && (!evidence || c.evidence === evidence)).map(row); return { total: list.length, components: list }; },
  },
  read_passage: {
    title: 'Read a passage',
    description: 'Read verses from the World English Bible (public domain) that this project cites, with the components that depend on each verse. Accepts EXO 25:10-22, 1 Kings 7:23, or a whole chapter such as Exodus 26. Only the chapters about the sanctuaries are held.',
    input: { ref: z.string().min(3).max(60).describe('Reference, for example 1KI 7:23-26') },
    run: ({ ref }) => { const r = passage(ref); return { ref: r, label: refLabel(r), translation: 'World English Bible', verses: verses(r).map((v) => ({ ...v, components: citing(v.ref) })) }; },
  },
  measure_component: {
    title: 'Measure the model',
    description: 'Measure a named part on the finished 3D geometry, not the recorded claim. Axes are the component\'s own: y is height; x and z are horizontal. For a structure-wide component x is north-south and z is east-west. area is sheet area, girth is the circumference at half height. Returns the number of copies too.',
    input: { id, part: z.string().min(1).max(60).describe('Part name, as listed by get_component'), axis: z.enum(['x', 'y', 'z', 'area', 'girth']), each: z.boolean().default(false).describe('Measure one copy of a repeated part instead of all together') },
    run: ({ id, part, axis, each }) => {
      const c = entry(id), known = parts(c);
      if (!known.includes(part)) throw new Problem(`${c.id} has no part '${part}'. Parts: ${known.join(', ') || 'none built'}.`);
      const v = measure(model(c.structure), c.id, { part, axis, each });
      return { id: c.id, part, axis, each, cubits: round(v, 4), metres: inMetres(v, axis === 'area' ? 2 : 1), unit: axis === 'area' ? 'square' : 'length', copies: count(model(c.structure), c.id, part), units: count(model(c.structure), c.id, '@unit') || 1 };
    },
  },
  compare_components: {
    title: 'Compare two components',
    description: 'Put two components side by side, for example tab.altar and tmp.altar: overall built size, recorded sizes that share a label with their ratio, counts, materials, evidence and verses in common.',
    input: { a: id, b: id },
    run: ({ a, b }) => {
      const [p, q] = [entry(a), entry(b)], side = (c) => ({ ...row(c), materials: c.materials, builtSizeCubits: overall(c) });
      const pair = (k, f) => (p[k] ?? []).flatMap((d) => (q[k] ?? []).filter((e) => e.label.toLowerCase() === d.label.toLowerCase()).map((e) => ({ label: d.label, a: d[f], b: e[f], ratio: round(e[f] / d[f]) })));
      const refs = (c) => new Set(c.refs.flatMap(verses).map((v) => v.ref)), other = refs(q);
      return { a: side(p), b: side(q), sizesInCubits: pair('dims', 'cubits'), counts: pair('counts', 'n'), sharedVerses: [...refs(p)].filter((r) => other.has(r)) };
    },
  },
  verify_component: {
    title: 'Verify a component',
    description: 'Check every recorded size and count of a component against the finished geometry. ok is true or false, or null when a claim is not tied to a part. This proves the model matches the record, not that a conjecture is historically right.',
    input: { id },
    run: ({ id }) => {
      const c = entry(id), rows = verifyEntry(model(c.structure), c).map((r) => ({ label: r.label, claimed: r.want, measured: r.got === null ? null : round(r.got, 4), ok: r.ok, basis: r.basis, ref: r.ref }));
      return { id: c.id, passed: rows.every((r) => r.ok !== false), checked: rows.filter((r) => r.ok !== null).length, failed: rows.filter((r) => r.ok === false).length, rows };
    },
  },
};

function createServer() {
  const server = new McpServer({ name: 'sanctuary', version: '0.1.0' }, { instructions: 'Verse-cited 3D reconstruction of the Tabernacle and Solomon\'s Temple. Sizes are in cubits. Always pass on whether a fact is stated, inferred or conjecture.' });
  for (const [name, t] of Object.entries(tools)) server.registerTool(name, {
    title: t.title, description: t.description, inputSchema: z.object(t.input),
    annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false },
  }, async (args) => {
    try { return reply(t.run(args)); } catch (e) {
      if (!(e instanceof Problem)) console.error(e);
      return { isError: true, content: [{ type: 'text', text: e instanceof Problem ? e.message : `${name} failed: ${e.message}` }] };
    }
  });
  return server;
}

serveStdio(createServer, { onerror: (e) => console.error(e) });
console.error(`sanctuary MCP server ready: ${components.length} components`);
