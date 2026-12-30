"""Shared pieces for the settings: image arrays, measured elevation, noise, erosion, node helpers and a small GLB writer.

Blender space throughout: x = north, y = west, z = up, in cubits (see core.py).
"""
import gzip, json, math, pathlib, struct, sys
import bpy, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import core

TEX, WORK = core.TEX, core.WORK
PUBLIC = core.ROOT.parent / "public" / "assets"
CUBIT = core.CUBIT
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
lerp = lambda a, b, t: a + (b - a) * t


# ---- images --------------------------------------------------------------------------------
def read_image(path, linear=False, size=None):
    """Image as float array, first row at the TOP. `linear` leaves the stored values alone."""
    im = bpy.data.images.load(str(path), check_existing=False)
    if linear and not im.is_float: im.colorspace_settings.name = "Non-Color"
    if size: im.scale(*size)
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1]


def write_image(a, path, fmt, quality=90, float_=False):
    """Save an array (first row at the top). 8-bit formats take display (sRGB) values."""
    h, w = a.shape[:2]; b = np.ones((h, w, 4), np.float32); b[..., :a.shape[2]] = a
    im = bpy.data.images.new("out", w, h, alpha=a.shape[2] == 4, float_buffer=float_)
    if not float_: im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(b[::-1].ravel()); im.filepath_raw = str(path); im.file_format = fmt
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    im.save(quality=quality) if fmt in ("WEBP", "JPEG") else im.save()
    bpy.data.images.remove(im)


def tex(asset, kind, color=False):
    """A scanned map as a Blender image, shared between materials."""
    d = TEX / asset
    p = next((d / f"{kind}.{e}" for e in ("jpg", "png", "exr") if (d / f"{kind}.{e}").exists()), None)
    if p is None: raise FileNotFoundError(f"{asset}/{kind}: run fetch.py")
    key = f"{asset}_{kind}"; im = bpy.data.images.get(key)
    if not im:
        im = bpy.data.images.load(str(p)); im.name = key; im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 1e-9, None) ** (1 / 2.4) - 0.055)
linear = lambda c: np.where(c <= 0.04045, c / 12.92, ((np.clip(c, 0, None) + 0.055) / 1.055) ** 2.4)


# ---- noise ---------------------------------------------------------------------------------
def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF).astype(np.float32) / 0xFFFFFF


def gnoise(x, y, seed=0):
    """Gradient noise, roughly -1..1."""
    ix, iy = np.floor(x), np.floor(y); fx, fy = (x - ix).astype(np.float32), (y - iy).astype(np.float32)
    ix, iy = ix.astype(np.int64), iy.astype(np.int64); u, v = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
    def g(dx, dy):
        a = _hash(ix + dx, iy + dy, seed) * 6.2831853; return np.cos(a) * (fx - dx) + np.sin(a) * (fy - dy)
    return 1.5 * lerp(lerp(g(0, 0), g(1, 0), u), lerp(g(0, 1), g(1, 1), u), v)


def fbm(x, y, octaves=5, seed=0, gain=0.5, ridged=False, lac=2.03):
    s = np.zeros(np.broadcast(x, y).shape, np.float32); a = 1.0; n = 0
    for o in range(octaves):
        v = gnoise(x, y, seed + o * 17); s += a * ((1 - 2 * np.abs(v)) if ridged else v); n += a
        a *= gain; x, y = (x * 0.8 - y * 0.6) * lac + 13.7, (x * 0.6 + y * 0.8) * lac - 7.1
    return s / n


def cells(x, y, seed=0, jitter=0.9):
    """Worley noise: nearest distance, second nearest distance, random id of the nearest cell."""
    ix, iy = np.floor(x), np.floor(y); d1 = np.full(np.shape(x), 9.0, np.float32); d2 = d1.copy(); cid = np.zeros_like(d1)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            cx, cy = ix + dx, iy + dy; a, b = cx.astype(np.int64), cy.astype(np.int64)
            px, py = cx + 0.5 + jitter * (_hash(a, b, seed) - 0.5), cy + 0.5 + jitter * (_hash(a, b, seed + 1) - 0.5)
            d = np.hypot(x - px, y - py).astype(np.float32); near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d)); cid = np.where(near, _hash(a, b, seed + 2), cid); d1 = np.where(near, d, d1)
    return d1, d2, cid


