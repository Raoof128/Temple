"""The camp: black goat hair tents, household goods and the twelve standards.

  python build_camp.py          simulate everything (six tents, twelve standards) and save
  python build_camp.py test     six tents, the goods and two standards in work/camp_test.blend, for looking at
  python build_camp.py place    no simulation: pitch the tents of work/camp_test.blend and save them without standards
  python build_camp.py standards    only the twelve standards, saved as a part of their own: work/assets/standards.blend

Six tents are simulated once and then shared by all 433 places of the measured model. Form after the black tents of the
Bedouin: strips sewn side by side, a low roof on rows of poles, side cloths pinned to the roof edge with wooden pins and
weighed down at the foot, the front open.
"""
import math, sys
import bpy, numpy as np
from mathutils import Matrix, Vector
import core, cloth_lib as C
from cloth_lib import noise, Cloth, Mesh

MAPS = lambda n: {k: core.TEX / f"woven_{n}" / f"{k}.png" for k in ("diff", "nor", "rough")}
# width, depth, ridge poles, height at ridge, front edge, back edge, side cloth: which stretches are hung, front flap length
KINDS = [dict(W=8.6, D=6.0, n=3, h=3.75, f=2.75, b=2.05, flap=0, open=None), dict(W=7.0, D=5.4, n=2, h=3.45, f=2.6, b=1.9, flap=1.9, open=None), dict(W=10.6, D=6.6, n=4, h=4.1, f=3.0, b=2.2, flap=2.6, open=None),
         dict(W=8.0, D=5.6, n=3, h=3.55, f=2.55, b=1.95, flap=0, open="right"), dict(W=5.6, D=4.8, n=1, h=3.35, f=2.45, b=1.8, flap=1.2, open=None), dict(W=9.4, D=5.8, n=3, h=3.7, f=2.8, b=1.7, flap=3.4, open="left")]


def stick(M, a, b, r, rg, bend=.03, seg=8, n=9, taper=.8, wear=None):
    """A pole as it was cut: a little crooked, thinner at one end, with a knot or two."""
    a, b = np.array(a, float), np.array(b, float); t = np.linspace(0, 1, n); L = np.linalg.norm(b - a); o = np.cross(b - a, [.3, .5, .8]); o /= np.linalg.norm(o); q = np.cross(b - a, o) / L; s = rg.uniform(0, 50); p = a + (b - a) * t[:, None] + (o * noise(t * 2.2, s, 4)[:, None] + q * noise(t * 2.2, s + 9, 5)[:, None]) * bend * L * np.sin(np.pi * t)[:, None] * 2; C.tube(M, p, r * np.linspace(1, taper, n) * (1 + .12 * noise(t * 7, s, 6)), seg, wear=wear)


def stone(rg, r):
    v, f = ico(3); s = rg.uniform(0, 99); d = 1 + .34 * noise(v[:, 0] * 1.5 + s, v[:, 1] * 1.5 + v[:, 2] * 1.9, 3) + .14 * noise(v[:, 0] * 4 + s, v[:, 1] * 4 - v[:, 2] * 3, 4); w = v * d[:, None]
    for _ in range(5): m = rg.normal(0, 1, 3); m /= np.linalg.norm(m); q = w @ m; w = w - np.clip(q - rg.uniform(.62, .85), 0, None)[:, None] * m * .85  # broken faces
    return w * r * rg.uniform(.75, 1.25, 3) * (1, 1, .72), f


def ico(k, _c={}):
    if k in _c: return _c[k]
    import bmesh
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=k, radius=1); v = np.array([x.co[:] for x in b.verts]); f = np.array([[x.index for x in q.verts] for q in b.faces]); b.free(); _c[k] = (v, f); return _c[k]


