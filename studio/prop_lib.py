"""Mesh helpers for props. Blender space, cubits. Every helper returns an object with UVs in cubits.

Q scales curve resolution, so one builder makes the full model (Q = 1) and the browser copy (Q < 1).
"""
import json, math
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

Q = 1.0
n_ = lambda k, lo=4: max(lo, int(round(k * Q)))
link = lambda o: (bpy.context.scene.collection.objects.link(o), o)[1]
smoothstep = lambda x, a=0., b=1.: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


# ---- smooth noise, for hand-made irregularity -----------------------------------------------------------------
def _hash(i, seed):
    h = (i[..., 0] * 374761393 + i[..., 1] * 668265263 + i[..., 2] * 2147483647 + seed * 1274126177) & 0xFFFFFFFF; h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF; return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF * 2 - 1

def vnoise(p, scale=1., seed=0, octaves=1):
    """Smooth value noise in -1..1 at points p (..., 3)."""
    p = np.asarray(p, float); out = 0.; amp = 1.; tot = 0.
    for o in range(octaves):
        q = p * scale * 2 ** o + 31.7 * o; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * f * (f * (f * 6 - 15) + 10); v = 0.
        for c in np.ndindex(2, 2, 2): w = np.prod(np.where(np.array(c), f, 1 - f), -1); v = v + w * _hash(i + np.array(c), seed + o * 17)
        out = out + v * amp; tot += amp; amp *= .5
    return out / tot


# ---- mesh building --------------------------------------------------------------------------------------------
def mesh(name, V, faces, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V, float).tolist(), [], [list(map(int, f)) for f in faces])
    if uvs is not None: me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uvs, np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool)); me.update(); return link(bpy.data.objects.new(name, me))

def surf(P, uv, wrap_u=False, wrap_v=False, cap=(False, False), name="surf", sharp=40, attrs=None):
    """Surface over a grid of points P[row][col]; uv the same shape (with one extra column / row where it wraps)."""
    P = np.asarray(P, float); nv, nu = P.shape[:2]; V = P.reshape(-1, 3); r = np.arange(nv if wrap_v else nv - 1); c = np.arange(nu if wrap_u else nu - 1); R, C = np.meshgrid(r, c, indexing="ij"); R, C = R.ravel(), C.ravel()
    idx = lambda a, b: (a % nv) * nu + b % nu; F = np.stack([idx(R, C), idx(R, C + 1), idx(R + 1, C + 1), idx(R + 1, C)], 1); T = np.stack([uv[R, C], uv[R, C + 1], uv[R + 1, C + 1], uv[R + 1, C]], 1); faces = F.tolist(); U = T.reshape(-1, 2)
    for k, on in enumerate(cap):
        if on:
            ring = [idx(0 if k == 0 else nv - 1, j) for j in range(nu)]; q = V[ring]; e = q - q.mean(0); a = np.argsort(np.ptp(q, 0))[::-1][:2]; faces.append(ring); U = np.concatenate([U, e[:, a]])
    o = mesh(name, V, faces, U)
    for k, val in (attrs or {}).items(): put_attr(o, k, np.asarray(val, float).reshape(-1, 3))
    clean(o); return smooth(o, sharp) if sharp else o

def put_attr(o, name, rgb):
    """Vertex colour layer from an (n, 3) array in 0..1."""
    a = o.data.color_attributes.new(name, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.concatenate([np.clip(rgb, 0, 1), np.ones((len(rgb), 1))], 1).astype(np.float32).ravel())

def verts(o): a = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", a); return a.reshape(-1, 3).astype(float)
def vnormals(o): a = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertex_normals.foreach_get("vector", a); return a.reshape(-1, 3).astype(float)
def set_verts(o, a): o.data.vertices.foreach_set("co", np.asarray(a, np.float32).ravel()); o.data.update(); return o
def clean(o, d=1e-6):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); return o
def smooth(o, deg=35): me = o.data; me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool)); me.set_sharp_from_angle(angle=math.radians(deg)); return o
def wobble(o, amp, scale=1.5, seed=0, octaves=2, keep=None):
    """Push the surface about like hand work. keep(points) -> 0..1 holds stated faces still."""
    v = verts(o); d = np.stack([vnoise(v, scale, seed + k, octaves) for k in range(3)], 1) * amp; return set_verts(o, v + d * (keep(v)[:, None] if keep else 1))

def cube_uv(o):
    me = o.data; uv = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap"); co = verts(o); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
    fn = np.empty(len(me.polygons) * 3, np.float32); me.polygons.foreach_get("normal", fn); tot = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", tot); N = np.repeat(np.abs(fn.reshape(-1, 3)), tot, 0); p = co[vi]; ax = N.argmax(1)
    uv.data.foreach_set("uv", np.stack([np.where(ax == 0, p[:, 1], p[:, 0]), np.where(ax == 2, p[:, 1], p[:, 2])], 1).astype(np.float32).ravel()); return o

