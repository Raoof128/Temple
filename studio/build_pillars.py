"""Jachin and Boaz (1 Kings 7:15-22, 41-42; 2 Chronicles 3:15-17): cast shafts, network, seven chain wreaths, pomegranates, lily work."""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Matrix, Vector
import core, sculpt_lib as S

R = 12 / (2 * math.pi); pi = math.pi; WHO = {"tmp.jachin": (-5.4, 0.0), "tmp.boaz": (5.4, 2.1)}
BELLY = [(R + .06, .0), (R + .17, .05), (R + .17, .13, "c"), (R + .05, .20), (R + .06, .26), (2.16, .55), (2.36, .90), (2.42, 1.22), (2.375, 1.62), (2.22, 1.94), (2.00, 2.20), (1.84, 2.38)]
rr = lambda h: np.interp(h, [p[1] for p in BELLY], [p[0] for p in BELLY])
on = lambda a, h, off=0.0: np.array([math.cos(a) * (rr(h) + off), math.sin(a) * (rr(h) + off), 18 + h])


def shaft(seg=420, rows=700):
    P, _ = S.profile([(R - .012, 0), (R, .02, "c"), (R, 9), (R, 17.98, "c"), (R - .012, 18.0), (R - .16, 18.0)], rows); r, A, Z, f = S.lathe(P, seg); d, m = S.cast_marks(A, Z, R, .05, 17.9, (3.05, 6.1, 9.0, 12.05, 15.0), 4, 46, 5); r = r + d * (np.abs(P[:, :1] - R) < .01); v = S.polar(r, A, Z); n = S.normals(v, f); v = S.cast_skin(v, n, 5, .85, 1.7); a, h = A.ravel(), Z.ravel()
    c = float(np.hypot(v[:, 0], v[:, 1])[(h > 1) & (h < 17)].mean()); v[:, :2] *= R / c                      # a line of twelve cubits
    w = np.zeros((len(v), 3)); b = S.fbm(v * [1, 1, .6], 1.3, 5, .6, 2); warp = .22 * S.vnoise(np.stack([a * R / .5, h / .5], 1), 1.0, 31); drip = S.fbm(np.stack([a * R / .13 + warp, h / 5 + .8 * S.vnoise(np.stack([a * R / .09, h * 0], 1), 1.0, 33)], 1), 1.0, 4, .55, 7); fine = S.fbm(v, .10, 3, .6, 3)
    w[:, 0] = S.smoothstep(1.6, 2.8, h) * S.smoothstep(4.6, 3.6, h) * (.30 + .4 * b); w[:, 1] = .62 * m.ravel() + .55 * S.smoothstep(.55, .0, h + .22 * b) + .45 * S.smoothstep(17.6, 18.0, h) + .34 * S.smoothstep(.02, .50, drip) + .26 + .26 * S.smoothstep(-.3, .4, b) + .06 * fine; w[:, 2] = .26 * S.smoothstep(.35, .70, drip) * S.smoothstep(12, 17.8, h); return v, f, w


def footing():
    """Stone collar the bronze foot stands in: a worn torus on a plinth disc."""
    P, _ = S.profile([(R + .012, .0), (R + .012, .20), (R + .03, .235, "c"), (R + .10, .30), (R + .24, .315), (R + .38, .27), (R + .45, .17), (R + .42, .08, "c"), (R + .50, .075), (R + .59, .055), (R + .60, .0)], 70); r, A, Z, f = S.lathe(P, 260); v = S.polar(r, A, Z); n = S.normals(v, f); v = v + n * (.010 * S.fbm(v, .7, 4, .55, 4) - .02 * np.clip(S.fbm(v, .16, 3, .6, 8) - .42, 0, 1) * 1.5)[:, None]; v[:, 2] = np.maximum(v[:, 2], 0); return v, f[:, ::-1], np.zeros((len(v), 3))


