"""The ten wheeled bronze stands and their basins (1 Kings 7:27-39)."""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import core, sculpt_lib as S, build_reliefs as RL, build_sea as SEA

pi = math.pi; BIG = 4.2                                        # panels are carved this many times over size, then reduced
SPOTS = [(s * 36, z) for z in (10, 1, -8, -17, -26) for s in (-1, 1)]
TILE = {"lion": 1.26, "cherub": .72, "bull": 1.26}; TH = 1.18; POST = .26


# ---------------------------------------------------------------- lion, modelled in the round for its relief
def lion(vox=.013):
    F = S.Field((-.45, -1.35, -.03), (.45, 1.55, 1.75), vox)
    F.strap([(-.86, .77, .09, .12, .14), (-.72, .77, .155, .19, .23), (-.42, .755, .155, .175, .17), (-.05, .73, .165, .185, .19), (.32, .72, .195, .235, .27), (.60, .74, .175, .25, .28), (.80, .78, .12, .18, .20)], .02)
    F.strap([(.42, .84, .15, .20, .24), (.80, 1.0, .15, .20, .24)], .10); F.cone((0, -.75, .90), (0, .2, .905), .05, .045, k=.06)
    legs = ((1, [(.52, .74, .150), (.60, .50, .098), (.77, .27, .062), (.83, .09, .052)], [(-.66, .72, .175), (-.50, .50, .118), (-.70, .30, .062), (-.63, .09, .047)]), (-1, [(.50, .72, .145), (.46, .46, .092), (.34, .24, .058), (.30, .09, .050)], [(-.68, .72, .17), (-.72, .47, .108), (-1.0, .31, .058), (-1.02, .09, .045)]))
    for s, fore, hind in legs:
        for leg, x in ((fore, .125), (hind, .115)):
            F.chain([(s * x, y, z, r) for y, z, r in leg], k=.05); y = leg[-1][0]; F.ball((s * x, y + .055, .045), (.058, .098, .046), k=.03)
            for d in (-.036, -.012, .012, .036): F.ball((s * x + d, y + .125, .035), (.018, .035, .030), k=.008)
        F.ball((s * .155, .50, .78), (.055, .15, .20), (-14, 0, 0), k=.06); F.ball((s * .13, -.66, .72), (.07, .17, .20), (10, 0, 0), k=.05)
        F.chain([(s * .19, .28, .92, .010), (s * .21, .30, .74, .014), (s * .19, .38, .56, .010)], k=.05, mode="sub"); F.chain([(s * .185, -.45, .86, .010), (s * .20, -.42, .68, .014), (s * .17, -.36, .57, .010)], k=.05, mode="sub")
        for i in range(5): F.chain([(s * .172, -.02 - i * .075, .86, .004), (s * .190, .0 - i * .075, .72, .007), (s * .165, .05 - i * .075, .60, .004)], k=.025, mode="sub", n=8)
    F.chain([(0, -.84, .83, .040), (.02, -1.02, .70, .034), (.03, -1.17, .84, .032), (.02, -1.16, 1.05, .030), (0, -1.02, 1.13, .028)], k=.03)
    for dx, dz in ((0, 0), (.03, .03), (-.03, .03), (.02, -.03), (-.02, -.035)): F.chain([(0, -1.04, 1.13, .030), (dx, -.95, 1.16 + dz, .040), (dx * 1.5, -.85, 1.13 + dz * 2, .006)], k=.012)
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(core.TEX / "lion_head" / "lion_head.gltf")); new = set(bpy.data.objects) - before
    o = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices)); bpy.context.view_layer.update(); v, f = S.arrays(o.data); M = np.array(o.matrix_world); v = v @ M[:3, :3].T + M[:3, 3]
    for x in new: bpy.data.objects.remove(x)
    h = v[:, 2].max(); keep = v[:, 2] > h * .115; f = f[keep[f].all(1)]; k = .78 / h; w = np.stack([-v[:, 0], -v[:, 1], v[:, 2] - h * .62], 1); R = np.array(Matrix.Rotation(math.radians(-4), 3, "X")); w = w * k @ R.T + np.array([0, .93, 1.06]); F.scan(w.astype(S.F), f, k=.05, band=.10)
    rng = np.random.default_rng(3)                                                          # mane carried back over the shoulder in locks
    for s in (-1, 1):
        for i in range(34): a = rng.uniform(-.4, 1.0); y0, z0 = .82 - .18 * rng.random(), 1.02 + .28 * a; L = rng.uniform(.20, .32); F.chain([(s * .13, y0, z0, .026), (s * .185, y0 - L * .5, z0 - .08 - .06 * (1 - a), .030), (s * .175, y0 - L * .85, z0 - .20 - .05 * (1 - a), .020), (s * .165, y0 - L * .80, z0 - .27, .004)], k=.012, n=9)
    v, f = F.mesh(); return S.relax(v, f, 3), f


def press(c, v, f, x, y, height, face, level=.05, rise=.34, side=1, slim=1.0):
    """Flatten a figure in the round into low relief on a carving, seen from its side and turned to face left or right."""
    yy0 = y; t = BVHTree.FromPolygons(v.tolist(), f.tolist()); k = height / v[:, 2].max(); mid = (v[:, 1].min() + v[:, 1].max()) / 2; D = np.full(c.H.shape, np.nan); far = float(np.abs(v[:, 0]).max()) + 1; XX, YY = (c.X - x) / (k * slim) * face, (c.Y - y) / k
    for j, i in np.argwhere((YY > -.01) & (YY < v[:, 2].max() + .02) & (np.abs(XX) < np.ptp(v[:, 1]) / 2 + .05)):
        h = t.ray_cast((side * far, float(XX[j, i]) + mid, float(YY[j, i])), (-side, 0, 0))
        if h[0] is not None: D[j, i] = side * h[0][0]
    m = ~np.isnan(D); mf = m.astype(S.F); lo, hi = np.nanpercentile(D, 1), np.nanmax(D); Z = np.where(m, np.clip((D - lo) / (hi - lo), 0, 1), 0); g = max(4, int(.13 / c.res)); wide = S.blur(Z, g) / np.maximum(S.blur(mf, g), .05); fine = np.where(m, Z - wide, 0); edge = np.clip(S.blur(mf, 4) * 2 - 1, 0, 1)
    c.at = lambda y, z: (x + (y - mid) * k * slim * face, c.g0 * 0 + (z * k) + yy0)
    H = level + rise * (.30 * np.sqrt(edge) + .34 * Z ** .8 + 1.35 * fine); a = S.smoothstep(.25, .75, S.blur(mf, 1)); c.H = c.H * (1 - a) + np.maximum(H, level) * a; c.mask = np.maximum(c.mask, a)