def box(w, d, h, bevel=0., seg=2, cuts=0, at=(0, 0, 0), wob=0., seed=0, name="box"):
    """Centred box with rounded edges; `cuts` adds loops so that `wob` can bend it."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=n_(seg, 1), profile=.5, affect="EDGES", clamp_overlap=True)
    if cuts and n_(cuts, 0):
        for ax, L in enumerate((w, d, h)):
            k = max(1, int(round(n_(cuts, 1) * L / max(w, d, h))))
            for i in range(1, k + 1): no = [0, 0, 0]; no[ax] = 1; co = [0, 0, 0]; co[ax] = L * (i / (k + 1) - .5); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(bpy.data.objects.new(name, me)); smooth(o, 35 if bevel else 20)
    if wob: wobble(o, wob, 1.3, seed)
    cube_uv(o); return move(o, *at)

def move(o, x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1.):
    """Bake a transform into the mesh: scale, rotate x then y then z, translate."""
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Diagonal((*((s, s, s) if np.isscalar(s) else s), 1)); o.data.transform(M)
    if M.determinant() < 0: o.data.flip_normals()
    o.data.update(); return o

def lathe(prof, seg=48, sharp=True, name="lathe", wob=None, seed=None, attrs=None):
    """Turned form from (r, z) points; u runs round, v along the profile. wob(angle, z, r) -> (r, z), all arrays."""
    prof = np.array(prof, float); seg = n_(seg, 8); a = np.arange(seg) * 2 * math.pi / seg; r, z = np.repeat(prof[:, :1], seg, 1), np.repeat(prof[:, 1:], seg, 1); A = np.repeat(a[None], len(prof), 0)
    if wob: r, z = wob(A, z, r)
    P = np.stack([r * np.cos(A), r * np.sin(A), z + 0 * r], -1); L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(prof, axis=0).T))]); R = prof[:, 0].max(); uv = np.stack(np.meshgrid(np.arange(seg + 1) * 2 * math.pi * R / seg, L), -1)
    return surf(P, uv, wrap_u=True, name=name, sharp=40 if sharp is True else sharp, attrs=attrs)

def spline(pts, n=48, closed=False):
    """Catmull-Rom through points, resampled evenly."""
    p = np.array(pts, float); m = len(p); q = np.concatenate([p[-1:], p, p[:2]]) if closed else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]]); out = []
    for i in range(m if closed else m - 1):
        a, b, c, d = q[i:i + 4]; t = np.linspace(0, 1, 24, endpoint=False)[:, None]; out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.concatenate(out + ([] if closed else [p[-1:]])); e = np.concatenate([out, out[:1]]) if closed else out; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]); s = np.linspace(0, L[-1], n + 1)[: n if closed else None]
    return np.stack([np.interp(s, L, e[:, k]) for k in range(p.shape[1])], 1)

def frames(P, closed=False):
    """Direction, side and up along a path, turning as little as possible."""
    T = np.gradient(P, axis=0) if not closed else np.roll(P, -1, 0) - np.roll(P, 1, 0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-12; k = np.eye(3)[np.argmin(np.abs(T[0]))]; N = [np.cross(T[0], k) / np.linalg.norm(np.cross(T[0], k))]
    for i in range(1, len(P)): v = N[-1] - T[i] * (N[-1] @ T[i]); N.append(v / np.linalg.norm(v))
    N = np.array(N)
    if closed: d = N[-1] - T[0] * (N[-1] @ T[0]); a = math.atan2(np.cross(N[0], d) @ T[0], N[0] @ d); t = -a * np.arange(len(P)) / len(P); N = N * np.cos(t)[:, None] + np.cross(T, N) * np.sin(t)[:, None]
    return T, N, np.cross(T, N)

def tube(path, r, seg=16, closed=False, prof=None, round_ends=True, name="tube", sharp=50, attrs=None):
    """Bar along a path. r: number, or one per point. prof(angle, s, r) -> r shapes the section (s in cubits along)."""
    P = np.array(path, float); seg = n_(seg, 4 if seg <= 10 else 6); r = np.broadcast_to(np.asarray(r, float), len(P)).copy()
    if round_ends and not closed:  # extra rings give a rounded nose
        t0, t1 = P[0] - P[1], P[-1] - P[-2]; t0 /= np.linalg.norm(t0); t1 /= np.linalg.norm(t1); k = np.radians([88, 60, 30]) if Q > .6 else np.radians([85, 45]); f = .55
        P = np.concatenate([P[:1] + t0 * (r[0] * f * np.sin(k))[:, None], P, P[-1:] + t1 * (r[-1] * f * np.sin(k[::-1]))[:, None]]); r = np.concatenate([r[0] * np.cos(k), r, r[-1] * np.cos(k[::-1])])
    T, N, B = frames(P, closed); a = np.arange(seg) * 2 * math.pi / seg; e = np.concatenate([P, P[:1]]) if closed else P; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]); A = np.repeat(a[None], len(P), 0); R = np.repeat(r[:, None], seg, 1)
    if prof: R = prof(A, L[: len(P)][:, None], R)
    X = P[:, None] + N[:, None] * (np.cos(A) * R)[..., None] + B[:, None] * (np.sin(A) * R)[..., None]; uv = np.stack(np.meshgrid(np.arange(seg + 1) * 2 * math.pi * r.max() / seg, L), -1)
    return surf(X, uv, True, closed, (not closed, not closed), name, sharp, attrs)

def ring(R, r, axis="z", seg=48, rad=14, worn=0., seed=0, at=(0, 0, 0)):
    """Cast ring lying about `axis`. worn thins it at the bottom where the pole rides."""
    a = np.arange(n_(seg, 12)) * 2 * math.pi / n_(seg, 12); c, s = np.cos(a), np.sin(a); z = 0 * a; P = {"z": (c, s, z), "x": (z, c, s), "y": (c, z, s)}[axis]; p = np.stack(P, 1) * R; rr = r * (1 + .05 * vnoise(p, 9 / R * .2, seed)) * (1 - worn * smoothstep(-s if axis != "z" else c, .6, 1.))
    return move(tube(p, rr, rad, True), *at)

def wire(path, r, pitch, kind="bead", closed=True, seg=8, per=6, name="wire"):
    """Goldsmith's beaded or two-strand twisted wire."""
    low = Q < .7; pitch = pitch * 1.8 if low else pitch
    P = np.array(path, float); e = np.concatenate([P, P[:1]]) if closed else P; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]); k = max(3, round(L[-1] / pitch)); m = k * (2 if low else max(4, per)); s = np.linspace(0, L[-1], m + (not closed))[: m if closed else None]; X = np.stack([np.interp(s, L, e[:, j]) for j in range(3)], 1); w = 2 * math.pi * k / L[-1]
    f = (lambda a, s, R: R * (.62 + .38 * np.abs(np.sin(w * s / 2)))) if kind == "bead" else (lambda a, s, R: R * (.72 + .28 * np.abs(np.cos(a - w * s / 2))))
    return tube(X, r, seg if kind == "bead" or low else max(10, seg), closed, f, False, name, 60)

