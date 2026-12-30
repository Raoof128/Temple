"""Bronze of both courts: altars of burnt offering with a real fire bed, their vessels, and the laver.

  python build_bronzework.py                writes bronzework (.blend, .json, .glb)
  python build_bronzework.py shot <views>   test renders: altar0..2 vessels0..2 laver0..2 tmp_altar0..2 tmp_vessels0..2
  python build_bronzework.py fire           simulates the two fires into work/fire (own solver: the fluid module in this Blender wheel does not run)

Pieces are modelled in their final place. Sizes: Exodus 27:1-8, 30:18, 38:1-8; 2 Chronicles 4:1; 1 Kings 7:40-47.
"""
import math, pathlib, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import bpy, numpy as np
import core, prop_lib as P
from prop_lib import vnoise, smoothstep, n_
from mathutils import Matrix, Vector

pi = math.pi; HB = 1 / 6; OUT = []; WEB = lambda: P.Q < .7


def add(comp, part, mat, o, at=None):
    """Register a mesh for a component; `at` lists placements (x, y, z, rz)."""
    o.data.materials.clear(); o.data.materials.append(core.shared(mat) if isinstance(mat, str) else mat); objs = []
    for i, (x, y, z, r) in enumerate(at or [(0, 0, 0, 0)]):
        q = o if i == 0 else P.link(bpy.data.objects.new(part, o.data)); q.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(r, 4, "Z"); q.name = f"{comp}.{part}"; q["component"], q["part"] = comp, part; objs.append(q)
    OUT.extend(objs); return objs


# --------------------------------------------------------------------------------------------- shared small parts
def dome(r=.026, h=.013, seg=14):
    return [(0, h), (r * .45, h * .92), (r * .8, h * .60), (r * .97, h * .22), (r, 0)] if not WEB() else [(0, h), (r * .75, h * .7), (r, 0)]

def rivets(pts, nrm, r=.026, h=.013, seed=0):
    """Hammered rivet heads at points with outward normals. One mesh, each head a little different."""
    seg = 12 if not WEB() else 5; pr = np.array(dome(r, h)); rg = np.random.default_rng(seed); V, F, U = [], [], []; a = np.arange(seg) * 2 * pi / seg; k = 0; m = len(pr)
    for p, n in zip(pts, nrm):
        n = np.array(n, float); n /= np.linalg.norm(n); t = np.cross(n, (0, 0, 1) if abs(n[2]) < .9 else (1, 0, 0)); t /= np.linalg.norm(t); b = np.cross(n, t); s = rg.uniform(.88, 1.14); e = rg.uniform(.92, 1.08); q = np.array(p) + t * rg.normal(0, r * .14) + b * rg.normal(0, r * .14); tip = rg.normal(0, .12, 2)
        V.append(q + n * h * s); ring = []
        for i in range(1, m): rr, z = pr[i] * s; c = np.cos(a) * rr * e, np.sin(a) * rr / e; V += list(q + np.outer(c[0], t) + np.outer(c[1], b) + np.outer(z + c[0] * tip[0] + c[1] * tip[1] - (.15 * h if i == m - 1 else 0), n))
        for j in range(seg):
            J = (j + 1) % seg; F.append((k, k + 1 + j, k + 1 + J))
            for i in range(m - 2): A, B = k + 1 + i * seg, k + 1 + (i + 1) * seg; F.append((A + j, B + j, B + J, A + J))
        k += 1 + seg * (m - 1)
    V = np.array(V); o = P.mesh("rivets", V, F); P.cube_uv(o); return P.clean(o, 1e-7) if len(F) < 60000 else o

def sheet(w, h, th, seed, dent=.010, cuts=14):
    """Beaten sheet standing in XZ, front face towards -Y, buckled a little between its fixings."""
    nu, nv = max(2, n_(cuts * w / max(w, h), 3)), max(2, n_(cuts * h / max(w, h), 3)); u, v = np.meshgrid(np.linspace(-w / 2, w / 2, nu + 1), np.linspace(-h / 2, h / 2, nv + 1)); e = np.minimum(w / 2 - np.abs(u), h / 2 - np.abs(v)); k = smoothstep(e, 0, min(w, h) * .3)
    q = np.stack([u, v, 0 * u + seed * 3.7], -1); d = dent * (.35 if WEB() else 1) * (vnoise(q, 1.5, seed, 2) * 1.2 + .25 * vnoise(q, 5, seed + 3)) * k; f = np.stack([u, -th / 2 - d, v], -1); b = .006; ring = []
    # front with rolled edge, then the sides back to the body
    X = f; o = P.surf(X, np.stack([u + seed * 1.31, v + seed * 2.17], -1), sharp=0); me = o.data
    idx = lambda i, j: i * (nu + 1) + j; loop = [idx(0, j) for j in range(nu + 1)] + [idx(i, nu) for i in range(1, nv + 1)] + [idx(nv, j) for j in range(nu - 1, -1, -1)] + [idx(i, 0) for i in range(nv - 1, 0, -1)]; L = f.reshape(-1, 3)[loop]; c = np.sign(L) * [1, 0, 1]; r1 = L + np.stack([np.where(np.abs(np.abs(L[:, 0]) - w / 2) < 1e-6, np.sign(L[:, 0]) * b, 0), 0 * L[:, 0] + b, np.where(np.abs(np.abs(L[:, 2]) - h / 2) < 1e-6, np.sign(L[:, 2]) * b, 0)], 1); r2 = r1.copy(); r2[:, 1] = th / 2
    per = np.linspace(0, 2 * (w + h), len(L) + 1); sk = P.surf(np.array([L, r1, r2]), np.stack(np.meshgrid(per, [0, .01, .03]), -1), True, sharp=0); o = P.join([o, sk]); P.clean(o, 1e-5)
    if sum(p.normal.y * p.area for p in o.data.polygons) > 0: o.data.flip_normals()
    return P.smooth(o, 50)

def horn(root, h, lean, z0, e, seed=0):
    """Corner of the altar drawn up into a horn, one with the body. Built for the (+x, +y) corner whose outer faces stand at x = y = e."""
    k, m = n_(26, 8), n_(9, 3); X = []
    for t in np.linspace(0, 1, k):
        w = root * (.25 + .75 * (1 - t) ** 1.15 * (1 - .12 * math.sin(pi * t))) + root * .16 * math.exp(-t / .035); out = e + lean * t ** 2.2; s = np.linspace(-1, 1, m * 2, endpoint=False); q = np.array([(u, -1) for u in s] + [(1, u) for u in s] + [(-u, 1) for u in s] + [(-1, -u) for u in s]); n = np.linalg.norm(q, axis=1)[:, None]; rn = .16 + .55 * t; q = q * (1 - rn) + q / n * rn; X.append(np.column_stack([out - w / 2 + q[:, 0] * w / 2, out - w / 2 + q[:, 1] * w / 2, np.full(len(q), z0 + h * t)]))
    X = np.array(X); tip = X[-1].mean(0); X = np.concatenate([X, [tip + (X[-1] - tip) * f + [0, 0, d * root] for f, d in ((.8, .03), (.45, .055), (.1, .062))]]); o = P.surf(X, np.stack(np.meshgrid(np.linspace(0, root * 4, X.shape[1] + 1), np.linspace(0, h, len(X))), -1), True, cap=(False, True), sharp=60); return P.wobble(o, root * .012, 2.2 / root * .4, seed)


