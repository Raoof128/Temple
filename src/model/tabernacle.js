// The Tabernacle of Exodus 25-31 and 35-40, in cubits.
// Origin: middle of the court. The tent door is at z = 0 and the Most Holy Place lies furthest west (-Z).
import * as T from 'three';
import { HB, FINGER, Kit, M4, at, ball, box, cyl, lathe, merge, ring, rod, span, tube } from './kit.js';
import { ark, breadTable, highPriest, incenseAltar, lampstand, tablets } from './furniture.js';
import { flameGeo } from './figures.js';

export const BOARD_VARIANTS = {
  plank: { label: 'Thin plank, four fingers (Josephus, Ant. 3.116)', t: 4 * FINGER },
  cubit: { label: 'Solid beam, one cubit (b. Shabbat 98b, R. Nehemiah)', t: 1 },
  frame: { label: 'Open lattice frame (Kennedy; Cross 1984)', t: 0.25 },
};
const SOCKET = { l: 0.74, w: 0.37, h: 0.135 }; // one silver talent as a block: see docs/RECONSTRUCTION.md

/** One curtain of cloth laid over the tent. l0..l1 is distance back from the front edge; negative hangs as a valance. */
function drape({ half, top, width, l0, l1, roof, ripple = 0.05, seed = 0, front = 0 }) {
  const us = [], ls = [];
  const nSide = 26, side = (width - 2 * half) / 2;
  for (let i = 0; i <= nSide; i++) us.push(-half - side * (1 - i / nSide));
  for (let i = 1; i <= 8; i++) us.push(-half + (2 * half * i) / 8);
  for (let i = 1; i <= nSide; i++) us.push(half + (side * i) / nSide);
  const nl = 24;
  for (let i = 0; i <= nl; i++) ls.push(l0 + ((l1 - l0) * i) / nl);
  for (const b of [0, roof]) if (b > l0 && b < l1 && !ls.includes(b)) ls.push(b);
  ls.sort((a, b) => a - b);
  const P = (u, l) => {
    const over = Math.max(0, Math.abs(u) - half), s = Math.sign(u);
    const rip = (d, q) => ripple * Math.min(1, d / 2) * Math.sin(q * 3.1 + seed) * (0.6 + 0.4 * Math.sin(q * 1.3));
    let x = over ? s * (half + rip(over, l) + 0.02 * over) : u, y = top - over, z = front - Math.min(Math.max(l, 0), roof);
    if (l < 0) { y = top + l; x = u; z = front + 0.05 + rip(-l, u); }
    if (l > roof) { y = top - (l - roof); z = front - roof - rip(l - roof, u) - 0.01 * (l - roof); if (y < 0.03) { z -= 0.03 - y; y = 0.03; } }
    return [x, y, z];
  };
  const pos = [], uv = [], q = (a, b, c, d) => { for (const p of [a, b, c, a, c, d]) { pos.push(...P(p[0], p[1])); uv.push(p[0], p[1]); } };
  for (let i = 0; i < us.length - 1; i++) for (let j = 0; j < ls.length - 1; j++) {
    const out = Math.abs((us[i] + us[i + 1]) / 2) > half, lm = (ls[j] + ls[j + 1]) / 2;
    if (out && (lm < 0 || lm > roof)) continue; // corner folds tuck out of sight behind the tent
    q([us[i], ls[j]], [us[i + 1], ls[j]], [us[i + 1], ls[j + 1]], [us[i], ls[j + 1]]);
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  g.computeVertexNormals();
  return g;
}

/** Hanging cloth from (u0) to (u1), height y0..y1, gentle folds. Returned on the x/y plane facing +Z. */
function hanging(u0, u1, y0, y1, { folds = 1.6, amp = 0.09 } = {}) {
  const g = new T.PlaneGeometry(u1 - u0, y1 - y0, Math.max(8, Math.round((u1 - u0) * 8)), 6).translate((u0 + u1) / 2, (y0 + y1) / 2, 0);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), k = (y1 - p.getY(i)) / (y1 - y0);
    p.setZ(i, amp * (0.35 + 0.65 * k) * Math.sin(x * folds * Math.PI) );
    g.attributes.uv.setXY(i, x, p.getY(i));
  }
  g.computeVertexNormals();
  return g;
}

