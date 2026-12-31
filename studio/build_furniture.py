"""Gold furniture of both houses: ark chest and mercy seat, tables, lampstands, incense altars.

  python build_furniture.py                 writes furniture_tab and furniture_tmp (.blend, .json, .glb)
  python build_furniture.py shot all        test renders; or name views: ark0 table1 lampstand2 incense0

Each piece is modelled once at the origin, standing on z = 0 with its front (model +Z) towards -Y, then placed.
Sizes come from Exodus 25:10-40, 30:1-5 and the layout of src/model/furniture.js.
"""
import math, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import bpy, numpy as np
import core, prop_lib as P
from prop_lib import vnoise, smoothstep, n_

HB = 1 / 6; pi = math.pi
OUT = []  # (part, material, object, [matrices])


def add(part, mat, o, at=None):
    """Register a mesh. `at` lists placements (x, y, z, rz, scale); None means as built."""
    o.data.materials.clear(); o.data.materials.append(mat if not isinstance(mat, str) else core.shared(mat)); OUT.append((part, o, at or [(0, 0, 0, 0, 1)])); return o


def oil():
    m = bpy.data.materials.get("oliveOil")
    if not m:
        m = core.plain_material("oliveOil"); b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.30, .20, .022, 1); b.inputs["Roughness"].default_value = .04; b.inputs["IOR"].default_value = 1.47; b.inputs["Coat Weight"].default_value = .4
    return m


def crown(W, D, z, h, out, seed=0):
    """The gold moulding: a cavetto over a beaded wire, with a flat lip. z is its lower edge."""
    prof = [(-.004, 0), (out * .30, 0), (out * .36, h * .05), (out * .36, h * .16), (out * .22, h * .22)] + [(out * (.22 + .66 * (1 - math.cos(t))), h * (.22 + .52 * math.sin(t))) for t in np.linspace(.12, pi / 2 - .1, n_(8, 4))] + [(out * .93, h * .76), (out, h * .80), (out, h * .94), (out * .93, h), (-.004, h)]
    return [P.move(P.mould(W, D, prof, 26, .0011, seed), z=z), P.wire(P.rect(W, D, z - .012, .009, 160, wob=.0015, seed=seed), .0125, .036, "bead")]


def pole(L, r, wear_at, cap, seed=0, along="y"):
    """Acacia pole in gold sheet, not quite straight, with a turned bud at each end. Runs along Y."""
    y = np.linspace(-L / 2, L / 2, n_(40, 12)); c = np.column_stack([vnoise(np.column_stack([y * .35, y * 0, y * 0]), 1, seed) * .012, y, vnoise(np.column_stack([y * .35, y * 0 + 9, y * 0]), 1, seed) * .010])
    c[:, 0] -= np.interp(y, (-L / 2, L / 2), c[[0, -1], 0]); c[:, 2] -= np.interp(y, (-L / 2, L / 2), c[[0, -1], 2]); rr = r * (1 + .018 * vnoise(c, 1.6, seed)) * np.where(np.min(np.abs(y[:, None] - np.array(wear_at)[None]), 1) < .08, .985, 1.); k = 1 / max(r, 1e-6)
    p = [P.tube(c, rr, 26, round_ends=False)]
    for s in (-1, 1):
        q = [(r * .98, -.02), (r * 1.12, 0), (r * 1.16, .012), (r * 1.12, .024), (r * .94, .034), (r * 1.02, .06), (r * cap, .11), (r * cap * .98, .135), (r * cap * .78, .165), (r * .42, .19), (r * .12, .2), (0, .2)]
        p.append(P.move(P.lathe(q, 26, wob=lambda a, z, R: (R * (1 + .05 * smoothstep(z, .05, .11) * smoothstep(-z, -.2, -.15) * np.cos(a * 8)), z)), y=s * (L / 2 - .2), rx=-s * pi / 2))
    return P.join(p, "pole")


def ringset(R, r, axis, plate_dir, seed=0, stem=.0):
    """Cast ring with its fixing: a riveted plate and an eye that the ring passes through."""
    g = P.ring(R, r, axis, 56, 16, .16, seed); return g


