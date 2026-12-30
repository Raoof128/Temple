// Solomon's Temple of 1 Kings 6-7 and 2 Chronicles 3-4, in cubits.
// z = 0 is the inner face of the front wall of the main hall; west is -Z. House floor sits on the podium.
import * as T from 'three';
import { HB, FINGER, Kit, M4, at, ball, box, cyl, fit, lathe, merge, ring, rod, span, spin, tube, plate, wall } from './kit.js';
import { ark, breadTable, highPriest, incenseAltar, lampstand, tablets } from './furniture.js';
import { flameGeo, ox, pomegranate, relief, robedFigure, wing } from './figures.js';

export const PORCH_VARIANTS = {
  house: { label: 'As high as the house, 30 cubits (inferred)', h: 30 },
  low: { label: '20 cubits (some Greek and Syriac witnesses)', h: 20 },
  tower: { label: '120 cubits (Hebrew text of 2 Chronicles 3:4)', h: 120 },
};
export const PODIUM = 3;
const HALF = 10, LEN = 60, HEK = 40, WALL = [6, 5, 4, 3], STOREY = 5, OUT = 21, OUTW = 5; // see registry for the verses

function pillar(kit, id, x) {
  const c = kit.comp(id, { x, y: PODIUM, z: 20.5 }), R = 12 / (2 * Math.PI), th = 4 * FINGER;
  c.add('shaft', 'bronze', lathe([[R - th, 0], [R, 0], [R, 18], [R - th, 18], [R - th, 0]], 64), { uv: 'cube' });
  c.add('footing', 'stoneDark', cyl(R + 0.5, R + 0.6, 0.01, 0, 0, 0, 48));
  const y = 18;
  c.add('capital', 'bronze', lathe([[0, 0], [R + 0.08, 0], [R + 0.16, 0.12], [R + 0.05, 0.24], [2.2, 0.6], [2.42, 1.15], [2.36, 1.7], [2.02, 2.15], [1.75, 2.5], [1.72, 3.1], [1.9, 3.9], [2.3, 4.7], [2.36, 5], [2.2, 5], [0, 4.7]], 56).translate(0, y, 0));
  const petals = [], petal = plate([[-0.18, 0], [-0.52, 1.6], [-0.5, 2.9], [0, 4], [0.5, 2.9], [0.52, 1.6], [0.18, 0]], 0.05, { smooth: true });
  const pp = petal.attributes.position; // curl each petal outwards towards the tip
  for (let i = 0; i < pp.count; i++) { const k = Math.max(0, pp.getY(i)) / 4; pp.setZ(i, pp.getZ(i) - 0.28 * Math.sin(k * Math.PI) + 0.95 * k ** 3); }
  petal.computeVertexNormals(); fit(petal, { y: 4 });
  petal.computeBoundingBox(); petal.translate(0, -petal.boundingBox.min.y, 0);
  for (let i = 0; i < 12; i++) { const a = (i / 12) * Math.PI * 2; petals.push(M4(Math.sin(a) * 1.98, y + 1, Math.cos(a) * 1.98, a)); }
  c.inst('lily', 'bronze', petal, petals);
  const net = [], rr = (h) => 2.44 - Math.abs(h - 1.15) * 0.42;
  for (let i = 0; i < 40; i++) for (const s of [-1, 1]) {
    const pts = []; for (let k = 0; k <= 4; k++) { const h = 0.55 + k * 0.32, a = (i / 40) * Math.PI * 2 + s * k * 0.12; pts.push([Math.sin(a) * rr(h), y + h, Math.cos(a) * rr(h)]); }
    net.push(tube(pts, 0.022, 6, 4));
  }
  c.add('network', 'bronzeDark', net);
  const pom = []; // two rows of one hundred
  for (const h of [0.3, 1.78]) for (let i = 0; i < 100; i++) { const a = (i / 100) * Math.PI * 2; pom.push(M4(Math.sin(a) * (rr(h) + 0.1), y + h, Math.cos(a) * (rr(h) + 0.1), a)); }
  c.inst('pomegranate', 'bronze', pomegranate(0.07), pom);
  const chains = [];
  for (let i = 0; i < 7; i++) { const a0 = (i / 7) * Math.PI * 2, pts = []; for (let k = 0; k <= 8; k++) { const f = k / 8, a = a0 + f * (Math.PI * 2 / 7), h = 1.75 - Math.sin(f * Math.PI) * 0.95; pts.push([Math.sin(a) * (rr(h) + 0.06), y + h, Math.cos(a) * (rr(h) + 0.06)]); } chains.push(M4(0, 0, 0)); c.add('wreath', 'bronze', tube(pts, 0.05, 20, 6)); }
  return c;
}

