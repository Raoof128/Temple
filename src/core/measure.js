// Measures finished geometry, vertex by vertex, in the component's own frame. Knows nothing about intended sizes.
import * as T from 'three';

const partsOf = (group, part) => {
  const want = [].concat(part), out = [];
  const scope = group.children.find((c) => c.userData.unit) ?? group; // repeated components: measure one unit
  scope.traverse((o) => { if (o.isMesh && want.includes(o.userData.part)) out.push(o); });
  return { scope, meshes: out };
};

export function findComponent(root, id) {
  let hit = null;
  root.traverse((o) => { if (!hit && o.userData.component === id) hit = o; });
  return hit;
}

function* points(scope, meshes, each) {
  scope.updateWorldMatrix(true, true);
  const inv = scope.matrixWorld.clone().invert(), v = new T.Vector3(), im = new T.Matrix4();
  for (const m of each ? meshes.slice(0, 1) : meshes) {
    const p = m.geometry.attributes.position, base = inv.clone().multiply(m.matrixWorld);
    for (let k = 0; k < (m.isInstancedMesh ? (each ? 1 : m.count) : 1); k++) {
      const M = m.isInstancedMesh ? (m.getMatrixAt(k, im), base.clone().multiply(im)) : base;
      for (let i = 0; i < p.count; i++) yield v.fromBufferAttribute(p, i).applyMatrix4(M);
    }
  }
}

export function measure(root, id, { part, axis, each = false, at = 0.5 }) {
  const comp = findComponent(root, id);
  if (!comp) throw new Error(`component not built: ${id}`);
  const { scope, meshes } = partsOf(comp, part);
  if (!meshes.length) throw new Error(`part not built: ${id}/${part}`);
  if (axis === 'area') {
    let s = 0; const t = [];
    for (const p of points(scope, meshes, each)) { t.push(p.clone()); if (t.length === 3) { s += t[1].sub(t[0]).cross(t[2].sub(t[0])).length() / 2; t.length = 0; } }
    return s;
  }
  const box = new T.Box3(), all = [];
  for (const p of points(scope, meshes, each)) { box.expandByPoint(p); if (axis === 'girth') all.push(p.clone()); }
  if (axis === 'girth') {
    const c = box.getCenter(new T.Vector3()), y = box.min.y + (box.max.y - box.min.y) * at;
    // the outer wall is made of straight segments: interpolate each triangle edge at the requested height
    let r = 0;
    for (let i = 0; i < all.length; i += 3) for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) {
      const A = all[i + a], B = all[i + b];
      if ((A.y - y) * (B.y - y) > 0 || A.y === B.y) continue;
      const k = (y - A.y) / (B.y - A.y);
      r = Math.max(r, Math.hypot(A.x + (B.x - A.x) * k - c.x, A.z + (B.z - A.z) * k - c.z));
    }
    return 2 * Math.PI * r;
  }
  return box.max[axis] - box.min[axis];
}

export function count(root, id, part) {
  const comp = findComponent(root, id);
  if (!comp) throw new Error(`component not built: ${id}`);
  if (part === '@unit') return comp.children.filter((c) => c.userData.unit).length;
  return partsOf(comp, part).meshes.reduce((n, m) => n + (m.isInstancedMesh ? m.count : 1), 0);
}

/** Every dimension and count claim of one registry entry against the geometry actually built. */
export function verifyEntry(root, entry) {
  const rows = [];
  for (const d of entry.dims ?? []) {
    if (!d.measure) { rows.push({ id: entry.id, label: d.label, want: d.cubits, got: null, ok: null }); continue; }
    const got = measure(root, entry.id, d.measure), tol = d.measure.tol ?? 0.005;
    rows.push({ id: entry.id, label: d.label, want: d.cubits, got, ok: Math.abs(got - d.cubits) <= tol * d.cubits + 1e-6, basis: d.basis, ref: d.ref });
  }
  for (const c of entry.counts ?? []) {
    const got = count(root, entry.id, c.part);
    rows.push({ id: entry.id, label: c.label, want: c.n, got, ok: got === c.n, basis: c.basis, ref: c.ref, count: true });
  }
  return rows;
}
