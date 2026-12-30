"""Bodies, poses, cloth, feathers and hair for the sculpted figures.

Bodies come from the Blender Studio "Human Base Meshes" bundle (CC0, stated in the bundle's own README text block and in
every asset's metadata). The male and female scans share one topology, so a figure's body and face are always a blend plus
hand-set changes and never the likeness of either scanned person.

Everything here works in metres with the figure facing -Y and standing on z = 0. Callers scale to cubits at the end.
"""
import contextlib, glob, json, math, sys, time, zipfile, urllib.request
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector, Quaternion
from scipy.spatial import cKDTree
import core

SRC = core.WORK / "dl_basemesh"; CACHE = core.WORK / "figcache"; CACHE.mkdir(exist_ok=True)
URL = "https://download.blender.org/demo/asset-bundles/human-base-meshes/human-base-meshes-bundle-v1.4.1.zip"


# ---------------------------------------------------------------- mesh plumbing
def co(me):
    a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); return a.reshape(-1, 3).astype(np.float64)


def set_co(me, v):
    me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel()); me.update()


def normals(me):
    a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("normal", a); return a.reshape(-1, 3).astype(np.float64)


def quads(me):
    """Faces as (n, 4); a triangle repeats its last corner."""
    a = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", a); n = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", n)
    if (n == 4).all(): return a.reshape(-1, 4)
    s = np.cumsum(n) - n; return a[s[:, None] + np.minimum(np.arange(4)[None], np.minimum(n, 4)[:, None] - 1)]


def mesh(name, v, f, uv=None, smooth=True):
    """f is an (n, k) index array or a list of them; uv is per vertex, or per corner in face order."""
    f = [np.asarray(x) for x in f] if isinstance(f, (list, tuple)) and np.ndim(f[0]) == 2 else [np.asarray(f)]
    f = [x for x in f if len(x)]
    me = bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
    idx = np.concatenate([x.ravel() for x in f]).astype(np.int32); tot = np.concatenate([np.full(len(x), x.shape[1]) for x in f])
    me.loops.add(len(idx)); me.loops.foreach_set("vertex_index", idx); me.polygons.add(len(tot))
    me.polygons.foreach_set("loop_start", (np.cumsum(tot) - tot).astype(np.int32))
    if uv is not None:
        uv = np.asarray(uv, np.float32); uv = uv[idx] if len(uv) == len(v) and len(v) != len(idx) else uv
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.polygons.foreach_set("use_smooth", np.full(len(tot), smooth)); me.update(calc_edges=True); return me


def obj(name, me, mat=None):
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.clear(); me.materials.append(mat)
    return o


def baked(o, name=None):
    """New object with every modifier applied, world transform included."""
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(o.matrix_world); n = bpy.data.objects.new(name or o.name, me); bpy.context.scene.collection.objects.link(n); return n


def join(name, parts):
    """Merge (v, f[, uv]) tuples with equal face arity into one."""
    V, F, U, n = [], [], [], 0
    for p in parts: V.append(p[0]); F.append(np.asarray(p[1]) + n); U.append(p[2] if len(p) > 2 else np.zeros((len(p[0]), 2))); n += len(p[0])
    return np.concatenate(V), np.concatenate(F), np.concatenate(U)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def unit(v, axis=-1): return v / np.maximum(np.linalg.norm(v, axis=axis, keepdims=True), 1e-12)


# ---------------------------------------------------------------- bodies
def fetch_bundle():
    d = SRC / "x"
    if not glob.glob(str(d / "*/*.blend")):
        d.mkdir(parents=True, exist_ok=True); z = SRC / "bundle.zip"
        if not z.exists(): z.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "asset-fetch/1.0"}), timeout=600).read())
        with zipfile.ZipFile(z) as a:
            for n in a.namelist():
                if n.endswith((".blend", ".txt")): a.extract(n, d)
    return glob.glob(str(d / "*/human_base_meshes_bundle.blend"))[0]


def scans(level):
    """Vertices of both scans in one shared order, plus faces, uv and face sets, at a multires level."""
    p = CACHE / f"scan{level}.npz"
    if p.exists(): return dict(np.load(p))
    names = ["GEO-body_male_realistic", "GEO-body_female_realistic"]; out = {}
    with bpy.data.libraries.load(fetch_bundle(), link=False) as (a, d): d.objects = [n for n in a.objects if any(n.startswith(k) for k in names)]
    sig = None
    for key, n in zip("mf", names):
        o = bpy.data.objects[n]; bpy.context.scene.collection.objects.link(o)
        if sig is None: b = co(o.data); sig = (b - b.min(0)) / (b.max(0) - b.min(0))
        for k in range(3):
            g = o.vertex_groups.new(name=f"sig{k}")
            for i, w in enumerate(sig[:, k]): g.add([i], float(w), "REPLACE")
        for m in o.modifiers: m.levels = m.render_levels = level; m.show_viewport = level > 0
        o.location = (0, 0, 0); bpy.context.view_layer.update(); e = baked(o); me = e.data; v = co(me)
        ks = [o.vertex_groups[f"sig{k}"].index for k in range(3)]
        s = np.array([[next((g.weight for g in x.groups if g.group == k), 0) for k in ks] for x in me.vertices])
        if key == "m":
            out["f"] = quads(me); uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers["UVMap"].data.foreach_get("uv", uv); out["uv"] = uv.reshape(-1, 2)
            fs = np.empty(len(me.polygons), np.int32); me.attributes[".sculpt_face_set"].data.foreach_get("value", fs); out["fs"] = fs
            out["m"] = v; s0 = s
        else: # corners of a few base faces start elsewhere, so match points by their place on the base mesh, then by position
            d, j = cKDTree(s).query(s0, k=1); out["f"] = out["f"]; out["_"] = d; out["f_"] = v[j]
        for x in list(o.children) + [e]: bpy.data.objects.remove(x)
        bpy.data.objects.remove(o)
    out["fem"] = out.pop("f_"); out.pop("_"); np.savez(p, **out); return out


FINGERS = ["index", "middle", "ring", "pinky"]
# face sets of the male scan, left side: (proximal, middle, distal)
FS_L = {"index": (76, 77, 78), "middle": (72, 73, 74), "ring": (68, 69, 70), "pinky": (64, 65, 66), "thumb": (80, 81, 82)}


def skeleton(v0, fs0, f0):
    """Joint positions from the scan's face sets, left side (x > 0), mirrored to the right."""
    q = lambda k: v0[np.unique(f0[fs0 == k])]
    shared = lambda a, b: v0[np.intersect1d(np.unique(f0[fs0 == a]), np.unique(f0[fs0 == b]))].mean(0)
    J = {}; hand = q(9)
    fore = q(12); up = q(21)
    J["wrist"] = shared(9, 12); J["elbow"] = shared(12, 21)
    top = shared(21, 1); J["shoulder"] = top * [0.98, 1, 1] + [0, 0, 0.012]
    J["clav"] = np.array([0.02, J["shoulder"][1] - 0.02, J["shoulder"][2] + 0.03])
    for n, (a, b, c) in FS_L.items():
        k = shared(9, a) if n != "thumb" else shared(9, a)
        J[n + "0"] = k; J[n + "1"] = shared(a, b); J[n + "2"] = shared(b, c); t = q(c); J[n + "3"] = J[n + "2"] + (t.mean(0) - J[n + "2"]) * 2
    J["thumb0"] = q(80).mean(0) + [-0.004, 0.008, 0.002]; J["thumb1"] = shared(81, 82); J["thumb2"] = J["thumb1"] + (q(82).mean(0) - J["thumb1"]) * 0.9; J["thumb3"] = J["thumb2"] + (J["thumb2"] - J["thumb1"])
    # knuckles sit deeper in the palm than the web of skin where the face set ends
    for n in FINGERS: J[n + "0"] = J[n + "0"] + (J["wrist"] - J[n + "0"]) * 0.13
    J["thumbm"] = J["wrist"] + (J["thumb0"] - J["wrist"]) * 0.35
    J["knee"] = q(24)[q(24)[:, 2] < 0.56].mean(0) * [1, 1, 0] + [0, 0, 0.47]
    J["hip"] = np.array([0.092, J["shoulder"][1] * 0 - 0.005, 0.86]); J["ankle"] = shared(15, 14) + [0, 0, 0.0]
    J["ball"] = shared(14, 25) * [1, 1, 0] + [0, 0, 0.02]; J["toe"] = q(25)[q(25)[:, 1] < -0.09].mean(0) * [1, 1, 0] + [0, 0, 0.012]
    sc = v0[:, 2].max() / 1.684; mid = lambda y, z: np.array([0, y, z * sc])
    J["root"] = mid(0.0, 0.93); J["spine1"] = mid(0.005, 1.03); J["spine2"] = mid(0.01, 1.14); J["spine3"] = mid(0.012, 1.26)
    J["neck"] = mid(-0.005, 1.40); J["neck2"] = mid(-0.03, 1.455); J["head"] = mid(-0.045, 1.51); J["crown"] = mid(-0.045, 1.70); return J


