"""People: bodies, faces, expressions, rig, skin, hair and drape for the cast.

Bodies are generated from the MakeHuman base mesh, its shape targets, its painted skins and the face units pack. Every one of
those files carries a CC0 notice of its own (base.obj and *.mhmat headers, packs/*.json). Only the data is read; no add-on code runs.

Everything here works in metres, figure facing -Y, left hand at +X, soles on z = 0. `place()` scales to cubits at the end.
"""
import contextlib, gzip, glob, hashlib, json, math, os, pathlib, sys, time, zipfile, urllib.request
import bpy, numpy as np
from mathutils import Matrix, Vector
from scipy.spatial import cKDTree
import core
import figure_lib as F
from figure_lib import smoothstep, unit

HERE = core.WORK / "people"; MP = HERE / "dl_mpfb/x/data"; SYS = HERE / "dl_sys/x"; FU = HERE / "dl_face/x/targets/faceunits"; SK = HERE / "dl_skins/x/skins"; CACHE = HERE / "cache"
for p in (HERE, CACHE): p.mkdir(parents=True, exist_ok=True)
NBODY = 13380
TOBL = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1) * 0.1  # their decimetres, Y up, Z forward -> metres, Z up, facing -Y


# ---------------------------------------------------------------- source data
def base():
    p = CACHE / "base.npz"
    if p.exists(): return dict(np.load(p))
    v, vt, f, ft, grp, g = [], [], [], [], [], ""
    for l in open(MP / "3dobjs/base.obj"):
        s = l.split()
        if not s: continue
        if s[0] == "v": v.append([float(x) for x in s[1:4]])
        elif s[0] == "vt": vt.append([float(x) for x in s[1:3]])
        elif s[0] == "g": g = s[1]
        elif s[0] == "f" and g == "body": q = [x.split("/") for x in s[1:]]; f.append([int(x[0]) - 1 for x in q]); ft.append([int(x[1]) - 1 for x in q])
    out = dict(v=TOBL(np.array(v)), vt=np.array(vt), f=np.array(f), ft=np.array(ft)); np.savez(p, **out); return out


_T = {}
def target(name):
    """Sparse shape target as (indices, displacement in metres). 'fu:jawOpen' reads the face units pack."""
    if name in _T: return _T[name]
    p = FU / f"{name[3:]}.target" if name.startswith("fu:") else MP / f"targets/{name}.target.gz"
    if not p.exists(): raise KeyError(name)
    raw = (gzip.open(p, "rt") if p.suffix == ".gz" else open(p)).read()
    a = np.array([l.split()[:4] for l in raw.splitlines() if l.strip() and l[0] not in "#\""], float).reshape(-1, 4)
    _T[name] = (a[:, 0].astype(int), TOBL(a[:, 1:])); return _T[name]


def add(v, name, w):
    if abs(w) > 1e-6: i, d = target(name); v[i] += d * w


def macro(sex, age, muscle, weight, height, proportions=0.5, race=(0.6, 0.15, 0.25)):
    """Weighted list of macro targets. sex 0 female 1 male, age 0.5 young adult .. 1 very old, the rest 0..1; race = caucasian, asian, african part shapes."""
    half = lambda x, a, b, c: [(a, 1 - x * 2), (b, x * 2)] if x < 0.5 else [(b, 2 - x * 2), (c, x * 2 - 1)]
    S = [("female", 1 - sex), ("male", sex)]; A = [("young", 2 - age * 2), ("old", age * 2 - 1)]
    M = half(muscle, "minmuscle", "averagemuscle", "maxmuscle"); W = half(weight, "minweight", "averageweight", "maxweight")
    H = [("minheight", max(0, 1 - height * 2)), ("maxheight", max(0, height * 2 - 1))]; P = [("uncommonproportions", max(0, 1 - proportions * 2)), ("idealproportions", max(0, proportions * 2 - 1))]
    out = []
    for s, a in S:
        for g, b in A:
            for r, c in zip(("caucasian", "asian", "african"), race): out.append((f"macrodetails/{r}-{s}-{g}", a * b * c))
            for m, c in M:
                for w, d in W:
                    k = a * b * c * d; out.append((f"macrodetails/universal-{s}-{g}-{m}-{w}", k))
                    for h, e in H: out.append((f"macrodetails/height/{s}-{g}-{m}-{w}-{h}", k * e))
                    for q, e in P: out.append((f"macrodetails/proportions/{s}-{g}-{m}-{w}-{q}", k * e))
    return [(n, w) for n, w in out if w > 1e-4]


def rig_data():
    r = json.load(open(MP / "rigs/standard/rig.default.json")); g = json.load(open(MP / "mesh_metadata/basemesh_vertex_groups.json"))
    b = r.get("bones", r); order = []
    def go(n):
        if n in order: return
        if b[n]["parent"]: go(b[n]["parent"])
        order.append(n)
    for n in b: go(n)
    return b, order, g


def weights(order):
    p = CACHE / "weights.npz"
    if p.exists(): return np.load(p)["W"]
    w = json.load(open(MP / "rigs/standard/weights.default.json"))["weights"]; W = np.zeros((19158, len(order)), np.float32)
    for n, rows in w.items():
        if n in order:
            for i, x in rows: W[i, order.index(n)] = x
    # expressions move the face, so the face bones hand their weight to the head and the jaw stays with the targets too
    head = order.index("head")
    for k, n in enumerate(order):
        if n.split("0")[0].rstrip(".LR") in ("levator", "oculi", "orbicularis", "oris", "risorius", "special", "temporalis", "tongue") or n.startswith(("eye.", "jaw")): W[:, head] += W[:, k]; W[:, k] = 0
    for a, b in (("breast.L", "spine02"), ("breast.R", "spine02")): W[:, order.index(b)] += W[:, order.index(a)]; W[:, order.index(a)] = 0
    s = W.sum(1); bad = s < 1e-4; W[~bad] /= s[~bad, None]
    v = base()["v"]; W[bad] = W[~bad][cKDTree(v[~bad]).query(v[bad])[1]]; np.savez_compressed(p, W=W); return W


def mhclo(folder, name):
    """A fitted part: obj mesh plus its binding to the base mesh."""
    d = SYS / folder; v, vt, f, ft = [], [], [], []
    for l in open(d / f"{name}.obj"):
        s = l.split()
        if not s: continue
        if s[0] == "v": v.append([float(x) for x in s[1:4]])
        elif s[0] == "vt": vt.append([float(x) for x in s[1:3]])
        elif s[0] == "f": q = [x.split("/") for x in s[1:]]; q = (q + [q[-1]])[:4]; f.append([int(x[0]) - 1 for x in q]); ft.append([int(x[1]) - 1 for x in q])
    I, B, O, sc, on = [], [], [], {}, False
    for l in open(d / f"{name}.mhclo"):
        s = l.split()
        if not s: on = False if on and I else on; continue
        if s[0][1:] == "_scale": sc[s[0][0]] = (int(s[1]), int(s[2]), float(s[3]))
        if s[0] == "verts": on = True; continue
        if on:
            if len(s) == 1 and s[0].isdigit(): I.append([int(s[0])] * 3); B.append([1, 0, 0]); O.append([0, 0, 0])
            elif len(s) >= 6 and s[0].isdigit(): I.append([int(x) for x in s[:3]]); B.append([float(x) for x in s[3:6]]); O.append([float(x) for x in s[6:9]] if len(s) >= 9 else [0, 0, 0])
            else: on = False
    return dict(f=np.array(f), vt=np.array(vt), ft=np.array(ft), I=np.array(I)[:len(v)], B=np.array(B)[:len(v)], O=np.array(O, float)[:len(v)], sc=sc)