# --------------------------------------------------------------------------------------------------- wood and fire
def charred():
    """Split wood burning down: heartwood, then cracked charcoal, ash bloom and live edges. Vertex colour `burn`: R char, G glow, B bark."""
    m = bpy.data.materials.get("charred")
    if m: return m
    import materials as M
    g = M.G("charred"); p = g.pos(); A = g.node("Attribute", (), None, attribute_name="burn", attribute_type="GEOMETRY"); R, Gl, B = [M.S(g, x) for x in g.node("SeparateColor", [M.S(g, A.outputs["Color"])], None).outputs]; uv = g.uv(); a, l, _ = g.sep(uv)
    fib = g.noise(g.xyz(a * 26., l * 1.6), 1., 4., .62); ring = g.noise(g.xyz(a * 7., l * .7), 1., 3.); wood = g.mix(g.mix((.32, .17, .075), (.20, .085, .035), ring), (.46, .28, .14), g.step(fib, .5, .75) * .6)
    bk = g.noise(g.xyz(a * 9., l * 2.6), 1., 6., .7, 1.2); bark = g.mix((.050, .032, .022), (.17, .115, .075), g.step(bk, .4, .7)); col = g.mix(wood, bark, g.step(B, .45, .55))
    warp = g.v("ADD", g.xyz(a * 1.25, l), g.v("SCALE", g.noise(p, 7., 3., out=1), scale=.05)); cr = g.node("TexVoronoi", {"Vector": warp, "Scale": 9.}, "Distance", feature="DISTANCE_TO_EDGE")
    ch = g.step(R + (g.noise(p, 6., 5., .7) - .5) * .7, .42, .62); crack = g.step(cr, .10, .0) * ch; scorch = g.step(R + (g.noise(p, 4., 4.) - .5) * .5, .12, .5); col = g.mix(col, (.035, .018, .009), scorch * .9); col = g.mix(col, g.mix((.010, .0095, .009), (.030, .029, .028), g.noise(p, 40., 3.)), ch)
    glow = g.m("MULTIPLY", g.step(Gl + (g.noise(p, 5., 5., .68) - .5) * 1.1, .42, .95), g.m("ADD", crack * .8, g.step(g.noise(p, 13., 5., .7), .42, .7) * .75, clamp=True)); up = g.sep(g.node("NewGeometry", (), "Normal"))[2]
    ash = g.m("MULTIPLY", g.step(g.noise(p, 9., 6., .72) + up * .12 + Gl * .12, .56, .72), ch); ash = g.m("MULTIPLY", ash, 1 - glow * .8); col = g.mix(col, (.44, .42, .40), ash * .85)
    h = fib * .010 * (1 - ch) + bk * .03 * B * (1 - ch) + crack * -.030 + ch * g.noise(p, 22., 4., .65) * .010 + ash * .004; s = g.bsdf(Base_Color=col, Roughness=.86 - ch * .22 + ash * .3, Specular_IOR_Level=.4, Normal=g.bump(h)); T = 860. + glow * 480.
    g.done(g.node("AddShader", [s, M._heat(g, T, g.m("POWER", glow, 1.8) * 16.)])); g.mat.name = "charred"; return g.mat

def log(L, r, seed, burn, wedge=None):
    """Split billet along X. Section is a wedge of the trunk: two riven faces and an arc of bark. burn(p) -> (char, glow)."""
    rg = np.random.default_rng(seed); seg, k = n_(34, 9), n_(46, 8); a = np.arange(seg) * 2 * pi / seg; half = wedge or rg.choice([pi / 2, pi / 3.2, pi * .98]); x = np.linspace(-L / 2, L / 2, k); c, s = np.cos(a), np.sin(a)
    # radius of a wedge seen from its middle: arc on the bark side, chords on the split sides
    cx = r * .52; pts = np.array([(0, 0)] + [(r * math.cos(t), r * math.sin(t)) for t in np.linspace(-half / 1, half / 1, 24)]) if half < pi * .9 else np.array([(r * math.cos(t), r * math.sin(t)) for t in np.linspace(0, 2 * pi, 40)[:-1]]); pts = pts - pts.mean(0); poly = np.concatenate([pts, pts[:1]]); rad = np.zeros(seg); bark = np.zeros(seg)
    for i in range(seg):
        for j in range(len(poly) - 1):
            p, q = poly[j], poly[j + 1]; d = q - p; det = c[i] * -d[1] + s[i] * d[0]
            if abs(det) < 1e-9: continue
            t, u = (p[0] * -d[1] + p[1] * d[0]) / det, (c[i] * p[1] - s[i] * p[0]) / det
            if t > 0 and -1e-6 <= u <= 1 + 1e-6: rad[i] = t; bark[i] = half > pi * .9 or 0 < j < len(poly) - 2
    A, Xx = np.meshgrid(a, x); R0 = np.repeat(rad[None], k, 0); B = np.repeat(bark[None], k, 0); q = np.stack([np.cos(A) * 2.2, np.sin(A) * 2.2, Xx * .8 / (r * 4)], -1); fib = vnoise(np.stack([np.cos(A) * 5, np.sin(A) * 5, Xx * .35 / r * .3], -1), 1.6, seed, 3)
    y0, z0 = vnoise(np.stack([x * .6, 0 * x, 0 * x], 1), 1, seed) * r * .35, vnoise(np.stack([x * .6, 0 * x + 5, 0 * x], 1), 1, seed) * r * .35; P0 = np.stack([Xx, y0[:, None] + R0 * np.cos(A), z0[:, None] + R0 * np.sin(A)], -1); bn = burn(P0); ch = bn[0]
    R1 = R0 * (1 + .16 * vnoise(q, 1., seed + 2, 2) + .07 * fib) * (1 - .30 * smoothstep(ch, .5, 1.1) * (.6 + .5 * vnoise(q, 2.2, seed + 7, 2))) ; end = np.minimum(1, (L / 2 - np.abs(Xx)) / (r * .22) + .80 + .1 * vnoise(q, 1.5, seed + 9)); R1 *= end; Xx = Xx + np.sign(Xx) * (np.abs(Xx) > L / 2 - 1e-6) * r * .22 * vnoise(q, 1.2, seed + 4)
    X = np.stack([Xx, y0[:, None] + R1 * np.cos(A), z0[:, None] + R1 * np.sin(A)], -1); uv = np.stack(np.meshgrid(np.arange(seg + 1) * 2 * pi * r / seg, x + seed), -1); o = P.surf(X, uv, True, cap=(True, True), sharp=38); v = P.verts(o); f = X.reshape(-1, 3); at = np.array([np.argmin(((f - p) ** 2).sum(1)) for p in v]); P.put_attr(o, "burn", np.stack([ch, bn[1], B], -1).reshape(-1, 3)[at]); return o

def tongues(n, R, h0, seed, z=0.):
    """Flame bodies for the browser: twisting tapered tongues rising from the bed."""
    r = np.random.default_rng(seed); out = []
    for i in range(n):
        q = R * ((i + .5) / n) ** .5; a = i * 2.4; h = h0 * r.uniform(.45, 1.) * (1 - .45 * (q / R) ** 2); w = h * r.uniform(.13, .20); t = np.linspace(0, 1, n_(22, 8)); c = np.column_stack([q * math.cos(a) + w * .7 * np.sin(t * 5 + i) * t, q * math.sin(a) + w * .7 * np.cos(t * 4 + i * 2) * t, z + t * h]); o = P.tube(c, w * np.interp(t, (0, .12, .3, .6, .85, 1), (.5, .9, 1., .62, .24, .02)), 12, prof=lambda A, s, rr: rr * (1 + .28 * np.cos(2 * A + s * 5 / h + i)), round_ends=False, sharp=0); v = P.verts(o); tt = (v[:, 2] - z) / h; P.put_attr(o, "flame", np.stack([tt, .85 - .3 * tt, 0 * tt], 1)); out.append(o)
    return P.join(out, "tongues")

def ash_bed(W, z, hgt, seed, D=None):
    n = n_(90, 16); u, v = np.meshgrid(np.linspace(-W / 2, W / 2, n), np.linspace(-(D or W) / 2, (D or W) / 2, n)); r = np.hypot(u, v) / (W / 2); q = np.stack([u, v, 0 * u], -1); h = z + hgt * np.clip(1 - r ** 2 * .7, 0, 1) + hgt * .5 * vnoise(q, 1.6 * 2 / W ** .5, seed, 4) + hgt * .16 * vnoise(q, 7 / W ** .3, seed + 4, 3); return P.surf(np.stack([u, v, h], -1), np.stack([u, v], -1), sharp=0)