def swags(c, y, n, drop=.50):
    """Wreaths of hanging work: leafy garlands looped between rosettes."""
    xs = np.linspace(-c.w / 2, c.w / 2, n + 1)
    for a, b in zip(xs[:-1], xs[1:]):
        P = S.catmull(np.array([(a, y), (a + (b - a) * .22, y - drop * .72), ((a + b) / 2, y - drop), (b - (b - a) * .22, y - drop * .72), (b, y)]), 30); c.stroke([(*p, .05 + .035 * math.sin(pi * i / 29)) for i, p in enumerate(P)][::3], .05, .035, n=30)
        for i in range(1, 29, 2):
            d = P[min(i + 1, 29)] - P[i - 1]; d /= np.linalg.norm(d); d = d if i < 15 else -d; q = np.array([-d[1], d[0]]); w = .055 + .03 * math.sin(pi * i / 29)
            for s in (-1, 0, 1): e = P[i] + d * (.16 + .05 * (s == 0)) + q * s * w * 2.5; c.stroke([(*(P[i] + q * s * w * .2), .022), (*((P[i] + e) / 2 + q * s * .02), .052), (*e, .006)], .065 + .030 * (s == 0), .075, lambda u, v, r: -.016 * np.exp(-(v / .22) ** 2), n=8)
    for x in xs[1:-1]: RL.flower(c, x, y + .01, .20, level=.10, petals=8, seed=int(abs(x) * 10) % 7)
    for x in (xs[0], xs[-1]): c.stroke([(x, y + .16, .05), (x, y - .1, .07), (x, y - .42, .02)], .08, .06)


def drawn(c, kind):
    """The engraver's lines: ribs, shoulder, haunch and mane or dewlap, as on Levantine bronzes and ivories."""
    at = c.at
    def line(pts, w=.030, d=.034): c.groove([at(*p) for p in pts], w, d)
    def lock(pts, r, lv, ri): c.stroke([(*at(y, z), q * r) for y, z, q in pts], lv, ri, lambda u, v, q: -.014 * np.cos(v * 7) * (np.abs(v) < .9), n=10)
    if kind == "lion":
        for i in range(6): y = .02 - i * .085; line([(y + .05, .84 - i * .004), (y + .015, .74), (y + .045, .65 + i * .008)], .022, .024)
        line([(.30, .92), (.24, .78), (.30, .62), (.42, .54)]); line([(-.34, .86), (-.33, .70), (-.40, .60), (-.47, .56)]); line([(-.60, .80), (-.52, .70), (-.56, .58)], .022, .020); line([(.56, .62), (.62, .52), (.70, .42)], .020, .022); line([(-.55, .50), (-.62, .40), (-.66, .32)], .020, .022)
        rng = np.random.default_rng(5)
        for row, (y0, n) in enumerate(((.40, 6), (.50, 7), (.60, 7), (.70, 6))):
            for i in range(n): z = 1.13 + .04 * row - i * (.115 - .004 * row) + (row % 2) * .05; j = rng.normal(0, .010); lock([(y0 + .12, z + .06 + j, .5), (y0 + .03, z + .01, 1), (y0 - .05, z - .06, .8), (y0 - .035, z - .125, .1)], .115, .255 + .012 * row, .060)
    else:
        q = 1 / 3.5
        for i in range(7): y = (.45 - i * .24) * q; line([(y + .03, 2.75 * q), (y, 2.35 * q), (y + .035, (1.98 + i * .02) * q)], .022, .020)
        line([(1.15 * q, 3.0 * q), (.72 * q, 2.6 * q), (.80 * q, 2.1 * q), (1.10 * q, 1.75 * q)], .032, .034); line([(-1.35 * q, 2.85 * q), (-1.18 * q, 2.4 * q), (-1.38 * q, 1.95 * q), (-1.62 * q, 1.7 * q)], .032, .034)
        for i in range(6): line([((1.75 + i * .06) * q, (3.0 - i * .16) * q), ((1.62 + i * .035) * q, (2.6 - i * .16) * q), ((1.68 + i * .02) * q, (2.2 - i * .10) * q)], .020, .024)


def panel(kind, animal=None):
    w, h = TILE[kind] * BIG, TH * BIG; res = .0085 if kind == "cherub" else .011; c = S.Carving(w, h, res, .05, {"lion": 3, "bull": 5, "cherub": 7}[kind]); g = 1.12
    for y0, y1 in ((0, .07), (h - .07, h)): RL.fillet(c, y0, y1, .16)
    RL.fillet(c, g - .05, g + .05, .15)
    for x in (-w / 2 + .035, w / 2 - .035): c.stroke([(x, 0, .06), (x, h, .06)], .10, .06, flat=.5)
    beads = int(w / .17)
    for i in range(beads): c.dot(-w / 2 + (i + .5) * w / beads, h - .17, .055, .08, .075)
    if kind == "cherub":
        t = RL.cherub(0, 9, 1, h - g - .30, w * 1.32, True, res); j = int(round((g + .04) / c.res)); n = min(t.ny, c.ny - j); o = (t.nx - c.nx) // 2 + 6; e = S.smoothstep(w / 2 - .06, w / 2 - .12, np.abs(c.X[:n])); a = np.clip(t.mask[:n, o:o + c.nx], 0, 1) * e; s = (slice(j, j + n), slice(None)); c.H[s] = c.H[s] * (1 - a) + (t.H[:n, o:o + c.nx] * 1.75 + .02) * a; c.mask[s] = np.maximum(c.mask[s], a); swags(c, g - .22, 2, .52)
    else: v, f = animal; press(c, v, f, -.02 if kind == "lion" else .04, g + .03, 3.15 if kind == "lion" else 3.42, 1 if kind == "lion" else -1, slim=.90 if kind == "lion" else 1); drawn(c, kind); swags(c, g - .22, 3, .52)
    return c.finish(undercut=.9, tool=1.6)