def fit(c, v):
    """Positions of a fitted part on base vertices v (metres, Blender axes)."""
    s = np.ones(3)
    for k, (a, b, d) in c["sc"].items(): ax = {"x": 0, "y": 2, "z": 1}[k]; s["xyz".index(k)] = abs(v[a, ax] - v[b, ax]) * 10 / d
    return np.einsum("ij,ijk->ik", c["B"], v[c["I"]]) + TOBL(c["O"] * s)


# ---------------------------------------------------------------- a person
class Person:
    def __init__(self, spec):
        """spec: sex, age, muscle, weight, height (0..1), metres (standing height), race, shape {target: weight}, warp(v)->v."""
        b = base(); v = b["v"].copy(); self.spec = spec
        for n, w in macro(*(spec[k] for k in ("sex", "age", "muscle", "weight")), spec.get("height", .5), spec.get("proportions", .5), spec.get("race", (.6, .15, .25))): add(v, n, w)
        for n, w in spec.get("shape", {}).items():
            if "*" in n:  # both sides
                for s in "lr": add(v, n.replace("*", s), w)
            else: add(v, n, w)
        lo = v[:NBODY, 2].min(); self.k = spec["metres"] / (v[:NBODY, 2].max() - lo); v[:, 2] -= lo; v *= self.k
        if "warp" in spec: v = spec["warp"](v)
        self.v0 = v; self.f, self.ft, self.vt = b["f"], b["ft"], b["vt"]
        self.bones, self.order, self.groups = rig_data(); self.W = weights(self.order); self.ix = {n: i for i, n in enumerate(self.order)}
        self.par = [self.ix.get(self.bones[n]["parent"], -1) for n in self.order]
        def end(e):
            if e["strategy"] == "CUBE": i0, i1 = self.groups[e["cube_name"]][0]; return v[i0:i1 + 1].mean(0)
            if e["strategy"] == "VERTEX": return v[e["vertex_index"]]
            return v[e["vertex_indices"]].mean(0)
        self.H = np.array([end(self.bones[n]["head"]) for n in self.order]); self.Tl = np.array([end(self.bones[n]["tail"]) for n in self.order])
        self.eye = {s: v[14598:14670].mean(0) if s == "L" else v[14670:14742].mean(0) for s in "LR"}
        self.parts = {"eyes": mhclo("eyes/high-poly", "high-poly"), "teeth": mhclo("teeth/teeth_base", "teeth_base"), "tongue": mhclo("tongue/tongue01", "tongue01")}

    def express(self, E):
        """Face units and MakeHuman expression units on the neutral face. 'x*' means both sides (Left/Right)."""
        v = self.v0.copy()
        for n, w in E.items():
            for s in (("Left", "Right") if "*" in n else ("",)):
                m = n.replace("*", s); m = m if "/" in m else "fu:" + m
                i, d = target(m); v[i] += d * w * self.k
        return v

    # ---- posing: rotations in the figure's own axes about each bone's head, parents first
    def pose(self, P, root=(0, 0, 0)):
        n = len(self.order); R = np.empty((n, 3, 3)); h = np.empty((n, 3)); self.P = P
        for i, b in enumerate(self.order):
            L = np.eye(3)
            for ax, deg in P.get(b, ()):
                a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(ax, ax) if isinstance(ax, str) else ax
                L = np.array(Matrix.Rotation(math.radians(deg), 3, Vector(a))) @ L
            p = self.par[i]
            if p < 0: R[i] = L; h[i] = self.H[i] + root
            else: R[i] = R[p] @ L; h[i] = h[p] + R[p] @ (self.H[i] - self.H[p])
        self.R, self.h = R, h; return self.mats()

    def mats(self):
        M = np.tile(np.eye(4), (len(self.order), 1, 1)); M[:, :3, :3] = self.R; M[:, :3, 3] = self.h - np.einsum("ijk,ik->ij", self.R, self.H); return M

    def joint(self, n, tail=False):
        i = self.ix[n]; return self.h[i] + self.R[i] @ ((self.Tl if tail else self.H)[i] - self.H[i])

    def turn(self, bone, Q, about=None):
        """Rotate a posed bone and everything below it by world rotation Q about its head."""
        i0 = self.ix[bone]; c = self.h[i0] if about is None else about; kids = {i0}
        for i in range(len(self.order)):
            if self.par[i] in kids: kids.add(i)
        for i in kids: self.R[i] = Q @ self.R[i]; self.h[i] = c + Q @ (self.h[i] - c)

    def aim(self, bone, end, tgt, twist=0.0):
        a = self.h[self.ix[bone]]; d = Vector(self.joint(end) - a).normalized(); t = Vector(np.asarray(tgt) - a).normalized()
        self.turn(bone, np.array(Matrix.Rotation(math.radians(twist), 3, t) @ d.rotation_difference(t).to_matrix()))

    def reach(self, side, wrist, pole, twist=0.0, fore=0.0, chain=("upperarm01", "lowerarm01", "wrist")):
        """Two-bone reach. pole: direction the elbow (or knee) points. `fore` twists the forearm in two steps."""
        A, B, C = (c + "." + side for c in chain); h = self.joint(A); w = np.asarray(wrist, float); l1 = np.linalg.norm(self.joint(B) - h); l2 = np.linalg.norm(self.joint(C) - self.joint(B))
        d = w - h; r = min(np.linalg.norm(d), (l1 + l2) * .998); u = d / np.linalg.norm(d); x = (l1 ** 2 - l2 ** 2 + r ** 2) / (2 * r); y = math.sqrt(max(l1 ** 2 - x ** 2, 0))
        p = np.asarray(pole, float); p = p - (p @ u) * u; p /= np.linalg.norm(p)
        self.aim(A, B, h + u * x + p * y, twist * .5); self.aim(chain[0][:-1] + "2." + side, B, h + u * x + p * y, twist * .5); self.aim(B, C, h + u * r, fore * .35); self.aim(chain[1][:-1] + "2." + side, C, h + u * r, fore * .65)

    def orient(self, bone, along, palm, end=None, refpalm=None):
        """Set a hand: `along` is where the fingers point, `palm` where the palm faces (world)."""
        i = self.ix[bone]; s = bone[-1]
        a0 = self.h[self.ix[f"finger3-1.{s}"]] - self.h[i]; side = self.h[self.ix[f"finger2-1.{s}"]] - self.h[self.ix[f"finger5-1.{s}"]]
        n0 = np.cross(a0, side) * (1 if s == "L" else -1)
        fr = lambda a, n: (lambda a, n: np.stack([a, np.cross(n, a), n], 1))(unit(np.asarray(a, float)), unit(np.asarray(n, float) - unit(np.asarray(a, float)) * (np.asarray(n, float) @ unit(np.asarray(a, float)))))
        self.turn(bone, fr(along, palm) @ fr(a0, n0).T)

    def curl(self, side, bend, spread=0.0, thumb=(20, 20, 20), thumb_in=0.0):
        """Bend fingers 2..5. bend: one number or four, each a number or a (mcp, pip, dip) triple in degrees."""
        s = side; bend = [bend] * 4 if np.isscalar(bend) or (isinstance(bend, tuple)) else bend; w = self.ix[f"wrist.{s}"]
        across = unit(self.h[self.ix[f"finger2-1.{s}"]] - self.h[self.ix[f"finger5-1.{s}"]]); along = unit(self.h[self.ix[f"finger3-1.{s}"]] - self.h[w]); palm = np.cross(along, across) * (1 if s == "L" else -1)
        ax = np.cross(along, palm); rot = lambda a, d: np.array(Matrix.Rotation(math.radians(d), 3, Vector(a)))
        for k, b in enumerate(bend):
            b = (b, b * 1.1, b * .7) if np.isscalar(b) else b
            if spread: self.turn(f"finger{k + 2}-1.{s}", rot(palm, (1.5 - k) * spread * (1 if s == "L" else -1)))
            for j in range(3): self.turn(f"finger{k + 2}-{j + 1}.{s}", rot(ax, b[j]))
        ta = unit(np.cross(self.joint(f"finger1-3.{s}") - self.joint(f"finger1-1.{s}"), palm))
        if thumb_in: self.turn(f"finger1-1.{s}", rot(along, thumb_in * (-1 if s == "L" else 1)))
        tb = unit(palm * .55 + across * .85); ta = unit(np.cross(self.joint(f"finger1-2.{s}") - self.joint(f"finger1-1.{s}"), palm - across * .8))
        for j in range(3): self.turn(f"finger1-{j + 1}.{s}", rot(ta, thumb[j]))

    def deform(self, v, W=None): return F.deform(v, self.W[:len(v)] if W is None else W, self.mats())

    def gaze(self, tgt, spread=0.0):
        """World rotations that point each eye at a world target from its posed place."""
        i = self.ix["head"]; out = {}
        for s in "LR":
            c = self.h[i] + self.R[i] @ (self.eye[s] - self.H[i]); d = self.R[i].T @ (np.asarray(tgt) - c); out[s] = np.array(Vector((0, -1, 0)).rotation_difference(Vector(d)).to_matrix())
        return out

    def part(self, name, vx, rot=None):
        """Posed vertices of a fitted part on the expressive base vx."""
        c = self.parts[name]; p = fit(c, vx)
        if rot:
            for s in "LR":
                m = p[:, 0] > 0 if s == "L" else p[:, 0] <= 0; o = self.eye[s]; p[m] = (p[m] - o) @ rot[s].T + o
        W = np.einsum("ij,ijk->ik", np.abs(c["B"]) / np.abs(c["B"]).sum(1, keepdims=True), self.W[c["I"]])
        if name == "eyes" or name == "teeth" or name == "tongue": W = np.zeros_like(W); W[:, self.ix["head"]] = 1
        return self.deform(p, W)