def bowl():
    """The belly, its mouldings, and the cup hidden inside the lily."""
    prof = [(R - .3, 0), (R + .02, 0, "c"), *BELLY, (1.72, 2.62), (1.66, 3.05), (1.70, 3.5), (1.82, 4.0), (1.93, 4.36), (1.99, 4.66), (2.02, 4.84), (2.075, 4.90, "c"), (2.10, 4.93), (2.095, 4.975), (2.05, 5.0), (1.98, 4.985), (1.93, 4.88), (1.86, 4.50), (1.70, 4.02), (1.45, 3.72), (.9, 3.52), (.02, 3.46)]
    P, _ = S.profile(prof, 330); r, A, Z, f = S.lathe(P, 480); d, m = S.cast_marks(A, Z, 2.3, .3, 2.1, (), 5, 9, 9); v = S.polar(r + d, A, Z + 18); n = S.normals(v, f); cv = S.cast_skin(v, n, 8, .9, 1.4); h = Z.ravel(); b = S.fbm(v, .7, 4, .6, 3); fine = S.fbm(v, .09, 3, .6, 4); w = np.stack([.30 * np.clip(b, 0, 1) + .6 * np.exp(-((h - .09) / .03) ** 2), .40 * m.ravel() + .55 * np.exp(-((h - .22) / .06) ** 2) + .32 * S.smoothstep(.45, .6, h) * S.smoothstep(1.95, 1.8, h) + .75 * S.smoothstep(2.1, 2.45, h) + .1 * fine, (.35 * S.smoothstep(1.5, 2.2, h) + .22) * S.smoothstep(-.2, .5, b + .4 * fine)], 1)
    parts = [(cv, f, w)]; a = np.linspace(0, 2 * pi, 900, endpoint=False); ring = lambda h_, off: np.stack([np.cos(a) * (rr(h_) + off), np.sin(a) * (rr(h_) + off), np.full_like(a, 18 + h_)], 1); out = np.stack([np.cos(a), np.sin(a), a * 0], 1)
    for h_, q in ((.505, .040), (1.955, .040)): parts.append(S.rope(ring(h_, q * .55), out, q, 12, 3, .115, .20, True))
    b2 = np.stack([np.cos(a) * 1.905, np.sin(a) * 1.905, np.full_like(a, 20.385)], 1); parts.append(S.rope(b2, out, .050, 14, 3, .14, .20, True)); parts.append(S.rope(b2 * [1.045, 1.045, 1] - [0, 0, .078], out, .030, 10, closed=True))
    return S.join(parts)


def network():
    """Two families of cords crossing over and under across the belly, with a stud where they knot."""
    parts, N, lo, hi = [], 40, .52, 1.94; rng = np.random.default_rng(4); turn = .48; cross = 2 * turn * N / (2 * pi)          # crossings met by each cord
    for s in (-1, 1):
        for i in range(N):
            t = np.linspace(0, 1, 74); h = lo + (hi - lo) * t; a = i / N * 2 * pi + s * (t - .5) * turn + rng.normal(0, .0015); weave = np.cos(pi * (t * cross + i * 0) + (0 if s > 0 else pi)) * .016; off = .030 + weave * np.sin(pi * np.clip(t, 0, 1)) ** .3; P = np.stack([on(x, y, o) for x, y, o in zip(a, h, off)]); Nn = np.stack([np.cos(a), np.sin(a), a * 0], 1); parts.append(S.rope(P, Nn, .0225, 8, 2, .085, .16, phase=rng.uniform(0, 3)))
    return S.join(parts)


def link(l=.215, b=.118, r=.0245):
    """One forged-looking link: an oval of wire with a scarf joint."""
    t = np.linspace(0, 2 * pi, 40, endpoint=False); c, s = np.cos(t), np.sin(t); p = 2.6; x = np.sign(c) * np.abs(c) ** (2 / p) * (l / 2 - r); y = np.sign(s) * np.abs(s) ** (2 / p) * (b / 2 - r); P = np.stack([x, y, 0 * x], 1); v, f, w = S.rope(P, np.stack([c, s, 0 * c], 1), r, 10, closed=True, taper=1 + .13 * np.exp(-((t - 4.6) / .16) ** 2) - .05 * np.exp(-((t - 4.95) / .08) ** 2)); inner = np.clip(-(v[:, 0] * np.repeat(c, 10) + v[:, 1] * np.repeat(s, 10)) + np.repeat(np.hypot(x, y), 10), 0, 1); w = np.stack([.45 + .3 * np.clip(np.abs(v[:, 2]) / r, 0, 1), np.clip(inner * 18, 0, .7), np.clip(inner * 10, 0, .3)], 1); return v, f, w


