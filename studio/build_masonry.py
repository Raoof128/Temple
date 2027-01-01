"""masonry: the Temple's stonework as separate dressed blocks (1 Kings 6:4-10, 6:36, 7:9-12).

Every wall is laid out in courses round its real openings: outer and inner faces of separate stones, corners bonded by
alternating courses, single stones over the openings. Blocks are instances of modelled variants (worn arrises, chips, saw and
chisel finish or drafted margins), stretched by at most a few per cent to the size each place needs.

  python build_masonry.py [build] [web] [check] [shots name,name]
"""
import json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
import core, sky, terrain_lib as tl
from terrain_lib import smooth, lerp

NAME = "masonry"; P = 3.0; JOINT = .011
REPLACES = [("tmp.walls", p) for p in ("southWall", "northWall", "westWall", "eastWall")] + [("tmp.podium", "platform"), ("tmp.podium", "step"), ("tmp.chambers", "outerWall"), ("tmp.porch", "sideWall"), ("tmp.porch", "front"), ("tmp.porch", "cornice"), ("tmp.ramp", "ramp"), ("tmp.windows", "frame"), ("tmp.windows", "lattice")] + [("tmp.court", p) for p in ("course1", "course2", "course3", "cedarCourse", "paving", "gateTower", "gateLeaf")]
LAYER = {"tmp.walls": 4, "tmp.windows": 4, "tmp.porch": 4, "tmp.chambers": 3}
rng = np.random.default_rng(6)


# ---- one block -----------------------------------------------------------------------------
def noise3(p, f, seed):
    a, b = tl.gnoise(p[:, 0] * f + p[:, 2] * f * .73 + seed, p[:, 1] * f - p[:, 2] * f * .61, seed), tl.gnoise(p[:, 1] * f + p[:, 2] * f * .9, p[:, 0] * f * .8 - p[:, 2] * f * .4 + seed * 1.3, seed + 5); return (a + b) * .5


def block_mesh(size, seed, finish="saw", res=.075, wear=None, open_back=False):
    """A dressed stone centred on the origin. size = length (x), depth (y), height (z). finish: saw, boss, slab, plain."""
    g = np.random.default_rng(seed); h = np.array(size, float) / 2; faces = []; pts = []; base = 0
    marks = lambda L: np.unique(np.concatenate([np.linspace(-L, L, max(2, int(round(2 * L / res)) + 1)), [-L + d for d in (.004, .015, .035, .07)], [L - d for d in (.004, .015, .035, .07)]]))
    ax = [marks(v) for v in h]
    for a in range(3):
        u, v = (a + 1) % 3, (a + 2) % 3
        for s in (-1, 1):
            if open_back and a == 1 and s == 1: continue
            U, V = np.meshgrid(ax[u], ax[v], indexing="ij"); q = np.empty(U.shape + (3,)); q[..., a] = s * h[a]; q[..., u] = U; q[..., v] = V; i = np.arange(U.size).reshape(U.shape) + base; f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); faces.append(f if s > 0 else f[:, ::-1]); pts.append(q.reshape(-1, 3)); base += U.size
    p = np.concatenate(pts); f = np.concatenate(faces); _, first, inv = np.unique(np.round(p * 1e5).astype(np.int64), axis=0, return_index=True, return_inverse=True); p, f = p[first], inv.ravel()[f]
    d = h - np.abs(p); srt = np.sort(d, 1); edge = srt[:, 1]  # distance to the nearest arris along the face
    # arrises: tight where sheltered, rounded where knocked, a few real spalls
    r = {"saw": .019, "boss": .024, "slab": .024, "plain": .012}[finish] * (1 + .9 * np.clip(noise3(p, 1.9, seed) * 1.6, -.6, 1.5)); r += (.004 if finish == 'plain' else .022) * np.clip(noise3(p, 6, seed + 3) - .05, 0, 1)
    for _ in range(g.integers(2, 5) if finish == 'plain' else g.integers(5, 13)):  # spalls sit on an edge or corner
        c = g.uniform(-1, 1, 3) * h; k = g.permutation(3)[:2]; c[k] = np.sign(c[k]) * h[k]; R = .05 + .24 * g.random() ** 2.2; R = R * (1.4 if finish in ("slab", "boss") else 1); dd = np.linalg.norm((p - c) * g.uniform(.7, 1.4, 3), axis=1) / R; r = np.maximum(r, R * .42 * smooth(1.15, .25, dd + noise3(p, 7, seed + 9) * .35))
    r = np.minimum(r, h.min() * .8)[:, None]; core_ = np.clip(p, -(h - r), h - r); o = p - core_; L = np.linalg.norm(o, axis=1, keepdims=True); q = core_ + o / np.maximum(L, 1e-9) * np.minimum(L, r); chip = np.linalg.norm(q - p, axis=1)
    n = np.zeros_like(p); k = d.argmin(1); n[np.arange(len(p)), k] = np.sign(p[np.arange(len(p)), k]); flat = smooth(.0, .06, edge)
    m = {"saw": .13, "boss": .17, "slab": 9, "plain": 9}[finish] * (1 + .12 * noise3(p, .9, seed + 11)); inb = smooth(m - .012, m + .012, edge) * (k != 2)
    if finish == "saw": rel = inb * (.004 + .010 * g.random()) + noise3(p, .55, seed + 1) * .016 + noise3(p, 2.1, seed + 6) * .007 + noise3(p, 6, seed + 2) * .003
    elif finish == "boss": rough = noise3(p, 1.5, seed + 1) * .5 + noise3(p, 3.7, seed + 2) * .32 + noise3(p, 9, seed + 4) * .16; rel = inb * (.030 + .020 * g.random() + rough * .040) * smooth(m, m + .16, edge) + noise3(p, 5, seed + 2) * .002
    elif finish == "slab": rel = noise3(p, .7, seed + 1) * .010 + noise3(p, 3.2, seed + 2) * .004; rel -= .018 * smooth(.35, 0, edge) * (k == 2) * (.4 + .6 * g.random())
    else: rel = noise3(p, .8, seed + 1) * .006 + noise3(p, 5, seed + 2) * .003
    for _ in range(g.integers(1, 7) if finish != "plain" else 0):  # shallow scars on the face
        c = g.uniform(-.85, .85, 3) * h; dd = np.linalg.norm((p - c) * [1, .0, 1.3] if finish != "slab" else (p - c) * [1, 1.2, 0], axis=1); R = g.uniform(.05, .16); rel = rel - .012 * smooth(R, R * .3, dd + noise3(p, 6, seed + 13) * R * .5)
    q = q + n * (rel * flat)[:, None]
    if wear is not None: q = wear(q, n, flat)
    me = tl.poly_mesh("block", q, f); tl.attribute(me, "edge", np.clip(edge, 0, 1)); tl.attribute(me, "chip", np.clip(chip / .02, 0, 1)); tl.attribute(me, "boss", (inb if finish == "boss" else np.zeros(len(p)))); return me


# ---- instanced variants --------------------------------------------------------------------
CLASSES = {  # finish: nominal (length, depth, height), number of variants
    "saw": [((1.25, 1.4, 1.2), 7), ((1.9, 1.4, 1.2), 8), ((2.7, 1.4, 1.2), 8), ((3.7, 1.4, 1.2), 6)],
    "boss": [((1.5, 1.5, 1.6), 6), ((2.4, 1.5, 1.6), 7), ((3.4, 1.5, 1.6), 7), ((4.8, 1.5, 1.6), 5), ((8.0, 1.5, 1.5), 3), ((10.0, 1.5, 1.5), 3)],
    "slab": [((1.7, 1.7, .32), 7), ((2.4, 1.9, .32), 9), ((3.3, 2.0, .32), 7)]}


class Yard:
    """Collects placements per (component, part) and turns each into one instancing object."""
    def __init__(self): self.sources = {}; self.items = {}; self.unique = {}; self.cores = {}; self.late = {}; self.corners = []
    def add(self, key, c, size, finish="saw", rot=(0, 0, 0)): self.items.setdefault(key, []).append((np.array(c, float), np.array(size, float), finish, rot))
    def core(self, key, lo, hi): self.cores.setdefault(key, []).append((np.array(lo, float), np.array(hi, float)))
    def one(self, key, me, mat): self.unique.setdefault(key, []).append((me, mat))


def pick(finish, size, sources, mats):
    best = min(range(len(CLASSES[finish])), key=lambda i: abs(math.log(size[0] / CLASSES[finish][i][0][0])) + .5 * abs(math.log(size[1] / CLASSES[finish][i][0][1])))
    nom, k = CLASSES[finish][best]; v = int(rng.integers(k)); key = (finish, best, v)
    if key not in sources: me = block_mesh(nom, 100 + best * 31 + v * 7 + len(finish) * 1000, finish, res=.085 if finish != "slab" else .10); me.materials.append(mats[finish]); sources[key] = me
    return key, np.array(nom)