def corner_uv(vt, ft): return vt[ft.reshape(-1)]


def split_uv(v, f, vt, ft):
    """Duplicate vertices along uv seams so uv can be per vertex."""
    key = f.reshape(-1).astype(np.int64) * (len(vt) + 1) + ft.reshape(-1); u, inv = np.unique(key, return_inverse=True); return (u // (len(vt) + 1)).astype(int), vt[u % (len(vt) + 1)], inv.reshape(f.shape)


# ---------------------------------------------------------------- quick look: a small z-buffer, so posing does not need the render lock
_RC = r"""
#include <math.h>
#include <string.h>
void tri(const float*p,const float*n,const float*c,const int*f,long nf,int W,int H,float*zb,float*out){
 for(long t=0;t<nf;t++){const int*q=f+3*t;const float*a=p+3*q[0],*b=p+3*q[1],*d=p+3*q[2];if(a[2]<=0||b[2]<=0||d[2]<=0)continue;
  float ar=(b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0]);if(fabsf(ar)<1e-9)continue;
  int x0=floorf(fminf(a[0],fminf(b[0],d[0]))),x1=ceilf(fmaxf(a[0],fmaxf(b[0],d[0]))),y0=floorf(fminf(a[1],fminf(b[1],d[1]))),y1=ceilf(fmaxf(a[1],fmaxf(b[1],d[1])));
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=H)y1=H-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float u=((b[0]-x)*(d[1]-y)-(b[1]-y)*(d[0]-x))/ar,v=((d[0]-x)*(a[1]-y)-(d[1]-y)*(a[0]-x))/ar,w=1-u-v;if(u<-1e-4||v<-1e-4||w<-1e-4)continue;
   float iz=u/a[2]+v/b[2]+w/d[2];long i=(long)y*W+x;if(iz<=zb[i])continue;zb[i]=iz;
   for(int k=0;k<3;k++){out[6*i+k]=u*n[3*q[0]+k]+v*n[3*q[1]+k]+w*n[3*q[2]+k];out[6*i+3+k]=u*c[3*q[0]+k]+v*c[3*q[1]+k]+w*c[3*q[2]+k];}}}}
"""
def _rast():
    import ctypes, subprocess
    so = CACHE / f"rast_{hashlib.md5(_RC.encode()).hexdigest()[:8]}.so"
    if not so.exists(): c = so.with_suffix(".c"); c.write_text(_RC); subprocess.run(["gcc", "-O3", "-shared", "-fPIC", str(c), "-o", str(so), "-lm"], check=True)
    return ctypes.CDLL(str(so))


def tris(f):
    f = np.asarray(f); return f if f.shape[1] == 3 else np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])


def quick(path, items, pos, tgt, fov=30, w=700, h=900, sun=(-.5, -.8, .7)):
    """items: (v, faces, colour or per-vertex colours). Lambert plus sky; for checking pose, fit and silhouette only."""
    import ctypes; from PIL import Image
    L = _rast(); S = 2; W, H = w * S, h * S; pos = np.asarray(pos, float); z = unit(np.asarray(tgt, float) - pos); x = unit(np.cross(z, (0, 0, 1))); y = np.cross(x, z); fl = H / 2 / math.tan(math.radians(fov) / 2)
    zb = np.zeros(W * H, np.float32); out = np.zeros((W * H, 6), np.float32); P_ = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    for v, f, c in items:
        t = tris(f); d = v - pos; q = np.stack([d @ x, d @ y, d @ z], 1); p = np.stack([W / 2 + q[:, 0] / q[:, 2] * fl, H / 2 - q[:, 1] / q[:, 2] * fl, q[:, 2]], 1).astype(np.float32)
        n = np.zeros_like(v); fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        for k in range(3): np.add.at(n, t[:, k], fn)
        n = unit(n); n[(n * d).sum(1) > 0] *= -1; n = np.ascontiguousarray(n, np.float32); c = np.ascontiguousarray(np.broadcast_to(np.asarray(c, np.float32), (len(v), 3))); t = np.ascontiguousarray(t, np.int32)
        L.tri(P_(p), P_(n), P_(c), P_(t), ctypes.c_long(len(t)), W, H, P_(zb), P_(out))
    n = unit(out[:, :3]); s = np.clip(n @ unit(np.asarray(sun, float)), 0, 1); im = out[:, 3:] * (s[:, None] * 1.0 + (.35 + .25 * n[:, 2:3])); im[zb == 0] = (.32, .34, .38)
    im = np.clip(im, 0, 1) ** (1 / 2.2); im = im.reshape(H, W, 3).reshape(h, S, w, S, 3).mean((1, 3)); Image.fromarray((im * 255).astype(np.uint8)).save(path)


_IM = {}
def tex(path):
    """sRGB image as linear floats, row 0 at v = 0."""
    if path not in _IM:
        from PIL import Image
        a = np.asarray(Image.open(path).convert("RGB"), np.float32)[::-1] / 255; _IM[path] = a ** 2.2
    return _IM[path]


