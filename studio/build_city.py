"""The city on the ridge south of the court, for walking through in the page.

  python build_city.py build      public/assets/city/city.bin, city.json and the wall, plaster and street pictures
  python build_city.py plan OUT   a map of streets and houses

What is known and what is not: the text gives no plan of the city. The place (the ridge south of the hill) and the kind of house (fieldstone
and mud plaster, flat roofs on beams, one or two floors, outside ladders) follow the archaeology of Iron Age towns in Judah. Every street,
house, stall and shelter here is invented. The leafy shelters belong to the feast of the seventh month (Leviticus 23:42; the gathering is
1 Kings 8:2); putting them on the roofs is a guess. Units are cubits; the page's axes are used here: x north, y up, z east.
"""
import json, math, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import core, terrain_lib as tl, build_env_moriah as E
from terrain_lib import fbm, gnoise

OUT = core.ROOT.parent / "public/assets/city"; rg = np.random.default_rng(1004)
ROAD = [(2, 109), (0, 122), (-14, 140), (-70, 150), (-130, 141), (-190, 133), (-260, 136), (-330, 146), (-400, 157)]  # the beaten track of build_env_moriah.py, rounded
FROM, TO = 92.0, 392.0  # where the houses begin and end, measured along the road
STONE, WOOD, CLOTH, CLAY, LEAF, EARTH = range(6); NAMES = ["wall", "wood", "cloth", "clay", "leaf", "ground"]
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


# ---------------------------------------------------------------- the road and the ground
def spline(P, n=600):
    P = np.array(P, float); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** .5)]; from scipy.interpolate import CubicSpline
    Q = CubicSpline(t, P)(np.linspace(0, t[-1], 4000)); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; u = np.linspace(0, s[-1], n); return np.stack([np.interp(u, s, Q[:, k]) for k in (0, 1)], 1), u


LINE, ARC = spline(ROAD); TAN = np.gradient(LINE, ARC, axis=0); TAN /= np.linalg.norm(TAN, axis=1)[:, None]


def at(u, v):
    """Street coordinates to the ground plan: u along the road from the gate, v across it, positive away from the hill's crest."""
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float)); p = np.stack([np.interp(u, ARC, LINE[:, k]) for k in (0, 1)], -1); t = np.stack([np.interp(u, ARC, TAN[:, k]) for k in (0, 1)], -1); n = np.stack([t[..., 1], -t[..., 0]], -1); return p + n * v[..., None]


GX, GZ, STEP = (-430, 40), (40, 270), 2.0


def ground():
    """Earth of the streets: the hill with its small steps worn away, a little above the land around and sinking into it at the edge of the city."""
    global H, LAND
    from scipy.ndimage import gaussian_filter
    E.setup(); x = np.arange(GX[0], GX[1] + 1, STEP); z = np.arange(GZ[0], GZ[1] + 1, STEP); X, Z = np.meshgrid(x, z, indexing="ij"); LAND = E.shape(X, -Z)[0]; s = gaussian_filter(LAND, 7); d = np.sqrt(((np.stack([X, Z], -1)[:, :, None] - LINE[None, None, ::6]) ** 2).sum(-1)); k = d.argmin(-1); far = d.min(-1); u = ARC[::6][k]
    inside = smooth(74, 56, far) * smooth(FROM - 34, FROM - 6, u) * smooth(TO + 26, TO + 2, u); road = smooth(12, 7, far) * (u > 14) * smooth(TO + 26, TO + 2, u); w_ = 5 * gnoise(X / 11, Z / 11, 12); apron = smooth(-104, -84, X + w_) * smooth(30, 16, X + w_) * smooth(178, 158, Z + w_) * (Z > 104); k = np.maximum(np.maximum(inside, road), apron);  # apron: the trodden ground before the gate
    top = np.maximum(s + .55, LAND + .22); top = gaussian_filter(top, 1.2)
    H = np.where(k > .02, LAND * (1 - k) + top * k - .35 * (1 - k), LAND - .4); court = (np.abs(X) < 66) & (Z < 107.5); H[court] = -.02; return X, Z, k


def high(x, z):
    """Ground height at a place."""
    a = np.clip((np.asarray(x, float) - GX[0]) / STEP, 0, H.shape[0] - 1.001); b = np.clip((np.asarray(z, float) - GZ[0]) / STEP, 0, H.shape[1] - 1.001); i, j = a.astype(int), b.astype(int); f, g = a - i, b - j; return (H[i, j] * (1 - f) + H[i + 1, j] * f) * (1 - g) + (H[i, j + 1] * (1 - f) + H[i + 1, j + 1] * f) * g


# ---------------------------------------------------------------- a store of surfaces, by material
class Store:
    def __init__(self): self.V, self.Q, self.UV, self.C, self.M = [], [], [], [], []; self.n = 0
    def add(self, v, q, mat, uv, col, coat=0.0):
        """v (n, 3), quads (m, 4), uv per point in cubits, colour (3,) or (n, 3), coat: how much plaster covers the stone."""
        v = np.asarray(v, float); n = len(v); self.V.append(v); self.Q.append(np.asarray(q, int) + self.n); self.UV.append(np.asarray(uv, float)); c = np.empty((n, 4)); c[:, :3] = col; c[:, 3] = coat; self.C.append(c); self.M.append(np.full(len(q), mat)); self.n += n
S = Store()


def grid(P, mat, col, coat=0.0, uv=None, flip=False):
    """P (a, b, 3): a sheet of points."""
    a, b = P.shape[:2]; i = np.arange(a * b).reshape(a, b)[:-1, :-1].ravel(); q = np.stack([i, i + 1, i + b + 1, i + b], 1); q = q[:, ::-1] if flip else q
    if uv is None: du = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, 0], axis=0), axis=1))]; dv = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))]; uv = np.stack(np.meshgrid(du, dv, indexing="ij"), -1)
    S.add(P.reshape(-1, 3), q, mat, uv.reshape(-1, 2), col, coat if np.isscalar(coat) else np.ravel(coat))