# ---- laying courses ------------------------------------------------------------------------
def joints_for(a, b, lo, hi, prev, fixed=()):
    """Cut a..b into stones of lo..hi length whose joints miss those of the course below."""
    best = None
    for _ in range(14):
        c = [a]
        while b - c[-1] > hi: c.append(c[-1] + rng.uniform(lo, min(hi, b - c[-1] - lo * .75) if b - c[-1] - lo * .75 > lo else lo))
        if len(c) > 1 and b - c[-1] < lo * .6: c.pop()
        c.append(b); score = min((abs(x - y) for x in c[1:-1] for y in prev), default=9)
        if best is None or score > best[0]: best = (score, c)
        if score > .3: break
    return best[1]


def run(yard, key, axis, a0, a1, p, q, courses, openings=(), finish="saw", leaf=1.4, length=(1.5, 3.4), ends=(0, 0), inner=True, base=0.0, dark=None):
    """Lay a straight wall. axis 'x' or 'y' is its length, p..q its thickness, courses its bed heights.
    openings: (from, to, bottom, top). ends: (thickness of the wall it meets at a0, at a1); alternate courses run through."""
    t = q - p; leaf = t / 2 if leaf * 1.7 < t < 2 * leaf + .5 else leaf; two = t > leaf * 1.7 and inner; D = [(p, p + min(leaf, t / 2)), (q - min(leaf, t / 2), q)] if two else [(p, q)] if t <= leaf * 1.7 else [(q - leaf, q)]; prev = []
    put = lambda s0, s1, d0, d1, z0, z1, fin: yard.add(key, ((s0 + s1) / 2, (d0 + d1) / 2, base + (z0 + z1) / 2) if axis == "x" else ((d0 + d1) / 2, (s0 + s1) / 2, base + (z0 + z1) / 2), (s1 - s0, d1 - d0, z1 - z0), fin, (0, 0, 0 if axis == "x" else math.pi / 2))
    lint = [(o[0], o[1], o[3]) for o in openings]
    if ends[0] and ends[1]: yard.corners.append((key, a0, a1, p, q, ends[1], [base + v for v in courses]))
    for i in range(len(courses) - 1):
        z0, z1 = courses[i], courses[i + 1]; b0, b1 = a0 + (ends[0] if i % 2 else 0) * 1.0, a1 - (0 if i % 2 else ends[1]) * 1.0; gaps = sorted((o[0], o[1]) for o in openings if o[2] < z1 - 1e-4 and o[3] > z0 + 1e-4); over = [(a - .75, b + .75) for a, b, top in lint if abs(top - z0) < 1e-3]
        spans, c = [], b0
        for a, b in gaps: spans.append((c, a, False)); c = b
        spans.append((c, b1, False))
        for a, b in over:
            new = []
            for s in spans:
                if s[0] < a and s[1] > b and not s[2]: new += [(s[0], a, False), (a, b, True), (b, s[1], False)]
                else: new.append(s)
            spans = new
        cuts = []
        for s0, s1, whole in spans:
            if s1 - s0 < .02: continue
            cs = [s0, s1] if whole or s1 - s0 < length[0] * 1.2 else joints_for(s0, s1, *length, prev); cuts += cs[1:-1]
            for d0, d1 in D:
                cc = cs if (d0, d1) == D[-1] or whole or s1 - s0 < length[0] * 1.2 else joints_for(s0, s1, *length, [])
                for u, v in zip(cc[:-1], cc[1:]): put(u, v, d0, d1, z0, z1, finish)
            if two and t > 2 * leaf + .05:  # stones that carry a reveal or a free end through the thickness
                if whole: put(s0, s1, D[0][1], D[1][0], z0, z1, "saw")
                else:
                    if s1 - s0 < 2.4: put(s0, s1, D[0][1], D[1][0], z0, z1, "saw")
                    else: put(s1 - 1.1, s1, D[0][1], D[1][0], z0, z1, "saw"); put(s0, s0 + 1.1, D[0][1], D[1][0], z0, z1, "saw")
        prev = cuts
    # the hidden heart of the wall, set back so joints stay dark
    zs = sorted({courses[0], courses[-1]} | {v for o in openings for v in o[2:]}); e = .22; box = lambda s0, s1, z0, z1: yard.core(key, *(((s0, p + e, base + z0), (s1, q - e, base + z1)) if axis == "x" else ((p + e, s0, base + z0), (q - e, s1, base + z1))))
    for z0, z1 in zip(zs[:-1], zs[1:]):
        c = a0 + e; zt = z1 - (.05 if z1 == zs[-1] else 0)
        for a, b in sorted((o[0], o[1]) for o in openings if o[2] < z1 - 1e-4 and o[3] > z0 + 1e-4): box(c, a - e, z0, zt); c = b + e
        box(c, a1 - e, z0, zt)


def beds(*parts):
    """Bed heights: parts are (top, number of courses); heights within a part vary a little and sum exactly."""
    out = [0.0]
    for top, n in parts: k = 1 + rng.uniform(-.13, .13, n); out += list(out[-1] + np.cumsum(k / k.sum()) * (top - out[-1])); out[-1] = top
    return out