export function seaProfile() {
  const r = 30 / (2 * Math.PI); // the thirty cubit line fits the body; the ten cubit span fits the flared lily brim
  return { r, outer: [[0, 0], [2.6, 0], [3.7, 0.22], [4.4, 0.75], [r, 1.5], [r, 3.95], [r + 0.03, 4.3], [r + 0.12, 4.7], [5, 5]], t: HB };
}
/** Liquid volume of the sea to the brim, in cubic cubits (Pappus/frustum sum over the inner profile). */
export function seaVolume() {
  const { outer, t } = seaProfile(), inner = outer.map(([r, y]) => [Math.max(0, r - t), Math.max(t, y)]);
  let v = 0;
  for (let i = 1; i < inner.length; i++) { const [a, y0] = inner[i - 1], [b, y1] = inner[i]; v += (Math.PI * (y1 - y0) * (a * a + a * b + b * b)) / 3; }
  return v;
}

function sea(kit) {
  const c = kit.comp('tmp.sea', { x: -36, z: 38 }), { outer, t, r } = seaProfile(), hOx = 3.6, base = hOx * 0.985;
  const inner = outer.map(([a, y]) => [Math.max(0, a - t), Math.max(t, y)]).reverse();
  c.add('basin', 'bronze', lathe([...outer, ...inner], 128).translate(0, base, 0));
  const buds = [];
  for (const y of [4.42, 4.2]) for (let i = 0; i < 300; i++) { const a = ((i + (y > 4.3 ? 0.5 : 0)) / 300) * Math.PI * 2, q = r + (y > 4.3 ? 0.075 : 0.045); buds.push(M4(Math.sin(a) * q, base + y, Math.cos(a) * q)); }
  c.inst('gourd', 'bronze', ball(0.045, 0, 0, 0, 0.9, 1.4, 0.9, 6), buds);
  const lily = plate([[-0.18, 0], [-0.4, 0.45], [0, 1], [0.4, 0.45], [0.18, 0]], 0.03, { smooth: true });
  c.inst('petal', 'bronze', fit(lily, { y: 0.55 }).translate(0, -0.05, 0), Array.from({ length: 36 }, (_, i) => { const a = (i / 36) * Math.PI * 2; return M4(Math.sin(a) * (r + 0.14), base + 4.5, Math.cos(a) * (r + 0.14), a, 1, 0.3); }));
  c.add('water', 'water', cyl(r - t + 0.02, r - t + 0.02, 0.01, 0, base + 4.35, 0, 64), { shadow: false });
  const oxen = [];
  for (const a of [0, Math.PI / 2, Math.PI, -Math.PI / 2]) for (const k of [-1, 0, 1]) { const f = new T.Vector3(k * 2.15, 0, 5.0).applyAxisAngle(new T.Vector3(0, 1, 0), a); oxen.push(M4(f.x, 0, f.z, a)); }
  c.inst('ox', 'bronze', ox(hOx), oxen);
  return c;
}

