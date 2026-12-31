"""The high priest in the garments of Exodus 28 and 39, for the Tabernacle and for the Temple.

  python build_priest.py sim | build | web | shot [names]

One figure, placed once per structure. Layers from the skin out: linen tunic (28:39), blue robe with a bound collar and a hem
of pomegranates and bells (28:31-35), ephod and its band (28:6-14), breastpiece (28:15-30), turban and gold plate (28:36-39).
"""
import sys, math, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
import core, figure_lib as F

NAME = "priest"; SIM = F.CACHE / "priest_sim.npz"; MIX = 0.06; FRAMES = 160; TALL = 1.75
TUNIC = dict(cell=.0115, half=.33, hem=.43, height=1.47, bottom=.075, sleeve=.665, cuff=.115, neck=.085, drop=.03, depth=.20)
ROBE = dict(cell=.0105, half=.275, hem=.50, height=1.475, bottom=.300, sleeve=.275, cuff=.155, neck=.095, drop=.045, depth=.22)


def stance(rig):
    """Weight on the right leg, left knee eased, one arm a little more bent than the other, head turned slightly to his left."""
    K = {"pelvis": [("y", -2.5), ("z", 3)], "spine1": [("y", 1.5)], "spine2": [("y", 1), ("z", -2)], "chest": [("y", 1.2), ("x", 1)], "neck": [("x", 1), ("z", 3)], "neck2": [("z", 3)], "head": [("x", 2), ("z", 5), ("y", 1.2)],
         "thigh.R": [("y", -1.5), ("x", 1)], "thigh.L": [("y", 6.5), ("x", -9), ("z", 8)], "shin.L": [("x", 13)], "foot.L": [("x", -3), ("z", 6)], "foot.R": [("x", -1), ("z", -4)], "clav.R": [("y", 2)], "clav.L": [("y", -1)]}
    for sd, g0 in ((".L", 1.0), (".R", 1.25)):
        for n, g in (("index", (7, 14, 9)), ("middle", (10, 19, 12)), ("ring", (13, 22, 14)), ("pinky", (15, 25, 15)), ("thumb", (4, 7, 0))):
            for i, a in enumerate(g): K[f"{n}{i}{sd}"] = [("y", a * g0 * (1 if sd == ".L" else -1))]
    F.pose(rig, K)
    for sd, sx, x, y, z in ((".L", 1, .268, -.075, .870), (".R", -1, .262, -.165, .905)):
        F.reach(rig, sd, (sx * x, y, z), (sx * .55, .8, -.1)); h = np.array(rig.pose.bones["hand" + sd].head); F.aim(rig, "hand" + sd, h + [sx * .002, -.028, -.07]); F.palm(rig, sd, (sx, -.25, .1))


def simulate():
    core.reset(); F.moving_body(MIX, stance, 69, 14, 66)
    p1 = F.tunic(**TUNIC); g1 = F.garment("tunic", p1, cinch=[(1.04, .05, .62, 45, 85, .34)]); F.cloth(g1, FRAMES, quality=6, bend=.10, mass=.22); F.collider(g1, .004, 8)
    p2 = F.tunic(**ROBE); g2 = F.garment("robe", p2, cinch=[(1.04, .06, .68, 55, 95, .28)]); F.cloth(g2, FRAMES, quality=7, bend=.35, mass=.35, gap=.006)
    F.run(FRAMES, NAME, 10, "pinned" not in sys.argv); a, b = F.baked(g1), F.baked(g2)
    np.savez(SIM, tv=F.co(a.data), tf=F.quads(a.data), tuv=p1[3], rv=F.co(b.data), rf=F.quads(b.data), ruv=p2[3])


# ---------------------------------------------------------------- woven cloth of the ephod
YARN = {"linen": (.70, .64, .52), "blue": (.020, .048, .235), "purple": (.120, .016, .130), "scarlet": (.42, .020, .016), "gold": (.95, .62, .24)}
KEYS = list(YARN); TILE = .20   # metres; 400 threads each way


def brocade(px=5, n=400, seed=5):
    """Colour, normal and roughness/metal maps of a weft-faced tapestry with cut gold wire worked in (Exodus 39:3). Motifs follow
    Levantine and Phoenician borders: rosettes, lozenges and zigzags in registers. Every edge steps thread by thread, as weaving must."""
    from PIL import Image
    d = core.TEX / "figure_ephod"; d.mkdir(exist_ok=True)
    if (d / "nor.jpg").exists(): return d
    rng = np.random.default_rng(seed); j, i = np.meshgrid(np.arange(n), np.arange(n)); K = {k: a for a, k in enumerate(KEYS)}; M = np.full((n, n), K["blue"])
    def lines(y0, *bands):
        for h, c in bands: M[y0:y0 + h] = K[c]; y0 += h
        return y0
    # register of rosettes on blue
    y = lines(0, (5, "gold"), (3, "purple"), (3, "linen"), (3, "purple"), (5, "gold")); y0, h = y, 92; cx = (j % 80) - 39.5; cy = i - (y0 + h / 2) + .5; r = np.hypot(cx, cy); a = np.arctan2(cy, cx); pet = np.abs(((a / (2 * np.pi) * 8) % 1) - .5) * 2; reg = (i >= y0) & (i < y0 + h)
    edge = 32 * (1 - .28 * pet ** 2.2); M[reg & (r < edge)] = K["gold"]; M[reg & (r < edge - 3.2) & (pet < .80)] = K["linen"]; M[reg & (r < edge - 9) & (pet < .52)] = K["scarlet"]; M[reg & (r < 12)] = K["gold"]; M[reg & (r < 8.5)] = K["purple"]; M[reg & (r < 3.2)] = K["gold"]
    cx2 = ((j + 40) % 80) - 39.5
    for s in (-1, 1): q = np.abs(cx2) + np.abs(cy - s * 30) * 1.0; M[reg & (q < 11)] = K["gold"]; M[reg & (q < 7.5)] = K["scarlet"]; M[reg & (q < 3)] = K["linen"]
    q = np.abs(cx2) * 1.3 + np.abs(cy); M[reg & (q < 12)] = K["gold"]; M[reg & (q < 8)] = K["purple"]
    y = lines(y0 + h, (5, "gold"), (3, "scarlet"), (3, "linen"), (3, "scarlet"), (5, "gold"))
    # lozenge net on purple
    y0, h = y, 84; u = np.abs((j % 40) - 19.5); w = np.abs(((i - y0) % 42) - 20.5) * 40 / 42; q = u + w; q = np.where(q > 20, 40 - q, q); reg = (i >= y0) & (i < y0 + h); M[reg] = K["purple"]; M[reg & (np.abs(u + w - 20) < 1.9)] = K["gold"]; M[reg & (q < 10.5)] = K["blue"]; M[reg & (q < 7.5)] = K["linen"]; M[reg & (q < 4)] = K["scarlet"]
    y = lines(y0 + h, (5, "gold"), (3, "blue"), (3, "linen"), (3, "blue"), (5, "gold"))
    # zigzags
    y0, h = y, 76; z = np.abs(((j + .5) % 50) - 25); q = ((i - y0) + z) % 38; reg = (i >= y0) & (i < y0 + h); M[reg] = K["scarlet"]
    for a0, a1, c in ((0, 3, "gold"), (3, 11, "blue"), (11, 14, "gold"), (14, 21, "linen"), (21, 24, "gold"), (24, 31, "purple")): M[reg & (q >= a0) & (q < a1)] = K[c]
    y = lines(y0 + h, (5, "gold"), (3, "purple"), (3, "linen"), (3, "purple"), (5, "gold")); y0, h = y, n - y; reg = i >= y0; M[reg] = K["blue"]; cx = (j % 25) - 12; r = np.hypot(cx, i - (y0 + h / 2)); M[reg & (r < min(9, h * .3))] = K["gold"]; M[reg & (r < 4)] = K["scarlet"]
    # threads: weft-faced, each pick a fat strand over two warps, offset every other row
    N = n * px; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); row = (yy // px).astype(int); col = (xx // px).astype(int); m = M[row, col]; gold = m == K["gold"]
    wob = np.repeat(rng.normal(0, .10, (n, 1)), N, 1).repeat(px, 0); v = (yy / px) % 1 - .5; ph = ((xx / px + (row % 2) * 1.0) / 2) % 1; over = np.abs(np.sin(np.pi * ph)) ** .5; H = np.sqrt(np.clip(1 - (v * 1.9) ** 2, 0, 1)) * (.55 + .45 * over) * (1 + wob); H = np.where(gold, H * 1.18, H)
    ply = np.sin(2 * np.pi * (xx / px * .8 + v * 1.4 + np.repeat(rng.random((n, 1)), N, 1).repeat(px, 0))); H += np.where(gold, .06, .10) * ply * (H > .3); H += np.kron(rng.normal(0, .05, (n, n)), np.ones((px, px)))
    lin = np.array([YARN[k] for k in KEYS])[m]; sh = np.where(gold, .80, .55) + np.where(gold, .25, .50) * np.clip(H, 0, 1.2); tone = np.kron(rng.normal(1, .07, (n, n)), np.ones((px, px))) * np.repeat(rng.normal(1, .06, (n, 1)), N, 1).repeat(px, 0); C = np.clip(lin * (sh * tone)[..., None], 0, 1); C = np.where(C <= .0031308, C * 12.92, 1.055 * C ** (1 / 2.4) - .055)
    Hs = H * .00020; sc = TILE / N; gx = (np.roll(Hs, -1, 1) - np.roll(Hs, 1, 1)) / (2 * sc); gy = (np.roll(Hs, -1, 0) - np.roll(Hs, 1, 0)) / (2 * sc); nr = np.stack([-gx, gy, np.ones_like(gx)], -1); nr /= np.linalg.norm(nr, axis=-1, keepdims=True)
    orm = np.stack([np.ones_like(H), np.where(gold, .34, .86), gold.astype(np.float32)], -1); sv = lambda a, f: Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(d / f, quality=92)
    sv(C, "col.jpg"); sv(nr * .5 + .5, "nor.jpg"); sv(orm, "orm.jpg"); return d


# ---------------------------------------------------------------- head: face, turban, plate, beard
def priest_face(v, eyes):
    """Fifty years on the scanned face, and away from the scanned man: longer high-bridged nose, deeper sockets, hollowed cheeks, lines."""
    v = v.copy(); dz = v[:, 2].max() - 1.6819
    def push(c, r, d, both=True):
        for sx in ((1, -1) if both and abs(c[0]) > 1e-6 else (1,)): v[:] += F.near(v, np.array(c) * [sx, 1, 1] + [0, 0, dz], r)[:, None] * np.array(d) * [sx, 1, 1]
    def crease(P, w, d):
        """A soft furrow along a polyline in (x, z) on the front of the face, with the skin lifted beside it."""
        P = np.array(P, float); P = F.smooth_path(F.resample(P, 40), 4)
        for sx in (1, -1):
            q = np.stack([v[:, 0] * sx, v[:, 2] - dz], 1); m = (v[:, 1] < -.045) & (np.abs(q - P.mean(0)).max(1) < .08); D = np.linalg.norm(q[m][:, None] - P[None], axis=2); k = D.argmin(1); t = k / 39; e = np.sin(np.pi * np.clip(t, .02, .98)) ** .6; r = D.min(1)
            n = F.unit(v[m] - np.array([0, -.03, 1.56 + dz])); v[m] += n * (e * d * (-np.exp(-(r / w) ** 2) + .45 * np.exp(-((r - 2.1 * w) / (1.3 * w)) ** 2)))[:, None]
    push((0, -.160, 1.560), (.010, .03, .016), (0, -.0045, 0)); push((0, -.172, 1.537), (.012, .02, .010), (0, -.0030, -.0040)); push((0, -.165, 1.527), (.014, .02, .006), (0, 0, -.0030))      # nose
    push((.016, -.145, 1.533), (.007, .02, .008), (-.0012, 0, -.001)); push((.032, -.138, 1.598), (.022, .02, .007), (0, -.0030, -.0022)); push((.030, -.130, 1.586), (.016, .02, .006), (0, .0012, 0))      # nostrils, brow, socket
    push((.050, -.105, 1.520), (.018, .03, .018), (-.0035, .0015, 0)); push((.056, -.105, 1.560), (.012, .02, .010), (.0022, -.0010, .0012)); push((.034, -.128, 1.560), (.013, .02, .0045), (0, -.0016, -.0006))    # cheek hollow, cheekbone, bag under the eye
    crease([(.018, 1.541), (.027, 1.527), (.033, 1.513), (.0355, 1.500)], .0030, .0011); crease([(.021, 1.566), (.030, 1.5605), (.041, 1.5625)], .0016, .0006)
    for P, d in (([(.053, 1.576), (.060, 1.579), (.066, 1.583)], .00035), ([(.053, 1.572), (.061, 1.571), (.067, 1.571)], .0004), ([(.052, 1.568), (.059, 1.564), (.064, 1.560)], .0003)): crease(P, .0013, d)
    crease([(.0068, 1.590), (.0075, 1.597), (.0062, 1.605)], .0021, .0006)
    for z, a in ((1.619, .00045), (1.630, .0005), (1.642, .0004)): crease([(.0, z + .001), (.020, z + .002), (.045, z - .002)], .0024, a)
    # nobody's face matches side to side
    v[:, 0] += .0011 * F.near(v, (0, -.17, 1.54 + dz), (.03, .05, .03)); push((.036, -.125, 1.600 + 0), (.02, .02, .008), (0, 0, .0008), False); return F.lids(v, eyes, 13, 5)


def turban(sk, Rm, org, rng, low=False):
    """Fine linen wound round and round: soft rolls laid at changing slants, gathered into folds along their length, closed at the crown."""
    C = np.array([0, -.040, 1.600]); out = []; place = lambda p: p @ Rm.T + org; n = 60 if low else 280
    rows = [(.024, .0165, .000, .10, .3), (.030, .0165, .004, -.13, 2.6), (.044, .0170, .006, .14, -.4), (.047, .0165, .010, -.12, 3.6), (.060, .0170, .008, .13, .5), (.066, .0170, .012, -.11, 2.7), (.080, .0170, .004, .12, .1), (.085, .0165, .006, -.13, 3.3), (.098, .0165, -.006, .11, .8), (.103, .0160, -.006, -.10, 2.2), (.114, .0155, -.020, .10, .4), (.120, .0150, -.024, -.09, 3.0), (.130, .0140, -.038, .08, .9)]
    for k, (h, r, grow, tilt, psi) in enumerate(rows):
        a = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 6.28); base = np.sqrt(np.clip(1 - np.clip(h - .045, 0, None) ** 2 / .125 ** 2, .12, 1)); ax = (.0835 + grow) * base; ay = (.1035 + grow) * base; wob = .0016 * np.sin(2 * a + rng.uniform(0, 6)) + .0010 * np.sin(5 * a + rng.uniform(0, 6))
        P = np.stack([(ax + wob) * np.sin(a), -(ay + wob) * np.cos(a) + .006, h + tilt * ax * np.cos(a - psi) * .55 + .0015 * np.sin(3 * a + rng.uniform(0, 6))], 1) + C; m = 12 if low else 72; th = np.linspace(0, 2 * np.pi, m, endpoint=False)
        T = F.unit(np.roll(P, -2, 0) - np.roll(P, 2, 0)); outw = F.unit((P - C) * [1, 1, .25]); outw = F.unit(outw - T * (outw * T).sum(1)[:, None]); up = np.cross(outw, T); up *= np.sign(up[:, 2:].mean())
        # folds: ridges that run along the roll, drift round it and die out
        R = np.full((n, m), r)
        for f_ in range(0 if low else 22):
            c0 = rng.uniform(0, 2 * np.pi); dr = rng.normal(0, .5); w = rng.choice([.05, .08, .13, .2]) * rng.uniform(.8, 1.2); amp = min(.9 * w, .16) * rng.uniform(.5, 1.1) * r; life = np.clip(np.sin(a * rng.choice([1, 2]) + rng.uniform(0, 6)) * 1.4 + .3, 0, 1); d = (th[None] - c0 - dr * np.sin(a + f_)[:, None] + np.pi) % (2 * np.pi) - np.pi; R += -amp * life[:, None] * (np.exp(-(d / w) ** 2) - .55 * np.exp(-((d - 1.7 * w) / (1.1 * w)) ** 2))
        R *= 1 + .05 * np.sin(a * 2 + k)[:, None]; V = P[:, None] + R[..., None] * (1.18 * np.cos(th)[None, :, None] * up[:, None] + .72 * np.sin(th)[None, :, None] * outw[:, None])
        i = np.arange(n)[:, None] * m; ii = np.roll(np.arange(n), -1)[:, None] * m; j = np.arange(m)[None]; jj = (j + 1) % m; f = np.stack([i + j, i + jj, ii + jj, ii + j], -1).reshape(-1, 4); uv = np.stack(np.broadcast_arrays((a - a[0])[:, None] * .1, th[None] * r), -1).reshape(-1, 2); q = V.reshape(-1, 3); c = np.cross(q[f[0, 1]] - q[f[0, 0]], q[f[0, 2]] - q[f[0, 0]]); f = f if c @ (q[f[0, 0]] - P[0]) > 0 else f[:, ::-1]
        out.append((place(q), f, uv))
    # crown: the last breadth drawn over the top in shallow radiating folds
    nr, na = (8, 32) if low else (60, 300); rr = np.linspace(0, 1, nr); a = np.linspace(0, 2 * np.pi, na + 1); G = np.zeros((nr, na + 1, 3)); fold = sum(w * np.sin(k * a + rng.uniform(0, 6)) for k, w in ((5, .5), (9, .6), (14, .5), (23, .3)))
    for i, q in enumerate(rr): G[i] = np.stack([.070 * q * np.sin(a), -.088 * q * np.cos(a) + .006 - .004 * (1 - q), .1465 * (1 - .20 * q ** 2.6) + .0016 * fold * np.sin(np.pi * q) ** .8], 1) + C
    f = F.grid_faces(nr, na + 1); q = G.reshape(-1, 3); c = np.cross(q[f[-5, 1]] - q[f[-5, 0]], q[f[-5, 2]] - q[f[-5, 0]]); out.append((place(q), f if c[2] > 0 else f[:, ::-1], np.stack([np.repeat(rr * .08, na + 1), np.tile(a * .08, nr)], 1))); return out

