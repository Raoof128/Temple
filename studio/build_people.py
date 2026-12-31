"""Build the people of the game.  python build_people.py <id> [stage ...]

  python build_people.py mirror            sim (cached), build, save asset, web copy
  python build_people.py mirror quick      pose and fit preview without the render lock
  python build_people.py mirror shot       test renders: full figure and close-up for each pose
"""
import json, math, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector
import core, people_lib as P, figure_lib as F
from people_lib import U, unit, smoothstep, g3

OUT = P.HERE / "shots"; OUT.mkdir(exist_ok=True); (P.HERE / "tmp").mkdir(exist_ok=True); PACK = P.HERE / "maps"; PACK.mkdir(exist_ok=True); SIM = P.HERE / "sim"; SIM.mkdir(exist_ok=True)
POSES = ("idle", "talk", "react")
ALL = json.loads((core.ROOT.parent / "src/game/cast.json").read_text()); STN = json.loads((core.ROOT / "stations.json").read_text())

# ================================================================ things in their hands
def loft(rings, close=(True, True)):
    """rings: list of (n, 3) loops; returns a closed skin of quads."""
    n = len(rings[0]); V = list(rings); 
    if close[0]: V = [np.broadcast_to(V[0].mean(0), (n, 3)) + (V[0] - V[0].mean(0)) * 1e-3] + V
    if close[1]: V = V + [np.broadcast_to(V[-1].mean(0), (n, 3)) + (V[-1] - V[-1].mean(0)) * 1e-3]
    k = np.arange((len(V) - 1) * n).reshape(-1, n); return np.concatenate(V), np.stack([k, np.roll(k, -1, 1), np.roll(k, -1, 1) + n, k + n], -1).reshape(-1, 4)

def rrect(a, b, r, z, n=12):
    """Rounded rectangle loop."""
    c = [(a - r, b - r, 0), (-a + r, b - r, 90), (-a + r, -b + r, 180), (a - r, -b + r, 270)]; return np.array([(x + r * math.cos(math.radians(d + t)), y + r * math.sin(math.radians(d + t)), z) for x, y, d in c for t in np.linspace(0, 90, n)])

def frame(c, x, z):
    """Matrix-like placing: local x and z axes in the world, y completes them."""
    z = unit(np.asarray(z, float)); x = np.asarray(x, float); x = unit(x - z * (x @ z)); R = np.stack([x, np.cross(z, x), z], 1); return lambda v: v @ R.T + c