# ---------------------------------------------------------------------------------------------------------- ark
def ark():
    L, W, H, foot = 2.5, 1.5, 1.5, .14; t = .040  # frame stands proud of the panels
    core_box = P.box(L - 2 * t, W - 2 * t, H - foot - .02, .01, 2, 0, (0, 0, (H + foot) / 2)); parts = [core_box]
    sx, sr = .13, .16; z0, z1 = foot, H
    def bar(w, d, h, x, y, z, s): parts.append(P.box(w, d, h, .011, 3, 10, (x, y, z), .0016, s))
    for x in (-1, 1):
        for y in (-1, 1): bar(sx, sx, z1 - z0, x * (L / 2 - sx / 2), y * (W / 2 - sx / 2), (z0 + z1) / 2, int(3 + x + 5 * y))
    for z, h in ((z0 + .09, .18), (z1 - .09, .18)):
        for s in (-1, 1): bar(L - 2 * sx + .01, t * 1.6, h, 0, s * (W / 2 - t * .8 - .0015), z, int(z * 10 + s)); bar(t * 1.6, W - 2 * sx + .01, h, s * (L / 2 - t * .8 - .0015), 0, z, int(z * 20 + s))
    xs = [-1.12 + i * 2.24 / 5 for i in range(1, 5)]; ys = [-.62 + i * 1.24 / 3 for i in range(1, 3)]; zm, hm = (z0 + z1) / 2, z1 - z0 - .355
    for s in (-1, 1):
        for x in xs: bar(.075, t * 1.5, hm + .02, x, s * (W / 2 - t * .75 - .003), zm, int(x * 9 + s))
        for y in ys: bar(t * 1.5, .075, hm + .02, s * (L / 2 - t * .75 - .003), y, zm, int(y * 9 + s))
    for x in (-1, 1):  # feet: short bracket legs under the corner posts
        for y in (-1, 1):
            prof = [(.093, .165), (.095, .12), (.082, .085), (.086, .055), (.108, .032), (.114, .012), (.108, 0), (0, 0)]
            f = P.lathe(prof[::-1], 40, wob=lambda a, z, r: (r * (np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** -.82), z)); parts.append(P.move(f, x * (L / 2 - .128), y * (W / 2 - .128), 0))
    add("chest", "gold", P.join(parts, "ark_chest"))
    # panels: raised inner border of beaded wire round a pressed rosette
    pan = []
    def panel(cx, w, face):  # face: (axis, sign)
        h = hm - .02; rows, cols = n_(52, 18), n_(26, 14); u, v = np.meshgrid(np.linspace(-w / 2, w / 2, cols + 1), np.linspace(-h / 2, h / 2, rows + 1)); r = np.hypot(u, v); a = np.arctan2(v, u); R = min(w, h) * .36
        petal = R * (.80 + .20 * np.abs(np.cos(4 * a))); z = .012 * smoothstep(petal - r, 0, .03) * (1 - .35 * smoothstep(R * .75 - r, 0, R * .6)) - .004 * np.exp(-(np.sin(4 * a) * r / .012) ** 2) * (r < petal) * (r > R * .32) + .014 * smoothstep(R * .27 - r, 0, .02) + .007 * np.exp(-((r - R * 1.18) / .008) ** 2)
        z = z + .003 * vnoise(np.stack([u, v, u * 0 + cx * 7 + face[1]], -1), 5, 3, 2); X = np.stack([u, z * 0, v], -1); X[..., 1] = -z
        o = P.surf(X, np.stack([u + cx * 3, v], -1), sharp=0); o = P.join([o, P.wire(np.array([(x, -.004, y) for x, y, _ in P.rect(w - .035, h - .035, 0, 0, 90)]), .009, .026, "bead")])
        base = t - .003
        if face[0] == "y": P.move(o, cx, (W / 2 - base) * face[1], zm, rz=0 if face[1] < 0 else pi)
        else: P.move(o, (L / 2 - base) * face[1], cx, zm, rz=pi / 2 if face[1] > 0 else -pi / 2)
        pan.append(o)
    ex = [-1.12] + xs + [1.12]; ey = [-.62] + ys + [.62]
    for s in (-1, 1):
        for a, b in zip(ex, ex[1:]): panel((a + b) / 2, b - a - .075, ("y", s))
        for a, b in zip(ey, ey[1:]): panel((a + b) / 2, b - a - .075, ("x", s))
    add("panel", "goldRelief", P.join(pan, "ark_panel"))
    add("molding", "goldRelief", P.join(crown(L, W, 1.395, .09, .045, 3), "ark_molding"))
    rp = [(x * (L / 2 + .11), y * .6, .24, 0 if x > 0 else pi, 1) for x in (-1, 1) for y in (-1, 1)]
    eye = [P.ring(.11, .028, "y", 56, 16, .2, 4), P.tube([(-.155, 0, 0), (-.125, 0, .032), (-.085, 0, .034), (-.06, 0, .0), (-.085, 0, -.034), (-.125, 0, -.032), (-.155, 0, 0)], .0135, 10), P.box(.02, .13, .17, .006, 2, 0, (-.112, 0, 0))] + [P.move(P.lathe([(0, .012), (.008, .010), (.013, .004), (.014, 0)], 12), -.104, y, z, ry=pi / 2) for y in (-.045, .045) for z in (-.062, .062)]
    add("ring", "goldRelief", P.join(eye, "ark_ring"), rp)
    add("pole", "gold", pole(9.6, .075, (-.6, .6), 1.33, 5), [(x * (L / 2 + .11), 0, .24 - .007, 0, 1) for x in (-1, 1)])
    e = .012; prof = [(-.75, 0), (-e, 0), (0, e * .7), (0, HB * .30), (-.010, HB * .34), (-.010, HB * .44), (0, HB * .48), (0, HB - e), (-e * .3, HB - e * .3), (-e, HB), (-.05, HB), (-.056, HB - .007), (-.064, HB - .007), (-.070, HB), (-.75, HB)]
    lid = P.mould(L, W, prof, 26, 0, 9); P.wobble(lid, .0022, 1.1, 8, keep=lambda v: (np.abs(np.abs(v[:, 0]) - L / 2) > .02) * (np.abs(np.abs(v[:, 1]) - W / 2) > .02) * 1. * (v[:, 2] > .1)); add("mercySeat", "gold", P.move(lid, z=H))


