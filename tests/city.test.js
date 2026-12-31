// The invented city and its walkers: the data must fit together, and the crowd must keep out of the holy place and the houses.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';

const at = (f) => new URL(`../public/assets/${f}`, import.meta.url), city = JSON.parse(readFileSync(at('city/city.json'))), crowd = JSON.parse(readFileSync(at('crowd/index.json')));
const inside = (c, x, z, r = 0) => { const turn = Math.sign((c[1][0] - c[0][0]) * (c[2][1] - c[1][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[1][0])); return c.every(([ax, az], i) => { const [bx, bz] = c[(i + 1) % c.length]; return (turn * ((bx - ax) * (z - az) - (bz - az) * (x - ax))) / Math.hypot(bx - ax, bz - az) > r; }); };
/** Every place a walker may take, from edge to edge of each way. */
function* places() { for (const { points, half, kind } of city.paths) for (let i = 1; i < points.length; i++) { const [a, b] = [points[i - 1], points[i]], L = Math.hypot(b[0] - a[0], b[1] - a[1]); for (let s = 0; s <= L; s += 1) for (const v of [-half, 0, half]) yield [a[0] + ((b[0] - a[0]) * s + (b[1] - a[1]) * v) / L, a[1] + ((b[1] - a[1]) * s - (b[0] - a[0]) * v) / L, kind]; } }

test('the city says that it is a reconstruction', () => { assert.match(city.note, /Reconstruction/); assert.match(city.note, /invented/); });

test('the crowd stays in the streets and the outer court', () => {
  for (const [x, z] of places()) assert.ok(z > 80, `a way reaches ${x.toFixed(1)}, ${z.toFixed(1)}: past the edge of the court towards the altar`); // the altar ends at z 72
  for (const [x, z] of city.posts) assert.ok(z > 107, `someone stands at ${x}, ${z}`);
});

test('no way leads through a house or a wall', () => {
  for (const [x, z, kind] of places()) {
    assert.ok(!city.blocks.some((c) => inside(c, x, z, kind === 'street' ? 0.05 : 0.6)), `the ${kind} at ${x.toFixed(1)}, ${z.toFixed(1)} runs into a house`);
    assert.ok(!(z > 104 && z < 107 && Math.abs(x) > 7 && Math.abs(x) < 66), `the ${kind} goes through the court wall at ${x.toFixed(1)}`); // the wall runs from 62 to 65 on each side, with the gate in the middle
  }
  for (const [x, z, , who] of city.posts) assert.ok(!city.blocks.some((c) => inside(c, x, z, 0.1)), `a ${who} stands inside a wall at ${x}, ${z}`);
});

test('houses stay clear of the court', () => { for (const c of city.blocks) for (const [x, z] of c) assert.ok(z > 107 || Math.abs(x) > 66, `${x}, ${z}`); });

test('everyone who stands somewhere has a figure', () => { const ids = new Set(crowd.people.filter((p) => p.stands).map((p) => p.id)); for (const [, , , who] of city.posts) assert.ok(ids.has(who), who); assert.ok(crowd.people.filter((p) => !p.stands).length >= 6); });

test('stored walks are whole, light and close on themselves', () => {
  for (const p of crowd.people) {
    const b = readFileSync(at(`crowd/${p.id}.bin`)); assert.ok(b.length < 1.6e6, `${p.id} is ${b.length} bytes`); let before = Infinity;
    for (const l of p.lods) {
      assert.ok(l.triangles < before / 2 || before === Infinity); before = l.triangles; const t = new Uint16Array(b.buffer, b.byteOffset + l.index, l.triangles * 3), q = new Int16Array(b.buffer, b.byteOffset + l.path, l.points * crowd.frames * 4); assert.ok(t.every((i) => i < l.points), `${p.id}: a triangle points past the end`);
      const step = (f, g) => { let s = 0; for (let i = 0; i < l.points; i++) s += Math.hypot(...[0, 1, 2].map((k) => q[(f * l.points + i) * 4 + k] - q[(g * l.points + i) * 4 + k])); return (s / l.points) * crowd.scale; }; const usual = step(0, 1), join = step(crowd.frames - 1, 0); assert.ok(join < usual * 2 + 0.01, `${p.id}: the walk jumps ${join.toFixed(3)} m where it starts again, against ${usual.toFixed(3)} m a frame`);
      let low = Infinity; for (let i = 1; i < q.length; i += 4) low = Math.min(low, q[i]); assert.ok(Math.abs(low * crowd.scale + crowd.lift) < 0.03, `${p.id}: the lowest point is ${(low * crowd.scale + crowd.lift).toFixed(3)} m from the ground`);
    }
  }
});

test('the city stays light enough to load', () => { assert.ok(statSync(at('city/city.bin')).size < 15e6); assert.ok(city.parts.reduce((a, p) => a + p.triangles, 0) < 480000); });

test('animals have a place to stand: out of the way, off the walls and outside the court', () => {
  const kinds = new Set(crowd.people.filter((p) => p.animal && p.stands).map((p) => p.id)), long = { donkey: 4.3, sheep: 2.9, goat: 2.9 }; assert.ok(city.tethers.length >= 12);
  for (const [x, z, yaw, who] of city.tethers) {
    assert.ok(kinds.has(`${who}_rest`), who); assert.ok(z > 107 || Math.abs(x) > 66, `a ${who} stands in the court at ${x}, ${z}`);
    for (const s of [-0.5, 0, 0.5]) { const px = x + Math.sin(yaw) * long[who] * s, pz = z + Math.cos(yaw) * long[who] * s; assert.ok(!city.blocks.some((c) => inside(c, px, pz, 0.1)), `a ${who} stands in a wall at ${x}, ${z}`); }
  }
});

test('an animal shares one hide between walking and standing, and says where its load and its halter go', () => {
  for (const p of crowd.people.filter((q) => q.animal)) { assert.ok(statSync(at(`crowd/${p.skin}.jpg`)).size > 2e4); for (const k of ['mount', 'muzzle']) { assert.equal(p[k].length, crowd.frames); for (const v of p[k]) assert.ok(v[1] > 0.1 && v[1] < p.height * 1.05, `${p.id}: ${k} at ${v}`); } assert.ok(p.stands ? p.speed === 0 : p.speed > 0.4 && p.speed < 1.6, `${p.id} walks at ${p.speed}`); }
});