def rect(W, D, z=0., out=0., n=64, rc=.0, wob=0., seed=0):
    """Closed path round a W by D rectangle."""
    c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; k = max(2, n // 4); p = []
    for i in range(4): a, b = np.array(c[i]), np.array(c[(i + 1) % 4]); t = np.arange(k)[:, None] / k; p.append(a + (b - a) * t)
    p = np.concatenate(p) * (W / 2 + out, D / 2 + out); p = np.column_stack([p, np.full(len(p), z)]); return p + (np.stack([vnoise(p, 1.7, seed + j) for j in range(3)], 1) * wob if wob else 0)

def mould(W, D, prof, n=24, wob=.0012, seed=0, closed=True, name="mould"):
    """Moulding run round a W by D rectangle with mitred corners. prof: (out, z) points."""
    prof = np.array(prof, float); k = n_(n, 2); c = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]); base = np.concatenate([c[i] + (c[(i + 1) % 4] - c[i]) * (np.arange(k)[:, None] / k) for i in range(4)]); m = len(base); X = np.zeros((m, len(prof), 3))
    for j, (o, z) in enumerate(prof): X[:, j, :2] = base * (W / 2 + o, D / 2 + o); X[:, j, 2] = z
    if wob: X += np.stack([vnoise(X, 1.9, seed + q, 2) for q in range(3)], -1) * wob
    e = np.concatenate([prof, prof[:1]]) if closed else prof; v = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(e, axis=0).T))]); per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([base, base[:1]]) * (W / 2, D / 2), axis=0), axis=1))]); return surf(X, np.stack(np.meshgrid(v, per), -1), closed, True, name=name, sharp=38)

def arc(cx, cz, r, a0, a1, n=6): t = np.radians(np.linspace(a0, a1, max(2, n_(n, 2)))); return [(cx + r * math.cos(x), cz + r * math.sin(x)) for x in t]

def join(objs, name=None):
    """Merge objects into the first one; attributes missing on some of them are filled with zero."""
    objs = [o for o in objs if o]
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs, selected_editable_objects=objs): bpy.ops.object.join()
    if name: objs[0].name = objs[0].data.name = name
    return objs[0]

def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)

def decimate(o, ratio):
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old); return o