# -------------------------------------------------------------------------------------------------------- table
def loaf(seed):
    """Flat loaf: slapped out by hand, puffed, thick rounded rim, browned where it touched the oven wall. UVs are planar."""
    seg = n_(84, 30); R, H = .372, .091; a = np.arange(seg) * 2 * pi / seg; rnd = np.random.default_rng(seed); out = 1 + sum(rnd.uniform(.4, 1) * .030 / k ** .5 * np.cos(k * a + rnd.uniform(0, 6.28)) for k in (2, 3, 5, 7))
    q = np.linspace(0, pi / 2, n_(9, 4)); m = np.linspace(-pi / 2, 0, n_(8, 4))[1:-1]; flat = np.linspace(0, .90, n_(22, 7)); prof = [(t, .80 + .14 * np.exp(-((t - .72) / .2) ** 2)) for t in flat] + [(.90 + .10 * np.sin(k), .42 + .50 * np.cos(k)) for k in q[1:]] + [(.90 + .10 * np.cos(k), .42 + .42 * np.sin(k)) for k in m[::-1]] + [(t, .0) for t in np.linspace(.90, 0, n_(8, 3))]
    prof = np.array(prof); top = len(flat) + len(q) - 1; r = prof[:, :1] * R * out; X = np.stack([r * np.cos(a), r * np.sin(a), np.repeat(prof[:, 1:] * H, seg, 1)], -1); up = np.arange(len(prof))[:, None] < top; f = X.reshape(-1, 3); q2 = np.column_stack([f[:, :2], np.full(len(f), seed * 3.1)]); b1, b2 = [vnoise(q2, k, seed + n, 2).reshape(r.shape) for n, k in enumerate((5., 14.))]
    dim = sum(np.exp(-((X[..., 0] - u[0]) ** 2 + (X[..., 1] - u[1]) ** 2) / .0009) for u in rnd.uniform(-.24, .24, (11, 2))); t = prof[:, :1]; X[..., 2] += up * ((b1 * .011 + b2 * .006) * smoothstep(1 - t, 0, .2) - np.minimum(dim, 1) * .014)
    br = np.where(up, .36 + .30 * b1 + .26 * b2 + .24 * smoothstep(t, .6, .97) - .30 * np.minimum(dim, 1), .34 + .4 * b2); fl = np.where(up, .30 + .5 * b1 + .25 * (dim > .3), .55)
    g = lambda v: np.concatenate([v, v[:, :1]], 1); uv = np.stack([g(X[..., 0]) + seed * .37, g(X[..., 1]) + seed * .61], -1); uv += (np.maximum(0, .92 - prof[:, 1:] / 1.) * (t > .9) * .09)[..., None] * np.stack([np.cos(g(a[None])), np.sin(g(a[None]))], -1)
    o = P.surf(X, uv, True, name=f"loaf{seed}", sharp=0, attrs=None); v = P.verts(o); F = X.reshape(-1, 3); C = np.stack([br, fl, 0 * br], -1).reshape(-1, 3); P.put_attr(o, "bake", C[np.array([np.argmin(((F - k) ** 2).sum(1)) for k in v])]); v[:, 2] -= v[:, 2].min(); return P.set_verts(o, v)


def tears(n, R, h, seed):
    """Frankincense: rounded lumps of dried resin, heaped."""
    r = np.random.default_rng(seed); out = []
    for i in range(n):
        s = r.uniform(.011, .021); q = R * r.random() ** .5; a = r.uniform(0, 6.28); b = P.lathe([(0, -1), (.6, -.8), (.98, -.1), (.75, .62), (.3, .95), (0, 1)] if Q_low() else [(0, -1), (.38, -.92), (.75, -.62), (.98, -.1), (.92, .3), (.68, .7), (.3, .95), (0, 1)], 12, sharp=False); v = P.verts(b); v *= 1 + .22 * vnoise(v, 1.6, seed + i)[:, None]; P.set_verts(b, v)
        out.append(P.move(b, q * math.cos(a), q * math.sin(a), h * (1 - (q / R) ** 2) + r.uniform(0, .008), *r.uniform(0, 6, 3), (s, s * r.uniform(.6, .9), s * r.uniform(.6, .9))))
    return P.join(out, "tears")
Q_low = lambda: P.Q < .7


