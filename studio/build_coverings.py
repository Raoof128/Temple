"""The four coverings of the tent: linen with cherubim, goat hair, red ram skins, tachash skins.

  python build_coverings.py sim        simulate the four layers, one on top of the other, into work/cover_*.npz
  python build_coverings.py [test]     dress them and save (runs the simulation first if it is missing)

u runs across the tent (-14..14 for the linen), l runs back from the front edge. Both are measured along the cloth.
"""
import math, sys
import bpy, numpy as np
import core, cloth_lib as C
from cloth_lib import noise, Cloth, Mesh

T4 = 4 / 24; WALLX, TOPZ = 5 + T4, 10.135; XB, YB = 5 + T4 + .15, 30 + 2 * T4 + .15
LAY = dict(linen=(14, 0, 40), goat=(15, -2, 42), ram=(13.5, -.6, 38), tachash=(11.75, -.4, 36))
GAP = dict(goat=.040, ram=.042, tachash=.050); FILE = lambda k: core.WORK / f"cover_{k}.npz"
TIES = [(s, 1.5 + i * 3.4) for s in (-1, 1) for i in range(9)]; BACK = [-3.9 + i * 2.6 for i in range(4)]
MAPS = lambda n: {k: core.TEX / f"woven_{n}" / f"{k}.png" for k in ("diff", "nor", "rough")}


def frame():
    """Boards, bars, rings, the pillar heads at the door and the veil line: everything the cloth can lie on."""
    b = [[s * (5 + T4 / 2), 15, TOPZ / 2 + .07, T4 / 2, 15.05, TOPZ / 2 - .07, .03] for s in (-1, 1)] + [[0, 30 + T4, TOPZ / 2 + .07, 5 + T4, T4, TOPZ / 2 - .07, .03]]
    b += [[x, -.22, 9.785, .26, .26, .15, .03] for x in (-4.7, -2.35, 0, 2.35, 4.7)] + [[x, -.22, 5, .18, .18, 4.9, .03] for x in (-4.7, -2.35, 0, 2.35, 4.7)] + [[x, 20, 9.9, .16, .16, .135, .03] for x in (-3.75, -1.25, 1.25, 3.75)] + [[0, 19.70, 9.90, 5, .13, .09, .05], [0, -.53, 9.48, 5, .10, .10, .05]]
    c = [[s * XB, 0, z, s * XB, 30, z, .13] for s in (-1, 1) for z in (2, 5, 8)] + [[-5, YB, z, 5, YB, z, .13] for z in (2, 5, 8)]
    c += [[s * XB, .75 + 1.5 * i - .03, z, s * XB, .75 + 1.5 * i + .03, z, .195] for s in (-1, 1) for z in (2, 5, 8) for i in range(20)] + [[-3.75 + 1.5 * i - .03, YB, z, -3.75 + 1.5 * i + .03, YB, z, .195] for z in (2, 5, 8) for i in range(6)]
    return np.array(b, np.float32), np.array(c, np.float32)


def start(U, L):
    """The sheet as people would throw it over: flat on the roof, sides half way down, corners fanned."""
    ox, oy, of = np.clip(np.abs(U) - 5.55, 0, None), np.clip(L - 30.75, 0, None), np.clip(-L - .75, 0, None); a = math.radians(52); d = np.hypot(ox, oy)
    return np.stack([np.sign(U) * (np.minimum(np.abs(U), 5.55) + ox * math.cos(a)), np.clip(L, -.75, 30.75) + oy * math.cos(a) - of * math.cos(a), TOPZ + .12 - d * math.sin(a) - of * math.sin(a)], -1)


def smooth_normals(P):
    n = C.normals(P)
    for _ in range(2): n[1:-1] = (n[:-2] + 2 * n[1:-1] + n[2:]) / 4; n[:, 1:-1] = (n[:, :-2] + 2 * n[:, 1:-1] + n[:, 2:]) / 4; n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
    return n


def onto(prev, us, ls, gap):
    """Start one layer as the layer below, pushed outwards, with any extra cloth hanging on."""
    P, pu, pl = prev; N = smooth_normals(P); iu = np.interp(us, pu, np.arange(len(pu))); il = np.interp(ls, pl, np.arange(len(pl))); Q = C.resample(P, iu, il) + C.resample(N, iu, il) * gap; U, L = np.meshgrid(us, ls)
    Q[..., 2] -= np.clip(np.abs(U) - pu[-1], 0, None) + np.clip(L - pl[-1], 0, None); f = np.clip(pl[0] - L, 0, None); Q[..., 1] -= np.minimum(f, .8); Q[..., 2] -= np.clip(f - .8, 0, None); Q[..., 2] = np.maximum(Q[..., 2], .05); return Q


