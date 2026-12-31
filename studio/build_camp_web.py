"""The desert camp for walking through in the page: light tents and goods, ways between them, hearths, standing groups and flocks.

  python build_camp_web.py            public/assets/camp/camp.bin and camp.json
  python build_camp_web.py plan OUT   a map of tents, ways and people

The tents, the goods and their places come from work/assets/camp.blend, so the page and the rendered views show the same camp. What is
known: the tribes camped by their standards on four sides, at a distance from the tent, and the Levites round it (Numbers 1:52-53, 2:2-34).
The number of tents is a sample, and every way, hearth, person and animal here is invented. Units are cubits, in the page's axes:
x north, y up, z east.
"""
import json, math, pathlib, struct, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
import core

OUT = core.ROOT.parent / "public/assets/camp"; rg = np.random.default_rng(215); N, STEP = 251, 2.0; EDGE = -(N - 1) / 2 * STEP
# colour, and what the page draws over it: 1 woven goat hair, .66 other cloth, .33 plain, 0 ash
LOOK = dict(camp_goat_hair=((.86, .74, .64), 1), camp_rug=((.27, .062, .042), .66), camp_wood=((.20, .125, .07), .33), camp_rope=((.33, .25, .155), .33), camp_stone=((.20, .155, .115), .33), camp_clay=((.27, .150, .092), .33), camp_ash=((.10, .092, .085), 0), camp_waterskin=((.075, .040, .022), .33))
NEAR = dict(cloth=3000, poles=420, stones=420, clay=1500, wood=300, rugs=420, ash=160, skin=260)  # triangles of the closest copy


# ---------------------------------------------------------------- shapes
def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(core.WORK / "assets/camp.blend")) as (a, b): b.objects = a.objects
    forms, at = {}, {}
    for o in b.objects:
        q = o.data.name.split(".")
        if q[0] in ("tent", "goods") and q[2] in ("cloth", "poles", "ropes", "stones", "clay", "wood", "rugs", "ash", "skin"): forms.setdefault((q[0], int(q[1])), {})[q[2]] = o.data
        if o.data.name.endswith(".cloth") or (q[0] == "goods" and q[2] == "clay"): at.setdefault((q[0], int(q[1])), []).append(np.array(o.matrix_basis if o.parent is None else o.matrix_world))
    return forms, at


def arrays(me):
    me.calc_loop_triangles(); n = len(me.vertices); p = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", p); m = np.empty(n * 3, np.float32); me.vertices.foreach_get("normal", m); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t); L = np.empty(len(t), np.int32); me.loop_triangles.foreach_get("loops", L)
    uv = np.zeros((len(me.loops), 2), np.float32)
    if me.uv_layers: w = uv.ravel(); me.uv_layers[0].data.foreach_get("uv", w); uv = w.reshape(-1, 2)
    u = np.zeros((n, 2), np.float32); u[t] = uv[L]; return p.reshape(-1, 3), m.reshape(-1, 3), t.reshape(-1, 3), u


def thin(me, most):
    """A lighter copy. Cloth keeps the normals of the full one, so that its folds still show."""
    n = sum(len(p.vertices) - 2 for p in me.polygons); full = arrays(me)
    if n > most:
        o = bpy.data.objects.new("d", me.copy()); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = most / n; dg = bpy.context.evaluated_depsgraph_get(); q = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); r = arrays(q); bpy.data.objects.remove(o)
        kd = KDTree(len(full[0])); [kd.insert(v, i) for i, v in enumerate(full[0])]; kd.balance(); near = [kd.find(v)[1] for v in r[0]]; k = full[1][near]; k[(k * r[1]).sum(1) < 0] *= -1; return r[0], k, r[2], r[3]
    return full