FIRE = core.WORK / "fire"
FIRES = {"tab": dict(size=(5., 5., 6.2), n=(112, 112, 140), R=1.45, blobs=20, blob=.17, life=.34, seed=3), "tmp": dict(size=(13., 13., 14.5), n=(144, 144, 160), R=3.7, blobs=38, blob=.34, life=.52, seed=8)}

def burn(name, dt=1 / 48, steps=105):
    """Small gas solver for a wood fire: heated fuel leaves the bed, rises, rolls up and burns out. Semi-Lagrangian with a
    MacCormack pass on the flame, spectral pressure solve, vorticity confinement. Lengths in cubits, time in seconds."""
    site = next(pathlib.Path(bpy.utils.resource_path("LOCAL")).glob("python/lib/python3*/site-packages")); sys.path.append(str(site)); import openvdb, time
    c = FIRES[name]; n = np.array(c["n"]); size = np.array(c["size"]); h = size / n; rg = np.random.default_rng(c["seed"]); f4 = np.float32; G = np.meshgrid(*[np.arange(k, dtype=f4) for k in n], indexing="ij")
    X, Y, Z = [(G[i] + .5) * f4(h[i]) - f4(size[i] / 2 if i < 2 else .15) for i in range(3)]; vel = [np.zeros(n, f4) for _ in range(3)]; r = np.zeros(n, f4); T = np.zeros(n, f4); K = np.meshgrid(*[np.fft.fftfreq(n[0], h[0]) * 2 * pi, np.fft.fftfreq(n[1], h[1]) * 2 * pi, np.fft.rfftfreq(n[2], h[2]) * 2 * pi], indexing="ij"); K = [k.astype(f4) for k in K]; K2 = sum(k * k for k in K); K2[0, 0, 0] = 1
    q = c["R"] * np.sqrt((np.arange(c["blobs"]) + .5) / c["blobs"]); a = np.arange(c["blobs"]) * 2.4 + rg.normal(0, .3, c["blobs"]); C = np.column_stack([q * np.cos(a), q * np.sin(a), rg.uniform(.05, .22, c["blobs"]) * c["blob"] / .17]); S = rg.uniform(.6, 1.35, c["blobs"]) * c["blob"]; ph = rg.uniform(0, 6.28, (c["blobs"], 2)); sponge = np.clip((size[2] - .15 - Z) / (size[2] * .16), 0, 1).astype(f4); floor = (Z > -.02).astype(f4)
    def gather(fs, p):
        i = [np.floor(k).astype(np.int32) for k in p]; w = [k - j for k, j in zip(p, i)]; out = [0.] * len(fs); I = [(j % m, (j + 1) % m) for j, m in zip(i, n)]; I[2] = (np.clip(i[2], 0, n[2] - 1), np.clip(i[2] + 1, 0, n[2] - 1))
        for a_ in (0, 1):
            for b_ in (0, 1):
                ab = (w[0] if a_ else 1 - w[0]) * (w[1] if b_ else 1 - w[1]); flat = (I[0][a_] * n[1] + I[1][b_]) * n[2]
                for d_ in (0, 1): k = flat + I[2][d_]; W = ab * (w[2] if d_ else 1 - w[2]); out = [o + W * f.ravel()[k] for o, f in zip(out, fs)]
        return out
    t0 = time.time()
    for s in range(steps):
        t = s * dt; src = np.zeros(n, f4)
        for (x, y, z), w, (p1, p2) in zip(C, S, ph):
            k = 1 + .55 * math.sin(t * 9 + p1) * math.sin(t * 5.3 + p2); lo = [max(0, int((v + (size[i] / 2 if i < 2 else .15) - 2.2 * w) / h[i])) for i, v in enumerate((x, y, z))]; hi = [int((v + (size[i] / 2 if i < 2 else .15) + 2.2 * w) / h[i]) + 1 for i, v in enumerate((x, y, z))]; b = tuple(slice(l, u) for l, u in zip(lo, hi)); src[b] = np.maximum(src[b], k * np.exp(-(((X[b] - x) / w) ** 2 + ((Y[b] - y) / w) ** 2 + ((Z[b] - z) / (w * .6)) ** 2)))
        lit = np.clip(src * 1.5, 0, 1); r = np.maximum(r, lit); T = np.maximum(T, lit); acc = 34. * T
        w = [np.gradient(v, *h.astype(f4)) for v in vel]; om = [w[2][1] - w[1][2], w[0][2] - w[2][0], w[1][0] - w[0][1]]; m = np.sqrt(om[0] ** 2 + om[1] ** 2 + om[2] ** 2); g = np.gradient(m, *h.astype(f4)); l = np.sqrt(g[0] ** 2 + g[1] ** 2 + g[2] ** 2) + 1e-3; g = [k / l for k in g]; e = .30 * h[0] * 4
        vel[0] += dt * e * (g[1] * om[2] - g[2] * om[1]); vel[1] += dt * e * (g[2] * om[0] - g[0] * om[2]); vel[2] += dt * (e * (g[0] * om[1] - g[1] * om[0]) + acc); vel[0] += dt * 1.1 * T * math.sin(t * 1.7)  # a light, shifting draught
        div = lit * 9.; F = [np.fft.rfftn(v * sponge * floor) for v in vel]; P_ = (sum(1j * k * f for k, f in zip(K, F)) - np.fft.rfftn(div)) / -K2; vel = [np.fft.irfftn(f - 1j * k * P_, s=tuple(n)).astype(f4) for k, f in zip(K, F)]
        back = [G[i] - vel[i] * f4(dt / h[i]) for i in range(3)]; fwd = [G[i] + vel[i] * f4(dt / h[i]) for i in range(3)]; new = gather([*vel, T, r], back); r1 = new[4]; rb = gather([r1], fwd)[0]; r2 = np.clip(r1 + .5 * (r - rb), 0, 1); r2 = np.where(np.abs(r2 - r1) > .25, r1, r2)
        vel = new[:3]; r = np.maximum(r2 - f4(dt / c["life"]) * (.55 + .9 * (1 - r2)), 0) * (sponge > .5); T = np.maximum(new[3] * f4(1 - dt * 1.5), 0) * sponge
        if s % 15 == 0: print(f"[fire] {name} step {s} {time.time() - t0:.0f}s top speed {max(float(np.abs(v).max()) for v in vel):.1f} flame top {float(Z[r > .1].max()) if (r > .1).any() else 0:.2f}", flush=True)
    grids = []
    for nm, d in (("flame", r), ("temperature", T), ("density", np.clip(T - r, 0, 1) * (T > .03))):
        g = openvdb.FloatGrid(); g.copyFromArray(np.where(d < .004, 0, d).astype(f4), tolerance=0); g.name = nm; tr = openvdb.createLinearTransform(1.); tr.postScale(tuple(map(float, h))); tr.postTranslate((-size[0] / 2 + h[0] / 2, -size[1] / 2 + h[1] / 2, -.15 + h[2] / 2)); g.transform = tr; g.gridClass = openvdb.GridClass.FOG_VOLUME; grids.append(g)
    FIRE.mkdir(exist_ok=True); openvdb.write(str(FIRE / f"{name}.vdb"), grids=grids); np.save(FIRE / f"{name}.npy", r.max(1).T[::-1])