def simulate(name, prev, seed, grid=.16):
    h, l0, l1 = LAY[name]; us = np.linspace(-h, h, int(round(2 * h / grid)) + 1); ls = np.linspace(l0, l1, int(round((l1 - l0) / grid)) + 1); U, L = np.meshgrid(us, ls); hide = name in ("ram", "tachash")
    P = start(U, L) if prev is None else onto(prev, us, ls, GAP[name] * 1.3); P += (.02 if prev is None else .004) * noise(U * .8, L * .8, seed)[..., None]
    mass = np.ones(U.shape); mass[(np.abs(U) > h - .2) | (L < l0 + .2) | (L > l1 - .2)] = 1.5; kw = dict(bend=dict(linen=1.2e-5, goat=5e-6, ram=2.2e-6, tachash=1.6e-6)[name], shear=4e-6 if hide else 8e-6, rest_noise=.012 if hide else .008, seed=seed)
    us_ = np.ones(U.shape); us_[np.abs((L - l0) % 4 - 0) < grid * .6] = .985 if not hide else 1; c = Cloth(us, ls, P, mass=mass, uscale=us_, **kw); c.box, c.cap = frame(); c.gap[:] = .012 if prev is None else .05
    if prev is not None: Q, pu, pl = prev; q = C.quads(*Q.shape[:2]); c.mesh = (np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).astype(np.int32), np.ascontiguousarray(Q.reshape(-1, 3), np.float32), np.ascontiguousarray(smooth_normals(Q).reshape(-1, 3), np.float32))
    ox, oy = np.clip(np.abs(U) - 5.6, 0, None).ravel(), np.clip(L - 30.8, 0, None).ravel(); cor = np.clip(np.minimum(ox, oy) / 1.2, 0, 1); sg = np.sign(U).ravel(); side = (ox > .4) & (cor < .1); back = (oy > .4) & (cor < .1); thick = dict(linen=.13, goat=.105, ram=.09, tachash=.07)[name]; g = GAP.get(name, .03)

    def pull(cl, t):  # corner ears are folded round and tied flat against the back; hands and ropes press the sides in a little
        k = min(1, max(0, t - (.9 if prev is None else .1)) / .7); cl.acc[:, 0] = -sg * cor * 15 * k - sg * side * 1.5; cl.acc[:, 1] = -cor * 13 * k * (cl.x[:, 1] > 30.4) - back * 1.5
        cl.wind[:, 0] = .5 * noise(U.ravel() * .25 + t, L.ravel() * .3, seed + 3, 2); cl.wind[:, 1] = .4 * noise(U.ravel() * .3, L.ravel() * .3 - t, seed + 4, 2); cl.wind[:, 2] = .5 * noise(U.ravel() * .3 + 5, L.ravel() * .3 + t, seed + 5, 2)

    tie = []
    if name == "tachash":
        for s, y in TIES: i = c.nearest(s * 9.42, y); tie.append((i, np.array([s * (XB + .16 + .5), y, 6.5])))
        for x in BACK: i = c.nearest(x, 35.86); tie.append((i, np.array([x, YB + .75, 5.4])))
    ids = [i for i, _ in tie]; p0 = c.x[ids].copy() if ids else None; to = np.array([p for _, p in tie]) if ids else None
    if ids: c.pin(ids)

    def before(cl, t):
        pull(cl, t)
        if ids: k = min(1, t / 1.2); k = k * k * (3 - 2 * k); cl.x[ids] = p0 * (1 - k) + to * k
    secs = 5.5 if prev is None else 2.4; c.run(secs, dt=1 / 1200, damp=1.6 if prev is None else 3, drag=.35, chunk=.04, before=before, mu=.55, sthick=thick, sdepth=.42, cgap=g, cdepth=.22, every=8)
    c.run(1.0, dt=1 / 1600, damp=9, drag=.2, chunk=.04, before=lambda cl, t: before(cl, 9), mu=.8, sthick=thick, sdepth=.42, cgap=g, cdepth=.22, every=8); print(f"[cover] {name} coarse", c.strain(), c.x.min(0), c.x.max(0), flush=True)
    f = C.refine(c, 2, **{**kw, "rest_noise": .016}); f.x += (.006 * noise(f.uv[:, 0] * 2.2, f.uv[:, 1] * 2.2, seed + 8, 2))[:, None] * C.normals(f.grid()).reshape(-1, 3).astype(np.float32); f.acc[:] = C.resample(c.acc.reshape(c.nv, c.nu, 3), np.arange(f.nu) / 2, np.arange(f.nv) / 2).reshape(-1, 3)
    if ids: j = [f.nearest(*c.uv[i]) for i in ids]; f.pin(j, to)
    f.run(.7, dt=1 / 2000, damp=4, mu=.8, sthick=min(thick, .07), sdepth=.24, cgap=g, cdepth=.2, every=8); f.run(.25, dt=1 / 2400, damp=25, mu=.9, sthick=min(thick, .07), sdepth=.24, cgap=g, cdepth=.2, every=8)
    Q = f.grid(); mid = np.argmin(np.abs(f.us)); print(f"[cover] {name} {Q.shape} strain {f.strain()}, roof middle z at l=5,10,15,25: {[round(float(Q[np.argmin(np.abs(f.vs - v)), mid, 2]), 2) for v in (5, 10, 15, 25)]}, x {Q[..., 0].min():.2f}..{Q[..., 0].max():.2f}, y {Q[..., 1].min():.2f}..{Q[..., 1].max():.2f}, low {Q[..., 2].min():.2f}", flush=True)
    np.savez_compressed(FILE(name), P=Q.astype(np.float32), us=f.us, ls=f.vs); return Q, f.us.astype(float), f.vs.astype(float)