def region(v, dz):
    """Beard density and length over the face, from rest positions of the skin (1.68 m tall scan frame)."""
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2] - dz; S = F.smoothstep
    top = np.interp(x, [0, .022, .034, .046, .060, .068, .074, .080], [1.462, 1.470, 1.494, 1.506, 1.520, 1.536, 1.556, 1.575])   # line where the beard starts on the cheek
    chin = S(top + .004, top - .008, z) * S(1.408, 1.428, z - .35 * np.clip(x - .035, 0, 1)) * S(-.026, -.034, y) * S(1.395, 1.425, z - np.clip((y + .03) * .55, 0, .06))
    lip = S(.036, .029, x) * S(1.514, 1.510, z - .10 * np.maximum(x - .010, 0) * -1) * S(1.4905, 1.4935, z + .22 * x * 0) * (y < -.10) * (.35 + .65 * S(.0015, .006, x))
    mouth = (x < .030) & (z > 1.472) & (z < 1.4935) & (y < -.10); soul = S(.007, .004, x) * S(1.4745, 1.4705, z) * S(1.462, 1.466, z)
    side = S(.0745, .0715, x) * S(1.585, 1.565, z) * (y > -.062) * S(-.030, -.040, y) * S(1.53, 1.54, z); chin = np.maximum(chin, side) * ~mouth
    L = np.interp(z, [1.40, 1.425, 1.45, 1.48, 1.52, 1.56, 1.59], [.034, .066, .062, .036, .019, .012, .007]) * np.interp(x, [0, .02, .045, .075], [1.12, 1.0, .66, .50]); return chin, lip, np.maximum(soul, 0), L


