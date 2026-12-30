"""Sculpting tools shared by the sea, stands, pillars and reliefs.

Solid forms are modelled as signed distance fields: anatomical masses joined with smooth unions, scans merged in, creases
cut out, then meshed with surface nets. Low relief is carved as layered height fields (see class Carving).
Local sculpting axes: x lateral, y forward, z up, in cubits unless a caller scales the result.
"""
import json, math, pathlib, struct, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import core

F = np.float32
WEB = core.ROOT.parent / "public" / "assets"; WEB.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- noise
def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647 + seed * 144665) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(F) / 65535.0 * 2 - 1


def vnoise(p, scale=1.0, seed=0):
    """Smooth value noise in -1..1. p is (n, 2 or 3); scale is the feature size."""
    p = np.asarray(p, F) / scale
    if p.shape[-1] == 2: p = np.concatenate([p, np.zeros_like(p[..., :1])], -1)
    i = np.floor(p).astype(np.int64); f = p - i; f = f * f * f * (f * (f * 6 - 15) + 10); out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out


def fbm(p, scale=1.0, octaves=4, gain=0.5, seed=0):
    out, a, t = 0, 1.0, 0
    for o in range(octaves): out = out + a * vnoise(np.asarray(p) + 17.3 * o, scale / 2 ** o, seed + o); t += a; a *= gain
    return out / t


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def blur(a, r):
    """Three box passes, close to a gaussian of radius r cells, over every axis."""
    a = a.astype(F)
    for _ in range(3):
        for ax in range(a.ndim):
            n = a.shape[ax]
            if n < 2: continue
            c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"), axis=ax, dtype=np.float64)
            hi = np.take(c, np.arange(2 * r + 1, n + 2 * r + 1), axis=ax); lo = np.take(c, np.arange(0, n), axis=ax)
            a = ((hi - lo) / (2 * r + 1)).astype(F)
    return a


def catmull(pts, n):
    """n samples through control points (any width: positions with radii attached work too)."""
    P = np.asarray(pts, float); P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); m = len(P) - 3
    u = np.linspace(0, m - 1e-9, n); i = u.astype(int); t = (u - i)[:, None]; a, b, c, d = P[i], P[i + 1], P[i + 2], P[i + 3]
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


# ---------------------------------------------------------------- distance field sculpting
class Field:
    def __init__(self, lo, hi, vox):
        self.lo = np.asarray(lo, F); self.vox = vox; self.n = np.ceil((np.asarray(hi) - self.lo) / vox).astype(int) + 1
        self.d = np.full(self.n, 1.0, F); self.ax = [self.lo[i] + np.arange(self.n[i], dtype=F) * vox for i in range(3)]

    def _win(self, lo, hi):
        a = np.clip(np.floor((np.asarray(lo) - self.lo) / self.vox).astype(int), 0, self.n); b = np.clip(np.ceil((np.asarray(hi) - self.lo) / self.vox).astype(int) + 1, 0, self.n)
        s = tuple(slice(i, j) for i, j in zip(a, b))
        return s, self.ax[0][s[0]][:, None, None], self.ax[1][s[1]][None, :, None], self.ax[2][s[2]][None, None, :]

    def _apply(self, s, q, k, mode):
        a = self.d[s]
        if a.size == 0: return
        if mode == "sub": a, q = -a, q
        if mode == "and": a, q = -a, -q
        k = k * 1.6
        if k > 0: h = np.maximum(k - np.abs(a - q), 0) / k; r = np.minimum(a, q) - h * h * h * k / 6
        else: r = np.minimum(a, q)
        self.d[s] = r if mode == "add" else -r

    def fn(self, lo, hi, f, k=0.0, mode="add"):
        pad = k * 1.6 + 3 * self.vox; s, x, y, z = self._win(np.asarray(lo) - pad, np.asarray(hi) + pad); self._apply(s, f(x, y, z).astype(F), k, mode); return self

    def cone(self, a, b, ra, rb, k=0.05, mode="add"):
        """Tapered capsule."""
        a, b = np.asarray(a, F), np.asarray(b, F); m = max(ra, rb); ba = b - a; L = max(float(ba @ ba), 1e-9)
        def f(x, y, z):
            px, py, pz = x - a[0], y - a[1], z - a[2]; t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / L, 0, 1)
            return np.sqrt((px - t * ba[0]) ** 2 + (py - t * ba[1]) ** 2 + (pz - t * ba[2]) ** 2) - (ra + (rb - ra) * t)
        return self.fn(np.minimum(a, b) - m, np.maximum(a, b) + m, f, k, mode)

    def chain(self, pts, k=0.05, mode="add", n=None):
        """Tube through (x, y, z, r) control points. Its own segments merge without a seam."""
        P = catmull(pts, n or (len(pts) - 1) * 6 + 1).astype(F); m = P[:, 3].max(); lo = (P[:, :3] - m).min(0); hi = (P[:, :3] + m).max(0)
        def f(x, y, z):
            out = None
            for p, q in zip(P[:-1], P[1:]):
                ba = q[:3] - p[:3]; L = max(float(ba @ ba), 1e-9); px, py, pz = x - p[0], y - p[1], z - p[2]
                t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / L, 0, 1)
                d = np.sqrt((px - t * ba[0]) ** 2 + (py - t * ba[1]) ** 2 + (pz - t * ba[2]) ** 2) - (p[3] + (q[3] - p[3]) * t)
                out = d if out is None else np.minimum(out, d)
            return out
        return self.fn(lo, hi, f, k, mode)

    def ball(self, c, r, rot=None, k=0.05, mode="add"):
        """Ellipsoid with semi-axes r; rot = (rx, ry, rz) degrees."""
        r = np.broadcast_to(np.asarray(r, F), 3); c = np.asarray(c, F); m = float(r.max())
        R = np.eye(3, dtype=F)
        if rot is not None:
            for a, ax in zip(rot, "XYZ"): R = np.array(Matrix.Rotation(math.radians(a), 3, ax), F) @ R
        def f(x, y, z):
            px, py, pz = x - c[0], y - c[1], z - c[2]
            u = [R[0, i] * px + R[1, i] * py + R[2, i] * pz for i in range(3)]
            k0 = np.sqrt(sum((u[i] / r[i]) ** 2 for i in range(3))); k1 = np.sqrt(sum((u[i] / r[i] ** 2) ** 2 for i in range(3))) + 1e-6
            return k0 * (k0 - 1) / k1
        e = np.sqrt(((R * r) ** 2).sum(1)); return self.fn(c - e, c + e, f, k, mode)

    def strap(self, path, k=0.05, mode="add", n=40, power=2.0):
        """Body swept in the y-z plane: rows of (y, z, half width in x, half height up, half height down)."""
        P = catmull(path, n).astype(F); mw = P[:, 2].max(); mh = max(P[:, 3].max(), P[:, 4].max())
        lo = (-mw, P[:, 0].min() - mh, P[:, 1].min() - mh); hi = (mw, P[:, 0].max() + mh, P[:, 1].max() + mh)
        def f(x, y, z):
            y2, z2 = y[0], z[0]; best = np.full(np.broadcast_shapes(y2.shape, z2.shape), 1e9, F); par = np.zeros((5,) + best.shape, F)
            for p, q in zip(P[:-1], P[1:]):
                by, bz = q[0] - p[0], q[1] - p[1]; L = max(by * by + bz * bz, 1e-9); t = np.clip(((y2 - p[0]) * by + (z2 - p[1]) * bz) / L, 0, 1)
                dy, dz = y2 - p[0] - t * by, z2 - p[1] - t * bz; dd = dy * dy + dz * dz; m = dd < best
                best = np.where(m, dd, best); l = math.sqrt(L); side = (-dy * bz + dz * by) / l; along = (dy * by + dz * bz) / l
                for i, v in enumerate((side, along, *(p[j] + (q[j] - p[j]) * t for j in (2, 3, 4)))): par[i] = np.where(m, v, par[i])
            v, al, w, hu, hd = par; h = np.where(v > 0, hu, hd); X = np.abs(x); r2 = np.minimum(w, h)
            a = X / w; b = np.abs(v)[None] / h; c = (np.abs(al) / r2)[None]
            k0 = ((a ** power + b ** power) ** (2 / power) + c ** 2) ** 0.5; k1 = np.sqrt((X / w ** 2) ** 2 + (v / h ** 2)[None] ** 2 + (al / r2 ** 2)[None] ** 2) + 1e-6
            return k0 * (k0 - 1) / k1
        return self.fn(lo, hi, f, k, mode)

    def scan(self, verts, faces, k=0.1, cut=None, band=0.25):
        """Merge a triangle mesh. cut(x, y, z) is a distance that trims it before merging."""
        lo, hi = verts.min(0) - band, verts.max(0) + band; step = 2 if self.vox < 0.02 else 1
        s, x, y, z = self._win(lo, hi); xs, ys, zs = (a.ravel()[::step] for a in (x, y, z))
        t = BVHTree.FromPolygons(verts.tolist(), faces.tolist()); g = np.full((len(xs), len(ys), len(zs)), band, F); near = t.find_nearest
        vn = np.zeros_like(verts); fn = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
        for i in range(3): np.add.at(vn, faces[:, i], fn)
        for i, a in enumerate(xs):
            for j, b in enumerate(ys):
                for l, c in enumerate(zs):
                    h = near((a, b, c), band)
                    if h[0] is not None: v = Vector((a, b, c)) - h[0]; g[i, j, l] = h[3] if v.dot(h[1]) > 0 else -h[3]
        inside = _flood_inside(g, band)
        g = np.where(inside, -band, g)
        if step == 2: g = _up2(g, [a.size for a in (x, y, z)])
        if cut is not None: q = cut(x, y, z); g = np.maximum(g, q)
        self._apply(s, g, k, "add"); return self

    def at(self, p):
        """Trilinear sample of the field at points."""
        return trilinear(self.d, (np.asarray(p, F) - self.lo) / self.vox)

    def mesh(self):
        v, f = surface_nets(self.d); v = v * self.vox + self.lo
        return v.astype(F), f

    def cavity(self, v, r):
        """0 on flat metal, positive in hollows, negative on edges, at a scale of r cubits."""
        s = max(1, int(round(r / self.vox / 1.7))); occ = np.clip(0.5 - self.d / self.vox, 0, 1)
        return (trilinear(blur(occ, s), (v - self.lo) / self.vox) - 0.5) * 2


