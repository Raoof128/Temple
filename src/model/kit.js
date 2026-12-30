// Geometry kit. Everything is authored in CUBITS. Axes: +X north, +Y up, +Z east.
// Walking from the eastern gate into the sanctuary therefore means moving towards -Z.
import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export const HB = 1 / 6; // handbreadth: six to the common cubit
export const FINGER = 1 / 24;

const clean = (g) => {
  const n = g.index ? g.toNonIndexed() : g;
  for (const k of Object.keys(n.attributes)) if (!['position', 'normal', 'uv'].includes(k)) n.deleteAttribute(k);
  if (!n.attributes.uv) n.setAttribute('uv', new T.BufferAttribute(new Float32Array(n.attributes.position.count * 2), 2));
  n.morphAttributes = {};
  return n;
};
export const merge = (...gs) => mergeGeometries(gs.flat(9).filter(Boolean).map(clean));

export const at = (g, x = 0, y = 0, z = 0) => g.translate(x, y, z);
export const spin = (g, x = 0, y = 0, z = 0) => {
  if (x) g.rotateX(x);
  if (y) g.rotateY(y);
  if (z) g.rotateZ(z);
  return g;
};

/** Box standing on y, centred on x/z. */
export const box = (w, h, d, x = 0, y = 0, z = 0) => new T.BoxGeometry(w, h, d).translate(x, y + h / 2, z);
/** Box from min corner to max corner. */
export const span = (x0, x1, y0, y1, z0, z1) =>
  new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
export const cyl = (r1, r0, h, x = 0, y = 0, z = 0, seg = 24) => new T.CylinderGeometry(r1, r0, h, seg).translate(x, y + h / 2, z);
export const ball = (r, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1, seg = 16) =>
  new T.SphereGeometry(r, seg, Math.max(8, seg * 0.7 | 0)).scale(sx, sy, sz).translate(x, y, z);
export const ring = (r, tube, x = 0, y = 0, z = 0, axis = 'z') => {
  const g = new T.TorusGeometry(r, tube, 8, 24);
  if (axis === 'x') g.rotateY(Math.PI / 2);
  if (axis === 'y') g.rotateX(Math.PI / 2);
  return g.translate(x, y, z);
};
export const lathe = (pts, seg = 32) => new T.LatheGeometry(pts.map(([r, y]) => new T.Vector2(r, y)), seg);
/** Straight bar between two points. */
export const rod = (a, b, r, seg = 10) => {
  const A = new T.Vector3(...a), B = new T.Vector3(...b), d = B.clone().sub(A);
  const g = new T.CylinderGeometry(r, r, d.length(), seg);
  g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), d.clone().normalize()));
  return g.translate(...A.add(B).multiplyScalar(0.5).toArray());
};
export const tube = (pts, r, seg = 24, rad = 8) =>
  new T.TubeGeometry(new T.CatmullRomCurve3(pts.map((p) => new T.Vector3(...p))), seg, r, rad);

/** Extrude a 2D outline [[x,y]...], centred in depth, optional smooth outline. */
export const plate = (pts, depth, { smooth = false, bevel = 0 } = {}) => {
  const s = new T.Shape();
  if (smooth) s.setFromPoints(new T.CatmullRomCurve3(pts.map(([x, y]) => new T.Vector3(x, y, 0)), true, 'catmullrom', 0.4).getPoints(pts.length * 4).map((v) => new T.Vector2(v.x, v.y)));
  else s.setFromPoints(pts.map(([x, y]) => new T.Vector2(x, y)));
  const g = new T.ExtrudeGeometry(s, { depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2, curveSegments: 6 });
  return g.translate(0, 0, -depth / 2);
};

/** Force a geometry to exact target extents on the axes given: this is how parts are bound to the text's numbers. */
export const fit = (g, { x, y, z }) => {
  g.computeBoundingBox();
  const b = g.boundingBox, s = b.getSize(new T.Vector3()), c = b.getCenter(new T.Vector3());
  g.translate(-c.x, -c.y, -c.z).scale(x ? x / s.x : 1, y ? y / s.y : 1, z ? z / s.z : 1).translate(c.x, c.y, c.z);
  g.computeBoundingBox();
  return g;
};