# ---- materials -----------------------------------------------------------------------------
def ashlar(kind):
    """Meleke limestone for separate blocks: tone, bedding and tool direction change from stone to stone (one random number each)."""
    import materials as M
    pave = kind == "slab"; g = M.G(f"temple_{kind}"); rnd = g.m("FRACT", g.rnd() + g.attr("stone", 2) * 7.13); R3 = lambda k: g.white3(rnd * 913.7, k); R = lambda k: g.white(rnd * 713.3, k); w = g.pos(); ob = g.node("TexCoord", (), "Object"); x, y, z = g.sep(ob); nx, ny, nz = g.sep(g.node("NewGeometry", (), "True Normal")); wx, wy, wz = g.sep(w)
    edge, chip, boss = g.attr("edge", 2), g.attr("chip", 2), g.attr("boss", 2); ln = g.node("VectorTransform", {"Vector": g.node("NewGeometry", (), "Normal")}, vector_type="NORMAL", convert_from="WORLD", convert_to="OBJECT"); ax, ay, az = (g.m("ABSOLUTE", v) for v in g.sep(ln))
    top = g.m("GREATER_THAN", az, .7); side = g.m("GREATER_THAN", ax, .7); uv = g.mixv(g.mixv(g.xyz(x, z), g.xyz(y, z), side), g.xyz(x, y), top); off = R3(1.)
    def lay(id): return g.v("ADD", g.v("SCALE", uv, scale=1 / M.S2C[id]), off)
    def rel(id): return g.lum(g.img(M.scan(id, "col"), lay(id), data=False)) / sum(a * b for a, b in zip(M._stats(id), (.2126, .7152, .0722)))
    ang = (R(3.) - .5) * 1.3 + .8; u, v, _ = g.sep(uv); rot = g.xyz(u * g.m("COSINE", ang) - v * g.m("SINE", ang), u * g.m("SINE", ang) + v * g.m("COSINE", ang)); inb = g.step(edge, .125, .14)
    tool = g.img(M.LIB / "chisel.png", g.v("ADD", g.v("SCALE", g.mixv(uv, rot, inb), scale=.5), R3(2.)), interp="Cubic"); worn = g.step(g.noise(w, .5, 4., .6), .35, .68)
    rock = g.img(M.scan("worn_rock_natural_01", "disp"), lay("worn_rock_natural_01")); pits = g.step(g.noise(g.v("ADD", ob, g.v("SCALE", off, scale=9.)), 30., 3., .6), .64, .74)
    h = tool * (.0058 if not pave else .0018) * (1 - worn * (.5 if not pave else .85)) * (1 - boss) + rock * (.012 + boss * .02) + pits * -.004 + chip * g.noise(ob, 26., 4., .7) * .010
    if kind == "slab": base, honey, pale = (.47, .385, .27), (.40, .305, .19), (.56, .485, .365)
    elif kind == "boss": base, honey, pale = (.51, .41, .275), (.45, .335, .20), (.60, .51, .375)
    else: base, honey, pale = (.62, .505, .345), (.555, .41, .24), (.70, .61, .475)
    tone = g.mix(g.mix(base, honey, g.step(R(10.), .4, 1.) * .9), pale, g.step(R(11.), .5, 1.) * .85); k = (1 + (rel("Travertine009") - 1) * .9) * (1 + (rel("worn_rock_natural_01") - 1) * .45) * (.93 + tool * .1) * (.88 + R(12.) * .22); col = g.v("SCALE", tone, scale=k)
    vein = g.step(g.noise(g.v("ADD", g.v("MULTIPLY", ob, (1.1, 1.1, 3.4)), g.v("SCALE", off, scale=20.)), 1.3, 6., .68), .58, .72) * g.step(R(14.), .5, .75); col = g.mix(col, (.43, .255, .105), vein * .4); col = g.mix(col, (.74, .66, .53), chip * .28)
    joint = g.step(edge, .035, .0)
    if pave:  # dust in the joints, a polished way from gate to steps, water by the Sea and stands, soot by the altar
        dirt = g.step(edge + (g.noise(w, 2.2, 5., .65) - .5) * .5, .16, .0); col = g.mix(col, (.335, .245, .15), g.m("ADD", dirt * .85, g.step(g.noise(w, .16, 6., .62), .46, .66) * .42, clamp=True))
        way = g.step(g.m("ABSOLUTE", wx + (g.noise(w, .12, 2.) - .5) * 5.), 8., 2.5) * g.step(wy, -30., -34.); ramp_ = g.step(g.m("ABSOLUTE", wy + 62. + (g.noise(w, .5, 3.) - .5) * 1.2), 1.9, .5) * g.m("GREATER_THAN", wz, .06) * g.m("LESS_THAN", wx, -8.); way = g.m("MAXIMUM", way, ramp_); col = g.mix(col, g.v("SCALE", col, scale=1.13), way * .8); rough = .84 - way * .26 - worn * .10
        ragged = (g.noise(w, .55, 6., .68) - .5); sea = g.v("LENGTH", g.v("SUBTRACT", g.xyz(wx, wy), (-36., -38., 0.))) + ragged * 5.; wet = g.step(sea, 9.5, 6.4); tide = g.step(g.m("ABSOLUTE", sea - 9.8), .7, .0) * .5 + g.step(g.m("ABSOLUTE", sea - 12.4), .5, .0) * .3
        for zc in (10., 1., -8., -17., -26.): sd = g.v("LENGTH", g.v("SUBTRACT", g.xyz(g.m("ABSOLUTE", wx), wy), (36., -zc, 0.))) + ragged * 3.2; wet = g.m("MAXIMUM", wet, g.step(sd, 3.5, 2.2) * .85); tide = g.m("MAXIMUM", tide, g.step(g.m("ABSOLUTE", sd - 4.), .35, .0) * .5)
        col = g.mix(g.v("SCALE", col, scale=1 - wet * .48), (.66, .60, .48), tide * .45); rough = g.mixf(rough, .28 + g.noise(w, 3., 4.) * .3, wet)
        bx = g.m("MAXIMUM", g.m("ABSOLUTE", wx) - 10., 0.); by = g.m("MAXIMUM", g.m("ABSOLUTE", wy + 62.) - 10., 0.); al = g.m("SQRT", bx * bx + by * by) + ragged * 9.; soot = g.step(al, 13., 0.) * (.35 + g.step(g.noise(w, .9, 6., .7), .4, .62) * .65); col = g.mix(col, (.045, .038, .032), soot * .72); ash = g.step(g.noise(w, 1.7, 5., .7), .56, .68) * g.step(al, 15., 2.); col = g.mix(col, (.42, .40, .37), ash * .45)
    else:
        streak = g.step(g.noise(g.v("MULTIPLY", w, (1.9, 1.9, .16)), 1., 6., .62), .52, .74); inside = g.m("MULTIPLY", g.step(g.m("ABSOLUTE", wx), 28.2, 28.1), g.step(wy, -8.2, -8.1)); floor = inside * 3.; hgt = wz - floor; foot = g.step(hgt + (g.noise(w, .8, 4.) - .5) * 1.8, 2.6, .0); splash = g.step(hgt + (g.noise(g.v("MULTIPLY", w, (1., 1., .5)), 2.6, 5., .7) - .5) * 1.5, 1.1, .1)
        run = g.noise(g.v("MULTIPLY", w, (2.6, 2.6, .05)), 1., 5., .66); fine = g.noise(g.v("MULTIPLY", w, (9., 9., .10)), 1., 4., .6); drip = 0.
        for zt, reach in ((33.2, 7.), (18., 4.5), (4.8, 2.2)): drip = g.m("MAXIMUM", drip, g.step(wz, zt - reach, zt - .1) * g.m("LESS_THAN", wz, zt + .02))
        drip = drip * g.step(run, .47, .66) * (.45 + fine * .9) * g.m("LESS_THAN", az, .5); shade = joint * .55 + g.step(edge, .10, 0.) * .15 + pits * .35 + streak * .26; col = g.mix(col, (.16, .115, .07), g.m("MINIMUM", shade, .85) * .75); col = g.mix(col, (.36, .265, .165), g.m("MAXIMUM", foot * .42, top * .45 * g.noise(w, 1.2, 4.))); col = g.mix(col, (.27, .19, .115), splash * .34); col = g.mix(col, (.205, .155, .105), g.m("MINIMUM", drip * .62, .5)); col = g.mix(col, (.80, .73, .61), g.m("MULTIPLY", drip, g.step(fine, .62, .72)) * .35); lich = g.step(g.noise(w, 2.8, 5., .7), .66, .72) * g.step(g.noise(w, .23, 3.), .5, .62); col = g.mix(col, (.23, .215, .185), lich * .5); rough = .87 - worn * .08
    return g.done(g.bsdf(Base_Color=col, Roughness=rough, Specular_IOR_Level=.36, Normal=g.bump(h)))


def grain(me, axis, seed):
    """UVs for a beam: across in U, along in V, cubits, so the shared wood shader runs its grain the right way."""
    P_ = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", P_); P_ = P_.reshape(-1, 3); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", n); n = np.abs(n.reshape(-1, 3)); o = [i for i in range(3) if i != axis]; s = np.random.default_rng(seed).random(2) * 60
    across = np.where(n[:, o[0]] > n[:, o[1]], P_[vi, o[1]], P_[vi, o[0]]); (me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")).data.foreach_set("uv", np.stack([across + math.floor(s[0]) * .62 + .4, P_[vi, axis] + s[1]], 1).astype(np.float32).ravel())


def beam(lo, hi, seed, axis):
    """A squared timber: slightly bowed, adzed, with end checks."""
    lo, hi = np.array(lo, float), np.array(hi, float); size = hi - lo; order = [axis] + [i for i in range(3) if i != axis]; s = size[order]; g = np.random.default_rng(seed); me = block_mesh(tuple(s), seed, "plain", res=.30)
    p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3); t = p[:, 0] / s[0]; cut = noise3(p * [.5, 2.2, 2.2], 1., seed) * .012; p[:, 1:] *= (1 - np.abs(cut))[:, None]; q = np.empty_like(p); q[:, order] = p; me.vertices.foreach_set("co", (q + (lo + hi) / 2).astype(np.float32).ravel())
    if np.linalg.det(np.eye(3)[order]) < 0: me.flip_normals()
    me.update(); grain(me, axis, seed); return me


def placed(me, c, rot=None):
    from mathutils import Matrix, Euler
    me.transform(Matrix.Translation(tuple(map(float, c))) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix())); return me


def merge(name, meshes):
    """Join meshes with the same material slots order into one."""
    import bmesh
    mats = []; bm = bmesh.new()
    for me, mat in meshes:
        if mat not in mats: mats.append(mat)
        me.polygons.foreach_set("material_index", np.full(len(me.polygons), mats.index(mat), np.int32)); q = me.attributes.get("stone") or me.attributes.new("stone", "FLOAT", "POINT"); q.data.foreach_set("value", np.full(len(me.vertices), rng.random(), np.float32)); bm.from_mesh(me)
    out = bpy.data.meshes.new(name); bm.to_mesh(out); bm.free()
    for m in mats: out.materials.append(m)
    return out


