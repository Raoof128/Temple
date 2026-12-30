// Furniture used by the Tabernacle and repeated in the Temple. Local axes: long side on X, front faces +Z.
import * as T from 'three';
import { HB, at, ball, box, cyl, fit, lathe, merge, ring, rod, span, spin, tube, M4 } from './kit.js';
import { blossom, cup, flameGeo, knob, lampBowl, robedFigure, wing } from './figures.js';

const molding = (w, d, y, r = 0.035) => merge([-1, 1].flatMap((s) => [
  rod([-w / 2 - r, y, s * d / 2], [w / 2 + r, y, s * d / 2], r), rod([s * w / 2, y, -d / 2 - r], [s * w / 2, y, d / 2 + r], r)]));

export function ark(kit, id, place) {
  const c = kit.comp(id, place), [L, W, H] = [2.5, 1.5, 1.5], foot = 0.14;
  c.add('chest', 'gold', [span(-L / 2, L / 2, foot, H, -W / 2, W / 2), ...[-1, 1].flatMap((x) => [-1, 1].map((z) => box(0.24, foot, 0.24, x * (L / 2 - 0.12), 0, z * (W / 2 - 0.12))))]);
  c.add('molding', 'goldRelief', molding(L, W, H - 0.06, 0.045));
  for (const x of [-1, 1]) for (let i = 0; i < 3; i++) c.add('panel', 'goldRelief', span(x * L / 2 - 0.015, x * L / 2 + 0.015, 0.35, 1.2, -0.62 + i * 0.44, -0.62 + i * 0.44 + 0.36));
  for (const z of [-1, 1]) for (let i = 0; i < 5; i++) c.add('panel', 'goldRelief', span(-1.13 + i * 0.46, -1.13 + i * 0.46 + 0.42, 0.35, 1.2, z * W / 2 - 0.015, z * W / 2 + 0.015));
  const ringPos = [-1, 1].flatMap((x) => [-1, 1].map((z) => M4(x * (L / 2 + 0.11), 0.24, z * 0.6)));
  c.inst('ring', 'goldRelief', ring(0.11, 0.028, 0, 0, 0, 'z'), ringPos);
  c.inst('pole', 'gold', merge(rod([0, 0, -4.7], [0, 0, 4.7], 0.075, 14), ball(0.1, 0, 0, 4.7), ball(0.1, 0, 0, -4.7)), [-1, 1].map((x) => M4(x * (L / 2 + 0.11), 0.24, 0)));
  c.add('mercySeat', 'gold', span(-L / 2, L / 2, H, H + HB, -W / 2, W / 2));
  const seat = H + HB;
  const one = () => {
    const f = robedFigure(1.12, { arms: 'fold' }).scale(0.8, 1, 0.8).rotateY(Math.PI / 2); // faces +X
    const w = [-1, 1].map((s) => {
      const g = wing(1, 0.62, { lift: 0.55, n: 11 });
      fit(g, { x: 1.02 });
      g.computeBoundingBox();
      g.translate(-g.boundingBox.min.x, 0, 0).rotateZ(0.42).rotateY(-s * 0.1);
      return at(g, -0.04, 0.74, s * 0.24);
    });
    return merge(f, w);
  };
  c.inst('cherub', 'goldRelief', one(), [M4(-1.02, seat, 0, 0), M4(1.02, seat, 0, Math.PI)]);
  return c;
}

export function tablets(kit, id, place) {
  const c = kit.comp(id, place);
  const slab = () => { const s = new T.Shape(); s.moveTo(-0.3, 0).lineTo(0.3, 0).lineTo(0.3, 0.75).absarc(0, 0.75, 0.3, 0, Math.PI, false).lineTo(-0.3, 0); return new T.ExtrudeGeometry(s, { depth: 0.1, bevelEnabled: false, curveSegments: 12 }); };
  c.inst('tablet', 'stone', at(slab(), 0, 0, -0.05).rotateX(-Math.PI / 2), [M4(-0.45, 0.4, 0.4), M4(0.45, 0.4, 0.4)]);
  return c;
}

