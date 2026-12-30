// Figures and ornaments shared by both sanctuaries. Every form here is an artistic
// reconstruction: scripture gives sizes, poses and counts, never a drawing.
import * as T from 'three';
import { at, ball, box, cyl, fit, lathe, merge, plate, ring, rod, spin, tube } from './kit.js';

const feather = (len, w) => plate([[0, -w * 0.35], [len * 0.6, -w * 0.5], [len * 0.92, -w * 0.28], [len, 0], [len * 0.92, w * 0.28], [len * 0.6, w * 0.5], [0, w * 0.35]], 0.035 * len * 0.4 + 0.004, { smooth: true });

/** Wing growing along +X from the origin: an arm bone with three overlapping feather rows. */
export function wing(len, height, { lift = 0.12, n = 15 } = {}) {
  const parts = [], arm = (t) => [t * len * 0.86, Math.sin(t * Math.PI * 0.75) * height * 0.3 + lift * height * t, 0];
  parts.push(tube([arm(0), arm(0.25), arm(0.5), arm(0.75), arm(1)], height * 0.045, 20, 8));
  for (const [row, l, z] of [[0, 1, 0], [1, 0.62, 0.028], [2, 0.34, 0.05]]) {
    for (let i = 0; i < n; i++) {
      const t = (i + 0.5) / n, [x, y] = arm(t), a = -Math.PI / 2 + (t ** 1.7) * Math.PI * 0.46;
      const L = height * l * (0.62 + 0.34 * Math.sin(t * Math.PI * 0.8));
      parts.push(at(spin(feather(L, (len / n) * 1.75), 0, 0, a), x, y, z * height * (1 - t * 0.5)));
      if (row === 0) parts.push(at(spin(feather(L * 0.9, (len / n) * 1.6), 0, 0, a + 0.05), x, y, -0.03 * height));
    }
  }
  return merge(parts);
}

/** Robed standing figure facing +Z, base at y=0, height h. Face kept plain on purpose. */
export function robedFigure(h, { headdress = true, arms = 'fold' } = {}) {
  const u = h / 10, p = [];
  p.push(lathe([[0, 0], [1.75, 0], [1.72, 0.25], [1.42, 1.6], [1.12, 4.2], [1.0, 5.6], [1.3, 7.0], [1.34, 7.6], [0.95, 8.15], [0.4, 8.35], [0.36, 8.7]].map(([r, y]) => [r * u, y * u]), 28).scale(1, 1, 0.72));
  for (let i = 0; i < 14; i++) { // robe pleats
    const a = (i / 14) * Math.PI * 2;
    p.push(rod([Math.cos(a) * 1.7 * u, 0.1 * u, Math.sin(a) * 1.22 * u], [Math.cos(a) * 1.02 * u, 5.4 * u, Math.sin(a) * 0.74 * u], 0.09 * u, 6));
  }
  p.push(ball(0.72 * u, 0, 9.2 * u, 0.04 * u, 0.86, 1.08, 0.95, 20));
  p.push(ball(0.16 * u, 0, 9.12 * u, 0.7 * u, 0.7, 1.3, 1)); // nose
  if (headdress) {
    p.push(lathe([[0.74, 9.45], [0.8, 9.55], [0.76, 9.75], [0.5, 9.95], [0, 10]].map(([r, y]) => [r * u, y * u]), 24));
    for (const s of [-1, 1]) p.push(at(spin(box(0.34 * u, 2.0 * u, 0.6 * u), 0, 0, s * 0.12), s * 0.72 * u, 7.6 * u, -0.1 * u));
  }
  for (const s of [-1, 1]) {
    if (arms === 'fold') p.push(tube([[s * 1.2 * u, 7.5 * u, 0], [s * 1.55 * u, 6.2 * u, 0.3 * u], [s * 0.9 * u, 5.7 * u, 1.0 * u], [s * 0.15 * u, 6.1 * u, 1.15 * u]], 0.27 * u, 16, 8));
    if (arms === 'down') p.push(tube([[s * 1.2 * u, 7.5 * u, 0], [s * 1.65 * u, 6 * u, 0.1 * u], [s * 1.6 * u, 4.6 * u, 0.35 * u]], 0.27 * u, 14, 8), ball(0.3 * u, s * 1.6 * u, 4.4 * u, 0.4 * u));
    p.push(ball(0.42 * u, s * 0.55 * u, 0.2 * u, 0.95 * u, 1, 0.6, 1.9)); // feet
  }
  return merge(p);
}

