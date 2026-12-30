// Writes exports/dims.json: every stated size that is tied to a part, for scripts/verify_blender.py.
// Carries claims only, no measurements, so the Blender check stays independent.
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { CUBITS } from '../src/core/schema.js';
import { components } from '../src/data/index.js';

const NOT_EXPORTED = ['tab.camp', 'tab.standards']; // export_glb.mjs leaves these out unless asked
const dims = components.filter((c) => !NOT_EXPORTED.includes(c.id)).flatMap((c) => (c.dims ?? [])
  .filter((d) => d.basis === 'stated' && d.measure)
  .map((d) => ({ structure: c.structure, id: c.id, label: d.label, ref: d.ref, cubits: d.cubits, tol: 0.005, ...d.measure, part: [].concat(d.measure.part) })));
const out = resolve(import.meta.dirname, '../exports');
mkdirSync(out, { recursive: true });
writeFileSync(`${out}/dims.json`, JSON.stringify({ cubits: Object.fromEntries(Object.entries(CUBITS).map(([k, v]) => [k, v.m])), dims }, null, 1));
console.log(`${out}/dims.json  ${dims.length} stated sizes`);