def bones(J):
    """name -> (parent, head, tail); .R bones mirror .L."""
    B = {"pelvis": (None, J["root"], J["spine1"]), "spine1": ("pelvis", J["spine1"], J["spine2"]), "spine2": ("spine1", J["spine2"], J["spine3"]),
         "chest": ("spine2", J["spine3"], J["neck"]), "neck": ("chest", J["neck"], J["neck2"]), "neck2": ("neck", J["neck2"], J["head"]), "head": ("neck2", J["head"], J["crown"])}
    L = {"clav": ("chest", "clav", "shoulder"), "upper": ("clav", "shoulder", "elbow"), "fore": ("upper", "elbow", "wrist"), "hand": ("fore", "wrist", None),
         "thigh": ("pelvis", "hip", "knee"), "shin": ("thigh", "knee", "ankle"), "foot": ("shin", "ankle", "ball"), "toes": ("foot", "ball", "toe"), "thumbm": ("hand", "thumbm", "thumb0")}
    for n in FINGERS + ["thumb"]:
        for i in range(3): L[f"{n}{i}"] = ((f"{n}{i - 1}" if i else ("hand" if n != "thumb" else "thumbm")), f"{n}{i}", f"{n}{i + 1}")
    for side, sx in ((".L", 1), (".R", -1)):
        for n, (p, a, b) in L.items():
            A = J[a]; T = J[b] if b else J["wrist"] + (J["middle0"] - J["wrist"]) * 0.8
            B[n + side] = (p + side if p in L else p, A * [sx, 1, 1], T * [sx, 1, 1])
    return B


def armature(J):
    a = bpy.data.armatures.new("rig"); o = bpy.data.objects.new("rig", a); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode="EDIT"); B = bones(J)
    for n, (p, h, t) in B.items(): e = a.edit_bones.new(n); e.head, e.tail = h, t
    for n, (p, h, t) in B.items():
        if p: a.edit_bones[n].parent = a.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in o.pose.bones: b.rotation_mode = "QUATERNION"
    return o


def heat(v, f, segs, c=1.0):
    """Bone weights by heat diffusion over the surface: every point is warmed by its nearest bone and shares with its neighbours."""
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import splu
    t = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; n = len(v); I, K, X = [], [], []; area = np.zeros(n)
    for a in range(3):
        i, j, k = t[:, a], t[:, (a + 1) % 3], t[:, (a + 2) % 3]; e1, e2 = v[i] - v[k], v[j] - v[k]; cr = np.linalg.norm(np.cross(e1, e2), axis=1); cot = np.clip((e1 * e2).sum(1) / np.maximum(cr, 1e-12), 0.02, 10) / 2; I += [i, j]; K += [j, i]; X += [cot, cot]; area += np.bincount(k, cr / 6, n)
    A = coo_matrix((np.concatenate(X), (np.concatenate(I), np.concatenate(K))), (n, n)).tocsr(); L = diags(np.asarray(A.sum(1)).ravel()) - A
    D = np.stack([np.linalg.norm(v - (h + np.clip(((v - h) @ (e - h)) / ((e - h) @ (e - h)), 0, 1)[:, None] * (e - h)), axis=1) for h, e in segs], 1); j = D.argmin(1); H = area * c / np.maximum(D.min(1), 0.004) ** 2
    lu = splu((L + diags(H)).tocsc()); W = np.stack([lu.solve(H * (j == k)) for k in range(len(segs))], 1); W[W < 0.004] = 0; return W / W.sum(1, keepdims=True)


def body(mix=0.5, level=3, edit=None):
    """A clean body: mix 0 is the male scan, 1 the female. `edit(v0, J)` may reshape it by returning a displacement function.
    Returns (object with weights, rig, joints, eyes)."""
    s0 = scans(0); v0 = s0["m"] * (1 - mix) + s0["fem"] * mix; J = skeleton(v0, s0["fs"], s0["f"]); rig = armature(J)
    key = CACHE / f"w{mix:.2f}_{level}.npz"; names = [b.name for b in rig.data.bones]
    S = scans(level); v = S["m"] * (1 - mix) + S["fem"] * mix
    if key.exists(): W = np.load(key)["W"]
    else:
        W0 = heat(v0, s0["f"], [(np.array(b.head_local), np.array(b.tail_local)) for b in rig.data.bones])
        # carry the weights up the levels: the finer mesh keeps the base vertices first, so interpolate over nearby base points
        d, j = cKDTree(v0).query(v, k=6); w = 1 / np.maximum(d, 1e-5) ** 2; w /= w.sum(1, keepdims=True); W = np.einsum("ij,ijk->ik", w, W0[j]).astype(np.float32)
        np.savez_compressed(key, W=W)
    if edit is not None: v = edit(v, J)
    o = obj("body", mesh("body", v, S["f"], S["uv"]))
    fa = o.data.attributes.new("fset", "INT", "FACE"); fa.data.foreach_set("value", S["fs"])
    eyes = {k: np.array([sx * 0.0332, -0.122 * (1 - mix) - 0.120 * mix, 1.574 * (1 - mix) + 1.534 * mix]) for k, sx in (("L", 1), ("R", -1))}  # centres measured in the bundle, radius 14 mm
    return o, rig, J, eyes, W, names


def pose(rig, P):
    """P: bone -> list of (axis, degrees) in the figure's own space (x left, y back, z up), applied in order about the bone's head."""
    for b in rig.pose.bones: b.matrix_basis.identity()
    for n, rots in P.items():
        b = rig.pose.bones[n]; R = Matrix.Identity(3); M = b.bone.matrix_local.to_3x3()
        for ax, deg in rots: R = Matrix.Rotation(math.radians(deg), 3, Vector(ax) if not isinstance(ax, str) else ax.upper()) @ R
        b.matrix_basis = (M.inverted() @ R @ M).to_4x4()
    bpy.context.view_layer.update()


def aim(rig, bone, target, twist=0):
    """Swing a posed bone so it points at a world point, then roll it about its own length."""
    b = rig.pose.bones[bone]; h = b.head.copy(); d = (b.tail - h).normalized(); t = (Vector(target) - h).normalized()
    R = Matrix.Rotation(math.radians(twist), 4, t) @ d.rotation_difference(t).to_matrix().to_4x4()
    b.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ b.matrix; bpy.context.view_layer.update()


def reach(rig, side, wrist, pole, twist=(0, 0), chain=("upper", "fore")):
    """Two-bone reach: put the wrist (or ankle) at a point with the elbow (or knee) towards `pole`."""
    a, b = (rig.pose.bones[n + side] for n in chain); h = np.array(a.head); w = np.array(wrist, float); l1, l2 = a.length, b.length
    d = w - h; r = min(np.linalg.norm(d), (l1 + l2) * 0.998); u = d / np.linalg.norm(d); x = (l1 * l1 - l2 * l2 + r * r) / (2 * r); y = math.sqrt(max(l1 * l1 - x * x, 0))
    p = np.array(pole, float); p = p - (p @ u) * u; p /= np.linalg.norm(p); aim(rig, a.name, h + u * x + p * y, twist[0]); aim(rig, b.name, h + u * r, twist[1])


def palm(rig, side, up, share=0.6):
    """Roll forearm and hand together until the back of the hand looks along `up`."""
    P, B = rig.pose.bones, rig.data.bones; sx = 1 if side == ".L" else -1; h = "hand" + side
    r = lambda n: np.array(B[n + side].head_local); d0 = r("middle0") - r("hand"); n0 = np.cross(d0, r("index0") - r("pinky0")); n0 *= np.sign(n0[0] * sx) or 1  # rest pose: back of the hand looks out
    n = (P[h].matrix @ B[h].matrix_local.inverted()).to_3x3() @ Vector(n0); a = (P[h].tail - P[h].head).normalized(); u = Vector(up); u = (u - a * u.dot(a)).normalized(); n = (n - a * n.dot(a)).normalized(); ang = math.degrees(math.atan2(a.dot(n.cross(u)), n.dot(u)))
    t = np.array(P[h].tail); aim(rig, "fore" + side, P["fore" + side].tail, ang * share); aim(rig, h, t, ang * (1 - share)); return ang


def mirror(P):
    """Copy .L rotations to .R."""
    out = dict(P)
    for n, rots in P.items():
        if n.endswith(".L") and n[:-2] + ".R" not in P:
            q = []
            for ax, deg in rots:
                v = Vector(ax) if not isinstance(ax, str) else Vector([float(c == ax.lower()) for c in "xyz"]); q.append(((v.x, -v.y, -v.z), deg))
            out[n[:-2] + ".R"] = q
    return out


def bone_mats(rig):
    return np.stack([np.array(b.matrix @ b.bone.matrix_local.inverted()) for b in rig.pose.bones])


def deform(v, W, M):
    """Skin points by dual quaternions so bent limbs keep their volume."""
    Q = np.array([Matrix(m[:3, :3].tolist()).to_quaternion() for m in M]); Q[Q @ Q[0] < 0] *= -1; t = M[:, :3, 3]
    w, x, y, z = Q.T; tx, ty, tz = t.T
    D = 0.5 * np.stack([-tx * x - ty * y - tz * z, tx * w + ty * z - tz * y, -tx * z + ty * w + tz * x, tx * y - ty * x + tz * w], 1)
    # each point flips quaternions to agree with its strongest bone
    k = W.argmax(1); s = np.sign(Q[k] @ Q.T); s[s == 0] = 1; w2 = W * s; q = w2 @ Q; d = w2 @ D; n = np.linalg.norm(q, axis=1, keepdims=True); q /= n; d /= n
    r, u = q[:, :1], q[:, 1:]; dr, du = d[:, :1], d[:, 1:]; c = np.cross
    return v + 2 * c(u, c(u, v) + r * v) + 2 * (r * du - dr * u + c(u, du))