def table():
    L, W, H = 2., 1., 1.5; th = .09; parts = []
    parts.append(P.mould(L, W, [(-.5, -th), (-.012, -th), (-.003, -th + .006), (0, -th + .014), (0, -.012), (-.004, -.003), (-.014, 0), (-.040, 0), (-.050, -.010), (-.5, -.010)], 24, .0010, 2)); P.move(parts[0], z=H)
    for x in (-1, 1):
        for y in (-1, 1):  # leg: squared at the frame, turned below, on a pad
            sq = lambda a, z, r: (r * (1 + (np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** -.85 - 1) * smoothstep(z, .985, 1.03)), z)
            prof = [(0, 0), (.066, 0), (.074, .010), (.075, .030), (.062, .046), (.044, .062), (.041, .085), (.052, .098), (.054, .110), (.050, .122), (.040, .135), (.038, .20), (.041, .40), (.047, .66), (.053, .84), (.052, .90), (.060, .915), (.066, .930), (.060, .946), (.050, .958), (.054, .985), (.058, 1.03), (.060, 1.42)]
            parts.append(P.move(P.lathe(prof, 36, wob=sq), x * (L / 2 - .09), y * (W / 2 - .09)))
    add("frame", "gold", P.join(parts, "table_frame"))
    z0, z1 = H - th - HB, H - th; rim = [P.mould(L - .06, W - .06, [(-.042, z0), (-.002, z0), (0, z0 + .003), (0, z1), (-.042, z1)], 24, .0014, 6)]
    # a running row of pressed almond shapes on the handbreadth border
    for s in (-1, 1):
        for i in range(18): rim.append(P.move(P.lathe([(.040, 0), (.036, .004), (.022, .009), (0, .011)], 16, wob=lambda a, z, r: (r * (.55 + .45 * np.abs(np.cos(a)) ** 1.6), z)), -.86 + i * 1.72 / 17, s * (W / 2 - .031), (z0 + z1) / 2, rx=pi / 2 * (1 if s < 0 else -1), rz=0, s=(1, 1, 1)))
        for i in range(8): rim.append(P.move(P.lathe([(.040, 0), (.036, .004), (.022, .009), (0, .011)], 16, wob=lambda a, z, r: (r * (.55 + .45 * np.abs(np.cos(a)) ** 1.6), z)), s * (L / 2 - .031), -.36 + i * .72 / 7, (z0 + z1) / 2, rx=pi / 2, rz=s * pi / 2))
    add("rim", "goldRelief", P.join(rim, "table_rim"))
    add("molding", "goldRelief", P.join([P.wire(P.rect(L, W, H - .045, .006, 200, wob=.001), .019, .05, "rope", per=8), P.wire(P.rect(L - .06, W - .06, z0 + .012, .004, 200, wob=.001), .0105, .03), P.wire(P.rect(L - .06, W - .06, z1 - .014, .004, 200, wob=.001, seed=4), .0105, .03)], "table_molding"))
    r = [P.ring(.075, .02, "x", 48, 14, .2, 3), P.tube([(0, -.095, 0), (0, -.085, .020), (0, -.062, .026), (0, -.044, .0), (0, -.062, -.026), (0, -.085, -.020), (0, -.095, 0)], .0095, 10), P.move(P.lathe([(0, .014), (.03, .012), (.036, .006), (.037, 0)], 20), 0, -.098, 0, rx=-pi / 2)]
    # rings hang on the legs, facing out along +Y here
    add("ring", "goldRelief", P.join(r, "table_ring"), [(x * (L / 2 - .09), y * (W / 2 + .05), H - .36, 0 if y > 0 else pi, 1) for x in (-1, 1) for y in (-1, 1)])
    p = pole(3.8, .05, (-.91, .91), 1.32, 11); P.move(p, rz=pi / 2); add("pole", "gold", p, [(0, y * (W / 2 + .05), H - .36 - .004, 0, 1) for y in (-1, 1)])
    rr = np.random.default_rng(4); at = {k: [] for k in range(4)}
    for s in (-1, 1):
        for i in range(6): at[(i * 5 + (s > 0) * 3) % 4].append((s * .48 + rr.normal(0, .010), rr.normal(0, .012), H - .010 + i * .1045 + .001, rr.uniform(0, 6.28), 1))
    for k, a in at.items(): add("loaf", "bread", loaf(k), a)
    top = H - .010 + 6 * .1045 - .004; cup = P.lathe([(0, 0), (.040, 0), (.046, .004), (.044, .012), (.052, .020), (.082, .042), (.096, .070), (.100, .080), (.0965, .083), (.092, .078), (.077, .048), (.045, .026), (0, .022)], 48, wob=lambda a, z, r: (r * (1 + .022 * smoothstep(z, .02, .05) * np.cos(16 * a)), z)); cups = [(s * .48, 0, top, s, 1) for s in (-1, 1)]
    add("frankincenseCup", "goldRelief", cup, cups); add("frankincense", "incense", tears(34 if P.Q > .6 else 16, .062, .036, 5), [(x, y, z + .045, r, 1) for x, y, z, r, _ in cups])
    body = [(0, 0), (.044, 0), (.050, .005), (.048, .014), (.034, .024), (.034, .032), (.062, .062), (.083, .100), (.086, .124), (.074, .156), (.048, .184), (.040, .204), (.043, .230), (.054, .252), (.057, .259), (.052, .260), (.040, .232), (.034, .205), (.030, .18), (0, .17)]
    lip = lambda a, z, r: (r * (1 + .38 * smoothstep(z, .225, .26) * np.exp(-((np.cos(a) - 1) / .22) ** 2)), z + .012 * smoothstep(z, .235, .26) * np.exp(-((np.cos(a) - 1) / .22) ** 2))
    flag = [P.lathe(body, 48, wob=lip), P.tube(P.spline([(-.048, 0, .238), (-.088, 0, .246), (-.118, 0, .205), (-.112, 0, .150), (-.078, 0, .118)], 22), np.interp(np.linspace(0, 1, 23), (0, .5, 1), (.011, .0085, .012)), 12), P.wire(np.column_stack([.0355 * np.cos(np.arange(40) * pi / 20), .0355 * np.sin(np.arange(40) * pi / 20), np.full(40, .030)]), .005, .016)]
    add("vessel", "goldRelief", P.join(flag, "flagon"), [(0.01, -.385, H - .010, .6, 1), (-.01, .385, H - .010, 2.7, 1)])
    ladle = [P.lathe([(0, 0), (.022, .001), (.040, .010), (.049, .026), (.051, .034), (.048, .035), (.037, .014), (0, .006)], 40), P.tube(P.spline([(.046, 0, .031), (.10, 0, .044), (.17, 0, .034), (.235, 0, .040), (.262, 0, .060)], 20), np.interp(np.linspace(0, 1, 21), (0, .3, .9, 1), (.010, .006, .008, .010)), 10)]
    add("vessel", "goldRelief", P.move(P.join(ladle, "ladle"), 0, 0, 0), [(.0, -.10, H - .010, pi / 2 + .04, 1)])


# ---------------------------------------------------------------------------------------------------- lampstand
def almond_cup():
    """Calyx of an almond blossom, unit height: swelling base, five lobes at the lip, a rib up each lobe."""
    prof = [(0, 0), (.15, 0), (.175, .03), (.165, .07), (.20, .16), (.30, .30), (.395, .46), (.445, .62), (.475, .78), (.53, .92), (.575, 1.0), (.560, 1.012), (.535, .985), (.455, .80), (.40, .62), (.28, .40), (0, .34)]
    def w(a, z, r):
        k = smoothstep(z, .35, 1.); lobe = np.abs(np.cos(2.5 * a)); rib = np.exp(-(np.sin(2.5 * a) / .16) ** 2) * smoothstep(z, .05, .25); notch = np.exp(-(np.cos(2.5 * a) / .22) ** 2)
        return r * (1 - .10 * k * notch + .05 * rib * (r > .2)), z - .13 * k ** 3 * notch
    return P.lathe(prof, 60, wob=w, name="almond_cup", sharp=60)