def _flood_inside(g, band):
    """Cells never reached from the border without crossing the surface."""
    out = np.zeros(g.shape, bool); free = g > 0; out[0], out[-1], out[:, 0], out[:, -1], out[:, :, 0], out[:, :, -1] = (free[0], free[-1], free[:, 0], free[:, -1], free[:, :, 0], free[:, :, -1])
    while True:
        n = out.copy()
        for ax in range(3):
            a = np.moveaxis(n, ax, 0); fr = np.moveaxis(free, ax, 0)
            for i in range(1, len(a)): a[i] |= a[i - 1] & fr[i]
            for i in range(len(a) - 2, -1, -1): a[i] |= a[i + 1] & fr[i]
        if (n == out).all(): break
        out = n
    return free & ~out


def _up2(g, size):
    for ax, n in enumerate(size):
        t = np.arange(n) / 2; i = np.minimum(t.astype(int), g.shape[ax] - 1); j = np.minimum(i + 1, g.shape[ax] - 1); f = (t - i).astype(F).reshape([-1 if a == ax else 1 for a in range(3)])
        g = np.take(g, i, ax) * (1 - f) + np.take(g, j, ax) * f
    return g


def trilinear(d, q):
    q = np.clip(q, 0, np.array(d.shape) - 1.001); i = q.astype(int); f = q - i; o = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2]); o = o + w * d[i[:, 0] + a, i[:, 1] + b, i[:, 2] + c]
    return o


def surface_nets(d):
    """Quads over the zero level. Returns vertices in grid cells and an (n, 4) face array facing outwards."""
    n = np.array(d.shape); ins = d < 0; c = np.zeros(n - 1, np.uint8)
    for a in (0, 1):
        for b in (0, 1):
            for e in (0, 1): c += ins[a:n[0] - 1 + a, b:n[1] - 1 + b, e:n[2] - 1 + e]
    act = np.argwhere((c > 0) & (c < 8)); idx = np.full(n - 1, -1, np.int64); idx[tuple(act.T)] = np.arange(len(act)); s = np.zeros((len(act), 3)); w = np.zeros(len(act))
    corners = [(a, b, e) for a in (0, 1) for b in (0, 1) for e in (0, 1)]; val = {k: d[tuple((act + k).T)] for k in corners}
    for p in corners:
        for ax in range(3):
            if p[ax]: continue
            q = tuple(1 if i == ax else p[i] for i in range(3)); x, y = val[p], val[q]; m = (x < 0) != (y < 0); t = np.where(m, x / np.where(m, x - y, 1), 0)
            for i in range(3): s[:, i] += m * (p[i] + (t if i == ax else 0))
            w += m
    verts = act + s / w[:, None]; quads = []
    for ax in range(3):
        u, v = [(1, 2), (2, 0), (0, 1)][ax]; a = np.moveaxis(ins, (ax, u, v), (0, 1, 2)); I = np.moveaxis(idx, (ax, u, v), (0, 1, 2)); lo = a[:-1, 1:-1, 1:-1]; hi = a[1:, 1:-1, 1:-1]
        for m, flip in ((lo & ~hi, False), (~lo & hi, True)):
            i, j, k = np.argwhere(m).T; q = np.stack([I[i, j, k], I[i, j + 1, k], I[i, j + 1, k + 1], I[i, j, k + 1]], 1); quads.append(q[:, ::-1] if flip else q)
    return verts, np.concatenate(quads)


# ---------------------------------------------------------------- mesh helpers
def normals(v, f):
    n = np.zeros_like(v); a = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, -1]] - v[f[:, 1]]) if f.shape[1] == 4 else np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for i in range(f.shape[1]): np.add.at(n, f[:, i], a)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def relax(v, f, it=4, lam=0.5, mu=-0.53, mask=None):
    """Taubin smoothing: takes out voxel stepping without shrinking the form."""
    v = v.astype(np.float64); E = np.concatenate([f[:, [i, (i + 1) % f.shape[1]]] for i in range(f.shape[1])]); E = np.concatenate([E, E[:, ::-1]]); deg = np.bincount(E[:, 0], minlength=len(v))[:, None]
    for _ in range(it):
        for l in (lam, mu):
            s = np.stack([np.bincount(E[:, 0], v[E[:, 1], i], len(v)) for i in range(3)], 1) / deg - v; v = v + l * (s if mask is None else s * mask[:, None])
    return v.astype(F)


def to_mesh(name, v, f, material="bronze", wear=None, uv=None, smooth=True, shared=True):
    """Mesh from numpy arrays. f may be (n, 3), (n, 4) or a list of tuples; -1 pads triangles in a quad array."""
    me = bpy.data.meshes.new(name); v = np.asarray(v, F); f = np.asarray(f, np.int32); me.vertices.add(len(v)); me.vertices.foreach_set("co", v.ravel()); k = f.shape[1]
    ln = (f >= 0).sum(1); flat = f.ravel()[f.ravel() >= 0]; me.loops.add(len(flat)); me.loops.foreach_set("vertex_index", flat); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", (np.cumsum(ln) - ln).astype(np.int32))
    me.update(calc_edges=True); me.validate()
    if smooth: me.shade_smooth()
    if wear is not None: set_wear(me, wear)
    if uv is not None: me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, F)[flat].ravel())
    me.materials.append(core.shared(material) if shared else core.plain_material(material)); return me


def arrays(me):
    v = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get("co", v); me.calc_loop_triangles(); f = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", f); return v.reshape(-1, 3), f.reshape(-1, 3)


def set_wear(me, w):
    a = me.color_attributes.get("wear") or me.color_attributes.new("wear", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.concatenate([np.clip(w, 0, 1), np.ones((len(w), 1))], 1).astype(F).ravel()); me.color_attributes.active_color = a


def get_wear(me):
    a = me.color_attributes.get("wear")
    if a is None: return None
    w = np.empty(len(a.data) * 4, F); a.data.foreach_get("color", w); return w.reshape(-1, 4)[:, :3]


def box_uv(me, scale=1.0):
    """Cube projection in cubits, as the library materials expect."""
    uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap"); v = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    pn = np.empty(len(me.polygons) * 3, F); me.polygons.foreach_get("normal", pn); lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt); ax = np.repeat(np.abs(pn.reshape(-1, 3)).argmax(1), lt); c = v[li]
    o = np.where((ax == 0)[:, None], c[:, [1, 2]], np.where((ax == 1)[:, None], c[:, [0, 2]], c[:, [0, 1]])) * scale; uv.data.foreach_set("uv", o.astype(F).ravel()); return me


def obj(name, me, m=None, component=None, part=None):
    o = bpy.data.objects.new(name, me); o.matrix_world = m or Matrix(); o["component"] = component or ""; o["part"] = part or name; bpy.context.scene.collection.objects.link(o); return o