# ---------------------------------------------------------------- cloth
def tunic(cell=0.012, half=0.42, hem=0.52, height=1.42, bottom=0.05, sleeve=0.62, cuff=0.16, neck=0.10, drop=0.07, under=None, depth=0.20):
    """T-shaped tunic cut the ancient way: one breadth of cloth folded at the shoulders, a slit for the head, sewn at the sides.
    Returns start positions round a body whose arms are held level, the flat pattern, faces, uv (metres) and named vertex sets."""
    under = height - 2 * cuff if under is None else under
    nb = int(round(half / cell)); ns = nb + max(0, int(round((sleeve - half) / cell))); nv = int(round((height - bottom) / cell)); ju = int(round((under - bottom) / cell))
    idx, P3, P2, UV = {}, [], [], []; I = np.arange(-ns, ns + 1); nk = max(1, int(round(neck / cell)))
    def place(i, j, side):
        h = bottom + (height - bottom) * j / nv; k = float(smoothstep(0.0, 1.0, (h - bottom) / max(under - bottom, 1e-6))); W = hem + (half - hem) * k
        s = i / nb * W if abs(i) <= nb else np.sign(i) * (W + (abs(i) - nb) * cell)
        if abs(i) < nk and side == 0: h -= drop * (1 - (i / nk) ** 2) ** 0.8 * float(smoothstep(0.72, 1.0, j / nv))
        e = 1 - min(abs(s) / W, 1) ** 2; d = depth * math.sqrt(max(e, 0)) * float(smoothstep(0, 0.16, height - h)) ** 0.5
        if abs(s) > half * 0.5: r = (height - under) / 2; t = (h - (height + under) / 2) / r; a = 0.62 * r * math.sqrt(max(1 - t * t, 0)) if abs(t) < 1 else 0; d = max(d, a) if abs(i) <= nb else a
        return (s, -d if side == 0 else d, h), (s, 0.0005 * (-1 if side == 0 else 1), h), (s + (0 if side == 0 else 4 * hem), h)
    def vid(i, j, side):
        body = abs(i) <= nb; seam = (j == nv and abs(i) >= nk) or (abs(i) == nb and j <= ju) or (abs(i) > nb and j == ju)
        key = (i, j, 0 if seam else side)
        if key not in idx: a, b, c = place(i, j, key[2]); idx[key] = len(P3); P3.append(a); P2.append(b); UV.append(c)
        return idx[key]
    Fc, Uc = [], []
    for side in (0, 1):
        for j in range(nv):
            for i in range(-ns, ns):
                if (i < -nb or i >= nb) and j < ju: continue
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if side: q = q[::-1]
                Fc.append([vid(a, b, side) for a, b in q]); Uc += [(place(a, b, side)[1][0] + (4 * hem if side else 0), place(a, b, side)[1][2]) for a, b in q]
    sets = {"hem": [v for (i, j, s), v in idx.items() if j == 0], "neck": [v for (i, j, s), v in idx.items() if j == nv and abs(i) <= nk],
            "cuffL": [v for (i, j, s), v in idx.items() if i == ns], "cuffR": [v for (i, j, s), v in idx.items() if i == -ns]}
    return np.array(P3), np.array(P2), np.array(Fc), np.array(Uc), {k: np.array(v) for k, v in sets.items()}


def cloth(o, frames, quality=8, mass=0.25, stretch=20, shear=6, bend=0.4, air=1.2, gap=0.006, self_gap=0.004, pin=None, damp=6, self_on=True, friction=12):
    m = o.modifiers.new("cloth", "CLOTH"); s, c = m.settings, m.collision_settings
    s.quality = quality; s.mass = mass; s.air_damping = air; s.tension_stiffness = s.compression_stiffness = stretch; s.shear_stiffness = shear; s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = damp; s.shear_damping = damp / 2; s.bending_damping = 0.5
    if pin: s.vertex_group_mass = pin; s.pin_stiffness = 1
    s.use_dynamic_mesh = True  # rest lengths follow the shape keys, so a sash can be drawn tight while the cloth hangs
    c.use_collision = True; c.distance_min = gap; c.collision_quality = 4; c.use_self_collision = self_on; c.self_distance_min = self_gap; c.friction = friction; c.self_friction = 5
    m.point_cache.frame_start = 1; m.point_cache.frame_end = frames; return m


def collider(o, thick=0.004, friction=12):
    o.modifiers.new("coll", "COLLISION"); c = o.collision; c.thickness_outer = thick; c.thickness_inner = 0.02; c.cloth_friction = friction; c.use_culling = False; return o


def run(frames, why="cloth", log=20, heavy=True):
    """Step the scene from frame 1. Heavy runs hold the machine's lock; short ones are meant to be pinned to one core with nice and taskset."""
    s = bpy.context.scene; s.frame_start = 1; s.frame_end = frames; t = time.time()
    with (core.cpu_lock(why) if heavy else contextlib.nullcontext()):
        for f in range(1, frames + 1):
            s.frame_set(f)
            if f % log == 0 or f == frames: print(f"[sim {why}] frame {f}/{frames} {time.time() - t:.0f}s", flush=True)


def key_pose(rig, frame, P, root=(0, 0, 0)):
    pose(rig, P)
    for b in rig.pose.bones: b.keyframe_insert("rotation_quaternion", frame=frame)
    rig.location = root; rig.keyframe_insert("location", frame=frame)


def skinned(name, v, f, W, names, rig, preserve=True):
    """A mesh that follows the rig during a simulation."""
    o = obj(name, mesh(name, v, f)); 
    for k, n in enumerate(names):
        i = np.nonzero(W[:, k] > 0.01)[0]
        if len(i):
            g = o.vertex_groups.new(name=n)
            for a in i: g.add([int(a)], float(W[a, k]), "REPLACE")
    m = o.modifiers.new("arm", "ARMATURE"); m.object = rig; m.use_deform_preserve_volume = preserve; return o


def relax(v, f, it=10, lam=0.5, mask=None, keep=None):
    """Taubin-free Laplacian smoothing on a face list; mask scales the effect per vertex."""
    e = np.concatenate([f[:, [i, (i + 1) % f.shape[1]]] for i in range(f.shape[1])]); e = np.unique(np.sort(e, 1), axis=0); e = e[e[:, 0] != e[:, 1]]; n = len(v)
    from scipy.sparse import coo_matrix
    A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); d = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    m = lam if mask is None else lam * np.asarray(mask)[:, None]; v = v.copy()
    for _ in range(it): v += m * (A @ v / d - v)
    return v


def garment(name, pattern, cinch=(), settle=2):
    """Mesh object whose shape keys turn the start shape into the flat pattern. `cinch`: (height, width of band, factor, first frame, last frame, half) rows drawn in."""
    P3, P2, Fc, U, sets = pattern; o = obj(name, mesh(name, P3, Fc, U)); o.shape_key_add(name="Basis"); k = o.shape_key_add(name="flat"); k.data.foreach_set("co", P2.astype(np.float32).ravel())
    k.value = 0; k.keyframe_insert("value", frame=1); k.value = 1; k.keyframe_insert("value", frame=settle)
    for n, (h, band, fac, f0, f1, lim) in enumerate(cinch):
        q = P2.copy(); w = np.exp(-np.clip(np.abs(P2[:, 2] - h) - band / 2, 0, None) ** 2 / 0.0006); w[np.abs(P2[:, 0]) > lim] = 0; q[:, 0] *= 1 - (1 - fac) * w
        c = o.shape_key_add(name=f"cinch{n}"); c.data.foreach_set("co", (P3 + q - P2).astype(np.float32).ravel()); c.value = 0; c.keyframe_insert("value", frame=f0); c.value = 1; c.keyframe_insert("value", frame=f1)
    return o


def floor(z=0.0):
    o = obj("floor", mesh("floor", [(-3, -3, z), (3, -3, z), (3, 3, z), (-3, 3, z)], [[0, 1, 2, 3]])); return collider(o, 0.003, 20)


def look(hdri="studio_small_08", strength=1.0, rot=0.0, backdrop=(0.05, 0.05, 0.055)):
    """Image light for judging figures; the camera sees a plain backdrop."""
    s = bpy.context.scene; w = bpy.data.worlds.new("look"); s.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear(); L = t.links.new; N = lambda k: t.nodes.new("ShaderNode" + k)
    e = N("TexEnvironment"); e.image = bpy.data.images.load(str(core.TEX / hdri / f"{hdri}.hdr")); m = N("Mapping"); m.inputs["Rotation"].default_value[2] = rot; c = N("TexCoord"); L(c.outputs["Generated"], m.inputs[0]); L(m.outputs[0], e.inputs[0])
    a = N("Background"); L(e.outputs[0], a.inputs[0]); a.inputs[1].default_value = strength; b = N("Background"); b.inputs[0].default_value = (*backdrop, 1); p = N("LightPath"); x = N("MixShader"); L(p.outputs["Is Camera Ray"], x.inputs[0]); L(a.outputs[0], x.inputs[1]); L(b.outputs[0], x.inputs[2])
    o = N("OutputWorld"); L(x.outputs[0], o.inputs[0])


def view(pos, target, lens=60):
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); bpy.context.scene.collection.objects.link(o); o.location = pos; c.lens = lens; c.clip_start = 0.01
    o.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.camera = o; return o


# ---------------------------------------------------------------- feathers and wings
def grid_faces(nt, ns, flip=False):
    i = np.arange(nt - 1)[:, None] * ns + np.arange(ns - 1)[None]; q = np.stack([i, i + 1, i + ns + 1, i + ns], -1).reshape(-1, 4); return q[:, ::-1] if flip else q