def fire_volume(name, at, scale=1.):
    """Simulated flames as a volume: emission only from the burning gas, blackbody coloured, thin smoke above."""
    f = FIRE / f"{name}.vdb"
    if not f.exists(): return None
    m = bpy.data.materials.get("fireVolume")
    if not m:
        m = bpy.data.materials.new("fireVolume"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N = lambda k, **p: (lambda n: [setattr(n, a, b) for a, b in p.items()] and n or n)(t.nodes.new("ShaderNode" + k)); L = t.links.new
        fl = N("Attribute", attribute_name="flame"); ma = N("ValToRGB"); r = ma.color_ramp; [r.elements.new(.5) for _ in range(3)]; [(setattr(e, "position", x), setattr(e, "color", (v, v, v, 1))) for e, (x, v) in zip(r.elements, ((0, 0), (.10, .05), (.38, 1), (.70, .42), (1, .10)))]; L(fl.outputs["Fac"], ma.inputs[0]); T = N("MapRange"); [T.inputs[i].__setattr__("default_value", v) for i, v in ((1, 0), (2, 1), (3, 1450), (4, 2050))]; L(ma.outputs[0], T.inputs[0]); bb = N("Blackbody"); L(T.outputs[0], bb.inputs[0]); pw = N("Math", operation="POWER"); pw.inputs[1].default_value = 1.6; L(ma.outputs[0], pw.inputs[0]); st = N("Math", operation="MULTIPLY"); st.inputs[1].default_value = 26; L(pw.outputs[0], st.inputs[0])
        em = N("Emission"); L(bb.outputs[0], em.inputs[0]); L(st.outputs[0], em.inputs[1]); de = N("Attribute", attribute_name="density"); sm = N("Math", operation="MULTIPLY"); sm.inputs[1].default_value = .10; L(de.outputs["Fac"], sm.inputs[0]); sc = N("VolumeScatter"); sc.inputs["Color"].default_value = (.5, .5, .52, 1); L(sm.outputs[0], sc.inputs["Density"]); ad = N("AddShader"); L(em.outputs[0], ad.inputs[0]); L(sc.outputs[0], ad.inputs[1]); o = N("OutputMaterial"); L(ad.outputs[0], o.inputs["Volume"])
    v = bpy.data.volumes.new(name); v.filepath = str(f); v.materials.append(m); o = P.link(bpy.data.objects.new(name, v)); o.location = at; o.scale = (scale,) * 3; return o


# ------------------------------------------------------------------------------------------- tabernacle: the altar
def tab_altar():
    C = "tab.altar"; cx, cy = 0., -27.; B = []; E = 2.5; H = 3.; rv, rn = [], []; T = Matrix.Translation((cx, cy, 0))
    # hollow of planks: a wooden box, seen only as the bronze that covers it
    inner = P.mould(2 * E - .05, 2 * E - .05, [(-.17, .0), (0, 0), (0, H - .02), (-.17, H - .02)], 10, .0, 1); B.append(inner); sd = 0
    def side_put(o, k): P.move(o, rz=k * pi / 2); return o
    cols = [-2.5, -1.22, .02, 1.28, 2.5]
    for k in range(4):
        for j, (z0, z1) in enumerate(((.0, 1.56), (1.56, H - .11))):
            for i in range(4):
                x0, x1 = cols[i] + .06 * j * (0 < i), cols[i + 1] + .06 * j * (i < 3); w, h = x1 - x0 + (.035 if i < 3 else 0) - (.03 if i in (0, 3) else 0), z1 - z0 + .02; o = sheet(w, h, .022, sd, .013, 18); sd += 1; P.move(o, (x0 + x1) / 2 + (.015 if i == 0 else -.015 if i == 3 else 0), -(E - .017) - .003 * (i % 2), (z0 + z1) / 2, ry=.002 * ((sd * 7) % 5 - 2)); B.append(side_put(o, k))
        # corner angles, rim strap and a mid strap, all riveted
        for z, h in ((H - .125, .20),): B.append(side_put(P.box(2 * E - .30, .02, h, .005, 2, 26, (0, -(E - .008), z), .003, k), k))
        for s in (-1, 1): B.append(side_put(P.box(.17, .022, H - .02, .005, 2, 20, (s * (E - .085), -(E - .011), H / 2), .0022, k * 2 + s), k))
        stp = .165 if not WEB() else .33; pt = [(x, H - z) for x in np.arange(-2.28, 2.3, stp) for z in (.065, .185)] + [(s * (E - .085 + q), z) for s in (-1, 1) for z in np.arange(1.75, 2.75, stp) for q in (.045, -.045)] + [(x + .06 + .02 * 0, z) for x in cols[1:4] for z in np.arange(1.72, 2.74, stp)]; pt += [(x, z) for x in cols[1:4] for z in np.arange(.12, 1.5, stp * 1.4)]
        a = k * pi / 2; c, s_ = math.cos(a), math.sin(a)
        for x, z in pt: y = -(E + .001); rv.append((x * c - y * s_, x * s_ + y * c, z)); rn.append((s_, -c, 0))
    B.append(P.mould(2 * E - .012, 2 * E - .012, [(-.205, H - .06), (.004, H - .06), (.006, H - .052), (.006, H - .008), (0, H), (-.195, H), (-.205, H - .01)], 30, .004, 5)); B.append(P.mould(2 * E - .40, 2 * E - .40, [(0, 1.8), (.004, 1.8), (.004, H - .02), (0, H - .02)], 10, .004, 6)); B.append(rivets(rv, rn, .027, .014))
    body = P.join(B, "altar_body"); hz = 2.93; horns = P.join([P.move(horn(.46, .735, .12, hz, 2.495, k), rz=k * pi / 2) for k in range(4)], "altar_horns")
    # ledge at half height, on brackets, with a turned-down lip
    ld = [P.mould(2 * E, 2 * E, [(.0, 1.565), (.44, 1.565), (.443, 1.50), (.452, 1.50), (.452, 1.612), (.446, 1.62), (.0, 1.62)], 40, .006, 7)]; lr, ln = [], []
    for k in range(4):
        for x in np.linspace(-2.1, 2.1, 6): br = P.mesh("br", [(x + u * .035, y, z) for u in (-1, 1) for y, z in ((-2.5, 1.12), (-2.545, 1.12), (-2.62, 1.30), (-2.90, 1.52), (-2.90, 1.565), (-2.5, 1.565))], [(0, 1, 2, 3, 4, 5), (11, 10, 9, 8, 7, 6)] + [(i, 6 + i, 6 + (i + 1) % 6, (i + 1) % 6) for i in range(6)]); P.cube_uv(P.clean(br)); P.smooth(br, 25); ld.append(P.move(br, rz=k * pi / 2))
        a = k * pi / 2; c, s_ = math.cos(a), math.sin(a)
        for x in np.arange(-2.8, 2.85, .23 if not WEB() else .46): lr.append((x * c + 2.86 * s_, x * s_ - 2.86 * c, 1.618)); ln.append((0, 0, 1))
    ld.append(rivets(lr, ln, .024, .011, 3)); ledge = P.join(ld, "altar_ledge")
    # network: round bars woven over and under, set in a frame
    net = []; sp = .185 if not WEB() else .30; xs = np.arange(-2.6 + sp / 2, 2.6, sp); zs = np.arange(.13, 1.47, sp); amp = .017; rb = .0165; D = 2.62
    for k in range(4):
        W = []
        for i, x in enumerate(xs): z = np.linspace(.05, 1.49, n_(len(zs) * 5, 3)) if not WEB() else np.concatenate([[.05], zs, [1.49]]); W.append(P.tube(np.column_stack([x + .006 * vnoise(np.column_stack([z, z * 0 + x, z * 0]), 2, k), -D + amp * np.cos((z - zs[0]) / sp * pi + pi * i), z]), rb, 9 if not WEB() else 4, round_ends=False, sharp=0))
        for j, z in enumerate(zs): x = np.linspace(-2.6, 2.6, n_(len(xs) * 5, 4)) if not WEB() else np.concatenate([[-2.6], xs, [2.6]]); W.append(P.tube(np.column_stack([x, -D - amp * np.cos((x - xs[0]) / sp * pi + pi * j), z + .006 * vnoise(np.column_stack([x, x * 0 + z, x * 0]), 2, k + 5)]), rb, 9 if not WEB() else 4, round_ends=False, sharp=0))
        W += [P.box(5.27, .05, .055, .010, 2, 30, (0, -D, z), .004, k) for z in (.045, 1.475)] + [P.box(.06, .055, 1.46, .010, 2, 12, (s * 2.605, -D, .76), .003, k + s) for s in (-1, 1)]; net.append(P.move(P.join(W), rz=k * pi / 2))
    grating = P.join(net, "altar_grating")
    q0 = P.Q; P.Q = max(q0, .5); rg = [P.ring(.17, .045, "y", 48, 16, .15, 7), P.tube([(-.235, 0, 0), (-.20, 0, .055), (-.15, 0, .062), (-.105, 0, 0), (-.15, 0, -.062), (-.20, 0, -.055), (-.235, 0, 0)], .022, 12), P.box(.03, .20, .26, .008, 2, 3, (-.185, 0, 0), .002)] + [P.move(P.lathe(dome(.022, .012), 12), -.171, y, z, ry=pi / 2) for y in (-.065, .065) for z in (-.09, .09)]; rmesh = P.join(rg, "altar_ring")
    import build_furniture as BF; pole = BF.pole(8.4, .11, (-2.4, 2.4), 1.22, 31); P.Q = q0
    bodies = [body, horns, ledge, grating]
    logs = fire_bed(C, (cx, cy), 2.62, 2.25, 14, 3.4, .13, 41, "tab")
    def soot(p, n, R, G, Bv):  # black above the bed and round the lip, streaks of fat below it
        z = p[:, 2]; r = np.maximum(np.abs(p[:, 0]), np.abs(p[:, 1])); q = vnoise(p, 1.4, 3, 4); inner = smoothstep(-r, -2.42, -2.28); near = smoothstep(z, 2.55, 3.0); a = np.where(np.abs(p[:, 0]) > np.abs(p[:, 1]), p[:, 1], p[:, 0]); streak = smoothstep(vnoise(np.column_stack([a * 5, z * .35, r * 0]), 1., 9, 3), .12, .5) * smoothstep(z, 1.7, 2.95)
        s = np.clip(inner * near * 1.1 + near * (.30 + .5 * q) * (n[:, 2] > .3) + .55 * streak * (r < 2.62) + .5 * smoothstep(z, 2.95, 3.1) * smoothstep(q, -.1, .5), 0, 1); return R * (1 - .8 * s), np.maximum(G, s), Bv * (1 - s) * (.6 + .5 * (z < 1.7))
    for o in bodies: o.data.transform(Matrix.Identity(4))
    if not WEB(): P.weather(bodies, extra=soot, seed=1); P.weather([rmesh], green=.6, seed=2); P.weather([pole], green=.35, seed=3)
    for part, mat, o in (("body", "bronze", body), ("horn", "bronze", horns), ("ledge", "bronzeDark", ledge), ("grating", "bronzeDark", grating)): add(C, part, mat, o, [(cx, cy, 0, 0)])
    add(C, "ring", "bronze", rmesh, [(cx + x * 2.8, cy + y * 2.4, 1.32, 0 if x > 0 else pi) for x in (-1, 1) for y in (-1, 1)]); add(C, "pole", "bronze", pole, [(cx + x * 2.8, cy, 1.32 - .012, 0) for x in (-1, 1)])

def fire_bed(C, c, z, R, nlog, L, r, seed, vol):
    """Ash, embers, charred split logs and flames for a hearth centred at c."""
    rg = np.random.default_rng(seed); W = 2 * R + .12; S = R / 2.25; bed = ash_bed(W, z - .02, .11 * S ** .7, seed); add(C, "hearth", "ash", bed, [(*c, 0, 0)])
    import build_furniture as BF
    em = BF.coals(150 if not WEB() else 44, R * .74, .06 * S ** .6, .14 * S ** .6, seed, .5 / S ** .3); add(C, "embers", "ember", em, [(*c, z + .05 * S ** .5, 0)]); logs = []; per = nlog // 2
    for i in range(nlog):
        lay = i // per; q = ((i % per) - (per - 1) / 2) / per * R * 1.55; yaw = rg.normal(0, .10) + lay * pi / 2; l = L * rg.uniform(.82, 1.); off = rg.normal(0, .10 * S); zc = z + .17 * S ** .6 + r * .85 + lay * r * 1.9; ca, sa = math.cos(yaw), math.sin(yaw); base = np.array([off * ca - q * sa, off * sa + q * ca, zc]); tilt = rg.normal(0, .03)
        def burn(p, ca=ca, sa=sa, base=base, i=i):
            x = p[..., 0] * ca - p[..., 1] * sa + base[0]; y = p[..., 0] * sa + p[..., 1] * ca + base[1]; d = np.hypot(x, y) / R; k = np.clip(1.30 - d * 1.05 - (p[..., 2] / r) * .10 + .25 * vnoise(np.stack([x, y, p[..., 2]], -1), 1.7 / S, 6, 2), 0, 1); return k, np.clip(k * 1.05 - .12 - (p[..., 2] / r) * .16, 0, 1)
        o = log(l, r * rg.uniform(.85, 1.2) * 1.12, seed * 10 + i, burn); P.move(o, *base, ry=tilt, rz=yaw); logs.append(o)
    add(C, "wood", charred(), P.join(logs, "logs"), [(*c, 0, 0)])
    if WEB(): add(C, "flame", "flame", tongues(16 if S < 2 else 26, R * .62, 1.15 * S ** .75, seed, z + .2 * S ** .6), [(*c, 0, 0)])
    else:
        v = fire_volume(vol, (*c, z + .05), 1.)
        if v: v["component"], v["part"] = C, "flame"; OUT.append(v)
        else: add(C, "flame", "flame", tongues(30, R * .62, 1.15 * S ** .75, seed, z + .2 * S ** .6), [(*c, 0, 0)])


# ------------------------------------------------------------------------------------------------ vessels
def handle_loop(r, w, t, drop, seed=0):
    return P.tube(P.spline([(0, -w / 2, 0), (r * .5, -w / 2 * .98, .01 - drop * .2), (r, -w / 4, -drop), (r * 1.04, 0, -drop * 1.1), (r, w / 4, -drop), (r * .5, w / 2 * .98, .01 - drop * .2), (0, w / 2, 0)], 30), t * np.interp(np.linspace(0, 1, 31), (0, .5, 1), (1.15, .92, 1.15)), 12)

def cauldron(R, H, seed, handles=True):
    """Cast pot for the ashes: round belly, rolled lip, two riveted handles."""
    k = H / .5; s = R / .34; q = lambda a, b: (a * s, b * k); prof = [q(0, 0), q(.10, .001), q(.20, .012), q(.285, .065), q(.332, .15), q(.340, .22), q(.325, .31), q(.297, .39), q(.290, .425), q(.300, .455), q(.330, .478), q(.340, .490), q(.334, .500), q(.318, .497), q(.290, .470), q(.274, .425), q(.281, .39), q(.309, .31), q(.324, .22), q(.316, .15), q(.268, .078), q(.19, .034), q(0, .026)]
    o = P.lathe(prof, 72, wob=lambda a, z, r: (r * (1 + .012 * np.cos(2 * a + seed) + .007 * vnoise(np.stack([np.cos(a), np.sin(a), z / R], -1), 2.2, seed, 2)), z + .004 * k * np.cos(a * 2 + seed * 2) * (z > .4 * k))); parts = [o, P.move(P.wire(np.column_stack([np.cos(np.arange(60) * pi / 30), np.sin(np.arange(60) * pi / 30), 0 * np.arange(60)]) * (.298 * s, .298 * s, 0) + (0, 0, .408 * k), .008 * s, .04 * s, "rope"))]
    if handles:
        for g in (0, pi):
            parts.append(P.move(handle_loop(.10 * s, .20 * s, .0135 * s, .02 * k), .322 * s * math.cos(g), .322 * s * math.sin(g), .345 * k, rz=g))
            for y in (-.10, .10): parts.append(P.move(P.box(.012, .05 * s, .075 * k, .004, 2, 2), *(Matrix.Rotation(g, 3, "Z") @ Vector((.313 * s, y * s, .335 * k))), rz=g + y * 2.2 / 1)); parts.append(P.move(P.lathe(dome(.014 * s, .009 * s), 12), *(Matrix.Rotation(g, 3, "Z") @ Vector((.318 * s, y * s, .312 * k))), rx=0, ry=pi / 2, rz=g + y * 2.2))
    return P.join(parts, "pot")

def basin(R, H, seed):
    """Sprinkling bowl: thin beaten wall, foot ring, flutes and a boss in the middle."""
    s, k = R / .26, H / .14; prof = [(0, .004), (.06, .004), (.075, 0), (.092, 0), (.10, .008), (.15, .020), (.205, .055), (.240, .098), (.252, .130), (.260, .138), (.257, .1425), (.248, .140), (.233, .100), (.197, .060), (.145, .028), (.09, .017), (.05, .017), (.04, .021), (.022, .033), (0, .036)]
    return P.lathe([(a * s, b * k) for a, b in prof], 80, wob=lambda a, z, r: (r * (1 + .010 * np.cos(2 * a + seed) + .014 * np.cos(20 * a) * smoothstep(r / s, .10, .16) * smoothstep(-r / s, -.245, -.21)), z + .005 * k * np.cos(2 * a + 1 + seed) * smoothstep(z / k, .05, .13)), name="basin", sharp=50)

def shank(L, r0, r1, twist=0., seed=0, y0=0., z=.04):
    """Forged handle along -Y with a hanging loop at the far end; part of it can be twisted square bar."""
    y = np.linspace(0, L, n_(int(60 * L), 14)); c = np.column_stack([.004 * vnoise(np.column_stack([y * 2, y * 0, y * 0]), 1, seed), -(y0 + y), z + .006 * vnoise(np.column_stack([y * 2, y * 0 + 4, y * 0]), 1, seed)]); rr = np.interp(y, (0, L), (r0, r1))
    sq = lambda a, s, r: r * (1 + .22 * (np.maximum(np.abs(np.cos(a + s * twist)), np.abs(np.sin(a + s * twist))) ** -.9 - 1.18) * smoothstep(s, .12 * L, .2 * L) * smoothstep(-s, -.62 * L, -.55 * L)) if twist else r
    lp = P.tube([(math.sin(t) * r1 * 2.6 * .9, -(y0 + L) - r1 * 2.6 * (1 - math.cos(t)), z) for t in np.linspace(0, 2 * pi, n_(28, 10), endpoint=False)], r1 * .62, 10, True); return [P.tube(c, rr, 16, prof=sq), lp, P.move(P.lathe([(r1 * 1.0, -.02), (r1 * 1.35, -.012), (r1 * 1.45, 0), (r1 * 1.35, .012), (r1 * 1.0, .02)], 16), .0, -(y0 + L - .05), z, rx=pi / 2)]

def shovel(W, B, L, k=1., seed=0):
    """Ash shovel: beaten blade with turned-up sides and a socketed handle. Blade towards +Y, handle towards -Y."""
    nu, nv = n_(26, 10), n_(26, 8); u, v = np.meshgrid(np.linspace(-1, 1, nu + 1), np.linspace(0, 1, nv + 1)); wd = W / 2 * (.80 + .20 * v ** .8) * (1 - .30 * smoothstep(-v, -.14, 0.)); z = .010 * k + .075 * k * np.abs(u) ** 7 * (1 - .55 * v) + .06 * k * np.exp(-v / .06) + .010 * k * (1 - np.abs(u)) * np.sin(v * 3) + .005 * k * vnoise(np.stack([u * 3, v * 3, 0 * u + seed], -1), 1, seed, 2); y = -.03 * k + B * v - .02 * k * u ** 2 * v; X = np.stack([u * wd, y, z], -1); t = .012 * k; Z = X[::-1] + [0, 0, t]; full = np.concatenate([X, Z]); o = P.surf(full, np.stack(np.meshgrid(np.linspace(0, W, nu + 1), np.linspace(0, 2 * B, len(full) + 1)), -1), False, True, sharp=50); bm = P.bmesh.new(); bm.from_mesh(o.data); P.bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0); P.bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); P.smooth(o, 50)
    sock = P.tube([(0, .10 * k, .034 * k), (0, .03 * k, .050 * k), (0, -.10 * k, .055 * k), (0, -.20 * k, .05 * k)], np.array([.010, .026, .034, .036]) * k, 16); return P.join([o, sock] + shank(L - .10 * k, .026 * k, .021 * k, 0, seed, .10 * k, .05 * k), "shovel")