def strands(v, f, W, Rm, org, rng, count=26000, clumps=900, pts=12):
    """Beard and moustache as curves: roots scattered over the skin by density, tufts that share a lean and a curl, and stray hairs.
    v is the rest head, W its posed copy. Returns (n, pts, 3) positions, radii and a grey value per hair."""
    dz = v[:, 2].max() - 1.6819; chin, lip, soul, Len = region(v, dz); d = np.clip(np.maximum(np.maximum(chin, lip), soul), 0, 1); a, b, c = (W[f[:, k]] for k in range(3)); e = W[f[:, 3]]; area = np.linalg.norm(np.cross(c - a, e - b), axis=1) / 2; p = area * d[f].mean(1); N = F.vnormals(W, f)
    def scatter(n): i = rng.choice(len(f), n, p=p / p.sum()); s, t = rng.random((2, n, 1)); w = np.stack([(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t], 1); g = lambda q: (q[f[i]] * (w if q.ndim > 1 else w[..., 0])).sum(1); return g(W), F.unit(g(N)), g(v), g(Len), g(lip) > g(chin)
    gp, gn, gr, gl, gm = scatter(clumps); hp, hn, hr, hl, hm = scatter(count)
    face = F.Skin((W, f)); back = Rm.T
    def grow(P, Nn, R, L, moust, clump):
        x = R[:, 0]; z = R[:, 2] - dz; s = np.sign(x); lean = np.stack([s * np.interp(np.abs(x), [0, .03, .07], [.10, .30, .16]), np.interp(z, [1.42, 1.47, 1.55], [-.30, -.42, .02]), -np.ones(len(x))], 1); lean[moust] = np.stack([s[moust] * 1.05, np.full(moust.sum(), -.42), -np.interp(np.abs(x[moust]), [0, .012, .03], [.75, .72, 1.1])], 1)
        L = np.where(moust, np.interp(np.abs(x), [0, .03], [.018, .034]), L); lean = F.unit(lean + rng.normal(0, .10 if clump else .16, lean.shape)); d0 = F.unit(Nn @ Rm * .75 + lean); out = np.zeros((len(P), pts, 3)); out[:, 0] = P - Nn * .0006; st = (L / (pts - 1))[:, None]; dirn = d0
        for k in range(1, pts):
            t = k / (pts - 1); g = F.unit(lean + np.array([0, .10 * t, -.35 * t])); dirn = F.unit(dirn * .55 + g * .45); step = dirn @ Rm.T; q = out[:, k - 1] + step * st
            if k < 6 or k % 2 == 0:
                for i in range(len(q)):
                    q2, n2, hit = face.push(q[i], .0012 + .0035 * min(k, 6) / 6)
                    if hit: q[i] = q2
            out[:, k] = q
        return out, L
    G, GL = grow(gp, gn, gr, gl, gm, True); tree = F.cKDTree(gp); H, HL = grow(hp, hn, hr, hl * rng.uniform(.62, 1.12, count), hm, False); near = tree.query(hp, k=3)[1]; pick = near[np.arange(count), rng.choice(3, count, p=[.72, .2, .08])]
    t = np.linspace(0, 1, pts)[None, :, None]; stray = rng.random(count) < .07; off = (hp - gp[pick])[:, None]; tuft = G[pick] + off * (1 - .62 * t ** .8); k = np.where(stray, .25, .78)[:, None, None] * F.smoothstep(0, .35, t); same = (hm == gm[pick])[:, None, None]; X = H * (1 - k * same) + tuft * k * same
    # curl: a loose helix shared by the tuft, a finer kink per hair
    ph = rng.uniform(0, 6.28, clumps)[pick][:, None] + rng.normal(0, .35, count)[:, None]; w = rng.uniform(1.4, 2.6, clumps)[pick][:, None]; amp = (.0030 * rng.uniform(.5, 1.4, clumps)[pick] * np.clip(HL / .05, .25, 1.2))[:, None] * F.smoothstep(.12, .7, t[..., 0]); tt = t[..., 0] * 6.28 * w; ex = np.cross(gn[pick], [0, 0, 1.0]); ex = F.unit(ex); ey = F.unit(gn[pick])
    X = X + (amp * np.cos(tt + ph))[..., None] * ex[:, None] + (amp * .8 * np.sin(tt + ph))[..., None] * ey[:, None]; kink = rng.normal(0, 1, (count, pts, 3)); kink = (kink[:, :-1] + kink[:, 1:]) * .5; X[:, 1:] += kink * .00055 * t[:, 1:]
    white = rng.random(count) < np.interp(np.abs(hr[:, 0]) - .6 * (hr[:, 2] - dz - 1.46), [0, .015, .05, .09], [.52, .42, .22, .34]); shade = np.where(white, rng.uniform(.62, 1, count), rng.uniform(0, .22, count)); return X, rng.uniform(.000030, .000050, count) * 1.05, shade


def brows(v, f, Rm, org, eyes, rng, count=520, pts=7):
    """Eyebrows and lashes in rest space, returned posed. Brow hairs rise at the nose, lie flat over the arch and turn down at the temple."""
    dz = v[:, 2].max() - 1.6819; sk = F.Skin((v, f)); X, R, G = [], [], []; path = np.array([(.0125, 1.5775), (.022, 1.5855), (.034, 1.5895), (.046, 1.5865), (.0555, 1.5800)]); path = F.smooth_path(F.resample(path, 60), 3); t = np.linspace(0, 1, pts)
    for sx in (1, -1):
        for _ in range(count):
            u = rng.beta(1.25, 1.5); k = min(int(u * 59), 58); p = path[k]; tan = F.unit(path[k + 1] - path[k]); o = rng.normal(0, .42); o = np.clip(o, -1, 1); wid = np.interp(u, [0, .15, .5, .85, 1], [.0030, .0046, .0046, .0028, .0012]); q = p + np.array([-tan[1], tan[0]]) * o * wid; h = sk.cast((sx * q[0], -.4, q[1] + dz), (0, 1, 0))
            if h is None: continue
            ang = np.interp(u, [0, .12, .35, .7, 1], [1.25, .75, .28, .02, -.12]) - .42 * o + rng.normal(0, .17); d2 = np.array([tan[0] * np.cos(ang) - tan[1] * np.sin(ang), tan[0] * np.sin(ang) + tan[1] * np.cos(ang)]); d = np.array([sx * d2[0], 0, d2[1]]); n = h[1]; d = F.unit(d - n * (d @ n)); L = rng.uniform(.0065, .0115) * np.interp(u, [0, .5, 1], [.85, 1, .7])
            X.append(h[0] - n * .0004 + d * (L * t)[:, None] + n * (.0019 * np.sin(np.pi * t * .62) * rng.uniform(.6, 1.3))[:, None] + np.array([0, 0, -1]) * (.0012 * t ** 2)[:, None]); R.append(rng.uniform(.000032, .000048)); G.append(rng.uniform(.6, 1) if rng.random() < .22 else rng.uniform(0, .15))
        e = eyes["L" if sx > 0 else "R"]; d = v - e; r = np.linalg.norm(d, axis=1); lid = (r > .0139) & (r < .0162) & (d[:, 1] < -.004)
        for up, cnt, Ln in ((1, 120, .0074), (-1, 42, .0040)):
            for _ in range(cnt):
                x = rng.uniform(-.0118, .0128); m = lid & (np.abs(d[:, 0] * sx - x) < .0007) & ((d[:, 2] > -.0005) if up > 0 else (d[:, 2] < -.0005)); 
                if not m.any(): continue
                i = np.nonzero(m)[0]; i = i[np.argmin(d[i, 2] * up)]; q = v[i]; L = Ln * rng.uniform(.65, 1.05) * np.interp(x, [-.012, 0, .012], [.6, .95, 1.05]); o = F.unit(np.array([sx * (x * 28 + rng.normal(0, .10)), -1, up * (-.10 if up > 0 else .25)]))
                X.append(q + o * (L * t)[:, None] + np.array([0, 0, up * .62 * L]) * (t ** 2)[:, None]); R.append(.000032); G.append(rng.uniform(0, .10))
    return np.array(X) @ Rm.T + org, np.array(R), np.array(G)


def nape(v, f, W, Rm, org, rng, count=5200, pts=7):
    """Short hair that shows between the turban and the collar and before the ears."""
    dz = v[:, 2].max() - 1.6819; S = F.smoothstep; x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2] - dz; d = S(1.500, 1.525, z - np.clip(y - .02, 0, 1) * -.25) * S(-.012, .004, y) * S(1.665, 1.655, z); d = np.maximum(d, S(.0785, .076, x) * S(-.052, -.044, y) * S(1.545, 1.56, z) * (y < -.018)); ear = np.zeros(len(v)); d = d * (x < .0785 + .02 * (y > .012))
    c = [W[f[:, k]] for k in range(4)]; ar = np.linalg.norm(np.cross(c[2] - c[0], c[3] - c[1]), axis=1) / 2; p = ar * d[f].mean(1); i = rng.choice(len(f), count, p=p / p.sum()); s, t = rng.random((2, count, 1)); w = np.stack([(1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t], 1); P = (W[f[i]] * w).sum(1); N = F.unit((F.vnormals(W, f)[f[i]] * w).sum(1))
    dn = np.array([0, .15, -1.0]) @ Rm.T; D = F.unit(N * .35 + dn + rng.normal(0, .14, (count, 3))); D = F.unit(D - N * np.clip((D * N).sum(1) + .02, -9, 0)[:, None]); L = rng.uniform(.010, .020, count)[:, None, None]; u = np.linspace(0, 1, pts)[None, :, None]; X = P[:, None] - N[:, None] * .0005 + N[:, None] * (.0035 * np.sin(np.pi * u * .55)) + D[:, None] * L * u + rng.normal(0, .0004, (count, pts, 3)) * u
    return X, rng.uniform(.000030, .000046, count), np.where(rng.random(count) < .38, rng.uniform(.6, 1, count), rng.uniform(0, .2, count))

# ---------------------------------------------------------------- garments and jewellery
STONES = [  # Exodus 28:17-20, row by row; the names are uncertain, so colours follow the commonest identifications
    ("carnelian", (.34, .035, .012), .55), ("peridot", (.20, .28, .025), .7), ("beryl", (.045, .26, .13), .7), ("turquoise", (.045, .34, .33), .0), ("lapis", (.020, .045, .24), .0), ("jasper", (.13, .16, .085), .0),
    ("amber", (.50, .17, .018), .7), ("agate", (.36, .24, .16), .15), ("amethyst", (.15, .055, .27), .75), ("chrysolite", (.46, .34, .07), .7), ("onyx", (.030, .016, .012), .0), ("greenjasper", (.05, .12, .055), .0)]
GROW = TALL / 1.6819; SPAN = .5 * core.CUBIT / GROW    # half a cubit, in the figure's own metres before it is brought to 1.75 m


def posed_body(level=3):
    o, rig, J, eyes, W, names = F.body(MIX, level); f = F.quads(o.data); uv = F.head_uv(MIX) if level == 3 else None; v = priest_face(F.co(o.data), eyes); stance(rig); M = F.bone_mats(rig); q = F.deform(v, W, M); up = np.array([0, 0, -q[:, 2].min()]); h = names.index("head")
    return dict(rest=v, v=q + up, f=f, W=W, names=names, Rm=M[h][:3, :3], org=M[h][:3, 3] + up, eyes=eyes, J={b.name: np.array(b.head) + up for b in rig.pose.bones}, huv=uv)


def loops(v, f):
    """Closed rim paths of an open sheet, longest first, as index lists."""
    nx = {a: b for a, b in F.boundary(f)}; out = []
    while nx:
        a = next(iter(nx)); L = [a]
        while L[-1] in nx: L.append(nx.pop(L[-1]))
        out.append(L[:-1] if L[-1] == L[0] else L)
    return sorted(out, key=len, reverse=True)


def cyc(P, n):
    """Resample a closed path evenly."""
    return F.resample(np.concatenate([P, P[:1]]), n + 1)[:-1]


def rope(P, r, strands=3, pitch=6., n=8, step=.45, closed=False):
    """Real twisted cord: each strand is its own wire winding round the path."""
    L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); m = max(8, int(L / (r * step))); P = F.smooth_path(F.resample(P, m), 2); T = F.unit(np.gradient(P, axis=0)); N = np.zeros_like(P); N[0] = F.unit(np.cross(T[0], [.3, .2, 1])); d = np.linspace(0, L, m); out = []
    for i in range(1, m): x = N[i - 1] - T[i] * (N[i - 1] @ T[i]); N[i] = F.unit(x)
    B = np.cross(T, N); turns = round(L / (pitch * r)) if closed else L / (pitch * r)
    for k in range(strands): a = 2 * np.pi * (turns * d / L + k / strands); out.append(F.tube(P + r * .5 * (np.cos(a)[:, None] * N + np.sin(a)[:, None] * B), r * .56, n, not closed))
    return out


def lathe(prof, n=28, ribs=0, amp=0.):
    """Turned shape about z from (radius, z) pairs, z falling."""
    prof = np.array(prof, float); a = np.linspace(0, 2 * np.pi, n, endpoint=False); r = prof[:, 0][:, None] * (1 + (amp * np.cos(ribs * a)[None] if ribs else 0)); V = np.stack([r * np.cos(a), r * np.sin(a), np.repeat(prof[:, 1][:, None], n, 1)], -1).reshape(-1, 3); m = len(prof); i = np.arange(m - 1)[:, None] * n; j = np.arange(n)[None]; k = (j + 1) % n
    return V, np.stack([i + j, i + n + j, i + n + k, i + k], -1).reshape(-1, 4), None


def basis(n, t):
    n = F.unit(np.asarray(n, float)); t = F.unit(t - n * (n @ t)); return np.stack([t, np.cross(n, t), n], 1)


def setting(c, B, w, h, text, rng, low=False, lines=1):
    """A cut stone in a gold collet: rubbed-over bezel, plaited wire, beads and wire scrolls on a base plate (Exodus 28:11, 20: gold filigree)."""
    place = lambda p: np.asarray(p) @ B.T + c; gold, stone = [], []; e = 3.2; sup = lambda a, k, z: np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** (2 / e) * (w / 2 + k), np.sign(np.sin(a)) * np.abs(np.sin(a)) ** (2 / e) * (h / 2 + k), np.full(len(a), z)], 1); H = .0040
    nr, na = (3, 12) if low else (70, 260); r = np.linspace(0, 1, nr) ** .8; a = np.linspace(0, 2 * np.pi, na, endpoint=False); E = sup(a, 0, 0)[:, :2]; Q = r[:, None, None] * E[None]; z = .0022 + H * (1 - r[:, None] ** 3.2) ** .62 * np.ones((1, na)); V = np.concatenate([Q, z[..., None]], -1).reshape(-1, 3)
    if not low:
        txt = text if isinstance(text, list) else [text]; lh = h / (len(txt) * 1.55 + .5); seg = []
        for i, t in enumerate(txt): s = F.inscription(t, lh if len(txt) > 1 else h * .36); wd = np.ptp(s[..., 0]); s = s * min(1, w * .70 / wd); seg.append(s + [0, ((len(txt) - 1) / 2 - i) * lh * 1.55])
        V[:, 2] += F.engrave(V[:, :2], np.concatenate(seg), .00062 if len(txt) == 1 else .00042, .00055)
    i = np.arange(nr - 1)[:, None] * na; j = np.arange(na)[None]; k = (j + 1) % na; stone.append((place(V), np.stack([i + j, i + na + j, i + na + k, i + k], -1).reshape(-1, 4), None))
    n = 14 if low else 160; a = np.linspace(0, 2 * np.pi, n, endpoint=False); prof = [(.0002, .0052), (.0012, .0056), (.0018, .0046), (.0018, .0010), (.0052, .0010), (.0056, 0), (.0030, -.0008)] if not low else [(.0002, .0052), (.0018, .0046), (.0052, 0)]; wob = 0 if low else 1
    R = np.stack([sup(a, k, z) + (wob * rng.normal(0, .00007, 3)) for k, z in prof]); m = len(prof); i = np.arange(m - 1)[:, None] * n; j = np.arange(n)[None]; k = (j + 1) % n; gold.append((place(R.reshape(-1, 3)), np.stack([i + j, i + n + j, i + n + k, i + k], -1).reshape(-1, 4), None))
    if low: return gold, stone
    ring = place(sup(np.linspace(0, 2 * np.pi, 200), .0026, .0016)); gold += rope(ring, .00075, 2, 7, 6, .7)
    P = cyc(sup(np.linspace(0, 2 * np.pi, 400, endpoint=False), .0042, .0014), int((w + h) * 2 / .0021))
    for q in P: gold.append(ball(place(q[None])[0], .00062 * rng.uniform(.9, 1.1)))
    return gold, stone