# ---- the building --------------------------------------------------------------------------
def lay_all(Y, mats, cedar, bronze, bronze_dark):
    """All placements in Blender axes: x = model x, y = -model z. So 'z from a to b' becomes y from -b to -a."""
    W = lambda p: ("tmp.walls", p)
    # house walls, a cubit thinner at each storey (6:6), windows 18..23 above the floor (6:4)
    wins = [(-z - .9, -z + .9, 18.0, 23.0) for z in (-4, -12, -20, -28, -36)]
    for k, (a, b, th) in enumerate(((0, 5, 6), (5, 10, 5), (10, 15, 4))):
        bd = [a + v for v in beds((5.0, 4))]
        for s, nm in ((1, "northWall"), (-1, "southWall")): run(Y, W(nm), "y", -6, 60 + th, *((10, 10 + th) if s > 0 else (-10 - th, -10)), bd, ends=(0, th), base=P)
        run(Y, W("westWall"), "x", -10 - th, 10 + th, 60, 60 + th, bd, ends=(th, th), base=P)
    bd = [15 + v for v in beds((3.0, 3), (8.0, 4), (9.5, 1), (15.0, 5))]
    for s, nm in ((1, "northWall"), (-1, "southWall")): run(Y, W(nm), "y", -6, 63, *((10, 13) if s > 0 else (-13, -10)), bd, wins, ends=(0, 3), base=P)
    run(Y, W("westWall"), "x", -13, 13, 60, 63, bd, ends=(3, 3), base=P)
    run(Y, W("eastWall"), "x", -10, 10, -6, 0, beds((5.0, 4), (10.0, 4), (11.6, 1), (15.0, 3), (24.0, 8), (30.0, 5)), [(-2.5, 2.5, 0, 10)], base=P)
    # porch: side walls and one clean east face, opening 14 wide and 24 high
    pb = beds((24.0, 20), (26.2, 1), (30.0, 3))
    for s in (-1, 1): run(Y, ("tmp.porch", "sideWall"), "y", -17.5, -6, *((10, 13) if s > 0 else (-13, -10)), pb, ends=(1.5, 0), base=P)
    run(Y, ("tmp.porch", "front"), "x", -10, 10, -17.5, -16, [v for v in pb], [(-7, 7, 0, 24.0)], base=P, leaf=1.5)
    for i, z in enumerate(zip(pb[:-1], pb[1:])):  # the front runs through to the corner in the courses where the side walls stop short
        if i % 2:
            for s in (-1, 1): Y.add(("tmp.porch", "sideWall"), (s * 11.5, -16.75, P + sum(z) / 2), (3.0, 1.5, z[1] - z[0]), "saw")
    # cornice and crenellation
    for s in (-1, 1):
        for u, v in zip(*(lambda c: (c[:-1], c[1:]))(joints_for(-18, -5.9, 2.4, 4.2, []))): Y.add(("tmp.porch", "cornice"), (s * 11.75, (u + v) / 2, P + 31.45), (v - u, 3.5, .5), "saw", (0, 0, math.pi / 2))
    for y0, y1 in ((-18, -15.2), (-8.6, -5.9)):
        c = joints_for(-10, 10, 2.4, 4.2, []); [Y.add(("tmp.porch", "cornice"), ((u + v) / 2, (y0 + y1) / 2, P + 31.45), (v - u, y1 - y0, .5), "saw") for u, v in zip(c[:-1], c[1:])]
    Y.core(("tmp.porch", "cornice"), (-13.2, -17.7, P + 31.22), (13.2, -6.2, P + 31.68))
    for i in range(9): Y.add(("tmp.porch", "cornice"), (-12.3 + i * 3, -17.2, P + 32.25), (1.4, 1.2, 1.1), "saw")
    # side chambers: slits in every cell, one door on the right, south, side (6:8)
    cell = 73 / 12; cen = [-(2 - (i + .5) * cell) for i in range(12)]; zE = 71; bd = [0, 1.22, 2.4, 4.0, 5.2, 6.25, 7.4, 9.0, 10.15, 11.3, 12.4, 14.0, 15.0]; slit = lambda c: [(c - .35, c + .35, k * 5 + 2.4, k * 5 + 4.0) for k in range(3)]; O = ("tmp.chambers", "outerWall"); d = cen[0]
    run(Y, O, "y", -6, 76, 21, 26, bd, [o for c in cen for o in slit(c)], ends=(0, 5), base=P)
    run(Y, O, "y", -6, 76, -26, -21, bd, [(d - 2.1, d + 2.1, 0, 5.2)] + [o for c in cen[1:] for o in slit(c)], ends=(0, 5), base=P)
    for s in (-1, 1):  # door posts and lintel, single stones through the wall
        for u, v in ((-26, -23.5), (-23.5, -21)): Y.add(O, ((u + v) / 2, d + s * 1.65, P + 2.1), (.9, v - u, 4.2), "saw", (0, 0, math.pi / 2))
    for u, v in ((-26, -24.3), (-24.3, -22.6), (-22.6, -21)): Y.add(O, ((u + v) / 2, d, P + 4.7), (4.2, v - u, 1.0), "saw", (0, 0, math.pi / 2))
    run(Y, O, "x", -26, 26, zE, zE + 5, bd, ends=(5, 5), base=P)
    for s in (-1, 1): run(Y, O, "x", *((13, 21) if s > 0 else (-21, -13)), -6, -2, bd, base=P)
    # podium: great foundation stones of eight and ten cubits (7:10), paved on top
    F = ("tmp.podium", "platform"); two = [0, 1.45, 2.68]
    for i, (z0, z1) in enumerate(zip(two[:-1], two[1:])):
        for ax, a, b, c in (("y", -8, 78, 27.25), ("y", -8, 78, -27.25), ("x", -28, 28, 77.25), ("y", -26, -8, 15.25), ("y", -26, -8, -15.25), ("x", -16, 16, -25.25), ("x", -28, -16, -7.25), ("x", 16, 28, -7.25)):
            u, v = (a, b) if (ax == "x") == bool(i % 2) or (a, b) in ((-28, -16), (16, 28)) else (a + 1.5, b - (1.5 if b > 0 or ax == "x" else 0)); c_ = [u]
            while v - c_[-1] > 13: c_.append(c_[-1] + float(rng.choice([8.0, 10.0])))
            if v - c_[-1] > 10.5: c_.append((c_[-1] + v) / 2)
            c_.append(v)
            for p0, p1 in zip(c_[:-1], c_[1:]): Y.add(F, ((p0 + p1) / 2, c, (z0 + z1) / 2) if ax == "x" else (c, (p0 + p1) / 2, (z0 + z1) / 2), (p1 - p0, 1.5, z1 - z0), "boss", (0, 0, 0 if ax == "x" else math.pi / 2))
    Y.core(F, (-27.7, -7.7, 0), (27.7, 77.7, 2.66)); Y.core(F, (-15.7, -25.7, 0), (15.7, -7.5, 2.66)); flags(Y, F, -28, 28, -8, 78, 3.0, lambda x, y: not (abs(x) < 25.6 and -5.6 < y < 75.6)); flags(Y, F, -16, 16, -26, -8, 3.0, lambda x, y: not (abs(x) < 9.8 and y > -15.8))
    # six steps, worn where feet pass
    for i in range(6):
        c = joints_for(-8, 8, 3.2, 5.2, [])
        for j, (u, v) in enumerate(zip(c[:-1], c[1:])):
            top = P - (i + 1) * .43; ht = min(.55, top); mid = (u + v) / 2
            def wear(q, n, flat, mid=mid): x = q[:, 0] + mid; k = np.exp(-((np.abs(x) - 1.6) / 2.3) ** 2); front = smooth(.15, -.5, q[:, 1]); q = q.copy(); q[:, 2] -= k * (.030 + .040 * front) * (q[:, 2] > 0); return q
            Y.one(("tmp.podium", "step"), placed(block_mesh((v - u - JOINT, 1.12 if i else 1.0, ht), 900 + i * 9 + j, "slab", res=.07, wear=wear), (mid, -(26.5 + i) + (.06 if i else 0), top - ht / 2)), mats["slabu"])
        Y.core(("tmp.podium", "step"), (-7.8, -(26.8 + i), 0), (7.8, -(25.9 + i), top - .3))
    # court wall: three courses of dressed stone and one of cedar (6:36)
    X, Z0, Z1, th, ch = 62, -96, 104, 3, 1.6
    for i in range(3):
        K = ("tmp.court", f"course{i + 1}"); ins = i * .06; t = th - ins; alt = i % 2; bd = [i * ch, (i + 1) * ch]
        for a, b in ((-X - (0 if alt else th), -11), (11, X + (0 if alt else th))): one_course(Y, K, "x", a, b, -Z1 - th + ins, -Z1, bd)
        one_course(Y, K, "x", -X - (0 if alt else th), X + (0 if alt else th), -Z0, -Z0 + th - ins, bd)
        for s in (-1, 1): one_course(Y, K, "y", -Z1 - (th if alt else 0), -Z0 + (th if alt else 0), *((X, X + th - ins) if s > 0 else (-X - th + ins, -X)), bd)
        e = .25
        for a, b, c, d_ in ((-X - th, -7, -Z1 - th, -Z1), (7, X + th, -Z1 - th, -Z1), (-X - th, X + th, -Z0, -Z0 + th), (X, X + th, -Z1 - th, -Z0 + th), (-X - th, -X, -Z1 - th, -Z0 + th)): Y.core(K, (a + e + ins, c + e + ins, bd[0]), (b - e - ins, d_ - e - ins, bd[1] - (.05 if i == 2 else 0)))
    n = 0
    for ax, a, b, c in (("x", -64.8, -11, -106.8), ("x", 11, 64.8, -106.8), ("x", -64.8, 64.8, 96.2), ("y", -104.2, 96.2, 62.2), ("y", -104.2, 96.2, -64.8)):
        for lane in range(3):
            cc = joints_for(a, b, 9, 16, [])
            for u, v in zip(cc[:-1], cc[1:]):
                w0 = c + lane * .8667; lo, hi = [u + .01, w0 + .008, 4.804], [v - .01, w0 + .8587, 5.594 - .018 * rng.random() * (lane == 1)]
                if ax == "y": lo, hi = [lo[1], lo[0], lo[2]], [hi[1], hi[0], hi[2]]
                Y.one(("tmp.court", "cedarCourse"), beam(lo, hi, 4000 + n, 0 if ax == "x" else 1), cedar); n += 1
    # gate towers and lintel
    G = ("tmp.court", "gateTower"); gb = [0, 1.6, 3.2, 4.75, 6.3, 7.85, 9.4, 11.0]
    for s in (-1, 1):
        x0, x1 = (6, 11) if s > 0 else (-11, -6)
        for i, (z0, z1) in enumerate(zip(gb[:-1], gb[1:])):
            a0, a1 = (x0, x1) if i < 6 else ((6.9, 11) if s > 0 else (-11, -6.9)); through = i % 2
            for yy in (-107.75, -103.25):
                u, v = (a0, a1) if through else (a0 + 1.5, a1 - 1.5); c = joints_for(u, v, 1.6, 3.0, [])
                for p0, p1 in zip(c[:-1], c[1:]): Y.add(G, ((p0 + p1) / 2, yy, (z0 + z1) / 2), (p1 - p0, 1.5, z1 - z0), "saw")
            for xx in (a0 + .75, a1 - .75):
                u, v = (-108.5 + 1.5, -102.5 - 1.5) if through else (-108.5, -102.5); c = joints_for(u, v, 1.6, 3.0, [])
                for p0, p1 in zip(c[:-1], c[1:]): Y.add(G, (xx, (p0 + p1) / 2, (z0 + z1) / 2), (p1 - p0, 1.5, z1 - z0), "saw", (0, 0, math.pi / 2))
        Y.core(G, (x0 + .25, -108.25, 0), (x1 - .25, -102.75, 10.95))
    for i in range(4): Y.one(G, placed(block_mesh((13.8 - JOINT, 1.5 - JOINT, 1.6), 970 + i, "saw", res=.11), (0, -107.75 + i * 1.5, 10.2)), mats["sawu"])
    Y.core(G, (-6.5, -108.2, 9.7), (6.5, -102.8, 10.9))
    # court paving
    Q = ("tmp.court", "paving"); flags(Y, Q, -62, 62, -104, 96, 0.0, lambda x, y: not ((abs(x) < 27 and -7 < y < 77) or (abs(x) < 15 and -25 < y < -6) or (abs(x) < 9 and -71 < y < -53)), thick=.265); Y.core(Q, (-62, -104, -.3), (62, 96, -.055))
    # ramp to the great altar: coursed sides under a sloping kerb, paved top
    ramp(Y, mats)
    # windows: three stepped frames narrowing inwards, then a fixed cedar lattice
    for zc in (-4, -12, -20, -28, -36):
        for s in (-1, 1):
            for k in range(3):
                g, d0 = .22 * k, .2 + k * .28; f0, f1 = (13 - d0, 13 - d0 + .25); boxes = [(-.9 - .25 + g - .02, -.9 + g, 0, 5), (.9 - g, .9 + .27 - g, 0, 5), (-.9 + g, .9 - g, 5 - .25 - g, 5 - g), (-.9 + g, .9 - g, g * .6, .25 + g * .6)]
                for j, (a, b, z0, z1) in enumerate(boxes): Y.one(("tmp.windows", "frame"), placed(block_mesh((b - a, .25, z1 - z0), 1200 + (k * 4 + j) + int(abs(zc)) * 13 + (s > 0) * 7, "plain", res=.12), (s * (f0 + f1) / 2, -zc + s * (a + b) / 2, P + 18 + (z0 + z1) / 2), (0, 0, s * math.pi / 2)), mats["sawu"])
            for j, (a, b, z0, z1) in enumerate(((-.92, -.63, 0, 5), (.63, .92, 0, 5), (-.64, .64, 0, .22), (-.64, .64, 4.78, 5))): Y.one(("tmp.windows", "frame"), placed(block_mesh((b - a, .34, z1 - z0), 1700 + j + int(abs(zc)) * 13 + (s > 0) * 7, "plain", res=.12), (s * 11.4, -zc + s * (a + b) / 2, P + 18 + (z0 + z1) / 2), (0, 0, s * math.pi / 2)), mats["sawu"])  # the rebate that holds the lattice
            for a in (-.45, -.15, .15, .45): Y.one(("tmp.windows", "lattice"), slat((s * 11.4, -zc + a, P + 18.2), 4.6, "z", s), cedar)
            for i in range(11): Y.one(("tmp.windows", "lattice"), slat((s * 11.4 + .028 * s, -zc - .65, P + 18.4 + i * .42 - .035), 1.3, "y", s), cedar)
    # gate leaves: bronze plate nailed in bands over timber
    for s, ry in ((-1, 1.9 - math.pi), (1, -1.9)): leaf(Y, s, ry, bronze, bronze_dark)
    corner_stones(Y, mats); threshold(Y, mats)