def box(c, ax, size, mat, col, coat=0.0):
    """A block: centre, three axes (rows), full sizes."""
    ax = np.asarray(ax, float); h = np.asarray(size, float) / 2; c = np.asarray(c, float)
    for k in range(3):
        for s in (-1, 1): a, b = (k + 1) % 3, (k + 2) % 3; P = np.array([[c + ax[k] * h[k] * s + ax[a] * h[a] * i + ax[b] * h[b] * j for j in (-1, 1)] for i in (-1, 1)]); grid(P, mat, col, coat, flip=(s > 0) == (np.linalg.det(ax) > 0))


def rod(a, b, r, mat, col, n=6, r2=None):
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d); d = d / L; x = np.cross(d, (0, 1, 0) if abs(d[1]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(d, x); t = np.linspace(0, 2 * np.pi, n + 1); ring = np.outer(np.cos(t), x) + np.outer(np.sin(t), y); r2 = r if r2 is None else r2; P = np.stack([a + ring * r, b + ring * r2, b + ring * r2 * .02], 1); grid(P, mat, col, uv=np.stack(np.meshgrid(t * r, [0, L, L + r], indexing="ij"), -1))


def lathe(c, profile, mat, col, n=12, lean=(0, 0)):
    """profile: (radius, height) from the foot to the lip."""
    t = np.linspace(0, 2 * np.pi, n + 1); p = np.array(profile, float); P = np.stack([np.outer(np.cos(t), p[:, 0]) + lean[0] * p[:, 1], np.tile(p[:, 1], (n + 1, 1)), np.outer(np.sin(t), p[:, 0]) + lean[1] * p[:, 1]], -1) + c; grid(P, mat, col, flip=False)


# ---------------------------------------------------------------- houses
def wobble(P, amount=.16):
    """Hand-laid walls are never straight. The push depends on the place alone, so that walls meeting at a corner move together."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]; q = P.copy(); q[..., 0] += amount * (gnoise(z / 3.1 + y / 4.3, y / 2.7 - z / 5.1, 3) + .5 * gnoise(z / 1.2, y / 1.1, 4)); q[..., 2] += amount * (gnoise(x / 3.1 + y / 4.3, y / 2.7 - x / 5.1, 5) + .5 * gnoise(x / 1.2, y / 1.1, 6)); return q


def wall(p0, p1, z0, z1, col, coat, holes=(), step=1.5, out=None):
    """A wall between two places on the plan, from height z0 to z1, with doors and windows (from, to, bottom, top, kind). `out` points to the open air."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.linalg.norm(p1 - p0); d = (p1 - p0) / L; n = np.array([d[1], -d[0]]); n = n if n @ out > 0 else -n; A = {0.0, L}; B = {z0, z1}
    for a, b, lo, hi, _ in holes: A |= {a, b}; B |= {lo, hi}
    def fill(s): s = sorted(s); r = []; [r.extend(np.linspace(a, b, max(1, int(round((b - a) / step))) + 1)[:-1]) for a, b in zip(s, s[1:]) if b - a > 1e-6]; return np.array(r + [s[-1]])
    a, h = fill(A), fill(B); X, Y = np.meshgrid(a, h, indexing="ij"); batter = .022 * (z1 - Y); P = np.stack([p0[0] + d[0] * X + n[0] * batter, Y, p0[1] + d[1] * X + n[1] * batter], -1); P = wobble(P); i = np.arange(X.size).reshape(X.shape)[:-1, :-1]; mx, my = (a[1:] + a[:-1]) / 2, (h[1:] + h[:-1]) / 2; keep = np.ones(i.shape, bool)
    for q in holes: keep &= ~((mx[:, None] > q[0]) & (mx[:, None] < q[1]) & (my[None] > q[2]) & (my[None] < q[3]))
    i = i[keep]; w = X.shape[1]; f = np.stack([i, i + 1, i + w + 1, i + w], 1); e = P.reshape(-1, 3); nn = np.cross(e[f[0, 1]] - e[f[0, 0]], e[f[0, 3]] - e[f[0, 0]]); f = f if nn[0] * n[0] + nn[2] * n[1] > 0 else f[:, ::-1]
    S.add(e, f, STONE, np.stack([X.ravel() + (p0 @ d), Y.ravel()], 1), col, coat); at3 = lambda s, y, k: np.array([p0[0] + d[0] * s + n[0] * k, y, p0[1] + d[1] * s + n[1] * k]); D3, N3, UP = np.array([d[0], 0, d[1]]), np.array([n[0], 0, n[1]]), np.array([0, 1., 0])
    for a0, a1, lo, hi, kind in holes:
        T = .85; k0 = .022 * (z1 - (lo + hi) / 2) + .10
        for s, y0, s1, y1 in ((a0, lo, a0, hi), (a1, hi, a1, lo), (a0, hi, a1, hi), (a1, lo, a0, lo)): grid(np.array([[at3(s, y0, k0), at3(s, y0, -T)], [at3(s1, y1, k0), at3(s1, y1, -T)]]), STONE, col * .8, coat, flip=(np.cross(D3, UP) @ N3) < 0)
        dark = np.array([.012, .010, .008]); grid(np.array([[at3(a0, lo, -T), at3(a0, hi, -T)], [at3(a1, lo, -T), at3(a1, hi, -T)]]), WOOD, dark, flip=(np.cross(D3, UP) @ N3) > 0)
        box(at3((a0 + a1) / 2, hi + .16, k0 - .22), (D3, UP, N3), (a1 - a0 + 1.1, .34, .62), WOOD, np.array([.20, .135, .085]) * rg.uniform(.7, 1.2))
        if kind == "door":
            if rg.random() < .55: s = a1 + .75 if a1 + 1.2 < L else a0 - .75; lamp(at3(s, lo + 4.05, .022 * (z1 - lo - 4.05)), N3)
            ajar = rg.random() < .45; w_ = a1 - a0; hinge = at3(a0 + .04, 0, -T + .35); turn = rg.uniform(.9, 1.5) if ajar else 0; e1 = D3 * math.cos(turn) - N3 * math.sin(turn); e3 = np.cross(e1, UP); c = np.array([.23, .155, .095]) * rg.uniform(.6, 1.15)
            for k in range(4): b0 = (k + .5) / 4 * w_; box(hinge + e1 * b0 + UP * ((lo + hi) / 2) + e3 * rg.uniform(-.02, .02), (e1, UP, e3), (w_ / 4 - .035, hi - lo - .08, .12), WOOD, c * rg.uniform(.8, 1.15))
            for y in (.22, .75): box(hinge + e1 * w_ / 2 + UP * (lo + (hi - lo) * y) + e3 * .09, (e1, UP, e3), (w_ * .92, .24, .09), WOOD, c * .8); box(hinge + e1 * w_ / 2 + UP * (lo + (hi - lo) * y) - e3 * .09, (e1, UP, e3), (w_ * .92, .24, .09), WOOD, c * .8)
            box(at3((a0 + a1) / 2, lo - .02, .12), (D3, UP, N3), (a1 - a0 + .5, .22, 1.5), STONE, col * .95)
        else:
            for k in range(3): s = a0 + (a1 - a0) * (k + 1) / 4; rod(at3(s, lo, -.25), at3(s, hi, -.25), .05, WOOD, (.16, .11, .07), 5)


def roof(c, top, col, out_n, beams):
    """Flat roof with a low parapet: c are the four corners on the plan, in order; top is the parapet's height."""
    c = np.array(c, float); m = c.mean(0); inner = c + (m - c) * np.minimum(1, .75 * 1.414 / np.linalg.norm(m - c, axis=1))[:, None]; y = top - rg.uniform(.7, 1.15); clay = np.array([.47, .385, .28]) * rg.uniform(.88, 1.1)
    for i in range(4):
        a, b, ia, ib = c[i], c[(i + 1) % 4], inner[i], inner[(i + 1) % 4]; n = max(2, int(np.linalg.norm(b - a) / 1.6)); t = np.linspace(0, 1, n + 1)[:, None]; o, r = a + (b - a) * t, ia + (ib - ia) * t; bump = .10 * gnoise(o[:, 0] / 2.3, o[:, 1] / 2.3, 8)
        P = np.stack([np.stack([q[:, 0], h, q[:, 1]], 1) for q, h in ((o, np.full(n + 1, top)), ((o * .72 + r * .28), top + .12 + bump), ((o * .3 + r * .7), top + .11 + bump), (r, np.full(n + 1, top - .02)), (r, np.full(n + 1, y - .05)))], 1); P[:, 0] = wobble(P[:, 0]); e = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); grid(P, STONE, col, .95, flip=e[1] < 0)
    n = 6; s, t = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n), indexing="ij"); s, t = s[..., None], t[..., None]; q = (inner[0] * (1 - s) + inner[1] * s) * (1 - t) + (inner[3] * (1 - s) + inner[2] * s) * t; P = np.stack([q[..., 0], y + .10 * gnoise(q[..., 0] / 4, q[..., 1] / 4, 9), q[..., 1]], -1); e = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); grid(P, STONE, clay, 1.0, uv=q, flip=e[1] < 0)
    for a, b, o in beams:  # beam ends stand out of the wall below the roof
        a, b, o = map(np.asarray, (a, b, o)); L = np.linalg.norm(b - a)
        for k in np.arange(1.0, L - .6, 1.9): p = a + (b - a) * (k + rg.uniform(-.12, .12)) / L; g = rg.uniform(.45, 1.0); rod((p[0] - o[0] * .4, y - .42, p[1] - o[1] * .4), (p[0] + o[0] * g, y - .42 + rg.uniform(-.05, .05), p[1] + o[1] * g), rg.uniform(.13, .19), WOOD, np.array([.22, .15, .095]) * rg.uniform(.7, 1.2))
    return y, inner


