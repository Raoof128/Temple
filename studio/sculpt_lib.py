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
        if k > 0: h = np.maximum(k - np.abs(a - q), 0) / k; r = np.minimum(a, q) - h * h * h * k / 6
        else: r = np.minimum(a, q)
        self.d[s] = r if mode == "add" else -r

    def fn(self, lo, hi, f, k=0.0, mode="add"):
        pad = k + 3 * self.vox; s, x, y, z = self._win(np.asarray(lo) - pad, np.asarray(hi) + pad); self._apply(s, f(x, y, z).astype(F), k, mode); return self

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
    """Copy reduced to about `tris` triangles, keeping the wear layer."""
    c = me.copy(); c.name = name or me.name + ".web"; n = len(arrays(c)[1])
    if n <= tris: return c
    o = bpy.data.objects.new("dec", c); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = tris / n; m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); out = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); out.name = c.name; bpy.data.objects.remove(o); return out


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
    """Swap library materials for preview shaders on the given objects, for a judging render only."""
    for me in {o.data for o in objs if o.type == "MESH"}:
        for i, s in enumerate(me.materials):
            if s and s.get("shared"): me.materials[i] = preview_water() if s.name == "water" else preview_metal(s.name)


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