def turned(profile, n=64):
    """Body of revolution from (radius, height) pairs."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); return loft([np.stack([r * np.cos(a), r * np.sin(a), np.full(n, z)], 1) for r, z in profile])

def dent(v, f, amp, size, seed):
    """Hand-worked unevenness."""
    from mathutils import noise
    n = F.vnormals(v, f); return v + n * np.array([noise.noise(Vector(q / size) + Vector((seed, 0, 0))) for q in v])[:, None] * amp

def socket_block(a=.140, b=.118, t=.056):
    """A talent of silver cast as a low block with a slot for the tenon of a board."""
    R = [(a - .004, b - .004, .010, 0), (a, b, .012, .004), (a, b, .012, t * .5), (a, b, .012, t - .005), (a - .004, b - .004, .010, t), (.062, .036, .006, t), (.058, .032, .005, t - .004), (.056, .030, .004, .014)]; v, f = loft([rrect(*r) for r in R]); v, f, _ = F.subdivide(v, f, None, 2); return dent(v, f, .0011, .022, 3) - [0, 0, t / 2], f

def sherd(seed, r=.055, bend=.13):
    """Broken piece of a storage jar: ragged outline, curved, worn edges. uv covers the outside once."""
    g = np.random.default_rng(seed); m = 96; a = np.linspace(0, 2 * np.pi, m, endpoint=False); k = g.integers(5, 8); c = np.sort((np.arange(k) + g.uniform(-.28, .28, k)) / k * 2 * np.pi); q = np.stack([np.cos(c), np.sin(c)], 1) * r * g.uniform(.78, 1.18, k)[:, None] * [1.18, .88]; q = np.r_[q, q[:1]]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; o = np.stack([np.interp(np.linspace(0, L[-1], m, endpoint=False), L, q[:, i]) for i in (0, 1)], 1); o += P.blur(g.normal(0, 1, (m, 1)), (1.2, 0)) * unit(o) * .0022
    z = lambda p: -(p ** 2).sum(-1) / (2 * bend); ring = lambda s, h, d=0.: np.c_[o * s - unit(o) * d, z(o * s) + h]; v, f = loft([ring(s, -.0035) for s in (.3, .7, .97)] + [ring(1, -.0024), ring(1, .0024)] + [ring(s, .0035) for s in (.98, .7, .3)]); v = dent(v, f, .0009, .012, seed); return v, f, (v[f.ravel()][:, :2] / (2.6 * r) + .5)

def ink(path, seed, size=640):
    """Lines of ink letters and tally strokes in the old script on worn clay."""
    from PIL import Image, ImageDraw
    g = np.random.default_rng(seed); im = Image.new("L", (size, size), 0); d = ImageDraw.Draw(im); y = size * .30
    for i in range(4):
        word = ("ווים", "כסף", "אדנים", "יתדת")[(i + seed) % 4]; s = F.inscription(word, size * .062); x = size * .68 - s[..., 0].max(); w = max(3, size // 130)
        for a, b in s: d.line([tuple((a + [x, 0]) * [1, -1] + [0, y] + g.normal(0, .8, 2)), tuple((b + [x, 0]) * [1, -1] + [0, y] + g.normal(0, .8, 2))], fill=int(g.integers(170, 245)), width=w + int(g.integers(0, 2)))
        for k in range(int(g.integers(3, 9))): X = size * .47 - k * size * .022 - (k // 5) * size * .02; d.line([(X, y - size * .03), (X + g.normal(0, 3), y + size * .028)], fill=int(g.integers(150, 235)), width=w)
        y += size * .115
    a = P.blur(np.asarray(im, np.float32) / 255, .7); P.save_img(path, np.repeat(a[::-1, :, None], 3, 2)); return path

def ink_mat(name, path, clay=(.40, .20, .115)):
    import materials as M
    g = M.G(name); p = g.pos(); n = g.noise(p, 30., 5.); fine = g.noise(p, 260., 3.); c = g.mix(g.v("SCALE", g.xyz(*clay), scale=.75 + n * .5), (.50, .36, .24), g.step(fine, .6, .75) * .5); k = g.lum(g.img(path, g.node("UVMap"), data=False)) * g.step(n, .2, .5, .35, .95); c = g.mix(c, (.018, .015, .013), k); return g.done(g.bsdf(Base_Color=c, Roughness=.88, Specular_IOR_Level=.25, Normal=g.bump(fine * .0016 + n * .003)))

def metal_mat(name, col, rough=.30, grime=.5):
    """Hand-kept metal: hammer facets, dull film in the hollows, fingermarks."""
    import materials as M
    g = M.G(name); p = g.pos(); n = g.noise(p, 26., 5.); m = g.noise(p, 90., 3.); vo = g.node("TexVoronoi", {"Vector": p, "Scale": 34., "Smoothness": .6}, "Distance", feature="SMOOTH_F1"); film = g.step(n, .45, .72) * grime; return g.done(g.bsdf(Base_Color=g.mix(col, tuple(x * .35 for x in col), film), Metallic=1., Roughness=rough + film * .22 + (m - .5) * .16, Normal=g.bump(vo * .010 + m * .0010)))

def flask():
    """Small pottery oil juglet with a handle."""
    return turned([(.018, 0), (.030, .002), (.040, .018), (.046, .042), (.043, .068), (.030, .088), (.016, .098), (.0125, .108), (.0125, .124), (.018, .131), (.0195, .134), (.017, .136), (.010, .132), (.009, .115)])

def tongs(gap=.010, L=.19):
    """Two thin gold blades joined at a bend, tips nearly closed. Runs along +z."""
    t = np.linspace(-1, 1, 61); s = np.abs(t); y = np.sign(t) * (np.sin(s ** .6 * np.pi) * .010 + gap / 2 * s); z = L * s ** 1.02 - .0; y = np.where(s < .03, 0, y); c = np.stack([0 * t, y, z], 1); w = .0045 - .0018 * s; G = np.stack([c + np.array([1, 0, 0]) * (w * k)[:, None] for k in np.linspace(-1, 1, 5)], 1); v, f, _ = P.ribbon(G, .0016); return v, f

def trumpet(L=1.12):
    """Straight tube of beaten silver, flaring to a bell. Mouth at the origin, runs along +z."""
    z = np.r_[np.linspace(0, .02, 4), np.linspace(.03, L * .72, 40), np.linspace(L * .74, L, 40)]; r = np.where(z < L * .70, .0078 + .0042 * z / L, .0078 + .0042 * z / L + .044 * (np.clip(z / L - .70, 0, 1) / .30) ** 2.6); r[:3] = [.0125, .0135, .0105]; b = [(a, c) for a, c in zip(r, z)]; b = [(.0048, .006), (.0095, .0)] + b + [(r[-1] + .0022, L + .001), (r[-1] + .0010, L + .003)] + [(max(a - .0016, .006), c) for a, c in zip(r[::-1][:30], z[::-1][:30])]
    v, f = turned(b, 72); bands = [turned([(x - .0005, q - .006), (x + .0026, q - .004), (x + .0026, q + .004), (x - .0005, q + .006)], 72) for q, x in ((.16, .0088), (L * .5, .0105), (L * .74, .0125))]; V, Q = [v], [f]; n = len(v)
    for a, b_ in bands: V.append(a); Q.append(b_ + n); n += len(a)
    return np.concatenate(V), np.concatenate(Q)

def hammer(head=(.017, .055), L=.27):
    """Handle along +z, metal head across x at the top. Returns handle, head."""
    a = np.linspace(0, 2 * np.pi, 20, endpoint=False); H = P.tube(np.stack([.002 * np.sin(np.linspace(0, 3, 24)), 0 * np.linspace(0, 1, 24), np.linspace(-.10, L - .10, 24)], 1), np.interp(np.linspace(0, 1, 24), [0, .08, .4, .8, 1], [.0135, .0145, .0115, .0105, .0105]), 18, squash=.8); r, l = head
    X = [(-l, r * .92), (-l + .003, r), (-l * .55, r * .92), (-l * .25, r * 1.05), (l * .25, r * 1.05), (l * .6, r * .8), (l - .006, r * .45), (l, r * .28)]; h = loft([np.stack([np.full(20, x), np.cos(a) * q, np.sin(a) * (q if x < l * .3 else r * .9) + L - .118], 1) for x, q in X]); h = F.subdivide(*h, None, 1)[:2]; return H, h


def blur_ring(q):
    """Smooth radii laid out round a head (angle, height), closed in angle."""
    return P.blur(np.concatenate([q[-13:-1], q, q[1:13]]), (3, 1))[12:-12]


class Figure:
    """One person of the cast in three poses. Subclasses say who they are, how they stand, what they wear and hold."""
    id = ""; paint = hand_paint = foot_paint = ""; tone = (.45, .28, .18); rest = {}; look = {}; iris = (.10, .045, .018); eye_age = .5; seed = 1; sole = .009; hair_kw = {}; brow_kw = {}; sweat = dust = 0.0; collar = -.05; chest_skin = 0.0; thatch = 0.0; hairline = 0.0
    def __init__(self):
        for st in ("tabernacle", "temple"):
            for c in ALL[st]:
                if c["id"] == "ppl." + self.id: self.cast, self.struct = c, st
        s = next(x for x in STN[self.struct] if x["id"] == self.cast["station"]); a, e = np.array(self.cast["at"], float), np.array(s["position"], float); d = e - a; self.dist = math.hypot(d[0], d[2]) * core.CUBIT; self.eye_z = d[1] * core.CUBIT
        self.cam = np.array([0, -self.dist, self.eye_z]); self.yaw = math.atan2(d[0], d[2])  # turn that carries -Y to the camera
        self.p = P.Person({"warp": P.soften_chest, **self.spec}); self.rng = np.random.default_rng(self.seed); self.st = {}

    # ---- to be supplied
    def poses(self): raise NotImplementedError
    def dress(self, pose, cloth, body): return []
    def hairs(self, pose, h): return []

    # ---- posing helpers
    FIST, WRAP, SOFT, FLAT, OPEN, POINT, PINCH = [(72, 88, 45), (76, 92, 48), (80, 92, 48), (84, 90, 46)], [(48, 60, 32), (52, 64, 34), (56, 66, 36), (60, 66, 36)], [(20, 28, 14), (26, 34, 18), (32, 38, 20), (38, 40, 22)], [(6, 8, 4), (8, 10, 5), (10, 12, 6), (12, 14, 7)], [(-2, 10, 6), (6, 16, 9), (12, 22, 12), (16, 28, 15)], [(4, 8, 4), (60, 80, 40), (68, 84, 44), (72, 82, 42)], [(48, 42, 22), (44, 52, 28), (52, 60, 32), (58, 60, 34)]
    def stand(self, free="L", hip=3.0, open_=7, bend=15, lean=4, **more):
        """Weight on one leg, the other knee loose, hips dropped and the back answering."""
        k = 1 if free == "L" else -1; a, b = free, "R" if free == "L" else "L"
        d = {f"upperleg01.{a}": [("x", -bend * .6), ("z", open_ * k)], f"lowerleg01.{a}": [("x", bend)], f"foot.{a}": [("x", -bend * .35), ("z", (open_ + 1) * k)], f"upperleg01.{b}": [("x", 1), ("z", -open_ * k)], f"lowerleg01.{b}": [("x", 2)], f"foot.{b}": [("z", -(open_ - 1) * k), ("x", -2)], "root": [("y", hip * k)], "spine04": [("y", -hip * .85 * k)], "spine02": [("y", -hip * .85 * k), ("x", lean)], "spine01": [("x", lean * .8)], f"clavicle.{a}": [("y", 2 * k)]}
        for n, r in more.items(): d[n.replace("_", ".")] = d.get(n.replace("_", "."), []) + list(r)
        return d
    def set(self, stand, neck=5, turn=0, tilt=0, nod=0, root=(0, 0, 0)):
        self.p.pose({**stand, "neck01": [("x", neck)], "neck02": [("y", tilt * .55), ("z", turn * .5)], "head": [("x", nod), ("y", tilt * .45), ("z", turn * .5)]}, np.array([-.012, .015, -.004 + self.sole]) + root)
    def hand(self, side, wrist, along, palm, curl, pole=None, fore=0, thumb=(12, 16, 18), thumb_in=6, spread=2):
        k = 1 if side == "L" else -1; self.p.reach(side, wrist, pole or (.85 * k, .35, -.75), fore=fore); self.p.orient(f"wrist.{side}", along, palm); self.p.curl(side, curl, thumb=thumb, thumb_in=thumb_in, spread=spread)
    def chest(self, x, z):
        """Front of the body in the current pose."""
        p = self.p; b = p.deform(p.v0)[:P.NBODY]; q = b[p.W[:P.NBODY, [p.ix[n] for n in self.TORSO]].sum(1) > .5]; return q[np.hypot(q[:, 0] - x, q[:, 2] - z) < .04][:, 1].min()
    def grip(self, side, along=.088, out=.030):
        """Centre of the closed hand and its axes: fingers, palm normal, across to the thumb side."""
        p = self.p; w, k3 = p.joint(f"wrist.{side}"), p.joint(f"finger3-1.{side}"); a = unit(k3 - w); x = unit(p.joint(f"finger2-1.{side}") - p.joint(f"finger5-1.{side}")); n = unit(np.cross(a, x) * (1 if side == "L" else -1)); return w + a * along + n * out, a, n, unit(np.cross(n, a) * (1 if side == "L" else -1))
    def props(self, pose, h):
        """Things held or worn, as objects."""
        self.p.set_state(self.st[pose]); o = []
        for name, v, f, uv, mat in self.things(pose): o.append(F.obj(name, F.mesh(name, v * U, f, uv), self.m[mat] if mat in self.m else core.shared(mat)))
        return o
    def things(self, pose): return []

    # ---- clothing shared by all: a tunic cut the old way, tied at the waist, plus layers over it
    tunic = {}; belt_z = 1.0; ease = 1.07; settle = .15; stiff = 4e-5; belted = True; blouse = .03
    TORSO = ("spine01", "spine02", "spine03", "spine04", "spine05", "root")

    def cut(self):
        """The flat pattern. It is asked for again while a finished person is dressed, so it must neither write the poses anew (raised heads would sink again) nor leave the body in another pose."""
        was = self.p.state(); self.p.set_state(self.st["dress"]); top = self.p.joint("upperarm01.L")[2] + .062; self.p.set_state(was); kw = dict(cell=.0125, half=.335, hem=.40, height=top, bottom=.085, sleeve=.50, cuff=.135, neck=.074, drop=.045, depth=.17, trim=.13); kw.update(self.tunic); return P.tunic(**kw)

    def torso(self, state, share):
        p = self.p; was = p.state(); p.set_state(self.st[state]); b = p.deform(p.v0)[:P.NBODY]; p.set_state(was)  # only a measurement: leave the body as it stood, or whatever is put on next fits another pose
        return b[p.W[:P.NBODY, [p.ix[n] for n in self.TORSO]].sum(1) > share]

    def section(self, z, state="wrap"):
        """Outline of the torso at a height: hull points (n, 2) and centre."""
        from scipy.spatial import ConvexHull
        b = self.torso(state, .7); q = b[np.abs(b[:, 2] - z) < .02][:, :2]; h = q[ConvexHull(q).vertices]; return h, h.mean(0)

    def girth(self): h, _ = self.section(self.belt_z); return float(np.linalg.norm(h - np.roll(h, 1, 0), axis=1).sum()) * self.ease + .03

    def front(self, x, z, pose):
        """Depth (y) of the chest at a place, for things held against it."""
        q = self.torso(pose, .5); return q[np.hypot(q[:, 0] - x, q[:, 2] - z) < .035][:, 1].min()

    def layers(self): return []

    def skull_arc(self, state, back=.040, y=-.070, gap=.0085):
        """Line over the head from ear to ear: function of arc length (metres, 0 at the crown)."""
        p = self.p; p.set_state(self.st[state]); b = p.deform(p.v0)[:P.NBODY]; H = b[p.W[:P.NBODY, p.ix["head"]] > .9]; hj = p.joint("head"); cz = H[:, 2].max() - .095; an = np.radians(np.arange(-100, 101, 4.0)); y0 = hj[1] + y; rad = []
        for w in an: yy = y0 + back * (1 - np.cos(w)); q = H[np.abs(H[:, 1] - yy) < .016] - [hj[0], 0, cz]; d = np.angle(np.exp(1j * (np.arctan2(q[:, 0], q[:, 2]) - w))); rad.append(np.hypot(q[:, 0], q[:, 2])[np.abs(d) < .12].max() + gap)
        rad = np.convolve(np.pad(rad, 2, mode="edge"), np.ones(5) / 5, "valid"); A = np.stack([hj[0] + rad * np.sin(an), y0 + back * (1 - np.cos(an)), cz + rad * np.cos(an)], 1); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]; L -= L[len(an) // 2]; return lambda s: np.array([np.interp(s, L, A[:, d]) for d in range(3)]), H, hj

    def headcloth(self, name, s0, s1, depth, grip=.126, cell=.014, **kw):
        """A rectangle laid over the head and pinned along its brow edge; s runs from side to side, t from the brow down the back."""
        arc, H, hj = self.skull_arc("wrap"); crown = np.array([hj[0], hj[1] - .015, H[:, 2].max() + .012]); c = cell; n0 = int(round(-s0 / c)); s = np.arange(-n0, int(s1 / c) + 1) * c; t = np.arange(0, depth, c); S, T = np.meshgrid(s, t, indexing="ij"); flat = np.stack([S, T, 0 * S], -1).reshape(-1, 3); n = len(t); y = T - .075; r = np.hypot(S, y); a = np.radians(kw.pop("fall", 56)); hold = kw.pop("hold", 0.0)
        k = np.where(r < .10, r - r ** 3 * 8, (r - .10) * math.cos(a) + .092); z = np.where(r < .10, -r ** 2 * 2.2, -.022 - (r - .10) * math.sin(a)); q = np.maximum(r, 1e-6); X = np.stack([S / q * k, y / q * k, z], -1).reshape(-1, 3) + crown + [0, 0, .012]; X[:, 2] = np.maximum(X[:, 2], .25); i = np.arange(len(s) * n).reshape(len(s), n); f = i[:-1, :-1].ravel(); f = np.stack([f, f + n, f + n + 1, f + 1], 1)
        g = int(grip / c); pins = {int(i[n0 + m, 0]): ("head", arc(m * c)) for m in range(-g, g + 1)}
        if hold:  # a cord round the head grips the cloth: without it the longer front end pulls the whole cloth forward over the face
            cy, cz = (H[:, 1].max() + H[:, 1].min()) / 2, H[:, 2].max() - .095; M = H[np.abs(H[:, 0] - hj[0]) < .022]; w = np.arctan2(M[:, 1] - cy, M[:, 2] - cz); d = np.hypot(M[:, 1] - cy, M[:, 2] - cz); A = np.radians(np.arange(-60, 131, 5.0)); rr = np.convolve(np.pad([d[np.abs(w - k) < .13].max() if (np.abs(w - k) < .13).any() else np.nan for k in A], 2, mode="edge"), np.ones(5) / 5, "valid"); ok = np.isfinite(rr); A, rr = A[ok], rr[ok] + .0085; Q = np.stack([np.full(len(A), hj[0]), cy + rr * np.sin(A), cz + rr * np.cos(A)], 1); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; up = A < np.radians(80); L -= np.interp(arc(0)[1], Q[up, 1], L[up])
            for j in range(2, int(hold / c) + 1, 2): pins[int(i[n0, j])] = ("head", np.array([np.interp(j * c, L, Q[:, k]) for k in range(3)]))
        return dict(name=name, X=X, flat=flat, f=f, uv=flat[f].reshape(-1, 3)[:, :2], pins=pins, shape=(len(s), n), **{**dict(bend=3e-5, gap=.0065, mass=.8, noarms=True), **kw})

    def apron(self, name="apron", w0=.13, w1=.27, z1=.50, cell=.015, bend=1.2e-5):
        """Leather apron: narrow at the chest, wide at the hip, hung from a neck thong and tied at the waist."""
        p = self.p; p.set_state(self.st["wrap"]); z0 = p.joint("spine01")[2] + .02; nz = int((z0 - z1) / cell); m = int(w1 / cell); X, Fl, pins, belt = [], [], {}, []; c = self.section(self.belt_z)[1]; R = .30
        for j in range(nz + 1):
            z = z0 - j * cell; w = w0 + (w1 - w0) * float(smoothstep(z0 - .10, self.belt_z + .02, z)); w *= 1 - .25 * max(0, (z1 + .05 - z) / .05) ** 2
            for i in range(-m, m + 1):
                x = i / m * w; a = x / .20; X.append([c[0] + R * math.sin(a), c[1] - R * math.cos(a) * .92, z]); Fl.append([x, z, 0.]); k = len(X) - 1
                if j == 0 and abs(i) in (m, m - 1): h = x * .72; pins[k] = ("spine01", np.array([h, self.front(h, z, "wrap") - .017, z]))
                if abs(z - self.belt_z) < cell * .5: belt.append(k)
        X, Fl = np.array(X), np.array(Fl); n = 2 * m + 1; i = np.arange(len(X)).reshape(nz + 1, n)[:-1, :-1].ravel(); f = np.stack([i, i + n, i + n + 1, i + 1], 1)
        if hasattr(self, "worn"): w_ = self.worn; X[:, 0] = Fl[:, 0] + c[0]; X[:, 1] = w_[(np.abs(w_[:, 0] - c[0]) < .30) & (w_[:, 2] > z1 - .1)][:, 1].min() - .025  # starts flat in front of the tunic; begun round the hips, one side ended up under it
        band = np.full(len(X), -1.0); band[belt] = .014; return dict(name=name, X=X, flat=Fl, f=f, uv=Fl[f].reshape(-1, 3)[:, :2], pins=pins, bend=bend, gap=.010, mass=2.5, band=band, noarms=True, over=True)

    def belt_row(self, flat): return (np.abs(flat[:, 2] - self.belt_z) < .0065) & (np.abs(flat[:, 0]) < self.tunic.get("half", .335) + .02)

    def simulate(self):
        """Dress the person, tie the belt, lay the other cloths over, then move through the three poses."""
        p = self.p; X0, flat, f, uv, sets = self.cut(); s = self.st; keep = SIM / f"{self.id}_tunic.npy"; row = self.belt_row(flat); band = np.full(len(X0), -1.0); g = self.girth(); full = 2 * np.ptp(flat[row][:, 0]); print(f"belt {g:.2f} of {full:.2f} m", flush=True)
        if self.belted: band[row] = .008
        if keep.exists() and "tunic" not in sys.argv: R = np.load(keep)
        else:
            d = P.Drape(p, gap=.0045, mu=self.settle); d.add("tunic", X0, flat, f, bend=self.stiff); d.ready(); d.go(s["dress"], s["dress"], .6, grav=7); d.mu = .3; d.go(s["dress"], s["wrap"], 1.0)
            if self.belted: d.tie("tunic", row, s["wrap"], g, lift=self.blouse)
            d.go(s["wrap"], s["wrap"], .5); R = d.get("tunic"); np.save(keep, R); print("tunic on", flush=True)
        e = P.Drape(p, gap=.0045, mu=.45); e.add("tunic", R, flat, f, bend=self.stiff, band=band); self.worn = R; every = self.layers(); L = [l for l in every if not l.get("over")]
        for l in L: e.add(l["name"], l["X"], l["flat"], l["f"], **{k: v for k, v in l.items() if k in ("bend", "gap", "mass", "noarms", "band", "stretch", "shear")})
        e.ready(); clock = {"n": 0}; step = e.step
        if self.belted: m = np.zeros(e.n, bool); m[:len(row)] = row; q = m[e.i[:, 0]] & m[e.i[:, 1]] & (np.abs(e.u[e.i[:, 0], 2] - e.u[e.i[:, 1], 2]) < .004); e.r[q] *= min(1, g / full)
        path = [R.copy()]
        def tick(*x, **kw): clock["n"] += 1; step(*x, **kw); path.append(e.get("tunic"))
        e.step = tick; p.set_state(s["wrap"])
        def follow(x0, i, loc):
            def at_(): w = min(1, clock["n"] / 24); return x0 * (1 - w) + (p.h[i] + p.R[i] @ loc) * w
            return at_
        for l in L:
            a, _ = e.span[l["name"]]
            for k, (bone, to) in l["pins"].items(): i = p.ix[bone]; e.w[a + k] = 0; e.pin[a + k] = follow(l["X"][k], i, p.R[i].T @ (np.asarray(to) - p.h[i]))
        if every: e.go(s["wrap"], s["wrap"], 1.1, damp=2.0)
        out, last = {}, "wrap"
        for q in POSES:
            e.go(s[last], s[q], .8); e.go(s[q], s[q], .7, damp=2.0); last = q
            for n in e.span: out[f"{n}_{q}"] = e.get(n)
        def shell(X1, fo, o_):
            """A smooth skin round the outermost folds of a garment, front and sides: leather bridges a narrow fold, and would be caught inside one."""
            Q = X1[np.unique(fo)]; an = np.arctan2(Q[:, 0] - o_[0], o_[1] - Q[:, 1]); ra = np.hypot(Q[:, 0] - o_[0], Q[:, 1] - o_[1]); A = np.linspace(-2.2, 2.2, 67); Z = np.arange(Q[:, 2].min() - .02, Q[:, 2].max(), .014); H = np.full((len(Z), len(A)), np.nan)
            for j, z in enumerate(Z):
                m = np.abs(Q[:, 2] - z) < .024
                for i, g in enumerate(A): n = m & (np.abs(an - g) < .10); H[j, i] = ra[n].max() if n.any() else np.nan
            for j in range(len(Z)): ok = np.isfinite(H[j]); H[j] = np.interp(A, A[ok], H[j][ok]) if ok.any() else np.nan
            ok = np.isfinite(H[:, 0]); Z, H = Z[ok], H[ok]
            for ax_, w in ((0, 5), (1, 9)): k = np.hanning(w + 2)[1:-1]; H = np.apply_along_axis(lambda v: np.convolve(np.pad(v, w // 2, mode="edge"), k / k.sum(), "valid"), ax_, H)
            V = np.stack([o_[0] + H * np.sin(A), o_[1] - H * np.cos(A), np.repeat(Z[:, None], len(A), 1)], -1).reshape(-1, 3); i = np.arange(len(V)).reshape(H.shape)[:-1, :-1].ravel(); n = len(A); return V, np.stack([i, i + 1, i + n + 1, i + n], 1)
        for l in every:  # aprons go over the finished tunic: simulated together, their corners were drawn in through it
            if not l.get("over"): continue
            c = flat[f].mean(1); body_ = (l["over"] == "head") | ~((np.abs(c[:, 0]) > .25) & (c[:, 2] > 1.06)); fo = f[body_]; ax = p.joint("spine02")[:2]; m = R[fo].mean(1); up = np.cross(R[fo[:, 2]] - R[fo[:, 0]], R[fo[:, 3]] - R[fo[:, 1]])[:, :2]; fo = fo if (up * (m[:, :2] - ax)).sum() > 0 else fo[:, ::-1]
            for q in POSES:  # hung fresh in every pose, flat in front of the chest, and left to settle: arms that swing past would carry it off
                X1 = out[f"tunic_{q}"]; p.set_state(s[q]); a = P.Drape(p, gap=.012, mu=.5); X = np.array(l["X"], float); c1 = p.joint("spine03"); t1 = X1[fo].mean(1); 
                if l["over"] == "head": p.set_state(s["wrap"]); b = p.ix["head"]; h0, R0 = p.h[b].copy(), p.R[b].copy(); p.set_state(s[q]); X = (X - h0) @ R0 @ p.R[b].T + p.h[b]
                else: X[:, 0] = l["flat"][:, 0] + c1[0]; X[:, 1] = t1[(np.abs(t1[:, 0] - c1[0]) < .22) & (t1[:, 2] > l["X"][:, 2].min() - .1)][:, 1].min() - .025
                a.add(l["name"], X, l["flat"], l["f"], **{k: v for k, v in l.items() if k in ("bend", "gap", "mass", "noarms", "stretch", "shear")}); a.ready(); S1, fs = (X1, fo) if l["over"] == "head" else shell(X1, fo, p.joint("spine02")[:2]); a.wear_over(fs, [S1]); n_ = a.over[2]
                def hang(x0, to):
                    near = (np.hypot(S1[:, 0] - to[0], S1[:, 2] - to[2]) < .025) & (np.abs(S1[:, 1] - to[1]) < .09); to = to - [0, max(0, to[1] - (S1[near, 1].min() - .008)) if near.any() else 0, 0]; return lambda: x0 * (1 - min(1, (n_[0] + 1) / 24)) + to * min(1, (n_[0] + 1) / 24)
                for k, (bone, to) in l["pins"].items(): p.set_state(s["wrap"]); b = p.ix[bone]; loc = p.R[b].T @ (np.asarray(to) - p.h[b]); p.set_state(s[q]); a.w[k] = 0; a.pin[k] = hang(X[k].copy(), p.h[b] + p.R[b] @ loc)
                if l.get("band") is not None:  # tied at the waist: the row under the string lies evenly round the tunic, whatever folds there are
                    p.set_state(s[q]); m = X1[:len(row)][row]; z = float(np.median(m[:, 2])); o_ = (m[:, :2].max(0) + m[:, :2].min(0)) / 2; an = np.arctan2(m[:, 0] - o_[0], o_[1] - m[:, 1]); ra = np.hypot(*(m[:, :2] - o_).T); G = np.linspace(-1.9, 1.9, 77); ro = np.array([ra[np.abs(an - g_) < .16].max() if (np.abs(an - g_) < .16).any() else np.median(ra) for g_ in G]); ro = np.convolve(np.pad(ro, 6, mode="edge"), np.ones(13) / 13, "valid") + .012; arc_ = np.r_[0, np.cumsum((ro[1:] + ro[:-1]) / 2 * np.diff(G))]; arc_ -= arc_[38]
                    for k in np.flatnonzero(np.asarray(l["band"]) >= 0)[::2]: g_ = np.interp(l["flat"][k, 0], arc_, G); rr = np.interp(g_, G, ro); a.w[k] = 0; a.pin[int(k)] = hang(X[k].copy(), np.array([o_[0] + rr * math.sin(g_), o_[1] - rr * math.cos(g_), z]))
                a.go(s[q], s[q], 1.8, damp=2.0); out[f"{l['name']}_{q}"] = a.get(l["name"])
        return out

    # ---- cloth cache
    chin = {}  # degrees by which a head is raised after the cloth simulation, by pose
    def cloth(self, force=False):
        """Cloth of every pose. The simulation always uses the poses as written; heads are raised afterwards, once, and what lies on them goes along."""
        if force or not hasattr(self, "draped"):
            self.poses(); c = self.simulated(force); chin = dict(self.chin)
            for k in POSES:  # nobody peers up from under the brows: the head comes up until the eyes look a little down, which hides the white below them
                if k not in chin and k not in getattr(self, "gaze", {}): self.p.set_state(self.st[k]); a = math.degrees(self.p.lift(self.cam) + .08); chin.update({k: min(a, 22)} if a > .5 else {})
            for k, a in chin.items():
                p = self.p; p.set_state(self.st[k]); j = p.joint("head").copy(); x = p.R[p.ix["head"]] @ np.array([1., 0, 0]); Q = np.array(Matrix.Rotation(math.radians(-a), 3, Vector(x))); p.turn("head", Q); self.st[k] = p.state()
                for l in self.layers():
                    X = c[f"{l['name']}_{k}"].astype(float); w = smoothstep(-.03, .07, X[:, 2] - j[2]) * smoothstep(.24, .15, np.hypot(*(X - j)[:, :2].T)); c[f"{l['name']}_{k}"] = X + w[:, None] * ((X - j) @ Q.T + j - X)
            self.draped = c
        return dict(self.draped)

    def simulated(self, force=False):
        f = SIM / f"{self.id}.npz"
        if f.exists() and not force: return dict(np.load(f))
        with core.cpu_lock("people sim " + self.id): t = time.time(); r = self.simulate()
        np.savez_compressed(f, **{k: v.astype(np.float32) for k, v in r.items()}); print(f"[sim] {self.id} {time.time() - t:.0f}s", flush=True); return r

    # ---- head
    def maps(self):
        """Colour and height files, shared by the poses, plus one small fold map per pose."""
        P_ = P; col, H, _ = P_.head_maps(self.paint, self.tone, self.rest, seed=self.seed, **self.look); B, _ = P_.headpos(); nb = (smoothstep(-.100, -.118, B[..., 2]) + smoothstep(.055, .085, B[..., 1]) * smoothstep(-.02, -.06, B[..., 2])).clip(0, 1)[..., None]; col = col * (1 - nb) + nb * np.asarray(self.tone, np.float32) * P_.blur(P_.lum(col), 3)[..., None].clip(.6 * P_.lum(np.array(self.tone)), None) / np.median(P_.lum(col)) if False else col * (1 - nb * .8) + nb * .8 * np.asarray(self.tone, np.float32)
        if self.thatch:  # the scalp is dark between the roots, or a full head of hair looks thin
            q = B.reshape(-1, 3); s = scalp(q) * (smoothstep(.074 + self.hairline, .080 + self.hairline, q[:, 2] + np.clip(q[:, 1], 0, .2) * 3) if self.hairline else 1); s = P_.blur(np.clip(s, 0, 1).reshape(B.shape[:2]).astype(np.float32), 6)[..., None] * self.thatch; g = self.hair_kw.get("grey", 0); col = col * (1 - s) + s * (np.array([.045, .028, .019], np.float32) * (1 - g) + np.array([.16, .13, .11], np.float32) * g)
        self.H0 = H; self.col = col; self.Hs = P_.blur(H, 5); P_.save_img(PACK / f"{self.id}_col.jpg", col); P_.save_img(PACK / f"{self.id}_h.png", (H - self.Hs) / (2 * P_.HMM) + .5, 16); self.dyn = {}
        for k in POSES:
            d = P_.creases(self.faces[k][1], self.seed + 40 + len(k), res=2) if self.faces[k][1] else np.zeros((P_.MH // 2, P_.MW // 2), np.float32); s = P_.blur(d, 2.5); self.dyn[k] = s; P_.save_img(PACK / f"{self.id}_{k}.png", (d - s) / (2 * P_.HMM) + .5, 16)
        for n, b, w, h, src in (("hand", P_.HANDS, 2048, 987, self.hand_paint or self.paint), ("foot", P_.FEET, 1280, 613, self.foot_paint or self.paint)):
            c, q = P_.island_maps(b, w, h, src, self.hand_tone if n == "hand" and hasattr(self, "hand_tone") else self.tone, self.seed + len(n), dye=getattr(self, n + "_dye", None), grime=getattr(self, "grime", .3)); P_.save_img(PACK / f"{self.id}_{n}.jpg", c); P_.save_img(PACK / f"{self.id}_{n}_h.png", q / (2 * P_.HMM) + .5, 16)

    def lids(self, pose):
        """The face of a pose, with eyelids that follow the eyes: they rise when someone looks up from a bowed head and sink when they look down."""
        E = dict(self.faces[pose][0]); g = self.p.gaze(getattr(self, "gaze", {}).get(pose, self.cam)); up = math.degrees(np.mean([math.asin(np.clip((g[s] @ [0, -1., 0])[2], -1, 1)) for s in "LR"])); k = min(abs(up) / 25, 1)
        for n, w in ((("eyeLookUp*", k), ("eyeWide*", .55 * k)) if up > 0 else (("eyeLookDown*", .8 * k), ("eyeBlink*", .45 * max(0, k - .35)))): E[n] = E.get(n, 0) + w
        if up < -4 and "eyeWide*" in E: E["eyeWide*"] *= .3  # wide lids over lowered eyes would show nothing but white
        return E

    def head(self, pose):
        """Posed, folded head: vertices in metres plus what hair needs to grow on it."""
        p = self.p; p.set_state(self.st[pose]); E = self.lids(pose); vx = p.express(E); w = p.deform(vx); p.cur = w; hf = P.head_faces(); v, f, uv = F.subdivide(w[:P.NBODY], p.f[hf], p.vt[p.ft[hf]].reshape(-1, 2), 3)
        u = F.corner_to_vert(uv, f, len(v)); d = P.hsample(self.Hs, u)[:, 0] + P.hsample(self.dyn[pose], u)[:, 0]; v = v + F.vnormals(v, f) * (d * 1e-3)[:, None]; return dict(v=v, f=f, uv=uv, u=u, vx=vx, w=w, n=F.vnormals(v, f), pose=pose)

    def flesh(self, pose, h, m):
        p, w, out = self.p, h["w"], []; mk = lambda n, v, f, uv, mat: out.append(F.obj(n, F.mesh(n, v * U, f, uv), mat)) or out[-1]
        mk("head", h["v"], h["f"], P.huv(h["uv"]), m[f"skin_{pose}"]); vt, ft, W = p.vt, p.ft, p.W[:P.NBODY]; q = vt[ft]; sel = lambda b: ((q[:, :, 0] > b[0]) & (q[:, :, 0] < b[2]) & (q[:, :, 1] > b[1]) & (q[:, :, 1] < b[3])).all(1)
        for n, b in (("hand", P.HANDS), ("foot", P.FEET)):
            s = sel(b); s &= ~((q[:, :, 0] > .7655) if n == "hand" else (q[:, :, 0] > .372)).any(1)
            if n == "hand": s &= (q[:, :, 1] < .1975).all(1) & (W[p.f][:, :, [p.ix[x] for x in ("upperarm02.L", "upperarm02.R", "head")]].sum((1, 2)) < .5)
            v, f, uv = F.subdivide(w[:P.NBODY], p.f[s], q[s].reshape(-1, 2), 2); mk(n, v, f, (uv - np.array(b[:2])) / (np.array(b[2:]) - b[:2]), m[n])
        grp = lambda *ns: W[:, [p.ix[x] for x in ns]].sum(1); body = (q[:, :, 1] > .137).all(1) & (q[:, :, 0] < .7525).all(1) & ~((q[:, :, 1] > .54) & (q[:, :, 1] < .64) & (q[:, :, 0] < .152)).all(1) & ~P.head_faces()
        z = p.v0[p.f][:, :, 2].mean(1); x = np.abs(p.v0[p.f][:, :, 0]).mean(1); keep = (z > p.H[p.ix["neck01"]][2] + self.collar - self.chest_skin) & (x < .11 + .5 * self.chest_skin)
        for a in self.bare: keep |= grp(*[f"{b}.{s}" for b in a for s in "LR"])[p.f].mean(1) > .5
        if any("lowerarm02" in a for a in self.bare): keep |= (grp("wrist.L", "wrist.R", "lowerarm02.L", "lowerarm02.R")[p.f].mean(1) > .5) & (q[:, :, 1] >= .1975).any(1)  # the back of the wrist, between hand and arm
        s = body & keep; v, f, uv = F.subdivide(w[:P.NBODY], p.f[s], q[s].reshape(-1, 2), 2); o = mk("limbs", v, f, uv, m["limb"]); P.set_attr(o.data, "low", smoothstep(.45, .02, v[:, 2]))
        # eyes and mouth
        g = p.gaze(self.gaze[pose] if pose in getattr(self, "gaze", {}) else self.cam); i = p.ix["head"]; r = np.random.default_rng(self.seed + 7); vx = h["vx"]
        for s, a in (("L", 0), ("R", 72)):
            e0 = vx[14598 + a:14670 + a]; c0 = p.eye[s]; R = np.linalg.norm(p.v0[14598 + a:14670 + a] - c0, axis=1).max(); c = p.h[i] + p.R[i] @ (c0 - p.H[i]); k = p.R[i] @ g[s] @ np.array([0, -1., 0])
            v1, f1, col, v2, f2 = P.eye_mesh(c, k, R * .998, r, self.iris, self.eye_age); o = mk("eye", v1, f1, None, m["eye"]); A = o.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); A.data.foreach_set("color", np.c_[col, np.ones(len(col))].astype(np.float32).ravel()); mk("cornea", v2, f2, None, m["cornea"])
            t = h["w"][np.array(P.WET) + (125 if s == "R" else 0)]; t = c + unit(t - c) * R * 1.012; mk("tear", *P.tube(F.smooth_path(F.resample(t, 40), 2), np.sin(np.linspace(.05, np.pi - .05, 40)) ** .5 * .00042, 7), None, m["tear"])
        if h["w"] is not None:
            for n in ("teeth", "tongue"): c = p.parts[n]; v, f, uv = F.subdivide(p.part(n, vx), c["f"], c["vt"][c["ft"]].reshape(-1, 2), 1); mk(n, v, f, uv, m[n])
        return out

    # ---- brows, lashes, down
    def face_hair(self, pose, h, m):
        r = np.random.default_rng(self.seed + 3); v, f, uv, n = h["v"], h["f"], h["uv"], h["n"]; kw = dict(count=420, length=.0085, w0=.0135, w1=.058, u0=.8185, arch=.0045, thick=.0036, rad=.000045, grey=.0, wild=.25, droop=0.0); kw.update(self.brow_kw); out = []; R = self.p.R[self.p.ix["head"]]; X, Y, Z = R @ np.array([1., 0, 0]), R @ np.array([0, 1., 0]), R @ np.array([0, 0, 1.])
        def prob(q):
            a = np.abs(q[:, 1] - P.MID); t = (a - kw["w0"]) / (kw["w1"] - kw["w0"]); c = kw["u0"] - kw["arch"] * np.sin(np.clip(t, 0, 1) * np.pi * .78) + .0035 * np.clip(t, 0, 1) ** 2 * (1 + kw["droop"]); th = kw["thick"] * (1 - .55 * np.clip(t, 0, 1)); return ((t > -.02) & (t < 1.02)) * np.exp(-((q[:, 0] - c) / th) ** 2 * 1.2) * smoothstep(-.04, .10, t) * smoothstep(1.04, .85, t)
        T, B, q = P.scatter(prob, v, f, uv, kw["count"] * (3 if self.chest_skin else 2), self.seed); ro, no = P.at(v, T, B), unit(P.at(n, T, B)); s = np.sign(q[:, 1] - P.MID)[:, None]; sx = np.sign((ro - ro.mean(0)) @ X)[:, None]; a = np.abs(q[:, 1] - P.MID); t = np.clip((a - kw["w0"]) / (kw["w1"] - kw["w0"]), 0, 1)[:, None]
        d = unit(sx * X * (.35 + .9 * t) + Z * (.95 - 1.15 * t) - Y * .12 + r.normal(0, kw["wild"], ro.shape)); d = unit(d - no * (d * no).sum(1)[:, None] + no * .38); L = kw["length"] * r.uniform(.45, 1.15, len(ro)) * (1.05 - .3 * t[:, 0]); g = np.clip(kw["grey"] + r.normal(0, .15, len(ro)), 0, 1)
        S = P.strands(ro, d, L, 6, comb=unit(sx * X * 1.0 + Z * (.25 - .75 * t)), frizz=.10, seed=self.seed, normal=no, lift=.0006); out.append(P.hair_object("brows", [(S, kw["rad"], kw["rad"] * .25, g)], m["brow"]))
        sets = []; w = h["w"]
        for off in (0, 125):
            for ids, tip, cnt, le, up in ((P.LID_UP, P.LIP_UP, 95, .0078, 1), (P.LID_LO, P.LIP_LO, 60, .0048, -1)):
                a = F.resample(w[np.array(ids) + off], 200); b = F.resample(w[np.array(tip) + off], 200); i = np.sort(r.choice(np.arange(8, 196), cnt)); ro = a[i] + r.normal(0, .00018, (cnt, 3)); d = unit(b[i] - a[i]); C = unit(d + Z * up * .75); S = P.strands(ro, unit(d + r.normal(0, .12, d.shape) - Z * up * .25), le * self.lash * r.uniform(.6, 1.1, cnt) * np.sin(np.pi * (.12 + .8 * i / 200)) ** .4, 7, comb=C, frizz=.03, clump=3, seed=self.seed + off); sets.append((S, .000042, .00001, 0.))
        out.append(P.hair_object("lashes", sets, m["brow"]))
        T, B, q = P.scatter(lambda q: ((q[:, 0] > .78) & (q[:, 0] < .955) & (np.abs(q[:, 1] - P.MID) < .10)) * (np.abs(q[:, 0] - .839) > .012).astype(float), v, f, uv, 9000, self.seed + 5); ro, no = P.at(v, T, B), unit(P.at(n, T, B)); d = unit(no * .5 - Z + r.normal(0, .3, ro.shape)); S = P.strands(ro, d, r.uniform(.0008, .0024, len(ro)), 3, seed=2, normal=no, lift=.0002); out.append(P.hair_object("down", [(S, .000011, .000004, 1.0)], m["down"])); return out
    lash = 1.0

    def grow(self, h, mask, count, length, d0, seed=0, **kw):
        """Hair rooted where mask(canonical position, shared uv) says. length and d0 may be functions of the canonical position."""
        B = P.headpos()[0]; v, f, uv, n = h["v"], h["f"], h["uv"], h["n"]; T, b, q = P.scatter(lambda q: mask(P.hsample(B, q), q), v, f, uv, count, self.seed + seed); ro, no, c = P.at(v, T, b), unit(P.at(n, T, b)), P.hsample(B, q); r = np.random.default_rng(self.seed + seed + 1); R = self.p.R[self.p.ix["head"]]
        L = (length(c, r) if callable(length) else length * r.uniform(.6, 1.1, count)); mo = (c[:, 2] > -.0635) & (np.abs(c[:, 0]) < .036) & (c[:, 1] < 0) & (c[:, 2] < -.04); L = np.where(mo, np.minimum(L, .013 * r.uniform(.7, 1.1, count)), L); D = (np.asarray(d0(c, r)) @ R.T); k = {a: b_ for a, b_ in kw.items()}; cm = k.pop("comb", None); cm = np.asarray(cm(c, r)) @ R.T if cm is not None else None; hd = unit(D + no * k.pop("out", .3)); return P.strands(ro, hd, L, comb=cm, normal=no, seed=self.seed + seed, **k), c

    # ---- cloth objects
    def wear(self, name, c, pose, mat, thick, hem=.013, body=None, over=None, **kw):
        """Finish one simulated cloth as an object and remember its surface for what is laid over it."""
        if name == "tunic": _, _, f, uv, _ = self.cut()
        else: l = next(l for l in self.layers() if l["name"] == name); f, uv = l["f"], l["uv"]
        self.p.set_state(self.st[pose]); self.p.cur = self.now["w"]; X = c[f"{name}_{pose}"].astype(float)
        if name == "tunic":
            fl = self.cut()[1]; torso = ~((np.abs(fl[:, 0]) > .25) & (fl[:, 2] > 1.06)) if len(fl) == len(X) else np.ones(len(X), bool)
            if f"apron_{pose}" in c:  # folds that stick out through the leather go back under it
                l = next(l for l in self.layers() if l["name"] == "apron"); Y, _ = P.tuck(X, c[f"apron_{pose}"].astype(float), l["f"], .009, self.p.joint("spine02"), reach=.07); X = np.where(torso[:, None], Y, X)
            if hasattr(self, "behind"): X = np.where(torso[:, None], self.behind(X, pose), X)
        if over: b = self.sheet[over]; X = P.clear_of(X, b[0], b[1], .0045)
        o, g = P.finish(name, X, f, uv, mat, thick, kw.pop("levels", 1), hem, body or self.body, **kw); self.sheet = {**getattr(self, "sheet", {}), name: g}; return o

    def waist(self, over=()):
        """Cloth points round the waist, the axis there and the height the belt has settled at."""
        V, Q, u, N, e = self.sheet["tunic"]; x = (u[:, 0] + .8) % (4 * self.tunic.get("hem", .40)) - .8; r = (np.abs(u[:, 1] - self.belt_z) < .008) & (np.abs(x) < self.tunic.get("half", .335) + .02); q = V[r]; z = float(np.median(q[:, 2])); ax = np.r_[(q[:, :2].max(0) + q[:, :2].min(0)) / 2, 0]
        W = np.concatenate([V] + [self.sheet[n][0] for n in over]); return W[(np.hypot(*(W[:, :2] - ax[:2]).T) < np.ptp(q[:, :2], axis=0).max() / 2 + .04) & (np.abs(W[:, 2] - z) < .10)], ax, z

    def outside(self, pts, clear, over=(), k=12):
        """Bring points hanging in front of the body to just outside the cloth."""
        V = np.concatenate([self.sheet[n][0] for n in ("tunic", *over)]); ax = self.waist()[1]; V = V[V[:, 1] < ax[1] + .02]; j = F.cKDTree(V[:, [0, 2]]).query(pts[..., [0, 2]].reshape(-1, 2), k=k)[1]; return V[:, 1][j].min(1).reshape(pts.shape[:-1]) - clear

    def cords(self, n, r, mat, over=(), knot=.08, ends=(.17, .23)):
        """Twisted cord wound n times round the waist, knotted off centre, with two hanging ends."""
        q, ax, z = self.waist(over); o = []; rg = np.random.default_rng(self.seed)
        def mk(pts, rr=r): v, f = P.tube(pts, rr, 9, flute=.16, turns=95); o.append(F.obj("cord", F.mesh("cord", v * U, f), mat))
        for d in (np.arange(n) - (n - 1) / 2) * r * 1.8: G = P.ring_band(q, ax, z + d - .001, z + d + .001, 2, 160).mean(1); mk(G)
        c = G[((G[:, 0] - ax[0] - knot) ** 2 + (G[:, 1] > ax[1]) * 9).argmin()] + [0, -r * 1.1, 0]; a = np.linspace(0, 4 * np.pi, 40); mk(c + np.stack([np.cos(a) * r * 1.5, -np.abs(np.sin(a)) * r * .8, np.sin(a * .5) * r * 1.6], 1), r * .9)
        for sx, L in zip((-1, 1), ends):
            t = np.linspace(0, 1, 26); pts = c + np.stack([sx * (.012 + .012 * np.sin(t * 2.2)), 0 * t, -L * t], 1); pts[:, 1] = np.minimum(self.outside(pts, r * 1.2, over), pts[:, 1] + .03); mk(F.smooth_path(pts, 4)); e = pts[-1]
            for x in np.linspace(0, 2 * np.pi, 8)[:-1]: mk(e + np.linspace(0, 1, 5)[:, None] * [math.cos(x) * .004, math.sin(x) * .004, -.030 * rg.uniform(.8, 1.1)], r * .28)
        return o

    def sash(self, mat, w=.055, folds=5, over=(), tails=.45, clear=.003, at=.05):
        """A long strip of cloth wound flat round the waist, softly folded, its two ends hanging in front."""
        q, ax, z = self.waist(over); m = 25; o = []; x = np.linspace(0, 1, m); r = np.random.default_rng(self.seed + 2)
        def mk(b): o.append(F.obj("sash", F.mesh("sash", b[0] * U, b[1], b[2] if len(b) > 2 else None), mat))
        G = P.ring_band(q, ax, z - w / 2, z + w / 2, m, 260, clear); a = np.linspace(0, 2 * np.pi, len(G)); ph = sum(r.uniform(.2, .8) * np.sin(k * a + r.uniform(0, 6)) for k in (1, 2, 3)); d = .0032 * np.abs(np.sin(np.pi * (folds * x[None] + .35 * ph[:, None]))) ** .7 + .0025 * np.sin(np.pi * x[None]); G = G + unit((G - ax) * [1, 1, 0]) * d[..., None]; G[-1] = G[0]; mk(P.ribbon(G, .0022))
        for i, (sx, L) in enumerate(((-.022, tails * .88), (.026, tails))):
            t = np.linspace(0, 1, 60); c = np.stack([ax[0] + at + sx * (1 + .3 * t), 0 * t, z + .012 - L * t], 1); xx = np.linspace(-1, 1, 23); g = c[:, None] + (xx[None] * np.interp(t, [0, .06, 1], [.010, .019, .026])[:, None])[..., None] * np.array([1., 0, 0]); y = P.blur(self.outside(g, .006 + i * .0035, over), 2.5); g[..., 1] = y - .0035 * np.abs(np.sin(xx[None] * 4 + i + 1.2 * t[:, None])); mk(P.ribbon(g, .0018))
        c = G[:, m // 2]; k = c[((c[:, 0] - ax[0] - at) ** 2 + (c[:, 1] > ax[1]) * 9).argmin()] - [0, .007, 0]; t = np.linspace(0, 1, 30); mk(P.tube(k + np.stack([(t - .5) * .008, -.006 * np.sin(t * np.pi), (.5 - t) * w * .95], 1), .010 + .003 * np.sin(np.pi * t), 18, squash=1.5, flute=.10, turns=8)); return o

    def under(self, h, t):
        """Keep strands lying close to the skull."""
        K = F.cKDTree(h["v"]); n = h["n"]
        def fn(q, nn, s): _, i = K.query(q); k = ((q - h["v"][i]) * n[i]).sum(1); return q + n[i] * (np.clip(.0010 - k, 0, .02) - np.clip(k - t, 0, .03))[:, None]
        return fn
    def curls(self, h, count, length, amp=.0040, long=False, back=0.0, top=None):
        """Head of dark curls, combed back and down from the crown; `back` lifts the front line, `top` leaves only what shows under a cap."""
        def mask(c, q): m = scalp(c); m = m * smoothstep(.074 + back, .078 + back, c[:, 2] + np.clip(c[:, 1], 0, .2) * 3) if back else m; return m * (c[:, 2] < top) if top else m
        K = F.cKDTree(h["v"]); n = h["n"]; Q = [0, .5, 1.] if not long else [0, .35, 1.]
        def shell(q, nn, s): _, i = K.query(q); k = ((q - h["v"][i]) * n[i]).sum(1); lo = np.interp(s, Q, [.001, .005, .007]); hi = np.interp(s, Q, [.004, .014, .017] if not long else [.004, .013, .030]); return q + n[i] * (np.clip(lo - k, 0, .03) - np.clip(k - hi, 0, .05))[:, None]
        d = lambda c, r: np.stack([np.sign(c[:, 0]) * .35 + c[:, 0] * 6, np.where(c[:, 1] < .03, .35, .8), np.where(c[:, 2] > .07, .25, -.9)], 1) + r.normal(0, .25, (len(c), 3)); S, _ = self.grow(h, mask, count * 3, lambda c, r: length * r.uniform(.6, 1.15, len(c)), d, 4, n=18 if long else 14, clump=60, curl=(amp * .8, 60 if not long else 42), frizz=.07, out=.40, grav=.55 if long else .25, shell=shell, lift=.0006); g = np.random.default_rng(1).random(len(S)) * .1; return [P.hair_object("hair", [(S, .000052, .00002, g)], self.m["hair"])]
    def cap(self, h, mat, wraps=8, w=.034):
        """Linen wound round the head into a close, rounded cap: soft overlapping rolls and a gathered crown."""
        from mathutils.bvhtree import BVHTree
        i = self.p.ix["head"]; R = self.p.R[i]; o0 = self.p.joint("head"); L = (h["v"] - o0) @ R; e = (self.p.eye["L"] + self.p.eye["R"]) / 2 - self.p.H[i]; c = np.array([0, e[1] + .092, e[2] + .040]); T = BVHTree.FromPolygons(L.tolist(), h["f"].tolist()); r = np.random.default_rng(self.seed + 9); out = []; n = 260; m = 17; a = np.linspace(0, 2 * np.pi, n + 1); x = np.linspace(-1, 1, m)
        def rad(D):
            q = np.empty(len(D))
            for k, d in enumerate(D): t = T.ray_cast(Vector(c + d * .3), Vector(-d), .3); q[k] = .3 - t[3] if t[0] is not None else .10
            return np.minimum(q, .116)  # behind a bowed head the rays meet the neck, not the skull
        def mk(G, th): v, f, uv = P.ribbon(G @ R.T + o0, th); out.append(F.obj("cloth", F.mesh("cloth", v * U, f, uv), mat))
        E_ = np.linspace(0, 1, 26); low = np.radians(5) - np.radians(np.where(np.sin(a) < 0, 7, 5)) * np.sin(a); UE = low[:, None] + (np.pi / 2 - .02 - low[:, None]) * E_[None]; D = np.stack([np.cos(UE) * np.cos(a)[:, None], np.cos(UE) * np.sin(a)[:, None], np.sin(UE)], -1); q = rad(D.reshape(-1, 3)).reshape(UE.shape); G = c + D * (blur_ring(q) + .0035)[..., None]; k0 = np.arange((n + 1) * 26).reshape(n + 1, 26); fq = np.stack([k0[:-1, :-1], k0[1:, :-1], k0[1:, 1:], k0[:-1, 1:]], -1).reshape(-1, 4); out.append(F.obj("cloth", F.mesh("cloth", (G.reshape(-1, 3) @ R.T + o0) * U, fq, np.stack([np.repeat(a, 26) * .1, np.tile(E_, n + 1) * .15], 1)[fq.reshape(-1)]), mat))
        for j in range(wraps):
            s = j / (wraps - 1); el = np.radians(3 + 62 * s ** .85) + np.radians(4 * (1 - s) + 3) * np.sin(a + (0.6 if j % 2 else np.pi - .4) + r.uniform(-.3, .3)) * (1 if j else .3) - np.radians(13) * np.cos(a) * (1 - s) * 0; el = el + np.radians(np.where(np.sin(a) < 0, 7, 5)) * np.sin(-a) * (1 - s); el[-1] = el[0]; half = w * .55 / .105 * (1 - .25 * s); G = np.empty((n + 1, m, 3)); fold = sum(r.uniform(.3, 1) * np.sin(k * a + r.uniform(0, 6)) for k in (1, 2, 3, 5))
            for k, q in enumerate(x):
                E = el + q * half; D = np.stack([np.cos(a) * np.cos(E), np.sin(a) * np.cos(E), np.sin(E)], 1); G[:, k] = c + D * (rad(D) + .0045 + .0032 * s + .0095 * np.sqrt(max(1 - q * q, 0)) + .0018 * np.abs(np.sin(2.6 * q * np.pi + fold * .8)) + .0008 * np.sin(23 * a + 4 * q + j))[:, None]
            for ax in range(3): G[..., ax] = P.blur(np.r_[G[-9:-1, :, ax], G[..., ax], G[1:9, :, ax]], (1.6, .5))[8:-8]
            G[-1] = G[0]; mk(G, .0016)
        th = np.linspace(.002, .62, 22); G = np.stack([c + np.stack([np.cos(a) * np.sin(t), np.sin(a) * np.sin(t), np.full_like(a, np.cos(t))], 1) * (rad(np.stack([np.cos(a) * np.sin(t), np.sin(a) * np.sin(t), np.full_like(a, np.cos(t))], 1)) + .0085 + .0028 * np.abs(np.sin(5 * a + 9 * t)) * np.sin(min(t * 4, 1.5)))[:, None] for t in th], 1); G[-1] = G[0]; mk(G, .0016); return out

    # ---- everything
    def materials(self):
        M = PACK / self.id; m = {k: P.skin_mat(f"ppl_{self.id}_skin_{k}", f"{M}_col.jpg", f"{M}_h.png", f"{M}_{k}.png", sweat=self.sweat, dust=self.dust) for k in POSES}; m = {f"skin_{k}": v for k, v in m.items()}
        for n in ("hand", "foot"): m[n] = P.skin_mat(f"ppl_{self.id}_{n}", f"{M}_{n}.jpg", f"{M}_{n}_h.png", rough=.52, dust=self.dust if n == "hand" else .75, sss=.35)
        m["limb"] = P.limb_mat(f"ppl_{self.id}_limb", self.tone, dust=.8, sweat=self.sweat); m["eye"], m["cornea"], m["tear"] = P.eye_mats(); m["teeth"], m["tongue"] = P.mouth_mats(); m["brow"] = P.hair_mat(f"ppl_{self.id}_brow", **{**self.hair_kw, "grey": self.hair_kw.get("grey", 0) * .8}); m["hair"] = P.hair_mat(f"ppl_{self.id}_hair", **self.hair_kw); m["down"] = P.hair_mat("ppl_down", .12, .3, rough=.5); return m

    def build(self, poses=POSES):
        t = time.time(); c = self.cloth(); self.maps(); print(f"[maps] {time.time() - t:.0f}s", flush=True); self.m = self.materials(); self.m.update(self.stuffs()); out = []
        for k in poses:
            h = self.now = self.head(k); w = h["w"][:P.NBODY]; bv, bf, _ = F.subdivide(w, self.p.f, None, 1); self.body = (bv, bf); o = self.flesh(k, h, self.m) + self.face_hair(k, h, self.m) + self.hairs(k, h) + self.dress(k, c, h) + self.props(k, h)
            for x in o: x["component"], x["part"], x["pose"] = "ppl." + self.id, "person", k; out.append(x)
            print(f"[build] {k} {time.time() - t:.0f}s", flush=True)
        return out

    def place(self, objs):
        M = Matrix.Translation(core.V(*self.cast["at"])) @ Matrix.Rotation(self.yaw, 4, "Z")
        for o in objs: o.matrix_world = M @ o.matrix_world


CAST = {}
def person(c): CAST[c.id] = c; return c


# ================================================================ the woman of the mirrors
@person
class Mirror(Figure):
    id = "mirror"; seed = 3; paint = str(P.SK / "onlytheghosts_old_eurasian_female/old_eurasian_female_diffuse.png"); tone = (.40, .235, .145); iris = (.075, .034, .014); eye_age = .75; bare = (("lowerarm01", "lowerarm02"), ("lowerleg02",)); dust = .10; collar = -.045
    spec = dict(sex=0, age=.93, muscle=.42, weight=.60, height=.4, metres=1.585, race=(.75, .0, .25), shape={
        "nose/nose-hump-incr": .7, "nose/nose-scale-depth-incr": .30, "nose/nose-point-down": .35, "nose/nose-scale-horiz-incr": .10, "head/head-fat-incr": .30, "cheek/*-cheek-bones-incr": .6, "cheek/*-cheek-volume-incr": .3, "mouth/mouth-scale-horiz-incr": .25,
        "eyes/*-eye-eyefold-down": .3, "eyes/*-eye-bag-incr": .45, "eyes/*-eye-corner2-down": .25, "chin/chin-width-decr": .35, "chin/chin-jaw-drop-decr": .3, "head/head-oval": .2, "neck/neck-double-incr": .4, "mouth/mouth-lowerlip-height-decr": .2, "mouth/mouth-upperlip-height-decr": .3,
        "asym/asym-brown-1-l": .5, "asym/asym-nose-1-r": .4, "asym/asym-mouth-2-l": .35, "asym/asym-jaw-1-r": .4, "asym/asym-eye-4-l": .3, "asym/asym-cheek-1-r": .4, "ears/*-ear-lobe-incr": .5, "nose/nose-point-width-incr": .15, "head/head-scale-horiz-decr": .1}, warp=P.soften_chest)
    rest = dict(brow=.45, frown=.2, crow=.85, under=.75, nasolabial=.65, smile=.35, marionette=.4, lip=.6, chin=.35, cheek=.8, bunny=.15); look = dict(red=.55, spots=.9, dark_eyes=.12, lip=(.30, .13, .095), pore=.9)
    brow_kw = dict(count=230, length=.0075, grey=.45, thick=.0026, wild=.35); hair_kw = dict(melanin=1.1, redness=.12, grey=.55); lash = .75; web_hair_rgb = (.37, .33, .29); chin = {"idle": 9, "talk": 12}
    faces = {
        "idle": ({"mouthSmileLeft": .48, "mouthSmileRight": .36, "cheekSquint*": .35, "browOuterUpLeft": .25, "eyeSquint*": .15, "mouthDimpleLeft": .3, "browInnerUp": .35}, dict(crow=.25, smile=.25)),
        "talk": ({"jawOpen": .20, "mouthSmileLeft": .40, "mouthSmileRight": .38, "browInnerUp": .45, "browOuterUpLeft": .50, "browOuterUpRight": .25, "cheekSquint*": .30, "mouthLowerDown*": .14, "mouthUpperUp*": .16, "eyeSquintRight": .35, "eyeSquintLeft": .30, "eyeWideLeft": .1}, dict(brow=(.75, .3), crow=.35, smile=.35, nasolabial=.2)),
        "react": ({"jawOpen": .36, "mouthSmileLeft": 1.0, "mouthSmileRight": .88, "cheekSquintLeft": 1.0, "cheekSquintRight": .9, "eyeSquint*": .7, "eyeBlinkLeft": .30, "eyeBlinkRight": .22, "mouthUpperUp*": .30, "noseSneer*": .22, "browInnerUp": .15, "browOuterUp*": .12, "mouthLowerDown*": .12, "mouthDimple*": .3}, dict(crow=1.35, under=.9, nasolabial=.7, smile=1.05, bunny=.8, cheek=1.0, chin=.3))}

    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; lift = np.array([0, 0, self.sole])
        legs = {"upperleg01.L": [("x", -9), ("z", 7)], "lowerleg01.L": [("x", 15)], "foot.L": [("x", -5), ("z", 8)], "upperleg01.R": [("x", 1), ("z", -7)], "lowerleg01.R": [("x", 2)], "foot.R": [("z", -6), ("x", -2)]}; hip = {"root": [("y", 3.0)], "spine04": [("y", -2.5)], "spine02": [("y", -2.5), ("x", 4)], "spine01": [("x", 3)], "clavicle.L": [("y", 2)]}
        stand = {**legs, **hip}; r0 = np.array([-.012, .015, -.004]) + lift; J = p.joint
        # idle: one hand settles the edge of her head covering, the other keeps the cloth folded against her waist
        p.pose({**stand, "neck01": [("x", 5)], "neck02": [("y", 5), ("z", -4)], "head": [("x", 1), ("y", 4), ("z", -3)]}, r0); h = J("head"); p.reach("R", (-.105, -.225, 1.175), (-.85, .3, -.8), fore=-5); p.orient("wrist.R", (.55, .02, .83), (.45, .85, -.25)); p.curl("R", [(26, 38, 20), (32, 44, 24), (40, 50, 28), (46, 54, 30)], thumb=(14, 22, 26), thumb_in=16, spread=1)
        p.reach("L", (.045, -.195, 1.005), (.8, .35, -.7), fore=15); p.orient("wrist.L", (-.95, -.15, .10), (.05, .95, -.1)); p.curl("L", [(22, 25, 12), (28, 30, 15), (34, 34, 18), (40, 36, 20)], thumb=(10, 14, 16), thumb_in=6); s["idle"] = p.state()
        # talk: palm up, explaining; the other hand stays at the waist
        p.pose({**stand, "neck01": [("x", 6)], "neck02": [("y", -5), ("z", 6)], "head": [("x", -2), ("y", -6), ("z", 5)]}, r0); p.reach("R", (-.235, -.330, 1.055), (-.8, .5, -.8), fore=35); p.orient("wrist.R", (-.25, -.93, .25), (.25, .25, .94)); p.curl("R", [(8, 14, 8), (16, 22, 12), (24, 30, 16), (30, 34, 18)], thumb=(4, 8, 10), thumb_in=-8, spread=5)
        p.reach("L", (.050, -.195, 1.000), (.8, .35, -.7), fore=15); p.orient("wrist.L", (-.95, -.15, .05), (.05, .95, -.1)); p.curl("L", [(22, 25, 12), (28, 30, 15), (34, 34, 18), (40, 36, 20)], thumb=(10, 14, 16), thumb_in=6); s["talk"] = p.state()
        # react: head back and to one side, hand flat on the breastbone, shoulders up
        p.pose({**stand, "spine02": [("y", -3), ("x", -3)], "spine01": [("x", -3)], "clavicle.L": [("y", -7)], "clavicle.R": [("y", 7)], "neck01": [("x", 2)], "neck02": [("y", 6), ("z", -5)], "head": [("x", -9), ("y", 7), ("z", -5)]}, r0 + [0, .01, 0]); p.reach("R", (-.050, -.205, 1.170), (-.9, .1, -.75), fore=0); p.orient("wrist.R", (.88, -.02, .46), (.10, 1, -.10)); p.curl("R", [(10, 12, 6), (12, 14, 8), (16, 18, 9), (20, 20, 10)], thumb=(6, 8, 8), thumb_in=4, spread=4)
        p.reach("L", (.075, -.200, .985), (.8, .35, -.7), fore=15); p.orient("wrist.L", (-.93, -.2, .10), (.05, .95, -.1)); p.curl("L", [(24, 28, 14), (30, 33, 16), (36, 36, 19), (42, 38, 21)], thumb=(10, 14, 16), thumb_in=6); s["react"] = p.state()
        p.pose({**stand, "neck01": [("x", 5)]}, r0); p.reach("R", (-.215, -.150, .84), (-.8, .5, -.4)); p.reach("L", (.215, -.15, .86), (.8, .5, -.4)); s["wrap"] = p.state(); self.st = s; return s

    def layers(self): return [self.headcloth("shawl", -.66, .84, .705)]

    def stuffs(self):
        ind, ink = (.035, .055, .16), (.02, .03, .10)
        return dict(robe=P.cloth_mat("ppl_mirror_robe", "caban", (.42, .30, .185), stripes=((.012, .017, ind),), dust=.7, through=.05), shawl=P.cloth_mat("ppl_mirror_shawl", "rough_linen", (.66, .56, .42), stripes=((.006, .030, ind), (.036, .040, ink), (.046, .049, ind)), dust=.15, through=.18), thread=P.flat_mat("ppl_mirror_thread", (.50, .40, .28), .85), cord=P.flat_mat("ppl_mirror_cord", (.16, .07, .045), .85, bump=.004), sole=P.flat_mat("ppl_mirror_sole", (.13, .075, .042), .7), strap=P.flat_mat("ppl_mirror_strap", (.15, .085, .05), .6))

    def dress(self, pose, c, h):
        sf = self.layers()[0]["f"]; X, ax = c[f"shawl_{pose}"].astype(float), self.p.joint("spine01").copy(); c = {**c, f"tunic_{pose}": P.tuck(c[f"tunic_{pose}"], X, sf, .012, ax)[0]}
        m = self.m; o = self.wear("tunic", c, pose, m["robe"], .0018, stitch=m["thread"]); up = self.wear("shawl", c, pose, m["shawl"], .0011, .005, (h["v"], h["f"]), over="tunic", low=(.25, .0)); o += self.cords(2, .0042, m["cord"])
        X, sf = self.sheet["shawl"][:2]
        for q in o:  # robe, stitches and belt run below the scarf
            v = np.empty(len(q.data.vertices) * 3, np.float32); q.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3) / U; belt = q.name.startswith("cord"); w, still = P.tuck(v, X, sf, .0025, ax, **(dict(rim=.004, reach=.09) if belt else {})); q.data.vertices.foreach_set("co", (w * U).astype(np.float32).ravel())
            if belt and still.any(): e = bmesh.new(); e.from_mesh(q.data); e.verts.ensure_lookup_table(); bmesh.ops.delete(e, geom=[e.verts[i] for i in np.flatnonzero(still)], context="VERTS"); e.to_mesh(q.data); e.free()
            q.data.update()
        o += up
        for s in "LR": o += P.sandal(self.p, s, (m["sole"], m["strap"]))
        return o

    def hairs(self, pose, h):
        r = np.random.default_rng(5); mask = lambda c, q: ((c[:, 2] > .040) & (q[:, 0] < .80)) * smoothstep(-.004, .006, c[:, 2] - .068 + .62 * np.clip(np.abs(c[:, 0]) - .012, 0, .06) + .0 * c[:, 1]) * smoothstep(.085, .060, c[:, 1]); K = F.cKDTree(h["v"]); n = h["n"]
        def shell(p_, nn, t): d, i = K.query(p_); o = h["v"][i]; k = ((p_ - o) * n[i]).sum(1); return p_ + n[i] * np.clip(.0022 + .004 * t - k, 0, .02)[:, None] - n[i] * np.clip(k - .0075, 0, .02)[:, None]
        S, c = self.grow(h, mask, 15000, lambda c, r: r.uniform(.05, .10, len(c)), lambda c, r: np.stack([np.sign(c[:, 0] + .004) * (.55 + 2 * np.abs(c[:, 0]) * 6), np.full(len(c), .55), .10 - 3.0 * np.abs(c[:, 0])], 1), comb=lambda c, r: np.stack([np.sign(c[:, 0] + .004) * .8, np.full(len(c), .75), -.2 - 5 * np.abs(c[:, 0])], 1), n=10, frizz=.05, clump=30, curl=(.0009, 30), shell=shell, lift=.0012, out=.1)
        g = np.clip(.15 + 2.5 * (.05 - np.abs(c[:, 0])), 0, .4); S2, c2 = self.grow(h, mask, 260, .05, lambda c, r: np.stack([np.sign(c[:, 0]) * .7, np.full(len(c), .1), np.full(len(c), .5)], 1), seed=9, n=9, frizz=.22, curl=(.002, 25), grav=.5, out=.8); X, sf, top = self.cloth()[f"shawl_{pose}"].astype(float), self.layers()[0]["f"], self.p.joint("head") + [0, 0, .06]
        S, k = P.end_under(S, X, sf, .0025, top); S2, _ = P.end_under(S2, X, sf, .0025, top)  # hair stays below the head covering
        return [P.hair_object("hair", [(S, .000042, .000025, g[k]), (S2, .000035, .00001, .5)], self.m["hair"])]


# ================================================================ where hair grows, in canonical head positions (metres from between the eyes; x left, y back, z up)
def beard(c, dense=1.0, trim=0.0):
    """Beard and moustache: jaw, chin, upper lip and sideburns, thinning on the cheek; trim pulls the edge in."""
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]; top = np.interp(x, [0, .024, .034, .048, .060, .068, .080], [-.082, -.074, -.060, -.052, -.034, .000, .010]) - trim; low = np.interp(y, [-.03, .0, .03, .055], [-.118, -.120, -.104, -.082]) + trim * .5; body_ = smoothstep(.004, -.006, z - top) * smoothstep(-.004, .006, z - low) * smoothstep(.060, .048, y) * smoothstep(.040, .030, y + np.clip(-z - .070, 0, .05) * .9 * (z < -.070) - .012)
    lip = smoothstep(.034, .027, x) * smoothstep(-.047, -.051, z + x * .35 - .003) * smoothstep(-.0615, -.058, z + x * .22) * (y < 0) * (.55 + .45 * smoothstep(.002, .006, x)); soul = smoothstep(.009, .005, x) * (z < -.073) * (z > -.082); mouth = (x < .029 - np.abs(z + .066) * .6) & (z < -.0590 - x * .22) & (z > -.0745); return dense * np.maximum(np.maximum(body_, lip), soul * .7) * ~mouth

def scalp(c, q=None):
    """The hair-bearing scalp with a natural front line, temples and nape."""
    x, y, z = np.abs(c[:, 0]), c[:, 1], c[:, 2]; front = np.interp(x, [0, .03, .048, .058, .066, .075], [.074, .072, .060, .040, .012, -.012]); f = smoothstep(-.004, .008, z - front - .62 * np.clip(-(y - .03), -.03, .05) * (x < .05)) ; ear = ((y - .060) / .024) ** 2 + ((z + .012) / .036) ** 2 < 1; back = z > np.interp(y, [.02, .05, .085, .12], [-.030, -.028, -.050, -.052]); side = (y > .016) | (z > front); return f * 0 + (np.maximum(f, side.astype(float)) * back * ~(ear & (x > .055)) * smoothstep(-.050, -.044, z))


# ================================================================ the men: who they are
OLD, MID, YOUNG = [next((P.SYS / "skins" / k).glob("*diffuse*.png")) for k in ("old_caucasian_male", "middleage_caucasian_male", "young_caucasian_male")]

class Man(Figure):
    bare = (("upperarm02", "lowerarm01", "lowerarm02"), ("upperleg02", "lowerleg01", "lowerleg02")); chest_skin = .08
    sandals = True
    def stuffs(self):
        m = dict(thread=P.flat_mat("ppl_thread", (.50, .42, .31), .85), cord=P.flat_mat("ppl_cord", (.20, .125, .07), .85, bump=.004), sole=P.flat_mat("ppl_sole", (.13, .075, .042), .7), strap=P.flat_mat("ppl_strap", (.15, .085, .05), .6)); m.update(self.cloths()); return m
    def feet(self): return [o for s in "LR" for o in P.sandal(self.p, s, (self.m["sole"], self.m["strap"]), self.seed)] if self.sandals else []
    def leather(self, name, tone, scars=.5):
        """Work leather: scan grain, sweat dark bib, black burn holes and pale scuffs."""
        import materials as MM
        g = MM.G(name); uv = g.node("UVMap"); v = g.v("SCALE", uv, scale=1 / .45); k = g.lum(MM.tinted(g, "Leather029", (1, 1, 1), v)); p = uv; n = g.noise(p, 7., 6., .6); f = g.noise(p, 60., 4.); e = g.attr("edge", "Fac"); c = g.v("SCALE", g.xyz(*tone), scale=k * .8 + .1 + n * .35); c = g.mix(c, g.v("SCALE", c, scale=1.9), g.step(f, .62, .75) * .5); c = g.mix(c, g.v("SCALE", c, scale=.45), g.step(n, .52, .75) * .7); c = g.mix(c, g.v("SCALE", c, scale=1.6), g.step(e, .010, .0) * .6)
        vo = g.node("TexVoronoi", {"Vector": g.v("ADD", p, g.v("SCALE", g.node("TexNoise", {"Vector": p, "Scale": 40.}, "Color"), scale=.012)), "Scale": 19.}, "Distance"); s = g.step(vo, .13, .07) * scars * g.step(g.noise(p, 9., 2.), .48, .62); c = g.mix(c, (.012, .009, .007), s); return g.done(g.bsdf(Base_Color=c, Roughness=.62 + (f - .5) * .3 - g.step(n, .5, .3) * .12, Specular_IOR_Level=.4, Normal=g.bump(k * .004 + s * -.004 + f * .001, g.nmap(MM.scan("Leather029", "nor"), v, 1.3))))
    def apron_ties(self, c, pose):
        """Thong round the neck and strings at the waist."""
        V = self.sheet["apron"][0]; u = self.sheet["apron"][2]; p = self.p; o = []; top = u[:, 1].max(); mk = lambda q, r=.0032: o.append(F.obj("tie", (lambda a: F.mesh("tie", a[0] * U, a[1]))(P.tube(F.smooth_path(F.resample(np.array(q), 60), 6), r, 8, squash=.6)), self.m["strap"])); T = self.sheet["tunic"]
        n1 = p.joint("neck01"); ends = []
        for sx in (-1, 1): k = (np.abs(u[:, 0] - sx * np.abs(u[:, 0][u[:, 1] > top - .02]).max() * .82) + np.abs(u[:, 1] - top + .012)).argmin(); ends.append(V[k] + self.sheet["apron"][3][k] * .004)
        K = F.cKDTree(T[0]); path = [ends[0]]
        for t in np.linspace(0, 1, 13)[1:-1]:
            a = np.pi * t; q = np.array([ends[0][0] * (1 - t) + ends[1][0] * t, 0, 0]); w = np.sin(a); q = np.array([n1[0] - math.cos(a) * .082, n1[1] + .02 + .060 * (w - .35), n1[2] + .012 + .030 * w]); path.append(q)
        path.append(ends[1]); P_ = F.smooth_path(F.resample(np.array(path), 60), 4); d, i = K.query(P_); s = ((P_ - T[0][i]) * T[3][i]).sum(1); P_ = P_ + T[3][i] * np.clip(.005 - s, 0, .05)[:, None]; mk(P_); return o


@person
class Porter(Man):
    """A mountain of a man, burnt by the sun, who has carried too many silver sockets."""
    id = "porter"; seed = 11; paint = str(P.SK / "toigo_light_skin_male_bronze/young_lightskinned_male_diffuse_Bronze.png"); tone = (.30, .145, .080); iris = (.055, .026, .012); eye_age = .5; dust = .22; sweat = .75; grime = .6
    spec = dict(sex=1, age=.62, muscle=.90, weight=.94, height=.62, metres=1.75, race=(.6, .15, .25), shape={"head/head-square": .45, "head/head-fat-incr": .55, "nose/nose-scale-horiz-incr": .55, "nose/nose-width1-incr": .4, "nose/nose-curve-concave": .25, "nose/nose-hump-incr": .25, "forehead/forehead-nubian-incr": .2, "eyebrows/eyebrows-trans-down": .35, "chin/chin-width-incr": .5, "chin/chin-cleft-incr": .3, "neck/neck-double-incr": .6, "neck/neck-scale-horiz-incr": .4, "mouth/mouth-lowerlip-volume-incr": .3, "mouth/mouth-scale-horiz-incr": .2, "eyes/*-eye-bag-incr": .4, "eyes/*-eye-eyefold-down": .35, "eyes/*-eye-corner2-down": .3, "ears/*-ear-wing-incr": .35, "ears/*-ear-scale-incr": .3, "asym/asym-nose-2-l": .7, "asym/asym-nose-4-r": .4, "asym/asym-brown-2-r": .5, "asym/asym-jaw-2-l": .3, "asym/asym-eye-2-r": .3})
    rest = dict(brow=.55, frown=.55, crow=.45, under=.45, nasolabial=.5, marionette=.15, chin=.2, cheek=.15, lip=.15); look = dict(red=.95, spots=.5, dark_eyes=.35, pore=1.25, lip=(.22, .105, .072))
    faces = {
        "idle": ({"browInnerUp": .55, "browDownLeft": .15, "mouthFrownLeft": .25, "mouthFrownRight": .15, "mouthPucker": .10, "eyeBlink*": .16, "cheekPuff": .25, "mouthShrugLower": .3}, dict(brow=(.8, .4), frown=.35)),
        "talk": ({"jawOpen": .22, "browInnerUp": .7, "browOuterUpRight": .35, "mouthStretchLeft": .2, "mouthLowerDown*": .3, "mouthUpperUpRight": .2, "eyeBlink*": .1, "mouthFrown*": .2}, dict(brow=(1.0, .5), frown=.5, nasolabial=.3)),
        "react": ({"jawOpen": .10, "browOuterUpLeft": .9, "browInnerUp": .55, "browDownRight": .35, "eyeWide*": .35, "mouthRight": .35, "mouthStretchRight": .35, "mouthFrownLeft": .3, "mouthShrugUpper": .3, "mouthDimpleRight": .3}, dict(brow=(1.1, .8), frown=.3, nasolabial=.5, chin=.4))}
    tunic = dict(half=.44, hem=.47, bottom=.46, sleeve=.60, cuff=.155, neck=.088, trim=.09); belt_z = 1.02; collar = -.06
    brow_kw = dict(count=620, length=.0105, thick=.0050, wild=.35, w0=.010); hair_kw = dict(melanin=.93, redness=.35, grey=.02)
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s; st = self.stand("R", 2.5, 9, 13, 3); f = self.chest
        self.set(st, 4); self.hand("R", (-.30, -.10, .86), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.30, -.10, .86), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state()
        # hugs the block to his chest like a sleeping child
        self.set(self.stand("R", 2.5, 9, 13, -4), 7, turn=4, tilt=-7, nod=4); y = min(f(0, 1.24), f(0, 1.17)) - .045; self.c = {"idle": (np.array([.01, y - .012, 1.225]), (1, 0, .10), (0, -1, .22))}
        self.hand("R", (-.150, y - .055, 1.115), (.93, -.02, .32), (-.10, .95, .22), self.SOFT, (-.85, .1, -.8), fore=10); self.hand("L", (.165, y - .062, 1.235), (-.96, .0, -.10), (0, 1, .02), self.SOFT, (.85, .1, -.8), fore=0); s["idle"] = p.state()
        # block on the hip, free hand asks the heavens why
        self.set(self.stand("R", 3, 9, 13, -2), 5, turn=-6, tilt=6, nod=-3); self.c["talk"] = (np.array([.215, -.20, 1.10]), (.45, -.89, .05), (-.86, -.44, .25)); self.hand("L", (.300, -.200, .985), (-.35, -.80, .22), (-.62, .25, .74), self.SOFT, (.9, .5, -.4), fore=10); self.hand("R", (-.33, -.36, 1.20), (-.42, -.80, .42), (.15, -.30, .94), self.OPEN, (-.8, .5, -.8), fore=45, spread=5); s["talk"] = p.state()
        # holds it out: here, you try
        self.set(self.stand("R", 2, 9, 13, 5), 6, turn=0, tilt=9, nod=0, root=(0, .02, 0)); self.c["react"] = (np.array([.0, -.52, 1.17]), (1, 0, .06), (0, -.80, .60)); self.hand("R", (-.165, -.435, 1.09), (.30, -.88, .20), (.88, .10, .45), self.WRAP, (-.9, .3, -.5), fore=20); self.hand("L", (.165, -.435, 1.10), (-.30, -.88, .20), (-.88, .10, .45), self.WRAP, (.9, .3, -.5), fore=20); s["react"] = p.state(); return s
    def layers(self): return [self.headcloth("headcloth", -.40, .46, .62, grip=.150, fall=48, hold=.22, over="head")]
    def cloths(self): return dict(robe=P.cloth_mat("ppl_porter_tunic", "hessian_380", (.36, .255, .155), dust=.9, sweat=.6, stain=.6, through=.04), cloth=P.cloth_mat("ppl_porter_headcloth", "rough_linen", (.50, .39, .26), stripes=((.010, .016, (.22, .05, .035)), (.022, .025, (.22, .05, .035))), dust=.4, sweat=.8, through=.15), silver=metal_mat("ppl_silver", (.80, .77, .72), .30, .7))
    def sweat_at(self, V, u):
        """Chest, between the shoulder blades, under the arms and along the belt."""
        z = self.belt_z; x = np.where(u[:, 0] > .8, u[:, 0] - 4 * self.tunic["hem"], u[:, 0]); b = np.where(u[:, 0] > .8, 1.25, 1.0); return np.clip(b * np.exp(-(x / .10) ** 2 - ((u[:, 1] - 1.27) / .15) ** 2) + np.exp(-((np.abs(x) - .43) / .07) ** 2 - ((u[:, 1] - 1.16) / .12) ** 2) + .7 * np.exp(-((u[:, 1] - z) / .03) ** 2), 0, 1)
    def dress(self, pose, c, h):
        m = self.m; o = self.wear("tunic", c, pose, m["robe"], .0021, stitch=m["thread"], attrs={"sweat": self.sweat_at}) + self.cords(3, .0055, m["cord"]) + self.wear("headcloth", c, pose, m["cloth"], .0012, .005, (h["v"], h["f"]), over="tunic", low=(.2, .0), attrs={"sweat": lambda V, u: np.exp(-(u[:, 1] / .05) ** 2) * (np.abs(u[:, 0]) < .13)}) + self.feet()
        V = self.sheet["headcloth"][0]; R = self.p.R[self.p.ix["head"]]; hj = self.p.joint("head"); L = (V - hj) @ R; q = L[(L[:, 2] > .02) & (np.abs(L[:, 0]) < .13) & (np.abs(L[:, 1]) < .16)]; b = (h["v"] - hj) @ R; q = np.r_[q, b[b[:, 2] > .02]]  # the forehead too: the cord crosses it
        for d in (0, .010): G = P.ring_band(q, np.array([0, .015, 0]), .083 + d, .085 + d, 2, 160, tilt=(0, -.30)).mean(1); a = P.tube(G @ R.T + hj, .0062, 10, flute=.14, turns=80); o.append(F.obj("cord", F.mesh("cord", a[0] * U, a[1]), m["cord"]))
        return o
    def behind(self, X, pose):
        """Cloth stays between the body and the block he hugs. On his hip the block faces inwards, and this would flatten his chest."""
        if pose != "idle": return X
        F0 = frame(*self.c[pose]); o = F0(np.zeros((1, 3)))[0]; B = F0(np.eye(3)) - o; L = (X - o) @ B.T; out = np.hypot(*np.maximum(np.abs(L[:, :2]) - (.140, .118), 0).T); lim = -.034 + 2.5 * out; d = np.maximum(L[:, 2] - lim, 0) * (out < .06); return X - (d[:, None] * B[2])
    def things(self, pose): v, f = socket_block(); return [("socket", frame(*self.c[pose])(v), f, None, "silver")]
    def hairs(self, pose, h):
        S, _ = self.grow(h, lambda c, q: beard(c, .9, .012), 5200, lambda c, r: r.uniform(.0015, .0042, len(c)), lambda c, r: np.c_[c[:, 0] * 0, np.full(len(c), -.3), np.full(len(c), -1.)] + r.normal(0, .35, (len(c), 3)), n=4, out=.8, lift=.0003); T, _ = self.grow(h, scalp, 2600, .03, lambda c, r: np.c_[np.sign(c[:, 0]) * .2, np.full(len(c), .6), np.full(len(c), -.9)], 1, n=7, curl=(.002, 20), out=.25, shell=self.under(h, .004)); return [P.hair_object("stubble", [(S, .00005, .00003, .05)], self.m["hair"]), P.hair_object("hair", [(T, .00005, .00002, .0)], self.m["hair"])]


@person
class Huram(Man):
    """Broad bronze founder from Tyre. Bald, singed, proud of every ox."""
    id = "huram"; seed = 17; paint = str(OLD); tone = (.335, .175, .105); iris = (.10, .062, .028); eye_age = .6; dust = .05; sweat = .35; grime = .9
    spec = dict(sex=1, age=.80, muscle=.86, weight=.74, height=.5, metres=1.70, race=(.7, .05, .25), shape={"head/head-round": .45, "head/head-scale-horiz-incr": .25, "nose/nose-hump-incr": .55, "nose/nose-scale-vert-incr": .35, "nose/nose-scale-depth-incr": .45, "nose/nose-point-width-incr": .35, "cheek/*-cheek-bones-incr": .55, "cheek/*-cheek-volume-incr": .35, "forehead/forehead-scale-vert-incr": .25, "eyes/*-eye-bag-incr": .35, "eyes/*-eye-corner2-down": .15, "eyes/*-eye-height2-decr": .2, "neck/neck-scale-horiz-incr": .5, "mouth/mouth-scale-horiz-incr": .4, "mouth/mouth-lowerlip-volume-incr": .3, "ears/*-ear-lobe-incr": .6, "asym/asym-brown-1-r": .5, "asym/asym-nose-3-l": .5, "asym/asym-mouth-1-r": .4, "asym/asym-cheek-2-l": .4, "asym/asym-ear-1-l": .5})
    rest = dict(brow=.75, frown=.35, crow=.8, under=.6, nasolabial=.65, smile=.3, marionette=.2, bunny=.25, cheek=.3); look = dict(red=.8, spots=.75, dark_eyes=.3, pore=1.1, lip=(.255, .130, .088), scalp=.85)
    faces = {
        "idle": ({"mouthSmileLeft": .35, "mouthSmileRight": .45, "cheekSquint*": .3, "eyeSquint*": .2, "browOuterUp*": .15}, dict(crow=.4, smile=.3)),
        "talk": ({"jawOpen": .30, "mouthSmile*": .45, "browOuterUp*": .5, "browInnerUp": .35, "cheekSquint*": .35, "mouthUpperUp*": .25, "mouthLowerDown*": .3, "eyeWideRight": .15}, dict(brow=(.6, .6), crow=.6, nasolabial=.4, smile=.5)),
        "react": ({"jawOpen": .34, "mouthSmileLeft": .75, "mouthSmileRight": .9, "browOuterUp*": .8, "browInnerUp": .5, "cheekSquint*": .6, "eyeSquint*": .15, "mouthUpperUp*": .35, "eyeWide*": .2}, dict(brow=(.9, .9), crow=.9, nasolabial=.6, smile=.9, cheek=.5))}
    tunic = dict(half=.42, hem=.45, bottom=.36, sleeve=.60, cuff=.150, neck=.092, trim=.10); belt_z = 1.00; collar = -.06
    brow_kw = dict(count=170, length=.0045, thick=.0045, wild=.8, grey=.35, rad=.00006); hair_kw = dict(melanin=.80, redness=.45, grey=.34); web_hair_rgb = (.30, .25, .21)
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("L", 2.5, 9, 13, 2), 3); self.hand("R", (-.31, -.10, .84), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.31, -.10, .84), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state()
        # hammer resting in his open palm, chest out
        self.set(self.stand("L", 3, 9, 14, -5), 3, turn=5, tilt=4, nod=-2); y = self.chest(0, 1.08) - .17; self.hand("L", (.20, y - .02, 1.055), (-.90, -.30, .05), (0, .15, 1), self.SOFT, (.9, .4, -.6), fore=40); self.hand("R", (-.205, y - .03, 1.115), (.55, -.72, .10), (.70, .55, -.15), self.FIST, (-.9, .4, -.6), fore=5, thumb=(30, 34, 30), thumb_in=20, spread=0); s["idle"] = p.state()
        self.set(self.stand("L", 3, 9, 14, -4), 3, turn=-7, tilt=-5, nod=-3); self.hand("L", (.39, -.33, 1.17), (.35, -.80, .45), (-.10, -.35, .92), self.OPEN, (.8, .5, -.8), fore=45, spread=6); self.hand("R", (-.27, -.24, .93), (.10, -.95, -.25), (.95, .10, .1), self.FIST, (-.9, .5, -.3), thumb=(30, 34, 30), thumb_in=20, spread=0); s["talk"] = p.state()
        # behold: number seven
        self.set(self.stand("L", 3, 10, 14, -9), 0, turn=6, tilt=7, nod=-7, root=(0, .02, 0)); self.hand("L", (.60, -.26, 1.33), (.86, -.42, .25), (-.10, -.50, .86), self.OPEN, (.5, .6, -.8), fore=55, spread=7); self.hand("R", (-.58, -.30, 1.25), (-.80, -.52, .22), (.10, -.50, .86), self.OPEN, (-.5, .6, -.8), fore=55, spread=7); s["react"] = p.state(); return s
    def layers(self): return [self.apron(w0=.15, w1=.30, z1=.52)]
    def cloths(self): return dict(robe=P.cloth_mat("ppl_huram_tunic", "caban", (.33, .13, .075), dust=.5, stain=.5, through=.04), apron=self.leather("ppl_huram_apron", (.17, .085, .045), .8), bronze=metal_mat("ppl_armring", (.60, .36, .16), .26, .5), wood=P.flat_mat("ppl_handle", (.22, .125, .065), .55))
    def dress(self, pose, c, h):
        m = self.m; o = self.wear("tunic", c, pose, m["robe"], .0020, stitch=m["thread"]); o += self.wear("apron", c, pose, m["apron"], .0034, .010, None, stitch=m["thread"], low=(.2, 0.)) + self.sash(m["apron"], .034, 1, ("apron",), .0, .004) [:1] + self.apron_ties(c, pose) + self.feet(); return o
    def things(self, pose):
        o = []; p = self.p; a, b = p.joint("lowerarm01.R"), p.joint("wrist.R"); d = unit(b - a); c = a + (b - a) * .30; w = self.now["w"][:P.NBODY] if hasattr(self, "now") else p.deform(p.v0)[:P.NBODY]; t = (w - a) @ d; q = w[(np.abs(t - .30 * np.linalg.norm(b - a)) < .015) & (p.W[:P.NBODY, [p.ix["lowerarm01.R"], p.ix["lowerarm02.R"]]].sum(1) > .6)]; r = np.linalg.norm((q - c) - ((q - c) @ d)[:, None] * d, axis=1); c = q.mean(0); to = frame(c, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0), d); r = np.percentile(np.linalg.norm((q - c) - ((q - c) @ d)[:, None] * d, axis=1), 85) + .0045
        for k, z in enumerate((-.011, 0, .011)): t_ = np.linspace(0, 2 * np.pi, 90); v, f = P.tube(np.stack([np.cos(t_) * (r + (k == 1) * .0015), np.sin(t_) * (r + (k == 1) * .0015), z + .001 * np.sin(3 * t_ + k)], 1), .0052, 14); o.append(("ring", to(v), f, None, "bronze"))
        if pose != "react":
            g, al, n, x = self.grip("R", .080, .026); h, k = hammer((.022, .062), .32); to = frame(g, al, x if pose == "idle" else -x); o += [("handle", to(h[0]), h[1], None, "wood"), ("hammer", to(k[0]), k[1], None, "bronze")]
        return o
    def hairs(self, pose, h):
        # curls in rows, as Phoenician beards were dressed
        S, c = self.grow(h, lambda c, q: beard(c, 1.0, .0), 15000, lambda c, r: (.016 + .036 * smoothstep(-.055, -.10, c[:, 2])) * r.uniform(.8, 1.1, len(c)), lambda c, r: np.c_[c[:, 0] * 3, np.full(len(c), -.35), np.full(len(c), -1.)], n=16, clump=260, curl=(.0042, 95), frizz=.05, out=.45, grav=.3, lift=.0006); g = np.clip(.12 + .45 * np.exp(-((np.abs(c[:, 0]) - .012) / .022) ** 2) * smoothstep(-.055, -.085, c[:, 2]) + .3 * smoothstep(-.035, -.005, c[:, 2]), 0, 1)
        T, _ = self.grow(h, lambda c, q: scalp(c, q) * (c[:, 2] < .045) * (c[:, 1] > .05), 4200, .010, lambda c, r: np.c_[c[:, 0] * 0, np.full(len(c), .5), np.full(len(c), -.8)], 2, n=5, out=.4, frizz=.1); return [P.hair_object("beard", [(S, .000055, .00003, g)], self.m["hair"]), P.hair_object("stubble", [(T, .00005, .00003, .6)], self.m["hair"])]


@person
class Ithamar(Man):
    """The keeper of the lists. Thin, exact, and one potsherd short."""
    id = "ithamar"; thatch = .85; seed = 23; paint = str(YOUNG); tone = (.41, .235, .145); iris = (.065, .030, .013); eye_age = .25; grime = .15
    spec = dict(sex=1, age=.56, muscle=.40, weight=.30, height=.6, metres=1.71, race=(.75, .0, .25), shape={"head/head-rectangular": .40, "head/head-fat-decr": .55, "head/head-scale-vert-incr": .25, "nose/nose-scale-vert-incr": .5, "nose/nose-hump-incr": .45, "nose/nose-scale-horiz-decr": .35, "nose/nose-point-down": .25, "cheek/*-cheek-bones-incr": .4, "cheek/*-cheek-volume-decr": .5, "eyes/*-eye-scale-incr": .2, "eyes/*-eye-bag-incr": .25, "eyes/*-eye-trans-in": .2, "mouth/mouth-scale-horiz-decr": .2, "neck/neck-scale-horiz-decr": .2, "ears/*-ear-wing-incr": .5, "chin/chin-width-decr": .2, "asym/asym-brown-2-l": .4, "asym/asym-nose-1-l": .4, "asym/asym-eye-3-r": .3, "asym/asym-mouth-1-l": .3})
    rest = dict(brow=.25, frown=.45, crow=.15, under=.4, nasolabial=.25); look = dict(red=.45, spots=.3, dark_eyes=.55, pore=.8, lip=(.30, .155, .108))
    faces = {
        "idle": ({"browDown*": .3, "eyeSquint*": .25, "mouthPressLeft": .4, "mouthPressRight": .25, "mouthLeft": .12}, dict(frown=.4)),
        "talk": ({"jawOpen": .16, "browInnerUp": .3, "browOuterUp*": .45, "mouthUpperUp*": .2, "mouthLowerDown*": .25, "mouthPucker": .15, "eyeWide*": .15}, dict(brow=(.5, .4), frown=.2)),
        "react": ({"jawOpen": .26, "browInnerUp": 1.0, "browOuterUpLeft": .5, "browOuterUpRight": .35, "eyeWide*": .95, "mouthStretch*": .4, "mouthFrown*": .3, "mouthLowerDown*": .25}, dict(brow=(1.1, .6), frown=.35, marionette=.2))}
    tunic = dict(half=.36, hem=.42, bottom=.10, sleeve=.66, cuff=.125, neck=.078, trim=.13); belt_z = 1.04; collar = -.05
    brow_kw = dict(count=420, thick=.0033); hair_kw = dict(melanin=.90, redness=.30, grey=.0); sandals = False; sole = 0.0
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("R", 2, 6, 10, 3), 4); self.hand("R", (-.25, -.12, .88), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.25, -.12, .88), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state(); L = lambda z=1.10: self.hand("L", (.115, -.300, z), (-.72, -.66, .10), (-.05, .18, .98), self.SOFT, (.85, .35, -.8), fore=50)
        self.set(self.stand("R", 2, 6, 10, 4), 8, turn=5, tilt=3, nod=1); L(); self.hand("R", (-.105, -.335, 1.225), (.86, -.25, -.42), (.30, .25, -.92), self.POINT, (-.85, .3, -.7), fore=0, thumb=(26, 30, 24), thumb_in=18); s["idle"] = p.state()
        self.set(self.stand("R", 2, 6, 10, 2), 5, turn=-6, tilt=-4, nod=-1); L(1.09); self.hand("R", (-.245, -.290, 1.285), (-.10, -.30, .95), (.55, -.80, -.15), self.POINT, (-.8, .3, -.9), fore=20, thumb=(28, 34, 26), thumb_in=20); s["talk"] = p.state()
        # one is missing
        self.set(self.stand("R", 1, 6, 10, 7), 13, turn=9, tilt=4, nod=10); L(1.10); h = p.joint("head"); self.hand("R", (h[0] - .125, h[1] - .085, h[2] - .055), (.10, .18, .97), (.93, .32, -.10), self.FLAT, (-.9, -.2, -.6), fore=10, spread=6); s["react"] = p.state(); g, al, n, x = self.grip("L", .100, .035); self.gaze = {"react": g + [0, -.35, -.05]}; return s  # he looks past the sherds in his hand, or the lids would hide his eyes
    def cloths(self):
        m = dict(robe=P.cloth_mat("ppl_ithamar_tunic", "rough_linen", (.72, .655, .53), size=.27, dust=.35, stain=.15, through=.14), sash=P.cloth_mat("ppl_ithamar_sash", "rough_linen", (.66, .58, .44), stripes=((.006, .011, (.05, .085, .30)), (.014, .018, (.34, .03, .045))), dust=0, through=.05), reed=P.flat_mat("ppl_reed", (.42, .29, .14), .55), nib=P.flat_mat("ppl_nib", (.03, .024, .02), .6))
        for i in range(5): m[f"sherd{i}"] = ink_mat(f"ppl_sherd{i}", ink(PACK / f"ink{i}.png", i), ((.42, .21, .12), (.46, .28, .17), (.36, .19, .12), (.50, .33, .21), (.40, .23, .15))[i])
        return m
    def dress(self, pose, c, h): m = self.m; return self.wear("tunic", c, pose, m["robe"], .0013, stitch=m["thread"], low=(.35, 0)) + self.sash(m["sash"], .060, 5) + self.feet()
    def things(self, pose):
        g, al, n, x = self.grip("L", .100, .030); o = []; r = np.random.default_rng(4); z = 0
        for i in range(4 if pose == "react" else 5):
            v, f, uv = sherd(20 + i, .052 + .004 * r.random()); t = unit(n + r.normal(0, .05, 3)); up = np.array([0, 0, 1.]); t = unit(t * .5 + up * .5); o.append((f"sherd{i}", frame(g + t * (.010 + z) + r.normal(0, .004, 3) * [1, 1, 0], np.array([1, 0, 0]) + r.normal(0, .35, 3), t)(v), f, uv, f"sherd{i}")); z += .0105
        i = self.p.ix["head"]; e = self.p.H[i]; E = self.p.v0; a = np.array([-.0745, .030, .030]); b = np.array([-.0790, .150, .012]); Q = lambda q: self.p.h[i] + self.p.R[i] @ (np.array([0, self.p.eye["L"][1], self.p.eye["L"][2]]) + q - e); v, f = P.tube(np.array([Q(a + (b - a) * t) for t in np.linspace(0, 1, 12)]), .0034, 12); o.append(("reed", v, f, None, "reed")); v, f = P.tube(np.array([Q(a + (a - b) * t) for t in (0, .05, .10, .13)]), [.0033, .0030, .0018, .0006], 12); o.append(("nib", v, f, None, "nib")); return o
    def hairs(self, pose, h):
        S, _ = self.grow(h, lambda c, q: beard(c, .95, .006), 14000, lambda c, r: (.006 + .012 * smoothstep(-.06, -.10, c[:, 2])) * r.uniform(.7, 1.1, len(c)), lambda c, r: np.c_[c[:, 0] * 2, np.full(len(c), -.3), np.full(len(c), -1.)], n=8, clump=14, curl=(.0011, 50), frizz=.10, out=.35); return [P.hair_object("beard", [(S, .000045, .00002, .0)], self.m["hair"])] + self.curls(h, 15000, .055)


@person
class Solomon(Man):
    """Thirty, a king, and enjoying a private thought."""
    id = "solomon"; web_hair = 2600; thatch = .85; chin = {"react": 10}; seed = 31; paint = str(YOUNG); tone = (.375, .205, .122); iris = (.085, .042, .017); eye_age = .2; grime = .03
    spec = dict(sex=1, age=.57, muscle=.55, weight=.50, height=.6, metres=1.74, race=(.8, .05, .15), shape={"head/head-oval": .35, "nose/nose-hump-incr": .30, "nose/nose-scale-depth-incr": .25, "nose/nose-scale-vert-incr": .2, "nose/nose-curve-convex": .3, "cheek/*-cheek-bones-incr": .45, "eyes/*-eye-corner2-down": .2, "eyes/*-eye-eyefold-down": .25, "eyebrows/eyebrows-trans-down": .2, "mouth/mouth-lowerlip-volume-incr": .35, "mouth/mouth-upperlip-volume-incr": .15, "forehead/forehead-trans-backward": .15, "asym/asym-brown-1-r": .45, "asym/asym-nose-4-l": .35, "asym/asym-mouth-2-r": .5, "asym/asym-eye-1-l": .3, "asym/asym-jaw-1-l": .3})
    rest = dict(brow=.2, frown=.2, crow=.25, under=.35, nasolabial=.3); look = dict(red=.4, spots=.25, dark_eyes=.5, pore=.8, lip=(.275, .135, .092))
    faces = {
        "idle": ({"browInnerUp": .15, "eyeSquint*": .15, "mouthSmileRight": .18, "mouthPress*": .15, "eyeBlink*": .1}, dict(frown=.1)),
        "talk": ({"jawOpen": .14, "browOuterUpRight": .35, "browInnerUp": .2, "mouthSmileRight": .25, "mouthLowerDown*": .25, "mouthUpperUp*": .15, "eyeSquint*": .15}, dict(brow=(.3, .4), crow=.15)),
        "react": ({"mouthSmileRight": .70, "mouthSmileLeft": .22, "mouthDimpleRight": .6, "cheekSquintRight": .5, "cheekSquintLeft": .2, "eyeSquint*": .35, "browOuterUpRight": .3, "eyeBlink*": .08}, dict(crow=.5, smile=.5, nasolabial=.25))}
    tunic = dict(half=.40, hem=.46, bottom=.045, sleeve=.72, cuff=.150, neck=.076, trim=.13); belt_z = 1.05; collar = -.05
    brow_kw = dict(count=480, thick=.0036, wild=.2); hair_kw = dict(melanin=.93, redness=.35, grey=.0)
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("L", 3, 6, 13, 0), 2); self.hand("R", (-.27, -.12, .88), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.27, -.12, .88), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state(); L = lambda: self.hand("L", (.085, self.chest(.08, 1.08) - .075, 1.075), (-.93, -.10, .12), (.05, .95, -.2), self.SOFT, (.85, .4, -.7), fore=10)
        self.set(self.stand("L", 3.5, 6, 14, -1), 3, turn=5, tilt=3, nod=2); L(); self.hand("R", (-.245, -.13, .90), (.15, -.35, -.92), (.90, .25, .1), self.SOFT, (-.8, .6, 0)); s["idle"] = p.state()
        self.set(self.stand("L", 3.5, 6, 14, 0), 4, turn=-6, tilt=-4, nod=-1); L(); self.hand("R", (-.265, -.345, 1.115), (-.10, -.92, .28), (.55, -.10, .82), self.OPEN, (-.8, .5, -.8), fore=35, spread=3); s["talk"] = p.state()
        self.set(self.stand("L", 3.5, 6, 14, 1), 7, turn=8, tilt=7, nod=5); L(); h = p.joint("head"); self.hand("R", (-.070, h[1] - .150, h[2] - .208), (.30, .10, .94), (.10, .97, -.20), [(10, 24, 14), (52, 74, 38), (62, 80, 42), (68, 80, 42)], (-.7, .2, -1), fore=10, thumb=(14, 14, 10), thumb_in=6); s["react"] = p.state(); return s
    def layers(self): return [self.mantle()]
    def mantle(self, cell=.016):
        """The outer cloth: hung over the left shoulder, front and back, open on the right."""
        p = self.p; p.set_state(self.st["wrap"]); sh = p.joint("upperarm01.L"); w = np.arange(-.176, .1761, cell); t = np.arange(-.82, 1.0001, cell); W, T = np.meshgrid(w, t, indexing="ij"); flat = np.stack([W, T, 0 * W], -1).reshape(-1, 3); top = sh[2] + .10; a = np.abs(T) - .05; X = np.stack([sh[0] - .005 + W * .55, sh[1] + np.sign(T) * np.minimum(np.abs(T), .05 + np.maximum(a, 0) * .42) * 1.0 + .005, top - np.maximum(a, 0) * .90 - W * .18 * (W > 0)], -1).reshape(-1, 3); X[:, 2] = np.maximum(X[:, 2], .25); n = len(t); i = np.arange(len(w) * n).reshape(len(w), n); f = i[:-1, :-1].ravel(); f = np.stack([f, f + n, f + n + 1, f + 1], 1); j0 = int(np.abs(t).argmin()); pins = {}
        for k in (2, 7, 12): q = X[i[k, j0]]; V = p.deform(p.v0)[:P.NBODY]; z = V[np.hypot(V[:, 0] - q[0], V[:, 1] - q[1]) < .02][:, 2].max(); pins[int(i[k, j0])] = ("clavicle.L", np.array([q[0], q[1], z + .022]))
        return dict(name="mantle", X=X, flat=flat, f=f, uv=flat[f].reshape(-1, 3)[:, :2], pins=pins, bend=5e-5, gap=.013, mass=1.3, noarms=False)
    def cloths(self):
        pur = (.16, .018, .085); return dict(robe=P.cloth_mat("ppl_solomon_robe", "rough_linen", (.74, .68, .56), size=.24, stripes=((.004, .034, pur), (.040, .044, (.50, .30, .08))), dust=.1, stain=.05, through=.12), mantle=P.cloth_mat("ppl_solomon_mantle", "caban", (.105, .022, .062), size=.30, stripes=((.006, .010, (.62, .40, .12)), (.016, .040, (.050, .012, .040)), (.046, .050, (.62, .40, .12))), dust=.08, stain=.1, through=.03, sheen=.3), sash=P.cloth_mat("ppl_solomon_sash", "rough_linen", (.13, .018, .075), stripes=((.004, .008, (.60, .38, .10)),), dust=0, through=.03), goldband=metal_mat("ppl_goldband", (.92, .62, .22), .22, .25))
    def dress(self, pose, c, h):
        m = self.m; o = self.wear("tunic", c, pose, m["robe"], .0013, stitch=m["thread"], low=(.2, 0)) + self.sash(m["sash"], .062, 6); b = self.sheet["tunic"]; o += self.wear("mantle", c, pose, m["mantle"], .0020, .006, (b[0], b[1]), low=(.2, 0.)) + self.feet(); return o
    def things(self, pose):
        """A plain gold band laid over the hair."""
        p = self.p; i = p.ix["head"]; R = p.R[i]; w = self.now["v"] if hasattr(self, "now") else p.deform(p.v0)[:P.NBODY]; o0 = p.joint("head"); L = (w - o0) @ R; e = (p.eye["L"] + p.eye["R"]) / 2 - p.H[i]; q = L[(L[:, 2] > e[2] + .02)]; z = e[2] + .058; G = P.ring_band(q, np.array([0, e[1] + .085, 0]), z - .0065, z + .0065, 7, 240, .0055, tilt=(0, -.16)); G = G + unit((G - G.mean((0, 1))) * [1, 1, 0]) * (.0012 * np.cos(np.linspace(-1.5, 1.5, 7)))[None, :, None]; v, f, _ = P.ribbon(G, .0018); return [("band", v @ R.T + o0, f, None, "goldband")]
    def hairs(self, pose, h):
        S, _ = self.grow(h, lambda c, q: beard(c, 1.0, .004), 16000, lambda c, r: (.008 + .022 * smoothstep(-.06, -.105, c[:, 2])) * r.uniform(.75, 1.1, len(c)), lambda c, r: np.c_[c[:, 0] * 2, np.full(len(c), -.3), np.full(len(c), -1.)], n=10, clump=40, curl=(.0018, 60), frizz=.06, out=.35); return [P.hair_object("beard", [(S, .000045, .00002, .0)], self.m["hair"])] + self.curls(h, 21000, .115, long=True)


@person
class Bezalel(Man):
    """Master of the works. One eyebrow does most of the talking."""
    id = "bezalel"; thatch = .85; hairline = .012; seed = 41; paint = str(MID); tone = (.35, .185, .108); iris = (.05, .024, .011); eye_age = .45; dust = .05; grime = .8
    spec = dict(sex=1, age=.70, muscle=.80, weight=.50, height=.55, metres=1.72, race=(.65, .10, .25), shape={"head/head-diamond": .35, "head/head-fat-decr": .2, "nose/nose-hump-incr": .7, "nose/nose-scale-depth-incr": .5, "nose/nose-width2-incr": .3, "nose/nose-point-down": .3, "cheek/*-cheek-bones-incr": .6, "cheek/*-cheek-volume-decr": .25, "eyebrows/eyebrows-trans-forward": .4, "eyes/*-eye-trans-in": .15, "eyes/*-eye-push1-in": .2, "eyes/*-eye-bag-incr": .3, "chin/chin-prominent-incr": .2, "mouth/mouth-upperlip-height-decr": .2, "asym/asym-brown-1-l": .6, "asym/asym-nose-2-r": .5, "asym/asym-jaw-2-r": .35, "asym/asym-eye-4-r": .35, "asym/asym-cheek-1-l": .4})
    rest = dict(brow=.6, frown=.65, crow=.6, under=.5, nasolabial=.5, marionette=.1); look = dict(red=.65, spots=.5, dark_eyes=.45, pore=1.05, lip=(.245, .122, .082))
    faces = {
        "idle": ({"browDown*": .25, "eyeSquint*": .3, "mouthSmileLeft": .15, "mouthPress*": .2}, dict(frown=.3, crow=.2)),
        "talk": ({"jawOpen": .15, "browDownRight": .2, "browOuterUpLeft": .5, "mouthLowerDown*": .25, "mouthUpperUp*": .15, "mouthSmileLeft": .2, "eyeSquint*": .15}, dict(brow=(.3, .6), frown=.2)),
        "react": ({"browOuterUpLeft": 1.0, "browInnerUp": .15, "browDownRight": .6, "eyeSquintRight": .45, "eyeWideLeft": .3, "mouthLeft": .2, "mouthSmileLeft": .35, "mouthPress*": .3, "mouthDimpleLeft": .4}, dict(brow=(.4, 1.1), frown=.4, crow=.3))}
    tunic = dict(half=.40, hem=.43, bottom=.40, sleeve=.56, cuff=.140, neck=.084, trim=.10); belt_z = 1.02; collar = -.05
    brow_kw = dict(count=640, thick=.0048, wild=.3, length=.0100, grey=.12); hair_kw = dict(melanin=.86, redness=.35, grey=.16)
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("L", 2.5, 8, 13, 2), 3); self.hand("R", (-.29, -.10, .86), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.29, -.10, .86), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state()
        # turns a gold loop in his fingers, hammer at rest
        self.set(self.stand("L", 3, 8, 14, 3), 9, turn=4, tilt=3, nod=2); self.hand("L", (.115, -.325, 1.165), (-.62, -.50, .60), (-.50, .40, .76), self.PINCH, (.85, .35, -.8), fore=30, thumb=(22, 26, 18), thumb_in=16); self.hand("R", (-.225, -.255, .985), (.30, -.92, -.15), (.90, .32, .05), self.FIST, (-.9, .5, -.4), thumb=(30, 34, 30), thumb_in=20, spread=0); s["idle"] = p.state()
        self.set(self.stand("L", 3, 8, 14, 1), 5, turn=-5, tilt=-3, nod=0); self.hand("L", (.275, -.335, 1.120), (.05, -.92, .32), (-.55, -.05, .82), self.OPEN, (.8, .5, -.8), fore=35, spread=3); self.hand("R", (-.235, -.245, .965), (.25, -.93, -.20), (.92, .30, .05), self.FIST, (-.9, .5, -.4), thumb=(30, 34, 30), thumb_in=20, spread=0); s["talk"] = p.state()
        # arms folded, one brow does the work
        self.set(self.stand("L", 4, 8, 15, -3), 6, turn=7, tilt=8, nod=5); y = self.chest(0, 1.18); self.hand("L", (-.075, y - .085, 1.165), (-.90, .28, .22), (.10, .95, .0), self.WRAP, (.95, .1, -.75), fore=0); self.hand("R", (.055, y - .150, 1.205), (.90, .30, .16), (-.05, .95, -.1), self.WRAP, (-.95, .1, -.75), fore=0); s["react"] = p.state(); return s
    def layers(self): return [self.apron(w0=.14, w1=.28, z1=.50)]
    def cloths(self): return dict(robe=P.cloth_mat("ppl_bezalel_tunic", "rough_linen", (.45, .35, .225), dust=.4, stain=.5, through=.06), apron=self.leather("ppl_bezalel_apron", (.25, .135, .068), 1.0), gold=metal_mat("ppl_goldwork", (.92, .62, .22), .20, .1), iron=metal_mat("ppl_hammerhead", (.50, .31, .15), .34, .7), wood=P.flat_mat("ppl_handle", (.22, .125, .065), .55))
    def dress(self, pose, c, h):
        m = self.m; o = self.wear("tunic", c, pose, m["robe"], .0018, stitch=m["thread"]); return o + self.wear("apron", c, pose, m["apron"], .0032, .010, None, stitch=m["thread"], low=(.2, 0.)) + self.sash(m["apron"], .030, 1, ("apron",), .0, .004)[:1] + self.apron_ties(c, pose) + self.feet()
    def things(self, pose):
        o = []; h, k = hammer((.0125, .048), .25)
        if pose == "react": V = self.sheet["apron"][0] if hasattr(self, "sheet") else None; z = self.belt_z + .0; to = frame(np.array([-.135, (self.chest(-.13, z) if V is None else self.outside(np.array([[-.135, 0, z]]), .018, ("apron",))[0]), z - .015]), (1, 0, .1), (.08, 0, 1))
        else: g, al, n, x = self.grip("R", .080, .026); to = frame(g, al, x)
        o += [("handle", to(h[0]), h[1], None, "wood"), ("hammer", to(k[0]), k[1], None, "iron")]
        if pose == "idle": p = self.p; c = (p.joint("finger1-3.L", True) + p.joint("finger2-3.L", True)) / 2; t = np.linspace(0, 2 * np.pi, 60); v, f = P.tube(np.stack([np.cos(t) * .015, np.sin(t) * .015, 0 * t], 1), .0022, 12); o.append(("loop", frame(c + [0, 0, .014], (1, 0, 0), (.3, -.9, .1))(v), f, None, "gold"))
        return o
    def hairs(self, pose, h):
        S, c = self.grow(h, lambda c, q: beard(c, 1.0, .0), 17000, lambda c, r: (.012 + .042 * smoothstep(-.06, -.105, c[:, 2])) * r.uniform(.7, 1.15, len(c)), lambda c, r: np.c_[c[:, 0] * 2, np.full(len(c), -.35), np.full(len(c), -1.)], n=12, clump=34, curl=(.0024, 45), frizz=.14, out=.35, grav=.2); g = np.clip(.05 + .5 * np.exp(-((np.abs(c[:, 0]) - .014) / .016) ** 2) * (c[:, 2] < -.07), 0, 1); r = np.random.default_rng(6); k = r.choice(len(S), 420, replace=False); X = S[k, r.integers(3, S.shape[1], 420)] + r.normal(0, .0002, (420, 3)); a = np.array([(1, 0, 0), (-.4, .9, 0), (-.5, -.8, .3)]); v = (X[:, None] + np.einsum("ij,njk->nik", a, np.array([np.linalg.qr(r.normal(size=(3, 3)))[0] for _ in range(420)])) * r.uniform(.00022, .00050, (420, 1, 1))).reshape(-1, 3); f = np.arange(len(v)).reshape(-1, 3); f = np.c_[f, f[:, 2]]
        return [P.hair_object("beard", [(S, .00005, .000022, g)], self.m["hair"]), F.obj("golddust", F.mesh("golddust", v * U, f[:, :3]), self.m["gold"])] + self.curls(h, 15000, .050, back=.012)


@person
class Lamps(Man):
    """Forty years of wicks and still pleased with each one."""
    id = "lamps"; seed = 53; paint = str(P.SK / "onlytheghosts_old_eurasian_male/old_eurasian_male_diffuse.png"); tone = (.43, .265, .175); iris = (.12, .085, .050); eye_age = .95; grime = .5
    spec = dict(sex=1, age=.97, muscle=.35, weight=.42, height=.45, metres=1.66, race=(.75, .0, .25), shape={"head/head-fat-decr": .25, "head/head-invertedtriangular": .25, "nose/nose-scale-vert-incr": .4, "nose/nose-scale-horiz-incr": .45, "nose/nose-point-width-incr": .5, "nose/nose-hump-incr": .35, "cheek/*-cheek-bones-incr": .5, "cheek/*-cheek-volume-decr": .3, "eyes/*-eye-eyefold-down": .5, "eyes/*-eye-bag-incr": .7, "eyes/*-eye-corner2-down": .3, "ears/*-ear-scale-incr": .6, "ears/*-ear-lobe-incr": .8, "forehead/forehead-scale-vert-incr": .3, "asym/asym-brown-2-r": .5, "asym/asym-nose-1-l": .5, "asym/asym-eye-4-l": .4, "asym/asym-jaw-1-l": .4})
    rest = dict(brow=.95, frown=.3, crow=1.0, under=1.0, nasolabial=.8, smile=.5, cheek=.9, lip=.4, bunny=.3); look = dict(red=.6, spots=1.0, dark_eyes=.35, pore=.9, lip=(.29, .14, .11))
    faces = {
        "idle": ({"mouthSmile*": .3, "browInnerUp": .3, "cheekSquint*": .25, "eyeSquint*": .15}, dict(brow=.4, crow=.3)),
        "talk": ({"jawOpen": .2, "browInnerUp": .5, "browOuterUpRight": .4, "mouthSmile*": .3, "mouthLowerDown*": .25, "eyeSquintLeft": .3}, dict(brow=(.7, .5), crow=.4, nasolabial=.3)),
        "react": ({"jawOpen": .28, "mouthSmileLeft": .9, "mouthSmileRight": .75, "browOuterUp*": .75, "browInnerUp": .55, "cheekSquint*": .6, "eyeWide*": .25, "mouthUpperUp*": .25}, dict(brow=(1.0, .9), crow=.9, nasolabial=.6, smile=.9))}
    tunic = dict(half=.36, hem=.42, bottom=.06, sleeve=.66, cuff=.135, neck=.076, trim=.13); belt_z = 1.00; collar = -.05; bare = (("lowerarm01", "lowerarm02"), ("lowerleg02",))
    brow_kw = dict(count=360, thick=.0046, wild=.6, length=.0135, grey=.95, rad=.00005); hair_kw = dict(melanin=.35, redness=.2, grey=.92); lash = .8; sandals = False; sole = 0.0; web_hair_rgb = (.74, .71, .66)
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("R", 2, 6, 12, 7), 8); self.hand("R", (-.25, -.14, .84), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.25, -.14, .84), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state(); L = lambda z=1.02: self.hand("L", (.150, -.285, z), (-.55, -.80, .12), (-.80, .52, .25), self.WRAP, (.85, .4, -.7), fore=15, thumb=(20, 26, 22), thumb_in=16)
        self.set(self.stand("R", 2.5, 6, 12, 8), 9, turn=4, tilt=5, nod=-2); L(); self.hand("R", (-.150, -.310, 1.075), (.50, -.80, .28), (.80, .50, .05), self.PINCH, (-.85, .4, -.8), fore=10, thumb=(22, 28, 20), thumb_in=18); s["idle"] = p.state()
        self.set(self.stand("R", 2.5, 6, 12, 6), 6, turn=-6, tilt=-6, nod=-3); L(); self.hand("R", (-.240, -.340, 1.210), (.05, -.75, .65), (.85, -.10, .20), self.PINCH, (-.85, .4, -.8), fore=10, thumb=(22, 28, 20), thumb_in=18); s["talk"] = p.state()
        # the perfect wick, held up for all to see
        self.set(self.stand("R", 3, 6, 12, -1), 2, turn=5, tilt=7, nod=-5); L(1.01); self.hand("R", (-.270, -.300, 1.460), (.18, -.35, .92), (.80, -.35, -.20), self.PINCH, (-.9, .1, -.7), fore=10, thumb=(22, 28, 20), thumb_in=18); s["react"] = p.state(); return s
    def cloths(self): lin = dict(size=.27, stain=.10); return dict(robe=P.cloth_mat("ppl_lamps_tunic", "rough_linen", (.74, .68, .56), dust=.12, through=.14, **lin), sash=P.cloth_mat("ppl_lamps_sash", "rough_linen", (.66, .58, .44), stripes=((.005, .011, (.05, .085, .30)), (.013, .017, (.22, .02, .13)), (.019, .022, (.36, .03, .04))), dust=0, through=.05), cap=P.cloth_mat("ppl_lamps_cap", "rough_linen", (.75, .69, .575), dust=.05, through=.10, **lin), clay=P.flat_mat("ppl_clay", (.42, .24, .145), .7, bump=.002), gold=metal_mat("ppl_tongs", (.92, .62, .22), .20, .1), wick=P.flat_mat("ppl_wick", (.62, .55, .42), .9, bump=.006), soot=P.flat_mat("ppl_soot", (.02, .017, .015), .95))
    def dress(self, pose, c, h): m = self.m; return self.wear("tunic", c, pose, m["robe"], .0013, stitch=m["thread"], low=(.2, 0)) + self.sash(m["sash"], .062, 5, tails=.52) + self.cap(h, m["cap"]) + self.feet()
    def things(self, pose):
        g, al, n, x = self.grip("L", .078, .046); o = []; v, f = flask(); up = unit(x * .35 + np.array([0, 0, 1.])); o.append(("flask", frame(g - up * .062, al, up)(v), f, None, "clay")); p = self.p; c = (p.joint("finger1-3.R", True) + p.joint("finger2-3.R", True)) / 2; w = p.joint("wrist.R"); d = unit(unit(c - w) + (np.array([0, 0, .9]) if pose == "react" else np.array([.1, -.3, .25]))); v, f = tongs(); to = frame(c - d * .075, x, d); o.append(("tongs", to(v), f, None, "gold")); t = np.linspace(0, 1, 30); q = np.stack([.006 * np.sin(t * 5), .004 * np.sin(t * 7 + 1), .184 + (t - .25) * .055], 1); v, f = P.tube(to(q), .0030 * (1 - .3 * t), 9, flute=.22, turns=130); o.append(("wick", v, f, None, "wick")); v, f = P.tube(to(q[-7:]), np.linspace(.0024, .0030, 7), 9, flute=.3, turns=130); o.append(("soot", v, f, None, "soot")); return o
    def hairs(self, pose, h):
        S, c = self.grow(h, lambda c, q: beard(c, 1.0, -.004), 17000, lambda c, r: (.018 + .085 * smoothstep(-.05, -.105, c[:, 2])) * r.uniform(.6, 1.15, len(c)), lambda c, r: np.c_[c[:, 0] * 2.5, np.full(len(c), -.40), np.full(len(c), -1.)], n=16, clump=30, curl=(.0036, 22), frizz=.16, out=.35, grav=.35); T, _ = self.grow(h, lambda c, q: scalp(c, q) * (c[:, 2] < .05), 3400, .035, lambda c, r: np.c_[np.sign(c[:, 0]) * .25, np.full(len(c), .5), np.full(len(c), -.9)], 3, n=8, curl=(.003, 25), out=.3); return [P.hair_object("beard", [(S, .000048, .00002, .9)], self.m["hair"]), P.hair_object("hair", [(T, .000045, .00002, .9)], self.m["hair"])]


@person
class Oholiab(Man):
    """Weaver and dyer. Round, soft hearted, blue to the wrists."""
    id = "oholiab"; thatch = .85; hairline = .018; seed = 61; paint = str(MID); tone = (.40, .225, .14); iris = (.07, .035, .015); eye_age = .4; grime = .1
    spec = dict(sex=1, age=.67, muscle=.35, weight=.97, height=.42, metres=1.66, race=(.75, .05, .2), shape={"head/head-round": .6, "head/head-fat-incr": .8, "nose/nose-scale-vert-decr": .15, "nose/nose-point-width-incr": .5, "nose/nose-width3-incr": .4, "cheek/*-cheek-volume-incr": .7, "neck/neck-double-incr": .8, "eyes/*-eye-bag-incr": .2, "eyes/*-eye-corner2-down": .3, "mouth/mouth-lowerlip-volume-incr": .45, "mouth/mouth-scale-horiz-decr": .1, "chin/chin-height-decr": .3, "stomach/stomach-pregnant-incr": .35, "asym/asym-brown-1-l": .4, "asym/asym-nose-3-r": .4, "asym/asym-mouth-1-l": .4, "asym/asym-cheek-2-r": .4})
    rest = dict(brow=.45, frown=.2, crow=.5, under=.4, nasolabial=.6, smile=.2); look = dict(red=.85, spots=.35, dark_eyes=.3, pore=1.0, lip=(.30, .150, .105))
    faces = {
        "idle": ({"mouthSmileLeft": .3, "mouthSmileRight": .4, "cheekSquint*": .3, "browInnerUp": .35}, dict(crow=.3, brow=.3)),
        "talk": ({"jawOpen": .22, "browInnerUp": .6, "browOuterUp*": .3, "mouthSmile*": .25, "mouthLowerDown*": .3, "mouthUpperUp*": .15}, dict(brow=(.6, .3), crow=.2)),
        "react": ({"jawOpen": .24, "browInnerUp": 1.0, "browOuterUpRight": .2, "eyeBlink*": .22, "cheekSquint*": .35, "mouthFrown*": .3, "mouthStretch*": .25, "mouthPucker": .1, "mouthUpperUp*": .15}, dict(brow=(1.0, .3), frown=.6, nasolabial=.3))}
    tunic = dict(half=.45, hem=.50, bottom=.16, sleeve=.62, cuff=.155, neck=.084, trim=.13); belt_z = .98; collar = -.055; ease = 1.04
    brow_kw = dict(count=460, thick=.0038); hair_kw = dict(melanin=.84, redness=.55, grey=.05)
    def hand_dye(self, col, U_, V_, n1, n2):
        """Blue to the wrists, with purple and scarlet where the fingers last dipped. Fades out along the forearm."""
        p = self.p; v = p.v0[:P.NBODY]; d = np.full(len(v), -1.0)
        for s in "LR": i, j = p.ix[f"wrist.{s}"], p.ix[f"finger3-1.{s}"]; a = unit(p.H[j] - p.H[i]); m = (v[:, 0] > 0) == (p.H[i][0] > 0); d[m] = ((v[m] - p.H[i]) @ a)
        d[p.W[:P.NBODY][:, [k for n, k in p.ix.items() if n.startswith(("wrist", "finger", "metacarpal", "lowerarm02"))]].sum(1) < .5] = -1.0
        r = P.uv_raster(np.repeat(d[:, None], 3, 1), p.f, p.ft, P.HANDS, col.shape[1], col.shape[0])[0][..., 0]; k = (smoothstep(-.02, .05, r + .020 * n1) * (.44 + .20 * n2 + .20 * n1) * (.7 + .6 * smoothstep(.05, .15, r))).clip(0, .85)[..., None]
        b, u, s = np.array([.030, .050, .26]), np.array([.16, .015, .15]), np.array([.36, .020, .035]); w1 = smoothstep(.10, .17, r + .02 * n1)[..., None]; w2 = (smoothstep(.6, 1.4, n1) * smoothstep(.08, .14, r))[..., None]; dye = (b * (1 - w1 * .6) + u * w1 * .6) * (1 - w2) + s * w2; tone = P.lum(col)[..., None] / max(float(np.median(P.lum(col))), 1e-4)
        return col * (1 - k) + k * dye * tone.clip(.4, 1.8)
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("L", 2, 9, 12, -2), 3); self.hand("R", (-.33, -.10, .82), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.33, -.10, .82), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state(); y = -.36
        # draws a thread out between two hands to look at the colour
        self.set(self.stand("L", 2.5, 9, 13, -4), 9, turn=-3, tilt=-5, nod=2); self.hand("R", (-.165, y, 1.115), (.60, -.45, .62), (.55, .70, .05), self.PINCH, (-.9, .3, -.7), fore=10, thumb=(24, 28, 20), thumb_in=18); self.hand("L", (.185, y, 1.150), (-.60, -.45, .62), (-.55, .70, .05), self.PINCH, (.9, .3, -.7), fore=10, thumb=(24, 28, 20), thumb_in=18); s["idle"] = p.state()
        self.set(self.stand("L", 3, 9, 13, -4), 4, turn=6, tilt=7, nod=-2); self.hand("R", (-.330, -.350, 1.185), (-.30, -.70, .62), (.30, -.35, .85), self.OPEN, (-.8, .5, -.8), fore=45, spread=7); self.hand("L", (.215, -.350, 1.060), (-.25, -.90, .25), (-.70, .10, .65), self.SOFT, (.85, .4, -.7), fore=20); s["talk"] = p.state()
        # a crooked stitch, straight to the heart
        self.set(self.stand("L", 3, 9, 13, -8), -2, turn=-6, tilt=-10, nod=-6, root=(0, .02, 0)); f = self.chest(.03, 1.21); self.hand("R", (-.085, f - .045, 1.175), (.90, .05, .36), (.05, 1, -.05), [(14, 22, 14), (18, 26, 16), (22, 30, 18), (26, 32, 18)], (-.9, .0, -.75), fore=0, spread=8); self.hand("L", (.400, -.300, 1.160), (.45, -.62, .62), (-.25, -.85, .35), self.OPEN, (.8, .5, -.8), fore=20, spread=9); s["react"] = p.state(); return s
    def cloths(self):
        b, u, r = (.045, .085, .32), (.17, .020, .12), (.38, .030, .035); return dict(robe=P.cloth_mat("ppl_oholiab_tunic", "caban", (.44, .33, .20), size=.30, stripes=((.010, .020, b), (.024, .030, u), (.034, .040, r)), dust=.35, stain=.3, through=.04), sash=P.cloth_mat("ppl_oholiab_sash", "rough_linen", (.09, .11, .24), stripes=((.004, .010, r),), dust=.05, through=.03), blue=P.flat_mat("ppl_yarn_b", b, .9, bump=.004), purple=P.flat_mat("ppl_yarn_p", u, .9, bump=.004), scarlet=P.flat_mat("ppl_yarn_s", r, .9, bump=.004))
    def dress(self, pose, c, h):
        m = self.m; o = self.wear("tunic", c, pose, m["robe"], .0024, stitch=m["thread"]) + self.sash(m["sash"], .070, 6, tails=.40) + self.feet(); V, Q, u, N, e = self.sheet["tunic"]; n1 = self.p.joint("neck01"); K = F.cKDTree(V); rg = np.random.default_rng(3)
        for i, k in enumerate(("blue", "scarlet", "purple", "blue", "scarlet")):   # skeins round the neck
            t = np.linspace(0, 2 * np.pi, 90); dr = .16 + .035 * i + rg.uniform(-.01, .01); q = np.stack([n1[0] + (.086 + .004 * i) * np.sin(t) + .006 * np.sin(3 * t + i), n1[1] + .02 + .080 * np.cos(t), n1[2] + .030 - dr * smoothstep(.2, -1, np.cos(t)) - .010 * i * (np.cos(t) > 0)], 1); fr = np.cos(t) < .1; q[fr, 1] = np.minimum(q[fr, 1], self.outside(q[fr], .006, k=8)); q = P.blur(np.r_[q[-8:], q, q[:8]], (2.2, 0))[8:-8]; d, j = K.query(q); s = ((q - V[j]) * N[j]).sum(1); q = q + N[j] * np.clip(.005 + .002 * (i % 3) - s, 0, .04)[:, None]; v, f = P.tube(q, .0030, 14, flute=.38, turns=170); o.append(F.obj("skein", F.mesh("skein", v * U, f), m[k]))
        return o
    def things(self, pose):
        if pose != "idle": return []
        p = self.p; a, b = [(p.joint(f"finger1-3.{s}", True) + p.joint(f"finger2-3.{s}", True)) / 2 for s in "RL"]; t = np.linspace(-.12, 1.14, 60); q = a + (b - a) * t[:, None] - np.array([0, 0, 1]) * (.030 * np.clip(1 - (2 * t - 1) ** 2, -1.5, 1))[:, None] * np.where((t < 0) | (t > 1), -1., 1.)[:, None] * np.where((t < 0) | (t > 1), -2.2, 1.)[:, None]; v, f = P.tube(F.smooth_path(q, 3), .0013, 8, flute=.2, turns=260); return [("strand", v, f, None, "scarlet")]
    def hairs(self, pose, h):
        S, _ = self.grow(h, lambda c, q: beard(c, 1.0, .002), 16000, lambda c, r: (.010 + .024 * smoothstep(-.06, -.105, c[:, 2])) * r.uniform(.7, 1.1, len(c)), lambda c, r: np.c_[c[:, 0] * 3, np.full(len(c), -.3), np.full(len(c), -1.)], n=12, clump=26, curl=(.0026, 70), frizz=.10, out=.45); return [P.hair_object("beard", [(S, .000048, .00002, .03)], self.m["hair"])] + self.curls(h, 17000, .060, amp=.0052, back=.018)


@person
class Trumpeter(Man):
    """Twenty, all elbows, first week on the steps."""
    id = "trumpeter"; thatch = .85; seed = 71; paint = str(YOUNG); tone = (.345, .185, .108); iris = (.055, .026, .012); eye_age = .05; grime = .1
    spec = dict(sex=1, age=.47, muscle=.32, weight=.22, height=.7, metres=1.75, race=(.6, .2, .2), shape={"head/head-oval": .2, "head/head-fat-decr": .35, "head/head-scale-vert-incr": .15, "nose/nose-scale-vert-incr": .35, "nose/nose-point-width-incr": .4, "nose/nose-hump-incr": .2, "ears/*-ear-wing-incr": .9, "ears/*-ear-scale-incr": .45, "eyes/*-eye-scale-incr": .25, "neck/neck-scale-vert-incr": .4, "neck/neck-scale-horiz-decr": .3, "chin/chin-prominent-decr": .3, "mouth/mouth-scale-horiz-incr": .3, "mouth/mouth-lowerlip-volume-incr": .3, "mouth/mouth-upperlip-volume-incr": .3, "asym/asym-brown-2-r": .3, "asym/asym-nose-1-r": .4, "asym/asym-ear-2-r": .5, "asym/asym-mouth-2-l": .4})
    rest = dict(brow=.05, under=.15, nasolabial=.1); look = dict(red=.6, spots=.15, dark_eyes=.35, pore=.9, lip=(.275, .135, .092))
    faces = {
        "idle": ({"mouthSmileLeft": .5, "mouthSmileRight": .3, "mouthStretch*": .35, "browInnerUp": .6, "eyeWide*": .2, "mouthUpperUp*": .3, "mouthLowerDown*": .15, "jawOpen": .04}, dict(brow=(.4, .1))),
        "talk": ({"jawOpen": .2, "browInnerUp": .7, "browOuterUp*": .4, "mouthSmileLeft": .3, "mouthStretchRight": .3, "mouthLowerDown*": .3, "mouthUpperUp*": .2, "eyeWide*": .25}, dict(brow=(.5, .3))),
        "react": ({"eyeBlinkLeft": .75, "eyeBlinkRight": .5, "eyeSquint*": .8, "cheekSquint*": .7, "browDown*": .5, "browInnerUp": .3, "mouthStretch*": .8, "noseSneer*": .5, "mouthUpperUp*": .4, "jawOpen": .05, "mouthLowerDown*": .4}, dict(crow=.6, bunny=.6, frown=.6, nasolabial=.4))}
    tunic = dict(half=.34, hem=.40, bottom=.09, sleeve=.62, cuff=.125, neck=.076, trim=.13); belt_z = 1.05; collar = -.05
    brow_kw = dict(count=380, thick=.0032); hair_kw = dict(melanin=.92, redness=.35, grey=.0); sandals = False; sole = 0.0
    def poses(self):
        p = self.p; s = {"dress": P.arms_out(p)}; self.st = s
        self.set(self.stand("L", 1.5, 4, 9, 2), 3); self.hand("R", (-.25, -.10, .88), (0, -.3, -1), (1, .2, 0), self.SOFT, (-.8, .5, 0)); self.hand("L", (.25, -.10, .88), (0, -.3, -1), (-1, .2, 0), self.SOFT, (.8, .5, 0)); s["wrap"] = p.state(); up = dict(clavicle_L=[("y", -5)], clavicle_R=[("y", 5)]); self.c = {}
        G = [(66, 82, 42), (70, 86, 44), (74, 86, 44), (78, 84, 44)]
        # stands to attention, trumpet upright, both hands tight on it
        self.set(self.stand("L", 1, 4, 7, 1, **up), 2, turn=4, tilt=-3, nod=-1); self.hand("R", (-.150, -.215, 1.020), (.62, -.70, .10), (.72, .66, 0), G, (-.9, .4, -.6), thumb=(30, 34, 30), thumb_in=20, spread=0); self.hand("L", (.065, -.275, 1.215), (-.85, -.45, .10), (-.42, .88, 0), G, (.9, .3, -.7), thumb=(30, 34, 30), thumb_in=20, spread=0); s["idle"] = p.state()
        self.set(self.stand("L", 2, 5, 10, 2, clavicle_R=[("y", 6)]), 5, turn=-7, tilt=6, nod=0); self.hand("L", (.150, -.245, 1.040), (-.55, -.80, .10), (-.80, .58, 0), G, (.9, .4, -.6), thumb=(30, 34, 30), thumb_in=20, spread=0); self.hand("R", (-.270, -.300, 1.180), (-.20, -.62, .72), (.40, -.75, .40), self.OPEN, (-.8, .4, -.9), fore=25, spread=6); s["talk"] = p.state()
        # the note that came in early
        self.set(self.stand("L", 1.5, 3, 12, 8, clavicle_L=[("y", -13)], clavicle_R=[("y", 13)]), 14, turn=9, tilt=-9, nod=2); self.hand("R", (-.105, -.270, 1.120), (.70, -.62, .20), (.62, .74, 0), G, (-.95, .2, -.5), thumb=(30, 34, 30), thumb_in=20, spread=0); self.hand("L", (.095, -.285, 1.235), (-.80, -.52, .15), (-.52, .82, 0), G, (.95, .2, -.5), thumb=(30, 34, 30), thumb_in=20, spread=0); s["react"] = p.state(); self.gaze = {"react": np.array([.25, -1.3, .5])}; return s
    def cloths(self): lin = dict(size=.27, stain=.08); return dict(robe=P.cloth_mat("ppl_trumpeter_tunic", "rough_linen", (.76, .70, .58), dust=.18, through=.15, **lin), sash=P.cloth_mat("ppl_trumpeter_sash", "rough_linen", (.68, .61, .48), stripes=((.005, .011, (.05, .085, .30)), (.014, .017, (.30, .03, .05))), dust=0, through=.05), cap=P.cloth_mat("ppl_trumpeter_cap", "rough_linen", (.76, .70, .59), dust=.05, through=.10, **lin), silver=metal_mat("ppl_trumpet", (.86, .83, .78), .17, .3))
    def dress(self, pose, c, h): m = self.m; return self.wear("tunic", c, pose, m["robe"], .0012, stitch=m["thread"], low=(.3, 0)) + self.sash(m["sash"], .058, 5) + self.cap(h, m["cap"]) + self.feet()
    def things(self, pose):
        gR, gL = self.grip("R", .080, .030), self.grip("L", .080, .030); v, f = trumpet()
        if pose == "talk": d = unit(gL[3] + np.array([.05, -.05, 1.6])); c = gL[0] - d * .50
        else: d = unit(gL[0] - gR[0]); d = unit(d + [0, -.0, .0]); c = gR[0] - d * .42
        return [("trumpet", frame(c, (1, 0, 0), d)(v), f, None, "silver")]
    def hairs(self, pose, h):
        S, _ = self.grow(h, lambda c, q: beard(c, .55, .010) * (.25 + .75 * ((c[:, 2] > -.066) & (np.abs(c[:, 0]) < .034))), 1500, lambda c, r: r.uniform(.0015, .005, len(c)), lambda c, r: np.c_[np.sign(c[:, 0]) * .5, np.full(len(c), -.3), np.full(len(c), -1.)] + r.normal(0, .3, (len(c), 3)), n=5, out=.4); return [P.hair_object("stubble", [(S, .000032, .00001, .0)], self.m["hair"])] + self.curls(h, 9000, .050, top=.062)


# ================================================================ web copy
WEB_HEAD, WEB_HAND, WEB_FOOT, WEB_REST, WEB_HAIR = (0, 0, .62, .327), (.63, 0, .995, .175), (.63, .185, .995, .335), (0, .34, 1, .955), (.63, .3365, .995, .3395)
WEB_EYE = ((.01, .960, .046, .996), (.056, .960, .092, .996))  # each eye has a patch of its own: on the shared sheet an iris would be three texels wide

def web(fig, size=1024):
    """Idle pose as one light mesh: parts with a sheet of their own keep it, everything else is unwrapped and baked."""
    from PIL import Image
    objs = [o for o in fig.objs if o["pose"] == "idle"]; mesh_of = lambda o: (lambda e: (F.co(e.data), F.quads(e.data), e))(F.baked(o)); sheet = np.full((size, size, 3), .5, np.float32); nor = np.zeros((size, size, 3), np.float32) + [.5, .5, 1.0]; prims = []
    want = {"head": 3400, "hand": 2400, "foot": 1000, "limbs": 700, "teeth": 260, "tunic": 2800, "shawl": 2600}; want.update(getattr(fig, "web_tris", {})); skip = ("cornea", "tear", "brows", "lashes", "down", "tongue", "thread", "stubble"); rest, low, eyes = [], [], []; sheets = ("tunic", "shawl", "headcloth", "apron", "mantle")
    def own(o, box, col, h, n):
        me = o.data; uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); m = o.modifiers.new("d", "DECIMATE"); me.calc_loop_triangles(); m.ratio = min(1, n / len(me.loop_triangles)); m.use_collapse_triangulate = True; e = F.baked(o); o.modifiers.remove(m); u = np.empty(len(e.data.loops) * 2, np.float32); e.data.uv_layers[0].data.foreach_get("uv", u); f = np.array([list(p.vertices) + [p.vertices[-1]] * (4 - len(p.vertices)) for p in e.data.polygons]); u = u.reshape(-1, 2); L = np.array([[p.loop_start + min(i, p.loop_total - 1) for i in range(4)] for p in e.data.polygons]); q = u[L.ravel()] * [box[2] - box[0], box[3] - box[1]] + box[:2]; v = F.co(e.data); bpy.data.objects.remove(e)
        x0, y0, x1, y1 = [int(round(c * size)) for c in box]; im = Image.open(col).convert("RGB").resize((x1 - x0, y1 - y0), Image.LANCZOS); a = np.asarray(im, np.float32) / 255; H = np.asarray(Image.open(h).resize((x1 - x0, y1 - y0), Image.BOX), np.float32) / 65535 * 2 * P.HMM; gy, gx = np.gradient(H * getattr(fig, "web_relief", 2.2)); mm = 690. / (x1 - x0) if o.name.startswith("head") else 400. / (x1 - x0); N = unit(np.stack([-gx / mm, gy / mm, np.ones_like(H)], -1)); r = slice(size - y1, size - y0); sheet[r, x0:x1] = a; nor[r, x0:x1] = N * .5 + .5; prims.append(F.prim(v, f, q)); return v, f, q
    M = PACK / fig.id
    for o in objs:
        k = o.name.split(".")[0]
        if k in skip or o.type == "CURVES": continue
        if k == "head":  # its fine mesh, to paint the hair on
            me = o.data; q_ = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", q_); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); du = np.zeros((len(me.vertices), 2)); du[vi] = q_.reshape(-1, 2) * [WEB_HEAD[2] - WEB_HEAD[0], WEB_HEAD[3] - WEB_HEAD[1]] + [WEB_HEAD[0], WEB_HEAD[1]]
            dense = F.co(me) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation), du
        if k == "head": hv, hf, hq = own(o, WEB_HEAD, f"{M}_col.jpg", f"{M}_h.png", want[k])
        elif k in ("hand", "foot"): own(o, WEB_HAND if k == "hand" else WEB_FOOT, f"{M}_{k}.jpg", f"{M}_{k}_h.png", want[k])
        elif k == "eye": eyes.append(o)
        else: rest.append(o)
    budget = 15400 - sum(len(p["t"]) for p in prims) - getattr(fig, "web_hair", 1500); need = [want.get(o.name.split(".")[0], 0) or 0 for o in rest]; big = [len(o.data.polygons) for o in rest]; free = max(budget - sum(need), 800); small = sum(b ** .6 for b, n in zip(big, need) if not n) or 1
    for o, n, b in zip(rest, need, big):
        v, f, e = mesh_of(o); bpy.data.objects.remove(e)
        if o.name.split(".")[0] in sheets: v, f = v[:len(v) // 2], f[(f < len(v) // 2).all(1)]  # one side of the cloth is enough, the material shows both
        low.append(F.decimate(v, f, n or max(24, free * b ** .6 / small)))
    over = [i for i, o in enumerate(rest) if o.name.split(".")[0] in ("shawl", "mantle")]
    for i, o in enumerate(rest):  # the light cloth lies a little deeper than the real one, so a belt would show through it: leave out what is under or near the outer cloth
        if not over or not o.name.startswith("cord"): continue
        v, f = low[i]; W = np.concatenate([low[j][0][low[j][1]].mean(1) for j in over]); c = v[f].mean(1); d, j = F.cKDTree(W).query(c); mid = v.mean(0)[:2]; out = np.linalg.norm(c[:, :2] - mid, axis=1) - np.linalg.norm(W[j][:, :2] - mid, axis=1)
        low[i] = v, f[~((d < .10) & (out > -.07))]
    def is_metal(o): return any(n.type == "BSDF_PRINCIPLED" and (n.inputs["Metallic"].links or n.inputs["Metallic"].default_value > .5) for q in o.material_slots for n in q.material.node_tree.nodes)
    metal = [is_metal(o) for o in rest]
    k = np.cumsum([0] + [len(v) for v, _ in low]); V = np.concatenate([v for v, _ in low]); Q = np.concatenate([f + a for (_, f), a in zip(low, k)]); uv = F.unwrap(V, Q, WEB_REST, margin=.002); keep = {}
    for m in {s.material for o in rest for s in o.material_slots}:   # plain colour for the bake: no metal, no scattering
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                for s in ("Metallic", "Subsurface Weight", "Coat Weight", "Sheen Weight", "Transmission Weight"):
                    for l in list(n.inputs[s].links): m.node_tree.links.remove(l)
                    n.inputs[s].default_value = 0
            if n.type == "MIX_SHADER" and any(l.from_node.type == "BSDF_TRANSLUCENT" for i in n.inputs for l in i.links):
                for l in list(n.inputs[0].links): m.node_tree.links.remove(l)
                n.inputs[0].default_value = 0
    # each garment is baked alone, or the robe shows up on the scarf; rays that met nothing are filled from the nearest good texel
    fq = np.cumsum([0] + [len(f) for _, f in low]); alone = [i for i, o in enumerate(rest) if o.name.split(".")[0] in want]; sets = [[i] for i in alone] + [[i for i in range(len(rest)) if i not in alone]]; d = np.zeros((size, size, 3), np.float32); nn = d.copy()
    for g in [g for g in sets if g]:
        k = rest[g[0]].name.split(".")[0]; reach = .05 if k in sheets else .004 if k == "teeth" else .02  # less than the size of the part, or the rays start behind it
        rows = np.concatenate([np.arange(fq[i], fq[i + 1]) for i in g]); u4 = uv.reshape(-1, 4, 2)[rows].reshape(-1, 2)
        for kind, into in (("DIFFUSE", d), ("NORMAL", nn)): b = F.bake([rest[i] for i in g], (V, Q[rows]), u4, size, reach, kind, "people web " + kind.lower(), margin=0); hit = (b > .004).any(-1); into[hit] = b[hit]
    from scipy.ndimage import distance_transform_edt
    for t in (d, nn): t[:] = t[tuple(distance_transform_edt(~(t > .004).any(-1), return_distances=False, return_indices=True))]
    r = slice(0, int(size * (1 - .3398))); sheet[r] = d[r]; nor[r] = nn[r]; prims.append(F.prim(V, Q, uv))
    for o, bx in zip(eyes, WEB_EYE):  # the front of the ball as a light dome, its colours laid flat along the line of sight
        v = F.co(o.data) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation); n_ = 220; k = unit(v[:n_].mean(0) - v[-n_:].mean(0)); a = np.empty(len(v) * 4, np.float32); o.data.color_attributes["Col"].data.foreach_get("color", a); a = a.reshape(-1, 4)[:, :3]
        ball = v[60 * n_:84 * n_]; R = np.linalg.norm(ball - ball.mean(0), axis=1).max(); back = v[-n_:].mean(0); c = back + k * R; x = unit(np.cross(k, (0, 0, 1))); y_ = np.cross(x, k); p0, p1 = int(bx[0] * size), int(bx[2] * size); m = p1 - p0; r0 = size - int(round(bx[1] * size)) - m
        front = (v - c) @ k > 0; g = (np.arange(m) + .5) / m * 2.1 - 1.05; gx, gy = np.meshgrid(g, -g); _, j = F.cKDTree(np.stack([(v[front] - c) @ x, (v[front] - c) @ y_], 1) / R).query(np.stack([gx, gy], -1).reshape(-1, 2)); col = np.clip(a[front][j], 0, 1); sheet[r0:r0 + m, p0:p1] = np.where(col <= .0031308, col * 12.92, 1.055 * col ** (1 / 2.4) - .055).reshape(m, m, 3); nor[r0:r0 + m, p0:p1] = [.5, .5, 1.]
        A, B = np.meshgrid(np.linspace(0, 1.45, 7), np.linspace(0, 2 * np.pi, 17), indexing="ij"); dx, dy = np.sin(A) * np.cos(B), np.sin(A) * np.sin(B); D = c + R * 1.01 * (np.cos(A)[..., None] * k + dx[..., None] * x + dy[..., None] * y_); q = np.arange(6 * 17).reshape(6, 17)[:, :-1].ravel(); f = np.stack([q, q + 17, q + 18, q + 1], 1)
        t = np.stack([(p0 + (dx + 1.05) / 2.1 * m) / size, 1 - (r0 + (1.05 - dy) / 2.1 * m) / size], -1).reshape(-1, 2); prims.append(F.prim(D.reshape(-1, 3), f, t[f.ravel()]))
    # hair: brows and short growth are painted on, longer hair becomes narrow ribbons
    hc = np.array(getattr(fig, "web_hair_rgb", (.16, .11, .08))); T = F.cKDTree(dense[0]); vuv = dense[1]; rng = np.random.default_rng(2); y = int(size * (1 - .338)); x0, x1 = int(.63 * size), int(.995 * size); streak = rng.uniform(.55, 1.5, (1, x1 - x0, 1)); sheet[y - 1:y + 2, x0:x1] = np.clip(hc * streak, 0, 1); cards = []
    for o in objs:
        if o.type != "CURVES" or o.name.split(".")[0] in ("down", "lashes"): continue
        n = len(o.data.curves); X = np.empty(len(o.data.points) * 3, np.float32); o.data.attributes["position"].data.foreach_get("vector", X); X = X.reshape(-1, 3) @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation); off = np.array([c.first_point_index for c in o.data.curves] + [len(X)])
        length = np.linalg.norm(X[off[1:] - 1] - X[off[:-1]], axis=1) / U
        if o.name.startswith("hair"):  # a painted ground coat below the ribbons, so that no scalp shines through; only hairs that show their length become ribbons
            _, i = T.query(X[::2]); q = vuv[i] * size; w = np.zeros((size, size), np.float32); np.add.at(w, (np.clip(size - 1 - q[:, 1].astype(int), 0, size - 1), np.clip(q[:, 0].astype(int), 0, size - 1)), 1.); w = (1 - np.exp(-P.blur(w, 3.) * .35)) * .7; sheet[:] = sheet * (1 - w[..., None]) + hc * rng.uniform(.8, 1.2, (size, size, 1)) * w[..., None]
            j = np.flatnonzero(length > .022); X = np.concatenate([X[off[a]:off[a + 1]] for a in j]); m_ = off[1:][j] - off[:-1][j]; off = np.r_[0, np.cumsum(m_)]; n = len(j); cards.append((X, off, n)); continue
        if np.median(length) < .016:
            _, i = T.query(X); q = vuv[i] * size; ix, iy = np.clip(q[:, 0].astype(int), 0, size - 1), np.clip(size - 1 - q[:, 1].astype(int), 0, size - 1); w = np.zeros((size, size), np.float32); np.add.at(w, (iy, ix), 1.); w = (1 - np.exp(-P.blur(w, 1.1) * .22)) * .6; sheet[:] = sheet * (1 - w[..., None]) + hc * w[..., None]
        else: cards.append((X, off, n))
    if cards:
        tot = sum(c[2] for c in cards); room = getattr(fig, "web_hair", 1500) // 8; vs, fs, us = [], [], []; b = 0
        for X, off, n in cards:
            for j in rng.choice(n, min(n, max(20, int(room * n / tot))), replace=False):
                p = F.resample(X[off[j]:off[j + 1]].astype(float), 5); c = p.mean(0); t = unit(np.gradient(p, axis=0)); _, i = T.query(p); nrm = unit(p - hv.mean(0)); s = unit(np.cross(t, nrm)) * (.0055 * U * np.array([.7, 1, 1, .8, .15]))[:, None]; vs.append(np.concatenate([p - s, p + s])); a = np.arange(4); fs.append(np.stack([a, a + 5, a + 6, a + 1], 1) + b); b += 10; u0 = rng.uniform(.64, .985); us.append(np.tile([[u0, .338], [u0 + .006, .338], [u0 + .006, .338], [u0, .338]], (4, 1)))
        prims.append(F.prim(np.concatenate(vs), np.concatenate(fs), np.concatenate(us)))
    from PIL import ImageDraw
    shine = Image.new("L", (size, size), 0); dr = ImageDraw.Draw(shine)  # where the metal parts lie on the sheet: silver, bronze and gold mirror, all else does not
    for i, m_ in enumerate(metal):
        if m_: [dr.polygon([(float(a) * size, (1 - float(b)) * size) for a, b in t], fill=255) for t in uv.reshape(-1, 4, 2)[fq[i]:fq[i + 1]]]
    w = np.asarray(shine, np.float32)[..., None] / 255; rm = np.array([1., .82, 0.]) * (1 - w) + np.array([1., .36, 1.]) * w; print("[web] metal parts", [o.name for o, m_ in zip(rest, metal) if m_])
    img = [F.jpeg_bytes(sheet, 80), F.jpeg_bytes(nor, 52), F.jpeg_bytes(rm, 90)]; mat = {"name": "ppl_" + fig.id, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 2}, "metallicFactor": 1, "roughnessFactor": 1}, "normalTexture": {"index": 1}, "doubleSided": True, "extras": {"own": True}}
    for p in prims: p["v"] = p["v"]
    out = F.write_glb("ppl_" + fig.id, {"person": prims}, [("person", "ppl." + fig.id, "person", None)], [mat], img, 18000, tight=True); assert out.stat().st_size <= 900e3, "web copy too large"; return out


# ================================================================ stages
def ground(z=0.0):
    import materials as M
    me = F.mesh("g", [(-60, -60, z), (60, -60, z), (60, 60, z), (-60, 60, z)], [[0, 1, 2, 3]], np.array([(0, 0), (120, 0), (120, 120), (0, 120)], float)); return F.obj("ground", me, M.get("sand"))


def points(o):
    """Strands of a hair object: point list in scene units and offsets."""
    n = len(o.data.curves); X = np.empty(len(o.data.points) * 3, np.float32); o.data.attributes["position"].data.foreach_get("vector", X); return X.reshape(-1, 3), np.array([c.first_point_index for c in o.data.curves] + [len(X) // 3]), n


def barber(fig, out, pose="idle"):
    """Head, hair and headgear without the render lock."""
    from PIL import Image
    fig.maps(); fig.m = {k: bpy.data.materials.new(k) for k in ("hair", "brow", "down", "cap", "gold", "skin")}; h = fig.now = fig.head(pose); p = fig.p; its = [(h["v"], h["f"], P.hsample(fig.col, h["u"]) * 1.5), (p.part("eyes", h["vx"], p.gaze(fig.cam)), p.parts["eyes"]["f"], (.65, .62, .58))]; g = fig.hair_kw.get("grey", 0); tone = np.array([.075, .045, .028]) * (1 - g) + np.array([.62, .58, .52]) * g; r = np.random.default_rng(0)
    for o in [x for x in fig.face_hair(pose, h, fig.m) if not x.name.startswith("down")] + fig.hairs(pose, h) + (fig.cap(h, fig.m["cap"]) if fig.id in ("lamps", "trumpeter") else []):
        if o.type != "CURVES": its.append((F.co(o.data) / U, F.quads(o.data), (.75, .7, .6))); continue
        X, off, n = points(o); X = X / U; c = X.mean(0); a = np.concatenate([np.arange(off[i], off[i + 1] - 1) for i in range(n)]); t = unit(X[a + 1] - X[a]); w = np.cross(t, unit(np.array([0, -1.6, 0]) - X[a])) * (.00016 if len(X) > 20000 else .00012); v = np.concatenate([X[a] - w, X[a] + w, X[a + 1] + w, X[a + 1] - w]); k = len(a); i = np.arange(k); col = np.tile(tone * r.uniform(.6, 1.5, (k, 1)), (4, 1)); its.append((v, np.stack([i, i + k, i + 2 * k, i + 3 * k], 1), col))
    z = p.joint("head")[2] + .02; ims = []; hj = p.joint("head")
    for j, d in enumerate(((0, -1.5), (1.05, -1.05), (1.5, .1))): f = str(P.HERE / "tmp" / f"{fig.id}_b{j}.png"); P.quick(f, its, (hj[0] + d[0], hj[1] + d[1], z), (hj[0], hj[1] - .01, z), 14, 460, 560, sun=(-.5, -.8, .7)); ims.append(Image.open(f))
    W = Image.new("RGB", (sum(i.width for i in ims), ims[0].height)); x = 0
    for i in ims: W.paste(i, (x, 0)); x += i.width
    W.save(out, quality=88)


def stance(fig, out):
    """Hands, things and balance without the render lock; the trunk wears a loose stand-in garment."""
    from PIL import Image
    p = fig.p; ims = []; ix = [p.ix[f"{b}.{s}"] for a in fig.bare for b in a for s in "LR"] + [i for n, i in p.ix.items() if n.startswith(("wrist", "finger", "metacarpal", "foot", "toe", "head", "neck"))]; bare = p.W[:P.NBODY][:, ix].sum(1)[p.f].mean(1) > .5
    for k in POSES:
        p.set_state(fig.st[k]); w = p.deform(p.express(fig.faces[k][0])); v = w[:P.NBODY]; g = v + F.vnormals(v, p.f) * .030; g = F.relax(g, p.f, 50, .5); c_ = fig.section(1.0, k)[1]; a_ = np.linspace(0, 2 * np.pi, 40, endpoint=False); sk = loft([np.stack([c_[0] + np.cos(a_) * x, c_[1] + np.sin(a_) * y, np.full(40, z)], 1) for z, x, y in ((1.12, .20, .15), (1.0, .215, .165), (.8, .26, .20), (.45, .28, .22))], (False, False)); under = p.W[:P.NBODY][:, [p.ix[x] for x in p.ix if x.startswith(('upperleg', 'root'))]].sum(1)[p.f].mean(1) > .5; its = [(*sk, (.5, .44, .34)), (v, p.f[bare], (.45, .28, .18)), (g, p.f[~bare & ~under], (.5, .44, .34)), (p.part("eyes", w * 0 + p.express(fig.faces[k][0]), p.gaze(getattr(fig, "gaze", {}).get(k, fig.cam))), p.parts["eyes"]["f"], (.7, .68, .6))] + [(a, b, (.35, .42, .6)) for _, a, b, _, _ in fig.things(k)]
        for j, (pos, tgt) in enumerate(((fig.cam, (0, 0, 1.0)), ((2.2, -1.9, 1.35), (0, -.1, .95)))): f = str(P.HERE / "tmp" / f"{fig.id}_s{k}{j}.png"); P.quick(f, its, pos, tgt, 38, 400, 560, sun=(-.6, -.7, .8)); ims.append(Image.open(f))
    W = Image.new("RGB", (sum(i.width for i in ims), ims[0].height)); x = 0
    for i in ims: W.paste(i, (x, 0)); x += i.width
    W.save(out, quality=88)


def shots(fig, poses, close=True, full=True, w=520, spp=32, tag=""):
    """All views of a person in one render call: the poses stand far apart on the same ground, each with cameras of its own (multi-view)."""
    import sky
    ground(); s = bpy.context.scene; inside = fig.cast["station"] in ("t-holy", "s-mid"); lamp = sky.apply("day", fig.struct); s.render.use_multiview = True; s.render.views_format = "MULTIVIEW"; s.render.image_settings.views_format = "INDIVIDUAL"
    lamp.rotation_euler = (Vector((-.6, -.75, .85)) if fig.struct == "temple" or inside else Matrix.Rotation(-fig.yaw, 3, "Z") @ sky.sun_dir("day")).to_track_quat("Z", "Y").to_euler(); want = []
    for i, k in enumerate(poses):
        X = np.array([(i - 1) * 24.0, 0, 0]); fig.p.set_state(fig.st[k]); hd = (fig.p.joint("head") + [0, -.02, .005]) * U
        for o in fig.objs:
            if o["pose"] == k: o.location = Vector(X)
        for name, eye, tgt, lens in ([("full", np.array([0, -4.5, 3.6]), np.array([0, 0, .84]) * U, 34)] if full else []) + ([("close", fig.cam * U, hd, 230 * fig.dist / 2.2)] if close else []):
            c = F.view(eye + X, tgt + X, lens); c.name = f"ppl_{k}{name}"; c.data.sensor_fit = "VERTICAL"; c.data.sensor_height = 36; c.data.clip_start = .1; v = s.render.views.new(k + name); v.camera_suffix = f"_{k}{name}"; want.append(k + name); c.name = f"ppl_{k}{name}"
    for v in s.render.views: v.use = v.name in want; v.file_suffix = "_" + v.name
    s.camera = bpy.data.objects[f"ppl_{want[0]}"]; core.render(OUT / f"{fig.id}{tag}", w, int(w * 1.3), spp=spp, noise=.02); s.render.use_multiview = False
    from PIL import Image
    I = [Image.open(OUT / f"{fig.id}{tag}_{n}.png") for n in want]; W = Image.new("RGB", (sum(i.width for i in I), I[0].height)); x = 0
    for i in I: W.paste(i.convert("RGB"), (x, 0)); x += i.width
    W.save(OUT / f"{fig.id}{tag}_sheet.jpg", quality=90)
    for o in fig.objs: o.location = (0, 0, 0)


def quick(fig, out):
    from PIL import Image
    c = fig.cloth(); ims = []; cl = [('tunic', fig.cut()[2], (.42, .30, .18))] + [(l['name'], l['f'], (.6, .52, .4)) for l in fig.layers()]
    for k in POSES:
        p = fig.p; p.set_state(fig.st[k]); vx = p.express(fig.faces[k][0]); w = p.deform(vx); v = w[:P.NBODY]; its = [(v, p.f, (.45, .28, .18))] + [(p.part(n, vx, p.gaze(fig.cam) if n == "eyes" else None), p.parts[n]["f"], (.7, .68, .6)) for n in ("eyes", "teeth")] + [(c[f'{n}_{k}'].astype(float), g, t) for n, g, t in cl]
        for j, (pos, tgt, fov, w_, h_) in enumerate(((fig.cam, (0, 0, .82), 48, 420, 620), ((1.7, -1.3, 1.3), (0, 0, .82), 48, 420, 620))): f = str(P.HERE / "tmp" / f"{fig.id}_{k}{j}.png"); P.quick(f, its, pos, tgt, fov, w_, h_, sun=(-.6, -.7, .8)); ims.append(Image.open(f))
    W = Image.new("RGB", (sum(i.width for i in ims), ims[0].height)); x = 0
    for i in ims: W.paste(i, (x, 0)); x += i.width
    W.save(out, quality=88)


if __name__ == "__main__":
    a = sys.argv[1:]; fig = None; core.reset(); fig = CAST[a[0]](); fig.poses(); st = a[1:]
    if "barber" in st: barber(fig, OUT / f"{fig.id}_barber.jpg"); sys.exit()
    if "stance" in st: stance(fig, OUT / f"{fig.id}_stance.jpg"); sys.exit()
    if "sim" in st: fig.cloth(True)
    if "quick" in st: quick(fig, OUT / f"{fig.id}_quick.jpg"); sys.exit()
    if "sim" in st: sys.exit()
    ps = [k for k in POSES if k in st] or list(POSES); fig.objs = fig.build(ps)
    if "shot" in st: shots(fig, ps, close="full" not in st, full="close" not in st)
    if "save" in st: fig.place(fig.objs); core.save_asset("ppl_" + fig.id, fig.objs, [], "One person in three poses, tagged pose = idle, talk or react."); bpy.context.view_layer.update()
    if "web" in st: fig.place(fig.objs) if "save" not in st else None; web(fig)