def layer(name, tidy=False):
    """A simulated layer. tidy: small corrections for dressing only, the next layer is still simulated on the raw cloth."""
    d = np.load(FILE(name)); P, us, ls = d["P"].astype(float), d["us"].astype(float), d["ls"].astype(float)
    if tidy:
        w = (np.clip((1.3 - P[..., 2]) / .6, 0, 1) * np.clip((P[..., 1] - 30.4) / .4, 0, 1))[..., None]; raw = P.copy()  # cloth lying in a heap keeps soft folds, not creases one thread wide
        for _ in range(3): q = P.copy(); q[1:-1, 1:-1] = (P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 4; P = P + (q - P) * w * .6
        if name == "linen":  # the corner that reaches the ground is tucked in under the goat hair
            k = np.clip((1.0 - P[..., 2]) / .7, 0, 1); k = k * k * (3 - 2 * k); sq = lambda v, lim: np.where(v > lim, lim + (v - lim) * (1 - .72 * k), v); P[..., 1] = sq(P[..., 1], 30.95); P[..., 0] = np.sign(P[..., 0]) * sq(np.abs(P[..., 0]), 5.75)
        up = dict(ram=.014, tachash=.052).get(name, 0)
        if up: P = P + smooth_normals(P) * up
    return P, us, ls


# ---- dressing ------------------------------------------------------------------------------
class Surface:
    """Sample a simulated layer at any (u, l)."""

    def __init__(s, name): s.P, s.us, s.ls = layer(name, True); s.N = C.normals(s.P)
    def grid(s, u, l): iu, il = np.interp(u, s.us, np.arange(len(s.us))), np.interp(l, s.ls, np.arange(len(s.ls))); return C.resample(s.P, iu, il), C.resample(s.N, iu, il)
    def at(s, u, l):
        iu, il = np.interp(u, s.us, np.arange(len(s.us))), np.interp(l, s.ls, np.arange(len(s.ls))); i, j = np.minimum(iu.astype(int), len(s.us) - 2), np.minimum(il.astype(int), len(s.ls) - 2); a, b = (iu - i)[..., None], (il - j)[..., None]
        f = lambda Q: (Q[j, i] * (1 - a) + Q[j, i + 1] * a) * (1 - b) + (Q[j + 1, i] * (1 - a) + Q[j + 1, i + 1] * a) * b
        n = f(s.N); return f(s.P), n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9)


def dusty(P, N, U, L, seed, roof=.35, hem=.4):
    """Blown dust: settles on what faces up and in the hollows, and climbs from the ground."""
    W = np.zeros((*U.shape, 4)); up = np.clip(N[..., 2], 0, 1) ** 2; low = np.clip((10.1 - P[..., 2]) / 1.0, 0, 1) * up; W[..., 0] = np.clip(roof * up * (.35 + .4 * noise(U * .5, L * .5, seed) + .8 * low) + hem * np.exp(-np.clip(P[..., 2], 0, 99) / .7) + .04 * (1 + noise(U, L, seed + 1)), 0, .85); W[..., 1] = np.clip(.10 * noise(U * .4, L * .4, seed + 2), 0, .3); return W