def occlusion(v, n, trees, rays=24, dist=0.6, seed=1, eps=0.01):
    """Share of the hemisphere blocked within dist, 0 open to 1 closed. trees: [(BVHTree, inverse matrix or None)]."""
    r = np.random.default_rng(seed); u = r.normal(size=(rays, 3)); u /= np.linalg.norm(u, axis=1, keepdims=True); out = np.zeros(len(v), F); V_, N_ = v.tolist(), n
    for d in u:
        dd = N_ + d * 0.98; dd /= np.linalg.norm(dd, axis=1, keepdims=True) + 1e-9; o = v + N_ * eps; ol, dl = o.tolist(), dd.tolist()
        for t, inv in trees:
            rc = t.ray_cast
            for i in range(len(ol)):
                if rc(ol[i], dl[i], dist)[0] is not None: out[i] += 1
    return out / rays


def decimated(me, tris, name=None):
    """Copy reduced to about `tris` triangles, keeping the wear layer. If it takes the original's name, the original is renamed."""
    name = name or me.name + ".web"; n = len(arrays(me)[1])
    if name == me.name: me.name = "source"
    if n <= tris: out = me.copy(); out.name = name; return out
    o = bpy.data.objects.new("dec", me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = tris / n; m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); out = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); bpy.data.objects.remove(o); out.name = name; return out


# ---------------------------------------------------------------- shared shaping for cast metal
def cast_skin(v, n, seed=0, amount=1.0, scale=1.0):
    """The slow waver and faint pitting that a lost-wax or loam casting leaves. Returns moved vertices."""
    d = 0.0045 * fbm(v, 0.42 * scale, 3, 0.5, seed) + 0.0012 * fbm(v, 0.07 * scale, 2, 0.5, seed + 9); pit = np.clip(fbm(v, 0.03 * scale, 2, 0.6, seed + 21) - 0.45, 0, 1) * 0.006
    return v + n * ((d - pit) * amount)[:, None]


def wear_from(v, n, cav_fine, cav_wide, ao=None, wet=0.0, seed=0, up_bias=1.0):
    """R edge polish, G grime, B verdigris, from curvature, shelter and where rain sits and runs."""
    ao = np.zeros(len(v), F) if ao is None else ao; blot = fbm(v, 0.5, 4, 0.55, seed + 40); fine = fbm(v, 0.09, 3, 0.6, seed + 50)
    streak = fbm(v * np.array([1, 1, 0.12]), 0.11, 3, 0.6, seed + 60)
    R = np.clip(-cav_fine * 3.2 - 0.12, 0, 1) * (0.65 + 0.5 * blot) * (1 - ao * 0.8); G = np.clip(cav_fine * 2.2 + cav_wide * 1.1 + ao * 0.75 - 0.18 + 0.18 * fine, 0, 1)
    sit = smoothstep(0.25, 0.95, n[:, 2]) * 0.45 * up_bias + smoothstep(0.0, 0.5, streak) * smoothstep(0.75, 0.1, np.abs(n[:, 2])) * 0.28
    B = np.clip((sit + 0.7 * np.clip(cav_fine + cav_wide * 0.6, 0, 1) + wet) * smoothstep(-0.25, 0.55, blot + 0.45 * fine), 0, 1)
    return np.stack([R, G, B * (1 - 0.7 * R)], 1)


# ---------------------------------------------------------------- preview only; the assembler swaps in the real shaders
def preview_metal(name):
    m = bpy.data.materials.get("preview." + name)
    if m: return m
    base, dark = {"bronze": ((0.42, 0.235, 0.095), (0.055, 0.034, 0.02)), "bronzeDark": ((0.24, 0.13, 0.058), (0.035, 0.022, 0.014)), "goldRelief": ((0.95, 0.62, 0.21), (0.30, 0.13, 0.03)), "gold": ((0.95, 0.63, 0.22), (0.32, 0.14, 0.03)), "goldWall": ((0.93, 0.61, 0.21), (0.32, 0.14, 0.03))}.get(name, ((0.5, 0.5, 0.5), (0.2, 0.2, 0.2)))
    m = bpy.data.materials.new("preview." + name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    def nd(t, **kw):
        x = N.new(t)
        for k, v in kw.items(): x.inputs[k].default_value = v
        return x
    def mix(f, a, c):
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA"
        for s, v in ((0, f), (6, a), (7, c)):
            if hasattr(v, "is_output"): L.new(v, x.inputs[s])
            else: x.inputs[s].default_value = v if s == 0 else (*v, 1)
        return x.outputs[2]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "wear"; sp = nd("ShaderNodeSeparateColor"); L.new(at.outputs["Color"], sp.inputs[0]); tc = N.new("ShaderNodeTexCoord")
    n1 = nd("ShaderNodeTexNoise", Scale=3.0, Detail=6.0, Roughness=0.6); n2 = nd("ShaderNodeTexNoise", Scale=38.0, Detail=5.0, Roughness=0.65); L.new(tc.outputs["Object"], n1.inputs["Vector"]); L.new(tc.outputs["Object"], n2.inputs["Vector"])
    gold = name.startswith("gold"); mid = tuple(0.62 * a + 0.38 * d for a, d in zip(base, dark)); hi = tuple(min(1, 1.35 * a) for a in base)
    col = mix(n1.outputs[0], base if gold else mid, base); col = mix(sp.outputs[1], col, dark); col = mix(sp.outputs[0], col, hi)
    def math_(op, a, c, d=None):
        x = N.new("ShaderNodeMath"); x.operation = op; x.use_clamp = op != "MULTIPLY_ADD"
        for i, v in enumerate((a, c, d)):
            if v is None: continue
            if hasattr(v, "is_output"): L.new(v, x.inputs[i])
            else: x.inputs[i].default_value = v
        return x.outputs[0]
    patina = math_("MULTIPLY", sp.outputs[2], 0.0 if gold else 0.75); col = mix(patina, col, (0.10, 0.20, 0.155)); L.new(col, b.inputs["Base Color"])
    L.new(math_("SUBTRACT", 1.0, math_("MULTIPLY", patina, 0.9)), b.inputs["Metallic"])
    r = math_("MULTIPLY_ADD", n2.outputs[0], 0.22, 0.13 if gold else 0.24); r = math_("ADD", r, math_("MULTIPLY", sp.outputs[1], 0.35)); r = math_("SUBTRACT", r, math_("MULTIPLY", sp.outputs[0], 0.14)); L.new(math_("ADD", r, math_("MULTIPLY", patina, 0.4)), b.inputs["Roughness"])
    bp = nd("ShaderNodeBump", Strength=0.10 if gold else 0.18, Distance=0.012); L.new(n2.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m


def preview_water():
    m = bpy.data.materials.get("preview.water")
    if m: return m
    m = bpy.data.materials.new("preview.water"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.75, 0.9, 0.88, 1); b.inputs["Roughness"].default_value = 0.02; b.inputs["IOR"].default_value = 1.33; b.inputs["Transmission Weight"].default_value = 1.0; return m


def preview(objs):
    """Put the finished library materials on the given objects, for a judging render."""
    try: import materials as M; get = M.get
    except Exception as e: print("own preview shaders:", e); get = lambda n: preview_water() if n == "water" else preview_metal(n)
    for me in {o.data for o in objs if o.type == "MESH"}:
        for i, s in enumerate(me.materials):
            if s and s.get("shared"): me.materials[i] = get(s.name.split(".")[0])


def court_light(strength=1.0, sun=(0.75, 0.0, -0.9), floor=True, floor_z=0.0):
    """Open court: warm low sun, blue sky, pale paving to bounce. For judging bronze."""
    s = bpy.context.scene; w = bpy.data.worlds.new("sky"); s.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; bg = N["Background"]
    g = N.new("ShaderNodeTexGradient"); tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, math.pi / 2, 0); mp.inputs["Location"].default_value = (0, 0, 0)
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements; e[0].position = 0.0; e[0].color = (0.32, 0.27, 0.21, 1); e[1].position = 1.0; e[1].color = (0.16, 0.30, 0.62, 1)
    for p, c in ((0.495, (0.36, 0.31, 0.25, 1)), (0.51, (0.80, 0.76, 0.70, 1)), (0.66, (0.42, 0.55, 0.78, 1))): x = e.new(p); x.color = c
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sx.inputs[0]); ma = N.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"; ma.inputs[1].default_value = 0.5; ma.inputs[2].default_value = 0.5; L.new(sx.outputs[2], ma.inputs[0]); L.new(ma.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.75 * strength
    for x in (g, mp): N.remove(x)
    l = bpy.data.lights.new("sun", "SUN"); l.energy = 3.6 * strength; l.angle = 0.0093; l.color = (1, 0.9, 0.76); o = bpy.data.objects.new("sun", l); o.rotation_euler = sun; s.collection.objects.link(o)
    if floor:
        me = bpy.data.meshes.new("floor"); me.from_pydata([(-80, -80, floor_z), (80, -80, floor_z), (80, 80, floor_z), (-80, 80, floor_z)], [], [(0, 1, 2, 3)]); m = bpy.data.materials.new("floor"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
        t = m.node_tree.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 60; t.inputs["Detail"].default_value = 8; r = m.node_tree.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].color = (0.30, 0.25, 0.19, 1); r.color_ramp.elements[1].color = (0.50, 0.43, 0.33, 1); m.node_tree.links.new(t.outputs[0], r.inputs[0]); m.node_tree.links.new(r.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.9
        me.materials.append(m); s.collection.objects.link(bpy.data.objects.new("floor", me))


def eye(pos, target, lens=50):
    """Camera in Blender space, for asset-local judging renders."""
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); bpy.context.scene.collection.objects.link(o); o.location = pos; c.lens = lens; c.clip_start = 0.01; c.clip_end = 5000
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.camera = o; return o