def chain_spots():
    """Seven festoons of links lying on the network, tightened or slack by a finger from one to the next."""
    out, rng = [], np.random.default_rng(12)
    for i in range(7):
        a0, a1 = i / 7 * 2 * pi, (i + 1) / 7 * 2 * pi; sag = .98 + rng.normal(0, .025); t = np.linspace(0, 1, 400); u = 2 * t - 1; cat = (np.cosh(1.9 * u) - 1) / (math.cosh(1.9) - 1); h = 1.80 - sag * (1 - cat); P = np.stack([on(a0 + (a1 - a0) * x, y, .088) for x, y in zip(t, h)]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = int(round(s[-1] / .158)); q = np.linspace(s[-1] / n / 2, s[-1] - s[-1] / n / 2, n)
        for k, x in enumerate(q):
            p = np.array([np.interp(x, s, P[:, j]) for j in range(3)]); d = np.array([np.interp(x + .03, s, P[:, j]) - np.interp(x - .03, s, P[:, j]) for j in range(3)]); d = Vector(d).normalized(); o = Vector((p[0], p[1], 0)).normalized(); o = (o - d * o.dot(d)).normalized(); y = o.cross(d); M = Matrix(((d.x, y.x, o.x, p[0]), (d.y, y.y, o.y, p[1]), (d.z, y.z, o.z, p[2]), (0, 0, 0, 1))); out.append(M @ Matrix.Rotation((pi / 4 if k % 2 else -pi / 4) + rng.normal(0, .10), 4, "X"))
    return out


def boss():
    """Rosette that carries the ends of two festoons."""
    P, _ = S.profile([(.001, .085), (.022, .083), (.040, .066), (.046, .050, "c"), (.075, .062), (.115, .050), (.135, .022), (.137, -.02)], 40); r, A, Z, f = S.lathe(P, 72); g = S.smoothstep(.05, .08, r); Z = Z - .020 * g * np.abs(np.sin(A * 4)) ** .6 * 0 - .016 * g * np.exp(-((np.mod(A * 8 / (2 * pi), 1) - .5) / .10) ** 2); r = r * (1 - .10 * g * np.exp(-((np.mod(A * 8 / (2 * pi), 1) - .5) / .16) ** 2)); v = S.polar(r, A, Z); e = np.exp(-((np.mod(A * 8 / (2 * pi), 1) - .5) / .12) ** 2) * g; return v, f[:, ::-1], np.stack([(.6 * (1 - e)).ravel(), (.7 * e + .6 * np.exp(-((r - .048) / .01) ** 2)).ravel(), (.3 * e).ravel()], 1)


def pomegranate(i=0, q=.067):
    """Fruit hanging by a loop, faintly six-sided, its calyx open below in six pointed sepals."""
    P, _ = S.profile([(.001, .985), (.10, .975), (.16, .93, "c"), (.40, .90), (.78, .62), (.97, .20), (.985, -.14), (.84, -.52), (.55, -.80), (.33, -.905), (.275, -.96, "c"), (.285, -1.08), (.33, -1.22), (.42, -1.40), (.50, -1.52), (.485, -1.545), (.38, -1.38), (.25, -1.16), (.16, -1.06), (.001, -1.04)], 92); r, A, Z, f = S.lathe(P, 60); lobe = np.cos(6 * A + i); body = S.smoothstep(-.92, -.6, Z) * S.smoothstep(.97, .6, Z); r = r * (1 + .022 * lobe * body + .02 * np.cos(A * 2 + i * 2) * body); saw = np.abs(np.mod(A * 6 / (2 * pi), 1) - .5) * 2; low = S.smoothstep(-1.06, -1.54, Z); Z = Z + low * .34 * (1 - saw) ** 1.0 * 1.05; r = r * (1 - low * .16 * (1 - saw)); v = S.polar(r, A, Z); n = S.normals(v, f); v = v + n * (.018 * S.fbm(v, .5, 3, seed=i))[:, None]; up = v[:, 2]; w = np.stack([.55 * np.clip(1 - np.abs(up) * .8, 0, 1) + .5 * low.ravel() * saw.ravel(), .7 * np.exp(-((up + .95) / .07) ** 2) + .5 * np.exp(-((up - .93) / .05) ** 2) + .6 * np.exp(-((r.ravel() - .15) / .1) ** 2) * (up < -1), .28 * S.smoothstep(.2, .9, up)], 1); t = np.linspace(0, 2 * pi, 18, endpoint=False); lp = S.rope(np.stack([np.cos(t) * .16, t * 0, 1.10 + np.sin(t) * .16], 1), np.stack([np.cos(t), t * 0, np.sin(t)], 1), .055, 7, closed=True)
    v, f, w = S.join([(v, f, w), lp]); return v * q, f, w


def petal(outer=True, seed=0):
    """A lily petal four cubits long from the root hidden behind the network to its curled tip."""
    path = [(1.80, 19.0), (1.80, 19.8), (1.755, 20.6), (1.80, 21.3), (1.98, 21.95), (2.30, 22.50), (2.64, 22.835), (2.86, 22.88), (2.962, 22.73), (2.945, 22.55)] if outer else [(1.74, 19.0), (1.74, 19.8), (1.70, 20.6), (1.74, 21.3), (1.88, 21.95), (2.12, 22.50), (2.40, 22.85), (2.62, 22.945), (2.765, 22.86), (2.80, 22.71)]
    P, s = S.profile(path, 150); u = s / s[-1]; cols = 91; v = np.linspace(-1, 1, cols); U, Vv = np.meshgrid(u, v, indexing="ij"); wd = np.interp(u, [0, .15, .35, .55, .72, .85, .94, 1], [.42, .50, .62, .80, .86, .66, .34, .035]) * (1 if outer else .94); rng = np.random.default_rng(seed)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); Nn = np.stack([T[:, 1], -T[:, 0]], 1)          # outward and up from the petal face
    a = np.abs(Vv); rib = .050 * np.exp(-(Vv / .055) ** 2) * (1 - U) ** .4 + .014 * np.exp(-((a - .07) / .03) ** 2) * -1 * (1 - U) ** .4; vein = .0075 * np.cos(Vv * 34 + 2.2 * np.sin(U * 3) * np.sign(Vv)) * S.smoothstep(.10, .25, a) * S.smoothstep(.98, .85, a) * S.smoothstep(.30, .5, U) * S.smoothstep(1, .85, U); keel = -.16 * a ** 2 * S.smoothstep(.25, .6, U) * wd[:, None]; roll = .045 * S.smoothstep(.80, 1.0, a) * S.smoothstep(.35, .6, U); ruff = .045 * np.sin(U * 15 + seed + 2 * np.sign(Vv)) * a ** 2.5 * S.smoothstep(.45, .7, U) * S.smoothstep(1.0, .8, U)
    d = rib + vein + keel + roll + ruff; r = P[:, None, 0] + Nn[:, None, 0] * d; z = P[:, None, 1] + Nn[:, None, 1] * d; lat = Vv * wd[:, None] + .03 * np.sin(U * 5 + seed) * U; ang = lat / np.maximum(r, 1.2) * (.94 if outer else 1); G = np.stack([r * np.cos(ang), r * np.sin(ang), z], -1); thick = np.interp(u, [0, .5, .9, 1], [.075, .070, .052, .040])[:, None] * np.ones(cols); vv, f = S.sheet(G, thick); n = S.normals(vv, f); vv = S.cast_skin(vv, n, seed, .7)
    edge = S.smoothstep(.90, .99, a) * S.smoothstep(.3, .6, U); tip = S.smoothstep(.82, .95, U); g = np.exp(-((a - .10) / .05) ** 2) * (1 - U) ** .4; low = S.smoothstep(.45, .30, U); b = S.fbm(G.reshape(-1, 3), .6, 4, .6, seed).reshape(U.shape); face = np.stack([.75 * edge + .35 * np.exp(-(Vv / .06) ** 2) * (1 - U) + .4 * tip * (.7 + b), .55 * g + .55 * low + .22 * S.smoothstep(.1, .5, -np.cos(Vv * 34)) * S.smoothstep(.4, .6, U) * .6, .42 * S.smoothstep(-.1, .5, b) * S.smoothstep(.55, .85, U) * (1 - edge) + .25 * low], -1).reshape(-1, 3); back = face * [1, .9, .6] + [0, .12, .1]; return vv, f, np.vstack([face, back])


