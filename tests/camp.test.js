// The camp in the page: built tents at the measured places, ways between them, and a crowd that keeps its distance from the sanctuary.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';

const at = (f) => new URL(`../public/assets/${f}`, import.meta.url), camp = JSON.parse(readFileSync(at('camp/camp.json'))), crowd = JSON.parse(readFileSync(at('crowd/index.json')));
const inside = (c, x, z, r = 0) => { const turn = Math.sign((c[1][0] - c[0][0]) * (c[2][1] - c[1][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[1][0])); return c.every(([ax, az], i) => { const [bx, bz] = c[(i + 1) % c.length]; return (turn * ((bx - ax) * (z - az) - (bz - az) * (x - ax))) / Math.hypot(bx - ax, bz - az) > r; }); };
/** Every place a walker may take, from edge to edge of each way. */
function* places() { for (const { points, half, kind } of camp.paths) for (let i = 1; i < points.length; i++) { const [a, b] = [points[i - 1], points[i]], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L) for (let s = 0; s <= L; s += 1) for (const v of [-half, 0, half]) yield [a[0] + ((b[0] - a[0]) * s + (b[1] - a[1]) * v) / L, a[1] + ((b[1] - a[1]) * s - (b[0] - a[0]) * v) / L, kind]; } }

test('the camp says what Numbers gives and what is invented', () => { assert.match(camp.note, /Reconstruction/); assert.match(camp.note, /Numbers/); assert.match(camp.note, /invented/); assert.match(camp.note, /sample/); });

test('the crowd and the flocks stay at a distance from the court', () => { // the court reaches x 25 and z 50; Numbers 2:2
  const far = (x, z) => Math.abs(x) > 30 || Math.abs(z) > 55;
  for (const [x, z, kind] of places()) assert.ok(far(x, z), `the ${kind} comes to ${x.toFixed(1)}, ${z.toFixed(1)}`);
  for (const [x, z, , who] of [...camp.posts, ...camp.tethers]) assert.ok(far(x, z), `a ${who} stands at ${x}, ${z}`);
});

test('nobody walks or stands in a tent', () => {
  for (const [x, z, kind] of places()) assert.ok(!camp.blocks.some((c) => inside(c, x, z, 0.05)), `the ${kind} at ${x.toFixed(1)}, ${z.toFixed(1)} runs into a tent`);
  for (const [x, z, , who] of camp.posts) assert.ok(!camp.blocks.some((c) => inside(c, x, z, 0.1)), `a ${who} stands in a tent at ${x}, ${z}`);
});

test('all tents of the measured model are there, and twelve standards on four sides', () => {
  const count = (k) => camp.kinds.filter((q) => q.id.startsWith(k)).reduce((s, q) => s + q.places.length, 0); assert.equal(count('tent'), 433); assert.equal(camp.blocks.length, count('tent') + count('goods'));
  for (const side of ['east', 'south', 'west', 'north']) { const mine = camp.banners.filter((b) => b[3] === side); assert.equal(mine.length, 3); assert.equal(mine.filter((b) => b[2] > 1).length, 1, 'one leading standard'); for (const [x, z] of mine) assert.ok({ east: z > 100, west: z < -100, north: x > 90, south: x < -90 }[side], `${side} at ${x}, ${z}`); }
});

test('no harvest baskets in the wilderness, and everyone who stands has a figure', () => { assert.equal(camp.dry, true); const ids = new Set(crowd.people.filter((p) => p.stands).map((p) => p.id)); for (const [, , , who] of camp.posts) assert.ok(ids.has(who), who); for (const [, , , who] of camp.tethers) assert.ok(ids.has(`${who}_rest`), who); });

test('the camp is light, and its data are whole', () => {
  const size = statSync(at('camp/camp.bin')).size; assert.ok(size < 2.5e6, `${size} bytes`); const bin = readFileSync(at('camp/camp.bin')), b = bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.length);
  for (const k of camp.kinds) { assert.equal(k.lods.length, 3); k.lods.forEach((l, i) => { assert.ok(l.triangles <= [4600, 1800, 260][i], `${k.id} ${i}: ${l.triangles}`); const idx = new Uint16Array(b, l.index, l.triangles * 3); assert.ok(idx.every((v) => v < l.points), `${k.id} points past its end`); assert.ok(new Float32Array(b, l.position, l.points * 3).every(Number.isFinite)); }); }
  const g = camp.ground, h = new Int16Array(b, g.at, g.nx * g.nz); assert.ok(h.every((v) => Math.abs(v * g.scale) < 1.5), 'the floor of the valley is almost flat'); assert.equal(g.cover + g.nx * g.nz, size);
});