def corner_stones(Y, mats):
    """Where a west wall meets the north wall both stop short in every second course, and on top the hearts of two walls lie in one plane and turn
    black. Fill those corners and cap both. They are laid last, in `late`, so that no other stone changes: the dice of `rng` are not touched."""
    n = 0
    def lay(key, lo, hi): nonlocal n; lo, hi = np.array(lo, float), np.array(hi, float); size = hi - lo - JOINT; Y.late.setdefault(key, []).append((placed(block_mesh(size, 7000 + n, "saw"), (lo + hi) / 2), mats["sawu"])); n += 1
    for key, a0, a1, p, q, t, z in Y.corners:
        for i in range(0, len(z) - 1, 2): lay(key, (a1 - t, p, z[i]), (a1, q, z[i + 1]))
        if t > 3.3:  # hollow between two leaves: a cap that closes it, a hair below the stones around it and above the hearts
            for x0, x1 in ((a0, a0 + t), (a1 - t, a1)): lay(key, (x0 + .18, p + .18, z[-1] - .5), (x1 - .18, q - .18, z[-1] - .015))


def threshold(Y, mats):
    """The paving of the porch stopped inside the doorway of the great hall, which is six cubits deep. Run each of its strips on to the
    gold floor. In `late` and with dice of its own, as in `corner_stones`, so that every other stone stays where it is."""
    key = ("tmp.podium", "platform"); g = np.random.default_rng(71); ends = {}
    for c, size, fin, _ in Y.items[key]:
        if fin == "slab" and abs(c[0]) - size[1] / 2 < 2.5 and -9 < c[1] < 0: k = (round(float(c[0]), 4), float(size[1])); ends[k] = max(ends.get(k, -9), float(c[1] + size[0] / 2))
    assert ends, "no paving before the door"
    for n, ((x, w), y) in enumerate(sorted(ends.items())):
        cut = [y, -.012] if y > -2.6 else [y, y * g.uniform(.42, .6), -.012]
        for j, (u, v) in enumerate(zip(cut[:-1], cut[1:])):
            Y.late.setdefault(key, []).append((placed(block_mesh((v - u - JOINT, w - JOINT, .32), 7100 + n * 4 + j, "slab", res=.10), (x, (u + v) / 2, 3 - .17 - g.uniform(0, .010)), (0, 0, math.pi / 2)), mats["slabu"]))
    print("threshold", {round(k[0], 2): round(v, 2) for k, v in ends.items()})


def slat(p, L, axis, s):
    w = .035; sd = int(abs(p[1]) * 977 + p[2] * 131) % 99991; lo, hi = ((p[0] - w, p[1] - w, p[2]), (p[0] + w, p[1] + w, p[2] + L)) if axis == "z" else ((p[0] - w, p[1], p[2]), (p[0] + w, p[1] + L, p[2] + 2 * w)); return beam(lo, hi, sd, 2 if axis == "z" else 1)