def spots(turn=0.0):
    """Placement of repeated pieces on one pillar: {part: [(matrix, variant)]}."""
    rng = np.random.default_rng(8); out = {"pomegranate": [], "wreath": [], "boss": [], "lily": []}
    for h, k in ((.375, 0), (2.095, .5)):
        for i in range(100): a = (i + k) / 100 * 2 * pi; off = .045 if h < 1 else .052; p = on(a, h, off); out["pomegranate"].append((Matrix.Translation(p) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation((-.42 if h < 1 else -.62) + rng.normal(0, .03), 4, "Y") @ Matrix.Rotation(rng.normal(0, .05), 4, "X") @ Matrix.Rotation(rng.uniform(0, 6.3), 4, "Z") @ Matrix.Diagonal((1, 1, 1, 1)), int(rng.integers(3))))
    out["wreath"] = [(m, 0) for m in chain_spots()]
    for i in range(7): a = i / 7 * 2 * pi; out["boss"].append((Matrix.Translation(on(a, 1.80, .050)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(pi / 2 - .30, 4, "Y"), 0))
    for i in range(8):
        for s in (0, 1): out["lily"].append((Matrix.Rotation((i + s * .5) / 8 * 2 * pi + rng.normal(0, .012), 4, "Z"), s * 2 + i % 2))
    return out


def meshes(mk):
    return {"shaft": [mk("pillar.shaft", shaft(), "bronze")], "footing": [mk("pillar.footing", footing(), "stoneDark")], "capital": [mk("pillar.capital", bowl(), "bronze")], "network": [mk("pillar.network", network(), "bronzeDark")], "pomegranate": [mk(f"pillar.pomegranate{i}", pomegranate(i), "bronze") for i in range(3)], "wreath": [mk("pillar.link", link(), "bronze")], "boss": [mk("pillar.boss", boss(), "bronze")], "lily": [mk(f"pillar.lily{i}", petal(i < 2, i * 3 + 1), "bronze") for i in range(4)]}


def assemble(M):
    objs, sp = [], spots()
    for who, (x, turn) in WHO.items():
        B = Matrix.Translation(core.V(x, 3, 20.5)) @ Matrix.Rotation(turn, 4, "Z")
        for part in ("shaft", "footing", "capital", "network"): objs.append(S.obj(f"{who[4:]}.{part}", M[part][0], B, who, part))
        for part, L in sp.items():
            for m, i in L: objs.append(S.obj(f"{who[4:]}.{part}", M[part][i], B @ m, who, "wreath" if part == "boss" else part))
    return objs


def build(web=True):
    core.reset(); hi = {}
    def mk(n, p, mat): v, f, w = p; f = S.orient(v, f); me = S.decimated(S.to_mesh(n, v, f, mat, w), {"pillar.shaft": 260000, "pillar.capital": 270000}.get(n, 10 ** 7), n); me.shade_smooth(); S.box_uv(me); print(n, len(S.arrays(me)[1]), "tris", v.min(0).round(3), v.max(0).round(3), flush=True); return me
    M = meshes(mk); objs = assemble(M); lo, up = core.bounds([o for o in objs if o["component"] == "tmp.jachin"]); print("jachin bounds", (lo - np.array(core.V(-5.4, 3, 20.5))).round(3), (up - np.array(core.V(-5.4, 3, 20.5))).round(3), flush=True)
    core.save_asset("pillars", objs, [(w, p) for w in WHO for p in ("shaft", "footing", "capital", "lily", "network", "pomegranate", "wreath")], "Shaft 18 high, 12 around. Capital 5 high, lily petals 4 long from behind the network to the top. Each network carries 100 pomegranates in each of two rows and seven chain festoons.")
    if web: web_copy(M)
    return objs


def web_copy(M):
    T = {"shaft": 1500, "footing": 300, "capital": 4200, "network": 8800, "pomegranate": 76, "wreath": 60, "boss": 90, "lily": 560}; L = {}
    for part, ms in M.items():
        L[part] = []
        for me in ms:
            mat = me.materials[0].name; src = me
            if part == "network": src = web_network()
            l = S.decimated(src, T[part], "web." + me.name); l.shade_smooth(); nm = None
            if part in ("lily", "capital", "shaft"): nm = S.bake_normal(me, l, {"lily": 512, "capital": 1024, "shaft": 1024}[part], .06, me.name + ".nor")
            L[part].append(S.web_mesh(l, mat, nm))
    for o in list(bpy.context.scene.objects): bpy.data.objects.remove(o)
    S.save_glb("pillars", assemble(L), 90000, 74)


def web_network():
    parts, N = [], 40
    for s in (-1, 1):
        for i in range(N): t = np.linspace(0, 1, 7); h = .52 + 1.42 * t; a = i / N * 2 * pi + s * (t - .5) * .48; parts.append(S.rope(np.stack([on(x, y, .03) for x, y in zip(a, h)]), np.stack([np.cos(a), np.sin(a), a * 0], 1), .024, 4))
    v, f, w = S.join(parts); return S.to_mesh("lownet", v, f, "bronzeDark", w)


def quick(out):
    """Fast look at one capital without a render."""
    core.reset(); raw = {}
    M = meshes(lambda n, p, mat: raw.setdefault(n, (p[0], S.orient(p[0], p[1]), p[2]))); it = [raw["pillar.capital"], raw["pillar.network"]]; v, f, w = raw["pillar.shaft"]; it.append((v, f, w)); key = {"pomegranate": "pillar.pomegranate{}", "wreath": "pillar.link", "boss": "pillar.boss", "lily": "pillar.lily{}"}
    for part, L in spots().items():
        for m, i in L:
            if part != "lily" and m.translation.y > .3: continue
            it.append(S.moved(raw[key[part].format(i)], m))
    it = [(v, np.where(f < 0, f[:, :1], f), w) for v, f, w in it]; S.quick(pathlib.Path(out) / "pillar.png", it, [(0, 3, (0, 0, 20.4), 6.4), (8, 0, (0, -2.4, 19.3), 1.9), (0, 38, (0, 0, 21.6), 6.4)], size=(760, 760))


def shots(out, names, w=800, h=600, spp=32):
    core.reset(); col = core.load_asset("pillars"); S.preview(list(col.all_objects)); S.court_light(sun=(.80, 0, -.62), floor_z=3.0); c = core.V(-5.4, 3, 20.5); P = lambda x, y, z: Vector(c) + Vector((x, y, z))
    v = {"capital": (P(3.2, -11.5, 15.5), P(0, 0, 20.3), 60), "net": (P(1.4, -6.2, 18.6), P(.3, -2.3, 19.25), 55), "pair": (P(9.5, -27, 3.5), P(5.4, 0, 11.0), 32), "foot": (P(2.5, -6.5, 3.8), P(0, -1.2, 1.5), 40)}
    for k in names: S.eye(*v[k]); core.render(pathlib.Path(out) / f"pillar_{k}.png", w, h, spp)


if __name__ == "__main__":
    if "shot" in sys.argv:
        i = sys.argv.index("shot")
        shots(sys.argv[i + 1], sys.argv[i + 2].split(","))
    elif "quick" in sys.argv: quick(sys.argv[-1])
    elif "noweb" in sys.argv: build(False)
    else: build()
