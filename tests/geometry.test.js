import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { BOARD_VARIANTS } from '../src/model/tabernacle.js';
import { PODIUM, PORCH_VARIANTS } from '../src/model/temple.js';
import { boxOf, copies, rootOf, section, tabernacle, temple } from './helpers.js';

const near = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg}: got ${a}, want ${b}`);

test('every way of building the boards keeps the same room', async (t) => {
  for (const boards of Object.keys(BOARD_VARIANTS)) await t.test(boards, () => {
    const all = copies(tabernacle({ boards }), 'tab.boards', 'board'), side = all.filter((b) => b.size.z > b.size.x), back = all.filter((b) => b.size.z <= b.size.x);
    assert.equal(all.length, 48);
    const north = side.filter((b) => b.centre.x > 0), south = side.filter((b) => b.centre.x < 0);
    near(Math.min(...north.map((b) => b.box.min.x)) - Math.max(...south.map((b) => b.box.max.x)), 10, 0.01, 'clear width');
    near(Math.max(...side.map((b) => b.box.max.z)) - Math.max(...back.map((b) => b.box.max.z)), 30, 0.02, 'clear length');
    for (const b of all) near(b.size.y, 10, 0.001, 'board height');
  });
});

test('porch readings give 30, 20 and 120 cubits', async (t) => {
  for (const [porch, h] of [['house', 30], ['low', 20], ['tower', 120]]) await t.test(porch, () => {
    assert.ok(PORCH_VARIANTS[porch], 'variant missing');
    const b = boxOf(temple({ porch }), 'tmp.porch', 'sideWall');
    near(b.max.y - b.min.y, h, 0.001, 'porch height');
    near(boxOf(temple({ porch }), 'tmp.walls').max.y - PODIUM, 30, 0.001, 'house height must not follow the porch');
  });
});

test('each storey: wall thickness + chamber floor = 11, floors rest on the offsets (1KI 6:6)', () => {
  const r = rootOf('tmp.');
  [5, 6, 7].forEach((width, k) => {
    const wall = section(r, 'tmp.walls', 'northWall', PODIUM + k * 5 + 2.5).map((p) => p.x), [inner, outer] = [Math.min(...wall), Math.max(...wall)], f = boxOf(r, 'tmp.chambers', `floor${k + 1}`), s = boxOf(r, 'tmp.chambers', `floorSouth${k + 1}`);
    near(f.max.x - f.min.x, width, 0.001, `north floor ${k + 1} width`);
    near(s.max.x - s.min.x, width, 0.001, `south floor ${k + 1} width`);
    near(outer - inner + (f.max.x - f.min.x), 11, 0.001, `storey ${k + 1} total`);
    near(f.min.x, outer, 0.001, `floor ${k + 1} meets the wall`);
  });
});

// Sizes the verses give that no single bounding box can show, so the registry leaves them unmeasured.
test('sizes hidden inside a part', async (t) => {
  const r = rootOf('tmp.');
  const thickness = (id, part, y) => { const c = boxOf(r, id, part).getCenter(new T.Vector3()), d = section(r, id, part, y).map((p) => Math.hypot(p.x - c.x, p.z - c.z)); return Math.max(...d) - Math.min(...d); };
  const opening = (id, part, y) => 2 * Math.min(...section(r, id, part, y).map((p) => Math.abs(p.x)));
  await t.test('house 60 long and 20 wide inside the walls (1KI 6:2)', () => {
    near(boxOf(r, 'tmp.walls', 'eastWall').min.z - boxOf(r, 'tmp.walls', 'westWall').max.z, 60, 0.001, 'length');
    near(boxOf(r, 'tmp.walls', 'northWall').min.x - boxOf(r, 'tmp.walls', 'southWall').max.x, 20, 0.001, 'width');
  });
  await t.test('sea a hand width thick (1KI 7:26)', () => near(thickness('tmp.sea', 'basin', boxOf(r, 'tmp.sea', 'basin').min.y + 2.5), 1 / 6, 0.01, 'thickness'));
  for (const id of ['tmp.jachin', 'tmp.boaz']) await t.test(`${id} hollow, four fingers thick (JER 52:21)`, () => near(thickness(id, 'shaft', PODIUM + 9), 4 / 24, 0.01, 'thickness'));
  await t.test('storeys of five cubits (1KI 6:10)', () => { for (const k of [1, 2]) near(boxOf(r, 'tmp.chambers', `floor${k + 1}`).min.y - boxOf(r, 'tmp.chambers', `floor${k}`).min.y, 5, 0.001, `storey ${k}`); });
  await t.test('door openings a fifth and a fourth of the wall (1KI 6:31, 6:33)', () => { near(opening('tmp.debir', 'partition', PODIUM + 3), 4, 0.001, 'inner door'); near(opening('tmp.walls', 'eastWall', PODIUM + 3), 5, 0.001, 'hall door'); });
  await t.test('cloth of the third curtain: linen 28 by 4, goat hair 30 by 4 (EXO 26:2, 26:8)', () => {
    for (const [id, want] of [['tab.linen', 112], ['tab.goat', 120]]) {
      const all = [], [u, v, w] = [0, 1, 2].map(() => new T.Vector3());
      rootOf('tab.').traverse((o) => { if (o.name === `${id}/curtain`) all.push(o.geometry.attributes.position); });
      let s = 0;
      for (let i = 0; i < all[2].count; i += 3) { u.fromBufferAttribute(all[2], i); v.fromBufferAttribute(all[2], i + 1).sub(u); w.fromBufferAttribute(all[2], i + 2).sub(u); s += v.cross(w).length() / 2; }
      near(s, want, want * 0.015, `${id} area`); // folds use up to 1.5 percent more cloth than a flat sheet
    }
  });
});

for (const [name, id] of [['Tabernacle', 'tab.'], ['Temple', 'tmp.']]) test(`${name}: sound meshes`, () => {
  const out = [], im = new T.Matrix4(), [a, b, c] = [0, 1, 2].map(() => new T.Vector3());
  let triangles = 0;
  rootOf(id).updateWorldMatrix(true, true);
  rootOf(id).traverse((o) => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, nor = o.geometry.attributes.normal, n = o.isInstancedMesh ? o.count : 1;
    triangles += (p.count / 3) * n;
    if (!p.array.every(Number.isFinite) || !nor.array.every(Number.isFinite)) out.push(`${o.name}: NaN or infinite vertex data`);
    if (!o.matrixWorld.elements.every(Number.isFinite) || (o.isInstancedMesh && !o.instanceMatrix.array.every(Number.isFinite))) out.push(`${o.name}: NaN transform`);
    if (o.isInstancedMesh && !n) out.push(`${o.name}: no instances`);
    for (let k = 0; k < n; k++) { const d = o.isInstancedMesh ? (o.getMatrixAt(k, im), im.determinant()) : o.matrixWorld.determinant(); if (!(d > 1e-9)) { out.push(`${o.name}: instance ${k} is mirrored or flat (determinant ${d})`); break; } }
    let area = 0, flipped = 0, flat = 0, volume = 0;
    const mid = new T.Box3().setFromBufferAttribute(p).getCenter(new T.Vector3());
    for (let i = 0; i < p.count; i += 3) {
      a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1).sub(a); c.fromBufferAttribute(p, i + 2).sub(a);
      volume += a.clone().sub(mid).dot(b.clone().cross(c)) / 6;
      const f = b.cross(c), s = f.length() / 2;
      area += s;
      if (s < 1e-12) flat++;
      else if (f.dot(c.set(nor.getX(i) + nor.getX(i + 1) + nor.getX(i + 2), nor.getY(i) + nor.getY(i + 1) + nor.getY(i + 2), nor.getZ(i) + nor.getZ(i + 1) + nor.getZ(i + 2))) < 0) flipped++;
    }
    const t = p.count / 3; // smooth normals on a sharp lathe rim can disagree with a tenth of the faces, so only a quarter counts
    if (!(area > 1e-6)) out.push(`${o.name}: zero area`);
    if (flat / t > 0.34) out.push(`${o.name}: ${flat} of ${t} triangles are flat`);
    if (flipped / t > 0.25 && o.material.side !== T.DoubleSide) out.push(`${o.name}: ${flipped} of ${t} triangles face against their normals`);
    if (volume <= 0 && o.material.side !== T.DoubleSide) out.push(`${o.name}: inside out, its outer faces will be culled (signed volume ${volume.toFixed(1)})`);
    o.geometry.computeBoundingSphere();
    if (o.geometry.boundingSphere.radius > 400) out.push(`${o.name}: implausibly large`);
  });
  assert.equal(out.length, 0, `\n  ${out.join('\n  ')}`);
  assert.ok(triangles < 1.5e6, `${Math.round(triangles)} triangles`);
});

test('boards and sockets are separate solids, in every variant', async (t) => {
  for (const boards of Object.keys(BOARD_VARIANTS)) for (const id of ['tab.boards', 'tab.sockets']) await t.test(`${id}, ${boards}`, () => {
    const all = copies(tabernacle({ boards }), id), hits = [], v = new T.Vector3(), fmt = (p) => `(${p.x.toFixed(2)}, ${p.z.toFixed(2)})`;
    for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) {
      const x = all[i].box.clone().intersect(all[j].box);
      if (!x.isEmpty() && Math.min(...x.getSize(v).toArray()) > 0.01) hits.push(`${fmt(all[i].centre)} runs ${Math.min(...v.toArray()).toFixed(2)} cubits into ${fmt(all[j].centre)}`);
    }
    assert.equal(hits.length, 0, `x, z of overlapping copies:\n  ${hits.join('\n  ')}`);
  });
});