def leaf(Y, s, ry, bronze, dark):
    from mathutils import Matrix
    M = core.AXES @ (Matrix.Translation((s * 5.9, .05, 102.7)) @ Matrix.Rotation(ry, 4, "Y")) @ core.AXES.inverted(); K = ("tmp.court", "gateLeaf"); g = np.random.default_rng(31 + s)
    def put(lo, hi, sd, mat, fin="plain", res=.25): lo, hi = np.array(lo), np.array(hi); me = block_mesh(tuple(hi - lo), sd, fin, res=res); placed(me, (lo + hi) / 2); me.transform(M); uv_box(me); Y.one(K, me, mat)
    put((0, -.145, 0), (5.9, .145, 9.2), 1500 + s, bronze)
    for i in range(9):
        z = .05 + i * (9.1 - .42) / 8
        for f in (-1, 1): put((.0, f * .16 - .0145, z), (5.9, f * .16 + .0145, z + .42), 1510 + i * 2 + f, dark if i % 2 else bronze, res=.2)
        for f in (-1, 1):
            for j in range(16):
                me = bpy.data.meshes.new("nail"); import bmesh; bm = bmesh.new(); r_ = .042 * g.uniform(.9, 1.1); bmesh.ops.create_cone(bm, segments=4, radius1=r_, radius2=0, depth=.03) if block_mesh is plain_box else bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=r_); bm.to_mesh(me); bm.free(); me.transform(Matrix.Rotation(-f * math.pi / 2, 4, "X") if block_mesh is plain_box else Matrix.Diagonal((1, .35, 1, 1)));
                for q in (.07, .35): m2 = me.copy(); placed(m2, (.18 + j * .369 + g.normal(0, .008), f * .160, z + q + g.normal(0, .005))); m2.transform(M); m2.polygons.foreach_set("use_smooth", np.ones(len(m2.polygons), bool)); uv_box(m2); Y.one(K, m2, bronze)
    c = beam((.0, -.17, -.0), (.26, .17, 9.2), 1590, 2); c.transform(M); uv_box(c); Y.one(K, c, dark)


def uv_box(me):
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3)[vi]; n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", n); n = np.abs(n.reshape(-1, 3)); k = n.argmax(1); uv = np.where((k == 2)[:, None], p[:, :2], np.where((k == 0)[:, None], p[:, 1:], p[:, [0, 2]])); (me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")).data.foreach_set("uv", uv.astype(np.float32).ravel())


def one_course(Y, key, axis, a, b, p, q, bd):
    """Outer and inner face stones of one course of the court wall, with a header through the wall now and then."""
    mid = (p + q) / 2
    for d0, d1 in ((p, mid), (mid, q)):
        c = joints_for(a, b, 2.0, 5.2, [])
        for u, v in zip(c[:-1], c[1:]): Y.add(key, ((u + v) / 2, (d0 + d1) / 2, sum(bd) / 2) if axis == "x" else ((d0 + d1) / 2, (u + v) / 2, sum(bd) / 2), (v - u, d1 - d0, bd[1] - bd[0]), "boss" if bd[0] < .1 else "saw", (0, 0, 0 if axis == "x" else math.pi / 2))


def flags(Y, key, x0, x1, y0, y1, top, keep, thick=.32):
    """Paving in strips of uneven width with uneven stones, nearly level, laid towards the house."""
    x = x0
    while x < x1 - 1e-6:
        w = min(rng.uniform(1.45, 2.45), x1 - x); w = x1 - x if x1 - x - w < 1.2 else w; y = y0 - rng.uniform(0, 1.0)
        while y < y1:
            L = rng.uniform(1.5, 3.9); a, b = max(y, y0), min(y + L, y1)
            if y1 - b < .7: b = y1
            if b - a > .25 and any(keep(i, j) for i in (x, x + w) for j in (a, b)): Y.add(key, (x + w / 2, (a + b) / 2, top - thick / 2 - .010 - min(abs(rng.normal(0, .010)), .024)), (b - a, w, thick), "slab", (rng.normal(0, .0035), rng.normal(0, .0035), math.pi / 2 + rng.normal(0, .002)))
            y = max(y + L, b)
        x += w


def floor_(me):
    p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); p[2::3] = np.maximum(p[2::3], -.005); p[0::3] = np.minimum(p[0::3], -8.195); me.vertices.foreach_set("co", p); me.update()


def ramp(Y, mats):
    """Wedge from (x -34, height 0) to (x -8.2, height 9.9), six cubits wide, centred on y = -62."""
    K = ("tmp.ramp", "ramp"); x0, x1, H = -34.0, -8.2, 9.9; sl = H / (x1 - x0); ang = math.atan(sl); hz = lambda x: (x - x0) * sl; zs = np.linspace(0, 9.9, 9); kerb = .62; n = 0
    for f in (-1, 1):
        yc = -62 + f * (3 - .74)
        for i, (z0, z1) in enumerate(zip(zs[:-1], zs[1:])):
            a = x0 + (z0 + .30) / sl if z0 > 0 else x0 + 1.0; c = joints_for(a, x1 - (1.4 if i % 2 else 0), 1.8, 3.4, [])
            for u, v in zip(c[:-1], c[1:]):
                if hz(v) - kerb < z0 + .05: continue
                me = block_mesh((v - u - JOINT, 1.4, z1 - z0 - JOINT), 2000 + n, "boss" if i < 2 else "saw", res=.11); n += 1; me = placed(me, ((u + v) / 2, yc, (z0 + z1) / 2)); p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3); p[:, 2] = np.minimum(p[:, 2], hz(p[:, 0]) - kerb * .55); me.vertices.foreach_set("co", p.ravel()); me.update(); Y.one(K, me, mats["bossu"])
    for i, (z0, z1) in enumerate(zip(zs[:-1], zs[1:])):  # the high end, against the altar ledge
        if i % 2: [Y.add(K, (x1 - .7, -62 + s * 1.5, (z0 + z1) / 2 - (.35 if i == 7 else 0)), (3, 1.4, z1 - z0 - (.7 if i == 7 else 0)), "saw", (0, 0, math.pi / 2)) for s in (-1, 1)]
        else: Y.add(K, (x1 - .7, -62, (z0 + z1) / 2), (3.2, 1.4, z1 - z0), "saw", (0, 0, math.pi / 2))
    L = math.hypot(x1 - x0, H); nrm = np.array([-math.sin(ang), 0, math.cos(ang)]); along = np.array([math.cos(ang), 0, math.sin(ang)]); org = np.array([x0, -62, 0.])
    s0 = .9
    for f in (-1, 1):  # sloping kerbs
        c = joints_for(s0, L - .02, 2.2, 4.0, [])
        for j, (u, v) in enumerate(zip(c[:-1], c[1:])): Y.one(K, placed(block_mesh((v - u - JOINT, .95, kerb), 2300 + j + (f > 0) * 40, "saw", res=.10), org + along * (u + v) / 2 + nrm * (-kerb / 2) + [0, f * 2.51, 0], (0, -ang, 0)), mats["bossu"]); floor_(Y.unique[K][-1][0])
    s = s0
    while s < L - .02:
        w = rng.uniform(1.3, 2.1); w = L - .02 - s if L - .02 - s - w < 1.0 else w; c = joints_for(-2.05, 2.05, 1.0, 2.3, [])
        for u, v in zip(c[:-1], c[1:]):
            def wear(q, nn, flat, mid=(u + v) / 2): q = q.copy(); q[:, 2] -= .034 * np.exp(-((q[:, 1] + mid) / 1.0) ** 2) * (q[:, 2] > 0) * (1 + .5 * tl.smooth(-.2, -.7, q[:, 0])); return q
            Y.one(K, placed(block_mesh((w - JOINT, v - u - JOINT, .34), 2400 + n, "slab", res=.10, wear=wear), org + along * (s + w / 2) + nrm * (-.17 - .004 - abs(rng.normal(0, .008))) + [0, (u + v) / 2, 0], (0, -ang, 0)), mats["slabu"]); floor_(Y.unique[K][-1][0]); n += 1
        s += w
    for j, (u, v) in enumerate(((-3, -1.1), (-1.1, 1.0), (1.0, 3))):  # toe stones, feathered to the ground
        me = block_mesh((1.35, v - u - JOINT, .52), 2700 + j, "slab", res=.08); p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3) + [x0 + .665, -62 + (u + v) / 2, .1]; p[:, 2] = np.minimum(p[:, 2], np.maximum(hz(p[:, 0]) - .004 + (p[:, 2] - .36) * .2, .0)); me.vertices.foreach_set("co", p.astype(np.float32).ravel()); floor_(me); Y.one(K, me, mats["slabu"])
    me = tl.poly_mesh("heart", np.array([(x0 + 1.2, -64.7, 0), (x1 - .3, -64.7, 0), (x1 - .3, -64.7, H - .45), (x0 + 1.2, -59.3, 0), (x1 - .3, -59.3, 0), (x1 - .3, -59.3, H - .45)], float), np.array([(0, 1, 2), (3, 5, 4), (0, 2, 5), (0, 5, 3), (1, 4, 5), (1, 5, 2), (0, 3, 4), (0, 4, 1)]), smooth_=False); Y.one(K, me, mats["bossu"])


