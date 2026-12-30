// Shared by the tests. World-space boxes are computed here from raw vertices, not through src/core/measure.js,
// so the orientation tests do not depend on the code they help to check.
import { readFileSync } from 'node:fs';
import * as T from 'three';
import { createMaterials } from '../src/model/materials.js';
import { buildTabernacle } from '../src/model/tabernacle.js';
import { buildTemple } from '../src/model/temple.js';

export const scripture = JSON.parse(readFileSync(new URL('../data/scripture.json', import.meta.url), 'utf8'));
export const mats = createMaterials();
export const tabernacle = (o) => buildTabernacle(mats, o).root;
export const temple = (o) => buildTemple(mats, o).root;

const cache = {};
export const rootOf = (id) => (id.startsWith('tab.') ? (cache.tab ??= tabernacle()) : (cache.tmp ??= temple()));

export function componentIds(root) {
  const ids = new Set();
  root.traverse((o) => { if (o.userData.component) ids.add(o.userData.component); });
  return ids;
}

/** One record per finished copy of a part: { box, centre, front } in the structure's frame. front is local +Z. */
export function copies(root, id, part) {
  root.updateWorldMatrix(true, true);
  const out = [], im = new T.Matrix4(), v = new T.Vector3();
  root.traverse((o) => {
    if (!o.isMesh || (part && o.userData.part !== part)) return;
    let c = o; while (c && !c.userData.component) c = c.parent;
    if (c?.userData.component !== id) return;
    const pos = o.geometry.attributes.position;
    for (let k = 0; k < (o.isInstancedMesh ? o.count : 1); k++) {
      const M = o.matrixWorld.clone();
      if (o.isInstancedMesh) { o.getMatrixAt(k, im); M.multiply(im); }
      const box = new T.Box3();
      for (let i = 0; i < pos.count; i++) box.expandByPoint(v.fromBufferAttribute(pos, i).applyMatrix4(M));
      out.push({ box, centre: box.getCenter(new T.Vector3()), size: box.getSize(new T.Vector3()), front: new T.Vector3(0, 0, 1).transformDirection(M) });
    }
  });
  if (!out.length) throw new Error(`nothing built for ${id}${part ? `/${part}` : ''}`);
  return out;
}
export const boxOf = (root, id, part) => copies(root, id, part).reduce((b, c) => b.union(c.box), new T.Box3());
export const centreOf = (root, id, part) => boxOf(root, id, part).getCenter(new T.Vector3());

/** Points where a part's triangle edges cross world height y: a horizontal cut through walls and vessels. */
export function section(root, id, part, y) {
  root.updateWorldMatrix(true, true);
  const out = [];
  root.traverse((o) => {
    if (!o.isMesh || o.name !== `${id}/${part}`) return;
    const p = o.geometry.attributes.position, t = [0, 1, 2].map(() => new T.Vector3());
    for (let i = 0; i < p.count; i += 3) {
      t.forEach((v, k) => v.fromBufferAttribute(p, i + k).applyMatrix4(o.matrixWorld));
      for (const [a, b] of [[t[0], t[1]], [t[1], t[2]], [t[2], t[0]]]) if ((a.y - y) * (b.y - y) < 0) out.push(a.clone().lerp(b, (y - a.y) / (b.y - a.y)));
    }
  });
  if (!out.length) throw new Error(`${id}/${part} does not reach height ${y}`);
  return out;
}
