import test from 'node:test';
import assert from 'node:assert/strict';
import { components, sources } from '../src/data/index.js';
import { EVIDENCE, GROUPS, resolveRef } from '../src/core/schema.js';
import { verifyEntry } from '../src/core/measure.js';
import { componentIds, rootOf, scripture } from './helpers.js';
import { numbersIn, singular } from './numbers.js';

const bad = (list) => assert.equal(list.length, 0, `\n  ${list.join('\n  ')}`);

test('every built component has a registry entry, and every entry is built', () => {
  const built = new Set([...componentIds(rootOf('tab.')), ...componentIds(rootOf('tmp.'))]), known = components.map((c) => c.id);
  bad([
    ...[...built].filter((id) => !known.includes(id)).map((id) => `built but not in the registry: ${id}`),
    ...known.filter((id) => !built.has(id)).map((id) => `in the registry but not built: ${id}`),
    ...known.filter((id, i) => known.indexOf(id) !== i).map((id) => `duplicate id: ${id}`),
  ]);
});

test('registry entries follow the schema', () => {
  const out = [], ref = (id, r) => { try { resolveRef(scripture, r); } catch (e) { out.push(`${id}: ${e.message}`); } };
  for (const c of components) {
    const say = (m) => out.push(`${c.id ?? '?'}: ${m}`);
    for (const k of ['id', 'structure', 'name', 'group', 'summary', 'evidence']) if (typeof c[k] !== 'string' || !c[k]) say(`missing ${k}`);
    if (!['tabernacle', 'temple'].includes(c.structure)) say(`structure ${c.structure}`);
    if (c.id?.slice(0, 4) !== { tabernacle: 'tab.', temple: 'tmp.' }[c.structure]) say('id prefix does not match structure');
    if (!GROUPS.includes(c.group)) say(`unknown group ${c.group}`);
    if (!EVIDENCE[c.evidence]) say(`unknown evidence ${c.evidence}`);
    if (!c.refs?.length) say('no refs');
    for (const r of c.refs ?? []) ref(c.id, r);
    for (const s of c.sources ?? []) if (!Object.hasOwn(sources, s)) say(`unknown source ${s}`);
    for (const d of c.disputes ?? []) if (!d.question || !d.chosen || !d.others?.length || !d.why) say(`incomplete dispute: ${d.question}`);
    for (const d of [...(c.dims ?? []), ...(c.counts ?? [])]) {
      const isCount = 'n' in d;
      if (!d.label) say('claim without a label');
      if (!(isCount ? Number.isInteger(d.n) && d.n > 0 : d.cubits > 0)) say(`${d.label}: bad value`);
      if (!EVIDENCE[d.basis]) say(`${d.label}: unknown basis ${d.basis}`);
      if (d.basis === 'stated' && !d.ref) say(`${d.label}: stated without a ref`);
      if (['inferred', 'conjecture'].includes(d.basis) && !d.note) say(`${d.label}: ${d.basis} without a note`);
      if (d.ref) ref(c.id, d.ref);
      if (isCount && !d.part) say(`${d.label}: count without a part`);
      if (d.measure && (!d.measure.part || !['x', 'y', 'z', 'area', 'girth'].includes(d.measure.axis))) say(`${d.label}: bad measure`);
      if (d.measure?.tol > 0.05) say(`${d.label}: tolerance ${d.measure.tol} is too loose to prove anything`);
    }
  }
  bad(out);
});

test('no em dashes or broken characters in registry text', () => {
  const out = [], walk = (o, path) => { if (typeof o === 'string') { if (/[\u2014\u2015\ufffd\u25a1]/.test(o)) out.push(`${path}: ${o}`); } else if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) walk(v, `${path}.${k}`); };
  for (const c of components) walk(c, c.id);
  walk(sources, 'sources');
  bad(out);
});

test('claims match the finished geometry', async (t) => {
  for (const c of components) await t.test(c.id, (s) => {
    const rows = verifyEntry(rootOf(c.id), c);
    bad(rows.filter((r) => r.ok === false).map((r) => `${r.label}: claimed ${r.want}, built ${+r.got.toFixed(4)} (${r.basis}${r.ref ? `, ${r.ref}` : ''})`));
    for (const r of rows.filter((r) => r.ok === null)) s.diagnostic(`${c.id} / ${r.label}: not tied to any geometry`);
    if (!rows.length) s.diagnostic(`${c.id}: no measurable claims`);
  });
});

test('the verse number reader is strict', () => {
  const read = (t) => [...numbersIn(t)].map((n) => +n.toFixed(4));
  for (const [t, want] of [['two and a half cubits, its width a cubit and a half', [2.5, 1.5]], ['twenty-eight cubits', [28]], ['one hundred twenty', [120]], ['a hundred', [100]], ['six hundred three thousand five hundred fifty', [603550]],
    ['a cubit and half a cubit', [1.5]], ['half a cubit', [0.5]], ['four fingers', [0.1667]], ['a hand width thick', [0.1667]], ['three north, three west', [3]], ['a cubit and a hand width', [1.1667]], ['a piece of its handiwork', []]]) assert.deepEqual(read(t), want, t);
  assert.ok(singular('Solomon had made a bronze platform', 'Platform'));
  assert.ok(!singular('five cubits long; and a man set the platform', 'Course of beams'));
});

test('stated numbers appear in the verse they cite', async (t) => {
  for (const c of components) {
    const claims = [...(c.dims ?? []), ...(c.counts ?? [])].filter((d) => d.basis === 'stated' && d.ref);
    if (claims.length) await t.test(c.id, (s) => {
      const out = [];
      for (const d of claims) {
        const want = d.cubits ?? d.n, text = resolveRef(scripture, d.ref).map((v) => v.text).join(' '), found = numbersIn(text);
        if ([...found].some((x) => Math.abs(x - want) < 0.005)) continue;
        if (d.n === 1 && singular(text, d.label)) continue;
        if (!found.size) s.diagnostic(`SKIPPED ${c.id} / ${d.label}: no number words found in ${d.ref}, check ${want} by eye`);
        else out.push(`${d.label}: claims ${want} is stated in ${d.ref}, but the verse says ${[...found].join(', ')}`);
      }
      bad(out);
    });
  }
});