def quick(path, items, views, size=(620, 520), metal="bronze", sun=(-.45, .50, .74), sun_cam=True, fast=False):
    """Single-threaded traced turnaround for judging form without the render lock. items: [(verts, faces, wear or None)] in one space.
    views: (azimuth, elevation[, centre, width]) degrees, orthographic; azimuth 0 looks at the -Y side."""
    vs, ts, ws, off = [], [], [], 0
    for v, f, w in items:
        f = np.asarray(f); t = f if f.shape[1] == 3 else np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); vs.append(v); ts.append(t + off); ws.append(np.zeros((len(v), 3), F) if w is None else w); off += len(v)
    V_, T_, W_ = np.concatenate(vs).astype(F), np.concatenate(ts), np.concatenate(ws); N_ = normals(V_, T_); tree = BVHTree.FromPolygons(V_.tolist(), T_.tolist()); rc = tree.ray_cast; W, H = size; tiles = []; base = {"bronze": (.60, .36, .17), "gold": (1.0, .70, .30), "clay": (.6, .56, .5)}[metal]; base = np.array(base)
    def env(d, rough):
        z = d[:, 2]; sky = np.stack([np.interp(z, [-1, -.12, .0, .10, .5, 1], c) for c in ((.20, .34, .40, .85, .45, .22), (.16, .28, .33, .82, .55, .34), (.12, .21, .26, .78, .74, .62))], 1); return sky
    for vw in views:
        a, e = math.radians(vw[0]), math.radians(vw[1]); fwd = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]); right = np.array([math.cos(a), math.sin(a), 0]); up = np.cross(fwd, right); up = up if up[2] > -1e-6 else -up
        c = np.array(vw[2]) if len(vw) > 2 else (V_.min(0) + V_.max(0)) / 2; q0, q1 = (V_ - c) @ right, (V_ - c) @ up; w = vw[3] if len(vw) > 3 else max(2 * np.abs(q0).max(), 2 * np.abs(q1).max() * W / H) * 1.04; far = float(np.linalg.norm(np.ptp(V_, 0))) * 1.2; px, py = np.meshgrid((np.arange(W) + .5) / W * w - w / 2, (H / 2 - np.arange(H) - .5) / W * w)
        o = c + px.ravel()[:, None] * right + py.ravel()[:, None] * up + fwd * far; dl = (-fwd).tolist(); hit = np.full(len(o), -1); loc = np.zeros((len(o), 3))
        for i, p in enumerate(o.tolist()):
            h = rc(p, dl)
            if h[0] is not None: hit[i] = h[2]; loc[i] = h[0]
        m = np.flatnonzero(hit >= 0); P = loc[m]; tr = T_[hit[m]]; A, B, C = V_[tr[:, 0]], V_[tr[:, 1]], V_[tr[:, 2]]; ab, ac, ap = B - A, C - A, P - A; d00, d01, d11, d20, d21 = (ab * ab).sum(1), (ab * ac).sum(1), (ac * ac).sum(1), (ap * ab).sum(1), (ap * ac).sum(1); den = d00 * d11 - d01 * d01 + 1e-20; b1 = np.clip((d11 * d20 - d01 * d21) / den, 0, 1)[:, None]; b2 = np.clip((d00 * d21 - d01 * d20) / den, 0, 1)[:, None]; b0 = 1 - b1 - b2
        n = N_[tr[:, 0]] * b0 + N_[tr[:, 1]] * b1 + N_[tr[:, 2]] * b2; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; we = W_[tr[:, 0]] * b0 + W_[tr[:, 1]] * b1 + W_[tr[:, 2]] * b2
        L = np.array(sun, float); L = L[0] * right + L[1] * fwd + L[2] * np.array([0, 0, 1.0]) if sun_cam else L; L /= np.linalg.norm(L); eps = w * .002; O = P + n * eps
        def cast(D):
            ol, d_ = O.tolist(), np.broadcast_to(D, O.shape).tolist(); return np.fromiter((rc(x, y)[0] is not None for x, y in zip(ol, d_)), bool, len(ol))
        sh = 1.0 - cast(L); r = 2 * (n @ fwd)[:, None] * n - fwd; ro = np.zeros(len(P), bool) if fast else cast(r); rng = np.random.default_rng(0); ao = np.zeros(len(P))
        for k in range(1 if fast else 3): u = rng.normal(size=O.shape); u /= np.linalg.norm(u, axis=1, keepdims=True); ao += cast(n + u * .95)
        ao = 1 - ao / (1 if fast else 3); im = np.zeros(W * H); im[m] = ao; cnt = np.zeros(W * H); cnt[m] = 1; dep = np.full(W * H, 0.0); dep[m] = (P @ fwd); ao = (blur(im.reshape(H, W), 2) / np.maximum(blur(cnt.reshape(H, W), 2), 1e-3)).ravel()[m]
        R, G, Bv = np.clip(we, 0, 1).T; nl = np.clip(n @ L, 0, 1); hv = L + fwd; hv /= np.linalg.norm(hv); nh = np.clip(n @ hv, 0, 1); rough = np.clip(.42 + .3 * G + .35 * Bv - .15 * R, .16, 1); pw = 2 / rough ** 3.2; spec = nh ** pw[:] * (pw + 2) / 14 * sh; film = np.clip(.45 + .5 * G - .5 * R, 0, 1) if metal == "bronze" else .5 * G
        if metal == "clay": col = base * ((.35 * ao + .85 * nl * sh)[:, None])
        else:
            tn = base * (1 - .62 * film[:, None]); g = np.array([.18, .33, .26]); mt = (1 - .85 * Bv)[:, None]; refl = np.where(ro[:, None], .16 * tn * (.4 + ao[:, None]), env(r, rough)); col = tn * refl * mt * (.35 + .65 * ao[:, None]) + tn * (nl * sh * .55 + .22 * ao)[:, None] * (.55 + .45 * (1 - mt)) + tn * spec[:, None] * .55 * mt + g * (Bv * (.9 * nl * sh + .3 * ao))[:, None] * .75
        img = np.full((W * H, 3), .42); img[m] = col; tiles.append(img.reshape(H, W, 3))
    cols = min(3, len(tiles)); rows = math.ceil(len(tiles) / cols); sheet = np.full((rows * H, cols * W, 3), .3)
    for i, t in enumerate(tiles): sheet[(i // cols) * H:(i // cols + 1) * H, (i % cols) * W:(i % cols + 1) * W] = t
    x = sheet * 1.15; x = x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14); write_png(path, np.clip(x, 0, 1) ** (1 / 2.2))


def write_png(path, img):
    import zlib
    a = (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8); h, w = a.shape[:2]; a = a.reshape(h, w, -1); ct = {1: 0, 3: 2, 4: 6}[a.shape[2]]
    raw = b"".join(b"\0" + a[i].tobytes() for i in range(h)); ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    pathlib.Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 6)) + ch(b"IEND", b""))


# ---------------------------------------------------------------- turned work, web copies
def profile(pts, n, corner=0.0):
    """Even samples (r, z) along a turned profile. Points are (r, z) or (r, z, 'c') for a crisp corner; the rest run smooth."""
    out, run = [], []
    def flush():
        if len(run) > 1: out.append(catmull([p[:2] for p in run], max(2, (len(run) - 1) * 24)))
    for p in pts:
        run.append(p)
        if len(p) > 2: flush(); run = [p]
    flush(); P = np.concatenate(out); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; keep = np.r_[True, np.diff(L) > 1e-9]; P, L = P[keep], L[keep]; t = np.linspace(0, L[-1], n)
    return np.stack([np.interp(t, L, P[:, i]) for i in range(2)], 1), t