def bilinear(a, r, c):
    """Sample a 2D grid at float rows and columns."""
    h, w = a.shape[:2]; r, c = np.clip(r, 0, h - 1.001), np.clip(c, 0, w - 1.001); i, j = r.astype(int), c.astype(int); fr, fc = r - i, c - j
    if a.ndim == 3: fr, fc = fr[..., None], fc[..., None]
    return (a[i, j] * (1 - fr) + a[i + 1, j] * fr) * (1 - fc) + (a[i, j + 1] * (1 - fr) + a[i + 1, j + 1] * fr) * fc


def bicubic(a, r, c):
    """Catmull-Rom sampling, so 30 m elevation posts do not leave facets."""
    h, w = a.shape; r, c = np.clip(r, 1, h - 3), np.clip(c, 1, w - 3); i, j = np.floor(r).astype(int), np.floor(c).astype(int); fr, fc = r - i, c - j
    k = lambda t: (((-0.5 * t + 1) * t - 0.5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2) * t + 0.5) * t, (0.5 * t - 0.5) * t * t)
    kr, kc = k(fr), k(fc)
    return sum(kr[m] * sum(kc[n] * a[i + m - 1, j + n - 1] for n in range(4)) for m in range(4))


def blur(a, r):
    """Box blur, three passes, edge clamped."""
    r = int(r)
    for _ in range(3):
        for ax in (0, 1):
            p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge").cumsum(ax, dtype=np.float64)
            hi, lo = [slice(None)] * a.ndim, [slice(None)] * a.ndim; hi[ax], lo[ax] = slice(2 * r + 1, None), slice(None, -2 * r - 1)
            a = ((p[tuple(hi)] - p[tuple(lo)]) / (2 * r + 1)).astype(np.float32)
    return a


# ---- measured elevation --------------------------------------------------------------------
class Relief:
    """SRTM one arc-second heights around a point, in cubits, sampled by local x (north) and y (west)."""
    def __init__(self, tile, lat, lon):
        raw = gzip.decompress((WORK / "dem" / f"{tile}.hgt.gz").read_bytes())
        z = np.frombuffer(raw, ">i2").astype(np.float32); n = int(math.sqrt(len(z))); z = z.reshape(n, n).copy()
        bad = z < -500; z[bad] = np.median(z[~bad]); self.z = z / CUBIT; self.n = n
        self.lat0, self.lon0 = int(tile[1:3]), int(tile[4:7]); self.lat, self.lon = lat, lon
        self.mlat = 110850.0; self.mlon = 111320.0 * math.cos(math.radians(lat))
    def rc(self, x, y):
        la = self.lat + np.asarray(x) * CUBIT / self.mlat; lo = self.lon - np.asarray(y) * CUBIT / self.mlon
        return (self.lat0 + 1 - la) * (self.n - 1), (lo - self.lon0) * (self.n - 1)
    def __call__(self, x, y): return bicubic(self.z, *self.rc(x, y))


def erode(z, cell, steps=60, k=0.02, talus=0.9, m=0.45):
    """Stream-power incision along steepest descent plus talus creep on a square grid. Cuts real drainage lines."""
    h, w = z.shape; z = z.astype(np.float64).copy(); idx = np.arange(h * w).reshape(h, w)
    nb = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]; dist = np.array([math.hypot(*d) for d in nb]) * cell
    rng = np.random.default_rng(3); jit = rng.random((h, w)) * 0.02 * cell
    for s in range(steps):
        p = np.pad(z + jit, 1, mode="edge"); drop = np.stack([(p[1:-1, 1:-1] - p[1 + a:h + 1 + a, 1 + b:w + 1 + b]) / d for (a, b), d in zip(nb, dist)])
        best = drop.argmax(0); slope = np.maximum(drop.max(0), 0)
        off = np.array([a * w + b for a, b in nb])[best]; to = np.clip(idx + off, 0, h * w - 1); to = np.where(slope > 0, to, idx).ravel()
        area = np.ones(h * w)  # accumulate by pointer jumping in height order
        order = np.argsort(-(z + jit), axis=None, kind="stable")
        for part in np.array_split(order, 160): t = to[part]; mv = t != part; np.add.at(area, t[mv], area[part[mv]])
        z -= np.minimum(k * (area.reshape(h, w)) ** m * slope, 0.35 * slope * cell)
        g = np.pad(z, 1, mode="edge"); mv = np.zeros_like(z)
        for (a, b), d in zip(nb, dist):
            dd = (g[1 + a:h + 1 + a, 1 + b:w + 1 + b] - z); lim = talus * d; mv += np.where(np.abs(dd) > lim, (np.abs(dd) - lim) * np.sign(dd), 0) * 0.06
        z += mv
    return z.astype(np.float32)