export function breadTable(kit, id, place) {
  const c = kit.comp(id, place), [L, W, H] = [2, 1, 1.5];
  c.add('frame', 'gold', [box(L, 0.09, W, 0, H - 0.09, 0), ...[-1, 1].flatMap((x) => [-1, 1].map((z) => cyl(0.065, 0.05, H - 0.09, x * (L / 2 - 0.09), 0, z * (W / 2 - 0.09), 14)))]);
  c.add('rim', 'goldRelief', [-1, 1].flatMap((s) => [span(-L / 2 + 0.03, L / 2 - 0.03, H - 0.09 - HB, H - 0.09, s * (W / 2 - 0.05) - 0.02, s * (W / 2 - 0.05) + 0.02), span(s * (L / 2 - 0.05) - 0.02, s * (L / 2 - 0.05) + 0.02, H - 0.09 - HB, H - 0.09, -W / 2 + 0.03, W / 2 - 0.03)]));
  c.add('molding', 'goldRelief', [molding(L, W, H - 0.045, 0.025), molding(L - 0.05, W - 0.05, H - 0.09 - HB, 0.018)]);
  c.inst('ring', 'goldRelief', ring(0.075, 0.02, 0, 0, 0, 'x'), [-1, 1].flatMap((x) => [-1, 1].map((z) => M4(x * (L / 2 - 0.09), H - 0.36, z * (W / 2 + 0.05)))));
  c.inst('pole', 'gold', rod([-1.9, 0, 0], [1.9, 0, 0], 0.05, 12), [-1, 1].map((z) => M4(0, H - 0.36, z * (W / 2 + 0.05))));
  const loaves = [];
  for (const s of [-1, 1]) for (let i = 0; i < 6; i++) loaves.push(M4(s * 0.48, H + 0.002 + i * 0.105, 0));
  c.inst('loaf', 'bread', lathe([[0, 0], [0.3, 0], [0.36, 0.04], [0.33, 0.085], [0, 0.1]], 22).scale(1.15, 1, 1.05), loaves);
  c.inst('frankincenseCup', 'goldRelief', lathe([[0, 0], [0.06, 0], [0.1, 0.08], [0.09, 0.08], [0.05, 0.02], [0, 0.02]], 16), [-1, 1].map((s) => M4(s * 0.48, H + 0.64, 0)));
  c.inst('vessel', 'goldRelief', lathe([[0, 0], [0.05, 0], [0.04, 0.03], [0.09, 0.12], [0.05, 0.22], [0.06, 0.26], [0.045, 0.26], [0.035, 0.2], [0, 0.18]], 16), [M4(0, H, 0.25), M4(0, H, -0.25), M4(0.02, H, 0)]);
  return c;
}