function stand(kit, id, place) {
  const c = kit.comp(id, place), w = 2;
  c.add('frame', 'bronze', [
    ...[-1, 1].flatMap((x) => [-1, 1].map((z) => span(x * w - (x > 0 ? 0.26 : 0), x * w + (x < 0 ? 0.26 : 0), 0.62, 3, z * w - (z > 0 ? 0.26 : 0), z * w + (z < 0 ? 0.26 : 0)))),
    ...[1.5, 2.84].flatMap((y) => [-1, 1].flatMap((s) => [span(-w, w, y, y + 0.16, s * w - (s > 0 ? 0.2 : 0), s * w + (s < 0 ? 0.2 : 0)), span(s * w - (s > 0 ? 0.2 : 0), s * w + (s < 0 ? 0.2 : 0), y, y + 0.16, -w, w)])),
    span(-w + 0.1, w - 0.1, 2.9, 3, -w + 0.1, w - 0.1),
  ]);
  c.add('panel', 'bronzeDark', [-1, 1].flatMap((s) => [span(-w + 0.2, w - 0.2, 1.6, 2.9, s * (w - 0.12) - 0.03, s * (w - 0.12) + 0.03), span(s * (w - 0.12) - 0.03, s * (w - 0.12) + 0.03, 1.6, 2.9, -w + 0.2, w - 0.2)]));
  const place3 = (g, mat, part, off, s) => c.inst(part, mat, g, [0, 1, 2, 3].map((k) => { const a = k * Math.PI / 2, v = new T.Vector3(off, 1.72, w - 0.07).applyAxisAngle(new T.Vector3(0, 1, 0), a); return M4(v.x, v.y, v.z, a, s); }));
  place3(relief.lion(0.09), 'bronze', 'lion', -1.12, [0.62, 0.82, 1]);
  place3(relief.cherub(0.09), 'bronze', 'cherub', 0, [1.1, 1.05, 1]);
  place3(relief.bull(0.09), 'bronze', 'bull', 1.12, [0.62, 0.82, 1]);
  const spokes = Array.from({ length: 8 }, (_, i) => { const a = (i / 8) * Math.PI * 2; return rod([0, Math.sin(a) * 0.12, Math.cos(a) * 0.12], [0, Math.sin(a) * 0.68, Math.cos(a) * 0.68], 0.035, 6); });
  const wheel = merge(new T.TorusGeometry(0.69, 0.06, 8, 32).rotateY(Math.PI / 2), spokes, rod([-0.12, 0, 0], [0.12, 0, 0], 0.14, 12));
  fit(wheel, { y: 1.5, z: 1.5 });
  c.inst('wheel', 'bronze', wheel, [-1, 1].flatMap((x) => [-1, 1].map((z) => M4(x * 1.5, 0.75, z * 1.12))));
  c.add('axle', 'bronzeDark', [-1, 1].map((z) => rod([-1.98, 0.75, z * 1.12], [1.98, 0.75, z * 1.12], 0.07, 10)));
  c.add('band', 'bronze', lathe([[1.5, 3], [1.62, 3], [1.62, 3.5], [1.5, 3.5], [1.5, 3]], 40));
  c.inst('palm', 'bronze', relief.palm(0.05), [0, 1, 2, 3].map((k) => M4(Math.sin(k * Math.PI / 2 + Math.PI / 4) * 2.2, 3, Math.cos(k * Math.PI / 2 + Math.PI / 4) * 2.2, k * Math.PI / 2 + Math.PI / 4, [0.55, 0.62, 1]))); // 1 Kings 7:36
  c.add('wreath', 'bronze', new T.TorusGeometry(1.62, 0.07, 8, 48).rotateX(Math.PI / 2).translate(0, 3.42, 0)); // 1 Kings 7:29, 7:36
  c.add('mouth', 'bronze', lathe([[0.62, 3], [0.75, 3], [0.75, 4], [0.62, 4], [0.62, 3]], 32));
  c.add('support', 'bronze', [-1, 1].flatMap((x) => [-1, 1].map((z) => tube([[x * 1.85, 2.95, z * 1.85], [x * 1.55, 3.6, z * 1.55], [x * 1.2, 4.1, z * 1.2]], 0.1, 12, 8))));
  c.add('basin', 'bronze', lathe([[0, 3.95], [0.8, 3.95], [1.45, 4.25], [1.8, 4.75], [1.88, 5.05], [2, 5.2], [1.92, 5.22], [1.8, 5.08], [1.7, 4.78], [1.38, 4.33], [0.75, 4.05], [0, 4.03]], 48));
  c.add('water', 'water', cyl(1.72, 1.72, 0.01, 0, 4.9, 0, 40), { shadow: false });
  return c;
}

/** Repeat a finished component; geometry is shared, each copy is flagged so units can be counted. */
function repeat(kit, id, make, places) {
  const parent = kit.comp(id), inner = make(new Kit(kit.mats, parent.group));
  inner.group.userData.unit = true;
  places.forEach((p, i) => {
    const g = i === 0 ? inner.group : inner.group.clone();
    g.position.set(p.x ?? 0, p.y ?? 0, p.z ?? 0); g.rotation.y = p.ry ?? 0;
    if (i) { g.userData = { ...inner.group.userData }; parent.group.add(g); }
  });
}

