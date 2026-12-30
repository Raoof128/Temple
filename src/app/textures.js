// Procedural textures drawn on canvas. UVs are in cubits, so `size` below is the tile width in cubits.
import * as T from 'three';

const rng = (seed) => () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const canvas = (px, draw, seed = 7, py = px) => { const c = document.createElement('canvas'); c.width = px; c.height = py; draw(c.getContext('2d'), px, rng(seed), py); return c; };
const tex = (c, size, color, sizeY = size) => {
  const t = new T.CanvasTexture(c);
  t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(1 / size, 1 / sizeY); t.anisotropy = 8;
  if (color) t.colorSpace = T.SRGBColorSpace;
  return t;
};
const speckle = (g, n, r, count, a, tone) => { for (let i = 0; i < count; i++) { const v = tone ? tone(r) : (r() * 255) | 0; g.fillStyle = typeof v === 'string' ? v : `rgba(${v},${v},${v},${a})`; g.fillRect(r() * n, r() * n, 1 + r() * 2.4, 1 + r() * 2.4); } };
const blobs = (g, n, r, count, rad, col) => { for (let i = 0; i < count; i++) { const x = r() * n, y = r() * n, R = rad * (0.4 + r()); for (const dx of [-n, 0, n]) for (const dy of [-n, 0, n]) { if (x + dx < -R || x + dx > n + R || y + dy < -R || y + dy > n + R) continue; const q = g.createRadialGradient(x + dx, y + dy, 0, x + dx, y + dy, R); q.addColorStop(0, col(r)); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(x + dx - R, y + dy - R, R * 2, R * 2); } } };

/** A standing winged figure for woven cloth, centred on (x, y), height h. */
function wovenCherub(g, x, y, h, body, wings, line) {
  const u = h / 10; g.save(); g.translate(x, y); g.lineWidth = Math.max(1, u * 0.28); g.lineJoin = 'round';
  for (const s of [-1, 1]) for (let i = 0; i < 6; i++) {
    const a = -1.15 + i * 0.36, L = (5.6 - i * 0.42) * u;
    g.save(); g.translate(s * 0.9 * u, -2.1 * u); g.scale(s, 1); g.rotate(a);
    g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(L * 0.55, -0.62 * u, L, 0); g.quadraticCurveTo(L * 0.55, 0.62 * u, 0, 0);
    g.fillStyle = wings[i % wings.length]; g.fill(); g.strokeStyle = line; g.stroke(); g.restore();
  }
  g.beginPath(); g.moveTo(-1.1 * u, -2.6 * u); g.lineTo(1.1 * u, -2.6 * u); g.lineTo(0.85 * u, 0.2 * u); g.lineTo(1.7 * u, 5 * u); g.lineTo(-1.7 * u, 5 * u); g.lineTo(-0.85 * u, 0.2 * u); g.closePath();
  g.fillStyle = body; g.fill(); g.strokeStyle = line; g.stroke();
  g.beginPath(); g.ellipse(0, -3.8 * u, 0.85 * u, 1.1 * u, 0, 0, 7); g.fillStyle = line; g.fill();
  g.restore();
}
const weave = (g, n, a = 0.05) => { for (let i = 0; i < n; i += 3) { g.fillStyle = `rgba(0,0,0,${a})`; g.fillRect(i, 0, 1, n); g.fillStyle = `rgba(255,255,255,${a})`; g.fillRect(0, i, n, 1); } };