/** Ox lying in bearing pose is not stated, so it stands. Faces +Z, height h at the back. */
export function ox(h) {
  const u = h / 5, p = [];
  p.push(at(spin(new T.CapsuleGeometry(1.25, 3.6, 8, 18), Math.PI / 2).scale(0.9, 1, 1), 0, 3.55, 0));
  p.push(ball(1.35, 0, 3.75, 1.7, 0.88, 1.02, 0.9), ball(1.2, 0, 3.65, -1.9, 0.95, 1, 0.85));
  p.push(tube([[0, 4.1, 2.2], [0, 4.3, 3.1], [0, 4.1, 3.9]], 0.75, 10, 12));
  p.push(ball(0.72, 0, 4.0, 4.15, 0.82, 0.9, 1.1), ball(0.45, 0, 3.55, 4.85, 0.95, 0.8, 1)); // head, muzzle
  p.push(tube([[0, 3.6, 3.3], [0, 2.75, 2.9], [0, 2.7, 2.2]], 0.28, 10, 8)); // dewlap
  for (const s of [-1, 1]) {
    p.push(tube([[s * 0.45, 4.55, 4.0], [s * 1.0, 4.75, 4.05], [s * 1.25, 5.2, 4.3], [s * 1.05, 5.6, 4.45]], 0.13, 14, 8));
    p.push(at(spin(ball(0.3, 0, 0, 0, 1.5, 0.5, 0.8), 0, 0, -s * 0.4), s * 0.85, 4.25, 3.85));
    for (const [z, k] of [[2.0, 1], [-2.3, -1]]) {
      p.push(tube([[s * 0.72, 3.2, z], [s * 0.76, 1.7, z + 0.12 * k], [s * 0.74, 0.5, z]], 0.33, 10, 10), cyl(0.36, 0.42, 0.45, s * 0.74, 0, z + 0.05, 14));
    }
  }
  p.push(tube([[0, 4.3, -3.0], [0, 3.4, -3.35], [0, 1.9, -3.3]], 0.12, 10, 6), ball(0.24, 0, 1.75, -3.3, 0.8, 1.5, 0.8));
  const g = merge(p).scale(u, u, u);
  return g;
}

/** Low relief silhouettes, about one unit tall, facing +Z, base at y=0. */
export const relief = {
  palm(d = 0.03) {
    const p = [plate([[-0.045, 0], [0.045, 0], [0.03, 0.62], [-0.03, 0.62]], d)];
    for (let i = 0; i < 6; i++) p.push(at(plate([[-0.055, 0], [0.055, 0], [0.04, 0.05], [-0.04, 0.05]], d * 1.4), 0, 0.06 + i * 0.09));
    for (let i = 0; i < 9; i++) {
      const a = -1.95 + (i / 8) * 3.9, L = 0.36 - Math.abs(a) * 0.035;
      p.push(at(tube([[0, 0, 0], [Math.sin(a) * L * 0.55, Math.cos(a) * L * 0.55 + 0.05, 0], [Math.sin(a) * L, Math.cos(a) * L - 0.05, 0]], 0.022, 8, 5).scale(1, 1, d * 20), 0, 0.62));
    }
    for (const s of [-1, 1]) p.push(ball(0.045, s * 0.09, 0.56, 0, 1, 1.3, d * 14, 8)); // date clusters
    return fit(merge(p), { y: 1, z: d });
  },
  cherub(d = 0.035) {
    const p = [];
    p.push(plate([[-0.15, 0], [0.15, 0], [0.1, 0.34], [0.09, 0.52], [0.12, 0.66], [0.04, 0.72], [-0.04, 0.72], [-0.12, 0.66], [-0.09, 0.52], [-0.1, 0.34]], d));
    p.push(ball(0.085, 0, 0.8, 0, 0.85, 1.1, d * 6, 14), at(plate([[-0.08, 0], [0.08, 0], [0.05, 0.1], [-0.05, 0.1]], d), 0, 0.88));
    for (const s of [-1, 1]) {
      for (let i = 0; i < 7; i++) {
        const a = 0.95 - i * 0.29, L = 0.42 - i * 0.022;
        p.push(at(spin(plate([[0, -0.02], [L * 0.7, -0.035], [L, 0], [L * 0.7, 0.035], [0, 0.02]], d * (0.9 - i * 0.06)), 0, 0, a).scale(s, 1, 1), s * 0.09, 0.62));
      }
      p.push(tube([[s * 0.1, 0.6, d], [s * 0.17, 0.45, d], [s * 0.03, 0.42, d * 1.2]], 0.022, 8, 5));
    }
    const g = merge(p);
    // mirrored halves flip winding; rebuild outward normals for the s = -1 feathers
    const pos = g.attributes.position, nor = g.attributes.normal, a = new T.Vector3(), b = new T.Vector3(), c = new T.Vector3(), n = new T.Vector3();
    for (let i = 0; i < pos.count; i += 3) {
      a.fromBufferAttribute(pos, i); b.fromBufferAttribute(pos, i + 1); c.fromBufferAttribute(pos, i + 2);
      n.copy(b).sub(a).cross(c.clone().sub(a));
      const m = new T.Vector3().fromBufferAttribute(nor, i).add(new T.Vector3().fromBufferAttribute(nor, i + 1)).add(new T.Vector3().fromBufferAttribute(nor, i + 2));
      if (n.dot(m) < 0) { pos.setXYZ(i + 1, c.x, c.y, c.z); pos.setXYZ(i + 2, b.x, b.y, b.z); const t = new T.Vector3().fromBufferAttribute(nor, i + 1), q = new T.Vector3().fromBufferAttribute(nor, i + 2); nor.setXYZ(i + 1, q.x, q.y, q.z); nor.setXYZ(i + 2, t.x, t.y, t.z); }
    }
    return fit(g, { y: 1, z: d });
  },
  flower(d = 0.04) {
    const p = [ball(0.13, 0, 0.5, 0, 1, 1, 0.4, 12)];
    for (let i = 0; i < 8; i++) p.push(at(spin(plate([[0.1, -0.05], [0.32, -0.12], [0.5, 0], [0.32, 0.12], [0.1, 0.05]], d, { smooth: true }), 0, 0, (i / 8) * Math.PI * 2), 0, 0.5));
    return fit(merge(p), { y: 1, z: d });
  },
  lion(d = 0.04) {
    const body = [[-0.62, 0], [-0.5, 0], [-0.46, 0.3], [-0.3, 0.38], [0.18, 0.36], [0.2, 0], [0.34, 0], [0.4, 0.38], [0.5, 0.5], [0.68, 0.54], [0.76, 0.64], [0.72, 0.78], [0.58, 0.95], [0.4, 0.98], [0.24, 0.84], [0.1, 0.7], [-0.4, 0.68], [-0.6, 0.6], [-0.66, 0.36]];
    return fit(merge(plate(body, d), tube([[-0.6, 0.58, 0], [-0.82, 0.7, 0], [-0.8, 0.95, 0], [-0.66, 1.0, 0]], 0.03, 10, 5), at(plate([[-0.1, 0], [0.02, 0], [0.04, 0.4], [-0.1, 0.4]], d * 0.8), -0.24, 0)), { y: 1, z: d });
  },
  bull(d = 0.04) {
    const body = [[-0.62, 0], [-0.5, 0], [-0.48, 0.32], [-0.3, 0.36], [0.2, 0.32], [0.22, 0], [0.34, 0], [0.38, 0.36], [0.56, 0.42], [0.74, 0.46], [0.84, 0.54], [0.78, 0.68], [0.6, 0.78], [0.42, 0.84], [0.2, 0.78], [-0.45, 0.74], [-0.64, 0.64], [-0.66, 0.36]];
    return fit(merge(plate(body, d), tube([[0.62, 0.76, 0], [0.7, 0.9, 0], [0.86, 0.96, 0]], 0.03, 8, 5), tube([[-0.62, 0.66, 0], [-0.74, 0.5, 0], [-0.72, 0.22, 0]], 0.022, 8, 5)), { y: 1, z: d });
  },
};