def sample(img, uv):
    h, w = img.shape[:2]; x = np.clip(uv[:, 0], 0, 1) * (w - 1); y = np.clip(uv[:, 1], 0, 1) * (h - 1); a, b = x.astype(int), y.astype(int); c, d = np.minimum(a + 1, w - 1), np.minimum(b + 1, h - 1); s, t = (x - a)[:, None], (y - b)[:, None]
    if img.ndim == 2: img = img[..., None]
    return (img[b, a] * (1 - s) + img[b, c] * s) * (1 - t) + (img[d, a] * (1 - s) + img[d, c] * s) * t


# ---------------------------------------------------------------- the head's own map: u runs from crown to chin, |v - MID| sideways
BOX = (.641, .149, .994, .818); MID = .4833  # head island in the shared uv layout
MH, MW = 4096, 2161  # one texel is about 0.17 mm


def field(shape, lo, hi, seed, beta=0.0):
    """Band-limited noise, wavelengths lo..hi texels, unit deviation."""
    r = np.random.default_rng(seed); k = np.hypot(np.fft.fftfreq(shape[0])[:, None], np.fft.rfftfreq(shape[1])[None]); z = np.fft.rfft2(r.standard_normal(shape).astype(np.float32))
    z *= np.exp(-(k * lo) ** 2 * .5) * (1 - np.exp(-(k * hi) ** 2 * .5)) * np.maximum(k, 1e-6) ** (-beta); a = np.fft.irfft2(z, shape); return (a / a.std()).astype(np.float32)


def blur(a, s):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, (s, s, 0) if a.ndim == 3 else s, mode="nearest")


def uvw(u, w, side=1): return np.stack([(np.asarray(u) - BOX[0]) / (BOX[2] - BOX[0]) * MW, (MID + side * np.asarray(w) - BOX[1]) / (BOX[3] - BOX[1]) * MH], 1)  # texel x, y (row 0 at small v)


def uv_raster(attr, faces, ft, box=BOX, w=MW, h=MH):
    """Paint per-vertex values into the uv layout; returns (h, w, 3), row 0 at small v, and coverage."""
    import ctypes; L = _rast(); vt = base()["vt"]; t = tris(faces); tt = tris(ft); q = (vt[tt.reshape(-1)] - box[:2]) / (np.array(box[2:]) - box[:2]) * (w, h)
    p = np.concatenate([q, np.ones((len(q), 1))], 1).astype(np.float32); c = np.ascontiguousarray(attr[t.reshape(-1)], np.float32); i = np.arange(len(q), dtype=np.int32); zb = np.zeros(w * h, np.float32); out = np.zeros((w * h, 6), np.float32); n = np.zeros_like(c)
    P_ = lambda a: a.ctypes.data_as(ctypes.c_void_p); L.tri(P_(p), P_(n), P_(c), P_(i), ctypes.c_long(len(t)), w, h, P_(zb), P_(out)); return out[:, 3:].reshape(h, w, 3), zb.reshape(h, w) > 0


# creases: group -> list of (points (u, w), width mm, depth mm). One side is drawn, the other is mirrored and shaken a little.
_arc = lambda *p: np.array(p, float)
CREASE = {
 "brow": [(_arc((.772, .000), (.771, .016), (.773, .032), (.778, .046)), 1.1, .75), (_arc((.782, .000), (.780, .014), (.780, .030), (.785, .048), (.791, .056)), 1.2, .95),
          (_arc((.792, .000), (.789, .012), (.788, .028), (.792, .046), (.799, .058)), 1.2, .9), (_arc((.800, .004), (.797, .016), (.796, .030), (.801, .046)), 1.0, .6), (_arc((.763, .002), (.762, .018), (.765, .034)), 1.0, .45)],
 "frown": [(_arc((.817, .0065), (.809, .0072), (.800, .0088), (.793, .0085)), 1.1, .9), (_arc((.815, .0120), (.807, .0130), (.801, .0145)), .9, .45), (_arc((.827, .000), (.8275, .005), (.829, .009)), 1.0, .5)],
 "crow": [(_arc((.8365, .0565), (.833, .064), (.828, .073), (.823, .081)), .8, .55), (_arc((.8385, .0570), (.8375, .066), (.836, .077), (.834, .087)), .9, .7), (_arc((.8405, .0565), (.842, .065), (.8445, .075), (.848, .085)), .9, .7),
          (_arc((.843, .0545), (.8475, .062), (.853, .070), (.860, .077)), .8, .5), (_arc((.834, .0600), (.829, .067), (.823, .072), (.816, .076)), .7, .4), (_arc((.846, .0560), (.852, .0615), (.859, .066)), .6, .35), (_arc((.8396, .0640), (.8400, .074), (.8405, .082)), .5, .3)],
 "under": [(_arc((.8445, .0170), (.8490, .0240), (.8515, .0340), (.8500, .0450), (.8460, .0545)), .6, .35), (_arc((.8470, .0190), (.8530, .0270), (.8555, .0360), (.8535, .0470), (.8490, .0560)), .7, .4), (_arc((.8450, .0300), (.8468, .0380), (.8458, .0470)), .45, .22),
           (_arc((.8420, .0150), (.8510, .0190), (.8590, .0280), (.8620, .0390), (.8580, .0520)), 1.3, .7)],
 "nasolabial": [(_arc((.8660, .0165), (.8730, .0205), (.8820, .0265), (.8920, .0320), (.9020, .0365), (.9110, .0385)), 1.7, 1.5)],
 "smile": [(_arc((.8790, .0390), (.8900, .0430), (.9010, .0465), (.9120, .0470), (.9200, .0450)), 1.6, 1.0), (_arc((.8850, .0520), (.8960, .0555), (.9080, .0560), (.9180, .0530)), 1.6, .6), (_arc((.8600, .0600), (.8700, .0650), (.8820, .0670)), 1.4, .35)],
 "marionette": [(_arc((.9110, .0245), (.9180, .0280), (.9260, .0295), (.9340, .0285)), 1.3, .9)],
 "lip": [(_arc((.8925, w), (.8965, w * 1.02), (.9000, w * 1.03)), .5, .28) for w in (.0010, .0042, .0072, .0101, .0133, .0165)] + [(_arc((.9150, w), (.9185, w), (.9215, w * .98)), .5, .2) for w in (.003, .0075, .012)],
 "chin": [(_arc((.9245, .000), (.9250, .007), (.9275, .0135)), 1.6, .7)],
 "bunny": [(_arc((.8420, .0030), (.8450, .0075), (.8500, .0105)), .7, .4), (_arc((.8465, .0035), (.8500, .0085), (.8550, .0110)), .7, .4), (_arc((.8380, .0000), (.8385, .0045)), .7, .35)],
 "cheek": [(_arc((.8700, .0480), (.8780, .0530), (.8880, .0560)), .7, .22), (_arc((.8740, .0560), (.8850, .0610), (.8970, .0620)), .7, .22), (_arc((.8630, .0560), (.8700, .0620), (.8780, .0660)), .6, .2), (_arc((.8900, .0620), (.9010, .0640), (.9110, .0620)), .7, .2)],
}


def _spline(P, n):
    from scipy.interpolate import make_interp_spline
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; return make_interp_spline(d, P, k=min(3, len(P) - 1))(np.linspace(0, d[-1], n))