/** Wall of given thickness on the x/y plane with rectangular openings [u0,u1,y0,y1]. Returns merged boxes. */
export const wall = (u0, u1, y0, y1, t0, t1, openings = [], along = 'x') => {
  const cuts = [...new Set([u0, u1, ...openings.flatMap((o) => [o[0], o[1]])])].filter((u) => u >= u0 && u <= u1).sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < cuts.length - 1; i++) {
    const [a, b] = [cuts[i], cuts[i + 1]], mid = (a + b) / 2;
    let y = y0;
    for (const o of openings.filter((o) => mid > o[0] && mid < o[1]).sort((p, q) => p[2] - q[2])) {
      if (o[2] > y) out.push([a, b, y, o[2]]);
      y = o[3];
    }
    if (y < y1) out.push([a, b, y, y1]);
  }
  return merge(out.map(([a, b, c, d]) => (along === 'x' ? span(a, b, c, d, t0, t1) : span(t0, t1, c, d, a, b))));
};

/** Project UVs in cubits so textures keep a true scale on every surface. */
export const cubeUV = (g) => {
  const p = g.attributes.position, n = g.attributes.normal, uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)), az = Math.abs(n.getZ(i));
    const [u, v] = ay > ax && ay > az ? [p.getX(i), p.getZ(i)] : ax > az ? [p.getZ(i), p.getY(i)] : [p.getX(i), p.getY(i)];
    uv[i * 2] = u; uv[i * 2 + 1] = v;
  }
  g.setAttribute('uv', new T.BufferAttribute(uv, 2));
  return g;
};

export const M4 = (x = 0, y = 0, z = 0, ry = 0, s = 1, rx = 0, rz = 0) =>
  new T.Matrix4().compose(new T.Vector3(x, y, z), new T.Quaternion().setFromEuler(new T.Euler(rx, ry, rz, 'YXZ')), Array.isArray(s) ? new T.Vector3(...s) : new T.Vector3(s, s, s));

/** Builder bound to one structure. Each component becomes a named group carrying its registry id. */
export class Kit {
  constructor(mats, root) { this.mats = mats; this.root = root; this.byId = new Map(); }

  comp(id, { x = 0, y = 0, z = 0, ry = 0, layer = 0, parent } = {}) {
    const g = new T.Group();
    g.name = id;
    g.position.set(x, y, z);
    g.rotation.y = ry;
    g.userData = { component: id, layer };
    (parent ?? this.root).add(g);
    this.byId.set(id, g);
    const self = this;
    return {
      group: g,
      /** Single mesh. `part` is the handle the verifier measures. */
      add(part, mat, geo, { uv = 'cube', layer: l, shadow = true, clip = true } = {}) {
        const geom = clean(Array.isArray(geo) ? merge(geo) : geo);
        if (uv === 'cube') cubeUV(geom);
        const m = new T.Mesh(geom, self.mats[mat]);
        if (!self.mats[mat]) throw new Error(`no material ${mat}`);
        m.name = `${id}/${part}`;
        m.userData = { part, layer: l ?? layer };
        m.castShadow = shadow; m.receiveShadow = true;
        g.add(m);
        return m;
      },
      /** Instanced mesh; `mats4` is an array of Matrix4. */
      inst(part, mat, geo, mats4, { uv = 'cube', layer: l, shadow = true } = {}) {
        const geom = clean(Array.isArray(geo) ? merge(geo) : geo);
        if (uv === 'cube') cubeUV(geom);
        const m = new T.InstancedMesh(geom, self.mats[mat], mats4.length);
        if (!self.mats[mat]) throw new Error(`no material ${mat}`);
        mats4.forEach((q, i) => m.setMatrixAt(i, q));
        m.name = `${id}/${part}`;
        m.userData = { part, layer: l ?? layer };
        m.castShadow = shadow; m.receiveShadow = true;
        g.add(m);
        return m;
      },
    };
  }
}