export function buildTabernacle(mats, { boards = 'plank' } = {}) {
  const root = new T.Group();
  root.name = 'tabernacle';
  const kit = new Kit(mats, root), V = BOARD_VARIANTS[boards], t = V.t, S = SOCKET;

  // ---- Boards, sockets, bars ------------------------------------------------------------
  const y0 = S.h, H = 10, bw = 1.5;
  const b = kit.comp('tab.boards', { layer: 5 });
  const boardGeo = () => {
    if (boards !== 'frame') return box(bw - 0.004, H, t);
    const p = [-1, 1].map((s) => box(0.28, H, t, s * (bw / 2 - 0.142), 0, 0));
    for (let i = 0; i < 6; i++) p.push(box(bw - 0.004, 0.28, t * 0.9, 0, (i * (H - 0.28)) / 5, 0));
    return merge(p);
  };
  const north = [], south = [], west = [], sock = [], west2 = [];
  for (let i = 0; i < 20; i++) {
    const z = -bw / 2 - i * bw;
    north.push(M4(5 + t / 2, y0, z, Math.PI / 2)); south.push(M4(-5 - t / 2, y0, z, Math.PI / 2));
    for (const s of [-1, 1]) for (const k of [-1, 1]) sock.push(M4(s * (5 + t / 2), 0, z + k * 0.375, Math.PI / 2));
  }
  const zw = -30 - t / 2;
  if (boards === 'cubit') for (let i = 0; i < 8; i++) west.push(M4(-5.25 + i * bw, y0, zw)); // eight boards x 1.5 = 12 = 10 clear + two thicknesses
  else {
    for (let i = 0; i < 6; i++) west.push(M4(-3.75 + i * bw, y0, zw));
    for (const s of [-1, 1]) west2.push(M4(s * (5 + t - bw / 2), y0, zw - t)); // corner boards twinned behind the end boards
  }
  // sockets of the twinned corner boards sit just behind the row, so no two blocks share space
  for (const m of [...west, ...west2]) { const p = new T.Vector3().setFromMatrixPosition(m), z = west2.includes(m) ? zw - Math.max(t, S.w + 0.005) : p.z; for (const k of [-1, 1]) sock.push(M4(p.x + k * 0.375, 0, z)); }
  b.inst('board', 'gold', boardGeo(), [...north, ...south, ...west, ...west2]);
  const sk = kit.comp('tab.sockets', { layer: 5 });
  sk.inst('boardSocket', 'silver', box(S.l, S.h, S.w), sock);
  sk.inst('veilSocket', 'silver', box(S.l, S.h, S.w), [-3.75, -1.25, 1.25, 3.75].map((x) => M4(x, 0, -20)));

  const br = kit.comp('tab.bars', { layer: 5 }), R = 0.13, xb = 5 + t + R + 0.02, zb = -30 - t - (boards === 'cubit' ? 0 : t) - R - 0.02;
  const side = [], back = [], mid = [], rings = [];
  for (const s of [-1, 1]) for (const y of [2, 8]) for (const h of [0, 1]) side.push(rod([s * xb, y, -0.02 - h * 15], [s * xb, y, -14.98 - h * 15], R, 12));
  for (const y of [2, 8]) for (const h of [0, 1]) back.push(rod([-5 + h * 5.02, y, zb], [-0.02 + h * 5.02, y, zb], R, 12));
  for (const s of [-1, 1]) mid.push(rod([s * xb, 5, 0], [s * xb, 5, -30], R, 12));
  mid.push(rod([-5, 5, zb], [5, 5, zb], R, 12));
  side.concat(back).forEach((g) => br.add('halfBar', 'gold', g));
  mid.forEach((g) => br.add('middleBar', 'gold', g));
  for (const y of [2, 5, 8]) {
    for (const s of [-1, 1]) for (let i = 0; i < 20; i++) rings.push(M4(s * xb, y, -0.75 - i * 1.5));
    for (let i = 0; i < 6; i++) rings.push(M4(-3.75 + i * 1.5, y, zb, Math.PI / 2));
  }
  br.inst('ring', 'goldRelief', ring(R + 0.03, 0.035), rings);

  // ---- Coverings ------------------------------------------------------------------------
  const half = xb + R + 0.03, topY = y0 + H, roofL = -zb + R + 0.04;
  const lin = kit.comp('tab.linen', { layer: 4 });
  for (let i = 0; i < 10; i++) lin.add('curtain', 'linenCherub', drape({ half, top: topY + 0.03, width: 28, l0: i * 4, l1: i * 4 + 4, roof: roofL, seed: 0 }), { uv: 'keep' });
  const clasp = (n, y, h, z) => Array.from({ length: n }, (_, i) => { const u = -h - 8 + ((2 * h + 16) * i) / (n - 1), o = Math.max(0, Math.abs(u) - h); return M4(Math.sign(u) * Math.min(Math.abs(u), h + 0.04), y - o, z); });
  lin.inst('clasp', 'gold', ring(0.07, 0.022, 0, 0, 0, 'y'), clasp(50, topY - 0.02, half, -20));
  const goat = kit.comp('tab.goat', { layer: 3 });
  for (let i = 0; i < 11; i++) goat.add('curtain', 'goatHair', drape({ half: half + 0.1, top: topY + 0.12, width: 30, l0: i * 4 - 2, l1: i * 4 + 2, roof: roofL + 0.1, ripple: 0.07 }), { uv: 'keep' });
  goat.inst('clasp', 'bronze', ring(0.08, 0.025, 0, 0, 0, 'y'), clasp(50, topY + 0.15, half + 0.13, -22));
  kit.comp('tab.ram', { layer: 2 }).add('cover', 'ramSkin', drape({ half: half + 0.2, top: topY + 0.22, width: 27, l0: -0.6, l1: 38, roof: roofL + 0.2, ripple: 0.05 }), { uv: 'keep' });
  kit.comp('tab.tachash', { layer: 1 }).add('cover', 'tachash', drape({ half: half + 0.3, top: topY + 0.32, width: 23.5, l0: -0.4, l1: 36, roof: roofL + 0.3, ripple: 0.04 }), { uv: 'keep' });
  const tp = kit.comp('tab.pins');
  const pins = [], cords = [];
  for (const s of [-1, 1]) for (let i = 0; i < 9; i++) { const z = -1.5 - i * 3.4; pins.push(M4(s * (half + 3.1), 0, z)); cords.push(rod([s * (half + 0.5), 6.5, z], [s * (half + 3.1), 0.25, z], 0.03, 5)); }
  for (let i = 0; i < 4; i++) { const x = -3.9 + i * 2.6; pins.push(M4(x, 0, zb - 3.4)); cords.push(rod([x, 5.4, zb - 0.75], [x, 0.25, zb - 3.4], 0.03, 5)); }
  const peg = merge(cyl(0.05, 0.02, 0.4, 0, -0.1, 0, 8), ball(0.08, 0, 0.32, 0));

  // ---- Veil and door screen -------------------------------------------------------------
  const vl = kit.comp('tab.veil', { z: -20 });
  vl.inst('pillar', 'gold', box(0.32, H - 0.1, 0.32, 0, y0, 0), [-3.75, -1.25, 1.25, 3.75].map((x) => M4(x, 0, 0)));
  vl.inst('hook', 'goldRelief', ring(0.09, 0.025, 0, 0, 0, 'x'), [-3.75, -1.25, 1.25, 3.75].map((x) => M4(x, y0 + H - 0.25, 0.25)));
  vl.add('veil', 'veil', hanging(-5, 5, 0.02, y0 + H - 0.12, { folds: 0.8, amp: 0.1 }).translate(0, 0, 0.36), { uv: 'keep' });
  const dr = kit.comp('tab.door', { z: 0.12 });
  const dx = [-4.7, -2.35, 0, 2.35, 4.7];
  dr.inst('pillar', 'gold', merge(box(0.36, H - 0.5, 0.36, 0, y0, 0), box(0.52, 0.3, 0.52, 0, y0 + H - 0.5, 0)), dx.map((x) => M4(x, 0, 0.1)));
  dr.inst('socket', 'bronze', box(0.7, S.h, 0.6), dx.map((x) => M4(x, 0, 0.1)));
  dr.add('screen', 'screen', hanging(-5, 5, 0.05, y0 + H - 0.55, { folds: 0.8, amp: 0.08 }).translate(0, 0, 0.42), { uv: 'keep' });

  // ---- Furniture ------------------------------------------------------------------------
  tablets(kit, 'tab.tablets', { z: -25, y: 0.1 });
  ark(kit, 'tab.ark', { z: -25 });
  breadTable(kit, 'tab.table', { x: 2.9, z: -14.5, ry: Math.PI / 2 });
  lampstand(kit, 'tab.lampstand', { x: -2.9, z: -14.5, ry: Math.PI / 2 });
  incenseAltar(kit, 'tab.incense', { z: -17.6 });

  // ---- Altar of burnt offering ----------------------------------------------------------
  const al = kit.comp('tab.altar', { z: 27 });
  al.add('body', 'bronze', [span(-2.5, 2.5, 0, 3, -2.5, -2.3), span(-2.5, 2.5, 0, 3, 2.3, 2.5), span(-2.5, -2.3, 0, 3, -2.3, 2.3), span(2.3, 2.5, 0, 3, -2.3, 2.3)]);
  al.add('hearth', 'ash', span(-2.3, 2.3, 0, 2.7, -2.3, 2.3));
  al.inst('horn', 'bronze', tube([[0, 0, 0], [0.02, 0.35, 0.02], [0.16, 0.62, 0.16]], 0.17, 10, 8).scale(1, 1, 1), [[1, 1, 0], [1, -1, Math.PI / 2], [-1, -1, Math.PI], [-1, 1, -Math.PI / 2]].map(([x, z, a]) => M4(x * 2.32, 2.95, z * 2.32, a)));
  al.add('ledge', 'bronzeDark', [-1, 1].flatMap((s) => [span(-2.95, 2.95, 1.5, 1.62, s * 2.72 - 0.23, s * 2.72 + 0.23), span(s * 2.72 - 0.23, s * 2.72 + 0.23, 1.5, 1.62, -2.95, 2.95)]));
  const net = [];
  for (const s of [-1, 1]) for (let i = 0; i <= 16; i++) { const u = -2.6 + i * 0.325; net.push(rod([u, 0.02, s * 2.62], [u, 1.5, s * 2.62], 0.022, 5), rod([s * 2.62, 0.02, u], [s * 2.62, 1.5, u], 0.022, 5)); }
  for (const s of [-1, 1]) for (let i = 0; i <= 4; i++) { const y = 0.04 + i * 0.36; net.push(rod([-2.62, y, s * 2.62], [2.62, y, s * 2.62], 0.022, 5), rod([s * 2.62, y, -2.62], [s * 2.62, y, 2.62], 0.022, 5)); }
  al.add('grating', 'bronzeDark', net);
  al.inst('ring', 'bronze', ring(0.17, 0.045), [-1, 1].flatMap((x) => [-1, 1].map((z) => M4(x * 2.8, 1.32, z * 2.4))));
  al.inst('pole', 'bronze', rod([0, 0, -4.2], [0, 0, 4.2], 0.11, 12), [-1, 1].map((x) => M4(x * 2.8, 1.32, 0)));
  al.add('wood', 'cedar', Array.from({ length: 14 }, (_, i) => rod([-1.7 + (i % 7) * 0.55, 2.8 + (i > 6 ? 0.24 : 0), -1.7], [-1.6 + (i % 7) * 0.55, 2.8 + (i > 6 ? 0.24 : 0), 1.7], 0.13, 8)));
  al.inst('flame', 'flame', flameGeo(1), Array.from({ length: 18 }, (_, i) => M4(Math.sin(i * 2.4) * (0.3 + i * 0.08), 2.9, Math.cos(i * 2.4) * (0.3 + i * 0.08), i, 0.6 + ((i * 7) % 5) * 0.16)), { shadow: false });
  const ramp = new T.BufferGeometry(), A = [[-2.98, 0, -1.6], [-2.98, 0, 1.6], [-2.98, 1.55, 1.6], [-2.98, 1.55, -1.6], [-8.5, 0, -1.6], [-8.5, 0, 1.6]];
  ramp.setAttribute('position', new T.Float32BufferAttribute([[3, 5, 2], [3, 4, 5], [1, 2, 5], [0, 4, 3], [0, 2, 1], [0, 3, 2], [0, 1, 5], [0, 5, 4]].flat().flatMap((i) => A[i]), 3)); ramp.computeVertexNormals();
  kit.comp('tab.ramp', { z: 27 }).add('ramp', 'earth', ramp);
  const av = kit.comp('tab.altarVessels', { x: 5.2, z: 28 });
  const pot = lathe([[0, 0], [0.22, 0], [0.34, 0.2], [0.3, 0.45], [0.34, 0.5], [0.28, 0.5], [0.24, 0.42], [0.28, 0.2], [0, 0.06]], 20);
  av.inst('pot', 'bronze', pot, [M4(0, 0, 0), M4(0.8, 0, 0.3), M4(0.2, 0, 0.9)]);
  av.inst('basin', 'bronze', lathe([[0, 0], [0.12, 0], [0.26, 0.14], [0.24, 0.14], [0.1, 0.03], [0, 0.03]], 18), [M4(1.4, 0, -0.4), M4(1.5, 0, 0.3), M4(1.2, 0, 1.0)]);
  av.inst('shovel', 'bronze', merge(rod([0, 0.04, 0], [0, 0.04, 1.4], 0.03, 6), box(0.32, 0.03, 0.4, 0, 0.02, -0.15)), [M4(-0.6, 0, -0.4, 0.3), M4(-0.9, 0, 0.2, 0.1)]);
  av.inst('hook', 'bronze', merge(rod([0, 0.04, 0], [0, 0.04, 1.3], 0.025, 6), ...[-1, 0, 1].map((k) => tube([[0, 0.04, 0], [k * 0.1, 0.05, -0.15], [k * 0.1, 0.14, -0.3]], 0.02, 6, 5))), [M4(0.6, 0, -1.2, 1.2), M4(0.9, 0, -1.5, 1.1)]);
  av.inst('firePan', 'bronze', merge(rod([0, 0.08, 0.2], [0, 0.08, 1.0], 0.025, 6), lathe([[0, 0], [0.2, 0], [0.25, 0.1], [0.23, 0.1], [0, 0.03]], 16)), [M4(1.9, 0, 0.9, -0.6), M4(2.2, 0, 0.2, -0.2)]);

  // ---- Laver ----------------------------------------------------------------------------
  const lv = kit.comp('tab.laver', { x: -1.5, z: 10 });
  lv.add('base', 'bronze', lathe([[0, 0], [1.0, 0], [1.02, 0.12], [0.6, 0.3], [0.26, 0.6], [0.24, 1.1], [0.42, 1.45], [0, 1.45]], 36));
  lv.add('basin', 'bronze', lathe([[0, 1.45], [0.5, 1.45], [1.05, 1.85], [1.2, 2.3], [1.26, 2.36], [1.18, 2.38], [1.12, 2.3], [0.98, 1.92], [0.45, 1.55], [0, 1.52]], 40));
  lv.add('water', 'water', cyl(1.08, 1.08, 0.01, 0, 2.2, 0, 36), { shadow: false });

  // ---- Court ----------------------------------------------------------------------------
  const ct = kit.comp('tab.court'), posts = [], gatePosts = [];
  for (let i = 0; i < 10; i++) { const x = 25 - i * 5; (i >= 3 && i <= 6 ? gatePosts : posts).push([x, 50]); } // east: 3 + 4 + 3
  for (let i = 0; i < 20; i++) posts.push([-25, 50 - i * 5]);
  for (let i = 0; i < 10; i++) posts.push([-25 + i * 5, -50]);
  for (let i = 0; i < 20; i++) posts.push([25, -50 + i * 5]);
  const post = box(0.3, 4.86, 0.3, 0, 0.1, 0), cap = merge(lathe([[0, 0], [0.16, 0], [0.26, 0.1], [0.2, 0.2], [0, 0.26]], 14)), fillet = merge(box(0.34, 0.09, 0.34, 0, 4.3, 0), box(0.34, 0.06, 0.34, 0, 4.1, 0));
  const put = (arr) => arr.map(([x, z]) => M4(x, 0, z));
  ct.inst('pillar', 'acacia', post, put(posts));
  ct.inst('socket', 'bronze', box(0.7, 0.14, 0.7), put(posts));
  ct.inst('capital', 'silver', at(cap.clone(), 0, 4.96, 0), put(posts));
  ct.inst('fillet', 'silver', fillet, put(posts));
  ct.add('hangingNorth', 'linen', hanging(-50, 50, 0, 5).rotateY(Math.PI / 2).translate(24.75, 0, 0), { uv: 'keep' });
  ct.add('hangingSouth', 'linen', hanging(-50, 50, 0, 5).rotateY(-Math.PI / 2).translate(-24.75, 0, 0), { uv: 'keep' });
  ct.add('hangingWest', 'linen', hanging(-25, 25, 0, 5).translate(0, 0, -49.75), { uv: 'keep' });
  ct.add('hangingEastN', 'linen', hanging(10, 25, 0, 5).translate(0, 0, 49.75), { uv: 'keep' });
  ct.add('hangingEastS', 'linen', hanging(-25, -10, 0, 5).translate(0, 0, 49.75), { uv: 'keep' });
  const rail = [[25, 50, 25, -50], [-25, 50, -25, -50], [-25, -50, 25, -50], [10, 50, 25, 50], [-25, 50, -10, 50]].map(([a, b2, c, d]) => rod([a, 4.92, b2], [c, 4.92, d], 0.045, 6));
  ct.add('rod', 'silver', rail);
  for (const [x, z, ox, oz] of [...posts, ...gatePosts].flatMap(([x, z]) => { const ox = Math.abs(x) === 25 ? Math.sign(x) : 0, oz = Math.abs(z) === 50 ? Math.sign(z) : 0; return [[x, z, ox, oz]]; })) { pins.push(M4(x + ox * 2, 0, z + oz * 2)); cords.push(rod([x, 4.8, z], [x + ox * 2, 0.25, z + oz * 2], 0.022, 5)); }
  tp.inst('pin', 'bronze', peg, pins);
  tp.add('cord', 'linen', cords);
  const gt = kit.comp('tab.gate', { z: 50 });
  gt.inst('pillar', 'acacia', post.clone(), gatePosts.map(([x]) => M4(x, 0, 0)));
  gt.inst('socket', 'bronze', box(0.7, 0.14, 0.7), gatePosts.map(([x]) => M4(x, 0, 0)));
  gt.inst('capital', 'silver', at(cap.clone(), 0, 4.96, 0), gatePosts.map(([x]) => M4(x, 0, 0)));
  gt.inst('fillet', 'silver', fillet.clone(), gatePosts.map(([x]) => M4(x, 0, 0)));
  gt.add('screen', 'screen', hanging(-10, 10, 0, 5, { folds: 0.9 }).translate(0, 0, 0.26), { uv: 'keep' });

  highPriest(kit, 'tab.priest', { x: 3.4, z: 13 });

  // ---- Camp of Numbers 2-3 --------------------------------------------------------------
  const cp = kit.comp('tab.camp');
  const roofG = new T.BufferGeometry(), [a, h2, d] = [2.4, 3.6, 3];
  const q = [[-a, 0, d], [0, h2, d], [0, h2, -d], [-a, 0, -d], [a, 0, d], [a, 0, -d]];
  roofG.setAttribute('position', new T.Float32BufferAttribute([[0, 1, 2], [0, 2, 3], [4, 2, 1], [4, 5, 2], [3, 2, 5]].flat().flatMap((i) => q[i]), 3)); roofG.computeVertexNormals();
  const tents = [], rnd = (i) => ((Math.sin(i * 127.1) * 43758.5453) % 1 + 1) % 1;
  let n = 0;
  const block = (cx, cz, w, dep, gap) => { for (let x = -w / 2; x <= w / 2; x += gap) for (let z = -dep / 2; z <= dep / 2; z += gap) { n++; tents.push(M4(cx + x + rnd(n) * 2.4, 0, cz + z + rnd(n + 99) * 2.4, Math.floor(rnd(n + 7) * 4) * Math.PI / 2 + (rnd(n + 3) - 0.5) * 0.4, 0.85 + rnd(n + 5) * 0.35)); } };
  const levi = { east: [0, 82], south: [-58, 0], west: [0, -82], north: [58, 0] };
  block(levi.south[0], 0, 18, 70, 9); block(levi.north[0], 0, 18, 70, 9); block(0, levi.west[1], 60, 18, 9);
  tents.push(M4(-12, 0, 80, 0, 1.3), M4(12, 0, 80, 0, 1.3), M4(22, 0, 84, 0, 1.1), M4(-22, 0, 84, 0, 1.1));
  const std = kit.comp('tab.standards'), banners = [];
  const tribes = { east: ['Judah', 'Issachar', 'Zebulun'], south: ['Reuben', 'Simeon', 'Gad'], west: ['Ephraim', 'Manasseh', 'Benjamin'], north: ['Dan', 'Asher', 'Naphtali'] };
  const cols = { east: 'purple', south: 'scarlet', west: 'blue', north: 'tachash' };
  for (const [sideName, list] of Object.entries(tribes)) list.forEach((name, i) => {
    const off = [0, -78, 78][i], D = 158;
    const [cx, cz] = { east: [off, D], west: [off, -D], south: [-128, off], north: [128, off] }[sideName];
    const ew = sideName === 'east' || sideName === 'west';
    block(cx, cz, ew ? 62 : 46, ew ? 46 : 62, 10.5);
    const [fx, fz] = { east: [cx, D - 30], west: [cx, -D + 30], south: [-98, cz], north: [98, cz] }[sideName], k = i === 0 ? 1.4 : 1;
    banners.push({ name, x: fx, z: fz });
    std.add('pole', 'acacia', rod([fx, 0, fz], [fx, 11 * k, fz], 0.16, 8));
    std.add('banner', cols[sideName], hanging(0, 4.5 * k, 7 * k, 10.6 * k, { folds: 0.4, amp: 0.25 }).translate(fx, 0, fz), { uv: 'keep' });
  });
  cp.inst('tent', 'tent', roofG, tents);
  root.userData.banners = banners;
  root.userData.variant = { boards };
  return { root, kit };
}