JAR = [(.10, 0), (.34, .16), (.52, .55), (.56, .95), (.46, 1.32), (.22, 1.52), (.16, 1.60), (.17, 1.74), (.22, 1.80), (.17, 1.80), (.13, 1.6)]; BOWL = [(.16, 0), (.42, .12), (.60, .36), (.64, .40), (.58, .38), (.30, .10), (.02, .08)]; BASKET = [(.42, 0), (.58, .30), (.66, .62), (.70, .66), (.62, .64), (.50, .40), (.02, .36)]
def jar(x, y, z, k=1.0): lathe((x, y, z), [(r * k * rg.uniform(.97, 1.03), h * k) for r, h in JAR], CLAY, np.array([.50, .285, .165]) * rg.uniform(.75, 1.2) * np.array([1, rg.uniform(.92, 1.12), rg.uniform(.9, 1.2)]), 12, rg.normal(0, .03, 2))


def heap(c, r, h, col, size=.10, n=34):
    """Fruit or grain piled in a basket."""
    t = np.linspace(0, 2 * np.pi, 9); P = np.stack([np.stack([c[0] + r * q * np.cos(t), np.full(9, c[1] + h * (1 - q ** 1.7)), c[2] + r * q * np.sin(t)], 1) for q in (1, .7, .35, .01)], 1); grid(P, CLAY, np.array(col) * .7)
    if size:
        for _ in range(n): q = r * rg.random() ** .5 * .92; a = rg.uniform(0, 6.28); p = np.array([c[0] + q * math.cos(a), c[1] + h * (1 - (q / r) ** 1.7) + size * .3, c[2] + q * math.sin(a)]); lathe(p - [0, size * .8, 0], [(.02 * size, 0), (size * .8, size * .4), (size, size), (size * .7, size * 1.7), (.02 * size, 2 * size)], CLAY, np.array(col) * rg.uniform(.7, 1.3), 5)


DYE = [(.62, .55, .43), (.55, .47, .35), (.36, .10, .055), (.07, .105, .22), (.44, .30, .12), (.30, .22, .15), (.50, .20, .10)]
def sheet(p00, p10, p11, p01, sag, stripes=True, n=9):
    """Cloth hung between four corners, striped along its length."""
    s, t = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n), indexing="ij"); p = [np.asarray(q, float) for q in (p00, p10, p11, p01)]; s3, t3 = s[..., None], t[..., None]; P = (p[0] * (1 - s3) + p[1] * s3) * (1 - t3) + (p[3] * (1 - s3) + p[2] * s3) * t3; P[..., 1] -= sag * 4 * (s * (1 - s) * .7 + t * (1 - t) * .3) + .05 * np.sin(s * 19 + t * 3); base = np.array(DYE[rg.integers(len(DYE))]); two = np.array(DYE[rg.integers(len(DYE))]); c = np.where((((s * 8 + .5).astype(int) % 4 == 1) & stripes)[..., None], two, base) * rg.uniform(.85, 1.1); grid(P, CLOTH, c.reshape(-1, 3))