def curtains(S, name, comp, mat, yarn, edges, thick, uvf, seed, layer_no, webs, webmat, lift=0.0, hemw=.14, clasp_l=None, ripple=None):
    """Cut the joined sheet back into its curtains, sew them edge to edge, leave the clasp line open."""
    objs = []; us = S.us; h = us[-1]; F = Mesh()
    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        ga, gb = (.035 if clasp_l == a else .004), (.035 if clasp_l == b else .004); n = int(round((b - a) / (S.ls[1] - S.ls[0]))); ls = np.linspace(a + ga, b - gb, n + 1); P, N = S.grid(us, ls); U, L = np.meshgrid(us, ls); W = dusty(P, N, U, L, seed, **(dict(roof=.0, hem=.12) if name == "linen" else dict(roof=.30, hem=.45))); W[..., 2] = .05 * C._hash(np.array(i), np.array(3), seed)
        e = np.minimum(L - a, b - L); ridge = np.exp(-(e / .05) ** 2) * thick * .55; M = Mesh(); C.sheet(M, P + N * (ridge + lift)[..., None], us, ls, hem=dict(bottom=hemw, top=hemw, left=.16, right=.16), thick=thick, wear=W, uvf=(lambda u, v, i=i: uvf(u, v, i))); objs.append(M.object(f"{comp}.curtain.{i:02d}", [mat], comp, "curtain", layer=layer_no))
        if 0 < i and a != clasp_l:  # overcast seam with the curtain before
            u = np.linspace(-h + .05, h - .05, int(2 * h / .06)); p, n_ = S.at(u, np.full_like(u, a)); C.stitches(F, p + n_ * (thick * .75), n_, pitch=.058 if name == "linen" else .085, l=.045 if name == "linen" else .085, r=.0042 if name == "linen" else .0075, slant=1.05, seed=seed + i, wear=(.1, 0, 0, 0))
        for k in ((hemw * .92, 1), (4 - hemw * .92, 1)) if name == "goat" else (): u = np.linspace(-h + .05, h - .05, int(2 * h / .06)); p, n_ = S.at(u, np.full_like(u, a + k[0])); C.stitches(F, p + n_ * .004, n_, pitch=.14, l=.07, r=.008, seed=seed + 50 + i)
        wu, wl = np.array(WU)[np.abs(WU) <= h + 1e-6], np.array([q for q in WL if a - 1e-6 <= q <= b + 1e-6]); wu = np.unique(np.concatenate([[-h], wu, [h]])); Q, _ = S.grid(wu, wl); m = Mesh(); m.add(Q, C.quads(len(wl), len(wu)), np.stack(uvf(*np.meshgrid(wu, wl), i), -1)); webs.append(m.object(f"web.{comp}.curtain.{i:02d}", [C.web_mat(webmat)], comp, "curtain", layer=layer_no))
    objs.append(F.object(f"{comp}.curtain.seams", [yarn], comp, "curtain", layer=layer_no)); return objs


def clasps(S, comp, l, h, mat, loopmat, r, seed, layer_no, webs, webmat, lift):
    """Fifty clasps, each hooking one loop from either edge."""
    rg = np.random.default_rng(seed); u = np.linspace(-h + .28, h - .28, 50); p, n = S.at(u, np.full(50, l)); q, _ = S.at(u, np.full(50, l + .05)); M, K, w = Mesh(), Mesh(), Mesh(); proto = Mesh(); C.tube(proto, np.stack([r * np.cos(t := np.linspace(0, 2 * np.pi, 11)), r * np.sin(t), 0 * t], 1), .28 * r, 4, caps=False)
    for i in range(50):
        d = q[i] - p[i]; d -= n[i] * (d @ n[i]); d /= np.linalg.norm(d); s = np.cross(n[i], d); yaw = rg.normal(0, .22); a, b = d * math.cos(yaw) + s * math.sin(yaw), s * math.cos(yaw) - d * math.sin(yaw); c = p[i] + n[i] * (lift + rg.uniform(0, .008)); t = np.linspace(-2.75, 2.75, 30) + rg.normal(0, .2); tilt = rg.normal(0, .25)
        C.tube(M, c + (a * np.cos(t)[:, None] + b * np.sin(t)[:, None]) * r * rg.uniform(.94, 1.06) + n[i] * (.16 * r * np.sin(t + 1) + tilt * r * np.cos(t) * .5)[:, None], r * np.interp(np.abs(t), [0, 1.9, 2.6, 2.95], [.27, .27, .22, .33]), 9)
        for m in (-1, 1): t2 = np.linspace(0, np.pi, 11); w0 = r * .62; base = p[i] + d * m * .075; path = base + s * (w0 * np.cos(t2))[:, None] + d * (-m * (r * .95) * np.sin(t2))[:, None] + n[i] * (lift * .4 + .35 * r * np.sin(t2) + rg.normal(0, .003))[:, None]; path = np.concatenate([[path[0] + d * m * .05 - n[i] * .01], path, [path[-1] + d * m * .05 - n[i] * .01]]); C.twisted(K, path, r * .17, strands=2, pitch=r * .9, seg=5, seed=seed + i)
        R = np.stack([a, b, n[i]], 1); C.scatter(w, proto.p[0], proto.f[0], proto.uv[0], c[None], R[None])
    webs.append(w.object(f"web.{comp}.clasp", [C.web_mat(webmat)], comp, "clasp", layer=layer_no)); return [M.object(f"{comp}.clasp", [core.shared(webmat)], comp, "clasp", layer=layer_no), K.object(f"{comp}.clasp.loops", [loopmat], comp, "clasp", layer=layer_no)]