# ---------------------------------------------------------------- cast members
def solid(F, seed, cast=.6, it=3, wet=0.0, polish=None):
    v, f = F.mesh(); v = S.relax(v, f, it); n = S.normals(v, f); cf, cw = F.cavity(v, .03), F.cavity(v, .10); v = S.cast_skin(v, n, seed, cast); w = S.wear_from(v, n, cf, cw, None, wet, seed)
    if polish is not None: q = np.clip(polish(v, n), 0, 1); w[:, 0] = np.clip(w[:, 0] + q, 0, 1); w[:, 1] *= 1 - .6 * q
    return v, f, w


def wheel():
    """Chariot wheel one and a half cubits high, about the x axis: rim, eight spokes, nave with its rings."""
    F = S.Field((-.24, -.79, -.79), (.24, .79, .79), .0095); rad = lambda y, z: np.sqrt(y * y + z * z); A, B = (-.1, -.76, -.76), (.1, .76, .76); C, D = (-.2, -.2, -.2), (.2, .2, .2)
    ring = lambda x0, r, q: (lambda x, y, z: np.sqrt((x - x0) ** 2 + (rad(y, z) - r) ** 2) - q)
    F.fn(A, B, lambda x, y, z: np.maximum(np.abs(x) - .062, np.maximum(.632 - rad(y, z), rad(y, z) - .738))); F.fn(A, B, lambda x, y, z: np.sqrt(np.maximum(np.abs(x) - .036, 0) ** 2 + (rad(y, z) - .738) ** 2) - .012, .012)
    for x0 in (-.062, .062): F.fn(A, B, ring(x0, .652, .014), .010); F.fn(A, B, ring(x0, .698, .011), .010, "sub")
    for i in range(8):
        a = i / 8 * 2 * pi; s, c = math.sin(a), math.cos(a); F.chain([(0, s * r, c * r, w) for r, w in ((.10, .060), (.18, .046), (.36, .034), (.54, .038), (.645, .056))], k=.022)
        for r, w in ((.225, .052), (.575, .050)): F.ball((0, s * r, c * r), (w, w * (.32 + .68 * abs(c)), w * (.32 + .68 * abs(s))), k=.012)
    F.fn(C, D, lambda x, y, z: np.maximum(np.abs(x) - .118, rad(y, z) - .118), .03)
    for x0, r, q in ((-.10, .128, .016), (.10, .128, .016), (-.045, .135, .013), (.045, .135, .013)): F.fn(C, D, ring(x0, r, q), .010)
    tread = lambda v, n: S.smoothstep(.735, .748, np.hypot(v[:, 1], v[:, 2])) * .9 * (1 - S.smoothstep(.03, .06, np.abs(v[:, 0])) * .5)
    v, f, w = solid(F, 21, .45, 3, 0, tread); v[:, 1:] *= .75 / np.hypot(v[:, 1], v[:, 2]).max(); return v, f, w


def axle():
    """Axle with collars and linchpins, and the cast arms that hang it from the frame."""
    F = S.Field((-2.03, -.42, -.24), (2.03, .42, .86), .0125); F.cone((-1.93, 0, 0), (1.93, 0, 0), .068, .068, k=0); F.fn((-1.2, -.08, -.08), (1.2, .08, .08), lambda x, y, z: np.maximum(np.abs(x) - 1.16, np.maximum(np.abs(y), np.abs(z)) - .066), .02)
    for s in (-1, 1):
        for x, r in ((1.345, .096), (1.655, .098), (1.945, .088)): F.cone((s * (x - .012), 0, 0), (s * (x + .012), 0, 0), r, r, k=.012)
        F.cone((s * 1.90, 0, -.14), (s * 1.90, 0, .13), .021, .025, k=.008); F.ball((s * 1.90, 0, .150), (.036, .036, .026), k=.01)
        for x in (1.775, 1.21):                                                   # hanger outside and inside each wheel
            F.fn((s * x - .05, -.15, -.15), (s * x + .05, .15, .15), lambda X, Y, Z, c=s * x: np.maximum(np.abs(X - c) - .040, np.sqrt(Y * Y + Z * Z) - .128), .015); F.cone((s * x, -.17, .47), (s * x, .17, .47), .028, .028, k=.02)
            for t in (-1, 1): F.chain([(s * x, t * .02, .08, .052), (s * x, t * .10, .36, .042), (s * x, t * .27, .62, .046), (s * x, t * .36, .80, .058)], k=.03)
    v, f, w = solid(F, 23, .45); e = np.abs(v[:, 0]); v[:, 0] = np.where(e > 1.7, np.sign(v[:, 0]) * (1.7 + (e - 1.7) * .86), v[:, 0]); return v, f, w