export function buildTemple(mats, { porch = 'house' } = {}) {
  const root = new T.Group(); root.name = 'temple';
  const kit = new Kit(mats, root), P = PODIUM, PH = PORCH_VARIANTS[porch].h;
  const W = -LEN; // west end of the interior

  // ---- Podium and steps -----------------------------------------------------------------
  const pd = kit.comp('tmp.podium');
  pd.add('platform', 'stoneDark', [span(-28, 28, 0, P, W - 18, 8), span(-16, 16, 0, P, 8, 26)]);
  pd.add('step', 'stoneDark', Array.from({ length: 6 }, (_, i) => span(-8, 8, 0, P - (i + 1) * 0.43, 26 + i, 27 + i)));

  // ---- House walls, stepped back one cubit at each storey --------------------------------
  const wl = kit.comp('tmp.walls', { y: P, layer: 4 });
  const winZ = [-4, -12, -20, -28, -36], winY = [18, 23], winW = 1.8;
  const openings = winZ.map((z) => [z - winW / 2, z + winW / 2, ...winY]);
  const bands = [[0, 5, 0], [5, 10, 1], [10, 15, 2], [15, 30, 3]];
  for (const s of [-1, 1]) wl.add(s > 0 ? 'northWall' : 'southWall', 'stone', bands.map(([a, b, k]) => { const [p, q] = s > 0 ? [HALF, HALF + WALL[k]] : [-HALF - WALL[k], -HALF]; return wall(W, 6, a, b, p, q, k === 3 ? openings : [], 'z'); }));
  wl.add('westWall', 'stone', bands.map(([a, b, k]) => span(-HALF - WALL[k], HALF + WALL[k], a, b, W - WALL[k], W)));
  wl.add('eastWall', 'stone', wall(-HALF, HALF, 0, 30, 0, 6, [[-2.5, 2.5, 0, 10]]));

  // ---- Windows --------------------------------------------------------------------------
  const wn = kit.comp('tmp.windows', { y: P, layer: 4 }), fr = (k) => { const g = 0.22 * k, h = winY[1] - winY[0]; return merge(span(-winW / 2 - 0.25 + g - 0.02, -winW / 2 + g, 0, h, 0, 0.25), span(winW / 2 - g, winW / 2 + 0.27 - g, 0, h, 0, 0.25), span(-winW / 2 + g, winW / 2 - g, h - 0.25 - g, h - g, 0, 0.25), span(-winW / 2 + g, winW / 2 - g, g * 0.6, 0.25 + g * 0.6, 0, 0.25)); };
  const wm = (d) => winZ.flatMap((z) => [-1, 1].map((s) => M4(s * (HALF + 3 - d), winY[0], z, s * Math.PI / 2)));
  [0, 1, 2].forEach((k) => wn.inst('frame', 'stoneDark', fr(k), wm(0.2 + k * 0.28)));
  wn.inst('lattice', 'cedar', merge(...[-0.45, -0.15, 0.15, 0.45].map((x) => box(0.07, 4.6, 0.07, x, 0.2, 0)), ...Array.from({ length: 11 }, (_, i) => box(1.3, 0.07, 0.07, 0, 0.4 + i * 0.42, 0))), wm(1.6));

  // ---- Porch ----------------------------------------------------------------------------
  const pc = kit.comp('tmp.porch', { y: P, layer: 4 }), gateH = Math.min(24, PH - 3);
  pc.add('sideWall', 'stone', [span(HALF, HALF + 3, 0, PH, 6, 17.5), span(-HALF - 3, -HALF, 0, PH, 6, 17.5)]);
  pc.add('front', 'stone', wall(-HALF, HALF, 0, PH, 16, 17.5, [[-7, 7, 0, gateH]]));
  pc.add('floor', 'stoneDark', span(-HALF, HALF, 0, 0.02, 6, 16));
  pc.add('cladding', 'goldWall', [span(HALF - 0.05, HALF, 0, PH, 6, 16), span(-HALF, -HALF + 0.05, 0, PH, 6, 16)]);
  if (PH > 30) pc.add('back', 'stone', span(-HALF - 3, HALF + 3, 31.5, PH, 4.5, 6));
  pc.add('roof', 'cedar', span(-HALF - 3, HALF + 3, PH, PH + 1.2, PH > 30 ? 4.5 : 6, 17.5), { layer: 1 });
  pc.add('cornice', 'stone', [span(-HALF - 3.5, HALF + 3.5, PH + 1.2, PH + 1.7, 5.9, 18), ...Array.from({ length: 9 }, (_, i) => span(-13 + i * 3, -11.6 + i * 3, PH + 1.7, PH + 2.8, 16.6, 17.8))], { layer: 1 });

  pillar(kit, 'tmp.jachin', -5.4); // right hand, south
  pillar(kit, 'tmp.boaz', 5.4); // left hand, north

  // ---- Side chambers --------------------------------------------------------------------
  const ch = kit.comp('tmp.chambers', { y: P, layer: 3 }), zEnd = W - 11, zF = 2, well = -4.5;
  for (let k = 0; k < 3; k++) {
    const y = k * STOREY, a = HALF + WALL[k], zw = W - WALL[k];
    ch.add(`floor${k + 1}`, 'cedar', span(a, OUT, y, y + 0.4, zEnd, zF));
    ch.add(`floorSouth${k + 1}`, 'cedar', span(-OUT, -a, y, y + 0.4, zEnd, k ? well : zF));
    ch.add(`floorWest${k + 1}`, 'cedar', span(-a, a, y, y + 0.4, zEnd, zw));
    const parts = [];
    for (const s of [-1, 1]) for (let i = 1; i <= 12; i++) { const z = zF - i * (zF - zEnd) / 12.0 + 0.01; if (i < 12) parts.push(s > 0 ? span(a, OUT - 1.8, y + 0.4, y + STOREY, z - 0.25, z + 0.25) : span(-OUT + 1.8, -a, y + 0.4, y + STOREY, z - 0.25, z + 0.25)); }
    for (let i = 0; i <= 6; i++) { const x = -10.5 + i * 3.5; parts.push(span(x - 0.25, x + 0.25, y + 0.4, y + STOREY, zEnd + 1.8, zw)); }
    ch.add('partition', 'cedar', parts);
  }
  ch.add('roof', 'cedar', [span(HALF + 3, OUT + OUTW, 15, 15.9, zEnd - OUTW, 6), span(-OUT - OUTW, -HALF - 3, 15, 15.9, zEnd - OUTW, 6), span(-HALF - 3, HALF + 3, 15, 15.9, zEnd - OUTW, W - 3)], { layer: 1 });
  const slit = (z) => [z - 0.35, z + 0.35], cell = (zF - zEnd) / 12, slits = (door) => Array.from({ length: 12 }, (_, i) => zF - (i + 0.5) * cell).flatMap((z, i) => (door && i === 0 ? [[z - 1.2, z + 1.2, 0, 4.2]] : [0, 1, 2].map((k) => [...slit(z), k * 5 + 2.4, k * 5 + 4]))).sort((a, b) => a[0] - b[0]);
  ch.add('outerWall', 'stone', [wall(zEnd - OUTW, 6, 0, 15, OUT, OUT + OUTW, slits(false), 'z'), wall(zEnd - OUTW, 6, 0, 15, -OUT - OUTW, -OUT, slits(true), 'z'), span(-OUT, OUT, 0, 15, zEnd - OUTW, zEnd), span(HALF + 3, OUT, 0, 15, zF, 6), span(-OUT, -HALF - 3, 0, 15, zF, 6)]);
  const steps = [];
  for (let i = 0; i < 40; i++) steps.push(M4(-18.4, 0.25 + i * 0.25, -1.3, -i * (Math.PI * 2 / 20)));
  ch.inst('stair', 'cedar', box(1.9, 0.14, 0.62, 1.05, 0, 0), steps);
  ch.add('newel', 'cedar', cyl(0.2, 0.2, 14.5, -18.4, 0, -1.3, 12));

  // ---- Roof and ceilings ----------------------------------------------------------------
  const rf = kit.comp('tmp.roof', { y: P, layer: 1 });
  rf.inst('beam', 'cedar', box(26, 0.8, 0.8, 0, 30, 0), Array.from({ length: 26 }, (_, i) => M4(0, 0, 4 - i * 2.6)));
  rf.add('planking', 'cedar', span(-13, 13, 30.8, 31.3, W - 3, 6));
  rf.add('plaster', 'stone', span(-13, 13, 31.3, 31.7, W - 3, 6));
  rf.add('parapet', 'stone', [span(-13.5, -12.5, 31.3, 33, W - 3.5, 6), span(12.5, 13.5, 31.3, 33, W - 3.5, 6), span(-12.5, 12.5, 31.3, 33, W - 3.5, W - 2.5)]);
  const up = kit.comp('tmp.upper', { y: P, layer: 2 });
  up.add('floor', 'cedar', span(-HALF, HALF, 20, 20.8, W, -HEK));
  up.add('cladding', 'goldWall', [span(HALF - 0.05, HALF, 20.8, 30, W, -HEK), span(-HALF, -HALF + 0.05, 20.8, 30, W, -HEK), span(-HALF, HALF, 20.8, 30, W, W + 0.05)]);

  // ---- Interior panelling, floors, partition ---------------------------------------------
  const hk = kit.comp('tmp.hekhal', { y: P, layer: 5 }), db = kit.comp('tmp.debir', { y: P, layer: 5 });
  hk.add('floor', 'goldWall', span(-HALF, HALF, 0, 0.02, -HEK, 0), { layer: 0 });
  db.add('floor', 'goldWall', span(-HALF, HALF, 0, 0.02, W, -HEK), { layer: 0 });
  for (const s of [-1, 1]) {
    const [p, q] = s > 0 ? [HALF - 0.05, HALF] : [-HALF, -HALF + 0.05];
    hk.add('panelling', 'goldWall', wall(-HEK, 0, 0, 30, p, q, openings, 'z'));
    db.add('panelling', 'goldWall', span(p, q, 0, 20, W, -HEK));
  }
  hk.add('panelling', 'goldWall', wall(-HALF, HALF, 0, 30, -0.05, 0, [[-2.5, 2.5, 0, 10]]));
  db.add('panelling', 'goldWall', span(-HALF, HALF, 0, 20, W, W + 0.05));
  db.add('ceiling', 'goldWall', span(-HALF, HALF, 19.95, 20, W, -HEK), { layer: 2 });
  db.add('partition', 'goldWall', wall(-HALF, HALF, 0, 30, -HEK - 0.4, -HEK + 0.4, [[-2, 2, 0, 8]]));

  const palms = [], cherubs = [], flowers = [], dp = [], dc = [], df = [], gems = [];
  const side = (s, x, y, z, h) => M4(s * x, y, z, -s * Math.PI / 2, [h * 0.92, h, 6]);
  for (const s of [-1, 1]) {
    for (let i = 0; i < 16; i++) {
      const z = -1.25 - i * 2.5;
      for (const [y, h] of [[1.2, 5], [8.2, 5], [24.2, 4.8]]) ((i + (y > 5 && y < 20 ? 1 : 0)) % 2 ? palms : cherubs).push(side(s, 9.93, y, z, i % 2 ? h : h));
      for (const y of [6.75, 14.1, 16]) { flowers.push(side(s, 9.93, y, z, 1)); gems.push(M4(s * 9.8, y + 0.5, z)); }
    }
    for (let i = 0; i < 8; i++) {
      const z = -HEK - 1.45 - i * 2.45;
      for (const [y, h] of [[1.2, 5], [8.2, 5], [15, 4.2]]) ((i + (y > 5 && y < 12 ? 1 : 0)) % 2 ? dp : dc).push(side(s, 9.93, y, z, h));
      for (const y of [6.75, 13.7]) { df.push(side(s, 9.93, y, z, 1)); gems.push(M4(s * 9.8, y + 0.5, z)); }
    }
  }
  for (let i = 0; i < 8; i++) {
    const x = -8.75 + i * 2.5;
    for (const [y, h] of [[1.2, 5], [8.2, 5], [15, 4.2]]) ((i + (y > 5 && y < 12 ? 1 : 0)) % 2 ? dp : dc).push(M4(x, y, W + 0.07, 0, [h * 0.92, h, 6]));
    for (const y of [6.75, 13.7]) df.push(M4(x, y, W + 0.07, 0, [1, 1, 6]));
    for (const [y, h] of [[1.2, 5], [9.6, 5], [16.5, 5], [24, 4.8]]) if (y > 9 || Math.abs(x) > 4) ((i + (y > 9 && y < 16 ? 1 : 0)) % 2 ? palms : cherubs).push(M4(x, y, -HEK + 0.42, 0, [h * 0.92, h, 6]));
    for (const [y, h] of [[1.2, 5], [12, 5], [20, 5]]) if (y > 9 || Math.abs(x) > 4) (i % 2 ? palms : cherubs).push(M4(x, y, -0.07, Math.PI, [h * 0.92, h, 6]));
  }
  hk.inst('palm', 'goldRelief', relief.palm(), palms); hk.inst('cherubCarving', 'goldRelief', relief.cherub(), cherubs); hk.inst('openFlower', 'goldRelief', relief.flower(), flowers);
  db.inst('palm', 'goldRelief', relief.palm(), dp); db.inst('cherubCarving', 'goldRelief', relief.cherub(), dc); db.inst('openFlower', 'goldRelief', relief.flower(), df);
  hk.inst('gem', 'gemBlue', ball(0.1, 0, 0, 0, 1, 1, 1, 8), gems.filter((_, i) => i % 3 === 0)); hk.inst('gem', 'gemRed', ball(0.1, 0, 0, 0, 1, 1, 1, 8), gems.filter((_, i) => i % 3 === 1)); hk.inst('gem', 'gemGreen', ball(0.1, 0, 0, 0, 1, 1, 1, 8), gems.filter((_, i) => i % 3 === 2));

  // ---- Doors ----------------------------------------------------------------------------
  const nested = (n, half, h, step, depth) => Array.from({ length: n }, (_, i) => { const a = half + i * step, z0 = i * depth; return [span(-a - step, -a, 0, h + (i + 1) * step, z0, z0 + depth), span(a, a + step, 0, h + (i + 1) * step, z0, z0 + depth), span(-a, a, h + i * step, h + (i + 1) * step, z0, z0 + depth)]; });
  const leaf = (w, h) => { const g = [box(w - 0.02, h, 0.16, w / 2, 0.02, 0)]; return merge(g); };
  const deco = (c, w, h, m4s, rows) => { rows.forEach(([y, hh], r) => { const g = r % 2 ? relief.palm() : relief.cherub(); for (const f of [1, -1]) c.inst('carving', 'goldRelief', g.clone(), m4s.map((m) => m.clone().multiply(M4(w / 2, y, f * 0.09, f > 0 ? 0 : Math.PI, [Math.min(w * 0.95, hh * 0.9), hh, 3])))); }); };
  const d1 = kit.comp('tmp.doorsDebir', { y: P, z: -HEK + 0.4, layer: 5 });
  nested(5, 2, 8, 0.2, 0.09).forEach((g) => d1.add('frame', 'olive', g));
  const h1 = [M4(-2, 0, 0.02, -1.95), M4(2, 0, 0.02, Math.PI + 1.95)];
  d1.inst('leaf', 'gold', leaf(2, 7.95), h1); deco(d1, 2, 8, h1, [[0.5, 2.0], [3.05, 2.0], [5.6, 2.0]]);
  const blooms = (c, w, leaves, ys) => c.inst('openFlower', 'goldRelief', relief.flower(), leaves.flatMap((m) => ys.flatMap((y) => [1, -1].map((f) => m.clone().multiply(M4(w / 2, y, f * 0.09, f > 0 ? 0 : Math.PI, [0.5, 0.5, 3]))))));
  blooms(d1, 2, h1, [2.52, 5.07]); // cherubim, palm trees and open flowers (1 Kings 6:32, 6:35)
  const d2 = kit.comp('tmp.doorsHekhal', { y: P, layer: 5 });
  nested(4, 2.5, 10, 0.3, 0.18).forEach((g) => d2.add('frame', 'olive', at(g.length ? merge(g) : g, 0, 0, 6)));
  const h2 = [];
  for (const s of [-1, 1]) { const a = s < 0 ? 1.5 : Math.PI - 1.5, m = M4(s * 2.45, 0, 0.35, a); h2.push(m, m.clone().multiply(M4(1.25, 0, s * 0.2, s * 2.7))); }
  d2.inst('leaf', 'gold', leaf(1.25, 9.95), h2); deco(d2, 1.25, 10, h2, [[0.6, 2.4], [3.7, 2.4], [6.8, 2.4]]); blooms(d2, 1.25, h2, [3.08, 6.18, 9.28]);

  // ---- Veil and chains ------------------------------------------------------------------
  const ve = kit.comp('tmp.veil', { y: P, z: -HEK - 0.75, layer: 5 });
  for (const s of [-1, 1]) { const g = new T.PlaneGeometry(1.7, 9, 48, 8).translate(s * 2.75, 4.5, 0), p = g.attributes.position; for (let i = 0; i < p.count; i++) { p.setZ(i, 0.14 * Math.sin(p.getX(i) * 17)); g.attributes.uv.setXY(i, p.getX(i) * 2, p.getY(i)); } g.computeVertexNormals(); ve.add('half', 'veil', g, { uv: 'keep' }); }
  ve.add('rod', 'gold', rod([-4, 9.05, 0], [4, 9.05, 0], 0.08, 12));
  // cypress ceiling overlaid with gold, fitted between the beams (2 Chronicles 3:5)
  hk.add('ceiling', 'goldWall', span(-HALF, HALF, 30.74, 30.8, -HEK, 0), { layer: 2 });
  const cn = kit.comp('tmp.chains', { y: P, z: -HEK + 0.95, layer: 5 }), links = [];
  for (const [y, sag] of [[9.4, 1], [10.1, 1.1]]) for (let i = 0; i < 90; i++) { const f = i / 89, x = -9 + 18 * f, u = (f * 3) % 1; links.push(M4(x, y - Math.sin(u * Math.PI) * sag, 0, (i % 2) * Math.PI / 2, [1, 1, 1], 0, Math.cos(u * Math.PI) * -0.5)); }
  cn.inst('link', 'gold', new T.TorusGeometry(0.13, 0.035, 6, 14).scale(1.25, 0.8, 1), links);

  // ---- The two great cherubim -----------------------------------------------------------
  const kr = kit.comp('tmp.cherubim', { y: P, z: -51 });
  const wingL = fit(wing(5, 3.1, { lift: 0.3, n: 19 }), { x: 5 }); wingL.computeBoundingBox(); wingL.translate(-wingL.boundingBox.min.x, 7.35, -0.35);
  const wingR = wingL.clone().rotateY(Math.PI).translate(0, 0, -0.7);
  const figure = fit(robedFigure(10, { arms: 'down' }), { y: 10 }); figure.computeBoundingBox(); figure.translate(0, -figure.boundingBox.min.y, 0);
  const cherub = merge(figure, wingL, wingR); // one casting: both cherubim share it (1 Kings 6:25)
  kr.inst('cherub', 'goldRelief', cherub, [M4(-5, 0, 0), M4(5, 0, 0)]);

  tablets(kit, 'tmp.tablets', { y: P + 0.1, z: -51 });
  ark(kit, 'tmp.ark', { y: P + 0.02, z: -51 });
  const zs = [-6, -13, -20, -27, -34];
  repeat(kit, 'tmp.lampstands', (k) => lampstand(k, 'tmp.lampstands', {}), zs.flatMap((z) => [-1, 1].map((s) => ({ x: s * 5.6, y: P + 0.02, z, ry: -s * Math.PI / 2 }))));
  repeat(kit, 'tmp.tables', (k) => breadTable(k, 'tmp.tables', {}), zs.flatMap((z) => [-1, 1].map((s) => ({ x: s * 8.3, y: P + 0.02, z, ry: Math.PI / 2 }))));
  incenseAltar(kit, 'tmp.incense', { y: P + 0.02, z: -36.8 });

  // ---- Court: altar, sea, stands, platform ------------------------------------------------
  const al = kit.comp('tmp.altar', { z: 62 });
  al.add('body', 'bronze', [span(-10, 10, 0, 1, -10, 10), span(-9.2, 9.2, 1, 5, -9.2, 9.2), span(-9.5, 9.5, 5, 5.3, -9.5, 9.5), span(-8, 8, 5.3, 9.6, -8, 8), span(-8.4, 8.4, 9.6, 10, -8.4, 8.4)]);
  al.add('hearth', 'ash', span(-7.2, 7.2, 10, 10.12, -7.2, 7.2));
  al.inst('horn', 'bronze', at(spin(new T.ConeGeometry(0.75, 1.7, 4, 1), 0, Math.PI / 4), 0, 0.85), [-1, 1].flatMap((x) => [-1, 1].map((z) => M4(x * 7.7, 10, z * 7.7))));
  al.inst('wood', 'cedar', rod([-5, 0, 0], [5, 0, 0], 0.32, 8), Array.from({ length: 16 }, (_, i) => M4(0, 10.4 + Math.floor(i / 8) * 0.6, -4.2 + (i % 8) * 1.2, i > 7 ? Math.PI / 2 : 0)));
  al.inst('flame', 'flame', flameGeo(1), Array.from({ length: 46 }, (_, i) => { const r = Math.sqrt(i / 46) * 4.6; return M4(Math.sin(i * 2.4) * r, 10.7, Math.cos(i * 2.4) * r, i, 1.6 + ((i * 7) % 5) * 0.5 - r * 0.16); }), { shadow: false });
  const ramp = new T.BufferGeometry(), A = [[-8.2, 0, -3], [-8.2, 0, 3], [-8.2, 9.9, 3], [-8.2, 9.9, -3], [-34, 0, -3], [-34, 0, 3]];
  ramp.setAttribute('position', new T.Float32BufferAttribute([[3, 5, 2], [3, 4, 5], [1, 2, 5], [0, 4, 3], [0, 2, 1], [0, 3, 2], [0, 1, 5], [0, 5, 4]].flat().flatMap((i) => A[i]), 3)); ramp.computeVertexNormals();
  kit.comp('tmp.ramp', { z: 62 }).add('ramp', 'stoneDark', ramp);
  sea(kit);
  repeat(kit, 'tmp.stands', (k) => stand(k, 'tmp.stands', {}), [10, 1, -8, -17, -26].flatMap((z) => [-1, 1].map((s) => ({ x: s * 36, z }))));
  const bp = kit.comp('tmp.platform', { x: 14, z: 43 });
  bp.add('platform', 'bronze', box(5, 3, 5)); bp.add('step', 'bronzeDark', Array.from({ length: 5 }, (_, i) => span(-1.2, 1.2, 0, 2.5 - i * 0.5, 2.5 + i * 0.55, 3.05 + i * 0.55)));
  const vs = kit.comp('tmp.vessels', { x: 18, z: 58 });
  vs.inst('pot', 'bronze', lathe([[0, 0], [0.5, 0], [0.85, 0.5], [0.72, 1.15], [0.85, 1.3], [0.7, 1.3], [0.6, 1.1], [0.7, 0.5], [0, 0.15]], 22), Array.from({ length: 10 }, (_, i) => M4((i % 5) * 2.1, 0, Math.floor(i / 5) * 2.2)));
  vs.inst('basin', 'bronze', lathe([[0, 0], [0.2, 0], [0.5, 0.25], [0.46, 0.25], [0.18, 0.05], [0, 0.05]], 18), Array.from({ length: 12 }, (_, i) => M4((i % 6) * 1.5, 0, 4.4 + Math.floor(i / 6) * 1.3)));
  vs.inst('shovel', 'bronze', merge(rod([0, 0.06, 0], [0, 0.06, 2.6], 0.05, 6), box(0.6, 0.05, 0.75, 0, 0.03, -0.3)), Array.from({ length: 8 }, (_, i) => M4(i * 1.1, 0, 8, 0.1)));
  highPriest(kit, 'tmp.priest', { x: 4, z: 40 });

  // ---- Courts ---------------------------------------------------------------------------
  const ct = kit.comp('tmp.court'), X = 62, Z0 = -96, Z1 = 104, ch2 = 1.6, th = 3;
  const runs = [[-X, -7, Z1, Z1 + th], [7, X, Z1, Z1 + th], [-X, X, Z0 - th, Z0], [X, X + th, Z0 - th, Z1 + th], [-X - th, -X, Z0 - th, Z1 + th]];
  for (let i = 0; i < 3; i++) ct.add(`course${i + 1}`, i % 2 ? 'stoneDark' : 'stone', runs.map(([a, b, c, d]) => span(a, b, i * ch2, (i + 1) * ch2, c + i * 0.06, d - i * 0.06)));
  ct.add('cedarCourse', 'cedar', runs.map(([a, b, c, d]) => span(a, b, 3 * ch2, 3 * ch2 + 0.8, c + 0.2, d - 0.2)));
  ct.add('gateTower', 'stone', [-1, 1].map((s) => span(s > 0 ? 6 : -11, s > 0 ? 11 : -6, 0, 11, Z1 - 1.5, Z1 + 4.5)).concat(span(-6, 6, 9.4, 11, Z1 - 1.5, Z1 + 4.5)));
  ct.inst('gateLeaf', 'bronze', box(5.9, 9.2, 0.35, 2.95, 0, 0), [M4(-5.9, 0.05, Z1 - 1.3, 1.9 - Math.PI * 2 + Math.PI), M4(5.9, 0.05, Z1 - 1.3, -1.9 )]);
  ct.add('paving', 'paving', span(-X, X, -0.3, 0.0, Z0, Z1));
  root.userData.variant = { porch };
  return { root, kit };
}