def feather(L, W, rng, nt=120, ns=13, barbs=None, tip=0.5, lead=0.42, relief=1.0, bend=0.06, sweep=0.05, thick=0.03, splits=2, low=False, slant=1.15):
    """One feather, root at the origin, length along +x, broad face up (+z), leading edge towards +y. Lengths in the caller's unit.
    Mesh rows run along the barbs, which leave the shaft at a slant, so each barb is a clean chased ridge about four rows wide.
    `tip` 0 is pointed and 1 is square. Returns verts, quads, uv in [0, 1] (along, across)."""
    t = np.linspace(0, 1, nt); t = t if low else 1 - (1 - t) ** 1.12; s = np.linspace(-1, 1, ns); s = np.sign(s) * np.abs(s) ** 1.15; T, S = np.meshgrid(t, s, indexing="ij"); a = np.where(S > 0, lead, 1 - lead)
    def width(q):
        q = np.clip(q, 0, 1); root = 0.30 + 0.70 * smoothstep(0, 0.32, q); k = 0.60 + 0.20 * tip; p = 2.0 + 1.6 * tip; return W * root * np.clip(1 - np.clip((q - k) / (1 - k), 0, 1) ** p, 0, 1) ** (1 / p) * (1 - 0.10 * np.sin(np.pi * q))
    y = S * a * width(T); sl = slant * (1 - T ** 8) * smoothstep(0, 0.12, T)
    for _ in range(12): y = 0.5 * y + 0.5 * S * a * width(T + sl * np.abs(y) / L)
    x = np.minimum(T * L + sl * np.abs(y), L); end = smoothstep(1.0, 0.86, T)
    if not low:
        for _ in range(splits):   # barbs that have parted, leaving a narrow notch along their own direction
            t0 = rng.uniform(0.40, 0.86); side = rng.choice([-1, 1], p=[0.75, 0.25]); dep = rng.uniform(0.35, 0.75); wd = rng.uniform(1.2, 2.2) / nt
            n = (np.sign(S) == side) * smoothstep(1 - dep, 1.0, np.abs(S)); g = np.exp(-((T - t0) / wd) ** 2); x = x + n * wd * L * 0.9 * np.tanh((T - t0) / wd * 1.5) * np.exp(-((T - t0) / (wd * 5)) ** 2); y = y * (1 - 0.16 * n * g)
    z = -0.17 * W * S * S * np.where(S > 0, 1.2, 0.8) * (0.3 + 0.7 * end); r = 1 - 0.55 * T
    if not low:
        k = barbs or max(6, nt // 4); ph = k * T + 0.18 * np.sin(6 * T + rng.uniform(0, 6)); g = np.abs(np.sin(np.pi * ph)) ** 0.7; pitch = L / k
        vane = smoothstep(0.02, 0.20, np.abs(S)) * (1 - 0.35 * smoothstep(0.85, 1, np.abs(S))); z = z + relief * 0.13 * pitch * (g - 0.7) * vane * (1 + 0.25 * np.sin(2 * np.pi * (2.6 * T + rng.uniform())))
        z = z + W * 0.012 * np.sin(2 * np.pi * (1.9 * T + 0.9 * S + rng.uniform()))
    z = z + W * 0.075 * r * np.exp(-(y / (0.045 * W * (0.5 + r))) ** 2); c = bend * (1 + 0.5 * rng.uniform(-1, 1)); z = z - c * L * T ** 2; y = y - sweep * L * T ** 2.2
    V = np.stack([x, y, z], -1).reshape(-1, 3); uv = np.stack([T, S * 0.5 + 0.5], -1).reshape(-1, 2); q = grid_faces(nt, ns, True)
    if low: return V, q, uv
    # back face shares the outline, so the feather is a closed sheet
    B = V.copy(); B[:, 2] -= (thick * W * (0.4 + 0.6 * end)).ravel(); n = len(V); rim = np.concatenate([np.arange(ns), np.arange(1, nt) * ns + ns - 1, (nt - 1) * ns + np.arange(ns - 2, -1, -1), np.arange(nt - 2, 0, -1) * ns])
    k = np.stack([rim, np.roll(rim, -1), np.roll(rim, -1) + n, rim + n], 1); return np.concatenate([V, B]), np.concatenate([q, q[:, ::-1] + n, k]), np.concatenate([uv, uv])


def interp(keys, u):
    """Smooth interpolation of (u, value...) rows."""
    k = np.array([r[0] for r in keys], float); v = np.array([np.atleast_1d(r[1]) for r in keys], float); u = np.atleast_1d(u); i = np.clip(np.searchsorted(k, u, "right") - 1, 0, len(k) - 2)
    a = ((u - k[i]) / (k[i + 1] - k[i])).clip(0, 1); m = np.gradient(v, k, axis=0) if len(k) > 2 else np.repeat((v[1:] - v[:1]) / (k[1] - k[0]), 2, 0); h = (k[i + 1] - k[i])[:, None]; a = a[:, None]
    return (2 * a**3 - 3 * a**2 + 1) * v[i] + (a**3 - 2 * a**2 + a) * h * m[i] + (-2 * a**3 + 3 * a**2) * v[i + 1] + (a**3 - a**2) * h * m[i + 1]


def tube(path, rad, n=12, cap=True, twist=0.0, lobes=0, amp=0.0, squash=1.0, up=(0, 0, 1)):
    """Sweep a circle (optionally lobed and twisted like cord) along a path with parallel-carried frames."""
    P = np.asarray(path, float); m = len(P); T = unit(np.gradient(P, axis=0)); R = np.broadcast_to(np.asarray(rad, float), (m,)); N = np.zeros_like(P); u = np.cross(T[0], up); u = u if np.linalg.norm(u) > 1e-3 else np.cross(T[0], (1, 0, 0)); N[0] = unit(u)
    for i in range(1, m): v = N[i - 1] - T[i] * (N[i - 1] @ T[i]); N[i] = unit(v)
    B = np.cross(T, N); th = np.linspace(0, 2 * np.pi, n, endpoint=False); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    r = R[:, None] * (1 + (amp * np.abs(np.cos(0.5 * lobes * (th[None] - twist * d[:, None]))) - amp * 0.5 if lobes else 0))
    V = P[:, None] + r[..., None] * (np.cos(th)[None, :, None] * N[:, None] + squash * np.sin(th)[None, :, None] * B[:, None])
    i = np.arange(m - 1)[:, None] * n; j = np.arange(n)[None]; k = (j + 1) % n; F = np.stack([i + j, i + k, i + n + k, i + n + j], -1).reshape(-1, 4); V = V.reshape(-1, 3)
    uv = np.stack(np.broadcast_arrays(d[:, None], th[None] * np.mean(R)), -1).reshape(-1, 2)
    if cap:
        c = len(V); V = np.concatenate([V, P[:1] - T[:1] * R[0] * 0.4, P[-1:] + T[-1:] * R[-1] * 0.4]); uv = np.concatenate([uv, uv[:1], uv[-1:]]); a = np.arange(n); b = (a + 1) % n
        F = np.concatenate([F, np.stack([np.full(n, c), b, a, a], 1), np.stack([np.full(n, c + 1), (m - 1) * n + a, (m - 1) * n + b, (m - 1) * n + b], 1)])
    return V, F, uv


class Wing:
    """A wing hung on an arm curve. arm, trail, face: rows of (u, xyz) giving the bone line, the way feathers point and the way the
    upper surface looks. u runs 0 at the shoulder to 1 at the end of the hand. All lengths in the caller's unit."""
    def __init__(s, arm, trail, face, size, rng, low=False, detail=1.0):
        s.arm, s.trail, s.face, s.size, s.rng, s.low, s.k = arm, trail, face, size, rng, low, detail; s.parts = []
    def frame(s, u):
        d = unit(interp(s.trail, u)[0]); n = interp(s.face, u)[0]; n = unit(n - d * (n @ d)); return interp(s.arm, u)[0], d, n
    def put(s, u, L, W, back=0.0, lift=0.0, roll=6.0, yaw=0.0, nt=140, ns=13, under=False, **kw):
        """`back` slides the root along the feather, `lift` raises it off the wing plane, `roll` tucks its inner vane under the next feather."""
        r = s.rng; p, d, n = s.frame(u); g = 1.0 if not s.low else 0
        yaw += r.normal(0, 1.1); roll += r.normal(0, 1.2); L *= 1 + r.normal(0, 0.022); W *= 1 + r.normal(0, 0.03)
        if s.low: v, f, uv = feather(L, W, r, nt=6, ns=4, low=True, **kw)
        else: v, f, uv = feather(L, W, r, nt=max(8, int(nt * s.k)), ns=max(7, int(ns * s.k) | 1), **kw)
        lead = np.cross(n, d); a = math.radians(roll); b = math.radians(yaw)
        x = d * math.cos(b) + lead * math.sin(b); y = np.cross(n, x); y, z = y * math.cos(a) + n * math.sin(a), n * math.cos(a) - y * math.sin(a)
        if under: z = -z; y = y; v = v * [1, 1, 1]; f = f[:, ::-1]
        o = p + d * (back + r.normal(0, 0.004 * s.size)) + n * lift
        s.parts.append((o + v[:, :1] * x + v[:, 1:2] * y + v[:, 2:] * z, f, uv, u))
    def row(s, u0, u1, count, L, W, **kw):
        for i in range(count):
            f = (i + 0.5) / count; g = lambda q: float(interp(q, f)[0, 0]) if isinstance(q, (list, tuple)) else q
            s.put(u0 + (u1 - u0) * f, g(L), g(W), **{k: g(v) for k, v in kw.items()})
    def done(s):
        V, F, U, S, n = [], [], [], [], 0
        for v, f, uv, u in s.parts: V.append(v); F.append(f + n); U.append(uv); n += len(v)
        return np.concatenate(V), np.concatenate(F), np.concatenate(U)


def _wrap(s, u0, u1, count, L, W, phi, rad, along=0.7, phase=0.0, **kw):
    """Small feathers laid round the arm itself, `phi` degrees from the upper surface over the leading edge."""
    r = s.rng
    for i in range(count):
        u = u0 + (u1 - u0) * (i + 0.5 + phase) / count; e = 0.01; p, d, n = s.frame(u); t = unit(interp(s.arm, min(u + e, 1))[0] - interp(s.arm, u - e)[0]); lead = unit(np.cross(n, d)); lead = unit(lead - t * (lead @ t)); m = np.cross(t, lead); m *= np.sign(m @ n)
        a = math.radians(phi + r.normal(0, 2)); out = m * math.cos(a) + lead * math.sin(a); k = unit(d - t * (d @ t)) * (1 - along) * 1.2 + t * along; x = unit(k - out * (k @ out)); x = unit(x + r.normal(0, 0.03, 3)); z = unit(out - x * (out @ x)); R = float(np.interp(u, *rad)); l = L * (1 + r.normal(0, 0.06)); c, sn = math.cos(0.12), math.sin(0.12)
        v, f, uv = feather(l, W * (1 + r.normal(0, 0.05)), r, nt=5, ns=4, low=True, **kw) if s.low else feather(l, W, r, nt=26, ns=9, splits=0, **kw)
        x, z = x * c + z * sn * 0.35, z * c - x * sn * 0.35; y = np.cross(z, x); s.parts.append((p + out * R + v[:, :1] * x + v[:, 1:2] * y + v[:, 2:] * z, f, uv, u))
Wing.wrap = _wrap


# ---------------------------------------------------------------- hair, bands and ornaments laid on a surface
class Skin:
    """A closed surface that other things rest on."""
    def __init__(s, *vf):
        from mathutils.bvhtree import BVHTree
        V, F, n = [], [], 0
        for v, f in vf: V.append(np.asarray(v)); F.append(np.asarray(f) + n); n += len(v)
        V = np.concatenate(V); F = np.concatenate(F) if len({f.shape[1] for f in F}) == 1 else F[0]; tri = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]) if F.shape[1] == 4 else F
        s.t = BVHTree.FromPolygons(V.tolist(), tri.tolist())
    def near(s, p): a = s.t.find_nearest(Vector(p)); return np.array(a[0]), np.array(a[1]), a[3]
    def cast(s, o, d): a = s.t.ray_cast(Vector(o), Vector(d)); return None if a[0] is None else (np.array(a[0]), np.array(a[1]))
    def push(s, p, r):
        """Move p out so that it clears the surface by r."""
        q, n, d = s.near(p); side = (np.asarray(p) - q) @ n
        return (q + n * r, n, True) if side < r else (np.asarray(p, float), n, False)
    def march(s, p, d, length, step, r, gravity=(0, 0, -1), weight=0.25, stiff=0.6):
        """Let a strand run from p in direction d, falling and sliding over the surface at clearance r."""
        g = np.asarray(gravity, float); p, n, hit = s.push(p, r); d = unit(np.asarray(d, float)); P = [p]
        for _ in range(int(length / step)):
            d = unit(d * stiff + d * (1 - stiff) * (1 - weight) + g * weight * (1 - stiff) * 2.2); q, n, hit = s.push(p + d * step, r)
            if np.linalg.norm(q - p) < step * 0.15: break
            d = unit(q - p) if hit else d; p = q; P.append(p)
        return np.array(P)