def post():
    """Corner post with moulded rods and a clawed foot. The outer corner is the origin; the post lies at negative x and y."""
    F = S.Field((-.36, -.36, .56), (.05, .05, 3.05), .0125); out = lambda x, y, a, b: np.sqrt(np.maximum(np.maximum(a - x, x - b), 0) ** 2 + np.maximum(np.maximum(a - y, y - b), 0) ** 2)
    F.fn((-.27, -.27, .8), (0, 0, 3.0), lambda x, y, z: np.maximum(out(x, y, -.205, -.055) - .034, np.maximum(.80 - z, z - 2.99)))
    for x, y, r in ((-.045, -.045, .040), (-.128, -.030, .030), (-.030, -.128, .030), (-.212, -.045, .034), (-.045, -.212, .034)): F.cone((x, y, .92), (x, y, 2.92), r, r, k=.010)
    for z0 in (1.00, 1.58, 2.25, 2.92):
        for d, r in ((-.045, .024), (0, .034), (.045, .024)): F.fn((-.28, -.28, z0 - .1), (.03, .03, z0 + .1), lambda x, y, z, q=z0 + d, r=r: np.sqrt(out(x, y, -.222, -.036) ** 2 + (z - q) ** 2) - r, .008)
    F.chain([(-.13, -.13, .98, .120), (-.125, -.125, .82, .098), (-.105, -.105, .72, .100)], k=.05); F.ball((-.105, -.105, .672), (.105, .105, .062), k=.03)
    for a in (0, pi / 4, pi / 2): c, s = math.cos(a), math.sin(a); F.chain([(-.12 + c * r, -.12 + s * r, z, q) for r, z, q in ((.05, .74, .040), (.10, .68, .040), (.118, .638, .020))], k=.012, n=7)
    v, f, w = solid(F, 25, .45, 3, 0, lambda v, n: .45 * S.smoothstep(-.06, 0, v[:, 0]) * S.smoothstep(-.06, 0, v[:, 1])); v[:, :2] = np.minimum(v[:, :2], 0); v[:, 2] = np.clip(v[:, 2], .62, 3.0); return v, f, w


def rails():
    """Upper and lower ledges of one side and the two corded uprights between the panels."""
    L = 4 - 2 * POST + .06; parts = []
    def bar(prof, seed, seg=150):
        P, _ = S.profile(prof, 44); x = np.linspace(-L / 2, L / 2, seg); G = np.stack([np.repeat(x[None], len(P), 0), -np.repeat(P[:, :1], seg, 1), np.repeat(P[:, 1:], seg, 1)], -1); i = np.arange(len(P) * seg).reshape(len(P), seg); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); v = G.reshape(-1, 3); n = S.normals(v, f)
        if n[np.argmin(v[:, 1])][1] > 0: n, f = -n, f[:, ::-1]
        v = S.cast_skin(v, n, seed, .6); v[:, 1] = np.maximum(v[:, 1], -2); v[:, 2] = np.minimum(v[:, 2], 3); w = S.wear_from(v, n, np.zeros(len(v)), np.zeros(len(v)), None, 0, seed); w[:, 0] = np.clip(w[:, 0] + .5 * S.smoothstep(-1.965, -2.0, v[:, 1]), 0, 1); w[:, 1] = np.clip(w[:, 1] + .7 * (1 - S.smoothstep(-1.90, -1.96, v[:, 1])), 0, 1); return v, f, w
    top = [(1.80, 2.835), (1.905, 2.835, "c"), (1.925, 2.845), (1.93, 2.87, "c"), (1.955, 2.876), (1.985, 2.90), (1.988, 2.935), (1.965, 2.955, "c"), (2.0, 2.962, "c"), (2.0, 2.996, "c"), (1.98, 3.0), (1.80, 3.0)]; low = [(1.80, 1.665), (1.90, 1.665, "c"), (1.925, 1.655), (1.930, 1.632, "c"), (1.975, 1.622), (1.997, 1.580), (1.975, 1.538), (1.930, 1.528, "c"), (1.925, 1.508), (1.90, 1.498, "c"), (1.72, 1.498), (1.72, 1.56)]
    for s in (-1, 1):
        z = np.linspace(1.64, 2.86, 60); P = np.stack([z * 0 + s * (TILE["cherub"] / 2 + .06), z * 0 - 1.895, z], 1); N = np.tile([0., -1., 0.], (60, 1)); parts.append(S.rope(P, N, .042, 12, 2, .16, .16))
        for d in (-.052, .052): parts.append(S.rope(P + [d, .012, 0], N, .017, 8))
    a, b = S.join(parts), S.join([(v, np.concatenate([f, f[:1] * 0 - 1])[:-1], w) for v, f, w in (bar(top, 28), bar(low, 15))]); n = len(a[0]); return np.vstack([a[0], b[0]]), np.vstack([a[1], np.where(b[1] >= 0, b[1] + n, -1)]), np.vstack([a[2], b[2]])


def plate():
    """The plate behind the panels of one side."""
    n = 60; x, z = np.meshgrid(np.linspace(-1.76, 1.76, n), np.linspace(1.60, 2.90, 24)); q = np.stack([x, z], -1).reshape(-1, 2); G = np.stack([x, -1.845 + .004 * S.vnoise(q, .4, 8).reshape(x.shape), z], -1); v, f = S.sheet(G, .05); b = S.fbm(v, .3, 4, .6, 9); return v, f, np.stack([.1 + 0 * b, .55 + .2 * b, .3 * np.clip(b, 0, 1)], 1)