def shelter(inner, y):
    """A booth of poles and cut branches on a roof, for the feast of the seventh month."""
    c = inner.mean(0); a = (inner[1] - inner[0]); L = np.linalg.norm(a); a /= L; b = np.array([-a[1], a[0]]); w, d = min(L * .33, 2.9), min(np.linalg.norm(inner[3] - inner[0]) * .30, 2.6); c = c + rg.uniform(-.4, .4, 2); h = 4.1; P = [c + a * w * i + b * d * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for p in P: rod((p[0], y - .1, p[1]), (p[0] + rg.normal(0, .1), y + h, p[1] + rg.normal(0, .1)), .09, WOOD, (.24, .165, .10), 5)
    for i, j in ((0, 1), (3, 2), (0, 3), (1, 2)): rod((P[i][0], y + h - .15, P[i][1]), (P[j][0], y + h - .1, P[j][1]), .07, WOOD, (.26, .18, .11), 5)
    for _ in range(46):  # palm and willow boughs laid across, tips hanging over the edge
        q = c + a * rg.uniform(-w, w) * 1.1 + b * rg.uniform(-d, d) * 1.05; t = rg.uniform(0, 6.28); u = np.array([math.cos(t), math.sin(t)]); n = np.array([-u[1], u[0]]); L = rg.uniform(1.6, 3.0); wd = rg.uniform(.16, .34); s = np.linspace(0, 1, 5); k = wd * np.sin(np.pi * (s * .92 + .06)); m = q + np.outer(s - .5, u) * L; yy = y + h + rg.uniform(0, .4) - 1.6 * np.clip(np.abs(s - .5) * 2 - .55, 0, 1) ** 1.5; G = np.stack([np.stack([m[:, 0] + n[0] * k * e, yy - abs(e) * .10, m[:, 1] + n[1] * k * e], 1) for e in (-1, 0, 1)], 1); grid(G, LEAF, np.array([.115, .155, .045]) * rg.uniform(.65, 1.5) * np.array([rg.uniform(.9, 1.5), 1, 1]), uv=np.stack(np.meshgrid(s, [-1, 0, 1], indexing="ij"), -1))


def ladder(foot, top, side):
    side = np.asarray(side, float); foot, top = np.asarray(foot, float), np.asarray(top, float); s3 = np.array([side[0], 0, side[1]]) * .42
    for k in (-1, 1): rod(foot + s3 * k, top + s3 * k * .85, .07, WOOD, (.25, .175, .11), 5)
    for t in np.arange(.08, .97, .62 / np.linalg.norm(top - foot)): p = foot + (top - foot) * t; rod(p - s3 * 1.15, p + s3 * 1.15, .05, WOOD, (.27, .19, .12), 5)


POSTS = []  # where someone stands: x, z, the way they face, and who
def post(p, to, who): d = np.asarray(to, float) - p; POSTS.append([*np.round(p, 2).tolist(), round(math.atan2(d[0], d[1]), 2), who])
BLOCKS = []  # footprints, for walking round
LAMPS = []  # where an oil lamp burns at night
def lamp(p, n):
    """A clay saucer lamp with a pinched spout, on a wooden bracket beside a door."""
    n = np.asarray(n, float); q = p + n * .62; rod(p - n * .3, q, .06, WOOD, (.2, .14, .09), 5); lathe(q - [0, .02, 0], [(.05, 0), (.17, .03), (.21, .11), (.19, .12), (.12, .05), (.01, .04)], CLAY, (.42, .25, .15), 9); LAMPS.append((q + n * .13 + [0, .20, 0]).round(2).tolist())
def house(u0, u1, va, vb, faces_, fine):
    """One house between u0 and u1, from its front at va to its back at vb. faces_: which sides are open to a lane ("front", "back", "left", "right")."""
    side = 1 if vb > va else -1; c = [at(u0, va), at(u1, va), at(u1, vb), at(u0, vb)]; mid = np.mean(c, 0); door = high(*at((u0 + u1) / 2, va)); floor = max(door, float(np.mean([high(*p) for p in c])) - .6); low = min(float(high(*p)) for p in c) - 1.6; tint = np.array([.60, .505, .385]) * rg.uniform(.86, 1.12) * np.array([1, rg.uniform(.97, 1.03), rg.uniform(.92, 1.06)]); coat = float(rg.choice([.18, .5, .72, .9], p=[.22, .25, .30, .23])); storey = rg.uniform(5.0, 5.7); two = rg.random() < .46; top = floor + storey + .95; BLOCKS.append([p.round(2).tolist() for p in c])
    out = lambda a, b: (lambda n: n if n @ ((a + b) / 2 - mid) > 0 else -n)(np.array([(b - a)[1], -(b - a)[0]]) / np.linalg.norm(b - a)); sides = {"front": (c[0], c[1]), "right": (c[1], c[2]), "back": (c[2], c[3]), "left": (c[3], c[0])}; beams = []
    def holes(name, L, f, second=False):
        if name not in faces_: return []
        h = []
        if not second and name in ("front", "back"): w = rg.uniform(1.95, 2.3); a = rg.uniform(1.2, max(1.3, L - w - 1.2)); g = float(high(*(sides[name][0] + (sides[name][1] - sides[name][0]) * (a + w / 2) / L))); lo = max(g + .12, f - 2.5) if name == "front" else g + .12; h.append((a, a + w, lo, lo + rg.uniform(3.9, 4.3), "door"))
        for _ in range(int(rg.integers(1, 3)) if L > 7 else 1):
            w = rg.uniform(.8, 1.3); a = rg.uniform(.8, L - w - .8); lo = f + rg.uniform(2.9, 3.3) if not second else f + rg.uniform(1.9, 2.3)
            if all(a + w < q[0] - .6 or a > q[1] + .6 for q in h) and lo + 1.5 < f + storey: h.append((a, a + w, lo, lo + rg.uniform(1.0, 1.5), "window"))
        return h
    for n, (a, b) in sides.items(): wall(a, b, low, top, tint, coat, holes(n, np.linalg.norm(b - a), floor), 1.35 if n in faces_ and fine else 3.4, out(a, b)); beams += [(a, b, out(a, b))] if n in faces_ and n in ("front", "back") else []
    y, inner = roof(c, top, tint, None, beams)
    if two:  # an upper room over the back half
        k = rg.uniform(.42, .6); vm = va + (vb - va) * k; e = .35 * side; c2 = [at(u0 + .2, vm), at(u1 - .2, vm), at(u1 - .2, vb - e), at(u0 + .2, vb - e)]; t2 = y + rg.uniform(4.5, 5.0) + .9; m2 = np.mean(c2, 0); out2 = lambda a, b: (lambda n: n if n @ ((a + b) / 2 - m2) > 0 else -n)(np.array([(b - a)[1], -(b - a)[0]]) / np.linalg.norm(b - a)); L = np.linalg.norm(c2[1] - c2[0]); w = 1.95; a = rg.uniform(.8, L - w - .8); H2 = [(a, a + w, y + .1, y + 3.9, "door")]; bm = []
        for i, n in enumerate(("front", "right", "back", "left")): p, q = c2[i], c2[(i + 1) % 4]; wall(p, q, y - .6, t2, tint * 1.02, min(1, coat + .1), H2 if n == "front" else holes(n, np.linalg.norm(q - p), y, True), 1.6 if fine else 3.4, out2(p, q)); bm += [(p, q, out2(p, q))] if n in ("front",) or (n == "back" and "back" in faces_) else []
        roof(c2, t2, tint, None, bm); inner = np.array([inner[0], inner[1], *(lambda a, b: (b, a))(at(u0 + .8, vm - e), at(u1 - .8, vm - e))])
        if rg.random() < .6: p = at(u0 + 1.4, vm - e * 3.4); q = at(u0 + 1.4, vm - e * .2); ladder((p[0], y, p[1]), (q[0], t2 + .5, q[1]), at(u0 + 2, vm) - at(u0 + 1, vm))
    room = np.linalg.norm(inner[3] - inner[0]); r = rg.random()
    if r < .30 and room > 5: shelter(inner, y)
    elif r < .55 and room > 4: p = [inner[0] * .8 + inner[2] * .2, inner[1] * .8 + inner[3] * .2]; a, b = [(q[0], y + 3.0, q[1]) for q in p]; [rod((q[0], y, q[1]), (q[0], y + 3.1, q[1]), .07, WOOD, (.24, .17, .10), 5) for q in p]; rod(a, b, .025, WOOD, (.3, .24, .16), 4); A, B = np.array(a), np.array(b); [sheet(A + (B - A) * s, A + (B - A) * (s + .24), A + (B - A) * (s + .24) - [0, rg.uniform(1.4, 2.2), 0], A + (B - A) * s - [0, rg.uniform(1.4, 2.2), 0], .02, n=6) for s in (.08, .38, .68) if rg.random() < .8]
    for _ in range(int(rg.integers(0, 4))): p = inner[0] + (inner[1] - inner[0]) * rg.uniform(.1, .9) + (inner[3] - inner[0]) * rg.uniform(.1, .3); jar(p[0], y, p[1], rg.uniform(.6, 1))
    return dict(c=c, floor=floor, top=top)


# ---------------------------------------------------------------- the street
def stall(u, side, half):
    """A trader's place against a house front: boards on trestles, baskets, and a cloth for shade."""
    v0, v1 = side * (half + .5), side * (half - 1.6); L = rg.uniform(4.2, 5.8); a, b = at(u, v0), at(u + L, v0); c, d = at(u + L, v1), at(u, v1); y = float(np.mean([high(*p) for p in (a, b, c, d)])); t = (b - a) / np.linalg.norm(b - a); o = (d - a) / np.linalg.norm(d - a); T3, O3, UP = np.array([t[0], 0, t[1]]), np.array([o[0], 0, o[1]]), np.array([0, 1., 0]); m = (a + b + c + d) / 4; C = np.array([m[0], y, m[1]]) - O3 * .15
    ax = (T3, UP, O3) if np.linalg.det(np.array([T3, UP, O3])) > 0 else (T3, UP, O3); w = np.array([.27, .185, .115])
    for k in range(4): box(C + UP * 1.55 + O3 * (k - 1.5) * .42, ax, (L * .92, .11, .39), WOOD, w * rg.uniform(.75, 1.15))
    for s in (-.38, .38):
        for q in (-.55, .55): rod(C + T3 * L * s + O3 * q * 1.2 - UP * .3, C + T3 * L * s + O3 * q * .8 + UP * 1.5, .08, WOOD, w * .8, 5)
    goods = [(.16, .19, .05), (.22, .06, .05), (.30, .20, .07), (.10, .04, .07), (.50, .38, .18), (.42, .30, .15)]
    for s in np.linspace(-.38, .38, int(L / 1.25)):
        p = C + T3 * L * s + O3 * rg.uniform(-.25, .25) + UP * 1.61; r = rg.random()
        if r < .62: lathe(p, [(x * .82, h * .8) for x, h in BASKET], CLAY, np.array([.40, .29, .16]) * rg.uniform(.7, 1.1), 11); g = goods[rg.integers(len(goods))]; heap(p + UP * .42, .50, .28, g, rg.choice([.0, .085, .11]))
        elif r < .85: lathe(p, BOWL, CLAY, (.47, .27, .16), 11)
        else: jar(*p, .5)
    for k in range(int(rg.integers(1, 4))): p = C + T3 * rg.uniform(-.5, .5) * L + O3 * rg.uniform(1.1, 1.5); y2 = float(high(p[0], p[2])); (jar(p[0], y2 - .05, p[2], rg.uniform(.7, 1.05)) if rg.random() < .5 else (lathe((p[0], y2 - .02, p[2]), BASKET, CLAY, (.38, .275, .155), 11), heap((p[0], y2 + .46, p[2]), .6, .34, goods[rg.integers(len(goods))], .1)))
    s_ = at(u + L + .95, side * (half - .55)); post(s_, at(u + L - .2, side * (half - 4)), "trader")
    if rg.random() < .7: post(at(u + L * rg.uniform(.45, .8), side * (half - 2.75)), s_, str(rg.choice(["listener", "listener", "trader"])))
    h = y + rg.uniform(5.0, 5.6); f0, f1 = at(u - .4, side * (half + .9)), at(u + L + .4, side * (half + .9)); g0, g1 = at(u - .5, side * (half - 2.9)), at(u + L + .5, side * (half - 2.9)); l = h - rg.uniform(.7, 1.1)
    for p in (g0, g1): rod((p[0], high(*p) - .2, p[1]), (p[0], l + .15, p[1]), .09, WOOD, w, 5)
    sheet((f0[0], h, f0[1]), (f1[0], h, f1[1]), (g1[0], l, g1[1]), (g0[0], l, g0[1]), rg.uniform(.12, .3)); BLOCKS.append([p.round(2).tolist() for p in (a, b, c, d)])


PATHS = []  # ways people take: list of points on the plan, and the half-width they may use
def lane(uv, half, kind): PATHS.append(dict(points=[p.round(2).tolist() for p in at(*np.array(uv, float).T) if p[0] < -67.5 - half or p[1] > 107.6 + half], half=half, kind=kind))  # never through the wall of the court


def city():
    half = 6.3; rows = {}; cuts = []; u = FROM
    while u < TO - 8:  # blocks of three or four houses, then an alley
        n = int(rg.integers(3, 5)); w = rg.uniform(9.5, 14, n); w *= min(1, (TO - u) / w.sum()); cuts.append((u, w)); u += w.sum() + 4.4
    for side in (-1, 1):
        for bi, (u0, w) in enumerate(cuts):
            u = u0
            for i, k in enumerate(w):
                e = {"front"} | ({"left"} if i == 0 else set()) | ({"right"} if i == len(w) - 1 else set()); j = lambda: rg.uniform(0, .7)
                house(u + .02, u + k - .02, side * (half + j()), side * 23.2, e, True); house(u + .02, u + k - .02, side * (40.2 - j()), side * 23.4, e, True); s2 = e if rg.random() < .9 else None
                if s2: house(u + .02, u + k - .02, side * (45.2 + j()), side * rg.uniform(57, 62), e | {"back"}, True)
                if rg.random() < .42 and k > 9 and side * -1 < 2: stall(u + rg.uniform(1.5, k - 7), side, half)
                p = at(u + rg.uniform(.6, 1.6), side * (half - .75))
                if rg.random() < .5: [jar(*(lambda q: (q[0], float(high(*q)) - .06, q[1]))(p + rg.normal(0, .55, 2)), rg.uniform(.65, 1.1)) for _ in range(rg.integers(1, 4))]
                u += k
        lane([(FROM - 6, side * 42.7), (TO, side * 42.7)] if False else [(x, side * 42.7) for x in np.linspace(FROM - 6, TO, 40)], 1.6, "lane")
    for x in [cuts[0][0] - 4.0] + [u0 + w.sum() + 2.2 for u0, w in cuts]: lane([(x, v) for v in np.linspace(-43, 43, 14)], 1.1, "alley")
    lane([(x, 0) for x in np.linspace(0, TO + 2, 80)], 4.0, "street")
    PATHS[-1]["points"] = [[2, 86], [2, 97]] + PATHS[-1]["points"]  # through the east gate, a little way into the court
    for x in np.arange(FROM + 7, TO - 6, 21.0):  # two or three who have met in the street and stopped
        c = at(x + rg.uniform(-5, 5), rg.choice([-1, 1]) * rg.uniform(3.2, 4.0)); n = int(rg.integers(2, 4)); a0 = rg.uniform(0, 6.28); r = .95 if n == 2 else 1.1; ring = [c + r * np.array([math.cos(a0 + 2 * np.pi * i / n), math.sin(a0 + 2 * np.pi * i / n)]) for i in range(n)]
        if any(np.hypot(q[0] - p[0], q[1] - p[1]) < 2.2 for q in POSTS for p in ring): continue
        for i, p in enumerate(ring): post(p, c + rg.normal(0, .12, 2), "trader" if i == 0 else str(rg.choice(["listener", "trader"])))
    for k in range(3):  # cloths strung right across the street
        x = cuts[min(len(cuts) - 1, k * 2 + 1)][0] + rg.uniform(3, 14); a, b, c, d = at(x, -half - .6), at(x + 5.5, -half - .6), at(x + 5.5, half + .6), at(x, half + .6); y = max(float(high(*p)) for p in (a, b, c, d)) + 6.1; sheet(*[(p[0], y + rg.uniform(-.3, .3), p[1]) for p in (a, b, c, d)], .9, n=12)
    return cuts


def shade():
    """How much sky each point sees: darker under cloths, in corners and in narrow alleys."""
    from mathutils.bvhtree import BVHTree; from mathutils import Vector
    V = np.concatenate(S.V); Q = np.concatenate(S.Q); X, Z, k = GRID; ok = V[:, 1] > -999; step = 2; a, b = X[::step, ::step], Z[::step, ::step]; g = np.stack([a, H[::step, ::step], b], -1).reshape(-1, 3); i = np.arange(a.size).reshape(a.shape)[:-1, :-1].ravel(); w = a.shape[1]; gq = np.stack([i, i + 1, i + w + 1, i + w], 1) + len(V); tree = BVHTree.FromPolygons(np.concatenate([V, g]).tolist(), np.concatenate([Q, gq]).tolist())
    fn = np.cross(V[Q[:, 1]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 0]]); N = np.zeros_like(V); [np.add.at(N, Q[:, j], fn) for j in range(4)]; N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12; r = np.random.default_rng(5); R = r.normal(size=(9, 3)); R[:, 1] = np.abs(R[:, 1]) + .25; R /= np.linalg.norm(R, axis=1)[:, None]
    def see(P, M):
        out = np.ones(len(P))
        for j in range(len(P)):
            m = M[j]; s = t = 0.; o = Vector(P[j] + m * .06)
            for d in R:
                e = d @ m
                if e > .02: t += e; s += e * (tree.ray_cast(o, Vector(d), 24.)[0] is None)
            out[j] = s / t if t else .5
        return out
    return N, see(V, N), see