def hides(S, name, comp, mat, cordmat, seed, size, thick, layer_no, webs, webmat, dust):
    """Skins of uneven outline, lapped like shingles so that rain runs off, each with its own lift, colour and stitched edge."""
    rg = np.random.default_rng(seed); h, l0, l1 = S.us[-1], S.ls[0], S.ls[-1]; M, F, w = Mesh(), Mesh(), Mesh(); su, sl = size; count = 0; nu, nl = 15, 19; lap = .17
    U, L = np.meshgrid(S.us, S.ls); B = Mesh(); B.add(S.P, C.quads(*S.P.shape[:2]), np.stack([U, L], -1), dusty(S.P, S.N, U, L, seed, *dust).reshape(-1, 4) * .6 + np.array([0, .35, 0, 0])); wu = np.unique(np.concatenate([[-h], np.array(WU)[np.abs(WU) < h], [h]])); wl = np.unique(np.concatenate([[l0], [q for q in WL if l0 < q < l1], [l1]])); Q, qn = S.grid(wu, wl); w.add(Q, C.quads(len(wl), len(wu)), np.stack(np.meshgrid(wu, wl), -1))
    half = int(round(h / su)); step = h / half; courses = [(s, k) for k in range(half - 1, -1, -1) for s in (-1, 1)]
    for s, k in courses:
        c0 = (k + .5) * step; l = l0 - rg.uniform(0, sl * .6)
        while l < l1 - .05:
            L_ = sl * rg.uniform(.78, 1.2); a0, a1 = max(l, l0), min(l + L_, l1); l += L_
            if a1 - a0 < .3: a1 = min(a1 + .3, l1); a0 = max(a0 - .3, l0)
            a, b = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(-1, 1, nl)); ro = rg.uniform(.10, .26); x = a * np.sqrt(1 - ro * b ** 4); y = b * np.sqrt(1 - ro * a ** 4); sd = int(rg.integers(1e6)); x = x * (1 + .055 * noise(b * 2.2, a * .3, sd)); y = y * (1 + .05 * noise(a * 2.2, b * .3, sd + 1)); ou, inn = (step / 2 + lap * rg.uniform(.6, 1.1)), (step / 2 + lap * .55)
            uu = c0 + np.where(x > 0, x * (ou if k < half - 1 else step / 2 + .03 * rg.random()), x * (inn if k else step / 2 + .10)); ll = (a0 + a1) / 2 + y * ((a1 - a0) / 2 + lap * .5); ll = np.clip(ll, l0 - 0.0, l1); uu = np.clip(uu, -h, h) * s
            P, N = S.at(uu, ll); tilt = rg.uniform(-.3, .3); drop = (a + 1) / 2; lift = thick * (.55 + 1.25 * drop + .55 * (b * (1 if rg.random() < .5 else -1) + 1) / 2 + tilt * .3); edge = np.maximum(np.abs(a), np.abs(b)); curl = rg.uniform(0, .030) * np.clip((a - .72) / .28, 0, 1) ** 2 * (1 + noise(b * 2.5, 0, sd + 3)); puck = .006 * np.sin(b * L_ * 26 + sd) * np.clip((np.abs(a) - .7) / .3, 0, 1) + .006 * np.sin(a * 22 + sd) * np.clip((np.abs(b) - .75) / .25, 0, 1); lump = .010 * noise(uu * 1.6, ll * 1.6, sd + 5)
            P = P + N * (lift + curl + puck + lump)[..., None]; W = dusty(P, N, uu, ll, seed, *dust); W[..., 2] = rg.normal(0, .13) + .05 * noise(a * 1.5, b * 1.5, sd + 7); W[..., 1] = np.clip(W[..., 1] + .30 * np.clip((edge - .84) / .16, 0, 1) ** 1.5 * rg.uniform(.3, 1), 0, .6); W[..., 0] = np.clip(W[..., 0] * rg.uniform(.6, 1.35), 0, .85)
            rot = rg.uniform(0, 6.28); ouv = rg.uniform(0, 9, 2); cs, sn = math.cos(rot), math.sin(rot); uv = lambda p, q: (p * cs - q * sn + ouv[0], p * sn + q * cs + ouv[1])
            loc = np.stack([a * step / 2, b * L_ / 2], -1); Pf, Wf = (P, W) if s > 0 else (P[:, ::-1], W[:, ::-1]); lf = loc if s > 0 else loc[:, ::-1]; Nf = N if s > 0 else N[:, ::-1]
            q = C.quads(nl, nu); t = np.stack(uv(lf[..., 0], lf[..., 1]), -1); M.add(Pf + Nf * thick * .5, q, t, Wf.reshape(-1, 4)); rim(M, Pf, Nf, thick, t, Wf)
            row = P[:, -3], N[:, -3]; col = P[2 if rg.random() < .5 else -3], N[2]  # stitches along the lower lap and one end
            C.stitches(F, row[0] + row[1] * (thick * .55), row[1], pitch=.078, l=.042, r=.0052, slant=.25, seed=sd % 9999); C.stitches(F, col[0] + col[1] * (thick * .55), col[1], pitch=.078, l=.042, r=.0052, slant=.25, seed=sd % 9999 + 1)
            i, j = [0, 5, 10, 14], [0, 6, 12, 18]; w.add((Pf + Nf * thick * .5)[np.ix_(j, i)], C.quads(4, 4), t[np.ix_(j, i)]); count += 1
    print(f"[cover] {name}: {count} skins"); webs.append(w.object(f"web.{comp}.cover", [C.web_mat(webmat)], comp, "cover", layer=layer_no))
    return [B.object(f"{comp}.cover.under", [mat], comp, "cover", layer=layer_no), M.object(f"{comp}.cover", [mat], comp, "cover", layer=layer_no), F.object(f"{comp}.cover.sewing", [cordmat], comp, "cover", layer=layer_no)]


