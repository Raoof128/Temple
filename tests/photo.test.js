// The lists of rendered views agree with the picture files, and every large picture has a usual and a small one beside it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';

const at = (f) => new URL(`../public/photo/${f}`, import.meta.url), json = (f) => JSON.parse(readFileSync(at(f))), files = new Set(readdirSync(at('')));
/** Width and height from the header of a lossy WebP file. */
const size = (f) => { const b = readFileSync(at(f)); assert.equal(b.toString('latin1', 8, 12), 'WEBP', f); const i = b.indexOf('VP8 '); return [b.readUInt16LE(i + 14) & 0x3fff, b.readUInt16LE(i + 16) & 0x3fff]; };
const names = Object.entries(json('index.json')).flatMap(([id, times]) => times.map((t) => (t === 'day' ? id : `${id}-${t}`)));

test('every listed view has its usual and its small picture', () => { for (const n of names) { assert.deepEqual(size(`${n}.webp`), [4096, 2048], n); assert.deepEqual(size(`${n}-small.webp`), [1536, 768], n); } });

test('large pictures are listed, twice as wide and not too heavy', () => {
  const large = json('large.json'); assert.deepEqual([...files].filter((f) => f.endsWith('-large.webp')).sort(), large.map((n) => `${n}-large.webp`).sort());
  for (const n of large) { assert.ok(names.includes(n), n); assert.deepEqual(size(`${n}-large.webp`), [8192, 4096], n); assert.ok(statSync(at(`${n}-large.webp`)).size < 5.5e6, n); }
});