def bud():
    """Kaphtor: a swelling almond knop with shallow gadroons between two collars, unit height."""
    prof = [(0, 0), (.21, 0), (.25, .03), (.25, .07), (.20, .10), (.27, .16), (.41, .28), (.49, .42), (.50, .54), (.45, .70), (.33, .84), (.21, .905), (.245, .935), (.25, .97), (.21, 1.), (0, 1.)]
    return P.lathe(prof, 64, wob=lambda a, z, r: (r * (1 - .075 * smoothstep(z, .12, .3) * smoothstep(-z, -.88, -.70) * np.abs(np.cos(4 * a)) ** 3), z), name="bud", sharp=60)

def flower():
    """Open blossom, unit height: five broad notched petals over five narrow sepals, cupped upward."""
    parts = [P.lathe([(0, 0), (.17, 0), (.20, .05), (.19, .12), (.27, .32), (.30, .46), (.24, .55), (.17, .60), (0, .60)], 32)]
    def petal(L, W, z0, lift, notch, th, rot):
        nu, nv = n_(12, 6), n_(12, 5); s, t = np.meshgrid(np.linspace(-1, 1, nu + 1), np.linspace(0, 1, nv + 1)); w = W * (np.sin(np.clip(t * 1.04, 0, 1) ** .72 * pi * .86 + .16)) ; end = 1 - notch * np.exp(-(s / .30) ** 2) - .16 * s ** 2
        rad = .20 + (L - .20) * t * (1 - (1 - end) * t ** 3); y = s * w * .5; z = z0 + lift * t ** 1.5 + .13 * (s ** 2) * t ** .7 * W - .02 * np.exp(-(s / .16) ** 2) * t * (1 - t) * 4 - .05 * smoothstep(t, .8, 1.); X = np.stack([rad, y, z], -1); under = X - [0, 0, th] * np.ones_like(X); under[..., 2] -= th * .5 * (1 - t)
        full = np.concatenate([X, under[::-1]]); uv = np.stack(np.meshgrid(np.linspace(0, W, nu + 1), np.linspace(0, 2 * L, len(full) + 1)), -1); o = P.surf(full, uv, False, True, sharp=60)
        # close the two side edges
        bm = P.bmesh.new(); bm.from_mesh(o.data); P.bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0); bm.to_mesh(o.data); bm.free(); return P.move(o, rz=rot)
    for i in range(5): parts.append(petal(.66, .60, .52, .40, .13, .030, i * 2 * pi / 5)); parts.append(petal(.52, .20, .40, .10, 0, .026, (i + .5) * 2 * pi / 5))
    for i in range(9): a = i * 2.4; r = .035 + .012 * i; parts.append(P.tube([(r * math.cos(a), r * math.sin(a), .57), (r * 1.5 * math.cos(a), r * 1.5 * math.sin(a), .72), (r * 1.9 * math.cos(a), r * 1.9 * math.sin(a), .80)], (.012, .011, .021), 6))
    o = P.join(parts, "flower"); v = P.verts(o); v[:, 2] = (v[:, 2] - v[:, 2].min()) / np.ptp(v[:, 2]); return P.set_verts(o, v)

def lamp():
    """Saucer lamp with the rim pinched into a spout towards -Y, plus oil, wick and flame."""
    r0 = .128
    def pinch(a, z, r):
        f = np.cos(a + pi / 2); s = smoothstep(f, .72, 1.); k = smoothstep(z, .010, .05); side = smoothstep(f, .35, .80) * (1 - s); return r * (1 + .62 * s * k - .13 * side * k), z + .014 * k * smoothstep(f, .2, .8) + .006 * k * side
    prof = [(0, 0), (.062, 0), (.074, .004), (.092, .018), (.112, .038), (.124, .056), (.129, .066), (.1275, .0695), (.1235, .066), (.114, .046), (.092, .026), (.06, .013), (0, .011)]; body = P.lathe(prof, 72, wob=pinch, name="lamp")
    def inside(a):
        """Radius of the bowl's inner wall at the height of the oil. The spout lifts the wall, so oil cut to the unlifted bowl came out through it as a dark line."""
        z = np.linspace(.013, .066, 200); r = np.interp(z, (.013, .026, .046, .066), (.06, .092, .114, .1235)); q = [pinch(t, z, r) for t in np.atleast_1d(a).ravel()]; return np.array([np.interp(.0405, h, w) for w, h in q]).reshape(np.shape(a))
    oilv = P.lathe([(0, .0405), (.105, .0405), (.1075, .0418)], 72, wob=lambda a, z, r: (r / .105 * inside(a) * .985, z), name="oil")
    w = P.spline([(.01, .02, .038), (.004, -.06, .036), (.0, -.13, .046), (.0, -.178, .066), (.001, -.196, .083)], 24); s = np.linspace(0, 1, 25); wick = P.tube(w, .0085, 12, prof=lambda a, q, r: r * (1 + .18 * np.cos(3 * a + q * 160)), name="wick")
    return body, oilv, wick

def flame(h=.115, r=.0165, seed=0, lean=0.):
    z = np.linspace(0, 1, n_(26, 12)); q = np.interp(z, (0, .08, .22, .36, .55, .75, .9, 1), (.35, .72, 1., .98, .70, .36, .13, .0)); o = P.lathe(np.column_stack([q * r, z * h]), 20, sharp=False, name="flame"); v = P.verts(o); t = v[:, 2] / h; v[:, 0] += (lean * t ** 2 + .10 * r * np.sin(t * 7 + seed) * t); v[:, 1] += .16 * r * np.sin(t * 5 + seed * 2) * t; P.set_verts(o, v); P.put_attr(o, "flame", np.stack([t, .75 - .1 * t, 0 * t], 1)); return o