def rim(M, P, N, t, uv, W):
    """Rounded cut edge that turns down to the layer below."""
    nv, nu = P.shape[:2]; r = np.concatenate([[(0, i) for i in range(nu)], [(j, nu - 1) for j in range(1, nv)], [(nv - 1, i) for i in range(nu - 2, -1, -1)], [(j, 0) for j in range(nv - 2, 0, -1)]]); j, i = r[:, 0], r[:, 1]; o = P[j, i] - P[np.clip(j, 1, nv - 2), np.clip(i, 1, nu - 2)]; o /= np.linalg.norm(o, axis=1, keepdims=True) + 1e-9
    A = np.stack([P[j, i] + N[j, i] * t * .5, P[j, i] + N[j, i] * t * .36 + o * t * .30, P[j, i] + o * t * .42, P[j, i] - N[j, i] * t * .5 + o * t * .30, P[j, i] - N[j, i] * t * 1.1 - o * t * .8]); M.add(A, C.quads(5, len(r), flip=True, wrap=True), np.tile(uv[j, i], (5, 1)), np.tile(W[j, i] + np.array([0, .12, 0, 0]), (5, 1)))


def fuzz(S, mat, comp, part, n, seed, length, r, layer_no, lift):
    """Coarse fibres standing off the cloth."""
    rg = np.random.default_rng(seed); u, l = rg.uniform(S.us[0], S.us[-1], n), rg.uniform(S.ls[0], S.ls[-1], n); k = n // 4; u[:k] = np.where(rg.random(k) < .5, S.us[0], S.us[-1]) * rg.uniform(.988, 1, k); m = n // 8; l[k:k + m] = S.ls[0] + rg.uniform(0, .06, m); return fibres(S.at(u, l), mat, comp, part, rg, length, r, layer_no, lift)