# ---- meshes --------------------------------------------------------------------------------
def grid_mesh(name, X, Y, Z, wrap=False, uv=None):
    """Quad mesh from 2D coordinate arrays. wrap joins the last column to the first. Faces point up for x cross y > 0."""
    h, w = X.shape; co = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32); i = np.arange(h * w).reshape(h, w)
    if wrap: i = np.concatenate([i, i[:, :1]], 1)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    return poly_mesh(name, co, q, None if uv is None else uv.reshape(-1, 2))


def poly_mesh(name, co, faces, uv=None, smooth_=True):
    k = faces.shape[1]; me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.vertices.foreach_set("co", np.asarray(co, np.float32).ravel())
    me.loops.add(faces.size); me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel()); me.polygons.add(len(faces)); me.polygons.foreach_set("loop_start", np.arange(0, faces.size, k, dtype=np.int32))
    if uv is not None: me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[faces.ravel()].ravel())
    me.polygons.foreach_set("use_smooth", np.full(len(faces), smooth_)); me.update(calc_edges=True); return me


def attribute(me, name, values):
    """Point attribute: float (n,) or colour (n, 3)."""
    v = np.asarray(values, np.float32)
    if v.ndim == 1: me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", v)
    else: c = np.ones((len(v), 4), np.float32); c[:, :3] = v; me.attributes.new(name, "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())


def arrays(ob):
    """World-space triangles, loop normals and uvs of an evaluated object."""
    dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); M = np.array(ob.matrix_world)
    t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("loops", t); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
    n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", n); n = n.reshape(-1, 3)
    uv = np.zeros((len(me.loops), 2), np.float32)
    if me.uv_layers: a = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", a); uv = a.reshape(-1, 2)
    mi = np.empty(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get("material_index", mi)
    P = co @ M[:3, :3].T + M[:3, 3]; N = n @ np.linalg.inv(M[:3, :3]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    e.to_mesh_clear(); return P[lv][t].reshape(-1, 3), N[t].reshape(-1, 3), uv[t].reshape(-1, 2), mi


def weld(p, n, uv, col=None):
    """Merge identical corners into an indexed mesh."""
    cols = [np.round(p * 2000), np.round(n * 60), np.round(uv * 2000)] + ([np.round(col * 255)] if col is not None else [])
    _, first, inv = np.unique(np.concatenate(cols, 1).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    return p[first], n[first], uv[first], None if col is None else col[first], inv.ravel().astype(np.uint32)


# ---- geometry nodes instancing -------------------------------------------------------------
def scatter(name, points, rotations, scales, picks, sources, base=None, material_random=None):
    """One object that instances `sources` at points. rotations are Euler XYZ, scales (n, 3), picks choose the source.
    `base` is an optional mesh kept in the result, so the object still has bounds of its own."""
    me = bpy.data.meshes.new(name + "_points"); n = len(points); me.vertices.add(n); me.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    for a, v, t in (("rot", rotations, "FLOAT_VECTOR"), ("scl", scales, "FLOAT_VECTOR")): me.attributes.new(a, t, "POINT").data.foreach_set("vector", np.asarray(v, np.float32).ravel())
    me.attributes.new("pick", "INT", "POINT").data.foreach_set("value", np.asarray(picks, np.int32))
    col = bpy.data.collections.new(name + "_src")
    for i, s in enumerate(sources): s.name = f"{name}_src_{i:03d}"; col.objects.link(s)
    g = bpy.data.node_groups.new(name, "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes.new, g.links.new; i, o = N("NodeGroupInput"), N("NodeGroupOutput"); ip = N("GeometryNodeInstanceOnPoints"); ci = N("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = col; ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True; ip.inputs["Pick Instance"].default_value = True
    def attr(nm, ty):
        q = N("GeometryNodeInputNamedAttribute"); q.data_type = ty; q.inputs["Name"].default_value = nm; return q.outputs["Attribute"]
    L(i.outputs[0], ip.inputs["Points"]); L(ci.outputs[0], ip.inputs["Instance"]); L(attr("pick", "INT"), ip.inputs["Instance Index"]); L(attr("rot", "FLOAT_VECTOR"), ip.inputs["Rotation"]); L(attr("scl", "FLOAT_VECTOR"), ip.inputs["Scale"])
    out = ip.outputs[0]
    if base is not None:
        b = bpy.data.objects.new(name + "_core", base); oi = N("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = b; j = N("GeometryNodeJoinGeometry"); L(out, j.inputs[0]); L(oi.outputs["Geometry"], j.inputs[0]); out = j.outputs[0]
    L(out, o.inputs[0]); ob = bpy.data.objects.new(name, me); m = ob.modifiers.new("scatter", "NODES"); m.node_group = g; return ob


def import_gltf(asset, join_all=False):
    """Import a fetched scan. Returns mesh objects with transforms applied, in metres, z up."""
    p = next((TEX / asset).glob("*.gltf")); before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(p)); new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update(); out = []
    for o in new:
        if o.type != "MESH": continue
        o.data = o.data.copy(); o.data.transform(o.matrix_world); out.append(o)
    for o in out: o.parent = None; o.matrix_world.identity()
    for o in new:
        if o.type != "MESH": bpy.data.objects.remove(o)
    for o in out:
        for c in list(o.users_collection): c.objects.unlink(o)
    return out


# ---- shader helpers ------------------------------------------------------------------------
class Nodes:
    """Terse node building: n = Nodes(material); c = n('ShaderNodeMix', ...)"""
    def __init__(self, tree): self.t = tree
    def __call__(self, kind, *links, out=0, **props):
        q = self.t.nodes.new("ShaderNode" + kind)
        inputs = props.pop("inputs", {})
        for k, v in props.items(): setattr(q, k, v)
        for i, l in enumerate(links): self.put(q.inputs[i], l)
        for k, v in inputs.items(): self.put(q.inputs[k], v)
        return q if out is None else q.outputs[out]
    def put(self, sock, v):
        if v is None: return
        if isinstance(v, bpy.types.NodeSocket): self.t.links.new(v, sock)
        elif isinstance(v, bpy.types.Node): self.t.links.new(v.outputs[0], sock)
        else: sock.default_value = v if not (hasattr(sock.default_value, "__len__") and np.isscalar(v)) else [v] * len(sock.default_value)
    def math(self, op, a, b=None, c=None, clamp=False): return self("Math", a, *([b] if b is not None else []), *([c] if c is not None else []), operation=op, use_clamp=clamp)
    def vmath(self, op, a, b=None, out=0): return self("VectorMath", a, *([b] if b is not None else []), operation=op, out=out)
    def mix(self, t, a, b, blend="MIX"):
        q = self.t.nodes.new("ShaderNodeMix"); q.data_type = "RGBA"; q.blend_type = blend; q.clamp_factor = True
        col = lambda v: (*v, 1) if isinstance(v, (tuple, list)) and len(v) == 3 else v
        self.put(q.inputs[0], t); self.put(q.inputs[6], col(a)); self.put(q.inputs[7], col(b)); return q.outputs[2]
    def ramp(self, x, a, b, lo=0.0, hi=1.0): return self("MapRange", x, a, b, lo, hi, interpolation_type="SMOOTHSTEP")
    def noise(self, vec, scale, detail=4, rough=0.55, out=0, **k): return self("TexNoise", inputs={"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough}, out=out, **k)
    def attr(self, name, out="Fac"): return self("Attribute", attribute_name=name, out=out)


def untiled(n, vec, size, sets, seed=0.0, warp=0.35):
    """Sample scanned maps without a visible repeat. The plane is cut into patches, each reading a random turn and place of
    the scan; two staggered patch layouts are blended so no patch edge shows. `size` is the scan's width in cubits.
    sets: list of images. Returns one colour socket per image. Normal maps must not be passed (turning breaks them)."""
    p = n.vmath("SCALE", vec); p.node.inputs["Scale"].default_value = 1.0 / size
    w = n("TexNoise", inputs={"Vector": p, "Scale": 2.3, "Detail": 3.0}, out="Color"); w = n.vmath("SUBTRACT", w, (0.5, 0.5, 0.5)); w = n.vmath("SCALE", w); w.node.inputs["Scale"].default_value = warp
    layers = []
    for k in (0, 1):
        q = n.vmath("ADD", n.vmath("ADD", p, w), (seed + 7.3 * k, seed * 1.7 + 3.1 * k, 0)); v = n("TexVoronoi", q, out=None, voronoi_dimensions="2D", feature="F1"); v.inputs["Scale"].default_value = 0.8
        rnd = n("SeparateColor", v.outputs["Color"], out=None); ang = n.math("MULTIPLY", rnd.outputs[0], 6.2832); off = n("CombineXYZ", n.math("MULTIPLY", rnd.outputs[1], 9.7), n.math("MULTIPLY", rnd.outputs[2], 5.3), 0.0)
        r = n("VectorRotate", rotation_type="Z_AXIS", inputs={"Vector": p, "Angle": ang}); uv = n.vmath("ADD", r, off)
        e = n("TexVoronoi", q, voronoi_dimensions="2D", feature="DISTANCE_TO_EDGE"); e.node.inputs["Scale"].default_value = 0.8
        layers.append((uv, e))
    t = n("MapRange", layers[0][1], 0.0, 0.22, 1.0, 0.0, interpolation_type="SMOOTHSTEP"); outs = []
    for im in sets:
        a, b = (n("TexImage", uv, image=im, interpolation="Linear", out=0) for uv, _ in layers); outs.append(n.mix(t, a, b))
    return outs


# ---- GLB -----------------------------------------------------------------------------------
class GLB:
    """Minimal binary glTF writer. Positions arrive in Blender space and leave in model space (x, z, -y)."""
    def __init__(self): self.j = {"asset": {"version": "2.0", "generator": "temple studio"}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": [], "buffers": [{}]}; self.b = bytearray(); self.tris = 0
    def view(self, data, target=None):
        while len(self.b) % 4: self.b.append(0)
        v = {"buffer": 0, "byteOffset": len(self.b), "byteLength": len(data)}
        if target: v["target"] = target
        self.b += data; self.j["bufferViews"].append(v); return len(self.j["bufferViews"]) - 1
    def acc(self, a, ctype, kind, target=None, norm=False, minmax=False):
        d = {"bufferView": self.view(a.tobytes(), target), "componentType": ctype, "count": len(a), "type": kind}
        if norm: d["normalized"] = True
        if minmax: d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        self.j["accessors"].append(d); return len(self.j["accessors"]) - 1
    def image(self, path):
        t = {"image/webp": ".webp", "image/jpeg": ".jpg", "image/png": ".png"}; mime = next(k for k, v in t.items() if str(path).endswith(v))
        im = self.j.setdefault("images", []); im.append({"bufferView": self.view(pathlib.Path(path).read_bytes()), "mimeType": mime}); self.j.setdefault("samplers", [{"wrapS": 10497, "wrapT": 10497, "magFilter": 9729, "minFilter": 9987}])
        q = {"sampler": 0}
        if mime == "image/webp": q["extensions"] = {"EXT_texture_webp": {"source": len(im) - 1}}; self.ext("EXT_texture_webp", True)
        else: q["source"] = len(im) - 1
        self.j.setdefault("textures", []).append(q); return len(self.j["textures"]) - 1
    def ext(self, name, required=False):
        for k in ("extensionsUsed",) + (("extensionsRequired",) if required else ()):
            if name not in self.j.setdefault(k, []): self.j[k].append(name)
    def material(self, name, color=(1, 1, 1), rough=0.9, metal=0.0, map=None, normal=None, double=False, cutoff=None):
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*map_float(color), 1], "roughnessFactor": rough, "metallicFactor": metal}}
        if map is not None: m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": map}
        if normal is not None: m["normalTexture"] = {"index": normal}
        if double: m["doubleSided"] = True
        if cutoff: m["alphaMode"] = "MASK"; m["alphaCutoff"] = cutoff
        self.j["materials"].append(m); return len(self.j["materials"]) - 1
    def mesh(self, name, p, n, uv, idx, material, col=None):
        ax = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32)
        at = {"POSITION": self.acc(ax(p), 5126, "VEC3", 34962, minmax=True)}
        if n is not None: q = np.zeros((len(n), 4), np.int8); q[:, :3] = np.round(ax(n) * 127); d = self.acc(q, 5120, "VEC3", 34962, norm=True); self.j["bufferViews"][-1]["byteStride"] = 4; at["NORMAL"] = d; self.ext("KHR_mesh_quantization", True)
        if uv is not None: u = uv.astype(np.float32).copy(); u[:, 1] = 1 - u[:, 1]; at["TEXCOORD_0"] = self.acc(u, 5126, "VEC2", 34962)
        if col is not None: c = np.full((len(col), 4), 65535, np.uint16); c[:, :3] = np.round(np.clip(col, 0, 1) * 65535); at["COLOR_0"] = self.acc(c, 5123, "VEC4", 34962, norm=True)
        i = idx.astype(np.uint16 if len(p) < 65535 else np.uint32)
        ia = self.acc(i, 5123 if i.dtype == np.uint16 else 5125, "SCALAR", 34963)
        self.j["meshes"].append({"name": name, "primitives": [{"attributes": at, "indices": ia, "material": material}]}); self.last = len(idx) // 3; return len(self.j["meshes"]) - 1
    def node(self, name, mesh, component, part, instances=None, extras=None):
        """instances: (points, quaternions xyzw, scales) already in MODEL space."""
        d = {"name": name, "mesh": mesh, "extras": {"component": component, "part": part, **(extras or {})}}; k = 1
        if instances is not None:
            t, r, s = (np.asarray(v, np.float32) for v in instances); k = len(t); self.ext("EXT_mesh_gpu_instancing", True)
            d["extensions"] = {"EXT_mesh_gpu_instancing": {"attributes": {"TRANSLATION": self.acc(t, 5126, "VEC3"), "ROTATION": self.acc(r, 5126, "VEC4"), "SCALE": self.acc(s, 5126, "VEC3")}}}
        pr = self.j["meshes"][mesh]["primitives"][0]; self.tris += k * self.j["accessors"][pr["indices"]]["count"] // 3
        self.j["nodes"].append(d); self.j["scenes"][0]["nodes"].append(len(self.j["nodes"]) - 1)
    def save(self, path):
        while len(self.b) % 4: self.b.append(0)
        self.j["buffers"][0]["byteLength"] = len(self.b); js = json.dumps(self.j, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4)
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f: f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(self.b)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(self.b), 0x004E4942) + bytes(self.b))
        print(f"[glb] {path} {pathlib.Path(path).stat().st_size / 1e6:.2f} MB, {self.tris} triangles")


map_float = lambda c: [float(v) for v in c]


def model_quat(rot):
    """Blender XYZ Euler angles (n, 3) to model-space quaternions xyzw."""
    from mathutils import Euler, Matrix, Quaternion
    A = core.AXES.to_3x3(); out = np.empty((len(rot), 4), np.float32); Ai = A.inverted()
    for i, r in enumerate(rot):
        q = (Ai @ Euler(map_float(r)).to_matrix() @ A).to_quaternion(); out[i] = (q.x, q.y, q.z, q.w)
    return out


def credit(key, source, url, licence, note=""):
    import fcntl
    p = core.ROOT / "CREDITS.json"
    with open(WORK / "credits.lock", "w") as l:
        fcntl.flock(l, fcntl.LOCK_EX); d = json.loads(p.read_text()) if p.exists() else {}
        d[key] = {"source": source, "url": url, "licence": licence, **({"note": note} if note else {})}; p.write_text(json.dumps(dict(sorted(d.items())), indent=1) + "\n")