def cords(me, sides):
    """Every rope as one straight cord between its two ends."""
    p, _, t, _ = arrays(me); from scipy.sparse.csgraph import connected_components; n = len(p); e = np.concatenate([t[:, :2], t[:, 1:]]); lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)[1]; V, F, M = [], [], []; k = 0
    for i in range(lab.max() + 1):
        q = p[lab == i]; c = q.mean(0); d = np.linalg.svd(q[:: max(1, len(q) // 200)] - c, full_matrices=False)[2][0]; s = (q - c) @ d
        if np.ptp(s) < .9: continue
        a, b = q[s < s.min() + .06].mean(0), q[s > s.max() - .06].mean(0); u = np.cross(d, (0, 0, 1)); u /= np.linalg.norm(u) + 1e-9; w = np.cross(d, u)
        for end in (a, b):
            for j in range(sides): g = 2 * math.pi * j / sides; o = u * math.cos(g) + w * math.sin(g); V.append(end + o * .022); M.append(o)
        for j in range(sides): h = (j + 1) % sides; F += [(k + j, k + h, k + sides + h), (k + j, k + sides + h, k + sides + j)]
        k += 2 * sides
    return np.array(V, np.float32), np.array(M, np.float32), np.array(F, np.int32), np.zeros((len(V), 2), np.float32)


RAYS = (lambda i: np.stack([np.sqrt((i + .5) / 40) * np.cos(i * 2.39996), np.sqrt((i + .5) / 40) * np.sin(i * 2.39996), np.sqrt(1 - (i + .5) / 40)], 1))(np.arange(40))


def shade(p, n, tree):
    """How much open sky each point sees, for soft shadow under the roofs and round the jars."""
    out = np.empty(len(p))
    for i, (a, m) in enumerate(zip(p, n)):
        x = np.cross(m, (.31, .57, .76)); x /= np.linalg.norm(x) + 1e-9; y = np.cross(m, x); o = Vector(a + m * .035); hit = 0
        for r in RAYS: d = x * r[0] + y * r[1] + m * r[2]; hit += tree.ray_cast(o, Vector(d), 7.0)[0] is not None
        out[i] = 1 - hit / len(RAYS)
    return .30 + .70 * out


def shapes(forms):
    """Three copies of every form: near, middle and far."""
    result = {}
    for key, parts in sorted(forms.items()):
        lods = []; tree = None
        for lod, (k, sides) in enumerate(((1, 4), (.28, 3), (.055, 0))):
            P, M, T_, U, C_ = [], [], [], [], []; n = 0
            for name, me in parts.items():
                if name == "ropes":
                    if not sides or key[0] == "goods": continue
                    g = cords(me, sides)
                elif lod == 2 and name in ("stones", "ash", "wood"): continue
                else: g = thin(me, max(36, int(NEAR[name] * k * (1.35 if lod == 1 and name == "cloth" else 1))))
                col, code = LOOK[me.materials[0].name.split(".")[0]]; P.append(g[0]); M.append(g[1]); T_.append(g[2] + n); U.append(g[3]); C_.append(np.tile([*np.sqrt(col), code], (len(g[0]), 1))); n += len(g[0])
            P, M, T_, U, C_ = (np.concatenate(q) for q in (P, M, T_, U, C_))
            if tree is None: g = [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)]; tree = BVHTree.FromPolygons([*map(tuple, P), *g], [*map(tuple, T_.tolist()), (n, n + 1, n + 2, n + 3)])
            C_[:, :3] *= np.sqrt(shade(P, M, tree))[:, None]; lods.append((P[:, [0, 2, 1]] * (1, 1, -1), M[:, [0, 2, 1]] * (1, 1, -1), T_, U, C_))
        result[key] = lods; print("[camp]", key, [len(q[2]) for q in lods], flush=True)
    return result


# ---------------------------------------------------------------- the ground plan, x north and z east
def turned(m): s = np.linalg.norm(m[:3, 0]); return m[0, 3], -m[1, 3], math.atan2(m[1, 0], m[0, 0]), s


def outline(place, lo, hi, grow=0):
    x, z, a, s = place; c, d = math.cos(a), math.sin(a); return [[round(x + (p * c - q * d) * s, 2), round(z - (p * d + q * c) * s, 2)] for p, q in ((lo[0] - grow, lo[1] - grow), (hi[0] + grow, lo[1] - grow), (hi[0] + grow, hi[1] + grow), (lo[0] - grow, hi[1] + grow))]


def ground():
    """Heights of the page's own land, triangle by triangle."""
    b = (core.ROOT.parent / "public/assets/env_sinai.glb").read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); body = b[28 + n:]; get = lambda i, t, w: (lambda a: np.frombuffer(body, t, a["count"] * w, j["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)))(j["accessors"][i]); q = j["meshes"][0]["primitives"][0]
    assert not any("byteStride" in j["bufferViews"][j["accessors"][i]["bufferView"]] and j["bufferViews"][j["accessors"][i]["bufferView"]]["byteStride"] != 12 for i in (q["attributes"]["POSITION"],))
    P = get(q["attributes"]["POSITION"], np.float32, 3).reshape(-1, 3); I = get(q["indices"], np.uint16, 1).reshape(-1, 3); H = np.zeros((N, N))
    for a, b_, c in P[I]:
        i0, i1 = (max(0, math.ceil((min(a[0], b_[0], c[0]) - EDGE) / STEP)), min(N - 1, math.floor((max(a[0], b_[0], c[0]) - EDGE) / STEP))); k0, k1 = (max(0, math.ceil((min(a[2], b_[2], c[2]) - EDGE) / STEP)), min(N - 1, math.floor((max(a[2], b_[2], c[2]) - EDGE) / STEP)))
        if i1 < i0 or k1 < k0: continue
        X, Z = np.meshgrid(EDGE + STEP * np.arange(i0, i1 + 1), EDGE + STEP * np.arange(k0, k1 + 1), indexing="ij"); D = (b_[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b_[2] - a[2])
        if abs(D) < 1e-9: continue
        u = ((X - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (Z - a[2])) / D; v = ((b_[0] - a[0]) * (Z - a[2]) - (X - a[0]) * (b_[2] - a[2])) / D; k = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6); H[i0:i1 + 1, k0:k1 + 1][k] = (a[1] + u * (b_[1] - a[1]) + v * (c[1] - a[1]))[k]
    return H


class Field:
    """Free ground, one cubit to the square, and the way through it that keeps clear of tents and ropes."""
    R = 236
    def __init__(self, boxes, soft):
        n = 2 * self.R + 1; x = np.arange(-self.R, self.R + 1); self.X, self.Z = np.meshgrid(x, x, indexing="ij"); solid = np.zeros((n, n), bool); rope = np.zeros((n, n), bool)
        for q, grid in [(b, solid) for b in boxes] + [(b, rope) for b in soft]: self.fill(q, grid)
        self.free = distance_transform_edt(~solid); self.solid = solid; r = distance_transform_edt(~(solid | rope)); idx = np.arange(n * n).reshape(n, n); I, J, W = [], [], []; cost = np.where(solid, 400, 1 + 5 * np.exp(-r / 1.1) + 14 * np.exp(-self.free / .9))
        for a, b in ((1, 0), (0, 1), (1, 1), (1, -1)):
            p = (slice(0, n - a), slice(max(0, -b), n - max(0, b))); q = (slice(a, n), slice(max(0, b), n + min(0, b))); I.append(idx[p].ravel()); J.append(idx[q].ravel()); W.append(((cost[p] + cost[q]) / 2 * math.hypot(a, b)).ravel())
        self.g = coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (n * n, n * n)).tocsr(); self.n = n
    def fill(self, q, grid):
        q = np.array(q); c = q.mean(0); k = np.hypot(self.X - c[0], self.Z - c[1]) < 12; X, Z = self.X[k], self.Z[k]; s = np.ones(len(X), bool); e = np.roll(q, -1, 0) - q; t = np.sign(e[0, 0] * e[1, 1] - e[0, 1] * e[1, 0])
        for a, d in zip(q, e): s &= t * (d[0] * (Z - a[1]) - d[1] * (X - a[0])) > 0
        grid[k] |= s
    def way(self, *stops):
        out = []; at = lambda p: int(round(p[0] + self.R)) * self.n + int(round(p[1] + self.R))
        for a, b in zip(stops, stops[1:]):
            _, pre = dijkstra(self.g, False, at(a), True); i, line = at(b), []
            while i >= 0: line.append((i // self.n - self.R, i % self.n - self.R)); i = pre[i]
            out += line[::-1][1 if out else 0:]
        return smooth(np.array(out, float), 2.2)
    def clear(self, p): p = np.array(p); i, k = np.clip(np.round(p + self.R).astype(int), 0, self.n - 1).T; return self.free[i, k]


def smooth(p, sigma, step=2.0):
    p = np.stack([gaussian_filter1d(p[:, k], sigma, mode="nearest") for k in (0, 1)], 1); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; u = np.linspace(0, s[-1], max(2, int(s[-1] / step))); return np.stack([np.interp(u, s, p[:, k]) for k in (0, 1)], 1)


def loop(x, z0, z1, r=17):
    """A way round the sanctuary with turned corners."""
    p = [(x, 0)]; [p.append((cx + r * math.cos(a), cz + r * math.sin(a))) for cx, cz, a0 in ((x - r, z1 - r, 0), (-x + r, z1 - r, 90), (-x + r, z0 + r, 180), (x - r, z0 + r, 270)) for a in np.radians(np.linspace(a0, a0 + 90, 8))]; p.append((x, 0)); p = np.array(p); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; u = np.linspace(0, s[-1], int(s[-1] / 3)); return np.stack([np.interp(u, s, p[:, k]) for k in (0, 1)], 1)


def convex(q, x, z, r):
    q = np.array(q); e = np.roll(q, -1, 0) - q; t = np.sign(e[0, 0] * e[1, 1] - e[0, 1] * e[1, 0]); return all(t * (d[0] * (z - a[1]) - d[1] * (x - a[0])) / np.hypot(*d) > -r for a, d in zip(q, e))


def plan(forms, at):
    tents, goods, blocks, ropes = [], [], [], []
    size = {k: (lambda p: (p[:, :2].min(0), p[:, :2].max(0)))(np.concatenate([arrays(me)[0] for n, me in q.items() if n in (("cloth",) if k[0] == "tent" else ("clay", "rugs", "stones", "wood", "skin"))])) for k, q in forms.items()}
    pegs = {k: (lambda p: (p[:, :2].min(0), p[:, :2].max(0)))(arrays(q["ropes"])[0]) for k, q in forms.items() if k[0] == "tent"}
    for k, ms in sorted(at.items()):
        for m in ms:
            p = turned(m); (tents if k[0] == "tent" else goods).append((k, p)); blocks.append(outline(p, *size[k])); k[0] == "tent" and ropes.append(outline(p, *pegs[k]))
    F = Field(blocks, ropes); ways = []
    def add(kind, share, line, most, margin):
        half = min(most, float(F.clear(line).min()) - margin)
        if half < .75: print(f"[camp] no room for a {kind} near", np.round(line[len(line) // 2]), round(half, 2)); return
        if kind != "street" and any(np.hypot(*(line[:, None] - np.array(w["points"])[None]).transpose(2, 0, 1)).min(1).mean() < 9 for w in ways if w["kind"] != "path"): return  # another way already runs here
        ways.append(dict(kind=kind, share=share, half=round(half, 2), points=np.round(line, 2).tolist()))
    road = F.way((0, 60), (0, 98), (39, 126), (40, 226)); add("street", .24, loop(86, -113, 110), 5.5, .8); add("street", .22, road, 3.2, .8)
    for s in (1, -1):
        for v in (1, -1): add("lane", .022, F.way((s * 40, v * 113), (s * 40, v * 212)), 2.6, 1.3); add("lane", .022, F.way((s * 88, v * 40), (s * 188, v * 40)), 2.6, 1.3)
        for q in (-1, 1): add("alley", .02, F.way((s * 94, q * 112), (s * 128, q * 114), (s * 178, q * 118)), 1.8, 1.3); add("alley", .02, F.way((s * 113, q * 120), (s * 114, q * 160), (s * 118, q * 206)), 1.8, 1.3)
    add("path", .07, loop(37, -61, 66, 9), 2.2, 1.0)  # inside the ring of the Levites, a good way outside the hangings
    lines = [(np.array(w["points"]), w["half"]) for w in ways]; reach = lambda x, z: min(float(np.hypot(p[:, 0] - x, p[:, 1] - z).min()) - h for p, h in lines); main = lambda x, z: min(float(np.hypot(p[:, 0] - x, p[:, 1] - z).min()) for p, _ in lines[:2])
    posts, tethers, lamps = [], [], []; court = lambda x, z: abs(x) < 33 and abs(z) < 58
    def room(x, z, r, ways_=.7): return not court(x, z) and reach(x, z) > ways_ and not any(convex(b, x, z, .45) for b in blocks if abs(b[0][0] - x) < 16 and abs(b[0][1] - z) < 16) and all(math.hypot(x - q[0], z - q[1]) > r for q in posts + tethers)
    # hearths: a ring of stones with ash; people stand round some of them
    for k, p in goods:
        if "ash" in forms[k]: c = arrays(forms[k]["ash"])[0]; c = (c.min(0) + c.max(0)) / 2; x, z, a, s = p; X = x + (c[0] * math.cos(a) - c[1] * math.sin(a)) * s; Z = z - (c[0] * math.sin(a) + c[1] * math.cos(a)) * s; lamps.append([round(X, 2), round(float(c[2]) * s + .30, 2), round(Z, 2)])
    for x, _, z in sorted(lamps, key=lambda q: main(q[0], q[2]) + rg.uniform(0, 14)):
        if len(posts) >= 44: break
        a0 = rg.uniform(0, 6.28); n = 0
        for a in a0 + np.arange(9) * .7:
            r = rg.uniform(1.75, 2.3); X, Z = x + r * math.cos(a), z + r * math.sin(a)
            if n < 3 and room(X, Z, 1.25): posts.append([round(X, 2), round(Z, 2), round(math.atan2(x - X, z - Z) + rg.normal(0, .15), 2), "trader" if n == 0 else "listener"]); n += 1
    for i in rg.permutation(len(tents)):  # two who talk at the door of a tent
        if len(posts) >= 66: break
        k, (x, z, a, s) = tents[i]; d = abs(size[k][0][1]) * s + 1.1; fx, fz = math.sin(a), math.cos(a); X, Z = x + fx * d, z + fz * d
        if main(X, Z) > 26: continue
        b = [(X + fz * .8, Z - fx * .8), (X - fz * .8, Z + fx * .8)]
        if all(room(*q, 1.4) for q in b): posts += [[round(b[j][0], 2), round(b[j][1], 2), round(math.atan2(b[1 - j][0] - b[j][0], b[1 - j][1] - b[j][1]) + rg.normal(0, .12), 2), ("trader", "listener")[j]] for j in (0, 1)]
    for i in rg.permutation(len(tents)):  # a donkey beside a tent
        if len(tethers) >= 12: break
        k, (x, z, a, s) = tents[i]; side = rg.choice([-1, 1]); d = (size[k][1][0] * s + 1.4) * side; X, Z = x + math.cos(a) * d, z - math.sin(a) * d
        if main(X, Z) < 30 and room(X, Z, 3.4, 1.4): tethers.append([round(X, 2), round(Z, 2), round(float(a + rg.choice([0, math.pi]) + rg.normal(0, .3)), 2), "donkey"])
    for cx, cz in ((103, 126), (-104, 127), (101, -128), (-102, -127), (97, 40), (-97, -38), (26, 119), (-40, 121)):  # small flocks on the open ground beside the great way
        n = 0; face = rg.uniform(0, 6.28); sort = rg.choice(["sheep", "sheep", "goat"])
        for _ in range(60):
            X, Z = cx + rg.normal(0, 4.2), cz + rg.normal(0, 4.2)
            if n < 5 and room(X, Z, 2.1, 1.0): tethers.append([round(X, 2), round(Z, 2), round(float(face + rg.normal(0, .8)), 2), str(sort if rg.random() < .8 else "goat")]); n += 1
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(road, axis=0), axis=1))]; u = np.linspace(0, s[-1], 100); line = np.stack([np.interp(u, s, road[:, k]) for k in (0, 1)], 1)
    x = EDGE + STEP * np.arange(N); X, Z = np.meshgrid(x, x, indexing="ij"); cover = np.zeros((N, N))
    for p, h in lines:
        for a in p: cover = np.maximum(cover, np.hypot(X - a[0], Z - a[1]) < h + 1.5)
    for b in blocks:
        c = np.array(b).mean(0); cover[np.hypot(X - c[0], Z - c[1]) < 6] = 1
    banners = [[x, z, k, side] for side, f in (("east", lambda o: (o, 128)), ("south", lambda o: (-98, o)), ("west", lambda o: (o, -128)), ("north", lambda o: (98, o))) for o, k in ((0, 1.4), (-78, 1), (78, 1)) for x, z in [f(o)]]
    print(f"[camp] {len(tents)} tents, {len(goods)} sets of goods, {len(lamps)} hearths, {len(ways)} ways, {len(posts)} stand, {len(tethers)} animals"); return dict(tents=tents, goods=goods, blocks=blocks, paths=ways, posts=posts, tethers=tethers, lamps=lamps, line=np.round(line, 2).tolist(), banners=banners), cover


def draw(d, out):
    from PIL import Image, ImageDraw
    k = 4; at = lambda p: ((p[0] + 240) * k, (p[1] + 240) * k); im = Image.new("RGB", (480 * k, 480 * k), "#efe6d2"); g = ImageDraw.Draw(im); colour = {"street": "#e9a63a", "lane": "#7db7e8", "alley": "#5b8fd0", "path": "#b39ddb"}
    for w in d["paths"]:
        for a, b in zip(w["points"], w["points"][1:]): g.line([at(a), at(b)], fill=colour[w["kind"]], width=max(1, int(w["half"] * 2 * k))); r = w["half"] * k; x, y = at(b); g.ellipse([x - r, y - r, x + r, y + r], fill=colour[w["kind"]])
    for b in d["blocks"]: g.polygon([at(p) for p in b], fill="#8a7a66", outline="black")
    g.rectangle([*at((-25, -50)), *at((25, 50))], outline="black", width=4)
    for p in d["posts"]: x, y = at(p); g.ellipse([x - 4, y - 4, x + 4, y + 4], fill="black"); g.line([x, y, x + 11 * math.sin(p[2]), y + 11 * math.cos(p[2])], fill="black", width=2)
    for p in d["tethers"]: x, y = at(p); g.polygon([(x, y - 7), (x + 6, y + 5), (x - 6, y + 5)], fill="#1f4e8c")
    for p in d["lamps"]: x, y = at((p[0], p[2])); g.rectangle([x - 4, y - 4, x + 4, y + 4], fill="#ff7a1a", outline="black")
    im.resize((1440, 1440), Image.LANCZOS).save(out)


def main():
    t = time.time(); forms, at = load(); d, cover = plan(forms, at)
    if "plan" in sys.argv: return draw(d, sys.argv[-1])
    H = ground(); S = shapes(forms); blob = bytearray(); OUT.mkdir(parents=True, exist_ok=True)
    def put(a):
        while len(blob) % 4: blob.append(0)
        o = len(blob); blob.extend(np.ascontiguousarray(a).tobytes()); return o
    kinds = []
    for (sort, k), lods in S.items():
        places = [p for q, p in d["tents" if sort == "tent" else "goods"] if q == (sort, k)]
        kinds.append(dict(id=f"{sort}{k}", places=[[round(float(v), 3) for v in p] for p in places], lods=[dict(points=len(P), triangles=len(T_), position=put(P.astype(np.float32)), normal=put(np.c_[np.round(M * 127), np.zeros(len(M))].astype(np.int8)), uv=put(U.astype(np.float32)), colour=put(np.round(np.clip(C_, 0, 1) * 255).astype(np.uint8)), index=put(T_.astype(np.uint16))) for P, M, T_, U, C_ in lods]))
    info = dict(dry=True, note="Reconstruction. The tribes stand on the sides that Numbers gives them; the ways, hearths, people and animals are invented, and the number of tents is a sample.", kinds=kinds, ground=dict(x=EDGE, z=EDGE, step=STEP, nx=N, nz=N, at=put(np.round(H / .002).astype(np.int16)), scale=.002, cover=put((cover * 255).astype(np.uint8))), **{k: d[k] for k in ("blocks", "lamps", "posts", "paths", "line", "tethers", "banners")})
    (OUT / "camp.bin").write_bytes(blob); (OUT / "camp.json").write_text(json.dumps(info, separators=(",", ":"), default=lambda v: round(float(v), 2))); print(f"[camp] {len(blob) / 1e6:.2f} MB, {(OUT / 'camp.json').stat().st_size / 1e3:.0f} KB of plan, {time.time() - t:.0f} s")


if __name__ == "__main__": main()