def resample(P, n):
    P = np.asarray(P, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); return np.stack([np.interp(t, d, P[:, k]) for k in range(P.shape[1])], 1)


def smooth_path(P, it=3):
    P = P.copy()
    for _ in range(it): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    return P


def lock(P, r, rng, twist=70.0, n=14, step=None, low=False, bead=True, lobes=2):
    """A twisted lock of hair along a path, thin at the scalp, ending in a small turned curl."""
    L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum(); m = max(6, int(L / (step or r * 0.45))) if not low else max(5, int(L / (r * 4))); P = smooth_path(resample(P, m), 2); u = np.linspace(0, 1, m)
    R = r * (0.62 + 0.38 * smoothstep(0, 0.18, u)) * (1 - 0.35 * smoothstep(0.80, 1, u)) * (1 + 0.05 * np.sin(u * L / r * 0.35 + rng.uniform(0, 6)))
    out = [tube(P, R, 5 if low else n, True, twist * rng.uniform(0.92, 1.08), 0 if low else lobes, 0.42)]
    if bead:
        t = unit(P[-1] - P[-3]); out.append(tube(P[-1] + t * np.linspace(-0.4, 1.5, 4 if low else 9)[:, None] * r, r * np.interp(np.linspace(0, 1, 4 if low else 9), [0, .25, .5, .75, 1], [.75, 1.12, 1.18, 1.0, .35]), 5 if low else n))
    return out


def ribbon(G, thick, normal=None, relief=None, uvscale=1.0, closed=False):
    """Thicken a grid of points (n along, m across, 3) into a band. `relief` (n, m) raises the outer face."""
    n, m = G.shape[:2]; du = np.gradient(G, axis=0) if not closed else (np.roll(G, -1, 0) - np.roll(G, 1, 0)) / 2; dv = np.gradient(G, axis=1); N = unit(np.cross(du, dv))
    if normal is not None: N *= np.sign((N * normal).sum(-1).mean())
    H = np.zeros((n, m)) if relief is None else relief; A = G + N * (thick + H)[..., None]; B = G - N * thick * 0.2; k = n * m; i = np.arange(n if closed else n - 1)[:, None]; j = np.arange(m - 1)[None]; a = i * m + j; b = ((i + 1) % n) * m + j
    F = np.stack([a, b, b + 1, a + 1], -1).reshape(-1, 4); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G[:, m // 2], axis=0), axis=1))]; w = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G[n // 2], axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(s[:, None], w[None]), -1).reshape(-1, 2) * uvscale; I = np.arange(n if closed else n - 1); J = (I + 1) % n
    E = [np.stack([I * m, I * m + k, J * m + k, J * m], 1), np.stack([I * m + m - 1, J * m + m - 1, J * m + m - 1 + k, I * m + m - 1 + k], 1)]
    if not closed: q = np.arange(m - 1); E += [np.stack([q, q + 1, q + 1 + k, q + k], 1), np.stack([(n - 1) * m + q, (n - 1) * m + q + k, (n - 1) * m + q + 1 + k, (n - 1) * m + q + 1], 1)]
    F = np.concatenate([F, F[:, ::-1] + k] + E); V = np.concatenate([A.reshape(-1, 3), B.reshape(-1, 3)])
    # wind so that the outer face looks outward
    f = F[0]; c = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); F = F if c @ N[0, 0] > 0 else F[:, ::-1]
    return V, F, np.concatenate([uv, uv])


# ---------------------------------------------------------------- faces
def near(v, c, r): return np.exp(-(np.linalg.norm((v - np.asarray(c)) / np.asarray(r), axis=1) ** 2))


def lids(v, eyes, down=20.0, up=0.0, ball=0.0140, clear=0.0006):
    """Lower the upper lids (and raise the lower ones) by turning them about the eye, then keep them clear of the ball."""
    v = v.copy()
    for e in eyes.values():
        d = v - e; r = np.linalg.norm(d, axis=1); m = (r < 0.030) & (d[:, 1] < 0.004); q = d[m]; el = np.degrees(np.arctan2(q[:, 2], -q[:, 1])); side = np.clip(1 - (np.abs(q[:, 0]) / 0.0155) ** 2, 0, 1)
        w = np.where(el > 4, smoothstep(62, 30, el) * np.clip(1.25 * side, 0, 1) * down, -smoothstep(-55, -26, el) * np.clip(1.25 * side, 0, 1) * up) * smoothstep(0.024, 0.0165, r[m]); a = np.radians(w)
        # turning a point down means moving it towards -z in front of the ball
        y, z = q[:, 1] * np.cos(a) - q[:, 2] * np.sin(a) * -1 * -1, q[:, 2] * np.cos(a) + q[:, 1] * np.sin(a)
        q = np.stack([q[:, 0], y, z], 1); R = np.linalg.norm(q, axis=1); out = (r[m] > 0.0136) & (q[:, 1] < 0); q[out] *= (np.maximum(R[out], ball + clear + 0.35 * np.maximum(r[m][out] - 0.0136, 0)) / R[out])[:, None]; v[m] = e + q
    return v