def lathe(P, seg, a0=0.0, a1=2 * math.pi):
    """Turn (r, z) samples about z. Returns (rows, seg) grids of radius, angle, height and a face list; the caller may displace."""
    full = abs(a1 - a0 - 2 * math.pi) < 1e-6; a = np.linspace(a0, a1, seg, endpoint=not full); R = np.repeat(P[:, :1], seg, 1); Z = np.repeat(P[:, 1:], seg, 1); A = np.repeat(a[None], len(P), 0); i = np.arange(len(P) * seg).reshape(len(P), seg); j = np.roll(i, -1, 1) if full else i
    if not full: i, j = i[:, :-1], i[:, 1:]
    return R, A, Z, np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)


def polar(R, A, Z): return np.stack([R * np.cos(A), R * np.sin(A), Z], -1).reshape(-1, 3).astype(F)


def tint(w, metal="bronze"):
    """Wear expressed as a plain multiply colour, so the web copy looks right in any viewer."""
    r, g, b = w.T; c = np.stack([1 - .62 * g, 1 - .66 * g, 1 - .70 * g], 1) + .10 * r[:, None]
    if metal.startswith("bronze"): c = c * (1 - b[:, None] * .8) + np.array([.42, .72, .58]) * b[:, None] * .8
    return np.clip(c, .04, 1)


def bake_normal(high, low, size=1024, cage=0.03, name=None, first=None, paint=None):
    """Tangent normal map of `high` on `low` (mesh datablocks sharing one space), traced on one thread so it needs no turn at the renderer.
    The frame is the one a viewer derives from texture gradients, since the web copy ships no tangents. Returns an image array, top row first.
    first: keep the present layout and trace only that many leading polygons, for tiles that repeat. paint: colours of the high vertices, traced to a second image."""
    if first is None: _unwrap(low)
    hv, hf = arrays(high); hn = np.empty(len(high.vertices) * 3, F); high.vertex_normals.foreach_get("vector", hn); hn = hn.reshape(-1, 3); tree = BVHTree.FromPolygons(hv.tolist(), hf.tolist()); ray = tree.ray_cast
    low.calc_loop_triangles(); m = len(low.loop_triangles); lt = np.empty(m * 3, np.int32); low.loop_triangles.foreach_get("loops", lt); lt = lt.reshape(-1, 3); pi_ = np.empty(m, np.int32); low.loop_triangles.foreach_get("polygon_index", pi_); lt = lt if first is None else lt[pi_ < first]; vi = np.empty(len(low.loops), np.int32); low.loops.foreach_get("vertex_index", vi); co = np.empty(len(low.vertices) * 3, F); low.vertices.foreach_get("co", co); co = co.reshape(-1, 3); cn = np.empty(len(low.loops) * 3, F); low.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3); uv = np.empty(len(low.loops) * 2, F); low.uv_layers["bake"].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2) * size - .5
    ix, iy, org, nor, gu, gv = [], [], [], [], [], []
    for t in lt:
        a, b, c = uv[t]; e1, e2 = b - a, c - a; det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9: continue
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0); hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, size); X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); x, y = X.ravel() - a[0], Y.ravel() - a[1]; u = (x * e2[1] - y * e2[0]) / det; v = (y * e1[0] - x * e1[1]) / det; k = (u > -.02) & (v > -.02) & (u + v < 1.02)
        if not k.any(): continue
        u, v = u[k][:, None], v[k][:, None]; P, N = co[vi[t]], cn[t]; d1, d2 = P[1] - P[0], P[2] - P[0]; ix.append(X.ravel()[k]); iy.append(Y.ravel()[k]); org.append(P[0] + u * d1 + v * d2); nor.append(N[0] * (1 - u - v) + N[1] * u + N[2] * v); g = lambda q: np.repeat(q[None], len(u), 0); gu.append(g((d1 * e2[1] - d2 * e1[1]) / det)); gv.append(g((d2 * e1[0] - d1 * e2[0]) / det))
    ix, iy, org, nor, gu, gv = (np.concatenate(q) for q in (ix, iy, org, nor, gu, gv)); nor /= np.linalg.norm(nor, axis=1, keepdims=True) + 1e-9; O = (org + nor * cage).tolist(); D = (-nor).tolist(); hit = np.full(len(O), -1); loc = org.copy(); far = cage * 2.5
    for i in range(len(O)):
        h = ray(O[i], D[i], far)
        if h[2] is not None: hit[i] = h[2]; loc[i] = h[0]
    ok = hit >= 0; T3 = hf[hit[ok]]; A, B, C = hv[T3[:, 0]], hv[T3[:, 1]], hv[T3[:, 2]]; q = loc[ok] - A; e1, e2 = B - A, C - A; d00, d01, d11 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1); d20, d21 = (q * e1).sum(1), (q * e2).sum(1); den = d00 * d11 - d01 * d01 + 1e-20; b1 = np.clip((d11 * d20 - d01 * d21) / den, 0, 1)[:, None]; b2 = np.clip((d00 * d21 - d01 * d20) / den, 0, 1)[:, None]
    n = nor.copy(); n[ok] = hn[T3[:, 0]] * (1 - b1 - b2) + hn[T3[:, 1]] * b1 + hn[T3[:, 2]] * b2; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; n = np.where((n * nor).sum(1, keepdims=True) < .05, nor, n); pl = lambda g: (lambda t: t / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-12))(g - nor * (g * nor).sum(1, keepdims=True)); tx, ty = pl(gu), pl(gv); out = np.stack([(n * tx).sum(1), (n * ty).sum(1), np.maximum((n * nor).sum(1), .05)], 1); out /= np.linalg.norm(out, axis=1, keepdims=True)
    tone = np.ones((size, size, 3), F)
    if paint is not None: k = np.ones((len(ok), 3), F); k[ok] = paint[T3[:, 0]] * (1 - b1 - b2) + paint[T3[:, 1]] * b1 + paint[T3[:, 2]] * b2; tone[iy, ix] = k
    img = np.zeros((size, size, 3), F); wt = np.zeros((size, size), F); img[iy, ix] = out; wt[iy, ix] = 1
    for _ in range(6):                                   # bleed past the island edges
        s_ = sum(np.roll(img * wt[..., None], r, ax) for ax in (0, 1) for r in (-1, 1)); c = sum(np.roll(wt, r, ax) for ax in (0, 1) for r in (-1, 1)); e = (wt == 0) & (c > 0); img[e] = s_[e] / c[e][:, None]; wt[e] = 1
    img[wt == 0] = (0, 0, 1); print(f"[bake] {name or low.name} {size} px, {ok.mean():.0%} hit", flush=True); res = (img / (np.linalg.norm(img, axis=-1, keepdims=True) + 1e-9) * .5 + .5)[::-1].astype(F); return res if paint is None else (res, tone[::-1])


def _unwrap(low):
    l = obj("bake.low", low); bpy.context.view_layer.update()
    for o in bpy.context.scene.objects: o.select_set(False)
    l.select_set(True); bpy.context.view_layer.objects.active = l
    if not low.uv_layers.get("bake"): low.uv_layers.new(name="bake")
    low.uv_layers.active = low.uv_layers["bake"]; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.004); bpy.ops.uv.pack_islands(margin=0.004); bpy.ops.object.mode_set(mode="OBJECT"); bpy.data.objects.remove(l)


def thin(P, tol):
    """Indices of the points of a line that keep it within tol."""
    keep = {0, len(P) - 1}; todo = [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2: continue
        d = P[b] - P[a]; q = P[a + 1:b] - P[a]; t = np.clip(q @ d / (d @ d + 1e-12), 0, 1); e = np.linalg.norm(q - t[:, None] * d, axis=1); k = int(e.argmax())
        if e[k] > tol: k += a + 1; keep.add(k); todo += [(a, k), (k, b)]
    return sorted(keep)


WEB_MAT = {"bronze": ((.50, .29, .125), .36, 1), "bronzeDark": ((.27, .155, .075), .46, 1), "goldRelief": ((.93, .64, .25), .32, 1), "gold": ((.95, .66, .26), .24, 1), "water": ((.05, .12, .12), .04, 0), "stoneDark": ((.5, .4, .27), .85, 0)}


def jpeg(img, quality):
    """Encoded bytes of a Blender image or an (h, w, 3) array in 0..1, first row at the top."""
    if isinstance(img, np.ndarray):
        h, w = img.shape[:2]; b = bpy.data.images.new("enc", w, h, alpha=False); b.colorspace_settings.name = "Non-Color"; b.pixels.foreach_set(np.concatenate([np.clip(img[::-1], 0, 1), np.ones((h, w, 1))], -1).astype(F).ravel()); img = b
    p = core.WORK / "encode.tmp.jpg"; img.file_format = "JPEG"; img.save(filepath=str(p), quality=quality); d = p.read_bytes(); p.unlink(); return d


def web_mesh(me, material, normal=None, colour=None, flat=None):
    """Note how a reduced mesh is to be written. flat: a constant normal, for tiles whose map already holds the whole shape."""
    WEBINFO[me.name] = dict(material=material, normal=normal, colour=colour, flat=flat); return me


WEBINFO = {}


def _web_arrays(me, flat):
    me.calc_loop_triangles(); nl = len(me.loops); vi = np.empty(nl, np.int32); me.loops.foreach_get("vertex_index", vi); co = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); n = np.empty(nl * 3, F); me.corner_normals.foreach_get("vector", n); n = n.reshape(-1, 3)
    if flat is not None: n[:] = flat
    lt = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("loops", lt); u = me.uv_layers.get("bake") or me.uv_layers.get("web"); uv = None
    if u: uv = np.empty(nl * 2, F); u.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2).copy(); uv[:, 1] = 1 - uv[:, 1]
    w = get_wear(me); base = WEBINFO[me.name]["material"]; col = None if w is None or WEBINFO[me.name]["colour"] is not None else tint(w, base)[vi]
    key = np.concatenate([vi[:, None].astype(np.float64), np.round(n, 2)] + ([np.round(uv, 5)] if uv is not None else []), 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); ax = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
    return ax(co[vi[first]]), ax(n[first]), None if uv is None else uv[first], None if col is None else col[first], inv[lt]