/** Seven branched stand laid out by the handbreadth scheme of b. Menahot 28b (18 handbreadths). */
export function lampstand(kit, id, place) {
  const c = kit.comp(id, place), h = HB, r = 0.055;
  const X = [0, 2.6, 5.2, 7.8].map((v) => v * h), top = 14.4, shaft = [], cups = [], knobs = [], flowers = [];
  // base: three handbreadths including its flower
  shaft.push(lathe([[0, 0], [2.6, 0], [2.6, 0.35], [2.1, 0.5], [1.5, 0.9], [0.8, 1.5], [0.42, 2], [0, 2]].map(([a, b]) => [a * h, b * h]), 6), cyl(r, r * 1.25, 16.2 * h, 0, 1.8 * h, 0, 14));
  flowers.push(M4(0, 2 * h, 0, 0, 1 * h));
  cups.push(M4(0, 5 * h, 0, 0, 0.45 * h)); knobs.push(M4(0, 5.4 * h, 0, 0, 0.35 * h)); flowers.push(M4(0, 5.7 * h, 0, 0, 0.35 * h));
  [[8, 3], [10, 2], [12, 1]].forEach(([y, k]) => {
    knobs.push(M4(0, y * h, 0, 0, 1 * h));
    for (const s of [-1, 1]) {
      const y0 = (y + 0.5) * h, y1 = top * h, pts = [];
      for (let i = 0; i <= 10; i++) { const a = (i / 10) * Math.PI / 2; pts.push([s * X[k] * Math.sin(a), y1 - (y1 - y0) * Math.cos(a), 0]); }
      shaft.push(tube(pts, r * 0.85, 26, 10), cyl(r * 0.8, r * 0.85, (18 - top) * h, s * X[k], y1, 0, 12));
    }
  });
  const heads = [0, ...X.slice(1), ...X.slice(1).map((x) => -x)];
  for (const x of heads) {
    for (let i = 0; i < 3; i++) cups.push(M4(x, (top + i * 0.8) * h, 0, 0, 0.8 * h));
    knobs.push(M4(x, (top + 2.4) * h, 0, 0, 0.6 * h));
    flowers.push(M4(x, (top + 3) * h, 0, 0, 0.6 * h));
  }
  c.add('stand', 'gold', shaft);
  c.inst('cup', 'goldRelief', cup(1), cups);
  c.inst('bud', 'goldRelief', knob(1), knobs);
  c.inst('flower', 'goldRelief', blossom(1), flowers);
  c.inst('lamp', 'gold', lampBowl(0.13), heads.map((x) => M4(x, 18 * h, 0)));
  c.inst('flame', 'flame', flameGeo(0.2), heads.map((x) => M4(x, 18 * h + 0.08, 0.17)), { shadow: false });
  return c;
}

export function incenseAltar(kit, id, place) {
  const c = kit.comp(id, place);
  c.add('body', 'gold', box(1, 2, 1));
  c.add('molding', 'goldRelief', [molding(1, 1, 1.9, 0.04), molding(1.02, 1.02, 0.08, 0.03)]);
  c.inst('horn', 'goldRelief', at(spin(new T.ConeGeometry(0.11, 0.26, 4, 1), 0, Math.PI / 4), 0, 0.13), [-1, 1].flatMap((x) => [-1, 1].map((z) => M4(x * 0.4, 2, z * 0.4))));
  c.inst('ring', 'goldRelief', ring(0.09, 0.024, 0, 0, 0, 'z'), [-1, 1].map((x) => M4(x * 0.58, 1.72, 0)));
  c.inst('pole', 'gold', rod([0, 0, -1.5], [0, 0, 1.5], 0.05, 12), [-1, 1].map((x) => M4(x * 0.58, 1.72, 0)));
  c.add('incense', 'ember', lathe([[0.26, 0], [0.18, 0.07], [0, 0.1]], 14).translate(0, 2, 0), { shadow: false });
  return c;
}