def deck():
    """Top plate, with a low roll where the band stands on it, and a floor closing the box below."""
    n = 150; x = np.linspace(-1.96, 1.96, n); X, Y = np.meshgrid(x, x); r = np.hypot(X, Y); Z = 2.990 + .012 * np.exp(-((r - 1.70) / .05) ** 2) + .003 * S.fbm(np.stack([X, Y], -1).reshape(-1, 2), .5, 3).reshape(X.shape); v = np.stack([X, Y, np.minimum(Z, 3.0)], -1).reshape(-1, 3); i = np.arange(n * n).reshape(n, n); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); b = S.fbm(v, .5, 4, .6, 4); q = r.ravel()
    w = np.stack([.1 + .2 * np.clip(b, 0, 1), .45 * np.exp(-((q - 1.66) / .06) ** 2) + .5 * S.smoothstep(1.55, 1.4, q) + .2 * np.clip(b, 0, 1), .75 * S.smoothstep(-.25, .3, b + .4 * S.fbm(v, .08, 3))], 1); g = v.copy(); g[:, 2] = 1.60; g[:, :2] *= .955; return np.vstack([v, g]).astype(S.F), np.vstack([f, f[:, ::-1] + len(v)]), np.vstack([w, w * [0, 1, .2] + [0, .5, 0]])


def band():
    """The round band half a cubit high, engraved all round with palm trees, lions and cherubim in turn."""
    n, r0, hb, big = 24, 1.62, .345, 6.72; tw, th = 2 * pi * r0 / n * big, hb * big; lionrel = S.Carving(tw, th, .02, .02, 62); press(lionrel, *ANIMAL["lion"], 0, .10, th * .86, 1, .02, .16); lionrel.finish(); tiles = [RL.palm(1, 60, th, tw, True, .02), lionrel, RL.palm(1, 63, th, tw, True, .02), RL.cherub(0, 61, 1, th, tw, True, .02)]
    H = np.concatenate([tiles[i % 4].H[:, :-1] for i in range(n)], 1) / big * .62; M = np.concatenate([tiles[i % 4].mask[:, :-1] for i in range(n)], 1); a = np.arange(H.shape[1]) / H.shape[1] * 2 * pi; A, Z = np.meshgrid(a, np.linspace(3.02, 3.02 + hb, H.shape[0])); v = S.polar(r0 - .034 + np.minimum(H, .034), A, Z); i = np.arange(H.size).reshape(H.shape); j = np.roll(i, -1, 1); f = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4); cav = S.blur(H, 3) - H
    a1 = (v, f, np.stack([np.clip(-cav * 160, 0, .7) + .2 * M, np.clip(cav * 220 + .35 * (1 - M), 0, .9), .3 * (1 - M)], -1).reshape(-1, 3))
    P, _ = S.profile([(1.50, 3.0), (r0 + .012, 3.0, "c"), (r0 + .014, 3.012), (r0 - .004, 3.022, "c"), (r0 - .034, 3.024), (r0 - .040, 3.36), (r0 - .034, 3.366, "c"), (r0 - .004, 3.370), (r0 + .006, 3.42), (r0 - .004, 3.485), (r0 - .02, 3.5, "c"), (1.52, 3.5), (1.50, 3.48, "c"), (1.50, 3.0)], 150); R, A, Z, f = S.lathe(P, 300); h = Z.ravel(); return S.join([a1, (S.polar(R, A, Z), f, np.stack([.5 * (h > 3.485), .5 * (R.ravel() < 1.51) + .2 * (h < 3.03), .3 * (h > 3.48)], 1))])


def wreath():
    """Garland of overlapping pointed leaves with berries, bound every eighth of the way with a cord."""
    parts, rng = [], np.random.default_rng(9); r0, z0, q = 1.635, 3.425, .036; a = np.linspace(0, 2 * pi, 360, endpoint=False); out = np.stack([np.cos(a), np.sin(a), a * 0], 1); parts.append(S.rope(out * r0 + [0, 0, z0], out, q, 10, closed=True)); u, v = np.meshgrid(np.linspace(0, 1, 9), np.linspace(-1, 1, 7), indexing="ij"); wd = np.interp(u, [0, .3, .6, .85, 1], [.25, .85, 1, .55, .04]); U, V = u.ravel(), v.ravel()
    for i in range(112):
        for s in range(3):
            t = (i + s / 3) / 112 * 2 * pi; e = (-1.05, 0, 1.05)[s] + rng.normal(0, .08); L = .115 * rng.uniform(.93, 1.08); lift = q + .004 + .022 * np.sin(u * pi * .75) + .006 * (1 - v ** 2) - .006 * np.exp(-(v / .2) ** 2); an = t + u * L / r0; el = e + v * .023 * wd / q * .85 + rng.normal(0, .04); rad = r0 + np.cos(el) * lift; vv, f = S.sheet(np.stack([rad * np.cos(an), rad * np.sin(an), z0 + np.sin(el) * lift * 1.05], -1), .006); w = np.stack([.55 * V ** 2 + .35 * U, .7 * np.exp(-(V / .2) ** 2) + .6 * (1 - U) ** 2, .35 * (1 - U)], 1); parts.append((vv, f, np.vstack([w, w])))
        if i % 2: e = rng.uniform(-1.3, 1.3); t += .02; d = r0 + math.cos(e) * (q + .018); P, _ = S.profile([(.0005, .014), (.010, .010), (.0145, 0), (.010, -.010), (.0005, -.014)], 7); R, A, Z, f = S.lathe(P, 9); parts.append((S.polar(R, A, Z) + np.array([d * math.cos(t), d * math.sin(t), z0 + math.sin(e) * (q + .018)], S.F), f, np.tile([.6, .1, .1], (R.size, 1))))
    b = np.linspace(0, 2 * pi, 20, endpoint=False)
    for i in range(8):
        for d in (-.012, .012): t = i / 8 * 2 * pi + d; o = np.array([math.cos(t), math.sin(t), 0]); N = np.outer(np.cos(b), o) + np.outer(np.sin(b), [0, 0, 1]); parts.append(S.rope(r0 * o + [0, 0, z0] + N * (q + .030), N, .011, 7, closed=True))
    return S.join(parts)