def pictures():
    """Three pairs of pictures from CC0 scans already in the project: fieldstone, mud plaster and trodden street."""
    from scipy.ndimage import gaussian_filter, zoom
    T = 1024; g = lambda a, k: tl.read_image(tl.tex_path(a, k), linear=True, size=(T, T))[..., :3]; lum = lambda c: c @ np.array([.2126, .7152, .0722], np.float32); wrap = lambda s, seed: gaussian_filter(np.random.default_rng(seed).normal(size=(T, T)), s, mode="wrap"); unit_ = lambda a: a / a.std()
    def nor(h, k): gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; n = np.stack([-gx, gy, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5
    def even(c): return c / gaussian_filter(lum(c), 90, mode="wrap")[..., None] * lum(c).mean()
    st = tl.linear(even(g("broken_wall", "diff"))); st = st / lum(st).mean() * .42; k = lum(st)[..., None]; st = (k * .45 + st * .55) * np.array([1.10, 1.0, .84]); height = g("broken_wall", "disp")[..., 0]; height = (height - height.min()) / np.ptp(height)
    base = g("stadium_limestone_gravel_floor", "diff"); fine = lum(base) - gaussian_filter(lum(base), 20, mode="wrap"); big = unit_(wrap(70, 1)); mid = unit_(wrap(14, 2)); trowel = unit_(gaussian_filter(np.random.default_rng(3).normal(size=(T, T)), (2.5, 22), mode="wrap")); r = np.random.default_rng(4); straw = np.zeros((T, T))
    for _ in range(1500): x, y, a, L = r.uniform(0, T), r.uniform(0, T), r.uniform(0, 3.14), r.uniform(5, 22); t = np.arange(0, L, .5); straw[(y + t * math.sin(a)).astype(int) % T, (x + t * math.cos(a)).astype(int) % T] = r.uniform(-.6, 1)
    crack = np.abs(unit_(wrap(24, 6)) + .25 * unit_(wrap(5, 7))); crack = np.exp(-(crack / .018) ** 2) * (unit_(wrap(60, 8)) > .5); crack = gaussian_filter(crack, .6, mode="wrap"); straw = gaussian_filter(straw, .55, mode="wrap")
    pl = .42 * np.exp(.07 * big + .05 * mid + .03 * trowel + 1.6 * fine)[..., None] * np.array([1.05, 1.0, .90]) * (1 + .55 * straw)[..., None] * (1 - .6 * np.clip(crack, 0, 1))[..., None]; ph = .5 * trowel + .7 * mid + 9 * fine + .8 * straw - 5 * crack
    q = tl.linear(even(g("gravelly_sand", "diff"))); q2 = tl.linear(even(g("dirt_aerial_03", "diff"))); q = (q / lum(q).mean() * .65 + q2 / lum(q2).mean() * .35) * .42; k = lum(q)[..., None]; gr = (k * .55 + q * .45) * np.array([1.0, 1.02, 1.0]) * np.exp(.10 * big)[..., None]; gh = 14 * (lum(base) - gaussian_filter(lum(base), 12, mode="wrap")) + .8 * mid
    save = lambda n, a, q: tl.write_image(np.clip(a, 0, 1).astype(np.float32), OUT / f"{n}.webp", "WEBP", q)
    save("wall_diff", np.concatenate([tl.srgb(np.clip(st, 0, 1))], -1), 82); save("wall_nor", np.concatenate([g("broken_wall", "nor")[..., :2], height[..., None]], -1), 88); save("plaster_diff", tl.srgb(np.clip(pl, 0, 1)), 82); save("plaster_nor", nor(gaussian_filter(ph, .7, mode="wrap"), .55), 80); save("street_diff", tl.srgb(np.clip(gr, 0, 1)), 82); save("street_nor", nor(gaussian_filter(gh, .8, mode="wrap"), .5), 80)


def build():
    global GRID
    t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True); GRID = ground(); cuts = city(); print(f"{len(BLOCKS)} footprints, {sum(map(len, S.Q)) * 2} triangles, {time.time() - t0:.0f} s", flush=True); N, sky, see = shade(); print(f"shaded, {time.time() - t0:.0f} s", flush=True)
    V, Q, UV, C, M = (np.concatenate(a) for a in (S.V, S.Q, S.UV, S.C, S.M)); C[:, :3] *= (.30 + .70 * sky ** .8)[:, None]; X, Z, k = GRID; sel = k > .02; g = np.stack([X, H, Z], -1).reshape(-1, 3); gx, gz = np.gradient(H, STEP); gn = np.stack([-gx, np.ones_like(H), -gz], -1).reshape(-1, 3); gn /= np.linalg.norm(gn, axis=1)[:, None]; gs = np.ones(len(g)); i_ = np.flatnonzero(sel.ravel()); gs[i_] = see(g[i_], gn[i_]); i = np.arange(X.size).reshape(X.shape)[:-1, :-1]; w = X.shape[1]; inside = np.array([[False]])
    cell = (sel[:-1, :-1] | sel[1:, :-1] | sel[:-1, 1:] | sel[1:, 1:]) & ~((np.abs(X[:-1, :-1]) < 66) & (Z[:-1, :-1] < 105.5)); i = i[cell]; gq = np.stack([i, i + 1, i + w + 1, i + w], 1); gc = np.c_[np.outer(.30 + .70 * gs ** .8, [.44, .385, .305]) * np.exp(.12 * fbm(g[:, 0] / 19, g[:, 2] / 19, 3, 61))[:, None], np.zeros(len(g))]; Q = np.concatenate([Q, gq + len(V)]); M = np.concatenate([M, np.full(len(gq), EARTH)]); V = np.concatenate([V, g]); N = np.concatenate([N, gn]); UV = np.concatenate([UV, g[:, [0, 2]]]); C = np.concatenate([C, gc]); blob = bytearray(); parts = []
    def put(a): at_ = len(blob); blob.extend(np.ascontiguousarray(a).tobytes()); blob.extend(b"\0" * (-len(blob) % 4)); return at_
    mid = V[Q].mean(1); tile = np.floor((mid[:, 0] - GX[0]) / 60).astype(int) * 100 + np.floor((mid[:, 2] - GZ[0]) / 80).astype(int); srt = lambda a: np.sqrt(np.clip(a, 0, 1))
    for m in range(6):
        for c in np.unique(tile[M == m]):  # pieces of the city, so that what is behind the visitor is not drawn
            q = Q[(M == m) & (tile == c)]; a, inv = np.unique(q, return_inverse=True); q = inv.reshape(-1, 4); t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); big = len(a) > 65535; parts.append(dict(material=NAMES[m], points=len(a), triangles=len(t), wide=bool(big), index=put(t.astype(np.uint32 if big else np.uint16)), position=put(V[a].astype(np.float32)), normal=put(np.pad(np.round(N[a] * 127).astype(np.int8), ((0, 0), (0, 1)))), uv=put(UV[a].astype(np.float32)), colour=put(np.round(np.c_[srt(C[a, :3]), np.clip(C[a, 3], 0, 1)] * 255).astype(np.uint8))))
    feet = np.where((np.abs(X) < 66) & (Z < 107.5), 0, np.maximum(H, LAND)); h = put(np.round(feet * 100).astype(np.int16)); cv = put(np.round(np.where(Z > 107, k, k * (np.abs(X) > 66)) * 255).astype(np.uint8)); (OUT / "city.bin").write_bytes(blob); info = dict(note="Reconstruction. Streets, houses and stalls are invented.", parts=parts, ground=dict(x=GX[0], z=GZ[0], step=STEP, nx=H.shape[0], nz=H.shape[1], at=h, scale=.01, cover=cv), blocks=BLOCKS, lamps=LAMPS, posts=POSTS, paths=PATHS, line=[p.round(2).tolist() for p in LINE[::6]], reach=[FROM - 34, TO + 26, 74]); (OUT / "city.json").write_text(json.dumps(info, separators=(",", ":"))); pictures()
    print(f"[city] {sum(p['triangles'] for p in parts)} triangles in {len(parts)} pieces, {len(blob) / 1e6:.1f} MB, pictures {sum(f.stat().st_size for f in OUT.glob('*.webp')) / 1e6:.1f} MB, {time.time() - t0:.0f} s", flush=True)