def fibres(PN, mat, comp, part, rg, length, r, layer_no, lift=0.0):
    p, nn = PN; n = len(p); t = rg.normal(0, 1, (n, 3)); t -= nn * (t * nn).sum(1, keepdims=True); t /= np.linalg.norm(t, axis=1, keepdims=True); L = length * rg.uniform(.4, 1.5, n)[:, None]; up = rg.uniform(.15, .9, n)[:, None]; g = np.array([0, 0, -.25])
    pts = [p + nn * (lift - .003), p + nn * lift + (nn * up + t * (1 - up * .5)) * L * .5, p + nn * lift + (nn * up * .9 + t * (1.25 - up * .4) + g + rg.normal(0, .18, (n, 3))) * L]; b = np.cross(nn, t); V = []
    for i, w in enumerate((1, .8, .25)): V += [pts[i] + b * r * w, pts[i] - b * r * w * .5 + nn * r * w * .8, pts[i] - b * r * w * .5 - nn * r * w * .8]
    V = np.stack(V, 1).reshape(-1, 3); f = np.array([[a + i, a + (i + 1) % 3, a + 3 + (i + 1) % 3, a + 3 + i] for a in (0, 3) for i in range(3)]); f = (f[None] + (np.arange(n) * 9)[:, None, None]).reshape(-1, 4); M = Mesh(); M.add(V, f); return M.object(f"{comp}.{part}.fibres", [mat], comp, part, layer=layer_no)


WU = sorted(set(np.round(np.concatenate([np.arange(-15, 15.01, .5), np.array([5.05, 5.25, 5.75, -5.05, -5.25, -5.75])]), 3))); WL = sorted(set(np.round(np.concatenate([np.arange(-2, 42.01, .5), [-.6, -.4, 29.75, 30.25, 30.75]]), 3)))