def lampstand():
    h, r = HB, .055; X = [v * h for v in (0, 2.6, 5.2, 7.8)]; top = 14.4; st = []
    # foot: six-sided, stepped, rising into the shaft, all from the one talent
    hexa = lambda a, z, R: (R * (1 + (np.cos(pi / 6) / np.cos((a % (pi / 3)) - pi / 6) - 1) * 1.0 * smoothstep(-z, -1.55 * h, -.7 * h)), z)
    prof = [(0, 0), (2.50, 0), (2.60, .05), (2.60, .22), (2.52, .30), (2.36, .34), (2.30, .40), (2.30, .50), (2.20, .56), (1.96, .60), (1.72, .70), (1.38, .92), (1.06, 1.20), (.80, 1.48), (.60, 1.72), (.46, 1.92), (.42, 2.05), (.38, 2.3)]
    st.append(P.lathe([(a * h, b * h) for a, b in prof], 72, wob=hexa)); z = np.linspace(1.9 * h, 18 * h, n_(70, 24)); wn = lambda q, s: np.stack([vnoise(q, 2.2, s + k) for k in range(3)], 1) * .0024
    c = np.column_stack([0 * z, 0 * z, z]); fac = lambda a, s, R: R * (1 + .014 * vnoise(np.stack([np.cos(a) * 1.2, np.sin(a) * 1.2, s * 7 + 0 * a], -1), 1.6, 3, 2)); st.append(P.tube(c + wn(c, 1) * [1, 1, 0], np.interp(z, (0, 6 * h, 18 * h), (r * 1.25, r * 1.08, r)), 24, prof=fac, round_ends=False))
    cups, buds, fl = [(0, 0, 5 * h, .3, .45 * h)], [(0, 0, 5.4 * h, 0, .35 * h)], [(0, 0, 2 * h, 0, h), (0, 0, 5.7 * h, .4, .35 * h)]; rr = np.random.default_rng(2)
    for y, k in ((8, 3), (10, 2), (12, 1)):
        buds.append((0, 0, y * h, k * .4, h))
        for s in (-1, 1):
            y0, y1 = (y + .5) * h, top * h; a = np.linspace(0, pi / 2, n_(34, 14)); q = np.column_stack([s * X[k] * np.sin(a), 0 * a, y1 - (y1 - y0) * np.cos(a)]); zz = np.linspace(y1, 18 * h, n_(14, 6))[1:]; q = np.concatenate([q, np.column_stack([0 * zz + s * X[k], 0 * zz, zz])]); sc = smoothstep(np.arange(len(q)) / len(q), 0, .1); q += wn(q, 10 + k + s) * [1, 1, .6] * sc[:, None]
            st.append(P.tube(q, r * .85 * np.interp(np.linspace(0, 1, len(q)), (0, .12, 1), (1.16, 1.02, .95)), 22, prof=fac, round_ends=False))
    heads = [0] + X[1:] + [-x for x in X[1:]]
    for x in heads:
        for i in range(3): cups.append((x, 0, (top + i * .8) * h, rr.uniform(0, 6), .8 * h))
        buds.append((x, 0, (top + 2.4) * h, rr.uniform(0, 6), .6 * h)); fl.append((x, 0, (top + 3) * h, rr.uniform(0, 6), .6 * h))
    add("stand", "gold", P.join(st, "lampstand")); add("cup", "goldRelief", almond_cup(), cups); add("bud", "goldRelief", bud(), buds); add("flower", "goldRelief", flower(), fl)
    assert (len(cups), len(buds), len(fl), len(heads)) == (22, 11, 9, 7)
    body, ol, wick = lamp(); at = [(x, 0, 18 * h, rr.normal(0, .05), 1) for x in heads]; add("lamp", "gold", body, at); add("oil", oil(), ol, at); add("wick", "dark", wick, at)
    for k in range(3): add("flame", "flame", P.move(flame(.105 + .012 * k, .016, k, (.006, -.004, .001)[k]), 0, -.193, .078), at[k::3])


# ------------------------------------------------------------------------------------------------ incense altar
def coals(n, R, s0, s1, seed, squash=.8):
    """Broken charcoal: angular lumps, hot inside the heap. `heat` drives the ember shader."""
    r = np.random.default_rng(seed); out = []
    for i in range(n):
        q = R * r.random() ** .55; a = r.uniform(0, 6.28); s = r.uniform(s0, s1); b = P.box(1, 1, 1, .16, 1, 2 if P.Q > .6 else 0); v = P.verts(b); v *= 1 + .34 * vnoise(v, 1.5, seed + i, 2)[:, None]; P.set_verts(b, v); hot = np.clip(1.05 - (q / R) ** 1.5 * .8 + r.normal(0, .12), 0, 1); P.put_attr(b, "heat", np.repeat([[hot, 0, 0]], len(v), 0)); P.smooth(b, 28); P.cube_uv(b)
        z = (1 - (q / R) ** 1.7) * R * .30 * squash + s * .3; out.append(P.move(b, q * math.cos(a), q * math.sin(a), z + r.uniform(-.2, .3) * s, *r.uniform(0, 6, 3), (s, s * r.uniform(.6, 1.), s * r.uniform(.5, .8))))
    return P.join(out, "coals")