/** High priest in the garments of Exodus 28. */
export function highPriest(kit, id, place) {
  const c = kit.comp(id, place), H = 3.85, u = H / 10;
  const L = (pts, seg = 28) => lathe(pts.map(([r, y]) => [r * u, y * u]), seg).scale(1, 1, 0.74);
  c.add('tunic', 'linen', L([[0, 0.1], [1.62, 0.1], [1.5, 1.4], [1.2, 1.6]]));
  c.add('robe', 'blue', L([[1.72, 0.95], [1.66, 1.0], [1.36, 3.2], [1.08, 5.4], [1.24, 7.0], [1.3, 7.7], [0.9, 8.2], [0.42, 8.38]]));
  for (const s of [-1, 1]) {
    c.add('sleeve', 'linen', tube([[s * 1.15 * u, 7.6 * u, 0], [s * 1.62 * u, 6.2 * u, 0.2 * u], [s * 1.35 * u, 5.2 * u, 1.0 * u]], 0.31 * u, 14, 10));
    c.add('body', 'skin', [ball(0.24 * u, s * 1.3 * u, 5.0 * u, 1.18 * u), ball(0.36 * u, s * 0.5 * u, 0.18 * u, 0.7 * u, 1, 0.5, 1.9)]);
  }
  const hem = Array.from({ length: 24 }, (_, i) => { const a = (i / 24) * Math.PI * 2; return [Math.cos(a) * 1.72 * u, 0.86 * u, Math.sin(a) * 1.28 * u]; });
  c.inst('bell', 'gold', lathe([[0, 0], [0.1, 0], [0.07, 0.12], [0.03, 0.18], [0, 0.18]].map(([r, y]) => [r * u, y * u]), 8), hem.filter((_, i) => i % 2 === 0).map((p) => M4(...p)));
  ['blue', 'purple', 'scarlet'].forEach((m, k) => c.inst('pomegranate', m, ball(0.1 * u, 0, 0.06 * u, 0, 1, 1, 1, 8), hem.filter((_, i) => i % 6 === 1 + k * 2).map((p) => M4(...p))));
  c.add('ephod', 'screen', L([[1.42, 3.6], [1.12, 5.35], [1.28, 7.0], [1.3, 7.3]]).scale(1.03, 1, 1.05));
  c.add('band', 'scarlet', L([[1.16, 5.2], [1.18, 5.25], [1.17, 5.6], [1.14, 5.65]]).scale(1.05, 1, 1.08));
  for (const s of [-1, 1]) c.add('shoulderStrap', 'screen', tube([[s * 0.82 * u, 7.1 * u, 0.98 * u], [s * 0.85 * u, 8.1 * u, 0.35 * u], [s * 0.82 * u, 7.4 * u, -0.95 * u]], 0.15 * u, 14, 8).scale(1, 1, 1));
  c.inst('shoulderStone', 'onyx', ball(0.2 * u, 0, 0, 0, 1.2, 0.5, 1), [-1, 1].map((s) => M4(s * 0.85 * u, 8.2 * u, 0.3 * u)));
  const zc = 1.12 * u; // breastpiece: a span (half a cubit) square
  c.add('breastpiece', 'screen', box(0.5, 0.5, 0.05, 0, 6.75 * u - 0.25, zc));
  const gems = ['gemRed', 'gemYellow', 'gemGreen', 'gemPale', 'gemBlue', 'gemGreen', 'gemRed', 'gemPale', 'gemViolet', 'gemYellow', 'onyx', 'gemRed'];
  gems.forEach((g, i) => c.add('stone', g, box(0.085, 0.085, 0.04, (1.0 - (i % 3)) * -0.145, 6.75 * u + 0.145 - Math.floor(i / 3) * 0.115, zc + 0.03)));
  c.add('chain', 'gold', [-1, 1].map((s) => rod([s * 0.23, 6.75 * u + 0.24, zc + 0.02], [s * 0.8 * u, 7.9 * u, 0.55 * u], 0.012, 6)));
  c.add('body', 'skin', [ball(0.7 * u, 0, 9.15 * u, 0.04 * u, 0.86, 1.08, 0.95, 20), cyl(0.3 * u, 0.36 * u, 0.7 * u, 0, 8.2 * u, 0)]);
  c.add('beard', 'hair', ball(0.52 * u, 0, 8.72 * u, 0.26 * u, 0.95, 1.05, 0.8, 16));
  c.add('turban', 'linen', [0, 1, 2].map((i) => spin(new T.TorusGeometry((0.6 - i * 0.12) * u, 0.24 * u, 10, 24), Math.PI / 2, 0, i % 2 ? 0.08 : -0.08).translate(0, (9.6 + i * 0.26) * u, 0)).concat(ball(0.5 * u, 0, 10.05 * u, 0)));
  c.add('crown', 'gold', new T.CylinderGeometry(0.86 * u, 0.86 * u, 0.26 * u, 20, 1, true, -0.75, 1.5).translate(0, 9.62 * u, 0.02));
  return c;
}