def eyeball(e, look=(0, -1, -0.35), r=0.0140, n=48, iris=0.0058, cut=0.0005, pupil=0.0022, deep=0.0012, back=0.0006):
    """Eyeball with an incised iris ring and a drilled pupil, as on cast statues."""
    k = unit(np.asarray(look, float)); x = unit(np.cross(k, (0, 0, 1))); y = np.cross(x, k); a = np.r_[np.linspace(0, 0.62, n), np.linspace(0.66, np.pi, n // 2)]; b = np.linspace(0, 2 * np.pi, 2 * n); A, B = np.meshgrid(a, b, indexing="ij"); s = A * r
    R = r - cut * np.exp(-((s - iris) / 0.00035) ** 2) - deep * smoothstep(pupil * 1.15, pupil * 0.8, s)
    P = R[..., None] * (np.cos(A)[..., None] * k + np.sin(A)[..., None] * (np.cos(B)[..., None] * x + np.sin(B)[..., None] * y)) + np.asarray(e) + [0, back, 0]; f = grid_faces(len(a), 2 * n)
    q = P.reshape(-1, 3); c = np.cross(q[f[5 * n, 1]] - q[f[5 * n, 0]], q[f[5 * n, 2]] - q[f[5 * n, 0]]); return q, f if c @ (q[f[5 * n, 0]] - e) > 0 else f[:, ::-1]


# ---------------------------------------------------------------- finishing cloth
def subdivide(v, f, uv=None, levels=1, flat=False):
    """Catmull-Clark through Blender. uv is per corner. Returns verts, quads, uv per corner."""
    o = obj("sub", mesh("sub", v, f, uv)); m = o.modifiers.new("s", "SUBSURF"); m.levels = m.render_levels = levels; m.use_limit_surface = False
    if flat: m.subdivision_type = "SIMPLE"
    bpy.context.view_layer.update(); b = baked(o); me = b.data; V = co(me); Q = quads(me); U = None
    if uv is not None: U = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", U); U = U.reshape(-1, 2)
    for x in (o, b): d = x.data; bpy.data.objects.remove(x); bpy.data.meshes.remove(d)
    return V, Q, U


def vnormals(v, f):
    n = np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]]) if f.shape[1] == 4 else np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); N = np.zeros_like(v)
    for k in range(f.shape[1]):
        for c in range(3): N[:, c] += np.bincount(f[:, k], n[:, c], len(v))
    return unit(N)


def corner_to_vert(uv, f, n):
    out = np.zeros((n, 2)); out[f.ravel()] = uv; return out


def boundary(f):
    """Directed edges used by one face only."""
    k = f.shape[1]; e = np.concatenate([f[:, [i, (i + 1) % k]] for i in range(k)]); s = np.sort(e, 1); key = s[:, 0].astype(np.int64) * (s.max() + 1) + s[:, 1]; u, i, c = np.unique(key, return_index=True, return_counts=True); return e[i[c == 1]]


def shell(v, f, uv, thick, relief=None):
    """Close a cloth sheet into a solid: outer face raised by `relief` per vertex, inner face set back, open rims stitched."""
    N = vnormals(v, f); n = len(v); A = v + N * (thick / 2 + (0 if relief is None else relief))[..., None] if np.ndim(relief) else v + N * thick / 2; B = v - N * thick / 2; e = boundary(f); rim = np.stack([e[:, 1], e[:, 0], e[:, 0] + n, e[:, 1] + n], 1)
    luv = uv.reshape(len(f), f.shape[1], 2); er = corner_to_vert(uv, f, n); return np.concatenate([A, B]), np.concatenate([f, f[:, ::-1] + n, rim]), np.concatenate([luv, luv[:, ::-1], np.stack([er[e[:, 1]], er[e[:, 0]], er[e[:, 0]] + 0.001, er[e[:, 1]] + 0.001], 1)]).reshape(-1, 2)


def cast_band(sk, axis, z0, z1, n=160, m=11, r0=0.6, clear=0.003, tight=9, tilt=(0, 0)):
    """A grid of points wrapped round a figure between two heights: rays run in to the axis, then the band is drawn taut over the hollows."""
    G = np.zeros((n, m, 3)); axis = np.asarray(axis, float)
    for j in range(m):
        R = np.zeros(n); D = []
        for i in range(n):
            a = 2 * np.pi * i / n; d = np.array([np.sin(a), -np.cos(a), 0]); D.append(d); c = np.array([axis[0], axis[1], 0]) + [0, 0, z0 + (z1 - z0) * j / (m - 1) + tilt[0] * np.sin(a) - tilt[1] * np.cos(a)]; h = sk.cast(c + d * r0, -d); R[i] = np.linalg.norm(h[0][:2] - c[:2]) if h else np.nan; G[i, j] = c
        ok = np.isfinite(R); R = np.interp(np.arange(n), np.nonzero(ok)[0], R[ok]); X = np.array(D)[:, :2] * R[:, None]
        # convex hull radius: cloth under tension bridges hollows
        H = np.array([max(((X @ np.array([np.cos(t), np.sin(t)])).max() / max(np.cos(t - np.arctan2(D[i][1], D[i][0])), 0.2)) if False else 0 for t in (0,)) for i in range(n)]) * 0
        from scipy.spatial import ConvexHull
        hv = X[ConvexHull(X).vertices]; 
        for i in range(n):
            d = np.array(D[i][:2]); a, b = hv, np.roll(hv, -1, 0); e = b - a; den = d[0] * e[:, 1] - d[1] * e[:, 0]; t = (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / np.where(np.abs(den) < 1e-12, 1e-12, den); s = (a[:, 0] * d[1] - a[:, 1] * d[0]) / np.where(np.abs(den) < 1e-12, 1e-12, den); g = (t > 0) & (s >= -1e-6) & (s <= 1 + 1e-6); H[i] = t[g].min() if g.any() else R[i]
        k = np.ones(tight) / tight; H = np.convolve(np.r_[H[-tight:], H, H[:tight]], k, "same")[tight:-tight]; G[:, j, :2] += np.array(D)[:, :2] * (H + clear)[:, None]
    G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4; return G


def collar_grid(sk, centre, dirs, length, step, clear, start=0.055, smooth=4):
    """Paths running out from the neck over the shoulders and chest; the grid (paths, steps, 3) carries a collar."""
    m = int(length / step) + 1; G = []
    for a in dirs:
        d = np.array([np.sin(a), -np.cos(a), 0.0]); p = np.asarray(centre) + d * start; q = sk.cast(p + np.array([0, 0, 0.25]), (0, 0, -1)); p = q[0] if q else p; P = sk.march(p, d + np.array([0, 0, -0.35]), length * 1.3, step, clear, weight=0.12, stiff=0.75); G.append(resample(P, max(len(P), 2))[:m] if len(P) >= m else resample(P, m))
    G = np.array(G)
    for _ in range(smooth): G = (np.roll(G, 1, 0) + 2 * G + np.roll(G, -1, 0)) / 4; G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4
    return G


# ---------------------------------------------------------------- the cherub's head, jewellery and dress
# Levantine and Phoenician ivories (Megiddo, Samaria, Arslan Tash) give the type: a youthful beardless face under an Egyptian
# style wig of twisted locks, snail curls on the brow under a fillet, broad collar, fringed robe tied with a sash.
HEAD = np.array([0, -0.040, 1.585])  # inside the skull of the half and half body


def cherub_face(v, eyes, down=15, up=3):
    v = v.copy()
    def push(c, r, d):
        for sx in (1, -1): v[:] += near(v, np.array(c) * [sx, 1, 1], r)[:, None] * np.array(d) * [sx, 1, 1]
    push((.0265, -.128, 1.482), (.009, .02, .007), (.0012, .002, .0022))   # corners of the mouth lifted a little
    push((0, -.146, 1.474), (.016, .012, .006), (0, -.0008, 0)); push((0, -.146, 1.489), (.014, .012, .004), (0, -.0007, 0))
    push((.03, -.135, 1.572), (.022, .012, .006), (0, -.0018, .0008))      # brow edge
    push((.047, -.115, 1.553), (.006, .010, .004), (.0022, .0008, .0005))  # outer corner of the eye drawn out
    push((0, -.15, 1.55), (.006, .02, .02), (0, -.0012, 0))                # bridge of the nose
    return lids(v, eyes, down, up)


def cherub_wig(sk, face_sk, rng, Rm, org, low=False, r=.0068, n=22, drop=(.30, .36), curl=.0098):
    """Locks parted over the crown, two layers deep, then two rows of snail curls on the brow. Rm and org carry rest points into the pose."""
    place = lambda p: np.asarray(p) @ Rm.T + org; out, ends = [], []
    for sx in (1, -1):
        for layer in (0, 1):
            for i in range(n):
                a = (i + .5 * layer + rng.uniform(-.12, .12)) / (n - 1); phi = np.radians(74 + 106 * min(a, 1)); top = np.array([sx * .002, -.092 + .13 * min(a * 1.15, 1), 1.70]); d0 = unit(top - HEAD); end = np.array([sx * np.sin(phi), -np.cos(phi), -.10]); P = []
                for q in np.linspace(0, 1, 26):
                    d = unit(d0 * (1 - q) + end * q + np.array([sx * .55, 0, .25]) * np.sin(np.pi * q) * .5); h = face_sk.cast(place(HEAD + d * .25), Rm @ -d); P.append(h[0] + h[1] * (r * (.55 + .65 * layer)) if h else P[-1])
                P = smooth_path(np.array(P), 2); L = drop[0] + (drop[1] - drop[0]) * float(smoothstep(.3, 1, a)) + rng.normal(0, .006)
                tail = sk.march(P[-1], P[-1] - P[-3] + np.array([0, -.0010 * (a < .35), 0]), L, .006, r * (1.10 + .55 * layer), weight=.5, stiff=.45); path = np.concatenate([P[:-1], tail]); out += lock(path, r * rng.uniform(.93, 1.07), rng, twist=95, low=low)
    for row, (el, rr) in enumerate(((31, 1.0), (40, .97))):
        k = 12 + row
        for i in range(k):
            phi = np.radians(np.interp((i + .5) / k, [0, 1], [-76, 76]) + rng.normal(0, .6)); e = np.radians(el - 16 * (1 - np.cos(phi)) ** 1.3 + rng.normal(0, .4)); d = np.array([np.sin(phi) * np.cos(e), -np.cos(phi) * np.cos(e), np.sin(e)]); h = face_sk.cast(place(HEAD + d * .25), Rm @ -d); p, nn = h; s = np.sign(phi) or 1
            x = unit(np.cross(nn, Rm @ np.array([0, 0, 1.]))); y = np.cross(nn, x); th = np.linspace(0, 2 * np.pi * 2.3, 14 if low else 60); R = curl * rr * rng.uniform(.94, 1.05) * np.linspace(1, .16, len(th)); a0 = rng.uniform(-.4, .4)
            pts = p + nn * (.0025 + .55 * (R[0] - R))[:, None] + R[:, None] * (np.cos(s * th + a0)[:, None] * x + np.sin(s * th + a0)[:, None] * y); out.append(tube(pts, curl * .27 * np.linspace(1, .75, len(th)), 4 if low else 10))
    return out


def fillet(sk, Rm, org, tilt=9, el=44, half=.0062, thick=.0022, low=False, n=220, bumps=44):
    """A gold band round the brow, over the locks, with rosettes."""
    n = 48 if low else n; m = 5 if low else 17; C = org + Rm @ (HEAD + [0, 0, .0]); G = np.zeros((n, m, 3)); R = []
    for i in range(n):
        a = 2 * np.pi * i / n; e = np.radians(el - tilt * (1 - np.cos(a))); d = Rm @ np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)]); h = sk.cast(C + d * .3, -d); R.append((d, np.linalg.norm(h[0] - C) if h else np.nan))
    r = np.array([x[1] for x in R]); r = np.where(np.isfinite(r), r, np.nanmedian(r)); k = np.ones(9) / 9; r = np.maximum(np.convolve(np.r_[r[-9:], r, r[:9]], k, "same")[9:-9], r * .997) + .0012; up = Rm @ np.array([0, 0, 1.])
    for i in range(n): d = R[i][0]; t = unit(up - d * (up @ d)); G[i] = C + d * r[i] + np.linspace(-half, half, m)[:, None] * t
    x = np.linspace(-1, 1, m)[None]; a = np.arange(n)[:, None] / n * bumps * 2 * np.pi; rel = np.where(np.abs(x) > .72, .0009, .0) + np.where(np.abs(x) < .62, .0011 * np.clip(np.cos(a / 1) * .5 + .5, 0, 1) ** .6 * np.sqrt(np.clip(1 - (x / .62) ** 2, 0, 1)), 0)
    return ribbon(G, thick, normal=G - C, relief=None if low else np.broadcast_to(rel, (n, m)).copy(), closed=True)