def incense_altar():
    H = 2.; parts = []; t = .026
    parts.append(P.box(1 - 2 * t, 1 - 2 * t, H - .06, .006, 2, 0, (0, 0, H / 2)))
    def bar(w, d, h, x, y, z, s): parts.append(P.box(w, d, h, .009, 3, 10, (x, y, z), .0012, s))
    for x in (-1, 1):
        for y in (-1, 1): bar(.11, .11, H - .03, x * .445, y * .445, H / 2 - .005, int(x + 3 * y + 5))
    for z, h in ((.12, .24), (1.0, .10), (1.86, .20)):
        for s in (-1, 1): bar(.80, t * 1.8, h, 0, s * (.5 - t * .9 - .001), z, int(z * 7 + s + 2)); bar(t * 1.8, .80, h, s * (.5 - t * .9 - .001), 0, z, int(z * 9 + s + 2))
    # top: raised border round a shallow hearth, cut from the same sheet
    parts.append(P.mould(1., 1., [(-.02, H - .05), (-.002, H - .05), (0, H - .046), (0, H - .010), (-.003, H - .003), (-.010, H), (-.150, H), (-.158, H - .004), (-.166, H - .020), (-.180, H - .046), (-.20, H - .052), (-.5, H - .052)], 20, .0010, 4, closed=False))
    add("body", "gold", P.join(parts, "incense_body"))
    add("molding", "goldRelief", P.join(crown(1, 1, 1.86, .08, .04, 8) + crown(1.02, 1.02, .05, .06, .03, 9), "incense_molding"))
    # horns: the corner of the altar drawn up, square at the root, outer faces nearly flush
    k = n_(20, 9); t_ = np.linspace(0, 1, k); X = []; m = n_(8, 4)
    for t in t_:
        w = .062 + .150 * (1 - t) ** 1.15 + .035 * np.exp(-t / .04); lean = .020 * t ** 2; e = .47 + 0 * t + lean; c0 = e - w; s = np.linspace(-1, 1, m * 2, endpoint=False); sq = [(u, -1) for u in s] + [(1, u) for u in s] + [(-u, 1) for u in s] + [(-1, -u) for u in s]; rn = .20 + .55 * t
        q = np.array(sq); n = np.linalg.norm(q, axis=1)[:, None]; q = q * (1 - rn) + q / n * rn; X.append(np.column_stack([c0 + w / 2 + q[:, 0] * w / 2, c0 + w / 2 + q[:, 1] * w / 2, np.full(len(q), H - .012 + .268 * (t if t < 1 else 1.))]))
    X = np.array(X); tip = X[-1].mean(0); X = np.concatenate([X, [tip + (X[-1] - tip) * f + [0, 0, d] for f, d in ((.72, .004), (.3, .006))]]); per = np.linspace(0, .9, X.shape[1] + 1); horn = P.surf(X, np.stack(np.meshgrid(per, np.linspace(0, .3, len(X))), -1), True, cap=(False, True), sharp=50, name="horn"); P.wobble(horn, .002, 5, 3)
    add("horn", "goldRelief", horn, [(0, 0, 0, a * pi / 2, 1) for a in range(4)])
    rg = [P.ring(.09, .024, "y", 48, 14, .2, 6), P.tube([(-.118, 0, 0), (-.100, 0, .026), (-.072, 0, .030), (-.050, 0, .0), (-.072, 0, -.030), (-.100, 0, -.026), (-.118, 0, 0)], .011, 10), P.move(P.lathe([(0, .016), (.038, .014), (.047, .007), (.049, 0)], 24), -.082, 0, 0, ry=pi / 2)]
    add("ring", "goldRelief", P.join(rg, "incense_ring"), [(x * .58, 0, 1.72, 0 if x > 0 else pi, 1) for x in (-1, 1)])
    add("pole", "gold", pole(3., .05, (0,), 1.32, 21), [(x * .58, 0, 1.72 - .0155, 0, 1) for x in (-1, 1)])
    bed = P.lathe([(0, .030), (.10, .034), (.18, .026), (.25, .010), (.29, 0)], 48, sharp=False); v = P.verts(bed); v[:, 2] += vnoise(v, 14, 2, 3) * .012 * (v[:, 2] > .004); P.set_verts(bed, v); add("ash", "ash", P.move(bed, z=H - .053))
    add("incense", "ember", P.move(coals(70 if P.Q > .6 else 34, .215, .038, .072, 3), z=H - .035)); add("incenseGrains", "incense", P.move(tears(26 if P.Q > .6 else 10, .10, .03, 9), z=H + .030))


# -------------------------------------------------------------------------------------------------- placement
PIECES = {"ark": ark, "table": table, "lampstand": lampstand, "incense": incense_altar}
F = 3.02; ZS = (6, 13, 20, 27, 34)
PLACE = {"furniture_tab": {"tab.ark": ("ark", [(0, 25, 0, 0)]), "tab.table": ("table", [(2.9, 14.5, 0, pi / 2)]), "tab.lampstand": ("lampstand", [(-2.9, 14.5, 0, pi / 2)]), "tab.incense": ("incense", [(0, 17.6, 0, 0)])},
         "furniture_tmp": {"tmp.ark": ("ark", [(0, 51, F, 0)]), "tmp.tables": ("table", [(s * 8.3, y, F, pi / 2) for y in ZS for s in (-1, 1)]), "tmp.lampstands": ("lampstand", [(s * 5.6, y, F, -s * pi / 2) for y in ZS for s in (-1, 1)]), "tmp.incense": ("incense", [(0, 36.8, F, 0)])}}
from mathutils import Matrix
TRS = lambda x, y, z, r, s=1.: Matrix.Translation((x, y, z)) @ Matrix.Rotation(r, 4, "Z") @ Matrix.Scale(s, 4)

def build(piece):
    OUT.clear(); PIECES[piece](); return list(OUT)

def place(items, component, where):
    objs = []
    for part, o, at in items:
        for i, w in enumerate(where):
            for j, a in enumerate(at):
                q = o if i + j == 0 else P.link(bpy.data.objects.new(o.name, o.data)); q.matrix_world = TRS(*w) @ TRS(*a); q.name = f"{component}.{part}"; q["component"], q["part"] = component, part; objs.append(q)
    return objs