def fork(L, seed):
    """Flesh hook of three teeth (1 Samuel 2:13), twisted shank."""
    p = shank(L, .024, .019, 26., seed, 0., .045); p.append(P.move(P.lathe([(.018, -.05), (.030, -.035), (.034, 0), (.030, .035), (.018, .05)], 18), 0, 0, .045, rx=pi / 2))
    for k in (-1, 0, 1): p.append(P.tube(P.spline([(0, .0, .045), (k * .055, .05, .046), (k * .098, .13, .048), (k * .102, .22, .058), (k * .098, .285, .105), (k * .094, .30, .148)], 26), np.interp(np.linspace(0, 1, 27), (0, .6, 1), (.018, .014, .003)), 12))
    return P.join(p, "fork")

def fire_pan(seed):
    """Fire pan: shallow rectangular tray with a flared wall and a flat-forged handle, like the bronze shovels dug up at Dan and Bethsaida."""
    w, d = .40, .44; prof = [(-.20, .004), (-.03, .004), (-.012, .008), (.0, .024), (.012, .090), (.018, .098), (.011, .100), (.002, .094), (-.010, .034), (-.024, .017), (-.20, .014)]; tray = P.mould(w, d, prof, 14, .003, seed, closed=False); sq = P.box(w * .55, d * .55, .012, .002, 1, 3, (0, 0, .009), .001); return P.join([tray, sq] + [P.move(x, y=-d / 2 - .0) for x in shank(.78, .025, .020, 0, seed, -.02, .062)] + [P.move(P.lathe([(0, .012), (.022, .010), (.026, .004), (.027, 0)], 12), x, -d / 2 - .012, .06, rx=pi / 2) for x in (-.05, .05)], "firepan")