def save_glb(name, objs, budget, quality=80):
    """Write public/assets/<name>.glb in model axes: one mesh per shape, one node per copy, bare library material names."""
    blob, views, acc, meshes, mats, images, texs, nodes, idx, mkey = bytearray(), [], [], [], [], [], [], [], {}, {}
    def view(b, target=None): blob.extend(b"\0" * (-len(blob) % 4)); views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(b), **({"target": target} if target else {})}); blob.extend(b); return len(views) - 1
    def accessor(a, ct, ty, target, norm=False): a = np.ascontiguousarray(a); acc.append({"bufferView": view(a.tobytes(), target), "componentType": ct, "count": len(a), "type": ty, **({"normalized": True} if norm else {}), **({"min": [float(x) for x in a.min(0)], "max": [float(x) for x in a.max(0)]} if ty == "VEC3" and target == 34962 and ct == 5126 else {})}); return len(acc) - 1
    def texture(d): images.append({"bufferView": view(d), "mimeType": "image/jpeg"}); texs.append({"source": len(images) - 1, "sampler": 0}); return len(texs) - 1
    def material(inf):
        k = (inf["material"], id(inf["normal"]), id(inf["colour"]))
        if k not in mkey:
            c, r, m = WEB_MAT[inf["material"]]; d = {"name": inf["material"], "pbrMetallicRoughness": {"baseColorFactor": [*c, 1], "metallicFactor": m, "roughnessFactor": r}}
            if inf["normal"] is not None: d["normalTexture"] = {"index": tex(inf["normal"])}
            if inf["colour"] is not None: d["pbrMetallicRoughness"]["baseColorTexture"] = {"index": tex(inf["colour"])}
            mats.append(d); mkey[k] = len(mats) - 1
        return mkey[k]
    tk = {}
    def tex(im):
        if id(im) not in tk: tk[id(im)] = texture(im if isinstance(im, bytes) else jpeg(im, quality))
        return tk[id(im)]
    flat = 0
    for o in objs:
        me = o.data
        if me.name not in idx:
            inf = WEBINFO[me.name]; v, n, uv, c, f = _web_arrays(me, inf["flat"]); at = {"POSITION": accessor(v.astype(F), 5126, "VEC3", 34962), "NORMAL": accessor(n.astype(F), 5126, "VEC3", 34962)}
            if uv is not None: at["TEXCOORD_0"] = accessor(uv.astype(F), 5126, "VEC2", 34962)
            if c is not None: at["COLOR_0"] = accessor((np.concatenate([c, np.ones((len(c), 1))], 1) * 255 + .5).astype(np.uint8), 5121, "VEC4", 34962, True)
            small = len(v) < 65536; meshes.append({"name": me.name, "primitives": [{"attributes": at, "indices": accessor(f.astype(np.uint16 if small else np.uint32), 5123 if small else 5125, "SCALAR", 34963), "material": material(inf)}]}); idx[me.name] = (len(meshes) - 1, len(f) // 3)
        i, t = idx[me.name]; flat += t; M = core.AXES.inverted() @ o.matrix_world @ core.AXES; nodes.append({"name": o["part"], "mesh": i, "matrix": [float(M[r][c]) for c in range(4) for r in range(4)], "extras": {"component": o["component"], "part": o["part"]}})
    g = {"asset": {"version": "2.0", "generator": "temple studio"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "materials": mats, "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob) + (-len(blob) % 4)}]}
    if images: g.update(images=images, textures=texs, samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}])
    blob += b"\0" * (-len(blob) % 4); j = json.dumps(g, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); p = WEB / f"{name}.glb"; p.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    img = sum(views[i["bufferView"]]["byteLength"] for i in images); print(f"[glb] {name}: {flat} triangles of {budget}, {sum(t for _, t in idx.values())} unique, {p.stat().st_size / 1e6:.2f} MB, maps {img / 1e6:.2f} MB, {len(nodes)} nodes", flush=True); assert flat <= budget and img < 1.2e6, f"{name}: over budget"; return flat


class Atlas:
    """Shared normal and colour maps for height-field tiles; shelves packed tallest first."""
    def __init__(self, size=2048): self.n = size; self.nor = np.zeros((size, size, 3), F) + [.5, .5, 1]; self.col = np.ones((size, size, 3), F); self.x = self.y = self.shelf = 2; self.box = {}
    def add(self, key, c, ppc, gain=1.0):
        w, h = int(round(c.w * ppc)), int(round(c.h * ppc))
        if self.x + w + 2 > self.n: self.x = 2; self.y += self.shelf + 4; self.shelf = 0
        assert self.y + h + 2 <= self.n, "atlas full"; self.shelf = max(self.shelf, h); x, y = self.x, self.y; self.x += w + 4
        def grab(a, pad=2):
            u = np.clip((np.arange(-pad, w + pad) + .5) / w, 0, 1) * (c.nx - 1); v = np.clip(1 - (np.arange(-pad, h + pad) + .5) / h, 0, 1) * (c.ny - 1); i = np.minimum(u.astype(int), c.nx - 2); j = np.minimum(v.astype(int), c.ny - 2); fu, fv = (u - i)[None], (v - j)[:, None]; return a[j][:, i] * (1 - fu) * (1 - fv) + a[j][:, i + 1] * fu * (1 - fv) + a[j + 1][:, i] * (1 - fu) * fv + a[j + 1][:, i + 1] * fu * fv
        k = max(1, int(round(.5 / ppc / c.res))); H = blur(c.H, k); gy, gx = np.gradient(H, c.res); m = np.stack([-gx * gain, -gy * gain, np.ones_like(H)], -1); m /= np.linalg.norm(m, axis=-1, keepdims=True); s = (slice(y - 2, y + h + 2), slice(x - 2, x + w + 2)); self.nor[s] = np.stack([grab(m[..., i]) for i in range(3)], -1) * .5 + .5
        occ = np.clip(1 - np.clip(blur(c.H, 5) - c.H, 0, 1) * 9 - np.clip(blur(c.H, 14) - c.H, 0, 1) * 5, .25, 1); occ = grab(occ)[..., None]; self.col[s] = np.concatenate([occ ** .55, occ ** .85, occ ** 1.25], -1); self.box[key] = (x / self.n, y / self.n, w / self.n, h / self.n); return self
    def uv(self, me, key, w, h):
        x, y, bw, bh = self.box[key]; vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); co = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)[vi]; u = np.clip(co[:, 0] / w + .5, 0, 1); v = np.clip(co[:, 1] / h, 0, 1); me.uv_layers.new(name="web").data.foreach_set("uv", np.stack([x + u * bw, 1 - (y + (1 - v) * bh)], 1).astype(F).ravel())


# ---------------------------------------------------------------- low relief
def _poly_sdf_grid(X, Y, poly):
    a = np.asarray(poly, F); b = np.roll(a, -1, 0); d = np.full(X.shape, 1e9, F); s = np.ones(X.shape, F)
    for u, v in zip(a, b):
        ex, ey = v - u; wx, wy = X - u[0], Y - u[1]; t = np.clip((wx * ex + wy * ey) / max(ex * ex + ey * ey, 1e-12), 0, 1); qx, qy = wx - t * ex, wy - t * ey; d = np.minimum(d, qx * qx + qy * qy)
        c1, c2, c3 = Y >= u[1], Y < v[1], ex * wy > ey * wx; s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


