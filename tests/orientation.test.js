// Where things stand, taken from the verses alone. A mirrored model passes every size check, so these are separate.
// Axes: +X north, +Z east.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { boxOf, centreOf, copies, rootOf } from './helpers.js';

const near = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg}: ${a.toFixed(3)} is not within ${tol} of ${b}`);

test('axes are right handed: north cross east points down', () => {
  assert.ok(new T.Vector3(1, 0, 0).cross(new T.Vector3(0, 0, 1)).y < 0);
});

test('Tabernacle', async (t) => {
  const r = rootOf('tab.'), at = (id, p) => centreOf(r, id, p), box = (id, p) => boxOf(r, id, p);
  const midline = (box('tab.boards').min.x + box('tab.boards').max.x) / 2;

  await t.test('table north, lampstand south, both outside the veil (EXO 26:35)', () => {
    assert.ok(box('tab.table').min.x > midline, 'table is not north of the centre line');
    assert.ok(box('tab.lampstand').max.x < midline, 'lampstand is not south of the centre line');
    for (const id of ['tab.table', 'tab.lampstand']) assert.ok(box(id).min.z > box('tab.veil', 'veil').max.z, `${id} is inside the veil`);
  });
  await t.test('ark west of the veil, inside the Most Holy Place (EXO 26:33-34)', () => {
    assert.ok(box('tab.ark', 'chest').max.z < box('tab.veil').min.z);
    assert.ok(box('tab.ark', 'chest').min.z > box('tab.boards').min.z);
  });
  await t.test('incense altar just east of the veil, before the ark (EXO 30:6)', () => {
    const gap = box('tab.incense', 'body').min.z - box('tab.veil').max.z;
    assert.ok(gap > 0 && gap < 5, `gap ${gap}`);
    near(at('tab.incense', 'body').x, at('tab.ark', 'chest').x, 0.1, 'incense altar in line with the ark');
    assert.ok(at('tab.incense').z < at('tab.table').z, 'incense altar should be nearer the veil than the table');
  });
  await t.test('laver between the tent and the altar (EXO 30:18)', () => {
    assert.ok(box('tab.laver').min.z > box('tab.door').max.z, 'laver is not east of the tent door');
    assert.ok(box('tab.laver').max.z < box('tab.altar', 'body').min.z, 'laver is not west of the altar');
  });
  await t.test('gate on the east, tent door on the east, the closed end west (EXO 26:22, 27:13-16)', () => {
    near(at('tab.gate', 'pillar').z, box('tab.court', 'pillar').max.z, 0.5, 'gate on the east line');
    assert.ok(at('tab.door').z > at('tab.veil').z && at('tab.gate').z > at('tab.door').z);
    near(at('tab.gate', 'screen').x, 0, 0.1, 'gate screen between two equal hangings');
  });
  await t.test('exactly one hundred silver sockets: 96 for boards, 4 for the veil (EXO 38:27)', () => {
    assert.equal(copies(r, 'tab.sockets').length, 100);
    assert.equal(copies(r, 'tab.sockets', 'veilSocket').length, 4);
    assert.ok(copies(r, 'tab.sockets').every((c) => c.size.x > 0.1));
  });
  await t.test('sixty court pillars: 20 south, 20 north, 10 west, 10 east with four at the gate (EXO 27:10-16)', () => {
    const c = copies(r, 'tab.court', 'pillar').length, g = copies(r, 'tab.gate', 'pillar').length;
    assert.deepEqual([c, g], [56, 4]);
  });
  await t.test('boards: 20 south, 20 north, 6 west and 2 for the corners (EXO 26:18-25)', () => {
    const b = copies(r, 'tab.boards', 'board'), side = b.filter((k) => k.size.z > k.size.x);
    assert.equal(side.filter((k) => k.centre.x > 0).length, 20);
    assert.equal(side.filter((k) => k.centre.x < 0).length, 20);
    assert.equal(b.length - side.length, 8);
  });
  await t.test('lamps throw light in front of the stand, towards the table (EXO 25:37, 26:35)', () => {
    assert.ok(copies(r, 'tab.lampstand', 'lamp').every((l) => l.front.x > 0.9), 'spouts should face north');
  });
  await t.test('the ark cherubim face each other over the mercy seat (EXO 25:20)', () => {
    const [a, b] = copies(r, 'tab.ark', 'cherub').sort((p, q) => p.centre.x - q.centre.x);
    assert.ok(a.front.dot(b.front) < -0.99);
    near(a.centre.x + b.centre.x, 2 * at('tab.ark', 'mercySeat').x, 0.02, 'cherubim centred on the seat');
  });
});

test('Temple', async (t) => {
  const r = rootOf('tmp.'), at = (id, p) => centreOf(r, id, p), box = (id, p) => boxOf(r, id, p);

  await t.test('sea on the right side of the house, eastward, toward the south (1KI 7:39)', () => {
    assert.ok(box('tmp.sea', 'basin').max.x < box('tmp.walls').min.x, 'sea is not south of the house');
    assert.ok(at('tmp.sea', 'basin').z > box('tmp.porch').max.z, 'sea is not east of the house');
  });
  await t.test('Jachin right (south), Boaz left (north), before the porch (1KI 7:21)', () => {
    assert.ok(box('tmp.jachin', 'shaft').max.x < 0, 'Jachin is not south');
    assert.ok(box('tmp.boaz', 'shaft').min.x > 0, 'Boaz is not north');
    near(at('tmp.jachin', 'shaft').x, -at('tmp.boaz', 'shaft').x, 1e-3, 'pillars symmetrical');
    assert.ok(at('tmp.jachin').z > at('tmp.hekhal').z);
  });
  await t.test('five lampstands on each side, before the inner sanctuary (1KI 7:49)', () => {
    const s = copies(r, 'tmp.lampstands', 'stand');
    assert.deepEqual([s.filter((c) => c.centre.x > 0).length, s.filter((c) => c.centre.x < 0).length], [5, 5]);
    assert.ok(s.every((c) => c.box.min.z > box('tmp.debir', 'partition').max.z));
  });
  await t.test('five tables on each side (2CH 4:8)', () => {
    const s = copies(r, 'tmp.tables', 'frame');
    assert.deepEqual([s.filter((c) => c.centre.x > 0).length, s.filter((c) => c.centre.x < 0).length], [5, 5]);
  });
  await t.test('five wheeled stands on each side of the house (1KI 7:39)', () => {
    const s = copies(r, 'tmp.stands', 'basin'), w = box('tmp.walls');
    assert.deepEqual([s.filter((c) => c.box.min.x > w.max.x).length, s.filter((c) => c.box.max.x < w.min.x).length], [5, 5]);
  });
  await t.test('three oxen face each way with hindquarters inward (1KI 7:25)', () => {
    const oxen = copies(r, 'tmp.sea', 'ox'), c = at('tmp.sea', 'basin'), dirs = { north: [1, 0], west: [0, -1], south: [-1, 0], east: [0, 1] };
    assert.equal(oxen.length, 12);
    for (const [name, [x, z]] of Object.entries(dirs)) assert.equal(oxen.filter((o) => o.front.x * x + o.front.z * z > 0.99).length, 3, `oxen facing ${name}`);
    for (const o of oxen) assert.ok(o.front.dot(o.centre.clone().sub(c).setY(0)) > 0, 'an ox faces inward');
    near(box('tmp.sea', 'basin').min.y, box('tmp.sea', 'ox').max.y, 0.6, 'sea rests on the oxen');
  });
  await t.test('cherub wings touch both walls and each other (1KI 6:27)', () => {
    const [s, n] = copies(r, 'tmp.cherubim', 'cherub').sort((a, b) => a.centre.x - b.centre.x), room = box('tmp.debir', 'floor');
    near(s.box.min.x, room.min.x, 0.02, 'south wing tip to the south wall');
    near(n.box.max.x, room.max.x, 0.02, 'north wing tip to the north wall');
    near(s.box.max.x, n.box.min.x, 0.02, 'wing tips in the middle of the house');
  });
  await t.test('cherubim stand facing the house, that is east (2CH 3:13)', () => {
    assert.ok(copies(r, 'tmp.cherubim', 'cherub').every((c) => c.front.z > 0.99));
  });
  await t.test('ark in the inner sanctuary under the wings, altar east of the house (1KI 8:6, 8:64)', () => {
    assert.ok(box('tmp.ark', 'chest').max.z < box('tmp.debir', 'partition').min.z);
    near(at('tmp.ark', 'chest').x, 0, 0.05, 'ark on the centre line');
    assert.ok(at('tmp.altar', 'body').z > box('tmp.porch').max.z);
  });
  await t.test('winding stair on the right, south side (1KI 6:8)', () => {
    assert.ok(box('tmp.chambers', 'stair').max.x < box('tmp.walls', 'southWall').max.x);
  });
});