def tab_vessels():
    C = "tab.altarVessels"; at = lambda L: [(5.2 + x, -28 - z, 0, r) for x, z, r in L]; use = lambda p, n, R, G, B: (np.clip(R + .25, 0, 1), np.clip(G + .25 * smoothstep(p[:, 2], .15, -.02), 0, 1), B * .55)
    def go(part, o, where, e=None): (None if WEB() else P.weather([o], extra=e or use, seed=len(OUT))); add(C, part, "bronze", o, at(where))
    sooty = lambda p, n, R, G, B: (R * .8, np.clip(G + .75 * smoothstep(-p[:, 2], -.36, -.05) * (.75 + .5 * vnoise(p, 5, 3, 3)), 0, 1), B * .3)
    if WEB(): go("pot", cauldron(.34, .5, 1), [(0, 0, .3), (.8, .3, 1.7), (.2, .9, 2.4)])
    else: go("pot", cauldron(.34, .5, 1), [(0, 0, .3)], sooty); go("pot", cauldron(.33, .495, 5), [(.8, .3, 1.7)], sooty); go("pot", cauldron(.345, .505, 9), [(.2, .9, 2.4)], sooty)
    b = basin(.26, .14, 2); go("basin", b, [(1.4, -.4, 0), (1.5, .3, 1.2), (1.2, 1.0, 2.2)]); go("shovel", shovel(.32, .36, 1.44, 1., 3), [(-.6, -.4, .3), (-.9, .2, .1)]); go("hook", fork(1.27, 4), [(.6, -1.2, 1.2), (.9, -1.5, 1.1)]); go("firePan", fire_pan(5), [(1.9, .9, -.6), (2.2, .2, -.2)])
    x, y, _, _ = at([(0, 0, 0)])[0]; a = ash_bed(.52, .20, .05, 3); v = P.verts(a); v[:, :2] *= (.27 / np.maximum(.27, np.hypot(v[:, 0], v[:, 1])))[:, None]; P.set_verts(a, v); add(C, "ash", "ash", a, [(x, y, .02, 0)])
    import build_furniture as BF; x, y, _, r = at([(1.9, .9, -.6)])[0]; add(C, "coals", "ember", BF.coals(34 if not WEB() else 12, .16, .035, .07, 6, .4), [(x, y, .016, r)])