class Carving:
    """A panel cut in low relief. Heights are cubits above the back of the panel; later marks lie over earlier ones."""
    def __init__(self, w, h, res=0.01, ground=0.02, seed=0):
        self.w, self.h, self.res, self.seed = w, h, res, seed; self.nx, self.ny = int(round(w / res)) + 1, int(round(h / res)) + 1
        self.X, self.Y = np.meshgrid(np.linspace(-w / 2, w / 2, self.nx, dtype=F), np.linspace(0, h, self.ny, dtype=F)); self.H = np.full(self.X.shape, ground, F); self.g0 = ground; self.mask = np.zeros(self.X.shape, F); self.flip = 1

    def _win(self, P, pad):
        x = P[:, 0]; r = self.res; i0, i1 = int(max(0, (x.min() - pad + self.w / 2) / r)), int(min(self.nx, (x.max() + pad + self.w / 2) / r + 2)); j0, j1 = int(max(0, (P[:, 1].min() - pad) / r)), int(min(self.ny, (P[:, 1].max() + pad) / r + 2)); return slice(j0, max(j0, j1)), slice(i0, max(i0, i1))

    def _lay(self, s, d, h, soft, mode="over"):
        a = smoothstep(-soft * .4, soft, d); cur = self.H[s]
        if mode == "over": self.H[s] = cur * (1 - a) + h * a
        elif mode == "max": self.H[s] = np.maximum(cur, cur * (1 - a) + h * a)
        elif mode == "add": self.H[s] = cur + h * a
        self.mask[s] = np.maximum(self.mask[s], a)

    def shape(self, pts, level, rise, r, soft=None, spline=True, detail=None, mode="over", n=6):
        """Closed outline, domed over a border of width r."""
        P = np.asarray(pts, float) * [self.flip, 1]
        if spline: m = len(P); Q = np.vstack([P[-1:], P, P[:2]]); P = np.concatenate([catmull(Q[i:i + 4], 3 * n + 1)[n:2 * n] for i in range(m)])
        s = self._win(P, .06); X, Y = self.X[s], self.Y[s]
        if X.size == 0: return self
        d = -_poly_sdf_grid(X, Y, P); t = np.clip(d / r, 0, 1); h = level + rise * np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))
        if detail is not None: h = h + detail(X * self.flip, Y, d)
        self._lay(s, d, h, soft or self.res * 2.2, mode); return self

    def stroke(self, pts, level, rise, detail=None, soft=None, power=.5, mode="over", n=None, tilt=0.0, flat=0.0):
        """Rounded ridge through (x, y, radius) control points. detail(u, v, w): u along 0..1, v side -1..1, w radius."""
        P = catmull(np.asarray(pts, float) * [self.flip, 1, 1], n or max(8, (len(pts) - 1) * 10)).astype(F); s = self._win(P, P[:, 2].max() + .05); X, Y = self.X[s], self.Y[s]
        if X.size == 0: return self
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; L /= L[-1]; best = np.full(X.shape, 1e9, F); U = np.zeros(X.shape, F); VV = np.zeros(X.shape, F); R = np.full(X.shape, 1e-4, F)
        for i in range(len(P) - 1):
            ex, ey = P[i + 1, :2] - P[i, :2]; l2 = ex * ex + ey * ey + 1e-12; wx, wy = X - P[i, 0], Y - P[i, 1]; t = np.clip((wx * ex + wy * ey) / l2, 0, 1); rr = P[i, 2] + (P[i + 1, 2] - P[i, 2]) * t; dd = np.hypot(wx - t * ex, wy - t * ey); m = dd - rr < best
            best = np.where(m, dd - rr, best); U = np.where(m, L[i] + (L[i + 1] - L[i]) * t, U); VV = np.where(m, np.sign(ex * wy - ey * wx) * dd * self.flip, VV); R = np.where(m, rr, R)
        d = -best; v = np.clip(VV / np.maximum(R, 1e-4), -1, 1); t = np.clip((1 - np.abs(v)) / max(1 - flat, 1e-3), 0, 1); h = level + rise * np.clip(1 - (1 - t) ** 2, 0, 1) ** power + tilt * v
        if detail is not None: h = h + detail(U, v, R)
        self._lay(s, d, h, soft or self.res * 1.8, mode); return self

    def groove(self, pts, width, depth):
        P = catmull(np.asarray(pts, float)[:, :2] * [self.flip, 1], max(8, (len(pts) - 1) * 8)).astype(F); s = self._win(P, width * 3); X, Y = self.X[s], self.Y[s]; b = np.full(X.shape, 1e9, F)
        if X.size == 0: return self
        for p, q in zip(P[:-1], P[1:]):
            ex, ey = q - p; t = np.clip(((X - p[0]) * ex + (Y - p[1]) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1); b = np.minimum(b, np.hypot(X - p[0] - t * ex, Y - p[1] - t * ey))
        self.H[s] -= depth * np.exp(-(b / width) ** 2); return self

    def dot(self, x, y, r, level, rise, squash=1.0): return self.stroke([(x - 1e-3, y - r * (squash - 1), r), (x + 1e-3, y + r * (squash - 1), r)], level, rise, n=4)

    def feather(self, a, b, w, level, rise=.018, bend=.0, tilt=.010, blunt=.75, barbs=True):
        """One feather from root a to tip b with quill, slanted barbs and a rounded end, one edge riding over its neighbour."""
        a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; l = np.linalg.norm(d); nrm = np.array([-d[1], d[0]]) / l; pts = [(*(a + d * u + nrm * bend * l * math.sin(math.pi * u)), w * k) for u, k in ((0, .55), (.25, .85), (.55, 1.0), (.8, .95), (1 - w * .55 / l, blunt))]
        def det(u, v, r): return .006 * np.exp(-(v / .13) ** 2) * (1 - .6 * u) + (.0030 * np.sin((u * l / (w * .30) - np.abs(v) * 1.5) * 2 * math.pi) * (np.abs(v) > .16) * (1 - np.abs(v) ** 6) if barbs else 0)
        return self.stroke(pts, level, rise, det, tilt=tilt, flat=.45)

    def finish(self, soft=1, undercut=.55, tool=1.0, clean=None):
        """Cut a shadow line round the figures, leave gouge marks on the ground, soften as sheet gold laid over carving does."""
        out = blur(self.mask, 5); rim = np.clip(out * (1 - self.mask) * 2.2, 0, 1); H = self.H - .010 * rim * (self.mask < .5); P2 = np.stack([self.X, self.Y], -1); g = (1 - np.clip(self.mask, 0, 1)); q = P2.reshape(-1, 2); w = vnoise(q, .6, self.seed + 3).reshape(H.shape)
        cell = np.stack([(self.X + .25 * w) / .055, (self.Y + .4 * w * self.X) / .26], -1).reshape(-1, 2); gouge = np.abs(np.mod(cell[:, 0] + .8 * vnoise(cell, 1.7, self.seed + 5), 1) - .5).reshape(H.shape); H = H + tool * g * (.0042 * gouge + .0035 * fbm(q, .5, 3, .5, self.seed + 6).reshape(H.shape)); H = H + tool * (1 - g) * .0016 * fbm(q, .10, 3, .55, self.seed + 7).reshape(H.shape)
        self.H = blur(H, soft) if soft else H; self.undercut = undercut; return self

    def mesh(self, z0=-.012):
        """Vertices (x, y, height) with the upper edges pushed out over the ground a little, faces, and wear."""
        S_ = blur(self.H, 2); gy, gx = np.gradient(S_, self.res); k = self.undercut * np.clip((self.H - self.g0) / .08, 0, 1) * .055; edge = np.minimum.reduce([self.X + self.w / 2, self.w / 2 - self.X, self.Y, self.h - self.Y]); k = k * smoothstep(0, .06, edge)
        lim = np.maximum(np.hypot(gx, gy), 1e-6); c = np.minimum(lim, 1.2) / lim; v = np.stack([self.X - gx * c * k, self.Y - gy * c * k, self.H], -1).reshape(-1, 3).astype(F); i = np.arange(self.nx * self.ny).reshape(self.ny, self.nx); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        cav, wide = blur(self.H, 3) - self.H, blur(self.H, 12) - self.H; w = np.stack([np.clip(-cav * 45, 0, 1), np.clip(cav * 60 + wide * 16, 0, 1), np.zeros_like(cav)], -1).reshape(-1, 3)
        # close the sides down into the wall
        rim = np.concatenate([i[0, :], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0]]); low = v[rim].copy(); low[:, 2] = z0; n = len(v); r2 = np.arange(len(rim)) + n; q = np.stack([rim, np.roll(rim, -1), np.roll(r2, -1), r2], 1)[:, ::-1]
        return np.vstack([v, low]), np.vstack([f, q]), np.vstack([w, np.zeros((len(rim), 3))])

    def wear(self): return self.mesh()[2]


