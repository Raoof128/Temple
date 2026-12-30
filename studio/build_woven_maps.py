"""Woven textures: linen, goat hair, the cherub curtains, the veil and the embroidered screen.

  python build_woven_maps.py [linen goatHair linenCherub veil screen]

Figures are drawn as yarn numbers on a loom grid, one cell per warp and pick, then every cell is rendered as a thread with
its own height, dye lot and wobble. Plain linen and goat hair start from CC0 scans of real cloth (rough_linen, hessian_380).
Output: work/textures/woven_<name>/{diff,nor,rough}.png + tile.json (cubits per repeat), and WebP in public/assets/tex.
Figures: striding winged creatures with a human head, after Late Bronze and Iron Age Levantine ivories. The Bible does not
describe the cherubim on the cloth; this form is a scholarly guess, not a claim.
"""
import json, math, sys
import bpy, numpy as np
import core, cloth_lib as C
from cloth_lib import noise

# yarns: sRGB colour, roughness, relief, dye-lot swing
YARN = {
    "linen": ((208, 194, 163), .86, 0.0, .08), "blue": ((49, 67, 99), .90, 0.0, .34), "sky": ((112, 131, 143), .90, 0.0, .18), "purple": ((92, 50, 68), .90, 0.0, .30),
    "scarlet": ((143, 56, 43), .90, 0.0, .24), "gold": ((178, 138, 68), .46, .35, .10), "dark": ((62, 46, 46), .92, 0.0, .25), "skin": ((170, 122, 84), .90, 0.0, .08), "ochre": ((166, 124, 74), .90, 0.0, .16), "deep": ((68, 36, 50), .90, 0.0, .28),
}
NAMES = list(YARN); Y = {k: i for i, k in enumerate(NAMES)}


def spline(pts, n=10, closed=True):
    p = np.asarray(pts, float); m = len(p); out = []
    for i in range(m if closed else m - 1):
        a, b, c, d = (p[(i - 1) % m], p[i], p[(i + 1) % m], p[(i + 2) % m]) if closed else (p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, m - 1)])
        t = np.linspace(0, 1, n, endpoint=False)[:, None]; out.append(b + .5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a))))
    if not closed: out.append(p[-1:])
    return np.concatenate(out)


def _hash01(i, j): return C._hash(np.asarray(i), np.asarray(j), 77) * .5 + .5