_ball = {}
def ball(c, r, n=8):
    if n not in _ball: t = np.linspace(.02, np.pi - .02, n // 2 + 1); _ball[n] = lathe(np.stack([np.sin(t), np.cos(t)], 1), n)[:2]
    v, f = _ball[n]; return v * r + c, f, None


def scroll(c, B, r, rng, wire=.00042, turns=1.6, flip=1):
    t = np.linspace(0, 1, 46); a = flip * t * turns * 2 * np.pi; R = r * (1 - .82 * t); return F.tube(c + (np.stack([R * np.cos(a), R * np.sin(a), np.full(46, wire)], 1)) @ B.T, wire, 6)


def torus(c, B, R, r, n=36, m=10):
    a = np.linspace(0, 2 * np.pi, n + 1); return F.tube(c + np.stack([R * np.cos(a), R * np.sin(a), 0 * a], 1) @ B.T, r, m, False)


def pomegranate(rng, low=False):
    """A fruit worked in twined yarn, 24 mm across, with its crown."""
    t = np.linspace(0, 1, 5 if low else 46); R = .0118; a = t * np.pi * .93; r = R * np.sin(a) * (1 + .05 * np.cos(a)); z = -R + R * np.cos(a) * 1.02 + 0; z = -(z.max() - z); body = lathe(np.stack([np.maximum(r, .0004), z], 1), 7 if low else 64)
    if low: v = body[0]; k = lathe([(.0016, z.min() + .001), (.0040, z.min() - .0050)], 5); return F.join("p", [(v, body[1], np.zeros((len(v), 2))), (k[0], k[1], np.zeros((len(k[0]), 2)))])[:2]
    v = body[0]; th = np.arctan2(v[:, 1], v[:, 0]); s = np.repeat(np.linspace(0, 1, 46), 64); n = F.unit(v - [0, 0, z.min() / 2]); v = v + n * (.00042 * np.abs(np.sin(26 * np.pi * s + .5 * th)) ** .6 + .00022 * np.sin(23 * th + 40 * s) + .0004 * np.sin(3 * th + rng.uniform(0, 6)) * np.sin(np.pi * s))[:, None]; P = [(v, body[1], None)]
    z0 = z.min(); n2 = 48; q = np.linspace(0, 1, 9); w = lathe(np.stack([np.interp(q, [0, .3, 1], [.0022, .0026, .0050]), z0 + .0012 - .0072 * q], 1), n2)[0].reshape(9, n2, 3); a = np.linspace(0, 2 * np.pi, n2, endpoint=False); w[..., 2] += .0024 * (q[:, None] ** 2) * (np.abs(np.sin(3 * a)) ** .8)[None]; i = np.arange(8)[:, None] * n2; j = np.arange(n2)[None]; k = (j + 1) % n2; w2 = w * [.86, .86, 1]; f = np.stack([i + j, i + n2 + j, i + n2 + k, i + k], -1).reshape(-1, 4); P += [(w.reshape(-1, 3), f, None), (w2.reshape(-1, 3), f[:, ::-1], None)]
    return F.join("p", [(a, b, np.zeros((len(a), 2))) for a, b, _ in P])[:2]


def bell(rng, low=False):
    """A small hollow bell with a loop and a clapper."""
    q = [(.0004, 0), (.0030, -.0004), (.0052, -.0030), (.0062, -.0085), (.0074, -.0135), (.0086, -.0158), (.0088, -.0166), (.0078, -.0166), (.0066, -.0130), (.0050, -.0070), (.0004, -.0030)]
    if low: a, b, _ = lathe([q[0], q[3], q[6]], 7); return a, b
    p = F.smooth_path(F.resample(np.array(q), 44), 1); a = lathe(p, 40, 0); v = a[0].copy(); v[:, :2] *= 1 + .012 * np.sin(2 * np.arctan2(v[:, 1], v[:, 0]) + rng.uniform(0, 6))[:, None]; P = [(v, a[1]), torus(np.array([0, 0, .0016]), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), .0019, .00055, 20, 8)[:2], F.tube(np.array([[0, 0, -.003], [.0012, 0, -.010], [.0016, 0, -.0165]]), .0005, 6)[:2], ball(np.array([.0017, 0, -.0175]), .0019, 14)[:2], torus(np.array([0, 0, -.0128]), np.eye(3), .0072, .00035, 40, 6)[:2]]
    return F.join("b", [(a, b, np.zeros((len(a), 2))) for a, b in P])[:2]