def carve_quick(path, cs, size=(700, None)):
    """Raking-light picture of one or more carvings straight from their height maps, with cast shadow."""
    tiles = []
    for c in cs:
        H = c.H[::-1]; gy, gx = np.gradient(H, c.res); n = np.stack([-gx, gy, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); L = np.array([-.62, .55, .56]); L /= np.linalg.norm(L); sh = np.ones_like(H)
        for s in range(1, 26):
            dx, dy = int(round(-L[0] / .83 * s * 1.2)), int(round(-L[1] / .83 * s * 1.2)); r = np.roll(np.roll(H, dx * 1, 1), -dy, 0); sh = np.minimum(sh, np.clip(1 - (r - H - s * 1.2 * c.res * L[2] / .83) / .006, 0, 1))
        v = np.array([0, 0, 1.0]); h = L + v; h /= np.linalg.norm(h); lam = np.clip(n @ L, 0, 1) * sh; sp = np.clip(n @ h, 0, 1) ** 26 * sh; ao = np.clip(1 - np.clip(blur(H, 6) - H, 0, 1) * 14, .3, 1); r = 2 * n[..., 2:3] * n - v; en = np.interp(r[..., 1], [-1, -.2, .2, 1], [.10, .22, .55, .95]); col = (.12 * ao + .55 * lam + .35 * en * ao)[..., None] * np.array([1.0, .69, .29]) + .55 * sp[..., None] * np.array([1, .85, .6]); tiles.append(col)
    h = max(t.shape[0] for t in tiles); tiles = [np.pad(t, ((0, h - t.shape[0]), (0, 8), (0, 0)), constant_values=.35) for t in tiles]; x = np.concatenate(tiles, 1); x = x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14); write_png(path, np.clip(x, 0, 1) ** (1 / 2.2))


# ---------------------------------------------------------------- cords, chains, sheets
def rope(P, N, r, seg=10, strands=0, pitch=.1, depth=.22, closed=False, taper=None, phase=0.0):
    """Tube along points P with outward hints N. strands > 0 cuts a laid cord into it. Returns vertices, faces, wear."""
    P, N = np.asarray(P, float), np.asarray(N, float); T = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); N = N - (N * T).sum(1, keepdims=True) * T; N /= np.linalg.norm(N, axis=1, keepdims=True); B = np.cross(T, N); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if closed: L = s[-1] + np.linalg.norm(P[0] - P[-1]); pitch = L / max(1, round(L / pitch))
    a = np.arange(seg) / seg * 2 * np.pi; rad = np.full(len(P), r) if taper is None else r * taper; q = np.zeros((len(P), seg))
    if strands: q = np.abs(np.sin(strands / 2 * (a[None] - 2 * np.pi * s[:, None] / (pitch * strands)) + phase)); q = 1 - np.sqrt(np.clip(q, 0, 1))
    R = rad[:, None] * (1 - depth * 1.6 * q); v = P[:, None] + N[:, None] * (np.cos(a)[None, :, None] * R[..., None]) + B[:, None] * (np.sin(a)[None, :, None] * R[..., None]); n = len(P); i = np.arange(n * seg).reshape(n, seg); j = np.roll(i, -1, 1); u, w = (i, np.roll(i, -1, 0)) if closed else (i[:-1], i[1:]); uj, wj = (j, np.roll(j, -1, 0)) if closed else (j[:-1], j[1:]); f = np.stack([u, uj, wj, w], -1).reshape(-1, 4)
    out = np.clip(np.cos(a), 0, 1)[None] * (1 - np.clip(q * 2, 0, 1)); back = np.clip(-np.cos(a), 0, 1)[None]; W = np.stack([out * .55, np.clip(q * 1.3 + back * .8, 0, 1), np.clip(q * .5 + back * .3, 0, 1)], -1).reshape(-1, 3); v = v.reshape(-1, 3).astype(F)
    if not closed: c = len(v); v = np.vstack([v, P[:1], P[-1:]]).astype(F); W = np.vstack([W, W[:1], W[-1:]]); k = np.arange(seg); f = np.vstack([f, np.stack([np.full(seg, c), np.roll(k, -1), k, np.full(seg, -1)], 1), np.stack([np.full(seg, c + 1), k + (n - 1) * seg, np.roll(k, -1) + (n - 1) * seg, np.full(seg, -1)], 1)])
    return v, f, W


def join(parts):
    """Merge (vertices, faces, wear) pieces; triangle faces are padded with -1."""
    vs, fs, ws, o = [], [], [], 0
    for v, f, w in parts:
        f = orient(v, np.asarray(f)); f = f if f.shape[1] == 4 else np.concatenate([f, np.full((len(f), 1), -1)], 1); fs.append(np.where(f >= 0, f + o, -1)); vs.append(v); ws.append(w); o += len(v)
    return np.concatenate(vs), np.concatenate(fs), np.concatenate(ws)


def orient(v, f):
    """Flip a piece whose faces look inwards, judged by its signed volume."""
    c = v.mean(0); a, b, d = v[f[:, 0]] - c, v[f[:, 1]] - c, v[f[:, 2]] - c; q = (f.shape[1] == 4); vol = (a * np.cross(b, d)).sum()
    if q: m = f[:, 3] >= 0; e = v[f[m, 3]] - c; vol += (a[m] * np.cross(d[m], e)).sum()
    if vol >= 0: return f
    return np.where(f[:, 3:] >= 0, f[:, ::-1], np.concatenate([f[:, 2::-1], f[:, 3:]], 1)) if q else f[:, ::-1]


def moved(p, m):
    v, f, w = p; M = np.array(m); return (v @ M[:3, :3].T + M[:3, 3]).astype(F), f, w


def sheet(P, thick, back=None):
    """Close a (rows, cols, 3) surface into a solid leaf with rounded edges. Returns vertices and faces."""
    r, c = P.shape[:2]; i = np.arange(r * c).reshape(r, c); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4); v = P.reshape(-1, 3); n = normals(v, f); t = np.broadcast_to(np.asarray(thick, float), (r, c)).ravel()[:, None]; g = np.minimum.reduce([np.arange(c)[None].repeat(r, 0), np.arange(c)[::-1][None].repeat(r, 0), np.arange(r)[::-1, None].repeat(c, 1) * 1.0]).ravel()[:, None]; rnd = np.sqrt(np.clip(1 - (1 - np.clip(g / 2.0, 0, 1)) ** 2, .10, 1))
    a, b = v + n * t / 2 * rnd, v - n * t / 2 * rnd; m = r * c; rim = np.concatenate([i[0], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0]]); q = np.stack([rim, np.roll(rim, -1), np.roll(rim, -1) + m, rim + m], 1)[:, ::-1]; return np.vstack([a, b]).astype(F), np.vstack([f, f[:, ::-1] + m, q])


def cast_marks(A, h, R0, lo, hi, joints=(), seams=4, plugs=20, seed=1):
    """Chased mould seams, section joints and square plug scars on a turned wall. Returns displacement and a recess mask."""
    rng = np.random.default_rng(seed); d = np.zeros_like(A); m = np.zeros_like(A); m0 = min(.15, (hi - lo) * .3); body = smoothstep(lo, lo + m0, h) * smoothstep(hi, hi - m0, h)
    for k in range(seams): a0 = k * 2 * np.pi / seams + rng.uniform(-.1, .1) + .3; s = ((A - a0 + np.pi) % (2 * np.pi) - np.pi) * R0 + .006 * np.sin(h * 2 + k); d += body * (.0065 * np.exp(-(s / .012) ** 2) * (.3 + .7 * np.sin(h * 1.7 + k * 2) ** 2) + .003 * np.tanh(s / .02) * np.exp(-(s / .3) ** 2)); m += body * np.exp(-(s / .02) ** 2) * .4
    for z in joints: s = h - z - .007 * np.sin(A * 4 + z); d += -.007 * np.exp(-(s / .010) ** 2) * (.5 + .5 * np.sin(A * 7 + z) ** 2) + .0035 * np.tanh(s / .02) * np.exp(-(s / .35) ** 2); m += np.exp(-(s / .018) ** 2) * .8
    for k in range(plugs):
        a0, z0, w, hh, sk = rng.uniform(0, 2 * np.pi), rng.uniform(lo + min(.2, (hi - lo) * .3), hi - min(.2, (hi - lo) * .3)), rng.uniform(.045, .09), rng.uniform(.04, .08), rng.uniform(-.25, .25); da = ((A - a0 + np.pi) % (2 * np.pi) - np.pi) * R0; dz = h - z0; e = np.maximum(np.abs(da + sk * dz) / w, np.abs(dz - sk * da) / hh); near = np.exp(-((e - 1) / .10) ** 2); d += -.005 * near + .002 * (e < 1); m += near * .8
    return d, np.clip(m, 0, 1)