def broad_collar(sk, centre, rng, low=False, start=.066, rows=(("bead", .011), ("tube", .017), ("bead", .008), ("tube", .017), ("bead", .008), ("drop", .021)), n=76):
    """Rows of cylinder beads and drops on the shoulders and chest, in the manner of the Egyptian broad collar the ivories copy."""
    out = []; dirs = np.linspace(0, 2 * np.pi, 72, endpoint=False); G = collar_grid(sk, centre, dirs, sum(r[1] for r in rows) + .004, .003, .003, start, 6)
    def at(a, s): i = (a / (2 * np.pi)) % 1 * len(dirs); j = min(s / .003, G.shape[1] - 1.001); i0, j0 = int(i), int(j); fi, fj = i - i0, j - j0; g = lambda x, y: G[x % len(dirs), min(y, G.shape[1] - 1)]; return (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj
    s = 0
    for kind, h in rows:
        ring = np.linalg.norm(np.diff(np.array([at(2 * np.pi * i / 72, s + h / 2) for i in range(73)]), axis=0), axis=1).sum(); w = {"bead": h * .98, "tube": .0068, "drop": .0098}[kind]; k = int(ring / w)
        for i in range(k):
            a = 2 * np.pi * (i + .5) / k; p0, p1 = at(a, s + h * .04), at(a, s + h * .96); q = sk.near((p0 + p1) / 2)[1]; w1 = ring / k * .5
            if kind == "bead": c = (p0 + p1) / 2 + q * h * .12; t = unit(np.cross(q, p1 - p0)); u = np.linspace(-1, 1, 4 if low else 8); out.append(tube(c + t * u[:, None] * w1 * .96, w1 * np.sqrt(np.clip(1.02 - u * u * .86, 0, 1)) * rng.uniform(.94, 1.03), 5 if low else 10, up=q))
            else:
                u = np.linspace(0, 1, 4 if low else (7 if kind == "tube" else 11)); prof = np.interp(u, [0, .06, .94, 1], [.75, .97, .97, .75]) if kind == "tube" else np.interp(u, [0, .1, .35, .7, .88, 1], [.42, .5, .72, 1.0, .85, .3])
                out.append(tube(p0 + (p1 - p0) * u[:, None] + q * w1 * .35, w1 * prof * rng.uniform(.95, 1.02), 5 if low else 10, up=q))
        s += h
    # backing sheet so that nothing shows between the rows
    out.append(ribbon(np.concatenate([G, G[:1]]), .0012, normal=np.array([0, -.2, 1]))); return out


def hem_relief(uv, bottom=.05, scale=1.0):
    """Woven border for the robe: two raised cords and a row of tongues, heights in metres on the flat pattern."""
    h = uv[:, 1] - bottom; x = uv[:, 0]; r = np.zeros(len(uv)); cord = lambda c, w, a: a * np.sqrt(np.clip(1 - ((h - c) / w) ** 2, 0, 1)) * (.8 + .2 * np.sin((x + h) * 900))
    r += cord(.006, .0045, .0022) + cord(.052, .003, .0016) + cord(.0595, .003, .0016)
    p = .022; q = ((x / p) % 1 - .5) * p; t = np.clip((h - .012) / .036, 0, 1); w = .0088 * np.sqrt(np.clip(1 - np.clip((t - .55) / .45, 0, 1) ** 2, 0, 1)) * ((h > .012) & (h < .048)); d = np.abs(q) / np.maximum(w, 1e-5); r += np.where(w > 0, .0015 * smoothstep(1.0, .75, d) - .0008 * smoothstep(.62, .5, d), 0); return r * scale


def skin_faces(f, W, names, drop=("pelvis", "spine", "thigh", "shin", "clav"), lim=.5):
    """Faces of the body that stay: whatever is not covered by the robe."""
    k = [i for i, n in enumerate(names) if any(n.startswith(d) for d in drop)]; return f[(W[:, k].sum(1)[f] < lim).any(1)]


def compact(v, f, uv=None):
    u, i = np.unique(f, return_inverse=True); return (v[u], i.reshape(f.shape)) if uv is None else (v[u], i.reshape(f.shape), uv)


# ---------------------------------------------------------------- assembly
def box_uv(v, f):
    """Per corner uv in the units of v, projected along each face's main axis."""
    n = np.abs(np.cross(v[f[:, 2]] - v[f[:, 0]], v[f[:, 3]] - v[f[:, 1]])); a = n.argmax(1); c = v[f]; return np.where(a[:, None, None] == 0, c[..., [1, 2]], np.where(a[:, None, None] == 1, c[..., [0, 2]], c[..., [0, 1]])).reshape(-1, 2)


def merge_parts(P, scale):
    """dict of (verts, quads, uv) -> one mesh; uv per vertex or per corner in metres, or None for a box projection. Feather uv in [0, 1] is left at a small size."""
    V, Q, U, n = [], [], [], 0
    for k, (v, f, uv) in P.items():
        u = box_uv(v, f) if uv is None else (uv[f.ravel()] if len(uv) == len(v) else uv); V.append(v); Q.append(f + n); U.append(u * scale * (.35 if k == "wings" else 1)); n += len(v)
    return np.concatenate(V), np.concatenate(Q), np.concatenate(U)


def degenerate_free(f, uv):
    """Quads with a repeated corner become triangles."""
    t = (f[:, 2] == f[:, 3]) | (f[:, 0] == f[:, 3]); t |= (f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]); luv = uv.reshape(len(f), 4, 2); T, TU = [], []
    for i in np.nonzero(t)[0]:
        k = [c for c in range(4) if f[i, c] != f[i, (c + 1) % 4]]
        if len(k) == 3: T.append(f[i, k]); TU.append(luv[i, k])
    F = [f[~t]] + ([np.array(T)] if T else []); return F, np.concatenate([luv[~t].reshape(-1, 2)] + ([np.array(TU).reshape(-1, 2)] if T else []))


def place(P, scale, turn, off, name, mat):
    """Put a figure into the world: scale about its own origin, turn about z in degrees, then move."""
    v, f, uv = merge_parts(P, scale); a = math.radians(turn); R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]); F_, U = degenerate_free(f, uv); return obj(name, mesh(name, (v * scale) @ R.T + np.asarray(off), F_, U), mat)


# ---------------------------------------------------------------- painted skin
# The MakeHuman project's base mesh and skin photographs-turned-paint are CC0 (stated in the header of base.obj and of every
# skin's .mhmat). Only the colour is used: it is carried across to the scanned head through matched landmarks.
MH = core.WORK / "dl_mh"
LM_FRONT = {  # name: (base mesh px, scan px) read off matched 640 px front views, 0.3 m wide
    "eye_out": ((226, 278), (216, 257)), "eye_in": ((279, 284), (280, 264)), "lid_up": ((252, 269), (247, 245)), "lid_low": ((253, 290), (247, 269)), "nose_tip": ((320, 350), (320, 335)), "wing": ((286, 357), (279, 335)),
    "nose_base": ((320, 378), (320, 357)), "mouth": ((265, 423), (257, 411)), "seam": ((320, 423), (320, 409)), "lip_up": ((320, 403), (320, 391)), "lip_low": ((320, 447), (320, 428)), "chin": ((320, 500), (320, 490)), "brow": ((250, 245), (245, 225)),
    "bridge": ((320, 275), (320, 250)), "forehead": ((320, 150), (320, 130)), "cheek": ((215, 360), (200, 345)), "jaw": ((235, 470), (215, 455))}