class Loom:
    """Yarn numbers on a grid that wraps in u (and in v if asked). Drawing is in cubits, v upwards."""

    def __init__(self, w, h, cu, cv, ground="linen", wrap_v=False):
        self.w, self.h, self.a = w, h, np.full((cv, cu), Y[ground], np.uint8); self.cu, self.cv, self.wv = cu, cv, wrap_v; self.M = np.eye(3)

    def fill(self, poly, yarn):
        p = np.c_[np.asarray(poly, float), np.ones(len(poly))] @ self.M.T; x, y = p[:, 0] / self.w * self.cu, p[:, 1] / self.h * self.cv; x2, y2 = np.roll(x, -1), np.roll(y, -1); q = Y[yarn]
        for j in range(math.floor(y.min()), math.ceil(y.max()) + 1):
            if not self.wv and not 0 <= j < self.cv: continue
            c = j + .5; hit = ((y <= c) & (y2 > c)) | ((y2 <= c) & (y > c))
            if not hit.any(): continue
            s = np.sort(x[hit] + (c - y[hit]) / (y2[hit] - y[hit]) * (x2[hit] - x[hit])); r = self.a[j % self.cv]
            for a, b in zip(s[::2], s[1::2]):
                a, b = math.ceil(a - .5), math.ceil(b - .5)
                if b > a: r[np.arange(a, b) % self.cu] = q

    def stroke(self, pts, width, yarn, taper=False):
        p = np.asarray(pts, float); d = np.gradient(p, axis=0); n = np.stack([-d[:, 1], d[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; w = np.full(len(p), width / 2)
        if taper: w = w * np.linspace(1, .35, len(p))
        for i in range(len(p) - 1): self.fill([p[i] + n[i] * w[i], p[i + 1] + n[i + 1] * w[i + 1], p[i + 1] - n[i + 1] * w[i + 1], p[i] - n[i] * w[i]], yarn)
        for i in range(1, len(p) - 1): self.disc(p[i], w[i], yarn, 8)

    def shape(self, poly, yarn, line=None, lw=.02):
        self.fill(poly, yarn)
        if line: self.stroke(np.concatenate([poly, poly[:1]]), lw, line)

    def hatch(self, poly, yarn, every=4, slope=.35):
        """Shading as weavers do it: long tapering picks of a second yarn let into the first."""
        b = self.a.copy(); self.fill(poly, yarn); j, i = np.nonzero(self.a != b); r = _hash01(i // 9 + (j // 2) * 7, j // 2); k = ((j // 2) % every != 0) | (r < .18); self.a[j[k], i[k]] = b[j[k], i[k]]

    def loosen(self, seed=1, amp=.9):
        """Colour joins never land on quite the same warp twice."""
        J, I = np.mgrid[:self.cv, :self.cu]; px = self.cu // 4, self.cv // 2; d = np.round(amp * (noise(I / 4, J / 2, seed, 1, period=px) + .5 * noise(I / 8, J, seed + 3, 1, period=(self.cu // 8, self.cv)))).astype(int); self.a = self.a[J, (I + d) % self.cu]

    def disc(self, c, r, yarn, n=20): t = np.arange(n) / n * 2 * np.pi; self.fill(np.stack([c[0] + r * np.cos(t), c[1] + r * np.sin(t)], 1), yarn)

    def band(self, v0, v1, yarn): self.fill_abs(v0, v1, yarn)

    def fill_abs(self, v0, v1, yarn): self.a[int(round(v0 / self.h * self.cv)):int(round(v1 / self.h * self.cv))] = Y[yarn]

    def at(self, x, y, s=1.0, flip=False, rot=0.0):
        c, q = math.cos(rot), math.sin(rot); self.M = np.array([[c, -q, x], [q, c, y], [0, 0, 1.0]]) @ np.diag([-s if flip else s, s, 1]); return self


def cherub(L, x, y, size, flip, pal, seed=0):
    """Striding winged creature facing right (left when flipped), feet on y. Drawn on a 100-unit body, `size` cubits long."""
    r = np.random.default_rng(seed); j = lambda p, k=.55: np.asarray(p, float) + r.normal(0, k, (len(p), 2)); L.at(x - (-1 if flip else 1) * size / 2, y, size / 100, flip); body, body2, w1, w2, w3, line, light = pal; lw = .85
    S = lambda p, c, ln=line, k=.4: L.shape(spline(j(p, k), 8), c, ln, lw)
    # far wing, far legs
    def wing(ox, oy, sc, cols, a0=0.0):
        P = lambda q: np.array([64 + ox + (q[0] - 64) * sc, 48 + oy + (q[1] - 48) * sc]); cov = spline([(30, 86), (38, 78), (45, 70), (51, 61), (56, 50)], 12, False); tip = spline([(1, 101), (2, 91), (6, 81), (12, 72.5), (20, 65.5), (29, 60), (39, 56)], 12, False); n = 13
        for k in range(n - 1, -1, -1):
            t = k / (n - 1); b = P(cov[int(t * (len(cov) - 1))]); e = P(tip[int(t * (len(tip) - 1))]) + r.normal(0, .5, 2); d = e - b; q = np.array([-d[1], d[0]]) / np.hypot(*d); w = (3.5 - .8 * t) * sc; up = q * (2.6 * (1 - t))
            m = b + d * .55 + up; path = spline([b, m, b + d * .86 + up * .7, e], 6, False); g = np.gradient(path, axis=0); nn = np.stack([-g[:, 1], g[:, 0]], 1) / np.hypot(g[:, 0], g[:, 1])[:, None]; ww = w * np.concatenate([np.linspace(.75, 1, len(path) - 6), [.98, .93, .82, .64, .40, .12]])[:, None]
            L.fill(np.concatenate([path + nn * (ww + .9), (path - nn * (ww + .9))[::-1]]), light); L.fill(np.concatenate([path + nn * ww, (path - nn * ww)[::-1]]), cols[k % 3]); L.hatch(np.concatenate([path, (path - nn * ww)[::-1]]), line, 3); L.stroke(path[1:-2], .5, light)
        c2 = spline([(40, 86), (47, 76), (53, 66), (58, 55), (60, 46)], 12, False); n2 = 9
        for k in range(n2 - 1, -1, -1):
            t = k / (n2 - 1); b = P(c2[int(t * (len(c2) - 1))]); e = P(cov[int(t * (len(cov) - 1))]) ; d = e - b; e = e + d / np.hypot(*d) * 4; d = e - b; q = np.array([-d[1], d[0]]) / np.hypot(*d); w = 3.2 * sc
            L.fill([b + q * w, b + d * .75 + q * w, e + q * w * .4, e - q * w * .4, b + d * .75 - q * w, b - q * w], light); w -= .8; L.fill([b + q * w, b + d * .74 + q * w, e - d * .06 + q * w * .3, e - d * .06 - q * w * .3, b + d * .74 - q * w, b - q * w], cols[(k + 1) % 3])
        S2 = [P(q) for q in [(66, 42), (68, 52), (64, 64), (57, 75), (47, 86), (34, 95), (20, 101), (3, 102.5), (18, 96), (30, 88), (41, 79), (49, 69), (54, 59), (57, 48), (60, 41)]]
        L.shape(spline(S2, 8), body2, line, lw)
        for k in range(16):  # small scales on the wing arm
            t = k / 15; a = spline([P(q) for q in [(63, 46), (62, 60), (54, 73), (43, 84), (28, 93), (12, 99)]], 10, False); q = a[int(t * (len(a) - 1))]; L.disc(q, 1.55 * sc * (1 - .35 * t), light, 8); L.disc(q, .75 * sc, line, 6)
    wing(5, 2, .86, (w2, w3, w1))
    S([(25, 40), (25, 28), (27, 20), (25.5, 12), (26, 5), (25, 0), (37, 0), (36.5, 3.4), (31.5, 5), (31, 13), (34, 21), (37, 30), (37, 39)], body2); S([(58, 42), (57, 28), (58.5, 16), (57, 6), (56, 0), (67.5, 0), (67, 3.4), (62.5, 5), (63, 16), (65, 28), (67, 40)], body2)
    # tail
    t = spline([(16, 49), (8, 50), (2, 57), (1.5, 67), (6, 74), (12, 73.5), (13, 68.5), (9.5, 66.5)], 8, False); L.stroke(t, 4.2, line); L.stroke(t, 2.2, body); L.disc((9.6, 67.5), 3.2, line, 12); L.disc((9.6, 67.5), 2.2, light, 12)
    S([(17, 50), (30, 53), (46, 52), (60, 55), (70, 60), (78, 55), (80, 45), (76, 37), (62, 33), (46, 35.5), (33, 33), (22, 29), (14, 35), (12.5, 44)], body)
    S([(13, 43), (11, 33), (13.5, 24), (8.5, 16), (9.5, 8), (8, 0), (20.5, 0), (20, 3.4), (15, 5), (14.6, 12), (19, 19), (27, 27), (30, 37), (24, 45)], body); S([(66, 46), (66, 32), (69, 20), (71, 10), (71, 0), (84, 0), (83.5, 3.4), (77.6, 5), (77, 12), (77, 22), (79, 33), (79, 46)], body)
    for a in [(17, 40, 25, 31), (20, 42, 28, 34), (70, 41, 71, 30), (74, 41, 75, 31)]: L.stroke(spline([a[:2], ((a[0] + a[2]) / 2 + 1.5, (a[1] + a[3]) / 2 + 1), a[2:]], 5, False), 1.0, light)
    for k in range(5): L.stroke([(34 + 5 * k, 37.5 + (k % 2)), (35.5 + 5 * k, 42.5 + (k % 2))], 1.0, light)
    # apron panel hanging before the chest
    ap = [(79, 44), (85, 42), (87, 17), (80, 17)]; L.shape(np.array(ap, float), w3, line, lw)
    for k in range(5): v = 20 + k * 5; L.stroke([(80.2, v), (86.4, v)], 1.5, light if k % 2 else w1)
    L.hatch(spline([(34, 34), (46, 36.5), (62, 34), (76, 38), (79, 45), (70, 43), (56, 41), (40, 41)], 6), body2); L.hatch(spline([(13, 40), (12, 33), (15, 25), (11, 17), (14, 14), (19, 20), (17, 30), (18, 40)], 6), body2); L.hatch(spline([(67, 44), (67, 32), (70, 20), (72.5, 8), (75, 8), (73, 22), (72, 34), (72, 44)], 6), body2)
    L.hatch(spline([(20, 49), (34, 52), (50, 51), (62, 54), (60, 51), (46, 48), (30, 48)], 6), light, 6)
    wing(0, 0, 1.0, (w1, w2, w3))
    # neck, face, headcloth, cap
    L.shape(np.concatenate([spline([(70, 56), (71, 66), (74, 78), (79, 84), (86, 81)], 6, False), np.array([(87, 77.6), (90.4, 73.6), (88.4, 72.3), (89.3, 71), (88.5, 69.8), (89, 68.6), (87.2, 66), (83.5, 64.6), (82, 60), (82, 54)])]), "skin", line, lw)
    S([(86.4, 81), (83, 86), (76, 87), (70, 82), (68, 73), (66.5, 63), (62, 55), (67, 52), (74, 54), (76, 62), (77.5, 69), (79, 75.5), (82, 78.2)], w1)
    for k in range(9): v = 55 + k * 3.4; L.stroke([(66.5 + k * .55, v), (75 + k * .55, v + .8)], 1.0, light)
    L.stroke(spline([(80, 79.8), (84, 79.2), (87.4, 79.6)], 5, False), 1.5, "gold"); e = [(82.6, 75.6), (84.6, 77), (87, 75.8), (84.8, 74.7)]; L.fill(spline(e, 6), light); L.disc((85, 75.9), .85, line, 8); L.stroke([(82, 78), (84.8, 78.7), (87, 77.8)], .8, line); L.stroke([(86.3, 69.9), (88.6, 70)], .7, line); L.disc((79.4, 73.6), 1.5, "skin", 10); L.disc((79.4, 73.4), .6, line, 6)
    L.shape(np.array([(74.5, 87), (85.5, 82.5), (87.5, 93), (84.5, 97.5), (77.5, 98.5), (73.5, 95)]), w3, line, lw)
    for k in range(4): L.stroke([(76.6 + 2.8 * k, 87.4 - 1.1 * k), (76.5 + 3.0 * k, 96.5 - .7 * k)], 1.1, light)
    L.stroke([(74.2, 88.6), (86, 84)], 1.7, "gold")
    for k, c in enumerate((light, w1, "gold", w3)): L.stroke(spline([(65.5 - k * .9, 60 - k * 1.5), (72, 55.5 - k * 2.2), (82 + k * .5, 56 - k * 2)], 6, False), 1.5, c)
    L.M = np.eye(3)


def rosette(L, x, y, s, petals, a, b, c, rot=0.0):
    L.at(x, y, s, rot=rot); L.disc((0, 0), 1.12, a, 28)
    for k in range(petals): q = 2 * np.pi * k / petals; d = np.array([math.cos(q), math.sin(q)]); n = np.array([-d[1], d[0]]); w = 1.05 * math.pi / petals * .8; L.fill(spline([d * .22, d * .62 + n * w * .72, d * .98 + n * w * .3, d * .98 - n * w * .3, d * .62 - n * w * .72], 5), b)
    L.disc((0, 0), .26, c, 12); L.M = np.eye(3)


def lotus(L, x, y, s, a, b, c, flip=1, bud=False):
    L.at(x, y, s); f = lambda p: np.asarray(p, float) * (1, flip)
    if bud: L.fill(spline(f([(0, 0), (.24, .25), (.2, .7), (0, 1.0), (-.2, .7), (-.24, .25)]), 6), a); L.fill(spline(f([(0, .1), (.1, .4), (0, .8), (-.1, .4)]), 6), b)
    else:
        L.fill(f([(-.12, 0), (.12, 0), (.62, .95), (-.62, .95)]), c)
        for k, q in enumerate((-.62, .62, -.32, .32, 0)): t = np.array([q, .98]); n = np.array([t[1], -t[0]]) / np.hypot(*t) * .13; L.fill(spline(f([(0, 0), t * .55 + n, t, t * .55 - n]), 6), a if k in (0, 1, 4) else b)
        L.fill(f([(-.16, 0), (.16, 0), (.1, .16), (-.1, .16)]), b)
    L.M = np.eye(3)


def tree(L, x, y, h, a, b, c, line, seed=0):
    """Stylised sacred tree: a stem with paired volutes under a palmette."""
    L.at(x, y, h); L.fill([(-.035, 0), (.035, 0), (.03, .66), (-.03, .66)], c); L.fill([(-.13, 0), (.13, 0), (.08, .06), (-.08, .06)], a)
    for v, s in ((.14, .17), (.34, .145), (.52, .12)):
        for m in (-1, 1):
            t = np.linspace(0, 1, 22); ang = t * 5.6; rr = s * .55 * (1 - .75 * t); p = np.stack([m * (.03 + s * .55 + -rr * np.cos(ang)), v + s * .35 + rr * np.sin(ang)], 1); L.stroke(p, .034, line); L.stroke(p, .021, a)
        L.fill([(-.055, v - .015), (.055, v - .015), (.055, v + .02), (-.055, v + .02)], b)
    for k in range(9):
        q = math.radians(-88 + 22 * k); d = np.array([math.sin(q), math.cos(q)]); n = np.array([d[1], -d[0]]); R = .30 * (1 + .12 * math.cos(q)); o = np.array([0, .67]); L.fill(spline([o + d * .05, o + d * R * .7 + n * .034, o + d * R + n * .02, o + d * R - n * .02, o + d * R * .7 - n * .034], 5), line); L.fill(spline([o + d * .07, o + d * R * .7 + n * .024, o + d * (R - .015), o + d * R * .7 - n * .024], 5), (a, b, c)[k % 3])
    L.disc((0, .67), .055, line, 14); L.disc((0, .67), .035, c, 14); L.M = np.eye(3)


def guilloche(L, v, r, n, cols, line):
    s = L.w / n; x = np.linspace(-s, L.w + s, int((n + 2) * 26))
    for k, c in enumerate(cols):
        ph = math.pi * k; y = v + r * .55 * np.sin(math.pi * x / s + ph); seg = np.stack([x, y], 1)
        for i in range(0, len(seg) - 13, 13):  # over and under
            if (i // 13 + k) % 2 == 0: L.stroke(seg[i:i + 14], r * .62, line); L.stroke(seg[i:i + 14], r * .40, c)
    for k, c in enumerate(cols):
        ph = math.pi * k; y = v + r * .55 * np.sin(math.pi * x / s + ph); seg = np.stack([x, y], 1)
        for i in range(0, len(seg) - 13, 13):
            if (i // 13 + k) % 2 == 1: L.stroke(seg[i:i + 14], r * .62, line); L.stroke(seg[i:i + 14], r * .40, c)
    for i in range(n): L.disc(((i + .5) * s, v), r * .16, cols[0], 8)


def stripes(L, v, seq):
    for w, c in seq: L.fill_abs(v, v + w, c); v += w
    return v


def zigzag(L, v, h, n, a):
    s = L.w / n
    for i in range(n): L.fill([(i * s, v), ((i + 1) * s, v), ((i + .5) * s, v + h)], a)


# ---- threads -------------------------------------------------------------------------------
def srgb(a): return np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-9, None) ** (1 / 2.4) - .055)
def lin(a): return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def weave(L, W, H, kind="tapestry", seed=3, wander=2.6, plain=()):
    """Render the loom grid as threads. One warp and one pair of picks per cell."""
    cw, ch = W / L.cu, H / L.cv; rgb = lin(np.array([YARN[k][0] for k in NAMES]) / 255.0).astype(np.float32); ro = np.array([YARN[k][1] for k in NAMES], np.float32); rel = np.array([YARN[k][2] for k in NAMES]); swing = np.array([YARN[k][3] for k in NAMES]); pl = np.zeros(len(NAMES), bool); pl[[Y[k] for k in plain]] = True
    D, Hh, Rr = np.empty((H, W, 3), np.float32), np.empty((H, W), np.float32), np.empty((H, W), np.float32); rg = np.random.default_rng(seed); cell = rg.normal(0, 1, (L.cv, L.cu)).astype(np.float32); pick = rg.normal(0, 1, (L.cv, len(NAMES))).astype(np.float32); warp = rg.normal(0, 1, L.cu).astype(np.float32); x = np.arange(W) + .5; B = 512
    k1 = (max(2, round(W / 512)), max(2, round(H / 512))); lots = np.stack([noise(np.arange(L.cv) / L.cv * 9 * max(1, L.h / 4), i * 7.3, seed + i, 4) for i in range(len(NAMES))], 1)
    for y0 in range(0, H, B):
        yy = np.arange(y0, min(H, y0 + B)) + .5; X, Yy = np.meshgrid(x, yy); nx, ny = X / W, Yy / H
        dx = wander * noise(nx * k1[0], ny * k1[1] * 1.0, seed + 5, 3, period=k1) + .5 * noise(nx * k1[0] * 12, ny * k1[1] * 12, seed + 6, 1, period=(k1[0] * 12, k1[1] * 12)); dy = wander * 1.3 * noise(nx * k1[0], ny * k1[1], seed + 8, 3, period=k1) + .5 * noise(nx * k1[0] * 14, ny * k1[1] * 10, seed + 9, 1, period=(k1[0] * 14, k1[1] * 10))
        a, b = (X + dx) / cw, (Yy + dy) / ch; i = np.floor(a).astype(int); fa = a - i; i %= L.cu; b2 = b + .5 * (i % 2); jj = np.floor(b2).astype(int); fb = b2 - jj; jj %= L.cv; yn = L.a[jj, i]
        bead = np.sqrt(np.clip(1 - (2 * fb - 1) ** 2 * .92, 0, 1)) * (.62 + .38 * np.sqrt(np.clip(1 - (2 * fa - 1) ** 2, 0, 1)))
        if pl.any():  # plain weave ground: warp and weft take turns on top
            over = (i + np.floor(b).astype(int)) % 2 == 0; f1 = b - np.floor(b); p1 = np.where(over, np.sqrt(np.clip(1 - (2 * f1 - 1) ** 2, 0, 1)) * (.55 + .45 * np.sin(np.pi * fa)), np.sqrt(np.clip(1 - (2 * fa - 1) ** 2, 0, 1)) * (.55 + .45 * np.sin(np.pi * f1))); isp = pl[yn]
            if kind == "embroidery":  # satin stitches laid over the ground, slanting with the yarn
                sl = np.where(yn % 2 == 0, 1, -1); q = (X + dx) * .62 + sl * (Yy + dy) * .78; fq = q / 3.6 - np.floor(q / 3.6); al = ((X + dx) * -.78 * sl + (Yy + dy) * .62) / 26 + np.floor(q / 3.6) * .37; st = al - np.floor(al); bead = .12 + np.sqrt(np.clip(1 - (2 * fq - 1) ** 2, 0, 1)) * (.5 + .5 * np.clip(np.minimum(st, 1 - st) * 6, 0, 1)); lift = .45 * ~isp
            else: lift = 0
            bead = np.where(isp, p1, bead)
        else: lift = 0
        s = 1 + swing[yn] * (.75 * lots[jj, yn] + .22 * pick[jj, yn]) + .045 * cell[jj, i] + .025 * warp[i]; fib = noise(X * .55 + i * 3.1, Yy * .21 + jj * 5.7, seed + 21, 2); s += .10 * fib; fade = .5 + .5 * noise(nx * k1[0] * .5, ny * k1[1] * .5, seed + 40, 3, period=(k1[0] // 2, k1[1] // 2)); h = bead + lift + rel[yn] * .4 + .10 * fib + .05 * cell[jj, i]; cav = np.clip(.42 + .66 * np.minimum(bead, 1), 0, 1.06)
        c0 = rgb[yn]; gy = c0.mean(-1, keepdims=True); f0 = (.05 + .12 * fade)[..., None]; c0 = c0 * (1 - f0) + (gy * .55 + rgb[0] * .45) * f0; D[y0:y0 + B] = np.clip(c0 * (s * cav)[..., None], 0, 1); Hh[y0:y0 + B] = h; Rr[y0:y0 + B] = np.clip(ro[yn] + .06 * fib - .05 * bead + .05, 0, 1)
    for k in range(W * H // 1500):  # wool fibres that have worked loose
        n = int(rg.uniform(8, 34)); a = rg.normal(np.pi / 2, .9); t = a + rg.normal(0, .03) * np.arange(n); px = (rg.integers(0, W) + np.cumsum(np.cos(t))).astype(int) % W; py = (rg.integers(0, H) + np.cumsum(np.sin(t))).astype(int) % H; D[py, px] = np.clip(D[py[0], px[0]] * rg.uniform(.72, 1.28) + rg.uniform(0, .018), 0, 1); Hh[py, px] += .22
    return D, Hh, Rr


def normal_map(h, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; n = np.stack([-dx, -dy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=2, keepdims=True); return n * .5 + .5


def write(path, a, web=None, quality=82, half=1):
    a = np.asarray(a, np.float32); a = a[..., None].repeat(3, 2) if a.ndim == 2 else a
    for k in range(half - 1 if web else 0): a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    H, W = a.shape[:2]; im = bpy.data.images.new("w", W, H, alpha=False, float_buffer=False); im.colorspace_settings.name = "Non-Color"; px = np.ones((H, W, 4), np.float32); px[..., :3] = a; im.pixels.foreach_set(px.ravel()); s = bpy.context.scene.render.image_settings
    s.file_format = "WEBP" if web else "PNG"; s.color_mode = "RGB"; s.color_depth = "8"
    if web: s.quality = quality
    else: s.compression = 40
    bpy.context.scene.view_settings.view_transform = "Raw"; im.save_render(str(path), scene=bpy.context.scene); bpy.data.images.remove(im)


def export(name, D, h, R, tile, bump, web_half=2):
    """D is linear colour. Row 0 is the bottom, as Blender stores it."""
    d = core.TEX / f"woven_{name}"; d.mkdir(parents=True, exist_ok=True); N = normal_map(h, bump) if h.ndim == 2 else h; S = srgb(D)
    write(d / "diff.png", S); write(d / "nor.png", N); write(d / "rough.png", R); (d / "tile.json").write_text(json.dumps({"u": tile[0], "v": tile[1]}))
    N2 = N * 2 - 1; N2 = (N2[::2, ::2] + N2[1::2, ::2] + N2[::2, 1::2] + N2[1::2, 1::2]) / 4; N2 /= np.linalg.norm(N2, axis=2, keepdims=True); D2 = srgb((D[::2, ::2] + D[1::2, ::2] + D[::2, 1::2] + D[1::2, 1::2]) / 4); R2 = (R[::2, ::2] + R[1::2, 1::2]) / 2
    for k, a, q0 in (("diff", D2, 86), ("nor", N2 * .5 + .5, 80), ("rough", R2, 60)):
        for q in range(q0, 8, -7):
            p = C.WEBTEX / f"woven_{name}_{k}.webp"; write(p, a, web=True, quality=q)
            if p.stat().st_size <= 700_000: break
        else:  # thread noise will not squeeze any further: halve it
            a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
            for q in range(q0, 20, -7):
                write(p, a, web=True, quality=q)
                if p.stat().st_size <= 700_000: break
        print(f"  {p.name} {a.shape[1]}x{a.shape[0]} q{q} {p.stat().st_size // 1000} KB")
    t = C.WEBTEX / "woven_tiles.json"; j = json.loads(t.read_text()) if t.exists() else {}; j[name] = {"u": tile[0], "v": tile[1]}; t.write_text(json.dumps(j, indent=1, sort_keys=True))
    print("woven", name, D.shape, tile)


def load(path, n):
    im = bpy.data.images.load(str(path)); im.colorspace_settings.name = "Non-Color"; w, h = im.size
    im.scale(n, n); a = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(n, n, 4)[..., :3]


# ---- the five cloths -----------------------------------------------------------------------
def scan(id, n, rep):
    """Linear luminance, normal and roughness of a scan, repeated rep times each way."""
    t = core.TEX / id; d, q, r = lin(load(t / "diff.jpg", n)).mean(2).astype(np.float32), load(t / "nor.jpg", n), load(t / "rough.jpg", n).mean(2); return np.tile(d, (rep, rep)), np.tile(q, (rep, rep, 1)), np.tile(r, (rep, rep))


def cloud(n, kx, ky, seed, octaves=3):
    """Tiling noise over a whole map, made in strips to keep memory low."""
    a = np.empty((n, n), np.float32); x = np.arange(n) / n * kx
    for j in range(0, n, 256): a[j:j + 256] = noise(x[None], (np.arange(j, j + 256) / n * ky)[:, None], seed, octaves, period=(kx, max(1, ky)))
    return a


def flat(l, n, rep):
    """Take out the slow shading of a scan so that its repeat does not show."""
    f = np.fft.rfft2(l); ky = np.fft.fftfreq(l.shape[0])[:, None] * l.shape[0]; kx = np.fft.rfftfreq(l.shape[1])[None] * l.shape[1]; g = np.exp(-(kx ** 2 + ky ** 2) / (2 * (5 * rep) ** 2)); return (l - np.fft.irfft2(f * g, s=l.shape)).astype(np.float32)


def threads(n, count, seed, length, amp, wide=2.0):
    """Slubs: single yarns that run thicker or darker for a while, both ways of the cloth."""
    r = np.random.default_rng(seed); a = np.zeros((n, n), np.float32); t = np.linspace(-1, 1, length)
    for k in range(count):
        L = int(length * r.uniform(.3, 1)); w = r.uniform(.6, 1) * wide; x0, y0 = r.integers(0, n, 2); s = np.interp(np.linspace(-1, 1, L), t, 1 - t ** 2) * r.normal(0, 1) * amp; i = (x0 + np.arange(L)) % n; dr = np.cumsum(r.normal(0, .05, L))
        for o in range(-3, 4):
            f = np.exp(-(o / w) ** 2); j = np.round(y0 + o + dr).astype(int) % n
            if k % 2: a[i, j] += s * f
            else: a[j, i] += s * f
    return a


def make_linen():
    n = 2048; d, nr, ro = scan("rough_linen", n, 2); l = flat(d, n, 2); l /= l.std(); N = 4096; sl = threads(N, 1500, 4, 900, 1.0); v = np.clip(1 + .062 * np.clip(l, -4, 4) + .035 * sl, .4, 1.25)
    base = lin(np.array([226, 216, 192]) / 255.0).astype(np.float32); warm = lin(np.array([206, 186, 150]) / 255.0).astype(np.float32); f = np.clip(.10 - .045 * sl + .05 * cloud(N, 6, 6, 3), 0, 1)[..., None]
    D = (base * (1 - f) + warm * f) * v[..., None]; q = nr * 2 - 1; q[..., :2] *= 1.25; q[..., 0] -= .06 * np.gradient(sl, axis=1); q[..., 1] -= .06 * np.gradient(sl, axis=0); q /= np.linalg.norm(q, axis=2, keepdims=True); export("linen", D, q * .5 + .5, np.clip(ro * .25 + .66, 0, 1), (1.22, 1.22), 1)


def make_goatHair():
    n = 1024; d, nr, ro = scan("hessian_380", n, 4); N = 4096; l = flat(d, n, 4); l /= l.std(); sl = threads(N, 2600, 14, 1100, 1.0, 3.2); r = np.random.default_rng(5)
    lot = noise(np.arange(N) / N * 24, 0, 31, 3, period=(24, 24)).astype(np.float32)[:, None]; v = np.exp(.40 * np.clip(l, -3.2, 2.4) + .13 * sl); dark, brown = lin(np.array([37, 31, 29]) / 255.0).astype(np.float32), lin(np.array([80, 60, 46]) / 255.0).astype(np.float32); f = np.clip(.22 + .28 * lot + .10 * sl + .10 * cloud(N, 8, 8, 9), 0, 1)[..., None]; D = (dark * (1 - f) + brown * f) * v[..., None]
    hair = np.zeros((N, N), np.float32); hv = np.zeros((N, N), np.float32)  # loose fibres standing off the yarn
    for k in range(52000):
        L = int(r.uniform(10, 46)); a = r.choice([0, np.pi / 2]) + r.normal(0, .5); c = r.normal(0, .010); s = np.arange(L); t = a + c * s; px = (r.integers(0, N) + np.cumsum(np.cos(t))).astype(int) % N; py = (r.integers(0, N) + np.cumsum(np.sin(t))).astype(int) % N; hair[py, px] = 1; hv[py, px] = r.choice([.35, .55, .9, 1.5, 2.6], p=[.2, .25, .33, .17, .05])
    m = hair * .5; D = D * (1 - m[..., None]) + brown * (hv * m)[..., None]; q = nr * 2 - 1; q[..., :2] *= 1.5; q[..., 0] -= .5 * (np.roll(hair, -1, 1) - np.roll(hair, 1, 1)) * .5; q[..., 1] -= .5 * (np.roll(hair, -1, 0) - np.roll(hair, 1, 0)) * .5; q /= np.linalg.norm(q, axis=2, keepdims=True)
    export("goatHair", np.clip(D, 0, 1), q * .5 + .5, np.clip(.86 + .1 * (ro - .5), 0, 1), (2.46, 2.46), 1)


PALS = [("scarlet", "deep", "blue", "sky", "purple", "dark", "linen"), ("blue", "deep", "scarlet", "ochre", "purple", "dark", "linen"), ("purple", "deep", "blue", "ochre", "scarlet", "dark", "linen"), ("ochre", "purple", "blue", "scarlet", "sky", "dark", "linen")]


def make_linenCherub():
    L = Loom(4, 4, 1024, 1024, "linen"); edge = [(.045, "blue"), (.02, "linen"), (.05, "purple"), (.02, "linen"), (.05, "scarlet"), (.02, "linen"), (.02, "gold")]
    v = stripes(L, 0, edge); zigzag(L, v + .01, .09, 40, "blue"); stripes(L, 4 - v, edge[::-1]); [L.fill([(i * .1, 4 - v - .01), ((i + 1) * .1, 4 - v - .01), ((i + .5) * .1, 4 - v - .10)], "blue") for i in range(40)]
    for r_, y in enumerate((.42, 2.12)):
        L.fill_abs(y - .035, y - .015, "purple"); L.fill_abs(y - .008, y + .006, "gold"); o = 2.0 * r_
        cherub(L, .04 + o, y, 1.40, False, PALS[r_ * 2], 3 + r_); cherub(L, 1.96 + o, y, 1.40, True, PALS[r_ * 2 + 1], 8 + r_); tree(L, 1.0 + o, y, 1.02, "blue", "scarlet", "ochre", "dark"); tree(L, 3.0 + o, y, 1.12, "purple", "blue", "ochre", "dark")
        for i, (qx, qy) in enumerate([(1.0, 1.36), (3.0, 1.40)]): rosette(L, qx + o, y + qy, .042 + .008 * (i % 3), 8, ("blue", "scarlet", "purple")[i % 3], "linen", "gold", .3 * i)
        for i in range(8): rosette(L, i * .5 + .25 * r_ + .25, y + 1.60 - .02, .040, 8, "scarlet" if i % 2 else "blue", "linen", "gold", .2)
    L.loosen(2); D, h, R = weave(L, 4096, 4096, seed=3); export("linenCherub", D, h, R, (4, 4), 1.35)


def make_veil():
    L = Loom(5, 10, 1280, 2560, "blue"); v = stripes(L, 0, [(.10, "linen"), (.05, "scarlet"), (.03, "gold"), (.12, "purple"), (.03, "gold"), (.36, "deep"), (.03, "gold"), (.10, "scarlet"), (.03, "linen")])
    for i in range(20): lotus(L, (i + .5) * .25, .36, .30, "linen", "sky", "scarlet", bud=i % 2 == 1)
    ground = ["blue", "purple", "scarlet", "blue"]; pal = [("linen", "ochre", "scarlet", "sky", "purple", "dark", "ochre"), ("linen", "ochre", "blue", "sky", "scarlet", "dark", "ochre"), ("ochre", "linen", "blue", "sky", "purple", "dark", "linen"), ("ochre", "linen", "purple", "scarlet", "sky", "dark", "linen")]
    for k in range(4):
        L.fill_abs(v, v + 1.96, ground[k]); L.fill_abs(v + .02, v + .035, "gold"); o = 1.25 * (k % 2) * 2
        cherub(L, .02 + o, v + .06, 1.76, False, pal[k], 20 + k); cherub(L, 2.48 + o, v + .06, 1.76, True, pal[(k + 1) % 4] if ground[k] != "scarlet" else pal[2], 30 + k); tree(L, 1.25 + o, v + .06, 1.24, "ochre", "linen", "sky", "dark"); tree(L, 3.75 + o, v + .06, 1.36, "linen", "ochre", "scarlet" if ground[k] != "scarlet" else "blue", "dark")
        v += 1.96; v = stripes(L, v, [(.025, "gold"), (.16, "deep"), (.025, "gold")])
        if k % 2: guilloche(L, v - .105, .10, 20, ("linen", "scarlet"), "dark")
        else: [rosette(L, (i + .5) * .25, v - .105, .062, 8, "scarlet" if i % 2 else "purple", "linen", "gold", .2) for i in range(20)]
    stripes(L, v, [(.10, "purple"), (.03, "gold"), (max(.05, 10 - v - .13), "linen")]); L.loosen(4); D, h, R = weave(L, 4096, 8192, seed=13, wander=2.2); export("veil", D, h, R, (5, 10), 1.5)


def make_screen():
    L = Loom(5, 5, 1024, 1024, "linen", wrap_v=True); v = stripes(L, 0, [(.11, "blue"), (.02, "linen"), (.09, "purple"), (.02, "linen"), (.09, "scarlet"), (.05, "linen")])
    for i in range(20): lotus(L, (i + .5) * .25, v + .0, .30, "blue", "sky", "scarlet", bud=i % 2 == 1)
    v = .74; v = stripes(L, v, [(.02, "purple"), (.03, "linen"), (.02, "scarlet")]); a = v + .06; W = .625
    for j in range(4):  # lattice of lozenges with rosettes and palmettes
        for i in range(8):
            c = (i * W + (W / 2 if j % 2 else 0), a + (j + .5) * W * .98); k = (i + j * 3) % 3; col = ("blue", "purple", "scarlet")[k]; q = W * .47
            L.at(*c); p = np.array([(0, -q), (q * .98, 0), (0, q), (-q * .98, 0)]); L.stroke(np.concatenate([p, p[:1]]), .028, ("scarlet", "blue", "purple")[k]); L.stroke(np.concatenate([p, p[:1]]) * .82, .012, "gold"); L.M = np.eye(3)
            if j % 2 == 0: rosette(L, *c, .155, 8, col, "linen", "gold", .2 + .07 * ((i * 7) % 5))
            else:
                for f in (1, -1): lotus(L, c[0], c[1] + .01 * f, .19, col, "sky" if k else "scarlet", "ochre", f)
    v = a + 4 * W * .98 + .06; v = stripes(L, v, [(.02, "scarlet"), (.03, "linen"), (.02, "purple"), (.03, "linen"), (.20, "blue"), (.03, "linen")]); guilloche(L, v - .13, .13, 20, ("linen", "scarlet"), "dark")
    for i in range(20): lotus(L, (i + .5) * .25, v + .30, .28, "purple", "scarlet", "sky", -1, bud=i % 2 == 0)
    v += .34; v = stripes(L, v, [(.02, "purple"), (.03, "linen"), (.10, "scarlet"), (.03, "linen")]); zigzag(L, v, .16, 25, "blue"); v += .18; stripes(L, v, [(.015, "gold"), (.05, "linen"), (.10, "purple"), (.02, "linen")])
    L.loosen(6, .7); D, h, R = weave(L, 4096, 4096, "embroidery", 23, 2.4, plain=("linen",)); export("screen", D, h, R, (5, 5), 1.1)


def make_hide():
    """Tanned hide from a CC0 scan, with the scan's machine seam healed over by skin from elsewhere in it."""
    t = core.TEX / "fabric_leather_02"; d = core.TEX / "woven_hide"; d.mkdir(parents=True, exist_ok=True); x = np.arange(4096) / 4096; w = np.clip(1.35 - np.abs(x - .3955) / .020, 0, 1); w = (w * w * (3 - 2 * w))[None, :, None]
    for k in ("diff", "nor", "rough"): a = load(t / f"{k}.jpg", 4096); write(d / f"{k}.png", a * (1 - w) + np.roll(np.roll(a, 1300, 1), 900, 0) * w)
    (d / "tile.json").write_text(json.dumps({"u": 1.12, "v": 1.12}))


if __name__ == "__main__":
    core.reset(); todo = sys.argv[1:] or ["linen", "goatHair", "linenCherub", "veil", "screen", "hide"]
    for k in todo: globals()["make_" + k]()