def mouth():
    """The opening a cubit and a half across, chased with a double guilloche."""
    P, _ = S.profile([(.62, 3.0), (.745, 3.0, "c"), (.75, 3.05), (.735, 3.08, "c"), (.722, 3.10), (.722, 3.86), (.735, 3.88, "c"), (.75, 3.92), (.748, 3.985), (.735, 4.0, "c"), (.63, 4.0), (.62, 3.98, "c"), (.62, 3.0)], 210); R, A, Z, f = S.lathe(P, 360); u = A * 12; g = np.zeros_like(R); on = (R > .70) * S.smoothstep(3.10, 3.14, Z) * S.smoothstep(3.86, 3.82, Z)
    for zc in (3.30, 3.66):
        for s in (0, pi): g = np.maximum(g, np.exp(-(np.abs(Z - zc - .10 * np.sin(u + s)) / .030) ** 4) * (.014 + .006 * (.5 + .5 * np.cos(u + s))))
        c = (np.mod(u / pi, 1) - .5) * pi / 12 * .722; g = np.maximum(g, .014 * np.exp(-((c ** 2 + (Z - zc) ** 2) / .026 ** 2) ** 2))
    h = (g * on).ravel() / .02; return S.polar(R + g * on, A, Z), f, np.stack([.6 * h + .4 * (Z.ravel() > 3.97), (.6 - .6 * h) * on.ravel() + .4 * (R.ravel() < .7), .25 * (1 - h) * on.ravel()], 1)


def support():
    """Corner bracket rising in an S from the plate to the underside of the basin, rolled at both ends. Lies in the x-z plane."""
    F = S.Field((1.10, -.17, 2.94), (2.80, .17, 4.62), .0115); F.chain([(2.38, 0, 3.01, .105), (2.44, 0, 3.22, .098), (2.34, 0, 3.50, .088), (2.06, 0, 3.70, .080), (1.82, 0, 3.92, .080), (1.66, 0, 4.20, .088), (1.60, 0, 4.36, .080)], k=.02); F.ball((2.38, 0, 3.02), (.17, .145, .055), k=.04)
    for s in (-1, 1): F.chain([(2.36, s * .070, 3.08, .030), (2.40, s * .078, 3.24, .032), (2.31, s * .076, 3.50, .030), (2.04, s * .068, 3.70, .028), (1.80, s * .066, 3.92, .028), (1.65, s * .070, 4.20, .030)], k=.012)
    sp = lambda cx, cz, a0, turn, r0, w: [(cx + math.cos(a0 + turn * t) * r0 * (1 - .82 * t), 0, cz + math.sin(a0 + turn * t) * r0 * (1 - .82 * t), w * (1 - .45 * t)) for t in np.linspace(0, 1, 13)]
    F.chain([(2.35, 0, 3.46, .06), *sp(2.22, 3.36, .9, 2 * pi * 1.05, .165, .052)], k=.015, n=60); F.chain([(1.82, 0, 3.92, .06), *sp(1.98, 4.03, 3.6, -2 * pi * 1.05, .165, .052)], k=.015, n=60)
    for x, z, a in ((2.40, 3.14, .1), (1.71, 4.08, .5)):
        for d in (-.045, 0, .045): F.ball((x + d * math.sin(a), 0, z + d * math.cos(a)), (.112, .120, .022), (0, math.degrees(a), 0), k=.008)
    v, f, w = solid(F, 27, .45, 3, .10); v[:, 2] = np.maximum(v[:, 2], 2.99); return v, f, w


def corner_palm():
    """A palm tree cast as an openwork plaque that stands on each corner plate."""
    k = .64 / 5.0; c = RL.palm(0, 71, 5.0, 3.0, True, .0165); v, f, w = c.mesh(); n = c.nx * c.ny; m = c.mask.ravel(); f = f[(f < n).all(1)]; f = f[(m[f] > .45).all(1)]; use = np.unique(f); idx = np.full(n, -1); idx[use] = np.arange(len(use)); f = idx[f]; a = v[use] * k; a[:, 2] = (a[:, 2] - .02 * k) * 1.5; b = a.copy(); b[:, 2] = -a[:, 2] * .55 - .012; a[:, 2] += .006; q = len(a)
    E = np.concatenate([f[:, [i, (i + 1) % 4]] for i in range(4)]); key = {tuple(e) for e in E.tolist()}; rim = np.array([e for e in key if (e[1], e[0]) not in key]); fs = np.vstack([f, f[:, ::-1] + q, np.stack([rim[:, 1], rim[:, 0], rim[:, 0] + q, rim[:, 1] + q], 1)]); wu = w[use]; return S.relax(np.vstack([a, b]), fs, 2), fs, np.vstack([wu, wu * .5 + [0, .3, .1]])