def tent(k, mats, seed):
    """One pitched tent. Local axes: front towards -y, ridge along x, ground at z = 0."""
    K = KINDS[k]; rg = np.random.default_rng(seed); W, D, n = K["W"], K["D"], K["n"]; g = .13; us, vs = np.linspace(0, W * 1.03, int(W * 1.03 / g) + 1), np.linspace(0, D * 1.05, int(D * 1.05 / g) + 1); U, V = np.meshgrid(us, vs); X, Y = U / us[-1] * W - W / 2, V / vs[-1] * D - D / 2
    px = np.linspace(-W / 2, W / 2, n + 2)[1:-1] + rg.uniform(-.25, .25, n); ridge = rg.uniform(-.25, .1); P = np.stack([X, Y, np.full(U.shape, K["h"] + .25) + .05 * noise(U, V, seed)], -1)
    c = Cloth(us, vs, P, bend=8e-6, shear=5e-6, rest_noise=.02, seed=seed); caps = [[x - .32, ridge, K["h"] - .06 + (.0 if n < 2 else rg.uniform(-.18, .06)), x + .32, ridge + rg.uniform(-.05, .05), K["h"] - .06, .06] for x in px]; big = np.array(caps); big[:, [2, 5]] -= .10; big[:, 6] = .15; c.cap = big.astype(np.float32); c.gap[:] = .02
    tie = []  # edge ties: at each pole line and at the ends
    for x in [-W / 2] + list(px) + [W / 2]:
        e = abs(x) == W / 2; tie += [(x, -D / 2, K["f"] - (.35 if e else 0) + rg.uniform(-.12, .12), "f"), (x, D / 2, K["b"] - (.2 if e else 0) + rg.uniform(-.1, .1), "b")]
    for s in (-1, 1): tie.append((s * W / 2, ridge, K["h"] - .85 + rg.uniform(-.15, .1), "e"))
    ids = [c.nearest((x + W / 2) / W * us[-1], (y + D / 2) / D * vs[-1]) for x, y, *_ in tie]; to = np.array([(x + (.10 * np.sign(x) if q == "e" else 0), y + (-.12 if q == "f" else .12 if q == "b" else 0), z) for x, y, z, q in tie]); p0 = c.x[ids].copy(); c.pin(ids)
    gust = rg.uniform(-.6, 1)

    def before(cl, t):
        s = min(1, t / 1.0); cl.x[ids] = p0 * (1 - s) + to * s; cl.wind[:, 2] = 2.2 * gust * noise(U.ravel() * .5 + t, V.ravel() * .5, seed + 1, 2) + .8; cl.wind[:, 1] = 1.2 * noise(U.ravel() * .4, V.ravel() * .4 + t, seed + 2, 2)
    c.run(2.6, dt=1 / 1400, damp=2.2, drag=.5, chunk=.05, before=before, mu=.6); c.run(.6, dt=1 / 1800, damp=10, drag=.5, chunk=.05, before=lambda cl, t: before(cl, 3), mu=.8)
    R = c.grid(); iu, iv = np.linspace(0, c.nu - 1, 2 * c.nu - 1), np.linspace(0, c.nv - 1, 2 * c.nv - 1); Pf = C.resample(R, iu, iv); uf, vf = np.interp(iu, range(c.nu), us), np.interp(iv, range(c.nv), vs); UU, VV = np.meshgrid(uf, vf)
    M, F, Wd, Rp, web = Mesh(), Mesh(), Mesh(), Mesh(), Mesh(); strip = 1.35; W_ = np.zeros((*UU.shape, 4)); N = C.normals(Pf); up = np.clip(N[..., 2], 0, 1); W_[..., 0] = np.clip(.11 * up * (1 + .9 * noise(UU * .7, VV * .7, seed)) + .02, 0, .5); W_[..., 2] = .30 * C._hash(np.floor(VV / strip).astype(int), np.full(VV.shape, 1), seed) + .10 * noise(UU * .4, VV * .4, seed + 3)
    soot = np.exp(-((UU - W * .3) ** 2 + (VV - 1.2) ** 2) / 1.6); W_[..., 1] = .22 * soot; ub = rg.uniform(0, 2.4); N = C.sheet(M, Pf, uf, vf, hem=dict(bottom=.16, top=.16, left=.14, right=.14), thick=.035, wear=W_, uvf=lambda u, v: (u + ub, v * .92 + np.floor(v / strip) * .77))
    for s in np.arange(strip, vs[-1] - .2, strip): j = int(np.argmin(np.abs(vf - s))); C.stitches(F, Pf[j] + N[j] * .006, N[j], pitch=.085, l=.075, r=.0065, slant=.9, seed=seed + int(s * 9))
    S = lambda u, v: (C.resample(Pf, np.interp(u, uf, range(len(uf))), np.interp(v, vf, range(len(vf)))), C.resample(N, np.interp(u, uf, range(len(uf))), np.interp(v, vf, range(len(vf)))))
    for q in range(rg.integers(2, 5)):  # patches
        a, b, w, h = rg.uniform(.8, us[-1] - 1.6), rg.uniform(.6, vs[-1] - 1.4), rg.uniform(.45, 1.0), rg.uniform(.4, .8); x, y = np.linspace(a, a + w, 14), np.linspace(b, b + h, 12); Q, m = S(x, y); XX, YY = np.meshgrid(x, y); jag = .05; Q = Q + m * (.022 + .006 * noise(XX * 5, YY * 5, seed + q))[..., None]; w_ = np.zeros((12, 14, 4)); w_[..., 2] = rg.choice([-.30, .45, .7]); w_[..., 0] = .12; an = rg.uniform(-.2, .2) + rg.choice([0, 1.57]); C.slab(M, Q, x, y, thick=.022, wear=w_, uvf=lambda u, v: (u * math.cos(an) - v * math.sin(an), u * math.sin(an) + v * math.cos(an)))
        for l, m_ in ((Q[1], m[1]), (Q[-2], m[-2]), (Q[:, 1], m[:, 1]), (Q[:, -2], m[:, -2])): C.stitches(F, l + m_ * .013, m_, pitch=.075, l=.05, r=.0055, slant=.5, seed=seed + q)
    # side cloths: from the front left corner round the back to the front right corner, plus a flap on the front
    left, back, right, front = Pf[:, 0], Pf[-1], Pf[::-1, -1], Pf[0, ::-1]; route = [left, back[1:], right[1:]]
    if K["open"] == "right": route = [left, back[1:]]
    if K["open"] == "left": route = [back, right[1:]]
    path = np.concatenate(route); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    if K["flap"] and K["open"] != "right": f = front; l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(f, axis=0), axis=1))]); path = np.concatenate([path, f[(l > 0) & (l < K["flap"])]]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    us2 = np.linspace(0, L[-1] * 1.045, int(L[-1] / .14)); top = np.stack([np.interp(us2 / 1.045, L, path[:, i]) for i in range(3)], 1); H = float(top[:, 2].max()) + .32; vs2 = np.linspace(0, H, int(H / .14)); cen = np.array([0, 0, 0.0]); out = np.gradient(top, axis=0)[:, [1, 0, 2]] * (-1, 1, 0); out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-9; sg = np.sign(np.median(((top - cen) * out).sum(1))); out *= sg
    down = (vs2[-1] - vs2)[:, None, None]; Z = np.maximum(top[None, :, 2:3] - down, .03); P2 = np.concatenate([top[None, :, :2] + out[None, :, :2] * (.05 + np.minimum(down, top[None, :, 2:3]) * .10 + np.clip(down - top[None, :, 2:3], 0, None)), Z], 2); w = Cloth(us2, vs2, P2, bend=9e-6, shear=7e-6, rest_noise=.02, seed=seed + 5); w.gap[:] = .02; hk = [i for i in range(len(us2)) if i in (0, len(us2) - 1) or rg.random() < .30]; ids2 = [(len(vs2) - 1) * len(us2) + i for i in hk]; w.pin(ids2)
    foot = []
    for i in range(2, len(us2) - 1, 7): z = top[i, 2]; j = int(np.argmin(np.abs(vs2 - (vs2[-1] - z * 1.03)))); q = j * len(us2) + i; w.w[q] = 0; w.x[q] = np.array([*(top[i, :2] + out[i, :2] * rg.uniform(.22, .42)), .03]); foot.append(w.x[q].copy())
    w.cap = np.array([[x, y, 0, x, y, z, .125] for x, y, z, q in tie], np.float32); Uw, Vw = np.meshgrid(us2, vs2); mid = np.stack([np.interp(us2, us2, out[:, i]) for i in range(3)], 1)
    w.wind[:] = (mid[None] * (2.0 * noise(Uw * .45, Vw * .5, seed + 8, 2) - .4)[..., None]).reshape(-1, 3); w.run(2.6, dt=1 / 1400, damp=2.4, drag=.5, mu=.8, sthick=.05); w.run(.5, dt=1 / 1800, damp=12, drag=.5, mu=.9, sthick=.05); Q = w.grid(); Ww = np.zeros((*Uw.shape, 4)); Ww[..., 0] = np.clip(.62 * np.exp(-Q[..., 2] / .30) * (1 + .7 * noise(Uw * 1.3, Vw * 1.3, seed + 4)) + .05, 0, .8); Ww[..., 2] = .28 * C._hash(np.floor(Vw / 1.2).astype(int), np.full(Vw.shape, 2), seed) + .1 * noise(Uw * .5, Vw * .5, seed); C.sheet(M, Q, us2, vs2, hem=dict(bottom=.14, top=.14, left=.14, right=.14), thick=.032, wear=Ww, uvf=lambda u, v: (u + ub * 2, v + .4))
    if sg < 0: pass
    pin = [Q[-1, i] for i in hk]
    for p_ in pin[1:-1]: o = (p_ - cen) * (1, 1, 0); o /= np.linalg.norm(o) + 1e-9; stick(Wd, p_ + o * .06 + (0, 0, .10), p_ + o * .045 - (0, 0, .16), .013, rg, .01, 5, 4)
    for x, r_, cp in zip(px, [0] * n, caps): stick(Wd, (x + rg.uniform(-.1, .1), ridge + rg.uniform(-.12, .12), -.1), (x, ridge, cp[2] - .05), .075, rg, .02); stick(Wd, np.array(cp[:3]) - (.04, 0, 0), np.array(cp[3:6]) + (.04, 0, 0), .058, rg, .01, 8, 5, 1)
    pegs = []
    for (x, y, z, q), p in zip(tie, to):
        o = np.array([np.sign(x) * .75 if abs(x) == W / 2 else 0, -1.0 if q == "f" else 1.0 if q == "b" else 0, 0]) if q != "e" else np.array([np.sign(x), 0, 0]); o /= np.linalg.norm(o); lean = o * -.10
        stick(Wd, p + (lean * z) * (1, 1, 0) * .6 - (0, 0, p[2] + .08), p + (0, 0, .11), .052, rg, .02, 7); foot2 = p + o * rg.uniform(1.7, 2.3) * (z / 2.6) + np.cross(o, [0, 0, 1]) * rg.uniform(-.25, .25); foot2[2] = .10; t = np.linspace(0, 1, 16)[:, None]; line = p * (1 - t) + foot2 * t; line[:, 2] -= (.10 * rg.uniform(.3, 1.3) * 4 * t * (1 - t))[:, 0]; C.twisted(Rp, line, .015, strands=3, seg=5, seed=seed, pitch=.13); a = np.linspace(0, 4 * np.pi, 20); C.twisted(Rp, p + np.stack([.062 * np.cos(a), .062 * np.sin(a), np.linspace(.01, .07, 20)], 1), .014, strands=3, seg=5, pitch=.13); stick(Wd, foot2 + o * -.05 - (0, 0, .25), foot2 + o * .10 + (0, 0, .14), .034, rg, .02, 6, 5, 1.25); pegs.append((p, foot2))
    St = Mesh()
    for p in foot[::2]: v, f = stone(rg, rg.uniform(.09, .17)); o = (p - cen) * (1, 1, 0); o /= np.linalg.norm(o); St.add(v + p + o * .06 + (0, 0, .03), f)
    # rolled bedding and sacks just inside
    sacks(M, rg, W, D)
    fib = fibres_for(rg, [(Pf[0], N[0]), (Pf[-1], N[-1]), (Pf[:, 0], N[:, 0]), (Pf[:, -1], N[:, -1])], Pf, N)
    lk = dict(link=False); parts = [M.object(f"tent.{k}.cloth", [mats["goat"]], **lk), F.object(f"tent.{k}.seams", [mats["yarn"]], **lk), Wd.object(f"tent.{k}.poles", [mats["wood"]], **lk), Rp.object(f"tent.{k}.ropes", [mats["rope"]], **lk), St.object(f"tent.{k}.stones", [mats["stone"]], **lk), fib(mats["fibre"], f"tent.{k}.fibres")]
    # web copy
    ku, kv = np.round(np.linspace(0, len(uf) - 1, 25)).astype(int), np.round(np.linspace(0, len(vf) - 1, 13)).astype(int); web.add(Pf[np.ix_(kv, ku)], C.quads(13, 25), np.stack(np.meshgrid(uf[ku], vf[kv]), -1)); ku, kv = np.round(np.linspace(0, len(us2) - 1, 49)).astype(int), np.round(np.linspace(0, len(vs2) - 1, 6)).astype(int); web.add(Q[np.ix_(kv, ku)], C.quads(6, 49), np.stack(np.meshgrid(us2[ku], vs2[kv]), -1))
    for x, cp in zip(px, caps): C.tube(web, [(x, ridge, 0), (x, ridge, cp[2])], .07, 5, caps=False, mat=1)
    for p, f in pegs: C.tube(web, [(p[0], p[1], 0), p + (0, 0, .1)], .05, 4, caps=False, mat=1); C.tube(web, [p, f], .02, 3, caps=False, mat=1)
    print(f"[tent] {k}: {W} x {D}, roof {R[..., 2].min():.2f}..{R[..., 2].max():.2f}, strain {c.strain()}, cloth low {Q[..., 2].min():.3f}"); return parts, web.object(f"web.tent.{k}", [C.web_mat("tent"), C.web_mat("acacia")], link=False)


def sacks(M, rg, W, D):
    """Bedding rolls and grain sacks along the back wall."""
    x = -W / 2 + .9
    while x < W / 2 - 1.2:
        r, L = rg.uniform(.20, .30), rg.uniform(.9, 1.5); t = np.linspace(0, 1, 13); th = np.linspace(0, 2 * np.pi, 21); y = D / 2 - .75 + rg.uniform(-.15, .15); sag = 1 - .10 * np.cos(np.pi * (t - .5) * 2) ; end = np.clip(np.minimum(t, 1 - t) * 9, .12, 1) ** .5; T_, H_ = np.meshgrid(t, th, indexing="ij"); s = rg.uniform(0, 99); rr = r * end[:, None] * (1 + .10 * noise(T_ * 5 + s, H_ * 1.2, 3)); P = np.stack([x + T_ * L, y + rr * np.cos(H_), np.maximum(.02, r * .82 + rr * np.sin(H_) * .85)], -1); w = np.zeros((*T_.shape, 4)); w[..., 2] = rg.choice([-.2, .5, .9]); w[..., 0] = .15; M.add(P, C.quads(13, 21), np.stack([T_ * L, H_ * r], -1), w.reshape(-1, 4))
        if rg.random() < .5: q = P * (1, 1, 1) + (rg.uniform(-.2, .2), .1, r * 1.55); M.add(q, C.quads(13, 21), np.stack([T_ * L + 1, H_ * r], -1), w.reshape(-1, 4) * (1, 1, -.5, 1))
        x += L + rg.uniform(.1, .7)


def fibres_for(rg, edges, P, N):
    import build_coverings as B
    p, n = [], []
    for e, m in edges: i = rg.uniform(0, len(e) - 1.01, int(len(e) * 22)); j = i.astype(int); f = (i - j)[:, None]; p.append(e[j] * (1 - f) + e[j + 1] * f); n.append(m[j])
    a, b = rg.integers(0, P.shape[0], 5000), rg.integers(0, P.shape[1], 5000); p.append(P[a, b]); n.append(N[a, b]); PN = np.concatenate(p), np.concatenate(n)
    def make(mat, name): o = B.fibres(PN, mat, "tab.camp", "tent", rg, .075, .0013, 0, .0); o.name = name; bpy.context.scene.collection.objects.unlink(o); return o
    return make


# ---- household goods -----------------------------------------------------------------------
def lathe(M, prof, rg, at=(0, 0, 0), seg=40, tilt=None, wob=.03, soot=0):
    p = C.build_spline(prof, 4); th = np.linspace(0, 2 * np.pi, seg + 1); s = rg.uniform(0, 99); w = 1 + wob * noise(np.cos(th) * .8 + s, np.sin(th)[None] * .8 + p[:, 1:2] * .7, 3, 2); P = np.stack([p[:, :1] * w * np.cos(th), p[:, :1] * w * np.sin(th), np.broadcast_to(p[:, 1:2], w.shape)], -1)
    if tilt is not None: P = P @ np.array(Matrix.Rotation(tilt, 3, "X") @ Matrix.Rotation(rg.uniform(0, 6), 3, "Z")).T; P[..., 2] -= P[..., 2].min()
    H = max(p[:, 1].max(), .01); T_, Z_ = np.meshgrid(th, p[:, 1]); n = noise(np.cos(T_) * 1.5 + s, np.sin(T_) * 1.5 + Z_ * 2, 7); P = P + ((.0022 * np.sin(Z_ * 95 + n * 2))[..., None] * np.stack([np.cos(T_), np.sin(T_), 0 * T_], -1) if tilt is None else 0)  # finger marks from the wheel
    w = np.zeros((*T_.shape, 4)); w[..., 0] = np.clip(.75 * np.exp(-Z_ / (.16 * H + .05)) + .12 + .16 * n, 0, .85); w[..., 1] = np.clip(soot * (1.15 - Z_ / H + .5 * n), 0, .93)
    M.add(P + np.array(at), C.quads(len(p), seg + 1), np.stack(np.meshgrid(th * .3, p[:, 1]), -1), w.reshape(-1, 4))


JAR = [(0, .02), (.09, 0), (.19, .15), (.29, .45), (.35, .80), (.345, 1.00), (.28, 1.13), (.15, 1.21), (.115, 1.27), (.11, 1.36), (.145, 1.41), (.15, 1.44), (.125, 1.445), (.09, 1.38), (.09, 1.25), (.2, 1.1), (.05, 1.0)]; POT = [(0, .02), (.16, .02), (.32, .18), (.36, .36), (.28, .52), (.22, .56), (.27, .63), (.25, .65), (.19, .58), (.24, .45), (.1, .1), (0, .08)]; BOWL = [(0, .03), (.12, 0), (.26, .10), (.33, .19), (.31, .20), (.22, .11), (.08, .05), (0, .05)]


def jar(M, rg, at, s, tilt):
    """Two-handled storage jar, a little out of round."""
    J = Mesh(); lathe(J, np.array(JAR), rg, wob=.05)
    for a in (0, math.pi): d = np.array([math.cos(a), math.sin(a), 0]); C.tube(J, C.build_spline([d * .30 + (0, 0, .78), d * .42 + (0, 0, .86), d * .43 + (0, 0, .98), d * .33 + (0, 0, 1.06)], 5), np.linspace(.045, .036, 16), 8, caps=False)
    P = np.concatenate(J.p) @ np.array(Matrix.Rotation(rg.uniform(0, 6), 3, "Z")) @ np.array(Matrix.Rotation(tilt, 3, "X")); P[:, 2] -= P[:, 2].min() + .02; n = 0
    for p, f, u, c in zip(J.p, J.f, J.uv, J.c): M.add(P[n:n + len(p)] * s + np.array(at) - (0, 0, .09), f - n, u, c); n += len(p)


def goods(k, mats, seed):
    rg = np.random.default_rng(seed); Cl, Sk, Wd, St, Ash, Rp, Rug, w = (Mesh() for _ in range(8))
    if k in (0, 3):  # cold hearth and firewood
        for i in range(11): a = i / 11 * 2 * np.pi + rg.uniform(-.1, .1); v, f = stone(rg, rg.uniform(.10, .21)); r = rg.uniform(.50, .66); q = v + (r * math.cos(a), r * math.sin(a), .05); w_ = np.zeros((len(v), 4)); d = np.hypot(q[:, 0], q[:, 1]); w_[:, 0] = np.clip(.6 - q[:, 2] * 4, 0, .6); w_[:, 1] = np.clip((r + .03 - d) * 7 + .25 * noise(q[:, 0] * 6, q[:, 2] * 6, i), 0, .9); St.add(q, f, None, w_)
        x = np.linspace(-.5, .5, 25); X, Y = np.meshgrid(x, x); d = np.hypot(X, Y); Ash.add(np.stack([X, Y, .05 * np.clip(1 - (d / .52) ** 2, -.4, 1) + .012 * noise(X * 9, Y * 9, seed)], -1), C.quads(25, 25), np.stack([X, Y], -1))
        for i in range(6): a = rg.uniform(0, 6.28); q = np.array([math.cos(a), math.sin(a), 0]); stick(Ash, q * rg.uniform(.05, .2) + (0, 0, .06), q * rg.uniform(.3, .55) + (0, 0, .09), .028, rg, .08, 6, 6, .5)
        lathe(Cl, POT, rg, (.95, .45, 0), soot=1.0)
    if k in (0, 1):
        for i in range(19):
            L = rg.uniform(1.0, 1.7); lay = i // 7; o = np.array([1.9 + (i % 7) * .15 + rg.uniform(-.04, .04), -.4, .06 + lay * .11]); a = rg.normal(0, .10); d = np.array([math.sin(a), math.cos(a), rg.normal(0, .02)]) * L; stick(Wd, o - d * .5, o + d * .5, rg.uniform(.035, .06), rg, .06, 7, 9, .7)
    if k in (1, 2, 4):  # jars
        for i in range(3 if k == 1 else 2): jar(Cl, rg, (-1.1 + i * .78 + rg.uniform(-.05, .05), .1 + rg.uniform(-.2, .2), 0), rg.uniform(.80, 1.0), .10 if i == 0 else 0)
        lathe(Cl, BOWL, rg, (-.7, -.75, 0)); lathe(Cl, POT, rg, (.5, -.8, 0))
    if k in (2, 4):  # water skin on three poles
        ap = np.array([1.9, 0, 2.15])
        for a in (.3, 2.4, 4.5): d = np.array([math.cos(a), math.sin(a), 0]); stick(Wd, ap + d * .85 - (0, 0, 2.2), ap - d * .10 + (0, 0, .12), .04, rg, .03, 7)
        t = np.linspace(0, 2 * np.pi * 3, 26); C.twisted(Rp, ap + np.stack([.075 * np.cos(t), .075 * np.sin(t), np.linspace(-.06, .02, 26)], 1), .02, strands=2, pitch=.15)
        n, m = 26, 24; s = np.linspace(0, 1, n); th = np.linspace(0, 2 * np.pi, m + 1); r = .30 * np.sin(np.pi * np.clip(s * .86 + .10, 0, 1)) ** .62 * (1 + .22 * np.sin(np.pi * s)); r[0:2] = (.05, .07); r[-3:] = (.09, .055, .045); T_, H_ = np.meshgrid(s, th, indexing="ij"); cr = .035 * noise(T_ * 9, H_ * 2.2, seed) * np.clip(1.3 - s[:, None], 0, 1) + .03 * np.sin(H_ * 3 + T_ * 5) * (s[:, None] < .3); rr = r[:, None] * (1 + cr); ax = np.stack([1.45 + .95 * s, .02 * np.sin(6 * s), 1.02 - .22 * np.sin(np.pi * s) + .25 * s], 1); P = ax[:, None] + np.stack([-.25 * rr * np.sin(H_), rr * np.cos(H_), rr * np.sin(H_) * (1 - .10 * (np.sin(H_) > 0)) - .10 * r[:, None]], -1); Sk.add(P, C.quads(n, m + 1), np.stack([T_ * 1.2, H_ * .3], -1), (.05, .10, 0, 0))
        for i, dd in ((4, (0, .20, -.10)), (4, (0, -.20, -.10)), (20, (.05, .16, -.12)), (20, (.05, -.16, -.12))): q = ax[i] + np.array(dd); C.tube(Sk, C.build_spline([q, q + np.array(dd) * .55 - (0, 0, .05), q + np.array(dd) * .8 - (0, 0, .20)], 4), np.linspace(.075, .035, 9), 9); C.twisted(Rp, C.build_spline([q + (0, 0, .1), (q + ap) / 2 + (0, 0, .15), ap], 6), .018, strands=2, pitch=.14)
    if k in (3, 4):  # rolled rugs
        for i in range(3):
            t = np.linspace(0, 2 * np.pi * 3.4, 90); r = .06 + .021 * t / (2 * np.pi) * 2.3; L = rg.uniform(1.5, 1.9); x = np.linspace(-L / 2, L / 2, 22); A, X = np.meshgrid(t, x); r_ = .06 + .046 * A / (2 * np.pi) + .010 * noise(X * 3, A * .7, i); a0 = rg.uniform(0, 6); P = np.stack([X + .02 * np.sin(A + i), r_ * np.cos(A + a0), r_ * np.sin(A + a0)], -1); q = np.array([-1.0 + (.12 if i == 2 else 0), 1.5 + (i % 2) * .46 + (.22 if i == 2 else 0), .215 + (.36 if i == 2 else 0)]); w_ = np.zeros((*A.shape, 4)); w_[..., 0] = .10; w_[..., 2] = np.where(np.sin(X * (9 + 2 * i) + i) + .6 * np.sin(X * 23) > .75, -.62, 0) + .22 * noise(X * 2.5, A * .4, i + 5); Rug.add(P + q, C.quads(22, 90), np.stack([X, A * .05 + i * 1.3], -1), w_.reshape(-1, 4))
    o = [m.object(f"goods.{k}.{n}", [mats[t]], link=False) for m, n, t in ((Cl, "clay", "clay"), (Sk, "skin", "hide"), (Wd, "wood", "wood"), (St, "stones", "stone"), (Ash, "ash", "ash"), (Rp, "rope", "rope"), (Rug, "rugs", "rug")) if m.n]
    # web copy: plain forms at the same places
    if k in (0, 3): [w.add((lambda v: v * .16 * (1, 1, .7) + (.57 * math.cos(a), .57 * math.sin(a), .07))(ico(1)[0]), ico(1)[1], mat=2) for a in np.arange(9) / 9 * 2 * np.pi]
    if k in (0, 1): [C.tube(w, [(1.9 + (i % 5) * .2, -1, .08 + i // 5 * .12), (1.95 + (i % 5) * .2, .3, .08 + i // 5 * .12)], .055, 5, mat=1) for i in range(10)]
    if k in (1, 2, 4):
        for i in range(3 if k == 1 else 2): p = np.array(JAR[1:11]); C.tube(w, np.stack([np.full(10, -1.1 + i * .78), np.full(10, .1), p[:, 1]], 1), p[:, 0], 9, mat=3, caps=False)
    if k in (2, 4): [C.tube(w, [(1.9 + .85 * math.cos(a), .85 * math.sin(a), 0), (1.9 - .1 * math.cos(a), -.1 * math.sin(a), 2.27)], .04, 5, mat=1) for a in (.3, 2.4, 4.5)]; C.tube(w, [(1.45, 0, 1.0), (1.7, 0, .88), (2.05, 0, .92), (2.35, 0, 1.2)], [.1, .33, .32, .06], 9, mat=3)
    if k in (3, 4): [C.tube(w, [(-1.85, 1.5 + i * .46, .22), (-.15, 1.5 + i * .46, .22)], .21, 9, mat=0) for i in range(2)]
    return o, w.object(f"web.goods.{k}", [C.web_mat(n) for n in ("tent", "acacia", "stoneDark", "earth")], link=False)


# ---- standards -----------------------------------------------------------------------------
def standard(rec, mats, seed, webs):
    """A dyed cloth tied to a pole, blowing. No emblem: the text does not describe one."""
    rg = np.random.default_rng(seed); x, y, k, col = rec; H, W, h, z0 = 11 * k, 4.5 * k, 3.6 * k, 7 * k; g = .13; us, vs = np.linspace(0, W, int(W / g) + 1), np.linspace(0, h, int(h / g) + 1); U, V = np.meshgrid(us, vs); ang = rg.uniform(-.35, .35); d = np.array([math.cos(ang), math.sin(ang), 0]); P = d * (U + .16)[..., None] + np.array([0, 0, 1.0]) * (V + z0)[..., None]; P[..., 1] += .15 * noise(U * .8, V * .5, seed) * np.clip(U, 0, 1); c = Cloth(us, vs, P, bend=9e-6, shear=8e-6, seed=seed, rest_noise=.008); tz = np.linspace(.06, h - .06, 6 if k < 1.2 else 8); ids = [c.nearest(0, v) for v in tz]; c.pin(ids); c.cap = np.array([[0, 0, 0, 0, 0, H, .13]], np.float32); nrm = np.array([-d[1], d[0], 0]); sp = rg.uniform(8.5, 12.0)
    def before(cl, t): s = sp * (.8 + .3 * math.sin(t * 2.1 + seed)); cl.wind[:] = d * s + nrm * (3.4 * noise(U.ravel() * .35 - t * 2.2, V.ravel() * .3 + t * .4, seed + 1, 2) * s / 9)[:, None] + np.array([0, 0, 1.0]) * (1.6 * noise(U.ravel() * .3 - t * 2, V.ravel() * .4, seed + 2, 2) + .5)[:, None]
    c.run(4 + rg.uniform(0, 1.5), dt=1 / 1500, damp=.4, drag=.30, chunk=.02, before=before, sthick=.07); Q = c.grid() + np.array([x, y, 0]); M, F, Rp, Wd = Mesh(), Mesh(), Mesh(), Mesh(); iu, iv = np.linspace(0, c.nu - 1, 2 * c.nu - 1), np.linspace(0, c.nv - 1, 2 * c.nv - 1); q = C.resample(Q, iu, iv); uf, vf = np.linspace(0, W, len(iu)), np.linspace(0, h, len(iv)); UU, VV = np.meshgrid(uf, vf); w = np.zeros((*UU.shape, 4)); w[..., 0] = .10 + .05 * noise(UU, VV, seed); w[..., 2] = .06 * noise(UU * .3, VV * 3, seed) + .10 * (UU / W) ** 2
    N = C.sheet(M, q, uf, vf, hem=dict(bottom=.10, top=.10, left=.14, right=.10), thick=.018, wear=w, uvf=lambda u, v: (u, v)); bands = [(.30, .52), (.60, .66), (h - .66, h - .60), (h - .52, h - .30)]
    faces = M.f[0]; vm = VV.ravel()[faces].mean(1); M.m[0] = np.where(np.any([(vm > a) & (vm < b) for a, b in bands], 0), 1, 0)
    for v in (.09, h - .09): j = int(np.argmin(np.abs(vf - v))); C.stitches(F, q[j] + N[j] * .003, N[j], pitch=.09, l=.05, r=.006, seed=seed)
    e, en = q[:, -1], N[:, -1]; od = q[:, -1] - q[:, -3]; od /= np.linalg.norm(od, axis=1, keepdims=True)
    for v in np.linspace(0, len(e) - 1.01, int(h / .05)): i = int(v); f = v - i; a = e[i] * (1 - f) + e[i + 1] * f; t = np.linspace(0, 1, 5)[:, None]; C.tube(F, a + (od[i] + rg.normal(0, .12, 3)) * t * rg.uniform(.16, .26) - np.array([0, 0, .06]) * t ** 2, [.009, .012, .008, .008, .005], 5)
    stick(Wd, (x, y, -.3), (x, y, H), .17, rg, .004, 14, 40, .62); p = Wd.p[-1] if False else None; v, f = ico(3); Wd.add(v * (.17, .17, .20) * (1 + .05 * noise(v[:, 0:1] * 2, v[:, 2:3] * 2, 2)) + (x, y, H + .12), f)
    for i, v in zip(ids, tz): p = Q.reshape(-1, 3)[i]; a = np.linspace(0, 4 * np.pi, 34); r = .165 * (1 - .38 * (p[2] / H)) + .02; ring = np.stack([x + r * np.cos(a + ang), y + r * np.sin(a + ang), p[2] + np.linspace(-.03, .03, 34)], 1); C.twisted(Rp, np.concatenate([[p + d * .05], ring, [p + d * .05 + (0, 0, .02)]]), .016, strands=2, seg=5, pitch=.12)
    o = [M.object("tab.standards.banner", [mats[col], mats["band"]], "tab.standards", "banner"), F.object("tab.standards.banner.fringe", [mats["thread"]], "tab.standards", "banner"), Rp.object("tab.standards.banner.ties", [mats["rope"]], "tab.standards", "banner"), Wd.object("tab.standards.pole", [mats["wood"]], "tab.standards", "pole")]
    kU, kV = np.round(np.linspace(0, len(uf) - 1, 23)).astype(int), np.round(np.linspace(0, len(vf) - 1, 13)).astype(int); wm = Mesh(); wm.add(q[np.ix_(kV, kU)], C.quads(13, 23), np.stack(np.meshgrid(uf[kU], vf[kV]), -1)); webs.append(wm.object("web.banner", [C.web_mat(col)], "tab.standards", "banner")); wp = Mesh(); C.tube(wp, [(x, y, -.1), (x, y, H * .5), (x, y, H)], [.17, .14, .11], 9); webs.append(wp.object("web.pole", [C.web_mat("acacia")], "tab.standards", "pole")); return o


# ---- the camp ------------------------------------------------------------------------------
def corners(x, y, a, w, d): c, s = math.cos(a), math.sin(a); return np.array([(x + p * c - q * s, y + p * s + q * c) for p, q in ((-w, -d), (w, -d), (w, d), (-w, d))])


def clash(A, B):
    for P in (A, B):
        for i in range(4):
            e = P[(i + 1) % 4] - P[i]; n = np.array([-e[1], e[0]]); a, b = A @ n, B @ n
            if a.max() < b.min() or b.max() < a.min(): return False
    return True


def places():
    """Existing tent positions, each given a tent that fits its ground."""
    import json
    meta = json.loads((core.WORK / "tabernacle.json").read_text()); r = next(r for r in meta["records"] if r["component"] == "tab.camp"); m = np.frombuffer((core.WORK / "tabernacle.bin").read_bytes(), np.float32, r["matrices"][1], r["matrices"][0]).reshape(-1, 4, 4); rg = np.random.default_rng(2); out = []; pos = [(q[3, 0], -q[3, 2]) for q in m]; box = [None] * len(m)
    order = sorted(range(len(m)), key=lambda i: (np.linalg.norm(m[i][0, :3]) < 1.05 if i < len(m) else 0, i)); todo = list(range(len(m) - 4 if False else len(m)))
    for i in todo:
        s0 = float(np.linalg.norm(m[i][0, :3])); a = math.atan2(-m[i][0, 2], m[i][0, 0]); a = a + rg.normal(0, .12); x, y = pos[i]; best = None; want = list(rg.permutation(6))
        if s0 > 1.09 and i > 100 and abs(x) in (12, 22) and y < -78: want = [2, 0, 5]
        near = [j for j in range(len(m)) if j != i and math.hypot(pos[j][0] - x, pos[j][1] - y) < 13]
        for turn in (0, math.pi / 2):
            for k in want:
                for s in (1.0, .92, .84, .76):
                    q = s * (.94 + .12 * (s0 - .85) / .35); b = corners(x, y, a + turn, (KINDS[k]["W"] / 2 + .35) * q, (KINDS[k]["D"] / 2 + .45) * q); ok = all(not clash(b, box[j]) if box[j] is not None else not clash(b, corners(*pos[j], 0, 2.35, 2.35)) for j in near)
                    if ok: best = (k, q, a + turn, b); break
                if best: break
            if best: break
        if not best: q = .72; best = (4, q, a, corners(x, y, a, (KINDS[4]["W"] / 2 + .3) * q, (KINDS[4]["D"] / 2 + .3) * q))
        box[i] = best[3]; flip = math.pi if rg.random() < .5 else 0; out.append((best[0], x, y, best[2] + flip, best[1], i))
    n = sum(clash(box[i], box[j]) for i in range(len(box)) for j in range(i) if math.hypot(pos[i][0] - pos[j][0], pos[i][1] - pos[j][1]) < 13); print(f"[camp] {len(out)} tents, overlapping pairs {n}, kinds", np.bincount([o[0] for o in out])); return out, box


def place_only():
    """Interim asset from finished tents. No standards and no web copy: those need the full run."""
    core.reset(); src = str(core.WORK / "camp_test.blend"); names = lambda n: n.split(".")[0] in ("tent", "goods") and n.split(".")[1].isdigit()
    with bpy.data.libraries.load(src, link=False) as (a, b): b.objects = [n for n in a.objects if names(n)]
    T_, G_ = {}, {}; [({"tent": T_, "goods": G_}[o.name.split(".")[0]]).setdefault(int(o.name.split(".")[1]), []).append(o) for o in b.objects]; print("[camp] forms", {k: len(v) for k, v in T_.items()}, {k: len(v) for k, v in G_.items()}); objs = []; P, box = places(); rg = np.random.default_rng(8)
    def put(proto, mw, part): o = bpy.data.objects.new(proto.name, proto.data); o.matrix_world = mw; o["component"], o["part"], o["layer"] = "tab.camp", part, 0; objs.append(o)
    for k, x, y, a, s, i in P:
        mw = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Scale(s, 4); [put(o, mw, "tent") for o in T_[k]]
        if rg.random() < .55:
            g = int(rg.integers(0, 5)); q = mw @ Vector((rg.uniform(-1.5, .5), -KINDS[k]["D"] / 2 - rg.uniform(1.9, 2.6), 0)); b = corners(q.x, q.y, a, 2.3, 1.2)
            if all(not clash(b, box[j]) for j in range(len(box)) if j != i and abs(box[j][0][0] - q.x) < 14 and abs(box[j][0][1] - q.y) < 14): m2 = Matrix.Translation(q) @ Matrix.Rotation(a + rg.uniform(-.5, .5), 4, "Z") @ Matrix.Scale(.9, 4); [put(o, m2, "goods") for o in G_[g]]
    core.save_asset("camp", objs, [("tab.camp", "tent")], "Interim. Tents at the 433 places of the measured model, which is a sample and not a census. Six forms, after the black goat hair tents of the Bedouin; Numbers says nothing about the form of the tents. Household goods are an inference, kept few. The twelve standards are not in this file yet.")


def banners(mats, webs=None):
    """The twelve standards at the places of the measured model."""
    objs, off, seed, light = [], [0, -78, 78], 300, []
    for side, c in (("east", "purple"), ("south", "scarlet"), ("west", "blue"), ("north", "tachash")):
        for i in range(3):
            o = off[i]; cx, cz = dict(east=(o, 158), west=(o, -158), south=(-128, o), north=(128, o))[side]; fx, fz = dict(east=(cx, 128), west=(cx, -128), south=(-98, cz), north=(98, cz))[side]; seed += 7; objs += standard((fx, -fz, 1.4 if i == 0 else 1.0, c), mats, seed, light); print(f"[camp] standard {side} {i + 1}", flush=True)
    if webs is None: [bpy.data.objects.remove(o) for o in light]
    else: webs += light
    return objs


def main():
    test = "test" in sys.argv; core.reset(); core_goat = MAPS("goatHair"); mats = dict(goat=C.fabric("camp_goat_hair", core_goat, (2.46, 2.46), lib="tent", sheen=.09, sheen_rough=.35, normal=2.3, patchy=.4, rand=.45, tint=(.86, .74, .64), detail=[(9, .22, .02), (2, .14, .06)], spec=.2, dust=(.27, .195, .125)),
        yarn=C.simple("camp_yarn", (.06, .045, .034), .95, vary=.5, bump=(40, .4), lib="tent"), wood=C.simple("camp_wood", (.20, .125, .07), .8, bump=(14, .5), vary=.35, lib="acacia"), rope=C.simple("camp_rope", (.33, .25, .155), .9, bump=(60, .5), vary=.4, lib="linen"), stone=C.simple("camp_stone", (.20, .155, .115), .94, bump=(11, .8), vary=.45, lib="stoneDark", wear_dust=True), fibre=C.simple("camp_fibre", (.06, .045, .033), .6, vary=.6, lib="tent"), clay=C.simple("camp_clay", (.27, .150, .092), .9, bump=(16, .35), vary=.38, lib="earth", wear_dust=True), ash=C.simple("camp_ash", (.12, .11, .10), 1.0, bump=(18, .6), vary=.7, lib="ash"),
        hide=C.fabric("camp_waterskin", MAPS("hide"), (1.12, 1.12), lib="tachash", mono=((.018, .011, .007), (.13, .070, .038), .06, .5), rough=(.30, .65), normal=1.3, patchy=.4, sheen=.03, spec=.45), rug=C.fabric("camp_rug", MAPS("goatHair"), (2.46, 2.46), lib="scarlet", tint=(3.6, 1.15, .85), sheen=.3, normal=1.5, patchy=.3, detail=[(6, .2, .02)]),
        band=C.fabric("camp_band", MAPS("linen"), (1.22, 1.22), lib="linen", tint=(.86, .82, .74), translucent=.25, sheen=.1), thread=C.simple("camp_thread", (.50, .42, .30), .9, vary=.2, lib="linen"))
    dye = dict(purple=(.125, .030, .070), scarlet=(.30, .045, .030), blue=(.045, .075, .175), tachash=(.16, .18, .19))
    for k, c in dye.items(): mats[k] = C.fabric("camp_" + k, MAPS("linen"), (1.22, 1.22), lib=k, mono=(tuple(v * .55 for v in c), tuple(v * 1.35 for v in c), .45, .85), translucent=.28, sheen=.12, patchy=.22, detail=[(4, .1, .03)])
    if "standards" in sys.argv:
        objs, webs = banners(mats), []; [i.unpack(method="REMOVE") for i in bpy.data.images if i.packed_file and "/work/textures/" in i.filepath]  # the linen pictures travel once, in textures/woven_linen
        core.save_asset("standards", objs, [("tab.standards", "pole"), ("tab.standards", "banner")], "The twelve standards: plain dyed cloth with undyed woven bands, blown by the wind. Scripture gives no colours and no emblems (Numbers 2:2 only names them)."); return
    kinds = range(6) if not test else [int(a) for a in sys.argv[2:]] or range(6); T_ = {k: tent(k, mats, 60 + k * 13) for k in kinds}; G_ = {k: goods(k, mats, 200 + k) for k in range(5)}
    if test:
        for j, k in enumerate(kinds):
            for o in T_[k][0]: bpy.context.scene.collection.objects.link(o); o.location = (j * 15, 0, 0)
        for k in range(5):
            for o in G_[k][0]: bpy.context.scene.collection.objects.link(o); o.location = (-3 + k * 7.5, -8.5, 0)
        w = []; [standard(((-12 + 9 * i), 8, 1.4 if i == 0 else 1, c), mats, 90 + i, w) for i, c in enumerate(("purple", "scarlet"))]; [setattr(o, "hide_render", True) for o in w]; bpy.ops.wm.save_as_mainfile(filepath=str(core.WORK / "camp_test.blend")); return
    objs, webs = [], []; P, box = places(); rg = np.random.default_rng(8); col = bpy.context.scene.collection
    def place(proto, mw, comp, part, lst):
        o = bpy.data.objects.new(proto.name, proto.data); col.objects.link(o); o.matrix_world = mw; o["component"], o["part"], o["layer"] = comp, part, 0; lst.append(o)
    for k, x, y, a, s, i in P:
        mw = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Scale(s, 4); [place(o, mw, "tab.camp", "tent", objs) for o in T_[k][0]]; place(T_[k][1], mw, "tab.camp", "tent", webs)
        if rg.random() < .55:  # goods before the open front, if the ground is free
            g = int(rg.integers(0, 5)); q = mw @ Vector((rg.uniform(-1.5, .5), -KINDS[k]["D"] / 2 - rg.uniform(1.9, 2.6), 0)); b = corners(q.x, q.y, a, 2.3, 1.2)
            if all(not clash(b, box[j]) for j in range(len(box)) if j != i and abs(box[j][0][0] - q.x) < 14 and abs(box[j][0][1] - q.y) < 14): m2 = Matrix.Translation(q) @ Matrix.Rotation(a + rg.uniform(-.5, .5), 4, "Z") @ Matrix.Scale(.9, 4); [place(o, m2, "tab.camp", "goods", objs) for o in G_[g][0]]; place(G_[g][1], m2, "tab.camp", "goods", webs)
    objs += banners(mats, webs)
    bpy.context.view_layer.update(); C.name_web(webs); C.export_web("camp", webs); [bpy.data.objects.remove(o) for o in webs]
    core.save_asset("camp", objs, [("tab.camp", "tent"), ("tab.standards", "pole"), ("tab.standards", "banner")], "Tents at the 433 places of the measured model, which is a sample and not a census. Six forms, after the black goat hair tents of the Bedouin; Numbers says nothing about the form of the tents. Household goods are an inference, kept few. The standards are plain dyed cloth with undyed woven bands: Scripture gives no colours and no emblems.")


if __name__ == "__main__":
    place_only() if "place" in sys.argv else main()  # single-threaded cloth simulation: no render lock, run it with nice -n 10
