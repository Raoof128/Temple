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
    core.reset(); o, rig, J, eyes, W, names = F.body(MIX, 1); v, f = F.co(o.data), F.quads(o.data); bpy.data.objects.remove(o)
    k = [i for i, n in enumerate(names) if any(a in n for a in ("hand", "index", "middle", "ring", "pinky", "thumb", "head"))]; soft = np.where(W[:, k].sum(1) > .3, 0., 1.)
    F.collider(F.skinned("coll", F.relax(v, f, 25, .5, soft), f, W, names, rig)); F.pose(rig, F.mirror({"upper.L": [("y", -58)], "fore.L": [("y", -6)]})); a = {b.name: b.matrix_basis.to_quaternion() for b in rig.pose.bones}
    stance(rig); b = {x.name: x.matrix_basis.to_quaternion() for x in rig.pose.bones}
    for fr in range(1, 70, 4):
        t = float(F.smoothstep(14, 66, fr))
        for x in rig.pose.bones: x.matrix_basis = a[x.name].slerp(b[x.name], t).to_matrix().to_4x4()
        bpy.context.view_layer.update(); z = F.deform(v, W, F.bone_mats(rig))[:, 2].min()
        for x in rig.pose.bones: x.keyframe_insert("rotation_quaternion", frame=fr)
        rig.location = (0, 0, -z); rig.keyframe_insert("location", frame=fr)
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
    v[:, 0] += .0011 * F.near(v, (0, -.17, 1.54 + dz), (.03, .05, .03)); push((.036, -.125, 1.600 + 0), (.02, .02, .008), (0, 0, .0008), False); return F.lids(v, eyes, 5, 1)


def turban(sk, Rm, org, rng, low=False):
    """Fine linen wound round and round: soft rolls laid at changing slants, gathered into folds along their length, closed at the crown."""
    C = np.array([0, -.040, 1.600]); out = []; place = lambda p: p @ Rm.T + org; n = 60 if low else 420
    rows = [(.024, .0165, .000, .10, .3), (.030, .0165, .004, -.13, 2.6), (.044, .0170, .006, .14, -.4), (.047, .0165, .010, -.12, 3.6), (.060, .0170, .008, .13, .5), (.066, .0170, .012, -.11, 2.7), (.080, .0170, .004, .12, .1), (.085, .0165, .006, -.13, 3.3), (.098, .0165, -.006, .11, .8), (.103, .0160, -.006, -.10, 2.2), (.114, .0155, -.020, .10, .4), (.120, .0150, -.024, -.09, 3.0), (.130, .0140, -.038, .08, .9)]
    for k, (h, r, grow, tilt, psi) in enumerate(rows):
        a = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 6.28); base = np.sqrt(np.clip(1 - np.clip(h - .045, 0, None) ** 2 / .125 ** 2, .12, 1)); ax = (.0835 + grow) * base; ay = (.1035 + grow) * base; wob = .0016 * np.sin(2 * a + rng.uniform(0, 6)) + .0010 * np.sin(5 * a + rng.uniform(0, 6))
        P = np.stack([(ax + wob) * np.sin(a), -(ay + wob) * np.cos(a) + .006, h + tilt * ax * np.cos(a - psi) * .55 + .0015 * np.sin(3 * a + rng.uniform(0, 6))], 1) + C; m = 12 if low else 144; th = np.linspace(0, 2 * np.pi, m, endpoint=False)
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

if __name__ == "__main__":
    if "sim" in sys.argv: simulate()