def tethers():
    """Standing animals beside the main street: donkeys along the walls and small pens of sheep and goats. Works on the stored plan with its own dice, so the streets stay as they are."""
    d = json.loads((OUT / "city.json").read_text()); r = np.random.default_rng(77); W = np.array(next(q for q in d["paths"] if q["kind"] == "street")["points"], float); seg = np.linalg.norm(np.diff(W, axis=0), axis=1); at = np.r_[0, np.cumsum(seg)]; ways = [(np.array(q["points"], float), q["half"]) for q in d["paths"]]; found = []
    def away(P, c):  # distance from points to a closed or open line of points
        a, b = c[:-1], c[1:]; t = np.clip(((P[:, None] - a) * (b - a)).sum(2) / ((b - a) ** 2).sum(1), 0, 1); return np.linalg.norm(P[:, None] - a - t[..., None] * (b - a), axis=2).min(1)
    def within(P, c): e = np.roll(c, -1, 0) - c; q = P[:, None] - c; k = e[:, 0] * q[..., 1] - e[:, 1] * q[..., 0]; return (k > 0).all(1) | (k < 0).all(1)
    walls = [np.array(b, float) for b in d["blocks"]]; posts = np.array([q[:2] for q in d["posts"]], float)
    def free(x, z, yaw, long, wide):
        f = np.array([math.sin(yaw), math.cos(yaw)]); g = np.array([f[1], -f[0]]); P = np.array([[x, z] + f * a * long / 2 + g * b * wide / 2 for a in (-1, -.5, 0, .5, 1) for b in (-1, 0, 1)])
        if any((away(P, w) < h + .15).any() for w, h in ways) or (np.linalg.norm(posts - [x, z], axis=1) < 1.6 + long / 2).any() or (np.abs(P[:, 0]).min() < 66 and P[:, 1].min() < 109): return False
        return not any(within(P, c).any() or (away(P, np.r_[c, c[:1]]) < .12).any() for c in walls if np.linalg.norm(c.mean(0) - [x, z]) < 40) and all(math.hypot(x - q[0], z - q[1]) > (long + q[4]) / 2 for q in found)
    def spot(u, side, who, spread, room=None):
        i = min(np.searchsorted(at, u) - 1, len(seg) - 1); t = (W[i + 1] - W[i]) / seg[i]; n = np.array([t[1], -t[0]]); c = W[i] + t * (u - at[i]); long, wide = (4.3, 1.3) if who == "donkey" else (2.9, 1.1)
        for v in np.arange(4.8, 9, .3):
            x, z = c + n * side * v; yaw = math.atan2(*t) + (math.pi if r.random() < .5 else 0) + r.normal() * spread
            if (room is None or math.hypot(x - room[0], z - room[1]) < 6) and free(x, z, yaw, long, wide): found.append([round(float(x), 2), round(float(z), 2), round(float(yaw), 2), who, long]); return found[-1]
    side, u = 1, 34.
    while u < at[-1] - 12:  # a donkey every thirty cubits or so, and now and then a pen
        if spot(u, side, "donkey", .08): side = -side; u += r.uniform(22, 40)
        else: u += 1.5
    pens, u = 0, 48.
    while u < at[-1] - 16 and pens < 6:
        side = 1 if r.random() < .5 else -1; first = spot(u, side, "sheep", .5); n = 1
        if first:
            for w in r.permutation(np.arange(-5, 5.1, .7)): n += n < 6 and bool(spot(u + w, side, "goat" if r.random() < .4 else "sheep", .6, first))
        if n >= 4: pens += 1; u += r.uniform(38, 60)
        else: found[:] = found[:len(found) - n] if first else found; u += 2
    d["tethers"] = [q[:4] for q in found]; (OUT / "city.json").write_text(json.dumps(d, separators=(",", ":"))); print("[city] standing animals", len(found), {k: sum(q[3] == k for q in found) for k in ("donkey", "sheep", "goat")})


if __name__ == "__main__":
    if "build" in sys.argv: build(); tethers()
    elif "tethers" in sys.argv: tethers()
    if "plan" in sys.argv:
        from PIL import Image, ImageDraw
        d = json.loads((OUT / "city.json").read_text()); W = Image.new("RGB", (1500, 760), (226, 214, 190)); D = ImageDraw.Draw(W); f = lambda p: ((60 - p[0]) * 3.05, (p[1] - 50) * 3.3); [D.polygon([f(p) for p in b], fill=(176, 148, 108), outline=(70, 50, 30)) for b in d["blocks"]]; [D.line([f(p) for p in q["points"]], fill=(30, 70, 150), width=2) for q in d["paths"]]; W.save(sys.argv[sys.argv.index("plan") + 1])