# ---- output ---------------------------------------------------------------------------------------------------
WEB = {}  # library name -> (base colour, metalness, roughness, emission), used for the untextured fallback in the browser file
def web_materials():
    p = __import__("pathlib").Path(__file__).resolve().parent.parent / "public/assets/tex/tiles.json"; d = json.loads(p.read_text()) if p.exists() else {}
    for m in bpy.data.materials:
        t = d.get(m.name); b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None) if m.node_tree else None
        if t and not m.get("shared"): m.node_tree.nodes.clear(); b = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled"); o = m.node_tree.nodes.new("ShaderNodeOutputMaterial"); m.node_tree.links.new(b.outputs[0], o.inputs[0])  # web copy only: the browser cannot run the full shader
        if t and b: b.inputs["Base Color"].default_value = (*t["baseColor"], 1); b.inputs["Metallic"].default_value = t["metalness"]; b.inputs["Roughness"].default_value = t["roughness"]

def web_glb(path, objs):
    """Browser copy in model space (three.js axes, cubits). Vertex colours stay behind: three.js would multiply them in."""
    web_materials(); seen = set(); total = 0
    for o in objs:
        if o.data.name in seen: continue
        seen.add(o.data.name); total += tris(o)
        for a in list(o.data.color_attributes): o.data.color_attributes.remove(a)
    for o in bpy.context.view_layer.objects: o.select_set(o in objs)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_extras=True, export_apply=False, export_animations=False, export_cameras=False, export_lights=False, export_vertex_color="NONE", export_tangents=False)
    print(f"[web] {path} unique triangles {total}, drawn {sum(tris(o) for o in objs)}, {__import__('os').path.getsize(path) / 1e6:.2f} MB")

def grid(f, nu, nv, ru=(0, 1), rv=(0, 1), uvs=(1, 1), name="grid"):
    """Surface from f(s, t) -> (x, y, z)."""
    P = np.array([[f(s, t) for s in np.linspace(*ru, nu + 1)] for t in np.linspace(*rv, nv + 1)]); return surf(P, np.stack(np.meshgrid(np.linspace(0, uvs[0], nu + 1), np.linspace(0, uvs[1], nv + 1)), -1), name=name, sharp=0)


# ---- wear, read from the shape --------------------------------------------------------------------------------
def weather(objs, rays=14, reach=.45, extra=None, blockers=(), green=1., seed=0):
    """Vertex colour `wear` on each object: R edges rubbed bright, G grime in recesses, B verdigris below and beside them.
    Curvature gives the edges, short rays against all of `objs` + `blockers` give the recesses. extra(points, normals, R, G, B) edits them."""
    from mathutils.bvhtree import BVHTree
    V, F, k = [], [], 0
    for o in [*objs, *blockers]:
        v = verts(o); M = np.array(o.matrix_world); V.append(v @ M[:3, :3].T + M[:3, 3]); F += [tuple(k + i for i in p.vertices) for p in o.data.polygons]; k += len(v)
    tree = BVHTree.FromPolygons(np.concatenate(V).tolist(), F); rng = np.random.default_rng(seed); d = rng.normal(size=(rays, 3)); d /= np.linalg.norm(d, axis=1)[:, None]
    for o, p in zip(objs, V):
        M = np.array(o.matrix_world)[:3, :3]; n = vnormals(o) @ np.linalg.inv(M); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9; hit = np.zeros(len(p))
        for i, (a, b) in enumerate(zip(p, n)):
            q = 0.
            for e in d:
                w = b + e * .98; l = math.sqrt(w @ w)
                if l < 1e-3: continue
                h = tree.ray_cast(a + b * .003, w / l, reach)[3]
                if h is not None: q += 1 - h / reach * .6
            hit[i] = q / rays
        E = np.empty(len(o.data.edges) * 2, np.int32); o.data.edges.foreach_get("vertices", E); E = E.reshape(-1, 2); acc, cnt = np.zeros(len(p)), np.zeros(len(p)); e = p[E[:, 1]] - p[E[:, 0]]; l = np.linalg.norm(e, axis=1) + 1e-9
        for s, j in ((1, 0), (-1, 1)): np.add.at(acc, E[:, j], -s * np.einsum("ij,ij->i", e, n[E[:, j]]) / l); np.add.at(cnt, E[:, j], 1)
        cur = acc / np.maximum(cnt, 1); big, mid = vnoise(p, 1.1, seed + 1, 3), vnoise(p, 4., seed + 2, 3)
        R = smoothstep(cur + .06 * mid, .06, .32) * (.75 + .25 * big) * (1 - .7 * hit); G_ = smoothstep(hit + .12 * mid, .22, .75); B = green * smoothstep(hit * .8 + .45 * big + .25 * mid, .38, .80)
        if extra: R, G_, B = extra(p, n, R, G_, B)
        put_attr(o, "wear", np.stack([R, G_, B], 1))