export const pomegranate = (r) => merge(ball(r, 0, r, 0, 1, 0.95, 1, 10), cyl(r * 0.45, r * 0.2, r * 0.5, 0, r * 1.85, 0, 6));
export const flameGeo = (h) => lathe([[0, 0], [0.18, 0.12], [0.24, 0.32], [0.15, 0.62], [0.05, 0.88], [0, 1]].map(([r, y]) => [r * h, y * h]), 10);

/** Oil lamp: shallow pinched bowl whose spout points to +Z, with its flame returned separately. */
export const lampBowl = (r) => merge(lathe([[0, 0], [r * 0.6, 0], [r, r * 0.45], [r * 1.02, r * 0.6], [r * 0.9, r * 0.55], [r * 0.5, r * 0.18], [0, r * 0.15]], 16), at(spin(new T.ConeGeometry(r * 0.42, r * 1.1, 8, 1).rotateX(Math.PI / 2), 0, 0, 0), 0, r * 0.42, r * 1.1));

/** Almond-blossom cup, bud and flower units for the lampstand; unit height, base at y=0. */
export const cup = (h) => lathe([[0, 0], [0.16, 0], [0.2, 0.15], [0.42, 0.5], [0.5, 0.82], [0.56, 1], [0.48, 1], [0.38, 0.6], [0, 0.35]].map(([r, y]) => [r * h, y * h]), 14);
export const knob = (h) => lathe([[0, 0], [0.2, 0.02], [0.46, 0.3], [0.5, 0.5], [0.46, 0.7], [0.2, 0.98], [0, 1]].map(([r, y]) => [r * h, y * h]), 14);
export const blossom = (h) => {
  const p = [lathe([[0, 0], [0.2, 0], [0.3, 0.4], [0.24, 0.6], [0, 0.6]].map(([r, y]) => [r * h, y * h]), 12)];
  for (let i = 0; i < 6; i++) p.push(at(spin(ball(0.3 * h, 0, 0, 0, 1.2, 0.35, 0.75, 10), 0, 0, 0.7).translate(0.42 * h, 0.55 * h, 0).rotateY((i / 6) * Math.PI * 2)));
  return fit(merge(p), { y: h });
};

export { ring };