def side(key, c, ax):
    """Which way a face looks: +1 where the outside lies on the positive side of this axis. Lining faces keep to their plane."""
    if key[0] == "tmp.court": m = [0.0, -4.0][ax] if key[1] != "gateTower" else -105.5 if ax else math.copysign(8.5, c[0]); return 1.0 if c[ax] > m else -1.0
    if abs(c[0]) < 11.5 and ax == 0: return 0.0  # the leaf that carries the panelling
    if key[0] == "tmp.walls" and ax == 1 and min(abs(c[1]), abs(c[1] - 60)) < 1.6: return 0.0  # the same at the two ends of the house: the gold is .05 thick, and stones set further forward came through it
    return 1.0 if c[ax] > [0.0, 30.0][ax] else -1.0


# ---- assembling ----------------------------------------------------------------------------
def boxes_mesh(name, boxes):
    v, f = [], []
    for lo, hi in boxes:
        if (hi - lo).min() <= 0.01: continue
        b = len(v) * 8; v.append([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]); f += [[b + i for i in q] for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    return tl.poly_mesh(name, np.array(v, float).reshape(-1, 3), np.array(f), smooth_=False)


def build():
    core.reset(); mats = {k: ashlar(k) for k in ("saw", "boss", "slab")}
    for k in ("saw", "boss", "slab"): mats[k + "u"] = mats[k]
    cedar, bronze, dark = core.shared("cedar"), core.shared("bronze"), core.shared("bronzeDark"); Y = Yard(); lay_all(Y, mats, cedar, bronze, dark); objs, stats = [], {}
    keys = list(dict.fromkeys(list(Y.items) + list(Y.unique)))
    for key in keys:
        parts = []; nm = f"{key[0]}.{key[1]}"
        if Y.cores.get(key): h = boxes_mesh(nm + "_heart", Y.cores[key]); h.materials.append(mats["boss"]); parts.append((h, mats["boss"]))
        parts += Y.unique.get(key, []); dice = rng.bit_generator.state; solid = merge(nm, parts) if parts else None; items = Y.items.get(key)
        if Y.late.get(key): after = rng.bit_generator.state; rng.bit_generator.state = dice; solid = merge(nm, parts + Y.late[key]); rng.bit_generator.state = after
        if items:
            src, idx, loc, rot, scl, pk = {}, {}, [], [], [], []
            for c, size, fin, r in items:
                k, nom = pick(fin, size, Y.sources, mats); idx.setdefault(k, len(idx)); flip = rng.integers(2); s = (size - (JOINT, 0 if fin != "slab" else JOINT, JOINT if fin != "slab" else 0)) / nom; r = np.array(r, float); c = np.array(c, float)
                if fin != "slab": d_ = np.clip(rng.normal(0, .013), -.030, .024) + (rng.random() < .05) * -.03; ax_ = 0 if abs(math.sin(r[2])) > .5 else 1; c[ax_] += d_ * side(key, c, ax_); r += rng.normal(0, .0016, 3); s = s * (1 - np.array([rng.uniform(0, .010), 0, rng.uniform(0, .008)]) / size)
                r[2] += math.pi * flip; loc.append(c); rot.append(r); scl.append(s); pk.append(idx[k])
            sources = []
            for k in idx: o = bpy.data.objects.new("block", Y.sources[k]); sources.append(o)
            o = tl.scatter(nm, loc, rot, scl, pk, sources, base=solid); stats[nm] = len(items)
        else: o = bpy.data.objects.new(nm, solid)
        o["component"], o["part"] = key; o["layer"] = 1 if key[1] == "cornice" else LAYER.get(key[0], 0); objs.append(o)
    tri = sum(sum(len(q.vertices) - 2 for q in m.polygons) for m in Y.sources.values()) + sum(sum(len(p.vertices) - 2 for p in me.polygons) for v in Y.unique.values() for me, _ in v); print("blocks", stats, sum(stats.values()), "variants", len(Y.sources), "stored triangles", tri)
    for o in objs: bpy.context.scene.collection.objects.link(o)
    check(objs)
    for o in objs: bpy.context.scene.collection.objects.unlink(o)
    tl.finish(NAME, objs, REPLACES, "Coursed ashlar of separate blocks. Court wall: three courses of 1.6 cubits and a course of cedar beams (1 Kings 6:36). Podium stones of eight and ten cubits follow 7:10, which speaks of Solomon's other buildings. Block sizes, bond, drafted margins and the stepped ramp construction are inferred from Iron Age royal masonry. Call nothing special; stones use one material per finish."); print("saved %.0f MB" % ((core.ASSETS / f"{NAME}.blend").stat().st_size / 1e6))


# ---- browser copy --------------------------------------------------------------------------
def plain_box(size, seed=0, finish="", res=0, wear=None, open_back=False):
    """Stand-in for block_mesh with a box; the larger ones get chamfered arrises."""
    h = np.array(size, float) / 2; b = .022 if sorted(size)[1] > .8 and finish != "" else 0; v, f = [], []
    if not b: return boxes_mesh("b", [(-h, h)])
    c = lambda s, k: [s[i] * (h[i] - (0 if i == k else b)) for i in range(3)]; S_ = [(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]; id = {(s, k): n for n, (s, k) in enumerate((s, k) for s in S_ for k in range(3))}; co = np.array([c(s, k) for s in S_ for k in range(3)])
    tri = lambda *q: f.extend([(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)])
    for k in range(3):
        u, w = (k + 1) % 3, (k + 2) % 3
        for s in (-1, 1):
            q = []
            for a, d in ((-1, -1), (1, -1), (1, 1), (-1, 1)): t = [0] * 3; t[k], t[u], t[w] = s, a, d; q.append(id[tuple(t), k])
            tri(*(q if s > 0 else q[::-1]))
        for a in (-1, 1):
            for d in (-1, 1):  # chamfer along axis k between the faces of u and w
                t0, t1 = [0] * 3, [0] * 3; t0[u] = t1[u] = a; t0[w] = t1[w] = d; t0[k], t1[k] = -1, 1; q = [id[tuple(t0), u], id[tuple(t1), u], id[tuple(t1), w], id[tuple(t0), w]]; tri(*(q[::-1] if a * d > 0 else q))
    return tl.poly_mesh("b", co, np.array(f), smooth_=False)


def web():
    """public/assets/masonry.glb: the same stones, only their visible faces, chamfered where they face the open."""
    global block_mesh, rng
    core.reset(); rng = np.random.default_rng(6); keep = block_mesh; block_mesh = plain_box; M_ = {k: bpy.data.materials.new(k) for k in ("sawu", "bossu", "slabu", "cedar", "bronze", "bronzeDark")}; Y = Yard(); lay_all(Y, M_, M_["cedar"], M_["bronze"], M_["bronzeDark"]); block_mesh = keep
    # what hides what: every stone as an axis-aligned box
    A = np.array([(c - s / 2 if abs(r[2] % math.pi) < .1 or abs(r[2] % math.pi - math.pi) < .1 else c - s[[1, 0, 2]] / 2, c + s / 2 if abs(r[2] % math.pi) < .1 or abs(r[2] % math.pi - math.pi) < .1 else c + s[[1, 0, 2]] / 2) for v in Y.items.values() for c, s, _, r in v] + [b for v in Y.cores.values() for b in v]); lo, hi = A[:, 0], A[:, 1]
    houses = lambda p: (abs(p[0]) < 10.3 and -.3 < p[1] < 60.3) or (abs(p[0]) < 10.3 and -16.2 < p[1] < -5.7) or (abs(p[0]) < 21.2 and -2.2 < p[1] < 71.2 and p[2] < 18.0)  # rooms: lined with timber or gold in the model
    hidden = lambda p: bool(((lo < p) & (hi > p)).all(1).any()); g = tl.GLB(); tex = core.WORK / "ashlar_web.webp"; web_map(tex); T = g.image(tex); mats = {k: g.material(v, rough=.9, map=T, own=True) for k, v in (("saw", "stone"), ("boss", "stoneDark"), ("slab", "paving"))}; own = {"cedar": g.material("cedar", (.36, .2, .1), .7), "bronze": g.material("bronze", (.75, .5, .28), .4, 1.0), "bronzeDark": g.material("bronzeDark", (.45, .3, .18), .5, 1.0)}
    tones = {"saw": ((.62, .505, .345), (.555, .41, .24), (.70, .61, .475)), "boss": ((.51, .41, .275), (.45, .335, .20), (.60, .51, .375)), "slab": ((.47, .385, .27), (.40, .305, .19), (.56, .485, .365))}; R_ = np.random.default_rng(15)
    def tone(fin): t = [np.array(v) for v in tones[fin]]; c = t[0] + (t[1] - t[0]) * max(0, R_.random() * 1.5 - .6); return (c + (t[2] - c) * max(0, R_.random() * 1.8 - .95)) * R_.uniform(.88, 1.1)
    EDGES = [(0, 0, 28), (0, 1, -28), (1, 0, 78), (1, 1, -8), (0, 0, 16), (0, 1, -16), (1, 1, -26)]  # outline of the podium: axis, side, position
    beds_ = {("tmp.court", "paving"): [(-62, 62, -104, 96, -.045)], ("tmp.podium", "platform"): [(-27.95, 27.95, -7.95, 77.95, 2.94), (-15.95, 15.95, -25.95, -7.95, 2.94)]}  # soil seen in the joints
    total = 0
    for key in dict.fromkeys(list(Y.items) + list(Y.unique)):
        bag = {}
        def emit(mat, p, n, uv, c): b = bag.setdefault(mat, [[], [], [], []]); [q.append(np.asarray(v, np.float32)) for q, v in zip(b, (p, n, uv, c))]
        for c, s, fin, r in Y.items.get(key, []):
            turned = abs(math.sin(r[2])) > .5; h = (s[[1, 0, 2]] if turned else s) / 2 - .004; col = tone(fin); off = R_.integers(0, 40, 2) * .37
            for k in range(3):
                u, w = (k + 1) % 3, (k + 2) % 3
                for sg in (-1, 1):
                    edge_ = key[1] == "platform" and fin == "slab" and k < 2
                    if fin == "slab" and not (k == 2 and sg > 0) and not edge_: continue
                    probe = []
                    for a, d in ((0, 0), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)): q = np.array(c, float); q[k] += sg * (h[k] + .06); q[u] += a * h[u]; q[w] += d * h[w]; probe.append(q)
                    if k == 2 and sg < 0 and probe[0][2] < .1: continue
                    if all(hidden(q) for q in probe): continue
                    inner = houses(probe[0])
                    if edge_ and not any(abs(c[i] + (-1) ** j * h[i] - v) < .03 for i, j, v in EDGES if i == k and (sg > 0) == (j == 0)): continue
                    b = 0 if inner or fin == "slab" or (k == 2 and c[2] > 12) else (.045 if fin == "boss" else .026)
                    gap = .004 if b else -.006 if fin != "slab" else .006
                    def pt(a, d, dep, ins):
                        ins = ins if b else gap; q = np.array(c, float); q[k] += sg * (h[k] - dep); q[u] += a * (h[u] - ins); q[w] += d * (h[w] - ins); return q
                    cs = ((-1, -1), (1, -1), (1, 1), (-1, 1)) if sg > 0 else ((-1, 1), (1, 1), (1, -1), (-1, -1)); top = [pt(a, d, 0, b) for a, d in cs]; nn = np.zeros(3); nn[k] = sg; uvw = lambda q: (q[1 if k == 0 else 0] + off[0], (q[1] if k == 2 else q[2]) + off[1]); soil = lambda q: col * (1 - .28 * smooth(1.5, 0, q[2])) if fin != "slab" else col; put = lambda qs, ns, cc: emit(fin, [qs[i] for i in (0, 1, 2, 0, 2, 3)], [ns[i] for i in (0, 1, 2, 0, 2, 3)], [uvw(qs[i]) for i in (0, 1, 2, 0, 2, 3)], [cc[i] for i in (0, 1, 2, 0, 2, 3)]); put(top, [nn] * 4, [soil(q) for q in top])
                    if b:
                        low = [pt(a, d, b * 1.3, -.004) for a, d in cs]
                        for i in range(4):
                            j = (i + 1) % 4; e = np.zeros(3); a, d = np.array(cs[i]) + np.array(cs[j]); e[u], e[w] = np.sign(a), np.sign(d); tl_n = (nn + e) / 1.414
                            put([top[i], low[i], low[j], top[j]], [nn, tl_n, tl_n, nn], [soil(top[i]), col * .28, col * .28, soil(top[j])])
        for x0, x1, y0, y1, z in beds_.get(key, []): q = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]; i6 = (0, 1, 2, 0, 2, 3); emit("slab", [q[i] for i in i6], [(0, 0, 1)] * 6, [q[i][:2] for i in i6], [(.15, .11, .07)] * 6)
        for me, mat in Y.unique.get(key, []) + Y.late.get(key, []):
            o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); p, n, uv, _ = tl.arrays(o); bpy.data.objects.remove(o); name = mat.name.split(".")[0]
            if name in ("sawu", "bossu", "slabu"): f = name[:-1]; ax = np.abs(n).argmax(1); uv = np.where((ax == 0)[:, None], p[:, 1:], np.where((ax == 1)[:, None], p[:, [0, 2]], p[:, :2])) + R_.integers(0, 40, 2) * .37; emit(f, p, n, uv, np.repeat(tone(f)[None], len(p), 0))
            else: emit(name, p, n, uv, np.ones((len(p), 3)))
        for name, b in bag.items():
            p, n, uv, c = (np.concatenate(v) for v in b); p, n, uv, c, ix = tl.weld(p, n, uv, c); stone = name in mats; g.node(f"{key[0]}.{key[1]}.{name}", g.mesh(f"{key[1]}_{name}", p, n, uv, ix, mats[name] if stone else own[name], col=c if stone else None), *key); total += len(ix) // 3; print(".".join(key), name, len(ix) // 3)
    g.save(tl.PUBLIC / f"{NAME}.glb"); print("triangles", total)