REPLACES = {"ark": ("chest", "molding", "panel", "ring", "pole", "mercySeat"), "table": ("frame", "rim", "molding", "ring", "pole", "loaf", "frankincenseCup", "vessel"), "lampstand": ("stand", "cup", "bud", "flower", "lamp", "flame"), "incense": ("body", "molding", "horn", "ring", "pole", "incense")}

def make(asset):
    for web in (False, True):
        core.reset(); P.Q = .42 if web else 1.; objs = []; rep = []
        for comp, (piece, where) in PLACE[asset].items(): objs += place(build(piece), comp, where); rep += [(comp, p) for p in REPLACES[piece]]
        if web: P.web_glb(core.ROOT.parent / "public/assets" / f"{asset}.glb", objs)
        else:
            for o in list(bpy.context.scene.collection.objects): bpy.context.scene.collection.objects.unlink(o)
            core.save_asset(asset, objs, rep, "Ark poles are 9.6 long (the text gives no length) so that they stay inside a room 10 deep. The Ark panels are taller than the marker panels and the flagons have handles, both deliberate. Extra parts beyond the model: oil, wick, frankincense, ash, incenseGrains. Oil lamp flames are life size (about 5 cm), smaller than the model's markers."); print(asset, len(objs), "objects", sum(P.tris(o) for o in {o.data.name: o for o in objs}.values()), "unique triangles")


# ------------------------------------------------------------------------------------------------------- shots
VIEWS = {"ark": [((2.6, 2.6, 3.6), (0, .8, 0), 50), ((1.75, 1.15, 1.75), (1.05, .85, .5), 60), ((-3.4, 1.1, 2.2), (-.6, .8, 0), 45)],
         "table": [((1.9, 2.6, 2.7), (0, 1.3, 0), 50), ((.95, 2.35, 1.25), (.3, 1.8, 0), 60), ((-2.1, 1.0, 1.7), (-.5, .95, .3), 45)],
         "lampstand": [((1.1, 2.4, 5.4), (0, 1.58, 0), 40), ((.55, 3.15, 1.45), (.1, 2.85, 0), 70), ((-1.1, .9, 1.7), (0, .75, 0), 50)],
         "incense": [((1.6, 2.7, 2.7), (0, 1.15, 0), 50), ((.75, 2.75, 1.0), (.05, 2.02, 0), 60), ((-1.3, 1.6, 1.5), (-.4, 1.5, .1), 55)]}

def interior(light="lamp"):
    """Dim gold-lined room so the metal has something true to reflect."""
    import materials as M, sky
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[1].default_value = 0
    for (x, y, rz) in ((0, 5, 0), (5, 0, pi / 2), (-5, 0, pi / 2)): o = P.box(10, .1, 10, .01); o.data.materials.append(M.get("goldWall")); P.move(o, x, y, 5, rz=rz)
    for z, m in ((-.05, "stoneDark"), (10, "linen")): o = P.box(14, 14, .1); o.data.materials.append(M.get(m)); P.move(o, z=z)
    cur = P.box(10, .05, 10); cur.data.materials.append(M.get("linen")); P.move(cur, 0, -6, 5)
    def lampl(x, y, z, e, soft, T):
        l = bpy.data.lights.new("l", "POINT"); l.energy = e; l.shadow_soft_size = soft; l.use_nodes = True; b = l.node_tree.nodes.new("ShaderNodeBlackbody"); b.inputs[0].default_value = T; l.node_tree.links.new(b.outputs[0], l.node_tree.nodes["Emission"].inputs[0]); o = P.link(bpy.data.objects.new("l", l)); o.location = (x, y, z)
    for i in range(7): lampl(-3.6, -2.6 + i * .45, 3.1, 14, .035, sky.LAMP)
    a = bpy.data.lights.new("door", "AREA"); a.size = 3; a.size_y = 5; a.shape = "RECTANGLE"; a.energy = 60; a.color = (.75, .85, 1.); o = P.link(bpy.data.objects.new("door", a)); o.location = (2.5, -5.6, 4); o.rotation_euler = (pi / 2, 0, .25); s.view_settings.exposure = 1.1; s.view_settings.use_white_balance = True; s.view_settings.white_balance_temperature, s.view_settings.white_balance_tint = sky.BALANCE

AT = {"ark": (-3.0, 1.6), "lampstand": (.45, 2.2), "table": (3.3, 1.2), "incense": (.5, -1.0)}  # all four share one room, so one scene serves every view
def shot(names, spp=32, w=800, h=540):
    """names: "all", or views such as ark0 table1."""
    import materials as M
    core.reset(); P.Q = 1.; objs = []; k = 0; views = [(a, i) for i in range(3) for a in AT] if names == ["all"] else [(n[:-1], int(n[-1])) for n in names]
    for a in {v[0] for v in views} if "wide0" not in names else AT: objs += place(build(a), a, [(*AT[a], 0, 0)])
    for o in objs:
        for sl in o.material_slots:
            if sl.material.get("shared"): sl.material = M.get(sl.material.name.split(".")[0])
    interior()
    for a, i in views:
        if a == "wide": core.camera((0, 2.9, 7.2 + 5.5), (0, 1.35, -1), 38)
        else: (x, y), (p, t, lens) = AT[a], VIEWS[a][i]; core.camera((p[0] + x, p[1], p[2] - y), (t[0] + x, t[1], t[2] - y), lens)
        core.render(core.SHOTS / f"furn_{a}_{i}.png", w, h, spp)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "shot": shot(sys.argv[2:])
    else:
        for a in sys.argv[1:] or PLACE: make(a)