def basin():
    """Bowl four cubits across: turned lip, beaded edge, long shallow tongues round the foot."""
    outer = [(.02, 3.95), (.76, 3.95, "c"), (.80, 3.965), (.82, 4.01, "c"), (.96, 4.04), (1.24, 4.12), (1.47, 4.28), (1.66, 4.52), (1.775, 4.78), (1.825, 4.94, "c"), (1.85, 4.955), (1.862, 4.985), (1.85, 5.015), (1.838, 5.03, "c"), (1.875, 5.08), (1.945, 5.135), (1.992, 5.165), (2.0, 5.19), (1.985, 5.214), (1.955, 5.22)]; inner = [(1.955, 5.22), (1.90, 5.20), (1.825, 5.11), (1.785, 4.98), (1.715, 4.76), (1.60, 4.52), (1.40, 4.31), (1.15, 4.17), (.75, 4.06), (.02, 4.03)]
    P, _ = S.profile(outer, 300); Q, _ = S.profile(inner, 150); n0 = len(P); P = np.vstack([P, Q[1:]]); R, A, Z, f = S.lathe(P, 720); o = (np.arange(len(P)) < n0)[:, None]; t = np.mod(A * 40 / (2 * pi), 1) - .5; zone = o * S.smoothstep(4.03, 4.08, Z) * (R > .9); up = S.smoothstep(4.62, 4.30, Z + .22 * (np.abs(t) * 2) ** 2.4); bead = o * np.exp(-((Z - 4.985) / .026) ** 4) * (R > 1.83)
    d = zone * up * (.020 * np.sqrt(np.clip(1 - (t * 2.12) ** 2, 0, 1)) - .012 * np.exp(-((np.abs(t) - .5) / .05) ** 2)) + bead * .010 * np.sin(A * 180); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; Nn = np.stack([T[:, 1], -T[:, 0]], 1); dm, mk = S.cast_marks(A, Z, 1.75, 4.62, 4.93, (), 3, 6, 14)
    v = S.polar(R + Nn[:, :1] * d + dm * o, A, Z + Nn[:, 1:] * d); v = S.cast_skin(v, S.normals(v, f), 15, .8); v[:, 2] = np.minimum(v[:, 2], 5.22); k = np.where(v[:, 2] > 5.1, 2.0 / np.hypot(v[:, 0], v[:, 1]).max(), 1); v[:, 0] *= k; v[:, 1] *= k; h, a = Z.ravel(), A.ravel(); O = np.repeat(o, 720, 1).ravel(); b = S.fbm(v, .5, 4, .6, 6); fine = S.fbm(v, .07, 3, .6, 7); drip = S.smoothstep(.05, .5, S.fbm(np.stack([a * 1.9 / .09, h / .9 + .5 * S.vnoise(np.stack([a * 20, h * 0], 1), 1.0, 4)], 1), 1.0, 4, .5, 9)); zu = (zone * up).ravel(); g = np.exp(-((np.abs(t) - .5) / .06) ** 2).ravel() * zu; line = lambda z, q: np.exp(-((h - z) / q) ** 2)
    pol = np.where(O, .85 * S.smoothstep(5.13, 5.19, h) + .55 * bead.ravel() * (.5 + .5 * np.sin(a * 180)) + .30 * zu * (1 - g) + .15 * np.clip(b, 0, 1), .5 * S.smoothstep(5.12, 5.2, h)); rec = np.where(O, .75 * g + .55 * line(5.04, .015) + .45 * line(4.94, .012) + .4 * S.smoothstep(4.1, 3.98, h) + .4 * mk.ravel() + .25 * drip * (h < 4.94), .5 * S.smoothstep(4.5, 4.1, h) + .85 * line(4.89, .025)) + .08 * fine
    ver = np.where(O, .6 * drip * S.smoothstep(4.3, 4.9, h) * S.smoothstep(-.3, .2, b) + .3 * g, .7 * line(4.94, .05) * S.smoothstep(-.6, .3, b + fine) + .4 * S.smoothstep(4.88, 4.7, h)); return v, f, np.clip(np.stack([pol, rec, ver], 1), 0, 1)


def water():
    r = np.r_[.001, np.linspace(.04, 1.70, 44), 1.722, 1.738, 1.750]; R, A, Z, f = S.lathe(np.stack([r, r * 0], 1), 200); v = S.polar(R, A, Z); q = v[:, :2] @ np.array([[.8, .6], [-.6, .8]]); calm = S.smoothstep(1.7, 1.2, R.ravel()) * .7 + .3; v[:, 2] = 4.905 + calm * (.0024 * S.vnoise(q, .32, 3) + .0012 * S.vnoise(q, .13, 5)) + .012 * np.exp(-(1.752 - R.ravel()) / .016) * (R.ravel() > 1.68)
    return v, f if S.normals(v, f)[:, 2].mean() > 0 else f[:, ::-1], np.zeros((len(v), 3))


ANIMAL, CARVED = {}, {}
ALL = ["frame", "panel", "lion", "cherub", "bull", "wheel", "axle", "band", "palm", "wreath", "mouth", "support", "basin", "water"]
OPEN = ("water", "deck", "rails")                                # pieces already wound outwards
CAP = {"cherub": 140000, "lion": 120000, "bull": 120000, "deck": 9000, "water": 9000, "basin": 230000, "band": 160000, "wreath": 170000, "post": 60000, "axle": 60000, "wheel": 110000, "support": 60000}


def meshes(mk):
    ANIMAL["lion"] = lion(); v, f, _, _ = SEA.build_ox(dict(SEA.POSES[1], yaw=0, roll=0, pitch=-10, fore=(-.42, .34), hind=(.36, -.30)), 4, .024); ANIMAL["bull"] = (v / 3.5, f); M = {}
    for k in ("lion", "cherub", "bull"):
        c = panel(k, ANIMAL.get(k)); CARVED[k] = c; v, f, w = c.mesh(-.02); v = v / BIG; w[:, 2] = .30 * S.smoothstep(-.1, .5, S.fbm(v, .25, 4)) * (1 - w[:, 0]) + .35 * w[:, 1]; M[k] = mk(k, (v, f, w), "bronze")
    for k, fn in dict(wheel=wheel, axle=axle, post=post, plate=plate, rails=rails, deck=deck, band=band, wreath=wreath, mouth=mouth, support=support, palm=corner_palm, basin=basin, water=water).items():
        v, f, w = fn(); M[k] = mk(k, (v, f if k in OPEN else S.orient(v, np.asarray(f)), w), "water" if k == "water" else "bronzeDark" if k in ("axle", "deck") else "bronze")
    return M


def layout():
    """(piece, part, matrix) for one stand about its own centre, Blender axes."""
    T, R = Matrix.Translation, lambda a, x="Z": Matrix.Rotation(a, 4, x); L = [(k, "frame" if k == "deck" else k, Matrix()) for k in ("deck", "band", "wreath", "mouth", "basin", "water")]; up = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); x = (TILE["lion"] + TILE["cherub"]) / 2 + .12
    for q in range(4):
        r = R(q * pi / 2); L += [("rails", "frame", r), ("plate", "panel", r), ("post", "frame", r @ T((2, 2, 0))), ("support", "support", r @ R(pi / 4)), ("palm", "palm", r @ R(pi * .75) @ T((0, -2.62, 3.0)) @ R(-.08, "X") @ up)]
        for k, c in (("lion", -x), ("cherub", 0), ("bull", x)): L.append((k, k, r @ T((c, -1.862, 1.66)) @ up))
    for y in (-1.12, 1.12):
        L.append(("axle", "axle", T((0, y, .75))))
        for a in (-1.5, 1.5): L.append(("wheel", "wheel", T((a, y, .75))))
    return L