def creases(amount, seed=0, res=1):
    """Height in mm on the head map. amount: {group: strength} or {group: (left, right)}. Folds are a sharp valley between two soft swellings."""
    r = np.random.default_rng(seed); H = np.zeros((MH // res, MW // res), np.float32); mm = 5.9 / res  # texels per mm
    for g, lines in CREASE.items():
        A = amount.get(g, 0); A = (A, A) if np.isscalar(A) else A
        for side, a in zip((1, -1), A):
            if a <= 0: r.random(9); continue
            for P, wd, dp in lines:
                j = r.normal(0, .0007, P.shape) * (1 if len(P) > 3 else .5); q = _spline(uvw(*(P + j).T, side) / res, 240); wd = wd * r.uniform(.85, 1.2); s = np.linspace(0, 1, 240)
                k = smoothstep(0, .16, s) * smoothstep(1, .62, s) if P[0, 1] > .004 else smoothstep(1, .7, s); k = k * (1 + .35 * np.interp(s, np.linspace(0, 1, 9), r.normal(0, 1, 9))).clip(.15, 1.6) * dp * a * r.uniform(.8, 1.15)
                R = wd * mm * 4.2; x0, y0 = np.floor(q.min(0) - R).astype(int).clip(0); x1, y1 = np.ceil(q.max(0) + R).astype(int); x1 = min(x1, H.shape[1]); y1 = min(y1, H.shape[0])
                if x1 <= x0 or y1 <= y0: continue
                Y, X = np.mgrid[y0:y1, x0:x1]; d, i = cKDTree(q).query(np.stack([X.ravel(), Y.ravel()], 1), distance_upper_bound=R); m = np.isfinite(d); i = np.minimum(i, 239); e = d / (wd * mm)
                h = k[i] * (-np.exp(-(e / .55) ** 2 * 1.0) + .42 * np.exp(-((e - 1.7) / 1.0) ** 2)); h[~m] = 0; H[y0:y1, x0:x1] += h.reshape(Y.shape).astype(np.float32)
    return H


_HP = None
def headpos():
    """Canonical rest position (metres, unshaped base mesh, eyes at the origin) of every texel of the head map."""
    global _HP
    if _HP is None:
        p = CACHE / "headpos.npz"
        if not p.exists():
            b = base(); vt, ft = b["vt"], b["ft"]; q = vt[ft]; m = ((q[:, :, 0] > .641) & (q[:, :, 1] > .148) & (q[:, :, 1] < .82)).all(1); e = b["v"][14598:14742].mean(0)
            a, c = uv_raster(b["v"] - e, b["f"][m], ft[m])
            from scipy.ndimage import distance_transform_edt
            i = distance_transform_edt(~c, return_distances=False, return_indices=True); np.savez_compressed(p, a=a[tuple(i)].astype(np.float16), c=c)
        z = np.load(p); _HP = z["a"].astype(np.float32), z["c"]
    return _HP


def cells(shape, spacing, seed, jitter=.9):
    """Distance to the nearest scattered point, in units of the spacing, and that point's id."""
    r = np.random.default_rng(seed); Y, X = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32); gy, gx = np.mgrid[-1:int(shape[0] / spacing) + 2, -1:int(shape[1] / spacing) + 2]
    p = (np.stack([gy.ravel(), gx.ravel()], 1) + r.uniform(-.5, .5, (gy.size, 2)) * jitter) * spacing; d, i = cKDTree(p).query(np.stack([Y.ravel(), X.ravel()], 1), workers=2); return (d / spacing).reshape(shape).astype(np.float32), i.reshape(shape)


def microrelief(seed=1):
    """Pores and the fine diamond mesh of skin, mm. Shared by everyone; strength is set per person."""
    p = CACHE / f"micro{seed}.npz"
    if p.exists(): z = np.load(p); return z["pore"].astype(np.float32), z["mesh"].astype(np.float32)
    S = (MH, MW); a, i = cells(S, 6.4, seed); k = np.random.default_rng(seed).random(i.max() + 1)[i]; pore = -np.exp(-(a / .2) ** 2) * (.3 + .7 * k ** 2)
    b, j = cells(S, 3.7, seed + 1); m = np.exp(-(b / .33) ** 2) * 1.0 + field(S, 1.2, 9, seed + 2) * .12; np.savez_compressed(p, pore=pore.astype(np.float16), mesh=(m - m.mean()).astype(np.float16)); return pore, m - m.mean()


def paint_crop(path):
    from PIL import Image
    im = Image.open(path).convert("RGB"); W, H = im.size; x0, y0, x1, y1 = BOX; c = im.resize((MW, MH), Image.LANCZOS, box=(x0 * W, (1 - y1) * H, x1 * W, (1 - y0) * H)); return (np.asarray(c, np.float32)[::-1] / 255) ** 2.2


def lum(a): return a @ np.array([.2126, .7152, .0722], np.float32)
def g3(P, c, r): return np.exp(-(((P - np.asarray(c, np.float32)) / np.asarray(r, np.float32)) ** 2).sum(-1))


def head_maps(paint, tone, crease, seed=0, contrast=1.0, red=.5, spots=.4, pore=1.0, lines=1.0, lip=None, dark_eyes=.3, stubble=None, scalp=None, extra=None):
    """Colour (linear) and static height (mm). tone: cheek colour; crease: {group: strength} present even at rest."""
    P, cov = headpos(); r = np.random.default_rng(seed); c = paint_crop(paint); S = c.shape[:2]; aP = np.stack([np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1)
    cheek = g3(aP, (.045, -.02, -.04), (.02, .04, .02)); mean = (c * cheek[..., None]).sum((0, 1)) / cheek.sum(); k = np.clip(c / mean, .02, 3)
    # painted hair stubble on the scalp is replaced by plain skin unless hair covers it
    L = lum(k); hp = blur(L, 2.0) - blur(L, 16); col = np.asarray(tone, np.float32) * k ** contrast
    if scalp is not None:
        # a bald crown: smooth forehead colour carried back over the head
        m = smoothstep(.052, .066, P[..., 2] - .25 * np.clip(P[..., 1], 0, .2) + 0) * smoothstep(.12, .09, np.abs(P[..., 0]) * 0 + 0); m = np.clip(m, 0, 1)[..., None] * scalp
        col = col * (1 - m) + m * np.asarray(tone, np.float32) * (1.0 + field(S, 30, 400, seed + 5)[..., None] * .05)
    n1, n2, n3 = field(S, 20, 260, seed + 1), field(S, 4, 40, seed + 2), field(S, 60, 900, seed + 3); bl = red * (1.1 * g3(aP, (.0, -.045, -.032), (.014, .03, .016)) + .75 * g3(aP, (.036, -.02, -.034), (.022, .04, .016)) + .8 * smoothstep(.07, .085, aP[..., 0]) + .3 * g3(aP, (0, 0, -.095), (.02, .06, .015)))
    bl = bl * (1 + .45 * n1 + .25 * n2).clip(0, 2.5); col = col * np.exp(-bl[..., None] * np.array([.03, .30, .26])); col = col * np.exp((n3 * .05 + n1 * .035 + n2 * .03)[..., None] * np.array([.8, 1.0, 1.2]))
    d = dark_eyes * (g3(aP, (.016, -.01, -.012), (.011, .03, .008)) + .8 * g3(aP, (.030, -.01, -.013), (.018, .03, .006)) + .5 * g3(aP, (.03, -.01, .012), (.02, .03, .008))); col = col * np.exp(-d[..., None] * np.array([.55, .75, .60]))
    if spots:  # sun spots and a few moles
        cd = P[..., 1] < .05; ys, xs = np.nonzero(cov & cd); q = r.integers(0, len(ys), int(170 * spots)); Y, X = np.mgrid[0:S[0], 0:S[1]]
        for i, s in zip(q, r.lognormal(1.6, .55, len(q))):
            y, x = ys[i], xs[i]; R = int(s * 3) + 2; w = np.s_[max(0, y - R):y + R, max(0, x - R):x + R]; e = np.exp(-(((Y[w] - y) / s) ** 2 + ((X[w] - x) / (s * r.uniform(.7, 1.3))) ** 2) ** 1.6) * r.uniform(.15, .55) * (1 + .3 * n2[w]); col[w] = col[w] * np.exp(-e[..., None] * np.array([.55, .85, 1.0]))
    pr, me = microrelief(); H = np.zeros(S, np.float32); face = smoothstep(.02, -.01, P[..., 1]); zone = .55 + .9 * g3(aP, (0, -.04, -.03), (.016, .03, .016)) + .55 * g3(aP, (.028, -.03, -.03), (.02, .03, .02)) + .3 * g3(aP, (0, -.02, .045), (.05, .04, .02))
    hair = smoothstep(.07, .085, P[..., 2] + .5 * np.clip(P[..., 1], 0, .1)); lipm = g3(aP, (0, -.038, -.0645), (.021, .02, .0065)); lipm = smoothstep(.35, .75, lipm)
    H += pr * .085 * pore * zone * (1 - lipm) + me * .020 * pore * (1 + .4 * field(S, 80, 500, seed + 9)).clip(.3, 2); H += np.clip(hp, -.35, .25) * .55 * lines * (1 - hair) + field(S, 5, 30, seed + 11) * .012
    H += creases(crease, seed + 20); cre = creases(crease, seed + 20) if False else None
    cav = np.clip(-(H - blur(H, 14)), 0, 1.2); col = col * np.exp(-(cav * .38)[..., None] * np.array([.7, 1.0, 1.05]))  # folds collect dust and tan unevenly
    if lip is not None: col = col * (1 - lipm[..., None] * .75) + np.asarray(lip, np.float32) * lipm[..., None] * .75 * (lum(k)[..., None] / .75) ** .5 * (1 + .1 * n2[..., None])
    if stubble is not None:  # shadow of a close beard under the skin
        b = stubble[0]; col = col * (1 - b[..., None] * stubble[1]) + b[..., None] * stubble[1] * np.array([.10, .075, .06])
    if extra: col, H = extra(P, aP, col, H, n1, n2)
    return np.clip(col, .004, .95), H, cov


def head_faces():
    b = base(); q = b["vt"][b["ft"]]; return ((q[:, :, 0] > .641) & (q[:, :, 1] > .148) & (q[:, :, 1] < .82)).all(1)


def huv(uv): return (uv - np.array(BOX[:2])) / (np.array(BOX[2:]) - BOX[:2])


def hsample(img, uv):
    """Sample a head map at shared-layout uv."""
    return sample(img, huv(uv))


# ---------------------------------------------------------------- drape: a small position-based cloth solver (ours), moving body, belts, layers
_CC = r"""
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef float F; typedef int I;
#define D(x,y) ((x)[0]*(y)[0]+(x)[1]*(y)[1]+(x)[2]*(y)[2])
static void closest(const F*p,const F*a,const F*b,const F*c,F*w){F ab[3],ac[3],ap[3],v=0,t=0;for(I k=0;k<3;k++){ab[k]=b[k]-a[k];ac[k]=c[k]-a[k];ap[k]=p[k]-a[k];}
 F d1=D(ab,ap),d2=D(ac,ap);if(d1<=0&&d2<=0)goto e;{F bp[3]={p[0]-b[0],p[1]-b[1],p[2]-b[2]};F d3=D(ab,bp),d4=D(ac,bp);if(d3>=0&&d4<=d3){v=1;goto e;}F vc=d1*d4-d3*d2;if(vc<=0&&d1>=0&&d3<=0){v=d1/(d1-d3);goto e;}
 F cp[3]={p[0]-c[0],p[1]-c[1],p[2]-c[2]};F d5=D(ab,cp),d6=D(ac,cp);if(d6>=0&&d5<=d6){t=1;goto e;}F vb=d5*d2-d1*d6;if(vb<=0&&d2>=0&&d6<=0){t=d2/(d2-d6);goto e;}F va=d3*d6-d5*d4;if(va<=0&&(d4-d3)>=0&&(d5-d6)>=0){t=(d4-d3)/((d4-d3)+(d5-d6));v=1-t;goto e;}F q=1/(va+vb+vc);v=vb*q;t=vc*q;}
 e:w[0]=1-v-t;w[1]=v;w[2]=t;}
static inline unsigned hs(I x,I y,I z,I m){return ((unsigned)(x*73856093)^(unsigned)(y*19349663)^(unsigned)(z*83492791))%(unsigned)m;}
typedef struct{F h;I m,n,cap;I*head,*next,*id;}Hash;
static void hnew(Hash*H,F h,I m,I cap){H->h=h;H->m=m;H->cap=cap;H->n=0;H->head=malloc(4*(size_t)m);memset(H->head,255,4*(size_t)m);H->next=malloc(4*(size_t)cap);H->id=malloc(4*(size_t)cap);}
static void hadd(Hash*H,I x,I y,I z,I i){if(H->n==H->cap){H->cap*=2;H->next=realloc(H->next,4*(size_t)H->cap);H->id=realloc(H->id,4*(size_t)H->cap);}unsigned c=hs(x,y,z,H->m);H->id[H->n]=i;H->next[H->n]=H->head[c];H->head[c]=H->n++;}
static void hfree(Hash*H){free(H->head);free(H->next);free(H->id);}
int drape(I n,F*x,F*v,const F*w,I nc,const I*e,const F*rest,const F*comp,I nct,const I*ct,I ncv,const F*ca,const F*cb,const F*cna,const F*cnb,const F*gap,const F*band,F mu,I steps,I every,I ev2,F dt,F damp,F grav,F sthick,const F*uv,const F*pa,const F*pb,F depth,F smu){
 F*p=malloc(12*(size_t)n);I*hit=malloc(4*(size_t)n);F*bw=malloc(12*(size_t)n);I np=0,cap=n*6;I*pr=malloc(8*(size_t)cap);F id=1/(dt*dt),kd=expf(-damp*dt);
 F*cm=malloc(12*(size_t)ncv);for(I i=0;i<3*ncv;i++)cm[i]=.5f*(ca[i]+cb[i]);
 Hash T;F av=0;for(I i=0;i<nct;i++){const F*a=cm+3*ct[3*i],*b=cm+3*ct[3*i+1];F d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};av+=sqrtf(D(d,d));}av/=nct;hnew(&T,fmaxf(av*1.3f,depth*.7f),nct*2+7,nct*14);
 for(I i=0;i<nct;i++){I lo[3],hi[3];for(I k=0;k<3;k++){F l=1e9,h=-1e9;for(I j=0;j<3;j++){F q=cm[3*ct[3*i+j]+k];l=fminf(l,q);h=fmaxf(h,q);}lo[k]=floorf((l-depth)/T.h);hi[k]=floorf((h+depth)/T.h);}for(I a=lo[0];a<=hi[0];a++)for(I b=lo[1];b<=hi[1];b++)for(I c=lo[2];c<=hi[2];c++)hadd(&T,a,b,c,i);}
 for(I s=0;s<steps;s++){F t=(s+1.f)/steps;
  if(s%every==0){for(I i=0;i<n;i++){hit[i]=-1;if(w[i]<=0)continue;F*P=x+3*i,best=depth*depth;for(I h=T.head[hs(floorf(P[0]/T.h),floorf(P[1]/T.h),floorf(P[2]/T.h),T.m)];h>=0;h=T.next[h]){const I*q=ct+3*T.id[h];const F*a=cm+3*q[0],*b=cm+3*q[1],*c=cm+3*q[2];F ww[3];closest(P,a,b,c,ww);F d=0;for(I k=0;k<3;k++){F r=P[k]-ww[0]*a[k]-ww[1]*b[k]-ww[2]*c[k];d+=r*r;}if(d<best){best=d;hit[i]=T.id[h];memcpy(bw+3*i,ww,12);}}}}
  if(s%ev2==0){if(sthick>0){np=0;Hash Q;F h=sthick*1.5f;hnew(&Q,h,n*2+7,n);for(I i=0;i<n;i++)hadd(&Q,floorf(x[3*i]/h),floorf(x[3*i+1]/h),floorf(x[3*i+2]/h),i);
    for(I i=0;i<n;i++){I a=floorf(x[3*i]/h),b=floorf(x[3*i+1]/h),c=floorf(x[3*i+2]/h);for(I o=0;o<27;o++){I A=a+o%3-1,B=b+o/3%3-1,C=c+o/9-1;for(I k=Q.head[hs(A,B,C,Q.m)];k>=0;k=Q.next[k]){I j=Q.id[k];if(j<=i)continue;if((I)floorf(x[3*j]/h)!=A||(I)floorf(x[3*j+1]/h)!=B||(I)floorf(x[3*j+2]/h)!=C)continue;F d[3]={x[3*i]-x[3*j],x[3*i+1]-x[3*j+1],x[3*i+2]-x[3*j+2]};if(D(d,d)>h*h)continue;
      F u[3]={uv[3*i]-uv[3*j],uv[3*i+1]-uv[3*j+1],uv[3*i+2]-uv[3*j+2]};if(D(u,u)<sthick*sthick*2.2f)continue;if(np==cap){cap*=2;pr=realloc(pr,8*(size_t)cap);}pr[2*np]=i;pr[2*np+1]=j;np++;}}}hfree(&Q);}}
  for(I i=0;i<n;i++){F*V=v+3*i,*X=x+3*i;memcpy(p+3*i,X,12);if(w[i]>0){V[2]-=grav*dt;for(I k=0;k<3;k++){V[k]*=kd;X[k]+=V[k]*dt;}}else for(I k=0;k<3;k++)X[k]=pa[3*i+k]+(pb[3*i+k]-pa[3*i+k])*t;}
  for(I c=0;c<nc;c++){I i=e[2*c],j=e[2*c+1];F ws=w[i]+w[j];if(ws<=0)continue;F*a=x+3*i,*b=x+3*j,d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};F l=sqrtf(D(d,d))+1e-9f,C=l-rest[c],k=comp[c];if(k<0){if(C<0)continue;k=-k;}F q=-C/(ws+k*id)/l;for(I m=0;m<3;m++){a[m]+=w[i]*q*d[m];b[m]-=w[j]*q*d[m];}}
  for(I c=0;c<np;c++){I i=pr[2*c],j=pr[2*c+1];F*a=x+3*i,*b=x+3*j,d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};F l=D(d,d);if(l>=sthick*sthick||w[i]+w[j]<=0)continue;l=sqrtf(l)+1e-9f;F ws=w[i]+w[j],q=(sthick-l)/l/ws*.8f;for(I m=0;m<3;m++){a[m]+=w[i]*q*d[m];b[m]-=w[j]*q*d[m];}
   F r[3];for(I m=0;m<3;m++)r[m]=(a[m]-p[3*i+m])-(b[m]-p[3*j+m]);F dn=D(r,d)/D(d,d);for(I m=0;m<3;m++){F u=(r[m]-dn*d[m])*smu/ws;a[m]-=w[i]*u;b[m]+=w[j]*u;}}
  for(I i=0;i<n;i++){if(w[i]<=0)continue;F*X=x+3*i,*P=p+3*i;if(hit[i]>=0){const I*q=ct+3*hit[i];const F*b=bw+3*i;F o[3],N[3],m[3];for(I k=0;k<3;k++){F A=0,B=0,NA=0;for(I j=0;j<3;j++){A+=b[j]*ca[3*q[j]+k];B+=b[j]*cb[3*q[j]+k];NA+=b[j]*(cna[3*q[j]+k]*(1-t)+cnb[3*q[j]+k]*t);}o[k]=A+(B-A)*t;m[k]=(B-A)/steps;N[k]=NA;}F l=1/(sqrtf(D(N,N))+1e-9f);for(I k=0;k<3;k++)N[k]*=l;
     F r[3]={X[0]-o[0],X[1]-o[1],X[2]-o[2]};F d=D(r,N)-gap[i];F push=0;if(d<0&&d>-depth){push=fminf(-d,.004f);for(I k=0;k<3;k++)X[k]+=push*N[k];}else if(band[i]>=0&&d>band[i]){F g=fminf((d-band[i])*.25f,.002f);for(I k=0;k<3;k++)X[k]-=g*N[k];push=g;}
     if(push>0){F u[3];for(I k=0;k<3;k++)u[k]=X[k]-P[k]-m[k];F dn=D(u,N),q2=0;for(I k=0;k<3;k++){u[k]-=dn*N[k];q2+=u[k]*u[k];}q2=sqrtf(q2)+1e-9f;F f=fminf(1,mu*push/q2);if(band[i]>=0)f=fmaxf(f,.5f);for(I k=0;k<3;k++)X[k]-=f*u[k];}}
   if(X[2]<.004f){X[2]=.004f;for(I k=0;k<2;k++)X[k]=P[k]+(X[k]-P[k])*.4f;}
   for(I k=0;k<3;k++){F q=(X[k]-P[k])/dt;v[3*i+k]=q<-6?-6:q>6?6:q;}}
 }
 free(p);free(hit);free(bw);free(pr);free(cm);hfree(&T);return np;}
"""


def _cc():
    import ctypes, subprocess
    so = CACHE / f"drape_{hashlib.md5(_CC.encode()).hexdigest()[:8]}.so"
    if not so.exists(): c = so.with_suffix(".c"); c.write_text(_CC); subprocess.run(["gcc", "-O3", "-ffast-math", "-march=native", "-shared", "-fPIC", str(c), "-o", str(so), "-lm"], check=True)
    return ctypes.CDLL(str(so))


def links(f, flat, stretch=1e-8, shear=2e-6, bend=6e-5):
    """Constraints of a quad cloth: threads, a softer bias, and a weak wish to lie flat (rest = straight through the middle point)."""
    n = len(flat); e = np.concatenate([f[:, [i, (i + 1) % 4]] for i in range(4)]); e = np.unique(np.sort(e, 1), axis=0); L = lambda a, b: np.linalg.norm(flat[a] - flat[b], axis=1)
    di = np.concatenate([f[:, [0, 2]], f[:, [1, 3]]]); E = {}
    for q in f:
        for i in range(4): E.setdefault((min(q[i], q[(i + 1) % 4]), max(q[i], q[(i + 1) % 4])), []).append((q[i], q[(i + 1) % 4], q[i - 1], q[(i + 2) % 4]))
    be, br = [], []
    for (a, b), s in E.items():
        if len(s) == 2:
            (p0, p1, p2, p3), (q0, q1, q2, q3) = s; A = {p0: p2, p1: p3}; B = {q0: q2, q1: q3}
            for m in (a, b): be.append((A[m], B[m])); br.append((A[m], m, B[m]))
    be = np.array(be); br = np.array(br); rb = L(br[:, 0], br[:, 1]) + L(br[:, 1], br[:, 2])
    I = np.concatenate([e, di, be]); R = np.concatenate([L(*e.T), L(*di.T), rb]); C = np.concatenate([np.full(len(e), stretch), np.full(len(di), shear), np.full(len(be), bend)]); return I, R, C


class Drape:
    """Several cloths at once, worn by a person who moves. Add cloths, then run through body states and take copies on the way."""
    def __init__(self, person, gap=.0035, mu=.5, hair=None, skip=None):
        self.p = person; b = base(); q = b["vt"][b["ft"]]; hand = (q[:, :, 1] < .2).all(1) & (q[:, :, 0] > .355).all(1) & (q[:, :, 0] < .765).all(1); inner = ((q[:, :, 0] > .755) & (q[:, :, 1] < .137)).all(1) | ((q[:, :, 0] < .152) & (q[:, :, 1] > .54) & (q[:, :, 1] < .64)).all(1)
        self.cf = tris(b["f"][~inner]).astype(np.int32); self.X, self.P, self.U, self.I, self.R, self.C, self.W, self.G, self.B, self.F = [], [], [], [], [], [], [], [], [], []; self.n = 0; self.gap, self.mu, self.hair = gap, mu, hair; self.span = {}

    def add(self, name, start, flat, f, mass=1.0, gap=None, band=None, extra=None, **kw):
        """extra: (pairs, rest, compliance) of further ties inside this cloth."""
        i, r, c = links(f, flat, **kw)
        if extra is not None: i = np.concatenate([i, extra[0]]); r = np.r_[r, extra[1]]; c = np.r_[c, extra[2]]
        n = len(start); self.X.append(start); self.U.append(flat + [0, 0, 50.0 * len(self.X)]); self.I.append(i + self.n); self.R.append(r); self.C.append(c / 1.0); self.W.append(np.full(n, 1 / mass)); self.G.append(np.full(n, self.gap if gap is None else gap)); self.B.append(np.full(n, -1.0) if band is None else band)
        self.F.append(f + self.n); self.span[name] = (self.n, self.n + n); self.n += n

    def ready(self, seed=0):
        c = lambda a, t: np.ascontiguousarray(np.concatenate(a), t); self.x, self.u, self.i, self.r, self.c, self.w, self.g, self.b = c(self.X, np.float32), c(self.U, np.float32), c(self.I, np.int32), c(self.R, np.float32), c(self.C, np.float32), c(self.W, np.float32), c(self.G, np.float32), c(self.B, np.float32)
        o = np.random.default_rng(seed).permutation(len(self.i)); self.i, self.r, self.c = np.ascontiguousarray(self.i[o]), np.ascontiguousarray(self.r[o]), np.ascontiguousarray(self.c[o]); self.v = np.zeros_like(self.x); self.k = _cc(); self.t = 0.0; self.pin = {}; return self

    def body(self):
        v = self.p.deform(self.p.v0)[:NBODY]
        if self.hair is not None: v = v + F.vnormals(v, self.p.f) * self.hair[:, None]
        return v.astype(np.float32)

    def step(self, a, b, frames=1, sub=11, damp=1.2, sthick=.0062, grav=9.81, smu=.12, depth=.03):
        import ctypes; P_ = lambda q: q.ctypes.data_as(ctypes.c_void_p); fl = ctypes.c_float; na, nb = (np.ascontiguousarray(F.vnormals(q, self.p.f), np.float32) for q in (a, b)); dt = 1 / 60 / sub
        self.belt(b); pa = self.x.copy(); pb = pa.copy()
        for i, fn in self.pin.items(): pb[i] = fn()
        self.k.drape(self.n, P_(self.x), P_(self.v), P_(self.w), len(self.i), P_(self.i), P_(self.r), P_(self.c), len(self.cf), P_(self.cf), len(a), P_(a), P_(b), P_(na), P_(nb), P_(self.g), P_(self.b), fl(self.mu), sub, 6, 5, fl(dt), fl(damp), fl(grav), fl(sthick), P_(self.u), P_(pa), P_(pb), fl(depth), fl(smu)); self.t += 1 / 60

    def belt(self, body):
        """Cloth under a tied belt is drawn in from wherever it hangs; the solver holds it once it is near the skin."""
        i = np.nonzero(self.b >= 0)[0]
        if len(i):
            t = self.p.W[:NBODY, [self.p.ix[n] for n in ("spine01", "spine02", "spine03", "spine04", "spine05", "root")]].sum(1) > .7; q = body[t]; z = self.x[i, 2]; lo = np.linspace(z.min() - .02, z.max() + .02, 9); c = np.array([(q[np.abs(q[:, 2] - h) < .03][:, :2].max(0) + q[np.abs(q[:, 2] - h) < .03][:, :2].min(0)) / 2 if (np.abs(q[:, 2] - h) < .03).any() else (0, 0) for h in lo])
            d = np.stack([np.interp(z, lo, c[:, k]) for k in (0, 1)], 1) - self.x[i, :2]; self.v[i, :2] += unit(d) * .10

    def go(self, s0, s1, seconds, **kw):
        """Move the body from one state to another while the cloth follows."""
        n = max(1, int(round(seconds * 60))); self.p.set_state(s0); a = self.body(); hold = s1 is s0
        for k in range(1, n + 1):
            if not hold: self.p.set_state(blend(s0, s1, float(smoothstep(0, 1, k / n)))); b = self.body()
            else: b = a
            self.step(a, b, **kw); a = b
        assert np.isfinite(self.x).all(), "cloth blew up"

    def get(self, name): a, b = self.span[name]; return self.x[a:b].astype(float)


def _state(self):
    n = len(self.order); L = np.array([self.R[i] if self.par[i] < 0 else self.R[self.par[i]].T @ self.R[i] for i in range(n)]); return L, self.h[0].copy()


def _set_state(self, s):
    L, r = s
    for i in range(len(self.order)):
        p = self.par[i]
        if p < 0: self.R[i] = L[i]; self.h[i] = r
        else: self.R[i] = self.R[p] @ L[i]; self.h[i] = self.h[p] + self.R[p] @ (self.H[i] - self.H[p])


Person.state, Person.set_state = _state, _set_state


def blend(a, b, t):
    from scipy.spatial.transform import Rotation as Ro
    A, B = Ro.from_matrix(a[0]), Ro.from_matrix(b[0]); return (A * Ro.from_rotvec((A.inv() * B).as_rotvec() * t)).as_matrix(), a[1] * (1 - t) + b[1] * t


def arms_out(p, drop=6):
    """Arms held level, ready to be dressed."""
    p.pose({})
    for s, x in (("L", 1), ("R", -1)):
        h = p.joint(f"upperarm01.{s}"); d = np.array([x, .06, -math.tan(math.radians(drop))]); p.aim(f"upperarm01.{s}", f"lowerarm01.{s}", h + d); h = p.joint(f"lowerarm01.{s}"); p.aim(f"lowerarm01.{s}", f"wrist.{s}", h + d)
        p.orient(f"wrist.{s}", d, (0, 0, -1))
    return p.state()