def garments(B, sim, rng, low=False):
    """Every made thing on the figure, keyed by (part, material). Values are lists of (verts, quads, uv in metres per vertex, or None)."""
    J = B["J"]; out = {}; add = lambda k, L: out.setdefault(k, []).extend(L); rv, rf, ruv = F.subdivide(sim["rv"], sim["rf"], sim["ruv"], 0 if low else 1); tv, tf, tuv = F.subdivide(sim["tv"], sim["tf"], sim["tuv"], 0 if low else 1)
    rt = F.corner_to_vert(ruv, rf, len(rv)); tt = F.corner_to_vert(tuv, tf, len(tv)); body = F.Skin(F.compact(B["v"], B["f"][(B["W"][:, [i for i, n in enumerate(B["names"]) if n in ("chest", "neck", "neck2", "clav.L", "clav.R", "spine2", "spine1", "pelvis")]].sum(1)[B["f"]] > .5).all(1)])); robe = F.Skin((sim["rv"], sim["rf"]))
    h = tt[:, 1] - TUNIC["bottom"]; rel = .0009 * (np.abs(h - .012) < .002) + .0009 * (np.abs(np.abs(tt[:, 0]) - TUNIC["sleeve"] + .012) < .002) * (tt[:, 0] < 1)
    a = F.shell(tv, tf, tuv, .0016, rel); add(("tunic", "priest_linen"), [a]); h = rt[:, 1] - ROBE["bottom"]; a = F.shell(rv, rf, ruv, .0028, .0010 * (h < .012) * 1.0); add(("robe", "priest_blue"), [a])
    # rims of the robe: neck bound with a woven edge so that it does not tear (28:32), arm openings, hem
    L = loops(sim["rv"], sim["rf"]); rims = [(np.array(l), sim["rv"][l]) for l in L]; hem = min(rims, key=lambda x: x[1][:, 2].mean())[1]; neck = min((x for x in rims if x[1][:, 2].mean() > 1.2), key=lambda x: np.abs(x[1][:, 0].mean()) + (0 if len(x[0]) > 12 else 9))[1]; arms = [x[1] for x in rims if np.abs(x[1][:, 0].mean()) > .08 and len(x[0]) > 12]
    P = cyc(neck, 200); P = np.array(P); 
    for _ in range(6): P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    ring = np.concatenate([P, P[:1]])
    if low: ring = F.resample(ring, 64); add(("collar", "priest_blue"), [F.tube(ring, .0055, 6, False)]); add(("collar", "gold"), [F.tube(ring + [0, 0, -.0060], .0018, 4, False)])
    else: add(("collar", "priest_blue"), rope(ring, .0052, 4, 7, 8, .5, True)); add(("collar", "gold"), rope(ring + [0, 0, -.0060], .0016, 2, 7, 6, .7, True))
    for q in arms: P = cyc(q, 150); P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4; add(("robe", "priest_blue"), rope(np.concatenate([P, P[:1]]), .0030, 3, 7, 7, .6, True))
    # hem ornaments, a bell and a pomegranate by turns all the way round (28:33-34)
    n = int(round(np.linalg.norm(np.diff(np.concatenate([hem, hem[:1]]), axis=0), axis=1).sum() / .0262 / 2)) * 2; P = cyc(hem, n); C = P.mean(0); poms = [pomegranate(rng, low) for _ in range(1 if low else 5)]; bl = [bell(rng, low) for _ in range(1 if low else 3)]
    for i, q in enumerate(P):
        o = F.unit((q - C) * [1, 1, 0]); t = np.array([-o[1], o[0], 0]); tip = rng.normal(0, .10); tl = rng.normal(0, .14); a = rng.uniform(0, 6.28); R = np.stack([np.array([np.cos(a), np.sin(a), 0]), np.array([-np.sin(a), np.cos(a), 0]), [0, 0, 1.]], 1); X = np.array([[1, 0, 0], [0, np.cos(tip), -np.sin(tip)], [0, np.sin(tip), np.cos(tip)]]) @ np.array([[np.cos(tl), 0, np.sin(tl)], [0, 1, 0], [-np.sin(tl), 0, np.cos(tl)]]) @ R
        g = rng.uniform(.0045, .0075); top = q + [0, 0, -g]; v, f = poms[rng.integers(len(poms))] if i % 2 == 0 else bl[rng.integers(len(bl))]; k = ("pomegranate", "yarn_" + ("blue", "purple", "scarlet")[(i // 2) % 3]) if i % 2 == 0 else ("bell", "gold"); add(k, [((v * rng.uniform(.95, 1.06)) @ X.T + top + o * .001, f, None)])
        if not low: add(("robe", "priest_blue"), [F.tube(np.array([q + [0, 0, .004], q + o * .0012 + [0, 0, -g * .4], top + [0, 0, .002]]), .0009, 6)])
    # ephod: skirt from the waist to mid thigh, bodice under the arms, one woven web (28:6-8)
    zb = J["spine1"][2] + .045; ax = J["spine1"]; n = 72 if low else 420; m = 8 if low else 110; sk = F.cast_band(robe, ax, zb - .335, zb, n, m, clear=.0050, tight=9 if not low else 3); up = F.cast_band(robe, ax, zb, zb + .205, n, 5 if low else 66, clear=.0050, tight=11 if not low else 3); G = np.concatenate([sk, up[:, 1:]], 1); mm = G.shape[1]; ang = np.arange(n) / n * 2 * np.pi; d = np.stack([np.sin(ang), -np.cos(ang), 0 * ang], 1)
    H = G[:, :, 2].mean(0); below = np.clip((zb - H) / .335, 0, 1); fold = np.zeros(n)
    for _ in range(26): c0 = rng.uniform(0, 2 * np.pi); w = rng.uniform(.045, .11); u = (ang - c0 + np.pi) % (2 * np.pi) - np.pi; fold += rng.uniform(.4, 1) * np.exp(-(u / w) ** 2)
    G += d[:, None] * ((fold - fold.min())[:, None] * .0036 * F.smoothstep(0, .25, below) * (.6 + .6 * below) + .0025 * F.smoothstep(.5, 1, below))[..., None]; G += d[:, None] * (.0016 * np.sin(ang * 31 + 2 * np.sin(ang * 3))[:, None] * np.exp(-((H - zb) / .035) ** 2))[..., None]
    for _ in range(2): G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4; G = (np.roll(G, 1, 0) + 2 * G + np.roll(G, -1, 0)) / 4
    G = np.roll(G, n // 2, 0); G = np.concatenate([G, G[:1]]); v, f, uv = F.ribbon(G, .0022, normal=G - np.array([ax[0], ax[1], 0]) - [0, 0, 1] * G); c = uv[:, 0].max(); uv = uv * [round(c / .2) * .2 / c, 1]; add(("ephod", "priest_ephod"), [(v, f, uv)]); ep = F.Skin((v, f), (sim["rv"], sim["rf"]))
    for col, off in ((0, .0010), (mm - 1, .0010)): Q = G[:, col] + F.unit((G[:, col] - [ax[0], ax[1], 0]) * [1, 1, 0]) * .0012; add(("ephod", "gold"), rope(Q, .0019, 3, 7, 6, .6, True) if not low else [F.tube(Q, .0022, 4, False)])
    # the band of the same work, drawn tight over it and tied in front (28:8, 28)
    bd = F.cast_band(ep, ax, zb - .026, zb + .020, n, 5 if low else 21, clear=.0022, tight=11 if not low else 3); bd = np.roll(bd, n // 2, 0); bd = np.concatenate([bd, bd[:1]]); v, f, uv = F.ribbon(bd, .0030, normal=bd - np.array([ax[0], ax[1], 0]) - [0, 0, 1] * bd); add(("band", "priest_ephod"), [(v, f, uv * [round(uv[:, 0].max() / .2) * .2 / uv[:, 0].max(), 1] + [0, .1205])]); bs = F.Skin((v, f), (out[("ephod", "priest_ephod")][0][0], out[("ephod", "priest_ephod")][0][1])); fr = lambda x, z: bs.cast((x, -.6, z), (0, 1, 0))
    zc = zb - .003
    for sx, L0 in ((1, .30), (-1, .265)):
        Pth = []; z = zc + .010; x = sx * .010; m2 = 8 if low else 70
        for i in range(m2): u = i / (m2 - 1); h = fr(x + sx * (.004 + .030 * u), z - L0 * u); Pth.append(h[0] + np.array([0, -.0045 - .004 * np.exp(-(u / .08) ** 2), 0]) if h else Pth[-1] + [0, 0, -L0 / m2])
        Pth = F.smooth_path(np.array(Pth), 6 if not low else 0); w = np.linspace(-1, 1, 3 if low else 13); hw = np.interp(np.linspace(0, 1, m2), [0, .08, .25, 1], [.008, .014, .019, .021]); Gx = Pth[:, None] + (w[None] * hw[:, None])[..., None] * np.array([1, .0, sx * .06]) + np.array([0, -1, 0]) * (.0022 * np.cos(w * np.pi * 1.5)[None] * np.interp(np.linspace(0, 1, m2), [0, .3, 1], [1, .5, .15])[:, None])[..., None]; v, f, uv = F.ribbon(Gx, .0020, normal=np.array([0, -1, 0])); add(("band", "priest_ephod"), [(v, f, uv + [0, .1205])])
        if not low:
            for q in np.linspace(-1, 1, 20): e = Pth[-1] + np.array([q * hw[-1], 0, sx * q * hw[-1] * .06]); add(("band", "yarn_" + ("scarlet", "blue", "purple", "blue")[int((q + 1) * 9.5) % 4]), rope(np.array([e, e + [rng.normal(0, .001), -.001, -.012], e + [rng.normal(0, .003), -.0005, -.026 + rng.normal(0, .002)]]), .0011, 2, 6, 5, .8))
    h = fr(0, zc)[0]; w = np.linspace(-1, 1, 5 if low else 27); u = np.linspace(-1, 1, 5 if low else 33); Kx, Kz = np.meshgrid(w, u, indexing="ij"); Gk = np.stack([h[0] + .0155 * Kx * (1 - .25 * Kz ** 2), h[1] - .0015 - .0095 * np.sqrt(np.clip(1 - .85 * Kz ** 2 - .35 * Kx ** 2, .02, 1)) + .0010 * np.sin(Kx * 9 + Kz * 2), h[2] + .0275 * Kz], -1); v, f, uv = F.ribbon(Gk, .0015, normal=np.array([0, -1, 0])); add(("band", "priest_ephod"), [(v, f, uv + [0, .1205])])
    # shoulder pieces, each with its onyx in gold (28:7, 9-12)
    sh = F.Skin((sim["rv"], sim["rf"]), (out[("ephod", "priest_ephod")][0][0], out[("ephod", "priest_ephod")][0][1])); top = {}
    for sx in (1, -1):
        cx = sx * .112; m2 = 14 if low else 120; w = np.linspace(-.029, .029, 3 if low else 17); o = np.array([0, J["chest"][1] + .010, zb + .175]); Gs = np.zeros((m2, len(w), 3)); th = np.linspace(np.radians(-14), np.radians(194), m2)
        for i, a in enumerate(th):
            for j, q in enumerate(w):
                d = np.array([0, -np.cos(a), np.sin(a)]); c = o + [cx + q * (1 - .12 * np.sin(np.clip(a, 0, np.pi))), 0, 0]; h1 = sh.cast(c + d * .4, -d); Gs[i, j] = h1[0] + h1[1] * .0035 if h1 and np.linalg.norm(h1[0] - c) < .30 else (Gs[i - 1, j] if i else c + d * .12)
        for _ in range(2 if low else 26): Gs[1:-1] = (Gs[:-2] + 2 * Gs[1:-1] + Gs[2:]) / 4; Gs[:, 1:-1] = (Gs[:, :-2] + 2 * Gs[:, 1:-1] + Gs[:, 2:]) / 4
        cen = Gs.mean((0, 1)); v, f, uv = F.ribbon(Gs, .0026, normal=Gs - o - [cx, 0, 0]); add(("shoulderStrap", "priest_ephod"), [(v, f, uv[:, ::-1] * [1, 1] + [0, .0])])
        for e in (0, -1): add(("shoulderStrap", "gold"), rope(Gs[:, e], .0016, 3, 7, 6, .6) if not low else [F.tube(Gs[:, e], .0018, 4)])
        k = np.argmin(np.abs(th - np.radians(66))); c = Gs[k, len(w) // 2]; tg = Gs[max(k - 2, 0), len(w) // 2] - Gs[min(k + 2, m2 - 1), len(w) // 2]; nn = np.cross(tg, [1., 0, 0]); nn = nn if nn @ (c - o) > 0 else -nn; Bs = basis(nn, np.array([1., 0, 0])); names = F.TRIBES[:6] if sx < 0 else F.TRIBES[6:]; g, st = setting(c + Bs[:, 2] * .0036, Bs, .037, .029, names, rng, low); add(("shoulderStone", "gold"), g); add(("shoulderStone", "stone_shoham"), st); top[sx] = (c, Bs)
    # breastpiece: a span square, doubled, hung from the shoulders and laced to the ephod (28:15-28)
    n2 = 9 if low else 130; x = np.linspace(-.5, .5, n2) * SPAN; zt = zb + .262; Y = np.zeros((n2, n2)); allf = F.Skin((sim["rv"], sim["rf"]), out[("ephod", "priest_ephod")][0][:2], *[a[:2] for a in out[("shoulderStrap", "priest_ephod")]])
    for i, q in enumerate(x):
        for j, z in enumerate(zt - SPAN * np.linspace(0, 1, n2)): h1 = allf.cast((q, -.7, z), (0, 1, 0)); Y[i, j] = h1[0][1] if h1 else 9
    Y = np.minimum(Y, 0); K = Y.copy()
    for _ in range(3 if low else 220): Kp = np.pad(K, 1, mode="reflect", reflect_type="odd"); K = np.minimum((Kp[:-2, 1:-1] + Kp[2:, 1:-1] + Kp[1:-1, :-2] + Kp[1:-1, 2:] + 4 * K) / 8, Y)
    Gb = np.stack([np.repeat(x[:, None], n2, 1), K - .0025, np.repeat((zt - SPAN * np.linspace(0, 1, n2))[None], n2, 0)], -1); d1 = np.linalg.norm(np.diff(Gb[n2 // 2], axis=0), axis=1).sum(); v, f, uv = F.ribbon(Gb, .0062, normal=np.array([0, -1, 0])); add(("breastpiece", "priest_breast"), [(v, f, uv)])
    def on(a, b, up_=0.):   # place on the breastpiece from (across, down) in metres from the middle
        i = np.clip((a / SPAN + .5) * (n2 - 1), 0, n2 - 1.001); j = np.clip((b / SPAN + .5) * (n2 - 1), 0, n2 - 1.001); i0, j0 = int(i), int(j); fi, fj = i - i0, j - j0; g = lambda q: (q[i0, j0] * (1 - fi) + q[i0 + 1, j0] * fi) * (1 - fj) + (q[i0, j0 + 1] * (1 - fi) + q[i0 + 1, j0 + 1] * fi) * fj; p = g(Gb); du = Gb[i0 + 1, j0] - Gb[i0, j0]; dv = Gb[i0, j0] - Gb[i0, j0 + 1]; nn = F.unit(np.cross(du, dv)); return p + nn * (.0062 + up_), basis(nn, du)
    e = SPAN / 2 - .0035; ring = np.array([on(a, b)[0] for a, b in F.resample(np.array([(-e, -e), (e, -e), (e, e), (-e, e), (-e, -e)]), 24 if low else 260)]); add(("breastpiece", "gold"), rope(ring, .0021, 3, 7, 6, .6, True) if not low else [F.tube(ring, .0024, 4)])
    for r_ in range(4):
        for c_ in range(3):
            i = r_ * 3 + c_; a = (1 - c_) * .0655; b = (r_ - 1.5) * .0498; c, Bb = on(a + rng.normal(0, .0003), b + rng.normal(0, .0003), .0004); g, st = setting(c, Bb, .0400 + rng.normal(0, .0006), .0290 + rng.normal(0, .0005), F.TRIBES[i], rng, low); add(("breastpiece", "gold"), g); add(("stone", "stone_" + STONES[i][0]), st)
            if not low:
                for sx in (1, -1):
                    for sz in (1, -1): q, Bq = on(a + sx * .0275, b + sz * .0195, .0003); add(("breastpiece", "gold"), [scroll(q, Bq, .0036, rng, flip=sx * sz), ball(q + Bq[:, 2] * .0006, .0009)])
    # rings and corded chains of pure gold from the shoulder settings, blue lace below (28:14, 22-28)
    for sx in (1, -1):
        c, Bs = top[sx]; q, Bq = on(sx * (SPAN / 2 - .006), -(SPAN / 2 - .004), .002); R2 = basis(np.array([1., 0, 0]), Bq[:, 1]); add(("chain", "gold"), [torus(q + Bq[:, 1] * .006, R2, .0058, .0012, 14 if low else 40, 4 if low else 10)]); a = c - Bs[:, 1] * .020 + Bs[:, 2] * .004; b = q + Bq[:, 1] * .0105 + Bq[:, 2] * .001; u = np.linspace(0, 1, 60)[:, None]; P = a * (1 - u) + b * u + np.array([0, -.004, -.012]) * np.sin(np.pi * u); P = np.array([allf.push(p, .0045)[0] for p in P]); P = F.smooth_path(P, 5); P = np.array([allf.push(p, .0040)[0] for p in P]); add(("chain", "gold"), rope(P, .0034, 4, 5.5, 7, .5) if not low else [F.tube(F.resample(P, 14), .0036, 5)]); add(("chain", "gold"), [torus(a, R2, .0045, .0012, 14 if low else 36, 4 if low else 10)])
        q, Bq = on(sx * (SPAN / 2 - .005), SPAN / 2 - .006, -.001); add(("chain", "gold"), [torus(q - Bq[:, 1] * .005, R2, .0048, .0010, 14 if low else 36, 4 if low else 10)]); h1 = bs.cast((q[0] + sx * .010, -.6, zb + .012), (0, 1, 0))
        if h1: P = np.array([q - Bq[:, 1] * .008, (q + h1[0]) / 2 + [0, -.004, 0], h1[0] + [0, -.002, 0]]); add(("chain", "yarn_blue"), rope(F.smooth_path(F.resample(P, 20), 3), .0016, 2, 6, 6, .7) if not low else [F.tube(P, .0016, 4)])
    # turban, and on it the plate of pure gold on a blue cord (28:36-38)
    Rm, org = B["Rm"], B["org"]; T = turban(None, Rm, org, rng, low); add(("turban", "priest_turban"), T); ts = F.Skin(*[(a[0], a[1]) for a in T], F.compact(B["v"], B["f"][B["v"][B["f"]][:, :, 2].min(1) > org[2] + 1.45])); inv = lambda p: p @ Rm.T + org; n3, m3 = (13, 4) if low else (560, 130); W3, H3 = .150, .0300; C0 = np.array([0, -.035, 1.632]); a = np.linspace(-.5, .5, n3) * W3 / .118; Gp = np.zeros((n3, m3, 3))
    r = []
    for q in a: d = np.array([np.sin(q), -np.cos(q), 0]); r.append(min([np.inf] + [np.linalg.norm(h1[0] - inv(C0 + [0, 0, zz])) for zz in np.linspace(-H3 / 2, H3 / 2, 5) for h1 in [ts.cast(inv(C0 + [0, 0, zz] + d * .3), Rm @ -d)] if h1]) if False else max([.09] + [np.linalg.norm(h1[0] - inv(C0 + [0, 0, zz])) for zz in np.linspace(-H3 / 2, H3 / 2, 5) for h1 in [ts.cast(inv(C0 + [0, 0, zz] + d * .3), Rm @ -d)] if h1]))
    r = np.convolve(np.pad(r, 9, mode="edge"), np.ones(19) / 19, "valid") if not low else np.array(r); r = np.maximum(r, np.max(r) * .985) + .0012; zz = np.linspace(-H3 / 2, H3 / 2, m3)
    for i, q in enumerate(a): Gp[i] = inv(C0 + np.stack([np.full(m3, np.sin(q) * r[i]), np.full(m3, -np.cos(q) * r[i]), zz], 1))
    xs = np.linspace(-.5, .5, n3) * W3; X, Z = np.meshgrid(xs, zz, indexing="ij"); rel = None
    if not low: seg = F.inscription("קדש ליהוה", .0155); rel = F.engrave(np.stack([X.ravel(), Z.ravel()], 1), seg, .00135, .0011).reshape(X.shape); edge = np.minimum(W3 / 2 - np.abs(X), H3 / 2 - np.abs(Z)); rel += .0005 * np.exp(-((edge - .0022) / .0006) ** 2) - .0010 * F.smoothstep(.0012, 0, edge); hole = np.hypot(np.abs(X) - W3 / 2 + .0065, Z); rel += -.0016 * F.smoothstep(.0021, .0016, hole) + .0004 * np.exp(-((hole - .0027) / .0005) ** 2); rel += .00006 * np.sin(X * 900 + 3 * np.sin(Z * 500)) * np.sin(Z * 1100 + 2 * np.sin(X * 300))
    v, f, uv = F.ribbon(Gp, .0013, normal=Gp - inv(C0), relief=rel); add(("crown", "gold"), [(v, f, uv)])
    al = np.linspace(a[-1] - .055, 2 * np.pi + a[0] + .055, 30 if low else 170); P = []
    for q in al: d = np.array([np.sin(q), -np.cos(q), .0]); lift = .010 * (1 - np.cos(q)) * .5; h1 = ts.cast(inv(C0 + d * .3 + [0, 0, lift]), Rm @ -d); P.append(np.linalg.norm(h1[0] - inv(C0 + [0, 0, lift])) if h1 else np.nan)
    P = np.array(P); P = np.interp(np.arange(len(P)), np.nonzero(np.isfinite(P))[0], P[np.isfinite(P)]); P = np.maximum(np.convolve(np.pad(P, 4, mode="edge"), np.ones(9) / 9, "valid"), P - .001) + .0010 if not low else P + .001; P[[0, -1]] = r[[-1, 0]] + .002; Q = inv(C0 + np.stack([np.sin(al) * P, -np.cos(al) * P, .010 * (1 - np.cos(al)) * .5], 1)); add(("crown", "yarn_blue"), rope(Q, .0020, 3, 6, 6, .6) if not low else [F.tube(Q, .0020, 4)])
    return out

# ---------------------------------------------------------------- materials of his own
class Net:
    """Short hand for a node tree that ends in one principled shader."""
    def __init__(s, name): s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear(); s.out = s.t.nodes.new("ShaderNodeOutputMaterial"); s.b = s("BsdfPrincipled"); s.t.links.new(s.b.outputs[0], s.out.inputs[0])
    def __call__(s, kind, inputs=None, **attrs):
        n = s.t.nodes.new("ShaderNode" + kind)
        for k, v in attrs.items(): setattr(n, k, v)
        for k, v in (inputs or {}).items(): s.put(n, k, v)
        return n
    def put(s, n, k, v):
        i = n.inputs[k]
        if isinstance(v, bpy.types.Node): v = v.outputs[0]
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, i)
        else: i.default_value = v if not (isinstance(v, tuple) and len(v) == 3 and i.type == "RGBA") else (*v, 1)
    def set(s, **kw):
        for k, v in kw.items(): s.put(s.b, k.replace("_", " "), v)
        return s
    def math(s, op, a, b=0., c=0.): return s("Math", {0: a, 1: b, 2: c}, operation=op).outputs[0]
    def mix(s, f, a, b, mode="MIX"): n = s("Mix", data_type="RGBA", blend_type=mode); s.put(n, 0, f); s.put(n, 6, a); s.put(n, 7, b); return n.outputs[2]
    def bump(s, h, dist, strength=1., n=None): q = s("Bump", {"Height": h, "Distance": dist, "Strength": strength}); (s.put(q, "Normal", n) if n else None); return q.outputs[0]
    def ramp(s, x, stops):
        n = s("ValToRGB", {0: x}); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (*c, 1) if len(c) == 3 else c
        return n.outputs[0]


def cloth_net(name, colour, thread, dist, rough=.9, sheen=.25, weave="plain", check=0., fuzz=.12, wear=.10):
    """Woven cloth from its own threads: uv in metres. weave: plain, twill or checker (squares whose floats run warp-wise, then weft-wise)."""
    k = 2 * math.pi / thread; n = Net(name); uv = n("TexCoord").outputs["UV"]; wob = n("TexNoise", {"Vector": uv, "Scale": 60., "Detail": 3.}).outputs[0]; j = n("VectorMath", {0: uv, 1: n("CombineXYZ", {0: n.math("MULTIPLY", n.math("SUBTRACT", wob, .5), thread * 1.6), 1: n.math("MULTIPLY", n.math("SUBTRACT", wob, .5), thread * 1.2)})}, operation="ADD"); xyz = n("SeparateXYZ", {0: j}); x, y = xyz.outputs[0], xyz.outputs[1]
    sn = lambda v, f, ph=0.: n.math("SINE", n.math("MULTIPLY_ADD", v, f, ph)); ab = lambda v: n.math("ABSOLUTE", v)
    if weave == "checker":
        chk = n("TexChecker", {"Vector": uv, "Scale": 1 / check, 1: (1, 1, 1), 2: (0, 0, 0)}).outputs[1]; a = ab(sn(x, k / 2)); a = n.math("MULTIPLY_ADD", ab(sn(y, k / 12)), .35, n.math("MULTIPLY", a, .75)); b = ab(sn(y, k / 2)); b = n.math("MULTIPLY_ADD", ab(sn(x, k / 12)), .35, n.math("MULTIPLY", b, .75)); h = n.math("ADD", n.math("MULTIPLY", a, chk), n.math("MULTIPLY", b, n.math("SUBTRACT", 1., chk)))
    elif weave == "twill": h = n.math("MULTIPLY_ADD", ab(sn(n.math("ADD", x, n.math("MULTIPLY", y, .5)), k / 2)), .7, n.math("MULTIPLY", ab(sn(y, k)), .3)); chk = None
    else: h = n.math("MAXIMUM", n.math("MULTIPLY", ab(sn(x, k / 2)), n.math("MULTIPLY_ADD", n.math("MULTIPLY", sn(x, k / 2), sn(y, k / 2)), .5, .5)), n.math("MULTIPLY", ab(sn(y, k / 2)), n.math("MULTIPLY_ADD", n.math("MULTIPLY", sn(x, k / 2), sn(y, k / 2)), -.5, .5))); chk = None
    slub = n("TexNoise", {"Vector": n("Mapping", {"Vector": uv, "Scale": (14, 420, 1)}), "Scale": 1., "Detail": 4.}).outputs[0]; slub2 = n("TexNoise", {"Vector": n("Mapping", {"Vector": uv, "Scale": (420, 14, 1)}), "Scale": 1., "Detail": 4.}).outputs[0]; big = n("TexNoise", {"Vector": uv, "Scale": 5., "Detail": 5.}).outputs[0]; H = n.math("MULTIPLY_ADD", n.math("ADD", slub, slub2), .55, h); fz = n("TexNoise", {"Vector": uv, "Scale": 5200., "Detail": 2.}).outputs[0]; H = n.math("MULTIPLY_ADD", fz, fuzz * 2, H)
    v = n("MapRange", {0: h, 1: 0., 2: 1., 3: .62, 4: 1.08}).outputs[0]; v = n.math("MULTIPLY", v, n("MapRange", {0: n.math("ADD", slub, slub2), 1: .6, 2: 1.4, 3: 1 - wear, 4: 1 + wear}).outputs[0]); v = n.math("MULTIPLY", v, n("MapRange", {0: big, 1: .3, 2: .7, 3: 1 - wear * .8, 4: 1 + wear * .6}).outputs[0]); c = n("HueSaturation", {"Value": v, "Color": colour, "Saturation": n("MapRange", {0: big, 1: .3, 2: .7, 3: .94, 4: 1.05}).outputs[0]}).outputs[0]
    if chk is not None: c = n.mix(1., c, n.mix(chk, (.955, .950, .935), (1, 1, 1)), "MULTIPLY")
    n.set(Base_Color=c, Roughness=rough, Normal=n.bump(H, dist, .9)); n.put(n.b, "Sheen Weight", sheen); n.put(n.b, "Sheen Roughness", .5); n.put(n.b, "Specular IOR Level", .25); return n.m


def picture(n, path, uv, data=False):
    i = bpy.data.images.load(str(path), check_existing=True); i.colorspace_settings.name = "Non-Color" if data else "sRGB"
    if not i.packed_file: i.pack()
    return n("TexImage", {"Vector": uv}, image=i, interpolation="Cubic").outputs[0]


def ephod_net(name, scale=1.):
    """Tapestry with gold wire, from the maps made by brocade()."""
    d = brocade(); n = Net(name); uv = n("Mapping", {"Vector": n("TexCoord").outputs["UV"], "Scale": (scale / TILE, scale / TILE, 1)}); c = picture(n, d / "col.jpg", uv); nor = picture(n, d / "nor.jpg", uv, True); orm = n("SeparateColor", {0: picture(n, d / "orm.jpg", uv, True)}); big = n("TexNoise", {"Vector": n("TexCoord").outputs["UV"], "Scale": 9., "Detail": 5.}).outputs[0]
    c = n("HueSaturation", {"Value": n("MapRange", {0: big, 1: .3, 2: .7, 3: .86, 4: 1.06}).outputs[0], "Color": c}); nm = n("NormalMap", {"Color": nor, "Strength": .9}); H = n("TexNoise", {"Vector": n("TexCoord").outputs["UV"], "Scale": 260., "Detail": 3.}).outputs[0]
    n.set(Base_Color=c, Roughness=orm.outputs[1], Metallic=orm.outputs[2], Normal=n.bump(H, .0006, .25, nm.outputs[0])); n.put(n.b, "Sheen Weight", .1); return n.m


def yarn_net(name, colour):
    n = Net(name); o = n("TexCoord").outputs["Object"]; f = n("TexNoise", {"Vector": o, "Scale": 900., "Detail": 4., "Distortion": 1.5}).outputs[0]; g = n("NewGeometry").outputs["Random Per Island"]; v = n("MapRange", {0: f, 1: .3, 2: .7, 3: .62, 4: 1.15}).outputs[0]; v = n.math("MULTIPLY", v, n("MapRange", {0: g, 3: .82, 4: 1.12}).outputs[0]); c = n("HueSaturation", {"Value": v, "Color": colour}); n.set(Base_Color=c, Roughness=.95, Normal=n.bump(f, .0012, .6)); n.put(n.b, "Sheen Weight", .5); n.put(n.b, "Specular IOR Level", .2); return n.m


def stone_net(name, colour, clear, s=2.33):
    """Polished, soft-edged hard stone; engraving holds a little dark wax so the names can be read."""
    n = Net(name); o = n("TexCoord").outputs["Object"]; ns = n("TexNoise", {"Vector": o, "Scale": 28. / s, "Detail": 6., "Distortion": .8}).outputs[0]; v = n("TexVoronoi", {"Vector": o, "Scale": 60. / s}, feature="DISTANCE_TO_EDGE").outputs[0]; band = n("TexWave", {"Vector": o, "Scale": 26. / s, "Distortion": 4., "Detail": 3.}).outputs[1]; dk = tuple(q * .35 for q in colour); lt = tuple(min(q * 1.9 + .02, 1) for q in colour)
    base = {"lapis": lambda: n.mix(n.ramp(ns, [(.56, (0, 0, 0)), (.68, (.8, .8, .8))]), n.mix(ns, dk, lt), n.mix(n.ramp(v, [(.0, (1, 1, 1)), (.05, (0, 0, 0))]), (.45, .45, .48), (.62, .42, .12))), "agate": lambda: n.mix(n.ramp(band, [(.2, (0, 0, 0)), (.5, (1, 1, 1)), (.75, (.2, .2, .2))]), (.20, .09, .05), (.62, .50, .38)), "onyx": lambda: n.mix(n.ramp(band, [(.80, (0, 0, 0)), (.90, (1, 1, 1))]), dk, (.55, .47, .38)), "shoham": lambda: n.mix(n.ramp(band, [(.62, (0, 0, 0)), (.80, (1, 1, 1))]), (.030, .012, .007), (.46, .24, .12)), "turquoise": lambda: n.mix(n.ramp(v, [(.0, (1, 1, 1)), (.03, (0, 0, 0))]), n.mix(ns, dk, lt), (.07, .05, .03)), "jasper": lambda: n.mix(n.ramp(ns, [(.45, (0, 0, 0)), (.6, (1, 1, 1))]), (.10, .12, .07), (.30, .07, .04)), "greenjasper": lambda: n.mix(n.ramp(ns, [(.60, (0, 0, 0)), (.66, (1, 1, 1))]), n.mix(ns, dk, lt), (.35, .03, .02))}.get(name.split("_")[1], lambda: n.mix(ns, dk, lt))()
    p = n("NewGeometry").outputs["Pointiness"]; cav = n.ramp(p, [(.44, (1, 1, 1)), (.485, (0, 0, 0))]); n.set(Base_Color=n.mix(cav, base, (.012, .009, .007)), Roughness=n("MapRange", {0: ns, 3: .07, 4: .20}).outputs[0], IOR=1.55); n.put(n.b, "Transmission Weight", clear); n.put(n.b, "Coat Weight", .15); return n.m


def skin_net():
    """Living skin: painted colour carried on the points, scattering, pores, fine lines and an uneven oily sheen."""
    n = Net("priest_skin"); o = n("TexCoord").outputs["Object"]; c = n("VertexColor", layer_name="tint").outputs[0]; k = 1.; mot = n("TexNoise", {"Vector": o, "Scale": 34., "Detail": 6., "Roughness": .65}).outputs[0]; fine = n("TexNoise", {"Vector": o, "Scale": 210., "Detail": 4.}).outputs[0]; pore = n("TexVoronoi", {"Vector": o, "Scale": 620., "Randomness": 1.}, feature="F1").outputs[0]; line = n("TexVoronoi", {"Vector": n("Mapping", {"Vector": o, "Scale": (1, 1, 1.7)}), "Scale": 330.}, feature="DISTANCE_TO_EDGE").outputs[0]
    c = n.mix(.55, c, n.ramp(mot, [(.30, (.86, .78, .74)), (.5, (1, 1, 1)), (.72, (1.0, .90, .84))]), "MULTIPLY"); spot = n("TexVoronoi", {"Vector": o, "Scale": 46.}, feature="F1").outputs[0]; c = n.mix(n.math("MULTIPLY", n.ramp(spot, [(.05, (1, 1, 1)), (.10, (0, 0, 0))]), n.ramp(n("TexNoise", {"Vector": o, "Scale": 9.}).outputs[0], [(.52, (0, 0, 0)), (.62, (.55, .55, .55))])), c, n.mix(1., c, (.55, .40, .32), "MULTIPLY"))
    H = n.math("MULTIPLY_ADD", n.math("MINIMUM", pore, .5), 1.0, n.math("MULTIPLY_ADD", n.math("MINIMUM", line, .10), 3.2, n.math("MULTIPLY", fine, .55))); wet = n("VertexColor", layer_name="sheen").outputs[0]; r = n.math("SUBTRACT", n("MapRange", {0: fine, 1: .3, 2: .7, 3: .44, 4: .60}).outputs[0], n.math("MULTIPLY", wet, .16))
    n.set(Base_Color=c, Roughness=r, IOR=1.4, Normal=n.bump(H, .0011, .50)); n.put(n.b, "Subsurface Weight", 1.); n.put(n.b, "Subsurface Radius", (1.0, .36, .17)); n.put(n.b, "Subsurface Scale", .0115); n.put(n.b, "Specular IOR Level", .42); return n.m


def hair_net():
    n = Net("priest_hair"); n.t.nodes.remove(n.b); s = n("Attribute", attribute_name="shade").outputs["Fac"]; t = n("HairInfo").outputs["Intercept"]; h = n("BsdfHairPrincipled", parametrization="COLOR"); c = n.ramp(s, [(0, (.014, .0085, .0055)), (.25, (.040, .024, .015)), (.55, (.20, .18, .16)), (1, (.60, .58, .54))]); n.put(h, "Color", n.mix(n.math("MULTIPLY", t, .25), c, n.mix(1., c, (1.6, 1.45, 1.3), "SCREEN" if False else "MULTIPLY"))); n.put(h, "Roughness", .28); n.put(h, "Radial Roughness", .42); n.put(h, "Random Color", .10) if "Random Color" in h.inputs else None; n.t.links.new(h.outputs[0], n.out.inputs[0]); return n.m


def eye_nets():
    a = Net("priest_eye"); a.set(Base_Color=a("VertexColor", layer_name="tint").outputs[0], Roughness=.35); a.put(a.b, "Subsurface Weight", .25); a.put(a.b, "Subsurface Radius", (1., .4, .3)); a.put(a.b, "Subsurface Scale", .004); c = Net("priest_cornea"); c.set(Base_Color=(1, 1, 1), Roughness=.015, IOR=1.376); c.put(c.b, "Transmission Weight", 1.); lp = c("LightPath").outputs["Is Shadow Ray"]; m = c("MixShader"); c.put(m, 0, lp); c.t.links.new(c.b.outputs[0], m.inputs[1]); c.t.links.new(c("BsdfTransparent").outputs[0], m.inputs[2]); c.t.links.new(m.outputs[0], c.out.inputs[0]); return {"priest_eye": a.m, "priest_cornea": c.m}


def mats(gold):
    # colours: tekhelet a deep blue near indigo, argaman a red purple, scarlet from kermes; all linear
    m = {"gold": gold, "priest_linen": cloth_net("priest_linen", (.62, .57, .47), .0011, .0011, .92, .15, "checker", .0088), "priest_blue": cloth_net("priest_blue", (.0135, .034, .165), .0013, .0012, .88, .35, "twill", fuzz=.25, wear=.14), "priest_turban": cloth_net("priest_turban", (.68, .635, .54), .0009, .0008, .9, .2, "plain", wear=.07), "priest_ephod": ephod_net("priest_ephod"), "priest_breast": ephod_net("priest_breast"), "priest_skin": skin_net(), "priest_hair": hair_net(), **eye_nets()}
    for k in ("blue", "purple", "scarlet"): m["yarn_" + k] = yarn_net("yarn_" + k, {"blue": (.014, .036, .19), "purple": (.105, .012, .105), "scarlet": (.36, .016, .012)}[k])
    for k, c, t in STONES: m["stone_" + k] = stone_net("stone_" + k, c, t)
    m["stone_shoham"] = stone_net("stone_shoham", (.05, .02, .012), 0.); return m

# ---------------------------------------------------------------- the living parts and the whole figure
def skin_tint(B, target=(.300, .158, .092)):
    """Colour per point: the painted head moved to an olive, sun-browned complexion; hands and feet follow it with their own reddening."""
    from PIL import Image
    im = np.asarray(Image.open(F.mh_source("middleage_caucasian_male")).convert("RGB"), np.float32) / 255; im = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4); v, uv = B["rest"], B["huv"]; on = uv[:, 0] >= 0; c = np.zeros((len(v), 3)); c[on] = F.sample(im, uv[on]); dz = v[:, 2].max() - 1.6819; skin = np.max([F.near(v, np.array(p) + [0, 0, dz], (.016, .02, .012)) for p in ((.045, -.125, 1.552), (-.045, -.125, 1.552), (0, -.165, 1.545), (0, -.14, 1.63))], 0) > .3
    ref = np.median(c[skin & on], 0)   # bare skin only: the whole face takes in the red inside of the mouth, and turns the rest green beside it
    t = np.array(target); c = np.clip(c / ref, .12, 1.9); g = c.mean(1, keepdims=True); c = t * (g + .8 * (c - g))
    rng = np.random.default_rng(4); w = F.smoothstep(1.375, 1.43, v[:, 2] - dz) * on; base = np.tile(t * [.92, .90, .88], (len(v), 1)); n = F.vnormals(v, B["f"]); hand = B["W"][:, [i for i, k in enumerate(B["names"]) if any(q in k for q in ("index", "middle", "ring", "pinky", "thumb"))]].sum(1); foot = B["W"][:, [i for i, k in enumerate(B["names"]) if "foot" in k or "toes" in k]].sum(1); base *= 1 + (hand + .5 * foot)[:, None] * np.array([.10, -.02, -.04]); sole = foot * F.smoothstep(-.5, -.9, n[:, 2]); base *= 1 + sole[:, None] * np.array([.25, .3, .3]); base *= 1 + .07 * np.sin(v[:, :1] * 71 + 3 * np.sin(v[:, 2:] * 53)) * np.sin(v[:, 2:] * 61 + 2 * np.sin(v[:, 1:2] * 47)) * [.5, 1, 1.1]
    c = c * w[:, None] + base * (1 - w[:, None])
    # sun on the brow, nose and cheekbones; cooler beard shadow under the hair
    for q, r, k in (((0, -.165, 1.545), (.018, .03, .022), (.14, -.02, -.05)), ((.045, -.125, 1.552), (.024, .03, .016), (.12, -.01, -.05)), ((-.045, -.125, 1.552), (.024, .03, .016), (.13, -.01, -.05)), ((0, -.135, 1.63), (.06, .03, .025), (-.04, -.05, -.05)), ((.033, -.125, 1.566), (.016, .02, .007), (-.16, -.19, -.15)), ((-.033, -.125, 1.566), (.016, .02, .007), (-.16, -.19, -.15))): c *= 1 + F.near(v, np.array(q) + [0, 0, dz], r)[:, None] * np.array(k)
    ch, li, so, _ = region(v, dz); d = np.maximum(ch, li)[:, None]; c = c * (1 - .42 * d * [.9, .95, 1]); shine = np.clip(F.near(v, (0, -.17, 1.535 + dz), (.016, .03, .03)) + .7 * F.near(v, (0, -.14, 1.625 + dz), (.05, .04, .02)) + .4 * F.near(v, (.045, -.12, 1.555 + dz), (.02, .03, .014)) + .4 * F.near(v, (-.045, -.12, 1.555 + dz), (.02, .03, .014)) + .9 * F.near(v, (0, -.15, 1.481 + dz), (.024, .02, .009)), 0, 1); return np.clip(c, 0, 1), shine


def eyes(B, rng, low=False):
    """Eyeball with a painted brown iris under a clear cornea."""
    out = []; Rm, org = B["Rm"], B["org"]; n = 26 if low else 70; m = 32 if low else 110; r = .0139
    for k, sx in (("L", 1), ("R", -1)):
        look = F.unit(np.array([-.018 * sx + .02, -1, -.025])); x = F.unit(np.cross(look, (0, 0, 1))); y = np.cross(x, look); a = np.r_[np.linspace(0, .62, n), np.linspace(.66, np.pi * .75, n // 4)]; b = np.linspace(0, 2 * np.pi, m); A, Bb = np.meshgrid(a, b, indexing="ij"); q = np.sin(A) * r; D = lambda R: (R[..., None] * (np.cos(A)[..., None] * look + np.sin(A)[..., None] * (np.cos(Bb)[..., None] * x + np.sin(Bb)[..., None] * y)))
        iris = .0058; R = np.full(A.shape, r) - .0010 * F.smoothstep(iris, iris * .75, q); f = F.grid_faces(len(a), m); V = D(R).reshape(-1, 3); j = 5 * m + 9; c = np.cross(V[f[j, 1]] - V[f[j, 0]], V[f[j, 2]] - V[f[j, 0]]); f = f if c @ V[f[j, 0]] > 0 else f[:, ::-1]  # not a face of the first ring: those have no area at the pole
        t = q / iris; rad = .5 + .5 * np.sin(Bb * 46 + 3 * np.sin(Bb * 7 + 2 * sx)) * np.sin(Bb * 29 + 5 * t); col = np.zeros(A.shape + (3,)); br = np.array([.085, .036, .014]); lt = np.array([.20, .095, .035]); g = np.clip(.25 + .55 * rad * F.smoothstep(.35, .6, t) + .25 * np.exp(-((t - .52) / .09) ** 2), 0, 1)[..., None]; col = br * (1 - g) + lt * g; col = col * (1 - .75 * F.smoothstep(.84, 1.0, t))[..., None]; col = col * F.smoothstep(.34, .39, t + .012 * rad)[..., None] + .002; wh = np.array([.30, .255, .215]) * (1 - .35 * F.smoothstep(1.1, 2.2, t)[..., None] * [.75, 1, 1.1]); vein = np.clip(np.sin(Bb * 13 + 4 * np.sin(t * 3 + Bb * 2)) - .93, 0, 1)[..., None] * 9 * F.smoothstep(1.25, 1.9, t)[..., None]; wh = wh * (1 - np.clip(vein, 0, 1) * [.05, .42, .42]); s = F.smoothstep(.97, 1.06, t)[..., None]; col = col * (1 - s) + wh * s
        pos = lambda P: (P + B["eyes"][k] + [0, .0020, 0]) @ Rm.T + org; C = D(np.full(A.shape, r + .00015) + .0011 * F.smoothstep(1.12, .2, t)).reshape(-1, 3); out.append((pos(V), f, col.reshape(-1, 3), pos(C)))
    return out


def hair_object(name, X, rad, shade, scale, off, mat):
    cu = bpy.data.hair_curves.new(name); n, p = X.shape[:2]; cu.add_curves([p] * n); cu.attributes["position"].data.foreach_set("vector", (X * scale + off).astype(np.float32).ravel()); t = np.linspace(0, 1, p); R = rad[:, None] * scale * np.interp(t, [0, .7, 1], [1, .85, .25])[None]
    a = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", R.astype(np.float32).ravel()); a = cu.attributes.new("shade", "FLOAT", "CURVE"); a.data.foreach_set("value", shade.astype(np.float32)); o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o); cu.materials.append(mat); return o


def figure(site, at, gold, seed=3, beard=26000):
    """The whole man in the world, standing at `at`, as a list of objects."""
    rng = np.random.default_rng(seed); B = posed_body(); M = mats(gold); k = GROW / core.CUBIT; off = np.array(at, float); out = []; own = lambda n: f"{NAME}_{site}_{n}"
    for (part, mat), L in garments(B, dict(np.load(SIM)), rng).items():
        P = {i: a for i, a in enumerate(L)}; V, Q, U, n = [], [], [], 0
        for v, f, uv in L: V.append(v); Q.append(f + n); U.append(F.box_uv(v, f) if uv is None else (uv[f.ravel()] if len(uv) == len(v) else uv)); n += len(v)
        V, Q, U = np.concatenate(V), np.concatenate(Q), np.concatenate(U); Q, U = F.degenerate_free(Q, U * (k if mat == "gold" else 1)); o = F.obj(own(part + "_" + mat), F.mesh(part, V * k + off, Q, U), M[mat]); out.append(o)
    c, sh = skin_tint(B); keep = F.skin_faces(B["f"], B["W"], B["names"]); keep = np.unique(np.concatenate([keep, B["f"][(B["v"][B["f"]][..., 2] < .18).all(1)]]), axis=0); ids, q = np.unique(keep, return_inverse=True); me = F.mesh("skin", B["v"][ids] * k + off, q.reshape(keep.shape)); o = F.obj(own("skin"), me, M["priest_skin"]); out.append(o)
    for n, a in (("tint", c[ids]), ("sheen", np.repeat(sh[ids, None], 3, 1))): t = me.attributes.new(n, "FLOAT_COLOR", "POINT"); t.data.foreach_set("color", np.concatenate([a, np.ones((len(a), 1))], 1).astype(np.float32).ravel())
    for i, (v, f, col, cv) in enumerate(eyes(B, rng)):
        me = F.mesh("eye", v * k + off, f); t = me.attributes.new("tint", "FLOAT_COLOR", "POINT"); t.data.foreach_set("color", np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel()); out += [F.obj(own(f"eye{i}"), me, M["priest_eye"]), F.obj(own(f"cornea{i}"), F.mesh("cornea", cv * k + off, f), M["priest_cornea"])]
    hf = B["f"][B["rest"][B["f"]][:, :, 2].min(1) > 1.36]; u, i = np.unique(hf, return_inverse=True); r, w, i = B["rest"][u], B["v"][u], i.reshape(hf.shape)
    for n, (X, rad, sd) in (("beard", strands(r, i, w, B["Rm"], B["org"], rng, beard)), ("brows", brows(r, i, B["Rm"], B["org"], B["eyes"], rng)), ("nape", nape(r, i, w, B["Rm"], B["org"], rng))): out.append(hair_object(own(n), X, rad, sd, k, off, M["priest_hair"]))
    return out


SITES = {"tab": ("tab.priest", (3.4, -13.0, 0.0)), "tmp": ("tmp.priest", (4.0, -40.0, 0.0))}
PARTS = ("tunic", "robe", "sleeve", "body", "bell", "pomegranate", "ephod", "band", "shoulderStrap", "shoulderStone", "breastpiece", "stone", "chain", "beard", "turban", "crown")
NOTES = "Garments follow Exodus 28 and 39. The breastpiece is one span (half a cubit) square; the man is 1.75 m at 0.445 m to the cubit. Stone identifications, ephod cut, pattern and letter size are not given in the text and are chosen from Iron Age finds."


def build():
    for site, (comp, at) in SITES.items():
        core.reset(); o = figure(site, at, core.shared("gold")); lo, hi = core.bounds([x for x in o if x.type == "MESH"]); print("[bounds]", site, lo.round(3), hi.round(3))
        for x in o:   # who it is and which part, for the page and for check_assets.py
            p = x.name.split("_")[2].rstrip("01"); x["component"], x["part"] = comp, {"skin": "body", "eye": "body", "cornea": "body", "brows": "beard", "nape": "beard", "collar": "robe"}.get(p, p)
        core.save_asset(f"{NAME}_{site}", o, [(comp, p) for p in PARTS], NOTES)


VIEWS = {"front": ((-2.2, -10.5, 2.6), (0, 0, 2.05), 62), "face": ((-.75, -2.6, 3.72), (0, -.18, 3.58), 85), "chest": ((-.5, -3.3, 2.95), (0, -.2, 2.72), 80), "side": ((-9, -4.0, 2.6), (0, 0, 2.05), 62), "hem": ((-1.2, -3.6, 1.0), (0, 0, .48), 62), "back": ((4.5, 9, 2.8), (0, 0, 2.05), 62), "hand": ((2.6, -2.6, 2.3), (.68, -.2, 1.95), 75), "eyes": ((-.35, -1.9, 3.72), (0, -.25, 3.70), 110)}


def shots(names, w=600, h=800, spp=32):
    import materials
    core.reset(); core.load_asset(f"{NAME}_tab", materials.get); a = np.array(SITES["tab"][1]); F.look("studio_small_08", .8, 1.2, (.05, .048, .045))
    for n in names: p, t, l = VIEWS[n]; F.view(tuple(np.array(p) + a), tuple(np.array(t) + a), l); core.render(core.SHOTS / f"fig_priest_{n}.png", w, h, spp)


def beard_ribbons(X, shade, count, width, rng, pts=6):
    """Web copy of the beard: tapered opaque tufts laid along a sample of the real strands."""
    i = rng.choice(len(X), count, replace=False); P = X[i][:, np.linspace(0, X.shape[1] - 1, pts).round().astype(int)]; T = F.unit(np.gradient(P, axis=1)); c = X[:, 0].mean(0) + [0, .05, 0]; out = F.unit(P - c); S = F.unit(np.cross(T, out)); w = (width * np.interp(np.linspace(0, 1, pts), [0, .3, .75, 1], [.55, 1, .7, .06]))[None, :, None] * rng.uniform(.7, 1.3, (count, 1, 1)); mid = P + out * width * .22; V = np.stack([P - S * w, mid, P + S * w], 2).reshape(-1, 3); a = (np.arange(count)[:, None, None] * pts + np.arange(pts - 1)[None, :, None]) * 3 + np.arange(2)[None, None]; f = np.stack([a, a + 1, a + 4, a + 3], -1).reshape(-1, 4)
    n = np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]); f = f if n @ out[0, 0] > 0 else f[:, ::-1]; g = np.repeat(np.where(shade[i] > .5, .75, .12) * rng.uniform(.7, 1.3, count) + .10, pts * 3)[:, None]; col = np.array([.020, .012, .008]) * (1 - g) + np.array([.42, .39, .35]) * g; col = col * np.tile(np.repeat(np.interp(np.linspace(0, 1, pts), [0, .5, 1], [.45, .9, 1.1]), 3) * np.tile([.75, 1.1, .75], pts), count)[:, None]; return V, f, np.clip(col, 0, 1)


def web():
    """Coarse copy: garments and skin share one 2K sheet of colour and one of relief, both baked from the full figure."""
    core.reset(); hi = figure("tab", (0, 0, 0), core.plain_material("gold")); rng = np.random.default_rng(3); B = posed_body(); sim = dict(np.load(SIM)); G = garments(B, sim, rng, True); k = GROW / core.CUBIT; zero = lambda v: np.zeros((len(v), 2))
    H = {o.name.split("tab_")[1]: o for o in hi}; part = lambda key: [F.join("x", [(a[0], a[1], zero(a[0])) for a in G[key]])[:2]]; whole = lambda n: (F.co(H[n].data) / k, F.quads(H[n].data)); outer = lambda n, nf: F.compact(whole(n)[0], whole(n)[1][:nf]); skin = F.compact(*whole("skin")); fz = skin[0][skin[1]][:, :, 2].min(1) > B["org"][2] + 1.46
    # share of triangles and of the sheet per piece: (coarse shape, triangles, weight of area, material)
    L = [("skin", (*F.compact(skin[0], skin[1][fz]),), 8200, 2.6, "priest_skin"), ("skin", F.compact(skin[0], skin[1][~fz]), 5200, 1.2, "priest_skin"), ("robe", outer("robe_priest_blue", len(sim["rf"]) * 4), 10500, .85, "priest_cloth"), ("tunic", outer("tunic_priest_linen", len(sim["tf"]) * 4), 6000, .65, "priest_cloth"), ("turban", part(("turban", "priest_turban"))[0], 4800, 1.0, "priest_cloth"), ("ephod", part(("ephod", "priest_ephod"))[0], 3400, 1.5, "priest_cloth"), ("band", part(("band", "priest_ephod"))[0], 1500, 1.6, "priest_cloth"), ("shoulderStrap", part(("shoulderStrap", "priest_ephod"))[0], 420, 1.6, "priest_cloth"), ("breastpiece", part(("breastpiece", "priest_breast"))[0], 400, 2.2, "priest_cloth"), ("crown", part(("crown", "gold"))[0], 200, 2.6, "gold")]
    V, Q, U, tags, n = [], [], [], [], 0
    for name, (v, f), t, w, m in L: v, f = F.decimate(v, f, t) if len(f) * 2 > t else (v, f); V.append(v); Q.append(f); tags.append((name, m, w))
    U = [F.unwrap(v, f) for v, f in zip(V, Q)]; ar = lambda v, f: (np.linalg.norm(np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]), axis=1) / 2).sum(); side = [np.sqrt(ar(v, f) * w ** 2 / .62) for (v, f), (_, _, w) in zip(zip(V, Q), tags)]
    # square blocks on shelves
    order = np.argsort(side)[::-1]
    for scale in np.linspace(1.2, .2, 201):
        x = y = sh = 0.; pos = {}; ok = True
        for i in order:
            a = side[i] * scale
            if x + a > 1: x = 0; y += sh; sh = 0
            pos[i] = (x, y, a); x += a; sh = max(sh, a); ok &= y + a <= 1 and a <= 1
        if ok: break
    U = [u * (pos[i][2] - .004) + [pos[i][0] + .002, pos[i][1] + .002] for i, u in enumerate(U)]; low = F.join("low", [(v * k, f, zero(v)) for v, f in zip(V, Q)])[:2]; uv = np.concatenate(U); src = [o for n_, o in H.items() if o.type == "MESH" and not n_.startswith(("eye", "cornea", "chain", "stone", "bell", "pomegranate"))]
    metal = [o for o in src if o.name.endswith("gold")]
    for o in metal: o.hide_render = True
    cloth = [o for o in src if o not in metal]; nor = F.bake(cloth + [H["crown_gold"]], low, uv, 2048, .028, why="web"); col = F.bake(cloth, low, uv, 2048, .028, "DIFFUSE", why="web")
    allv, allf = [low[0]], [low[1]]; at = 0; M = [{"name": "priest_cloth", "pbrMetallicRoughness": {"baseColorTexture": {"index": 1}, "metallicFactor": 0, "roughnessFactor": .9}, "normalTexture": {"index": 0}, "doubleSided": True}, {"name": "priest_skin", "pbrMetallicRoughness": {"baseColorTexture": {"index": 1}, "metallicFactor": 0, "roughnessFactor": .52}, "normalTexture": {"index": 0}}, {"name": "gold", "pbrMetallicRoughness": {"baseColorFactor": [.95, .66, .26, 1], "metallicFactor": 1, "roughnessFactor": .28}, "normalTexture": {"index": 0}, "doubleSided": True},
        {"name": "gold.plain", "pbrMetallicRoughness": {"baseColorFactor": [.95, .66, .26, 1], "metallicFactor": 1, "roughnessFactor": .3}}, {"name": "priest_stones", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": .12}}, {"name": "priest_hair", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": .55}, "doubleSided": True}, {"name": "priest_yarn", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": .95}}, {"name": "priest_eye", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": .06}}]; idx = {"priest_cloth": 0, "priest_skin": 1, "gold": 2}
    ao = np.clip(F.shade(low[0], low[1], None, 30, .5), .12, 1)[:, None] ** [.8, .85, .9]; P = {}
    for (name, m, _), v, u, f in zip(tags, V, U, Q):
        c = v[f].mean(1); arm = (np.abs(c[:, 0]) > .21) & (c[:, 2] > .75) if name == "tunic" else np.zeros(len(f), bool)  # the page hides a plain part only if the copy has one of that name, so the sleeves need theirs
        for n_, g in ((name, ~arm), ("sleeve", arm)):
            if g.any(): P.setdefault(n_, []).append(F.prim(v * k, f[g], u.reshape(-1, 4, 2)[g].reshape(-1, 2), ao[at:at + len(v)], idx[m], F.vnormals(v, f)))
        at += len(v)
    lin = {"yarn_blue": (.020, .046, .22), "yarn_purple": (.13, .016, .13), "yarn_scarlet": (.42, .02, .015), "priest_blue": (.016, .038, .18), "stone_shoham": (.10, .045, .025)}; lin.update({"stone_" + a: b for a, b, _ in STONES})
    for (name, m), a in G.items():
        if m.startswith("priest_e") or m in ("priest_turban", "priest_linen", "priest_breast") or (name, m) in (("crown", "gold"), ("robe", "priest_blue")): continue
        v, f = F.join("x", [(b[0], b[1], zero(b[0])) for b in a])[:2]; c = None if m == "gold" else np.tile(lin[m], (len(v), 1)); c = c if c is None or not m.startswith("yarn") else c * np.random.default_rng(1).uniform(.8, 1.15, (len(v), 1)); P.setdefault(name, []).append(F.prim(v * k, f, None, c, 3 if m == "gold" else 4 if m.startswith("stone") else 6))
    for v, f, c, _ in eyes(B, rng, True): P["skin"].append(F.prim(v * k, f, None, c, 7))
    pos_ = lambda o: (np.array([q for q in F_attr(o, "position", 3)]) / k).reshape(len(o.data.curves), -1, 3); used = sum(len(q["t"]) for a in P.values() for q in a); print("before hair", used); bx = pos_(H["beard"]); bs = F_attr(H["beard"], "shade", 1); room = 68000 - used; nb = min(1500, int((room - 3600) / 20)); v, f, c = beard_ribbons(bx, bs, nb, .0021, rng); P["beard"] = [F.prim(v * k, f, None, c, 5)]; q = pos_(H["brows"]); v, f, c = beard_ribbons(q, F_attr(H["brows"], "shade", 1), min(420, len(q)), .00030, rng, 3); P["beard"].append(F.prim(v * k, f, None, c, 5)); q = pos_(H["nape"]); v, f, c = beard_ribbons(q, F_attr(H["nape"], "shade", 1), 200, .0018, rng, 3); P["beard"].append(F.prim(v * k, f, None, c, 5))
    im = [F.fit_jpeg(nor, .84e6, 82, 50), F.fit_jpeg(col, .5e6, 82, 60)]; name = {"skin": "body", "collar": "robe"}
    for site, (comp, at) in SITES.items(): X = np.eye(4); X[:3, 3] = at; F.write_glb(f"{NAME}_{site}", P, [(n, comp, name.get(n, n), X) for n in P], M, im, 70000, tight=True)


def F_attr(o, n, w):
    d = o.data.attributes[n].data; a = np.empty(len(d) * w, np.float32); d.foreach_get("vector" if w == 3 else "value", a); return a.reshape(-1, w) if w > 1 else a


if __name__ == "__main__":
    if "sim" in sys.argv: simulate()
    if "build" in sys.argv: build()
    if "web" in sys.argv: web()
    if "shot" in sys.argv: shots([a for a in sys.argv[2:] if a in VIEWS] or ["front", "face"])