def main():
    test = "test" in sys.argv; core.reset(); linen = C.fabric("cover_linen", MAPS("linenCherub"), (4, 4), lib="linenCherub", translucent=.10, sheen=.16, normal=1.2, patchy=.10, detail=[(5, .10, .02)], spec=.18, dust=(.45, .34, .22)); goat = C.fabric("cover_goat", MAPS("goatHair"), (2.46, 2.46), lib="goatHair", sheen=.09, sheen_rough=.35, normal=2.2, patchy=.35, detail=[(9, .22, .02), (2, .12, .05)], spec=.22, dust=(.40, .29, .185))
    ram = C.fabric("cover_ram", MAPS("hide"), (1.12, 1.12), lib="ramSkin", mono=((.10, .012, .008), (.36, .085, .050), .06, .50), sheen=.05, rough=(.42, .86), normal=1.1, patchy=.30, detail=[(7, .22, .03), (1.6, .25, .10)], spec=.32, dust=(.42, .27, .17)); tach = C.fabric("cover_tachash", MAPS("hide"), (1.45, 1.45), lib="tachash", mono=((.050, .046, .041), (.215, .198, .172), .06, .52), sheen=.04, rough=(.36, .80), normal=1.1, patchy=.34, detail=[(6, .24, .03), (1.3, .30, .12)], spec=.38, dust=(.40, .31, .21))
    thread = C.simple("cover_thread", (.60, .52, .38), .9, lib="linen"); yarn = C.simple("cover_yarn", (.035, .026, .02), .95, vary=.4, bump=(40, .4), lib="goatHair"); sinew = C.simple("cover_sinew", (.15, .105, .062), .8, vary=.3, lib="linen"); blue = C.simple("cover_blue_cord", (.035, .055, .13), .9, vary=.3, bump=(60, .3), lib="blue"); fibre = C.simple("cover_fibre", (.055, .040, .030), .6, vary=.6, lib="goatHair")
    objs, webs = [], []; L, G, R, T = (Surface(k) for k in ("linen", "goat", "ram", "tachash")); rg = np.random.default_rng(1); off = rg.uniform(0, 2.4, (11, 2))
    objs += curtains(L, "linen", "tab.linen", linen, thread, list(range(0, 41, 4)), .016, lambda u, l, i: (u + 14, -l), 3, 4, webs, "linenCherub", clasp_l=20) + clasps(L, "tab.linen", 20, 14, None, blue, .075, 5, 4, webs, "gold", .02)
    objs += curtains(G, "goat", "tab.goat", goat, yarn, list(range(-2, 43, 4)), .034, lambda u, l, i: (u + off[i, 0], l + off[i, 1]), 7, 3, webs, "goatHair", hemw=.20, clasp_l=22) + clasps(G, "tab.goat", 22, 15, None, yarn, .085, 9, 3, webs, "bronze", .03) + [fuzz(G, fibre, "tab.goat", "curtain", 90000, 11, .075, .0011, 3, .012)]
    objs += hides(R, "ram", "tab.ram", ram, sinew, 13, (1.75, 2.05), .026, 2, webs, "ramSkin", (.38, .25)); objs += hides(T, "tachash", "tab.tachash", tach, sinew, 17, (2.3, 2.6), .034, 1, webs, "tachash", (.55, .25))
    K, Tw = Mesh(), Mesh()  # rope loops through leather tabs where the guy ropes pull
    pts = [(s * 9.42, y, np.array([s, 0, 0])) for s, y in TIES] + [(x, 35.86, np.array([0, 1.0, 0])) for x in BACK]
    for i, (u, l, d) in enumerate(pts):
        p, n = T.at(np.array([u]), np.array([l])); p, n = p[0], n[0]; a = np.linspace(-1, 1, 7); A, B_ = np.meshgrid(a, a); dl = np.array([0, 1.0, 0]) if abs(d[0]) else np.array([1.0, 0, 0]); rr = np.sqrt(1 - .35 * B_ ** 2), np.sqrt(1 - .35 * A ** 2); U_, L_ = (u + B_ * rr[1] * .19, l + A * rr[0] * .21) if abs(d[0]) else (u + A * rr[0] * .21, l + np.minimum(B_ * rr[1] * .19, .13)); q, m = T.at(U_, L_); q = q + m * .085
        if d[0] < 0 or d[1]: q, m = q[:, ::-1], m[:, ::-1]
        C.slab(K, q, a, a, thick=.03, wear=np.tile([.2, .25, -.1, 0], (7, 7, 1)), uvf=lambda x, y: (x * .2 + i, y * .2)); t = np.linspace(-.35, 2 * np.pi - .2, 26); up = np.array([0, 0, 1.0]); C.twisted(Tw, p + d * .115 + (d * np.cos(t)[:, None] + up * np.sin(t)[:, None]) * .10 + dl * (.02 * np.cos(t / 2))[:, None], .026, seed=i, pitch=.17)
    objs += [K.object("tab.tachash.cover.tabs", [tach], "tab.tachash", "cover", layer=1), Tw.object("tab.tachash.cover.loops", [C.simple("cover_rope", (.40, .31, .19), .9, bump=(60, .5), vary=.35, lib="linen")], "tab.tachash", "cover", layer=1)]
    for q in ("tab.linen", "tab.goat", "tab.ram", "tab.tachash"): lo, hi = core.bounds([o for o in objs if o["component"] == q and "fibres" not in o.name]); print("[bounds]", q, lo.round(3), hi.round(3))
    for k, S in (("linen", L), ("goat", G)):
        P = S.P; print(f"[size] {k}: length across {np.median(np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1)):.3f}, depth {np.median(np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0)):.3f}; curtain widths", [round(float(np.median(np.linalg.norm(np.diff(P[(S.ls >= a - 1e-3) & (S.ls <= a + 4.001)], axis=0), axis=2).sum(0))), 3) for a in np.arange(S.ls[0], S.ls[-1] - 1, 4)])
    if test: [setattr(o, "hide_render", True) for o in webs]; bpy.ops.wm.save_as_mainfile(filepath=str(core.WORK / "cover_test.blend")); return
    C.name_web(webs); C.export_web("tent_coverings", webs); [bpy.data.objects.remove(o) for o in webs]
    core.save_asset("tent_coverings", objs, [("tab.linen", "curtain"), ("tab.linen", "clasp"), ("tab.goat", "curtain"), ("tab.goat", "clasp"), ("tab.ram", "cover"), ("tab.tachash", "cover")],
        "Ten linen curtains of 28 by 4 and eleven goat hair curtains of 30 by 4 cubits, measured along the cloth. Half of the sixth goat hair curtain hangs over the door, the spare half at the back. The roof sags between the walls because the text names no ridge pole. The animal behind the word tachash is unknown; the outer skins are a plain grey-brown hide as a choice, not a claim. The text gives no size or number for either set of skins. Clasps: fifty gold and fifty bronze, each joining two loops.")


if __name__ == "__main__":
    if "sim" in sys.argv or not all(FILE(k).exists() for k in LAY):
        prev = None  # finished layers are kept; "sim fresh" starts again. One thread, no render lock: run it with nice -n 10
        for k, sd in zip(LAY, (3, 5, 7, 9)): prev = layer(k) if FILE(k).exists() and "fresh" not in sys.argv else simulate(k, prev, sd)
    if "sim" not in sys.argv: main()