export function dressMaterials(m) {
  const set = (k, map, bump, scale, color = 0xffffff) => { if (map) { m[k].map = map; m[k].color.set(color); } if (bump) { m[k].bumpMap = bump; m[k].bumpScale = scale; } m[k].needsUpdate = true; };

  // hammered gold: overlapping soft dents
  const dents = canvas(512, (g, n, r) => { g.fillStyle = '#808080'; g.fillRect(0, 0, n, n); blobs(g, n, r, 420, 34, (q) => (q() > 0.5 ? 'rgba(255,255,255,.16)' : 'rgba(0,0,0,.16)')); });
  const goldRough = tex(dents, 2);
  for (const k of ['gold', 'goldWall', 'goldRelief', 'bronze', 'bronzeDark', 'silver']) set(k, null, goldRough, k === 'goldWall' ? 1.6 : 0.9);
  // board seams on the gold covered walls
  const plates = canvas(1024, (g, n, r) => {
    g.drawImage(dents, 0, 0, n, n); g.strokeStyle = 'rgba(0,0,0,.55)'; g.lineWidth = 4;
    for (let i = 0; i <= 4; i++) { g.beginPath(); g.moveTo((i * n) / 4, 0); g.lineTo((i * n) / 4, n); g.stroke(); }
    g.beginPath(); g.moveTo(0, 2); g.lineTo(n, 2); g.stroke();
  });
  set('goldWall', null, tex(plates, 5), 2.2);

  const wood = (base, dark, seed) => canvas(512, (g, n, r) => {
    g.fillStyle = base; g.fillRect(0, 0, n, n);
    for (let i = 0; i < 190; i++) { const x = r() * n; g.strokeStyle = `rgba(${dark},${0.05 + r() * 0.16})`; g.lineWidth = 0.6 + r() * 2.6; g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + r() * 16 - 8, n * 0.3, x + r() * 16 - 8, n * 0.7, x, n); g.stroke(); }
    g.fillStyle = `rgba(${dark},.5)`; for (let i = 0; i < 4; i++) g.fillRect((i * n) / 4, 0, 2, n);
  }, seed);
  set('acacia', tex(wood('#a56d3f', '60,30,10', 3), 1.6)); set('cedar', tex(wood('#9c5a34', '55,20,8', 5), 3)); set('cypress', tex(wood('#c0935f', '80,50,20', 9), 3)); set('olive', tex(wood('#b18f50', '70,50,15', 11), 2));

  const masonry = (w, h, rows, cols, base, vary, joint) => (g, n, r, py = n) => {
    g.fillStyle = joint; g.fillRect(0, 0, n, py); const H = py / rows, W = n / cols;
    for (let j = 0; j < rows; j++) for (let i = -1; i <= cols; i++) { const x = i * W + (j % 2 ? W / 2 : 0), v = (r() - 0.5) * vary, k = 2.5; if (i === cols && !(j % 2)) continue; g.fillStyle = `rgb(${base.map((c) => c + v | 0).join()})`; g.fillRect(x + k, j * H + k, W - 2 * k, H - 2 * k); }
  };
  const stoneMap = canvas(1024, (g, n, r) => { masonry(0, 0, 4, 3, [222, 200, 160], 26, '#9a8460')(g, n, r); blobs(g, n, r, 60, 70, (q) => (q() > 0.5 ? 'rgba(255,250,230,.10)' : 'rgba(120,95,60,.09)')); speckle(g, n, r, 9000, 0.05); }, 21);
  const stoneBump = canvas(1024, (g, n, r) => { masonry(0, 0, 4, 3, [190, 190, 190], 14, '#303030')(g, n, r); speckle(g, n, r, 16000, 0.1); }, 21);
  set('stone', tex(stoneMap, 10, true, 6.4), tex(stoneBump, 10, false, 6.4), 5);
  const slabs = canvas(1024, (g, n, r) => { masonry(0, 0, 5, 4, [196, 178, 143], 30, '#80704f')(g, n, r); blobs(g, n, r, 50, 90, () => 'rgba(110,85,50,.10)'); speckle(g, n, r, 9000, 0.06); }, 31);
  set('paving', tex(slabs, 16), tex(slabs, 16), 3); set('stoneDark', tex(slabs, 8), tex(slabs, 8), 3, 0xf0e2c4);
  for (const k of ['stone', 'paving', 'stoneDark']) m[k].map.colorSpace = T.SRGBColorSpace;

  const sand = canvas(1024, (g, n, r) => { g.fillStyle = '#b98f5e'; g.fillRect(0, 0, n, n); blobs(g, n, r, 170, 60, (q) => (q() > 0.5 ? 'rgba(214,176,124,.13)' : 'rgba(135,96,56,.12)')); speckle(g, n, r, 26000, 0.13, (q) => `rgba(${95 + q() * 130 | 0},${75 + q() * 100 | 0},${50 + q() * 60 | 0},.35)`); }, 41);
  set('sand', tex(sand, 34, true), tex(sand, 34), 4); set('earth', tex(sand, 7, true), tex(sand, 7), 6, 0xe2c096);

  const linen = canvas(256, (g, n, r) => { g.fillStyle = '#f4efe3'; g.fillRect(0, 0, n, n); weave(g, n, 0.055); speckle(g, n, r, 700, 0.03); });
  set('linen', tex(linen, 0.8, true), tex(linen, 0.8), 0.6);
  const B = '#2b4a9b', P = '#6a2c70', S = '#ae2430', L = '#efe7d6', G = '#d8ab45';
  const curtain = canvas(1024, (g, n) => { // one curtain is four cubits wide (V) and tiles every four cubits along (U)
    g.fillStyle = L; g.fillRect(0, 0, n, n);
    const band = [[0, 0.035, B], [0.035, 0.02, P], [0.055, 0.02, S], [0.925, 0.02, S], [0.945, 0.02, P], [0.965, 0.035, B]];
    for (const [y, h, c] of band) { g.fillStyle = c; g.fillRect(0, y * n, n, h * n); }
    for (let i = 0; i < 2; i++) wovenCherub(g, (i + 0.5) * n / 2, n * 0.5, n * 0.62, [B, P][i], [[P, S, B], [B, S, P]][i], G);
    g.fillStyle = S; for (let i = 0; i < 2; i++) { g.beginPath(); g.arc(i * n / 2, n / 2, n * 0.022, 0, 7); g.arc(n, n / 2, n * 0.022, 0, 7); g.fill(); }
    weave(g, n, 0.045);
  });
  set('linenCherub', tex(curtain, 4, true));
  const veil = canvas(1024, (g, n) => {
    const q = g.createLinearGradient(0, 0, 0, n); [B, P, S, P, B].forEach((c, i) => q.addColorStop(i / 4, c)); g.fillStyle = q; g.fillRect(0, 0, n, n);
    for (const [x, y] of [[0.25, 0.25], [0.75, 0.25], [0.0, 0.75], [0.5, 0.75], [1.0, 0.75]]) wovenCherub(g, x * n, y * n, n * 0.4, L, [L, '#d9c9a4', B], G);
    g.fillStyle = 'rgba(239,231,214,.55)'; for (const y of [0, 0.5]) g.fillRect(0, y * n - 3, n, 6); weave(g, n, 0.07);
  });
  set('veil', tex(veil, 5, true));
  const screen = canvas(1024, (g, n) => { // blue, purple and scarlet on linen; embroidered lattice, no cherubim (Exodus 26:36)
    [B, P, S, P].forEach((c, i) => { g.fillStyle = c; g.fillRect((i * n) / 4, 0, n / 4 + 1, n); g.fillStyle = L; g.fillRect((i * n) / 4 - 7, 0, 14, n); });
    g.fillRect(n - 7, 0, 7, n); g.lineWidth = 5;
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const x = (i + 0.5) * n / 4, y = (j + 0.5) * n / 4; g.strokeStyle = G; g.beginPath(); g.moveTo(x, y - 96); g.lineTo(x + 74, y); g.lineTo(x, y + 96); g.lineTo(x - 74, y); g.closePath(); g.stroke(); g.fillStyle = L; for (let k = 0; k < 8; k++) { g.save(); g.translate(x, y); g.rotate((k / 8) * Math.PI * 2); g.beginPath(); g.ellipse(0, -28, 9, 20, 0, 0, 7); g.fill(); g.restore(); } g.fillStyle = G; g.beginPath(); g.arc(x, y, 11, 0, 7); g.fill(); }
    weave(g, n, 0.06);
  });
  set('screen', tex(screen, 5, true));
  const hair = canvas(512, (g, n, r) => { g.fillStyle = '#41372f'; g.fillRect(0, 0, n, n); for (let i = 0; i < 5200; i++) { const x = r() * n, y = r() * n, v = 30 + r() * 65 | 0; g.strokeStyle = `rgba(${v + 14},${v + 5},${v},.5)`; g.beginPath(); g.moveTo(x, y); g.lineTo(x + r() * 6 - 3, y + 14 + r() * 16); g.stroke(); } }, 51);
  set('goatHair', tex(hair, 2.2, true), tex(hair, 2.2), 2); set('tent', tex(hair, 3, true), null, 0, 0xc9b39a);
  const hides = (base, a, b, seed) => canvas(1024, (g, n, r) => { g.fillStyle = base; g.fillRect(0, 0, n, n); blobs(g, n, r, 90, 110, (q) => (q() > 0.5 ? a : b)); g.strokeStyle = 'rgba(20,10,5,.5)'; g.lineWidth = 3; g.setLineDash([9, 6]); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) g.strokeRect(i * n / 4 + (j % 2) * n / 8, j * n / 4, n / 4, n / 4); speckle(g, n, r, 9000, 0.06); }, seed);
  set('ramSkin', tex(hides('#97392b', 'rgba(190,80,55,.2)', 'rgba(70,15,10,.2)', 61), 7, true)); set('tachash', tex(hides('#5d6a74', 'rgba(130,150,160,.2)', 'rgba(25,32,40,.22)', 71), 7, true));
  return m;
}