LM_SIDE = {"ear_top": ((965, 265), (930, 242)), "ear_low": ((985, 378), (965, 360)), "ear_front": ((990, 330), (970, 300)), "temple": ((1060, 250), (1040, 225))}


def head_uv(mix=0.06):
    """For each scan point of the head: a place in the base mesh's texture. Cached."""
    p = CACHE / f"head_uv_{mix:.2f}.npz"
    if p.exists(): return np.load(p)["uv"]
    from scipy.interpolate import RBFInterpolator
    from mathutils.bvhtree import BVHTree
    d = np.load(CACHE / "mhbase.npz"); v, vt, f, ft = d["v"], d["vt"], d["f"], d["ft"]; tv = v[np.unique(f)][:, 2].max(); S = scans(2); s = S["m"] * (1 - mix) + S["fem"] * mix; ts = s[:, 2].max()
    hf = f[v[f][:, :, 2].min(1) > tv - .34]; hft = ft[v[f][:, :, 2].min(1) > tv - .34]; sf = S["f"][s[S["f"]][:, :, 2].min(1) > ts - .34]; mk, sk = Skin((v, hf)), Skin((s, sf)); A, B = [], []
    for n, (a, b) in LM_FRONT.items():
        for sx in ((1, -1) if abs(a[0] - 320) > 3 else (1,)):
            q = [(k, (sx * (px - 320) / 640 * .3, t - .14 + (320 - py) / 640 * .3)) for k, (px, py), t in ((mk, a, tv), (sk, b, ts))]; h = [k.cast((x, -.4, z), (0, 1, 0)) for k, (x, z) in q]
            if all(h): A.append(h[0][0]); B.append(h[1][0])
    for n, (a, b) in LM_SIDE.items():
        for sx in (1, -1):
            h = [k.cast((sx * .4, -.05 - (px - 640 - 320) / 640 * .3, t - .14 + (320 - py) / 640 * .3), (-sx, 0, 0)) for k, (px, py), t in ((mk, a, tv), (sk, b, ts))]
            if all(h): A.append(h[0][0]); B.append(h[1][0])
    A, B = np.array(A), np.array(B); u, inv = np.unique(hf, return_inverse=True); hv = v[u]; q = inv.reshape(hf.shape); w = hv + RBFInterpolator(A, B - A, kernel="thin_plate_spline", smoothing=1e-6)(hv); tree = BVHTree.FromPolygons(s.tolist(), sf.tolist())
    for it in range(8):
        N = vnormals(w, q); D = np.zeros_like(w)
        for i in range(len(w)):
            c, n, _, dist = tree.find_nearest(Vector(w[i]))
            if dist < .02 and (np.array(n) @ N[i]) * (1 if True else 0) > .3: D[i] = np.array(c) - w[i]
        D = relax(D, q, 6, .5); w = w + D * .8
    tr = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); tt = np.concatenate([hft[:, [0, 1, 2]], hft[:, [0, 2, 3]]]); t2 = BVHTree.FromPolygons(w.tolist(), tr.tolist()); S3 = scans(3); p3 = S3["m"] * (1 - mix) + S3["fem"] * mix; uv = np.full((len(p3), 2), -1.0); idx = np.nonzero(p3[:, 2] > ts - .33)[0]; C = np.zeros((len(idx), 3)); T = np.zeros(len(idx), int)
    for k, i in enumerate(idx): c, n, T[k], _ = t2.find_nearest(Vector(p3[i])); C[k] = c
    a, b, c = (w[tr[T, k]] for k in range(3)); e0, e1, e2 = b - a, c - a, C - a; d00, d01, d11, d20, d21 = (e0 * e0).sum(1), (e0 * e1).sum(1), (e1 * e1).sum(1), (e2 * e0).sum(1), (e2 * e1).sum(1); den = d00 * d11 - d01 * d01; y = (d11 * d20 - d01 * d21) / den; z = (d00 * d21 - d01 * d20) / den
    uv[idx] = vt[tt[T, 0]] * (1 - y - z)[:, None] + vt[tt[T, 1]] * y[:, None] + vt[tt[T, 2]] * z[:, None]; np.savez(p, uv=uv); return uv


def sample(img, uv):
    """Bilinear lookup; img is (h, w, c) with the first row at the top."""
    h, w = img.shape[:2]; x = np.clip(uv[:, 0] * w - .5, 0, w - 1.001); y = np.clip((1 - uv[:, 1]) * h - .5, 0, h - 1.001); i, j = y.astype(int), x.astype(int); a, b = (y - i)[:, None], (x - j)[:, None]
    return (img[i, j] * (1 - a) + img[i + 1, j] * a) * (1 - b) + (img[i, j + 1] * (1 - a) + img[i + 1, j + 1] * a) * b


# ---------------------------------------------------------------- palaeo-Hebrew
# Letter shapes as pen strokes on a unit box, drawn after eighth to sixth century BC Judahite seals and ostraca. Read right to left.
def _ring(cx, cy, r, n=17): return [(cx + r * math.cos(2 * math.pi * i / (n - 1)), cy + r * math.sin(2 * math.pi * i / (n - 1))) for i in range(n)]
PALAEO = {
    "א": [[(.95, .88), (.05, .52), (.95, .22)], [(.66, 1.02), (.50, -.02)]], "ב": [[(.80, .52), (.34, .62), (.52, 1.0), (.82, .86), (.78, .45), (.62, .10), (.10, .02)]], "ג": [[(.80, 0), (.62, 1.0), (.18, .62)]],
    "ד": [[(.86, 0), (.76, 1.0), (.12, .60), (.80, .42)]], "ה": [[(.76, 0), (.86, 1.0), (.08, .86)], [(.83, .74), (.12, .58)], [(.80, .48), (.16, .31)]], "ו": [[(.60, 0), (.58, .52), (.86, .70), (.90, 1.0)], [(.58, .52), (.24, .62), (.14, .94)]],
    "ז": [[(.12, 1.0), (.90, .94)], [(.62, .97), (.38, .04)], [(.08, .04), (.88, 0)]], "ח": [[(.16, 0), (.20, 1.0)], [(.80, 0), (.84, 1.0)], [(.19, .82), (.83, .88)], [(.18, .50), (.82, .56)], [(.17, .18), (.81, .24)]],
    "ט": [_ring(.5, .5, .42), [(.22, .80), (.78, .20)], [(.22, .20), (.78, .80)]], "י": [[(.92, .02), (.34, .06), (.62, .98), (.06, .84)], [(.48, .52), (.02, .42)]], "כ": [[(.62, 0), (.58, .50), (.94, .92)], [(.58, .50), (.14, .92)], [(.58, .50), (.50, 1.0)]],
    "ל": [[(.30, 1.0), (.26, .20), (.58, 0), (.86, .24)]], "מ": [[(.02, .62), (.20, .96), (.38, .62), (.58, .96), (.76, .60), (.82, .30), (.60, 0)]], "נ": [[(.10, .92), (.34, .58), (.66, .94), (.74, .40), (.58, 0)]],
    "ס": [[(.52, 0), (.54, 1.0)], [(.14, .92), (.90, .96)], [(.16, .70), (.88, .74)], [(.18, .48), (.86, .52)]], "ע": [_ring(.5, .45, .36)], "פ": [[(.24, .62), (.52, 1.0), (.80, .74), (.62, 0)]], "צ": [[(.20, 0), (.24, 1.0)], [(.23, .72), (.56, .92), (.62, .52), (.94, .66)]],
    "ק": [_ring(.5, .74, .27), [(.50, 1.02), (.50, 0)]], "ר": [[(.78, 0), (.74, 1.0), (.14, .70), (.74, .46)]], "ש": [[(.0, .86), (.26, .16), (.50, .74), (.74, .16), (1.0, .86)]], "ת": [[(.10, .90), (.90, .12)], [(.14, .10), (.84, .92)]], "·": [[(.5, .45), (.5, .55)]]}
TRIBES = ["ראובן", "שמעון", "לוי", "יהודה", "דן", "נפתלי", "גד", "אשר", "יששכר", "זבולן", "יוסף", "בנימן"]  # in the order of birth, Exodus 28:10


def inscription(text, height, gap=.32, word=.55, widths=.82):
    """Strokes of a line of text as segments (n, 2, 2), centred on the origin, first letter at the right."""
    x, S = 0.0, []
    for c in text:
        if c == " ": x -= word * height; continue
        w = height * (widths if c != "·" else .2); x -= w
        for s in PALAEO[c]: p = np.array(s, float) * [w, height] + [x, 0]; S += [(p[i], p[i + 1]) for i in range(len(p) - 1)]
        x -= gap * height
    S = np.array(S); lo, hi = S.reshape(-1, 2).min(0), S.reshape(-1, 2).max(0); return S - (lo + hi) / 2


def engrave(p, segs, width, depth):
    """Depth of a V-cut with a rounded floor at 2D points p."""
    d = np.full(len(p), 1e9)
    for a, b in segs: e = b - a; t = np.clip(((p - a) @ e) / max(e @ e, 1e-12), 0, 1); d = np.minimum(d, np.linalg.norm(p - a - t[:, None] * e, axis=1))
    return -depth * np.clip(1 - d / width, 0, 1) ** .7