# --------------------------------------------------------------------------------------------------- laver
def laver():
    C = "tab.laver"; c = (-1.5, -10., 0, 0); oval = lambda s: (lambda a, z, r: (r * (1 + .004 * np.cos(2 * a + s) + .003 * vnoise(np.stack([np.cos(a) * 1.5, np.sin(a) * 1.5, z], -1), 1.6, s, 2)), z))
    A = lambda *a: P.arc(*a)
    foot = [(0, 0), (.99, 0), (1.012, .008), (1.02, .024), (1.02, .085), (1.008, .105), (.985, .112), (.965, .120)] + [(.93 - .30 * t ** .8, .13 + .165 * t ** 1.5) for t in np.linspace(0, 1, 10)] + [(.60, .305), (.585, .315), (.585, .335), (.56, .347)] + [(.27 + .28 * (1 - t) ** 2.2, .36 + .30 * t) for t in np.linspace(0, 1, 12)] + [(.265, .70), (.30, .715), (.325, .745), (.328, .775), (.318, .80), (.292, .822), (.262, .835), (.248, .87), (.238, .96), (.238, 1.06), (.252, 1.12), (.285, 1.135), (.29, 1.155), (.262, 1.175), (.265, 1.21), (.30, 1.29), (.36, 1.365), (.425, 1.42), (.44, 1.45), (0, 1.45)]
    base = P.lathe(foot, 128, wob=oval(1), name="laver_base", sharp=32)
    out = [(0, 1.45), (.40, 1.45), (.52, 1.462), (.70, 1.535), (.87, 1.655), (1.00, 1.80), (1.095, 1.96), (1.152, 2.12), (1.180, 2.24), (1.188, 2.262), (1.206, 2.272), (1.206, 2.296), (1.194, 2.306), (1.200, 2.322), (1.232, 2.335), (1.254, 2.348), (1.26, 2.362), (1.252, 2.376), (1.232, 2.38), (1.200, 2.374), (1.176, 2.352), (1.164, 2.30), (1.140, 2.16), (1.075, 1.95), (.975, 1.795), (.84, 1.66), (.67, 1.55), (.47, 1.49), (0, 1.478)]
    bowl = [P.lathe(out, 144, wob=oval(3), name="laver_basin", sharp=32), P.wire(np.column_stack([1.187 * np.cos(np.arange(240) * pi / 120), 1.187 * np.sin(np.arange(240) * pi / 120), np.full(240, 2.225)]), .012, .042)]
    for k in range(4):  # drop handles on cast plates
        a = k * pi / 2 + pi / 4; R = Matrix.Rotation(a, 3, "Z"); q = R @ Vector((1.135, 0, 2.03)); bowl.append(P.move(P.lathe([(0, .022), (.045, .020), (.058, .012), (.075, .010), (.082, 0)], 28), *q, ry=pi / 2 + .32, rz=a)); q = R @ Vector((1.165, 0, 2.03)); bowl.append(P.move(P.ring(.022, .011, "y", 20, 8), *q, rz=a)); q = R @ Vector((1.178, 0, 1.935)); bowl.append(P.move(P.ring(.095, .0145, "x", 40, 12, 0, k), *q, ry=-.12, rz=a))
    bowl = P.join(bowl, "laver_basin")
    def pol(p, n, R, G, B):  # mirror bronze, kept bright by hands and water; dull only at the ground and in the grooves
        z = p[:, 2]; q = vnoise(p, 1.3, 4, 3); lime = smoothstep(z, 2.17, 2.215) * smoothstep(-z, -2.27, -2.21) * (n[:, 0] * (p[:, 0] + 1.5 * 0) + n[:, 1] * p[:, 1] < 0); s = np.clip(.90 + .25 * q - .35 * smoothstep(-z, -.25, 0) - 1.1 * G, 0, 1); return np.maximum(R, s), G * .7 + .35 * smoothstep(-z, -.10, 0) + .25 * lime, B * .30 * (G > .2) + .18 * smoothstep(-z, -.14, 0) * smoothstep(q, -.1, .4)
    if not WEB(): P.weather([base, bowl], extra=pol, seed=5)
    add(C, "base", "bronze", base, [c]); add(C, "basin", "bronze", bowl, [c]); w = P.lathe([(1.154, 2.206), (1.14, 2.2045), (1.0, 2.204), (0, 2.204)], 96, sharp=False, name="water"); w.data.flip_normals() if w.data.polygons[-1].normal.z < 0 else None; add(C, "water", "water", w, [c])


# ------------------------------------------------------------------------------------------- temple: the altar
def tmp_altar():
    C = "tmp.altar"; cy = -62.; parts = []; rv, rn = [], []; sd = 100
    def face(E, z0, z1, nx, nz, z_riv, r=.05):
        """One storey of cast plates: nx by nz panels a side, each with a raised edge, riveted straps on the joints."""
        nonlocal sd
        parts.append(P.box(2 * E - .10, 2 * E - .10, z1 - z0 - .01, .01, 1, 0, (0, 0, (z0 + z1) / 2)))
        for k in range(4):
            a = k * pi / 2; c, s = math.cos(a), math.sin(a); xs = np.linspace(-E, E, nx + 1); zs = np.linspace(z0, z1, nz + 1)
            for i in range(nx):
                for j in range(nz): o = sheet(xs[1] - xs[0] - .02, zs[1] - zs[0] - .02, .05, sd, .022, 12); sd += 1; parts.append(P.move(P.move(o, (xs[i] + xs[i + 1]) / 2, -(E - .040), (zs[j] + zs[j + 1]) / 2), rz=a))
            for i, x in enumerate(xs): w = .26; xx = np.clip(x, -E + w / 2, E - w / 2); parts.append(P.move(P.box(w, .035, z1 - z0, .010, 2, 16, (xx, -(E - .017), (z0 + z1) / 2), .006, sd + i), rz=a)); q = [(xx + u, z) for u in (-.075, .075) for z in np.arange(z0 + .18, z1 - .1, z_riv)]; rv.extend((x * c + E * s, x * s - E * c, z) for x, z in q); rn.extend([(s, -c, 0)] * len(q))
            for j in range(1, nz): z = zs[j]; parts.append(P.move(P.box(2 * E - .28, .028, .20, .009, 2, 40, (0, -(E - .020), z), .006, sd + j), rz=a)); q = [(x, z + u) for u in (-.055, .055) for x in np.arange(-E + .3, E - .28, z_riv)]; rv.extend((x * c + (E - .004) * s, x * s - (E - .004) * c, z) for x, z in q); rn.extend([(s, -c, 0)] * len(q))
    rs = .34 if not WEB() else 1.7; face(9.2, 1.0, 5.0, 6, 2, rs); face(8.0, 5.3, 9.6, 6, 2, rs)
    cav = lambda z, h, o: [(-.6, z), (0, z)] + [(o * (1 - math.cos(t)), z + h * .7 * math.sin(t)) for t in np.linspace(.1, pi / 2 - .08, n_(8, 4))] + [(o, z + h * .75), (o, z + h * .97), (o - .03, z + h), (-.6, z + h)]
    parts.append(P.mould(20, 20, [(-3, 0), (0, 0), (0, .74), (-.012, .76), (-.05, .775), (-.05, .80), (-.02, .83), (-.02, .97), (-.05, 1.0), (-3, 1.0)], 60, .014, 1)); parts.append(P.mould(19 - .6, 19 - .6, cav(4.72, .58, .30), 60, .010, 2)); parts.append(P.mould(16.8 - .8, 16.8 - .8, cav(9.30, .70, .40), 60, .010, 3)); parts.append(P.mould(14.7, 14.7, [(0, 9.8), (.06, 9.8), (.06, 10.06), (.03, 10.09), (-.16, 10.09), (-.19, 10.06), (-.19, 9.8)], 40, .008, 4)); parts.append(P.box(16.2, 16.2, .1, .01, 1, 0, (0, 0, 9.945)))
    parts.append(rivets(rv, rn, .048, .024, 5)); body = P.join(parts, "tmp_altar_body"); hn = P.join([P.move(horn(1.05, 1.68, .18, 9.96, 8.05, 20 + k), rz=k * pi / 2) for k in range(4)], "tmp_altar_horns")
    fire_bed(C, (0, cy), 10.02, 5.2, 16, 9.0, .30, 61, "tmp")
    def soot(p, n, R, G, B):
        z = p[:, 2]; q = vnoise(p, .5, 3, 4); a = np.where(np.abs(p[:, 0]) > np.abs(p[:, 1]), p[:, 1], p[:, 0]); st = smoothstep(vnoise(np.column_stack([a * 2.2, z * .12, 0 * z]), 1., 9, 3), .1, .5); s = np.clip(smoothstep(z, 9.4, 10.1) * (.35 + .6 * q) + st * smoothstep(z, 5.6, 9.8) * .55 + st * smoothstep(z, 1., 5.) * (z < 5.2) * .25, 0, 1); splash = smoothstep(-z, -1.1, -.1) * (.3 + .5 * q); return R * (1 - .7 * s), np.clip(np.maximum(G, s) + splash * .5, 0, 1), B * (1 - s) * .8
    if not WEB(): P.weather([body, hn], rays=10, reach=1.1, extra=soot, seed=8)
    add(C, "body", "bronze", body, [(0, cy, 0, 0)]); add(C, "horn", "bronze", hn, [(0, cy, 0, 0)])