/** Patterned fills for the evidence view: solid, striped and dotted, so shape carries the meaning as well as hue. */
export function evidenceMaterials() {
  const make = (bg, draw) => new T.MeshStandardMaterial({ map: tex(canvas(256, (g, n) => { g.fillStyle = bg; g.fillRect(0, 0, n, n); draw(g, n); }), 1.6, true), roughness: 0.8, side: T.DoubleSide });
  return {
    stated: make('#2f6db3', () => {}),
    inferred: make('#e9a63a', (g, n) => { g.strokeStyle = '#6b3f00'; g.lineWidth = 20; for (let i = -n; i < 2 * n; i += 64) { g.beginPath(); g.moveTo(i, n + 10); g.lineTo(i + n, -10); g.stroke(); } }),
    conjecture: make('#ecebe6', (g, n) => { g.fillStyle = '#565b63'; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { g.beginPath(); g.arc((i + 0.5) * n / 4, (j + 0.5) * n / 4, 11, 0, 7); g.fill(); } }),
  };
}
export const puff = (inner, outer) => { const t = new T.CanvasTexture(canvas(128, (g, n) => { const q = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2); q.addColorStop(0, inner); q.addColorStop(1, outer); g.fillStyle = q; g.fillRect(0, 0, n, n); })); t.colorSpace = T.SRGBColorSpace; return t; };