def assemble(M):
    objs = []
    for n, (x, z) in enumerate(SPOTS):
        B = Matrix.Translation(core.V(x, 0, z)); rng = np.random.default_rng(n)
        for k, part, m in layout(): objs.append(S.obj(f"stand{n + 1}.{k}", M[k], B @ (m @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "X") if k == "wheel" else m), "tmp.stands", part))
    return objs


def build(web=True):
    core.reset()
    def mk(k, p, mat): v, f, w = p; n = "stand." + k; me = S.decimated(S.to_mesh(n, v, f, mat, w), CAP.get(k, 90000), n); me.shade_smooth(); print(n, len(S.arrays(me)[1]), "tris", v.min(0).round(3), v.max(0).round(3), flush=True); return S.box_uv(me)
    M = meshes(mk); objs = assemble(M); one = [o for o in objs if o.name.startswith("stand1.")]; c = np.array(core.V(-36, 0, 10)); show = lambda t, q: print(t, *[(b - c).round(3) for b in core.bounds(q)], flush=True); part = lambda *p: [o for o in one if o["part"] in p]
    show("one stand", one); show("base", part("frame", "lion", "bull", "cherub")); show("wheels", part("wheel")); show("basin", part("basin")); show("wheel", part("wheel")[:1])
    core.save_asset("stands", objs, [("tmp.stands", p) for p in ALL], "Base 4 by 4 by 3, wheels 1.5, round band half a cubit, opening 1.5 across, basin 4 across, as 1 Kings 7:27-38. All ten share one set of castings (7:37).")
    if web: web_copy(M)
    return objs


def web_copy(M):
    T = {"lion": 120, "cherub": 110, "bull": 120, "wheel": 480, "axle": 300, "post": 190, "rails": 130, "plate": 2, "deck": 16, "band": 380, "wreath": 620, "mouth": 200, "support": 200, "palm": 230, "basin": 760, "water": 60}; L = {}; A = S.Atlas(1024)
    for k in ("lion", "bull", "cherub"): A.add(k, CARVED[k], 78)
    nor, col = S.jpeg(A.nor, 90), S.jpeg(A.col, 82)
    for k, me in M.items():
        mat = me.materials[0].name
        if k in CARVED:
            c = CARVED[k]; H = c.H; c.H = S.blur(H, 3); v, f, _ = c.mesh(); c.H = H; n = c.nx * c.ny; l = S.decimated(S.to_mesh("t", v[:n], f[(f < n).all(1)], mat), T[k], "web." + k); A.uv(l, k, c.w, c.h); x = np.empty(len(l.vertices) * 3, S.F); l.vertices.foreach_get("co", x); l.vertices.foreach_set("co", x / BIG); L[k] = S.web_mesh(l, mat, nor, col, flat=(0, 0, 1)); continue
        if k == "wreath": a = np.linspace(0, 2 * pi, 60, endpoint=False); o = np.stack([np.cos(a), np.sin(a), a * 0], 1); l = S.to_mesh("web.wreath", *S.rope(o * 1.635 + [0, 0, 3.425], o, .056, 5, closed=True)[:2], mat)
        else: l = S.decimated(me, T[k], "web." + k)
        l.shade_smooth(); nm = S.bake_normal(me, l, {"wreath": 1024, "band": 1024}.get(k, 512), .05, k + ".nor") if k in ("wheel", "band", "wreath", "basin", "post", "support", "rails", "palm") else None; L[k] = S.web_mesh(l, mat, nm)
    for o in list(bpy.context.scene.objects): bpy.data.objects.remove(o)
    S.save_glb("stands", assemble(L), 110000, 72)


def quick(out):
    core.reset(); raw = {}; meshes(lambda k, p, mat: raw.setdefault(k, p)); it = []
    for k, part, m in layout():
        if k == "water": continue
        v, f, w = S.moved(raw[k], m); it.append((v, np.where(f < 0, f[:, :1], f), w))
    S.quick(pathlib.Path(out) / "stand.png", it, [(28, 12, (0, 0, 2.6), 6.4), (0, 4, (0, -2, 2.2), 4.3), (20, 8, (0, -1.4, 3.7), 3.6)], size=(760, 760))


def shots(out, names, w=800, h=640, spp=32):
    core.reset(); col = core.load_asset("stands"); objs = list(col.all_objects)
    for o in objs: o.hide_render = not o.name.startswith(("stand1.", "stand3."))
    S.preview(objs); S.court_light(sun=(.80, 0, -.62)); c = core.V(-36, 0, 10); P = lambda x, y, z: Vector(c) + Vector((x, y, z))
    v = {"wide": (P(5.2, -9.5, 4.6), P(0, 0, 2.6), 42), "panel": (P(.9, -5.6, 2.9), P(0, -1.9, 2.2), 50), "wheel": (P(6.0, -3.2, 2.0), P(1.6, -1.0, 1.3), 48), "top": (P(3.0, -4.6, 6.8), P(0, 0, 4.2), 40)}
    for k in names: S.eye(*v[k]); core.render(pathlib.Path(out) / f"stand_{k}.png", w, h, spp)


if __name__ == "__main__":
    if "shot" in sys.argv:
        i = sys.argv.index("shot")
        shots(sys.argv[i + 1], sys.argv[i + 2].split(","))
    elif "quick" in sys.argv: quick(sys.argv[2])
    elif "noweb" in sys.argv: build(False)
    else: build()