def tmp_vessels():
    C = "tmp.vessels"; at = lambda x, z, r: (18 + x, -58 - z, 0, r); bright = lambda p, n, R, G, B: (np.clip(R + .62 + .3 * vnoise(p, .9, 2, 2) - G, 0, 1), G * .8, B * .35); rg = np.random.default_rng(8)
    def go(part, o, where): (None if WEB() else P.weather([o], extra=bright, seed=len(OUT), reach=.6)); add(C, part, "bronze", o, where)
    pots = [at((i % 5) * 2.1 + rg.normal(0, .03), (i // 5) * 2.2 + rg.normal(0, .03), rg.uniform(0, 6)) for i in range(10)]; go("pot", cauldron(.85, 1.3, 3), pots[::1 if WEB() else 2]); WEB() or go("pot", cauldron(.85, 1.3, 8), pots[1::2]); go("basin", basin(.5, .25, 6), [at((i % 6) * 1.5 + rg.normal(0, .03), 4.4 + (i // 6) * 1.3 + rg.normal(0, .03), rg.uniform(0, 6)) for i in range(12)]); go("shovel", shovel(.6, .72, 2.70, 1.75, 7), [at(i * 1.1, 8, .1 + rg.normal(0, .02)) for i in range(8)])


# -------------------------------------------------------------------------------------------------- output
PIECES = {"altar": tab_altar, "vessels": tab_vessels, "laver": laver, "tmp_altar": tmp_altar, "tmp_vessels": tmp_vessels}
REPLACES = [("tab.altar", p) for p in ("body", "hearth", "horn", "ledge", "grating", "ring", "pole", "wood", "flame")] + [("tab.altarVessels", p) for p in ("pot", "basin", "shovel", "hook", "firePan")] + [("tab.laver", p) for p in ("base", "basin", "water")] + [("tmp.altar", p) for p in ("body", "hearth", "horn", "wood", "flame")] + [("tmp.vessels", p) for p in ("pot", "basin", "shovel")]
def build(names):
    OUT.clear(); q = P.Q
    for n in names: P.Q = q if q > .7 else {"altar": .25, "tmp_altar": .14}.get(n, .28); PIECES[n]()
    P.Q = q; return list(OUT)
uniq = lambda objs: {o.data.name: o for o in objs if o.type == "MESH"}.values()

VIEWS = {"altar": [((5.4, 4.6, 34.5), (0, 1.75, 27), 42), ((2.9, 4.15, 30.6), (1.3, 2.95, 28.2), 45), ((4.6, 1.75, 29.9), (2.6, 1.35, 28.6), 50)], "vessels": [((8.6, 2.6, 31.8), (6.3, .15, 28.1), 45), ((6.3, 1.2, 29.9), (5.5, .25, 28.4), 45), ((8.2, .9, 30.6), (7.0, .1, 28.7), 55)],
         "laver": [((.9, 3.1, 14.4), (-1.5, 1.2, 10), 45), ((-.4, 3.0, 11.9), (-1.4, 2.25, 10.2), 45), ((.1, .9, 12.2), (-1.3, .7, 10.2), 45)], "tmp_altar": [((17, 9, 92), (0, 5, 62), 40), ((9.5, 14.2, 73.5), (3, 10.3, 64), 45), ((13, 4, 76), (7.5, 4.2, 71), 40)], "tmp_vessels": [((27.5, 4.2, 69), (21.5, .3, 61.5), 45), ((19.6, 2.0, 62.3), (19, .5, 59.6), 45), ((22, 1.4, 66.6), (20.5, .1, 63.4), 45)]}
def shot(names, spp=32):
    """names: views such as altar0 altar1 laver0; everything they need is built once."""
    import materials as M
    want = names; s = core.reset(); P.Q = 1.; names = [n[:-1] for n in names]; objs = build(dict.fromkeys(names))
    for o in objs:
        for sl in o.material_slots:
            if sl.material and sl.material.get("shared"): sl.material = M.get(sl.material.name.split(".")[0])
    print(names, sum(P.tris(o) for o in uniq(objs)), "unique triangles"); w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]; t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = bpy.data.images.load(str(core.TEX / "goegap" / "goegap.hdr")); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value[2] = math.radians(-20); c = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(c.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0]); nt.links.new(t.outputs[0], bg.inputs[0]); s.view_settings.exposure = -.2
    fl = P.box(400, 400, .1, at=(0, 0, -.052)); fl.data.materials.append(M.get("sand"))
    for n in list(want): p, tg, lens = VIEWS[n[:-1]][int(n[-1])]; core.camera(p, tg, lens); core.render(core.SHOTS / f"bronze_{n[:-1]}_{n[-1]}.png", 800, 540, spp)

def make():
    for web in (False, True):
        core.reset(); P.Q = .4 if web else 1.; objs = build(PIECES)
        if web: P.web_glb(core.ROOT.parent / "public/assets/bronzework.glb", objs)
        else:
            for o in list(bpy.context.scene.collection.objects): bpy.context.scene.collection.objects.unlink(o)
            core.save_asset("bronzework", objs, REPLACES, "The fire on the great altar is deliberately smaller than the marker logs: a pile about 9.5 by 9 cubits in the middle of the hearth. Extra parts beyond the model: embers, and ash and coals in the vessels. The flames are Volume objects that read studio/work/fire/*.vdb."); print("bronzework", len(objs), "objects", sum(P.tris(o) for o in uniq(objs)), "unique triangles")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "shot": shot(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "fire":
        for k in sys.argv[2:] or FIRES:
            with core.cpu_lock("fire"): burn(k)
    else: make()