def web_map(path, n=1024):
    """Close-grained limestone without joints, level round white, for the stones' own tint to multiply. Covers 1024 / 512 = four cubits."""
    a = tl.read_image(tl.tex_path("worn_rock_natural_01", "diff"), linear=True)[..., :3]; import materials; b = tl.read_image(materials.scan("Travertine009", "col"), linear=True)[..., :3]
    def fit(q): k = q.shape[0] // n; return q[: n * k, : n * k].reshape(n, k, n, k, 3).mean((1, 3)) if k > 1 else q[:n, :n]
    f = lambda q: (lambda l: l / l.mean())(fit(q) @ np.array([.2126, .7152, .0722], np.float32)); v = .86 * f(a) ** .55 * f(b) ** .9; tl.write_image(np.repeat(np.clip(v, 0, 1)[..., None], 3, -1), path, "WEBP", quality=72); print("ashlar map", pathlib.Path(path).stat().st_size)


def true_bounds(o):
    """Bounds including instances."""
    dg = bpy.context.evaluated_depsgraph_get(); lo, hi = np.full(3, 1e9), np.full(3, -1e9); cache = {}
    for it in dg.object_instances:
        if (it.parent or it.object).original != o and it.object.original != o: continue
        me = it.object.data
        if me.name not in cache: a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); cache[me.name] = a.reshape(-1, 3)
        a = cache[me.name]
        if not len(a): continue
        M = np.array(it.matrix_world); q = a @ M[:3, :3].T + M[:3, 3]; lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
    return lo, hi


def check(objs):
    ref = core.load_model("temple", only=set(REPLACES)); bpy.context.view_layer.update(); worst = 0
    for o in objs:
        k = (o["component"], o["part"]); a, b = core.bounds([r for r in ref if (r["component"], r["part"]) == k]); c, d = true_bounds(o); e = np.abs((d - c) / (b - a) - 1).max() * 100; worst = max(worst, e); print("%-28s was %s now %s size error %.2f%%" % (".".join(k), np.round(np.r_[a, b], 2), np.round(np.r_[c, d], 2), e))
    print("worst %.2f%%" % worst)
    for r in ref: bpy.data.objects.remove(r)


SHOTS = {"corner": ((-30, 9, 78), (0, 12, 8), 40, "day"), "front": ((-24, 3.6, 78), (2, 13, 10), 24, "day"), "wall": ((-52, 3.6, -20), (-61, 2.2, -34), 28, "day"), "steps": ((-7, 3.6, 39), (3, 5, 22), 26, "day"), "high": ((-70, 40, 66), (0, 10, -10), 30, "day"), "window": ((-30, 26, -2), (-13, 23.5, -12), 45, "day"), "gate": ((14, 3.6, 70), (0, 5, 104), 26, "day"), "ramp": ((-30, 4.0, 74), (-18, 4, 62), 26, "day")}


def shots(names, w=800, h=500, spp=32, env=True, out=None):
    core.reset(); import materials as M
    core.load_asset(NAME, material=M.get)
    if env and (core.ASSETS / "env_moriah.blend").exists(): core.load_asset("env_moriah")
    core.load_model("temple", skip=set(REPLACES) | {("tmp.lampstands", "flame")}, material=M.get)
    for nm in names: p, t, lens, time = SHOTS[nm]; core.camera(p, t, lens); sky.apply(time, "temple"); core.render(out or core.SHOTS / f"{NAME}_{nm}.png", w, h, spp)


if __name__ == "__main__":
    a = sys.argv[1:] or ["build", "web"]
    if "build" in a: build()
    if "web" in a: web()
    if "shots" in a:
        with tl.turn(): shots(a[a.index("shots") + 1].split(","))
