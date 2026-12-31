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
    """Weighted list of macro targets. sex 0 female 1 male, age 0 a baby, 0.1875 a child of about ten, 0.4 to 0.5 young adult .. 1 very old, the rest 0..1; race = caucasian, asian, african part shapes."""
    half = lambda x, a, b, c: [(a, 1 - x * 2), (b, x * 2)] if x < 0.5 else [(b, 2 - x * 2), (c, x * 2 - 1)]
    S = [("female", 1 - sex), ("male", sex)]; A = [("young", 2 - age * 2), ("old", age * 2 - 1)] if age >= .4 else [("child", (.5 - age) / .3125), ("young", 1 - (.5 - age) / .3125)] if age >= .1875 else [("baby", 1 - age / .1875), ("child", age / .1875)]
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

    def lift(self, tgt):
        """Angle (radians) by which the eyes would have to look up from the posed head to meet a world target."""
        i = self.ix["head"]; c = self.h[i] + self.R[i] @ ((self.eye["L"] + self.eye["R"]) / 2 - self.H[i]); return math.asin(np.clip(unit(self.R[i].T @ (np.asarray(tgt) - c))[2], -1, 1))

    def gaze(self, tgt, spread=0.0):
        """World rotations that point each eye at a world target from its posed place."""
        i = self.ix["head"]; out = {}
        for s in "LR":
            c = self.h[i] + self.R[i] @ (self.eye[s] - self.H[i]); d = unit(self.R[i].T @ (np.asarray(tgt) - c)); up = np.clip(math.asin(np.clip(d[2], -1, 1)), -.25, .20); yaw = np.clip(math.atan2(d[0], -d[1]), -.50, .50); d = np.array([math.sin(yaw) * math.cos(up), -math.cos(yaw) * math.cos(up), math.sin(up)])  # an eye turns only so far; past that the head must do it
            out[s] = np.array(Vector((0, -1, 0)).rotation_difference(Vector(d)).to_matrix())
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


def uvw(u, w, side=1): return np.stack([(np.asarray(u) - BOX[0]) / (BOX[2] - BOX[0]) * MW, (MID + side * np.asarray(w) - BOX[1]) / (BOX[3] - BOX[1]) * MH], -1)  # texel x, y (row 0 at small v)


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
int drape(I n,F*x,F*v,const F*w,I nc,const I*e,const F*rest,const F*comp,I nct,const I*ct,I ncv,const F*ca,const F*cb,const F*cna,const F*cnb,const F*gap,const F*band,F mu,I steps,I every,I ev2,F dt,F damp,F grav,F sthick,F lay,const F*uv,const F*pa,const F*pb,F depth,F smu,const I*tf,const I*vf){
 F*p=malloc(12*(size_t)n);I*hit=malloc(4*(size_t)n);F*bw=malloc(12*(size_t)n);I np=0,cap=n*6;I*pr=malloc(8*(size_t)cap);F id=1/(dt*dt),kd=expf(-damp*dt);
 F*cm=malloc(12*(size_t)ncv);for(I i=0;i<3*ncv;i++)cm[i]=.5f*(ca[i]+cb[i]);
 Hash T;F av=0;for(I i=0;i<nct;i++){const F*a=cm+3*ct[3*i],*b=cm+3*ct[3*i+1];F d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};av+=sqrtf(D(d,d));}av/=nct;hnew(&T,fmaxf(av*1.3f,depth*.7f),nct*2+7,nct*14);
 for(I i=0;i<nct;i++){I lo[3],hi[3];for(I k=0;k<3;k++){F l=1e9,h=-1e9;for(I j=0;j<3;j++){F q=cm[3*ct[3*i+j]+k];l=fminf(l,q);h=fmaxf(h,q);}lo[k]=floorf((l-depth)/T.h);hi[k]=floorf((h+depth)/T.h);}for(I a=lo[0];a<=hi[0];a++)for(I b=lo[1];b<=hi[1];b++)for(I c=lo[2];c<=hi[2];c++)hadd(&T,a,b,c,i);}
 for(I s=0;s<steps;s++){F t=(s+1.f)/steps;
  if(s%every==0){for(I i=0;i<n;i++){hit[i]=-1;if(w[i]<=0)continue;F*P=x+3*i,best=depth*depth;for(I h=T.head[hs(floorf(P[0]/T.h),floorf(P[1]/T.h),floorf(P[2]/T.h),T.m)];h>=0;h=T.next[h]){if(tf[T.id[h]]&vf[i])continue;const I*q=ct+3*T.id[h];const F*a=cm+3*q[0],*b=cm+3*q[1],*c=cm+3*q[2];F ww[3];closest(P,a,b,c,ww);F d=0;for(I k=0;k<3;k++){F r=P[k]-ww[0]*a[k]-ww[1]*b[k]-ww[2]*c[k];d+=r*r;}if(d<best){best=d;hit[i]=T.id[h];memcpy(bw+3*i,ww,12);}}}}
  if(s%ev2==0){if(sthick>0){np=0;Hash Q;F h=fmaxf(sthick*1.5f,lay*1.25f);hnew(&Q,h,n*2+7,n);for(I i=0;i<n;i++)hadd(&Q,floorf(x[3*i]/h),floorf(x[3*i+1]/h),floorf(x[3*i+2]/h),i);
    for(I i=0;i<n;i++){I a=floorf(x[3*i]/h),b=floorf(x[3*i+1]/h),c=floorf(x[3*i+2]/h);for(I o=0;o<27;o++){I A=a+o%3-1,B=b+o/3%3-1,C=c+o/9-1;for(I k=Q.head[hs(A,B,C,Q.m)];k>=0;k=Q.next[k]){I j=Q.id[k];if(j<=i)continue;if((I)floorf(x[3*j]/h)!=A||(I)floorf(x[3*j+1]/h)!=B||(I)floorf(x[3*j+2]/h)!=C)continue;F d[3]={x[3*i]-x[3*j],x[3*i+1]-x[3*j+1],x[3*i+2]-x[3*j+2]};if(D(d,d)>h*h)continue;F du=uv[3*i+2]-uv[3*j+2];if(du*du<400&&D(d,d)>sthick*sthick*2.3f)continue;
      F u[3]={uv[3*i]-uv[3*j],uv[3*i+1]-uv[3*j+1],uv[3*i+2]-uv[3*j+2]};if(D(u,u)<sthick*sthick*2.2f)continue;if(np==cap){cap*=2;pr=realloc(pr,8*(size_t)cap);}pr[2*np]=i;pr[2*np+1]=j;np++;}}}hfree(&Q);}}
  for(I i=0;i<n;i++){F*V=v+3*i,*X=x+3*i;memcpy(p+3*i,X,12);if(w[i]>0){V[2]-=grav*dt;for(I k=0;k<3;k++){V[k]*=kd;X[k]+=V[k]*dt;}}else for(I k=0;k<3;k++)X[k]=pa[3*i+k]+(pb[3*i+k]-pa[3*i+k])*t;}
  for(I c=0;c<nc;c++){I i=e[2*c],j=e[2*c+1];F ws=w[i]+w[j];if(ws<=0)continue;F*a=x+3*i,*b=x+3*j,d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};F l=sqrtf(D(d,d))+1e-9f,C=l-rest[c],k=comp[c];if(k<0){if(C<0)continue;k=-k;}F q=-C/(ws+k*id)/l;for(I m=0;m<3;m++){a[m]+=w[i]*q*d[m];b[m]-=w[j]*q*d[m];}}
  for(I c=0;c<np;c++){I i=pr[2*c],j=pr[2*c+1];F*a=x+3*i,*b=x+3*j,d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};F l=D(d,d),du=uv[3*i+2]-uv[3*j+2],T_=du*du>400?lay:sthick;if(l>=T_*T_||w[i]+w[j]<=0)continue;l=sqrtf(l)+1e-9f;F ws=w[i]+w[j],q=(T_-l)/l/ws*.8f;for(I m=0;m<3;m++){a[m]+=w[i]*q*d[m];b[m]-=w[j]*q*d[m];}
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
    """The solver, compiled on first use. Never with -ffast-math: with Apple's compiler every robe then slid 7 cm to one side (four runs of four)."""
    import ctypes, subprocess
    how = ["-O3", "-march=native", "-ffp-contract=off", "-fwrapv"]; so = CACHE / f"drape_{hashlib.md5((_CC + ' '.join(how)).encode()).hexdigest()[:8]}.so"
    if not so.exists(): c = so.with_suffix(".c"); c.write_text(_CC); subprocess.run(["gcc", *how, "-shared", "-fPIC", str(c), "-o", str(so), "-lm"], check=True)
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
    tight = None
    def __init__(self, person, gap=.0035, mu=.5, hair=None, skip=None):
        self.p = person; b = base(); q = b["vt"][b["ft"]]; hand = (q[:, :, 1] < .2).all(1) & (q[:, :, 0] > .355).all(1) & (q[:, :, 0] < .765).all(1); inner = ((q[:, :, 0] > .755) & (q[:, :, 1] < .137)).all(1) | ((q[:, :, 0] < .152) & (q[:, :, 1] > .54) & (q[:, :, 1] < .64)).all(1)
        self.cf = tris(b["f"][~inner]).astype(np.int32); self.X, self.P, self.U, self.I, self.R, self.C, self.W, self.G, self.B, self.F = [], [], [], [], [], [], [], [], [], []; self.n = 0; self.gap, self.mu, self.hair = gap, mu, hair; self.span = {}; self.V_ = []
        ix = [person.ix[f"{n}.{s}"] for n in ("lowerarm01", "lowerarm02", "wrist") for s in "LR"] + [i for n, i in person.ix.items() if n.startswith(("finger", "metacarpal"))]; self.tf = np.ascontiguousarray((person.W[:NBODY][:, ix].sum(1) > .5)[self.cf].any(1), np.int32)

    def add(self, name, start, flat, f, mass=1.0, gap=None, band=None, extra=None, noarms=False, **kw):
        """extra: (pairs, rest, compliance) of further ties inside this cloth."""
        i, r, c = links(f, flat, **kw)
        if extra is not None: i = np.concatenate([i, extra[0]]); r = np.r_[r, extra[1]]; c = np.r_[c, extra[2]]
        n = len(start); self.X.append(start); self.U.append(flat + [0, 0, 50.0 * len(self.X)]); self.I.append(i + self.n); self.R.append(r); self.C.append(c / 1.0); self.W.append(np.full(n, 1 / mass)); self.G.append(np.full(n, self.gap if gap is None else gap)); self.B.append(np.full(n, -1.0) if band is None else band)
        self.F.append(f + self.n); self.span[name] = (self.n, self.n + n); self.n += n; self.V_.append(np.full(n, int(noarms)))

    def ready(self, seed=0):
        c = lambda a, t: np.ascontiguousarray(np.concatenate(a), t); self.x, self.u, self.i, self.r, self.c, self.w, self.g, self.b, self.vf = c(self.X, np.float32), c(self.U, np.float32), c(self.I, np.int32), c(self.R, np.float32), c(self.C, np.float32), c(self.W, np.float32), c(self.G, np.float32), c(self.B, np.float32), c(self.V_, np.int32)
        o = np.random.default_rng(seed).permutation(len(self.i)); self.i, self.r, self.c = np.ascontiguousarray(self.i[o]), np.ascontiguousarray(self.r[o]), np.ascontiguousarray(self.c[o]); self.v = np.zeros_like(self.x); self.k = _cc(); self.t = 0.0; self.pin = {}; return self

    over = None
    def wear_over(self, f, path):
        """Lay these cloths over a garment that was simulated before: its faces (normals outward) and its points at every tick."""
        self.over = (f, path, [0]); t = tris(f).astype(np.int32) + NBODY; self.cf = np.ascontiguousarray(np.concatenate([self.cf, t]), np.int32); self.tf = np.ascontiguousarray(np.r_[self.tf, np.zeros(len(t), np.int32)], np.int32)

    def body(self):
        v = self.p.deform(self.p.v0)[:NBODY]
        if self.hair is not None: v = v + F.vnormals(v, self.p.f) * self.hair[:, None]
        return v.astype(np.float32)

    def step(self, a, b, frames=1, sub=11, damp=1.2, sthick=.0062, lay=.0098, grav=9.81, smu=.12, depth=.03):
        import ctypes; P_ = lambda q: q.ctypes.data_as(ctypes.c_void_p); fl = ctypes.c_float; na, nb = (np.ascontiguousarray(F.vnormals(q, self.p.f), np.float32) for q in (a, b)); dt = 1 / 60 / sub
        self.belt(b)
        if self.over:
            f, path, k = self.over; q0, q1 = (path[min(j, len(path) - 1)].astype(np.float32) for j in (k[0], k[0] + 1)); k[0] += 1; a, b = np.ascontiguousarray(np.concatenate([a, q0])), np.ascontiguousarray(np.concatenate([b, q1])); na, nb = (np.ascontiguousarray(np.concatenate([n, F.vnormals(q, f).astype(np.float32)])) for n, q in ((na, q0), (nb, q1)))
        pa = self.x.copy(); pb = pa.copy()
        for i, fn in self.pin.items(): pb[i] = fn()
        self.k.drape(self.n, P_(self.x), P_(self.v), P_(self.w), len(self.i), P_(self.i), P_(self.r), P_(self.c), len(self.cf), P_(self.cf), len(a), P_(a), P_(b), P_(na), P_(nb), P_(self.g), P_(self.b), fl(self.mu), sub, 6, 5, fl(dt), fl(damp), fl(grav), fl(sthick), fl(lay), P_(self.u), P_(pa), P_(pb), fl(depth), fl(smu), P_(self.tf), P_(self.vf)); self.t += 1 / 60

    def belt(self, body):
        """Cloth under a tied belt is drawn in from wherever it hangs; the solver holds it once it is near the skin."""
        i = np.nonzero(self.b >= 0)[0]
        if len(i):
            t = self.p.W[:NBODY, [self.p.ix[n] for n in ("spine01", "spine02", "spine03", "spine04", "spine05", "root")]].sum(1) > .7; q = body[t]; z = self.x[i, 2]; lo = np.linspace(z.min() - .02, z.max() + .02, 9); c = np.array([(q[np.abs(q[:, 2] - h) < .03][:, :2].max(0) + q[np.abs(q[:, 2] - h) < .03][:, :2].min(0)) / 2 if (np.abs(q[:, 2] - h) < .03).any() else (0, 0) for h in lo])
            d = np.stack([np.interp(z, lo, c[:, k]) for k in (0, 1)], 1) - self.x[i, :2]; near = np.linalg.norm(d, axis=1) - np.interp(z, lo, [np.linalg.norm(np.ptp(q[np.abs(q[:, 2] - h) < .03][:, :2], axis=0)) / 2.6 if (np.abs(q[:, 2] - h) < .03).any() else .1 for h in lo]); self.v[i, :2] += unit(d) * np.clip(near * 6, .16, .5)[:, None]

    def tie(self, name, mask, state, girth, lift=.03, seconds=.7, width=.008):
        """Tie a belt: the masked rows are gathered to `girth` metres, drawn against the body and pulled up a little so the cloth blouses over it."""
        a, b = self.span[name]; m = np.zeros(self.n, bool); m[a:b] = mask; e = m[self.i[:, 0]] & m[self.i[:, 1]] & (np.abs(self.u[self.i[:, 0], 2] - self.u[self.i[:, 1], 2]) < .004); r0 = self.r[e].copy(); full = 2 * np.ptp(self.u[a:b][mask][:, 0]); k = min(1, girth / full); self.b[m] = width; n = max(1, int(seconds * 60))
        for j in range(n):
            t = min(1, 1.4 * (j + 1) / n) if seconds > .02 else 1; self.r[e] = r0 * (1 + (k - 1) * t)
            if lift: self.v[m, 2] += (lift / seconds - self.v[m, 2]) * .5
            self.go(state, state, 1 / 60, damp=2.0)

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


# ---------------------------------------------------------------- eyes, teeth, lids
U = 1 / core.CUBIT  # metres to scene units


def eye_mesh(c, k, R, rng, iris=(.10, .045, .018), age=.5, red=.3):
    """One eyeball (inner, opaque, coloured per vertex) and its wet outer shell with the cornea's bulge. c centre, k gaze, R radius of the socket ball."""
    k = unit(np.asarray(k, float)); x = unit(np.cross(k, (0, 0, 1))); y = np.cross(x, k); ri = .405; nb = 220
    a = np.r_[np.linspace(0, ri * 1.12, 40), np.linspace(ri * 1.15, 1.5, 44), np.linspace(1.6, np.pi, 8)]; b = np.linspace(0, 2 * np.pi, nb, endpoint=False); A, B = np.meshgrid(a, b, indexing="ij"); u = A / ri
    r = np.where(A < ri, R * .985 * np.cos(ri) / np.maximum(np.cos(A), .5) - R * .035 * smoothstep(1.0, .9, u), R * .985)  # flat iris, set back behind the limbus
    dirs = np.cos(A)[..., None] * k + np.sin(A)[..., None] * (np.cos(B)[..., None] * x + np.sin(B)[..., None] * y); V1 = c + dirs * r[..., None]
    fib = np.interp(B.ravel(), np.linspace(0, 2 * np.pi, 360), (lambda q: (q - q.min()) / np.ptp(q))(np.convolve(np.tile(rng.random(360), 3), [.25, .5, .25], "same")[360:720])).reshape(B.shape); f2 = np.interp(((B + .1 * np.sin(u * 9)) % (2 * np.pi)).ravel(), np.linspace(0, 2 * np.pi, 150), rng.random(150)).reshape(B.shape)
    ir = np.asarray(iris) * (.55 + .8 * fib * smoothstep(.25, .8, u) + .45 * f2)[..., None] * (1 + 1.1 * np.exp(-((u - .52 - .06 * f2) / .10) ** 2))[..., None]; ir *= (1 - .78 * smoothstep(.80, 1.0, u))[..., None]
    ir[...] *= smoothstep(.33, .37, u + .012 * f2)[..., None]
    side = np.abs(dirs @ x); n = np.zeros(A.shape)
    for q in range(26):  # small veins run in from the corners
        b0 = rng.choice([0, np.pi]) + rng.normal(0, .5); w = b0 + np.cumsum(rng.normal(0, .045, len(a)))[:, None]; dd = np.abs((B - w + np.pi) % (2 * np.pi) - np.pi) * np.sin(A) * R; n += np.exp(-(dd / rng.uniform(.00006, .00014)) ** 2) * smoothstep(rng.uniform(.55, .95), 1.4, A) * rng.uniform(.3, 1)
    sc = np.array([.66, .60, .53]) * (1 - np.array([.04, .10, .22]) * age); sc = sc * np.exp(-(red * (.9 * n.clip(0, 1.4) + .5 * smoothstep(.75, 1.4, A) * (.5 + side)))[..., None] * np.array([.12, .95, .85])); t = smoothstep(.93, 1.10, u + .02 * f2)[..., None]
    arc = (np.exp(-((u - 1.0) / .07) ** 2) * age * .5)[..., None]; col = ir * (1 - t) + sc * t; col = col * (1 - arc) + np.array([.42, .42, .42]) * arc * .9 + col * arc * .1
    m = len(a); q = F.grid_faces(m, nb) if hasattr(F, "grid_faces") else None; f = (np.arange((m - 1) * nb).reshape(m - 1, nb)); f = np.stack([f, f + nb, np.roll(f, -1, 1) + nb, np.roll(f, -1, 1)], -1).reshape(-1, 4)
    r2 = R * (1.0 + .052 * smoothstep(1.18, .0, u) ** .9); V2 = c + dirs * r2[..., None]
    f = f[:, ::-1]  # faces look outward: seen from behind, the cornea would mirror everything beyond 47 degrees and the eye turns white
    return V1.reshape(-1, 3), f, col.reshape(-1, 3), V2.reshape(-1, 3), f


LID_UP = [14766, 14773, 14774, 14775, 14794, 14795, 14791, 14790, 14789, 14788, 14787]; LID_LO = [14765, 14776, 14777, 14778, 14779, 14780, 14781, 14782, 14783, 14768, 14784]
LIP_UP = [14808, 14807, 14806, 14809, 14816, 14817, 14815, 14814, 14813, 14812, 14810]; LIP_LO = [14833, 14830, 14834, 14835, 14836, 14837, 14838, 14839, 14840, 14841, 14841]
WET = [14759, 14758, 14757, 14756, 14755, 14754, 14753, 14752, 14792, 14751]


# ---------------------------------------------------------------- hair
def strands(root, d0, length, n=9, grav=.0, comb=None, curl=(0, 0), clump=0, seed=0, normal=None, lift=.0004, frizz=.0, shell=None):
    """Grow hairs: roots, start directions, lengths. comb: direction (or one per root) hairs lean into; curl (radius, turns per metre); clump: hairs per lock."""
    r = np.random.default_rng(seed); m = len(root); d0 = unit(d0); P = np.empty((m, n, 3)); P[:, 0] = root; d = d0.copy(); h = (length / (n - 1))[:, None]; comb = d0 if comb is None else np.broadcast_to(comb, d0.shape)
    for i in range(1, n):
        t = i / (n - 1); d = unit(d * (1 - .30) + comb * .30 + np.array([0, 0, -grav]) * (length / .05).clip(.2, 2)[:, None] * .3 + r.normal(0, frizz, d.shape)); P[:, i] = P[:, i - 1] + d * h
        if shell is not None: P[:, i] = shell(P[:, i], normal, t)
    if clump:
        k = max(1, m // clump); g = r.choice(m, k, replace=False); _, j = cKDTree(root[g]).query(root); g = g[j]; t = np.linspace(0, 1, n)[None, :, None]; off = P - P[g]; w = np.minimum(1, (np.linalg.norm(root - root[g], axis=1) / .004))[:, None, None]
        P = P - off * smoothstep(.1, 1, t) * r.uniform(.45, .8, (m, 1, 1)) * np.clip(length / length[g], .5, 1)[:, None, None]
        ph = r.uniform(0, 6.28, m)[g][:, None]; rad = curl[0] * r.uniform(.6, 1.3, m)[g][:, None]; tu = curl[1] * r.uniform(.8, 1.25, m)[g][:, None]
    else: ph = r.uniform(0, 6.28, m)[:, None]; rad = curl[0] * r.uniform(.4, 1.4, m)[:, None]; tu = curl[1] * r.uniform(.8, 1.2, m)[:, None]
    if curl[0]:
        s = np.linspace(0, 1, n)[None] * length[:, None]; a = ph + s * tu * 2 * np.pi; T = unit(P[:, -1] - P[:, 0]); X = unit(np.cross(T, (0.3, .2, 1.0))); Y = np.cross(T, X); e = smoothstep(0, .35, np.linspace(0, 1, n))[None] * rad; P = P + (np.cos(a) - np.cos(ph))[..., None] * e[..., None] * X[:, None] + (np.sin(a) - np.sin(ph))[..., None] * e[..., None] * Y[:, None]
    if normal is not None:
        k = ((P - root[:, None]) * normal[:, None]).sum(-1); need = lift * np.minimum(1, np.arange(n) / 2.0)[None]; P = P + np.maximum(0, need - k)[..., None] * normal[:, None]
    return P


def hair_object(name, sets, mat):
    """sets: list of (points (m, n, 3) in metres, root radius, tip radius, grey 0..1 per strand)."""
    cu = bpy.data.hair_curves.new(name); sizes = np.concatenate([np.full(len(p), p.shape[1]) for p, *_ in sets]).astype(np.int32); cu.add_curves(sizes.tolist()); X = np.concatenate([p.reshape(-1, 3) for p, *_ in sets]) * U
    cu.attributes["position"].data.foreach_set("vector", X.astype(np.float32).ravel()); R = []
    for p, a, b, *_ in sets: t = np.linspace(0, 1, p.shape[1]); R.append(np.tile(a + (b - a) * t ** 1.6, len(p)))
    ra = cu.attributes.get("radius") or cu.attributes.new("radius", "FLOAT", "POINT"); ra.data.foreach_set("value", (np.concatenate(R) * U).astype(np.float32))
    g = cu.attributes.new("grey", "FLOAT", "CURVE"); g.data.foreach_set("value", np.concatenate([np.broadcast_to(np.asarray(s[3] if len(s) > 3 else 0., np.float32), len(s[0])) for s in sets]).astype(np.float32)); s = cu.attributes.new("rnd", "FLOAT", "CURVE"); s.data.foreach_set("value", np.random.default_rng(1).random(len(sizes)).astype(np.float32))
    o = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(o); cu.materials.append(mat); return o


def scatter(uvmask, v, f, uv, n, seed=0):
    """Random points on a mesh, kept with probability uvmask(centre uv, position). Returns faces' barycentric samples."""
    r = np.random.default_rng(seed); t = tris(f); uvt = np.concatenate([uv.reshape(len(f), 4, 2)[:, [0, 1, 2]], uv.reshape(len(f), 4, 2)[:, [0, 2, 3]]]); a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1); m = uvmask(uvt.mean(1)); a = a * m
    i = r.choice(len(t), n, p=a / a.sum()); b = r.dirichlet((1, 1, 1), n); return t[i], b, np.einsum("ij,ijk->ik", b, uvt[i])


def at(v, T, B): return np.einsum("ij,ijk->ik", B, v[T])


# ---------------------------------------------------------------- images and materials
def save_img(path, a, bits=8):
    """a: (h, w, 3) linear colour for 8 bits, (h, w) 0..1 data for 16; row 0 at small v."""
    path = str(path); a = np.asarray(a)[::-1]
    if bits == 16:
        import struct, zlib
        q = (np.clip(a, 0, 1) * 65535 + .5).astype(">u2"); h, w = q.shape; raw = np.concatenate([np.zeros((h, 1), np.uint8), q.view(np.uint8).reshape(h, -1)], 1).tobytes(); ck = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + ck(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0)) + ck(b"IDAT", zlib.compress(raw, 3)) + ck(b"IEND", b""))
    else:
        from PIL import Image
        s = np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-6, 1) ** (1 / 2.4) - .055); s = s + np.random.default_rng(0).uniform(-.5, .5, s.shape) / 255; Image.fromarray((np.clip(s, 0, 1) * 255 + .5).astype(np.uint8)).save(path, quality=93)
    return path


HMM = 3.0  # height maps span +-3 mm


def skin_mat(name, col, height, dyn=None, rough=.46, sss=.42, sweat=0.0, dust=0.0):
    """Skin: random-walk scattering, two gloss lobes, pores and folds as height."""
    import materials as M
    g = M.G(name); uv = g.node("UVMap"); c = g.img(col, uv, data=False); h = g.img(height, uv, interp="Cubic")
    if dyn: h = h + g.img(dyn, uv, interp="Cubic") - .5
    n = g.bump(h * (2 * HMM * 1e-3 * U), strength=1.0); p = g.pos(); b = g.noise(p, 18., 4.); fine = g.noise(p, 220., 2.); cav = g.step(h, .485, .505)
    r = rough + (b - .5) * .16 + (fine - .5) * .10 + (1 - cav) * .10
    if dust: d = g.step(g.noise(p, 9., 5., .65), .42, .75) * dust; c = g.mix(c, (.42, .30, .19), d); r = g.mixf(r, .85, d)
    sw = 0.
    if sweat: sw = g.step(g.noise(p, 26., 3.), .46, .62) * sweat; r = r - sw * .16
    s = g.bsdf(Base_Color=c, Roughness=r, Subsurface_Weight=sss, Subsurface_Radius=(1., .34, .16), Subsurface_Scale=.0050 * U, Subsurface_Anisotropy=.7, IOR=1.4, Specular_IOR_Level=.48, Normal=n, Coat_Weight=.06 + (sw * .5 if sweat else 0.), Coat_Roughness=.22, Coat_IOR=1.33, Coat_Normal=n); return g.done(s)


def eye_mats():
    import materials as M
    g = M.G("ppl_eye"); a = g.attr("Col"); m1 = g.done(g.bsdf(Base_Color=a, Roughness=.45, Subsurface_Weight=.15, Subsurface_Radius=(1., .6, .5), Subsurface_Scale=.0015 * U, Specular_IOR_Level=.1))
    g = M.G("ppl_cornea"); f = g.node("Fresnel", {"IOR": 1.376}); lp = g.node("LightPath", (), "Is Camera Ray"); gl = g.node("BsdfGlossy", {"Roughness": .035, "Color": (1, 1, 1)}); tr = g.node("BsdfTransparent"); sh = g.node("LightPath", (), "Is Shadow Ray"); m2 = g.done(g.node("MixShader", [f * (1 - sh), tr, gl]))
    g = M.G("ppl_tear"); m3 = g.done(g.node("MixShader", [g.node("Fresnel", {"IOR": 1.34}) * (1 - g.node("LightPath", (), "Is Shadow Ray")), g.node("BsdfTransparent"), g.node("BsdfGlossy", {"Roughness": .02})])); return m1, m2, m3


def mouth_mats():
    import materials as M
    g = M.G("ppl_teeth"); c = g.img(SYS / "teeth/teeth_base/teeth.png", g.node("UVMap"), data=False); n = g.noise(g.pos(), 60., 3.); c = g.v("MULTIPLY", g.v("MULTIPLY", c, (1.95, 1.72, 1.36)), g.xyz(1, 1 - n * .12, 1 - n * .3)); m1 = g.done(g.bsdf(Base_Color=c, Roughness=.22, Subsurface_Weight=.3, Subsurface_Radius=(1., .8, .5), Subsurface_Scale=.002 * U, Coat_Weight=.5, Coat_Roughness=.08))
    g = M.G("ppl_tongue"); c = g.v("MULTIPLY", g.img(SYS / "tongue/tongue01/tongue01_diffuse.png", g.node("UVMap"), data=False), (.8, .7, .7)); b = g.noise(g.pos(), 400., 2.); m2 = g.done(g.bsdf(Base_Color=c, Roughness=.3, Subsurface_Weight=.4, Subsurface_Radius=(1., .4, .3), Subsurface_Scale=.004 * U, Normal=g.bump(b * .0004), Coat_Weight=.4, Coat_Roughness=.1)); return m1, m2


def hair_mat(name, melanin=.85, redness=.35, grey=0.0, rough=.32):
    """Hair by melanin; `grey` turns that share of the strands white. The strand attribute `grey` adds more where a beard or temple has turned."""
    import materials as M
    g = M.G(name); r = g.attr("rnd", "Fac"); k = g.attr("grey", "Fac"); w = g.m("LESS_THAN", r, k + grey); r2 = g.m("FRACT", r * 37.3); mel = g.mixf(melanin * (.8 + .35 * r2), .02 + r2 * .06, w)
    n = g.t.nodes.new("ShaderNodeBsdfHairPrincipled"); n.model = "CHIANG"; n.parametrization = "MELANIN"
    for a, b in {"Melanin": mel, "Melanin Redness": redness, "Roughness": rough, "Radial Roughness": .45, "Random Roughness": .2, "IOR": 1.55, "Coat": .0}.items():
        if a in n.inputs: g.put(n.inputs[a], b)
    return g.done(M.S(g, n.outputs[0]))


# ---------------------------------------------------------------- limbs, cloth finish, assembly
HANDS = (.355, .005, .770, .205); FEET = (.018, .005, .371, .174)


def island_maps(box, w, h, paint, tone, seed=0, contrast=.9, nails=(.62, .42, .33), dye=None, grime=0.0):
    """Colour and height for hands or feet from the painted skin. `dye(uv grid, noise)` may stain the colour."""
    from PIL import Image
    im = Image.open(paint).convert("RGB"); W, H = im.size; c = (np.asarray(im.resize((w, h), Image.LANCZOS, box=(box[0] * W, (1 - box[3]) * H, box[2] * W, (1 - box[1]) * H)), np.float32)[::-1] / 255) ** 2.2
    k = np.clip(c / np.median(c.reshape(-1, 3), 0), .1, 2.5); L = lum(k); s = w / 2048; hp = blur(L, 1.2 * s) - blur(L, 9 * s); S = (h, w); n1, n2 = field(S, 12, 160, seed), field(S, 3, 24, seed + 1); col = np.asarray(tone, np.float32) * k ** contrast * np.exp((n1 * .06 + n2 * .04)[..., None] * np.array([.7, 1, 1.2]))
    a, i = cells(S, 5.2 * s, seed + 2); mesh = np.exp(-(a / .34) ** 2); height = np.clip(hp, -.3, .3) * 1.5 + mesh * .05 + field(S, 2, 12, seed + 3) * .03; cav = np.clip(-(height - blur(height, 8 * s)), 0, 1); col = col * np.exp(-(cav * (.7 + 1.6 * grime))[..., None] * np.array([.8, 1, 1.05]))
    if dye is not None: V_, U_ = np.mgrid[0:h, 0:w]; col = dye(col, (U_ + .5) / w * (box[2] - box[0]) + box[0], (V_ + .5) / h * (box[3] - box[1]) + box[1], n1, n2)
    return np.clip(col, .004, .95), height


def limb_mat(name, tone, dust=0.0, sweat=0.0, freckle=.3):
    """Neck, forearms and shins: tone matched to the maps, broken by blood, sun and fine skin relief."""
    import materials as M
    g = M.G(name); p = g.pos(); a = g.noise(p, 9., 4.); b = g.noise(p, 45., 3.); v = g.node("TexVoronoi", {"Vector": p, "Scale": 380.}, "Distance"); w = g.node("TexVoronoi", {"Vector": p, "Scale": 900.}, "Distance")
    c = g.v("SCALE", g.xyz(*tone), scale=.86 + a * .28); c = g.mix(c, g.v("MULTIPLY", c, (.95, .72, .68)), g.step(b, .45, .7) * .5); c = g.mix(c, g.v("MULTIPLY", c, (.62, .5, .42)), g.step(g.noise(p, 70., 2.), .68, .76) * freckle)
    d = g.attr("low", "Fac") * dust; c = g.mix(c, (.42, .30, .19), g.m("MULTIPLY", d, g.step(g.noise(p, 14., 5., .65), .25, .7), clamp=True)); r = .47 + (b - .5) * .18 - sweat * g.step(a, .45, .6) * .15 + d * .25
    return g.done(g.bsdf(Base_Color=c, Roughness=r, Subsurface_Weight=.40, Subsurface_Radius=(1., .34, .16), Subsurface_Scale=.005 * U, Subsurface_Anisotropy=.7, IOR=1.4, Normal=g.bump(v * .00030 + w * .00016 + b * .0008), Coat_Weight=.05 + sweat * .3, Coat_Roughness=.25))


def cloth_mat(name, scan, tone, size=None, sat=.35, stripes=(), dust=.5, sweat=0.0, through=.10, sheen=.12, slub=1.0, normal=1.2, rough=.86, stain=.25, fade=.25):
    """Woven cloth in metres. stripes: (from, to, colour) by distance from the woven edge; dust gathers low down and in patches; sweat darkens where the vertex attribute says."""
    import materials as M
    g = M.G(name); uv = g.node("UVMap"); s = size or M.SCAN.get(scan, .3); v = g.v("SCALE", uv, scale=1 / s); e = g.attr("edge", "Fac"); p = uv
    k = g.lum(M.tinted(g, scan, (1, 1, 1), v)); hue = M.scan_col(g, scan, (1, 1, 1), v)
    warp, weft = g.noise(g.v("MULTIPLY", p, (900., 9., 1.)), 1., 2.), g.noise(g.v("MULTIPLY", p, (9., 900., 1.)), 1., 2.); th = (warp + weft) * .5; big = g.noise(p, 5., 4.); mid = g.noise(p, 22., 4., .6)
    base_ = g.v("SCALE", g.mix(g.xyz(*tone), g.v("MULTIPLY", g.xyz(*tone), hue), sat), scale=k * .75 + .25)
    for lo, hi, c in stripes:
        w = g.m("MULTIPLY", g.step(e + (weft - .5) * .0012, lo - .0006, lo + .0006), g.step(e + (warp - .5) * .0012, hi + .0006, hi - .0006)); base_ = g.mix(base_, g.v("SCALE", g.xyz(*c), scale=k * .8 + .15 + mid * .2), w * (.93 - fade * .4 * g.step(mid, .4, .7)))
    c = g.v("SCALE", base_, scale=1.0 + (th - .5) * .55 * slub + (big - .5) * .30); worn = g.step(e, .012, .0) * .25; c = g.mix(c, g.v("SCALE", c, scale=1.35), worn * mid)
    c = g.mix(c, g.v("MULTIPLY", c, (.80, .70, .55)), g.step(g.noise(p, 3.1, 5., .7), .5, .75) * stain)
    d = g.m("MULTIPLY", (g.attr("low", "Fac") * 1.3 + g.step(big, .55, .8) * .12), g.step(mid, .2, .75), clamp=True) * dust; c = g.mix(c, (.46, .335, .215), d); r = rough
    if sweat: w = g.step(g.attr("sweat", "Fac") + (mid - .5) * .35 + (big - .5) * .2, .42, .58); c = g.mix(c, g.v("SCALE", c, scale=.52), w * sweat); r = rough - w * .16; rim = g.step(g.attr("sweat", "Fac") + (mid - .5) * .35 + (big - .5) * .2, .30, .40) * (1 - w); c = g.mix(c, (.75, .70, .60), rim * .22 * sweat)
    n = g.nmap(M.scan(scan, "nor"), v, normal); n = g.bump((th - .5) * .0010 + (mid - .5) * .0025, n)
    n1 = g.node("BsdfPrincipled", (), None)
    for a, b in {"Base Color": c, "Roughness": r, "Normal": n, "Sheen Weight": sheen, "Sheen Roughness": .5, "Sheen Tint": g.mix(c, (1, 1, 1), .35), "Specular IOR Level": .22}.items(): g.put(n1.inputs[a], b)
    return g.done(g.node("MixShader", [through, M.S(g, n1.outputs[0]), g.node("BsdfTranslucent", {"Color": c, "Normal": n})]) if through else M.S(g, n1.outputs[0]))


def set_attr(me, name, a): x = me.attributes.new(name, "FLOAT", "POINT"); x.data.foreach_set("value", np.asarray(a, np.float32))


def clear_of(v, bv, bf, gap):
    """Push points that sank into a surface back out along its normal."""
    n = F.vnormals(bv, bf); d, i = cKDTree(bv).query(v, k=4); w = 1 / np.maximum(d, 1e-5) ** 2; w /= w.sum(1, keepdims=True); o = np.einsum("ij,ijk->ik", w, bv[i]); m = unit(np.einsum("ij,ijk->ik", w, n[i])); h = ((v - o) * m).sum(1); push = np.where((h < gap) & (d[:, 0] < .03), gap - h, 0); return v + m * push[:, None]


def outward(ov, of, centre):
    """Normals of a cloth laid round something, all on the outer side. One sign for the whole sheet: judged point by point, the inside of a fold comes out wrong."""
    n = F.vnormals(ov, of); return n if ((ov - centre) * n).sum() > 0 else -n


def tuck(v, ov, of, gap, centre, reach=.045, rim=.03, lost=.09):
    """The reverse of clear_of: bring points that stick out through a cloth laid over them, by up to `reach`, back to `gap` below it. What lies
    within `rim` of its border is left alone: there the lower cloth may well be in front. Also returns the points that still stick out, by
    up to `lost`; they can be left away, since the upper cloth hides them."""
    n = outward(ov, of, centre); b = cKDTree(ov[np.unique(F.boundary(of))]).query(ov)[0] < rim; K = cKDTree(ov); v = np.asarray(v, float)
    for k in range(4):
        d, i = K.query(v); h = ((v - ov[i]) * n[i]).sum(1); m = (d < (reach if k < 3 else lost)) & (h > (-gap if k < 3 else .001)) & ~b[i]
        if k < 3: v = v - n[i] * ((h + gap) * m)[:, None]
    return v, m


def end_under(S, ov, of, gap, centre, reach=.05):
    """Hairs (m, n, 3) end where they would come out through a cloth laid over them. Pushing them back instead leaves bald gaps."""
    n = outward(ov, of, centre); v = S.reshape(-1, 3); d, i = cKDTree(ov).query(v); out = ((d < reach) & (((v - ov[i]) * n[i]).sum(1) > -gap)).reshape(S.shape[:2])
    keep = ~out[:, 0]; S, out = S[keep], np.logical_or.accumulate(out[keep], 1); last = np.maximum((~out).sum(1) - 1, 0); j = np.minimum(np.arange(S.shape[1])[None], last[:, None]); return S[np.arange(len(S))[:, None], j], keep


def finish(name, v, f, uv, mat, thick=.0014, levels=1, hem=.012, body=None, attrs=None, low=None, smooth=2, stitch=None, relief=None):
    """Simulated sheet to finished cloth: finer, thick, hemmed. uv per corner in metres. Returns object(s), plus points for later layers."""
    v = F.relax(v, f, smooth, .35); V, Q, uq = F.subdivide(v, f, uv, levels)
    if body is not None: V = clear_of(V, *body, .0028)
    b = np.unique(F.boundary(Q)); d = cKDTree(V[b]).query(V)[0]; u = F.corner_to_vert(uq, Q, len(V)); ub = cKDTree(u[b]).query(u)[0]; e = np.maximum(ub, 0); N = F.vnormals(V, Q)
    rl = np.where(e < hem, .0009, 0) * smoothstep(0, .003, e + .001) if hem else np.zeros(len(V))
    if relief is not None: rl = rl + relief(u)
    A, G_, W_ = F.shell(V, Q, uq, thick, rl); A = A.astype(np.float64); me = F.mesh(name, A * U, G_, W_); o = F.obj(name, me, mat)
    set_attr(me, "edge", np.r_[e, e]); set_attr(me, "low", np.tile(smoothstep(*(low or (.55, .0)), V[:, 2]), 2))
    for k, a in (attrs or {}).items(): set_attr(me, k, np.tile(a(V, u), 2))
    out = [o]
    if stitch is not None:
        t = stitches(V, Q, u, N, e, hem or .012, thick); 
        if t: out.append(F.obj(name + "_stitch", F.mesh(name + "_stitch", t[0] * U, t[1]), stitch))
    return out, (V, Q, u, N, e)


def stitches(V, Q, u, N, e, at_, thick, pitch=.0065, length=.0042, r=.00042, seed=0):
    """Running stitches where the turned hem is sewn down."""
    r_ = np.random.default_rng(seed); E = np.unique(np.sort(np.concatenate([Q[:, [i, (i + 1) % 4]] for i in range(4)]), 1), axis=0); a, b = E.T; s = (e[a] - at_) * (e[b] - at_) < 0; a, b = a[s], b[s]
    if len(a) < 5: return None
    t = ((at_ - e[a]) / (e[b] - e[a]))[:, None]; P = V[a] * (1 - t) + V[b] * t; n = unit(N[a] * (1 - t) + N[b] * t); T = cKDTree(P); keep = np.ones(len(P), bool)
    for i in range(len(P)):
        if keep[i]:
            for j in T.query_ball_point(P[i], pitch): keep[j] = keep[j] and j == i
    k = np.nonzero(keep)[0]; _, j = T.query(P[k], k=3); d = unit(P[j[:, 1]] - P[k]); d = unit(d - n[k] * (d * n[k]).sum(1)[:, None] + r_.normal(0, .12, d.shape)); c = np.cross(n[k], d); L = length * r_.uniform(.75, 1.2, len(k)) / 2
    S = [(-1, 0, 0), (-.6, 1, .5), (-.6, -1, .5), (.6, 1, .5), (.6, -1, .5), (1, 0, 0), (0, 0, 1.6)]; VV = np.stack([P[k] + n[k] * (thick / 2 + .0009 * 0 + z * r)[..., None] + d * (x * L)[:, None] + c * (y * r) if False else P[k] + n[k] * (thick / 2 + .0002 + z * r) + d * (x * L)[:, None] + c * (y * r) for x, y, z in S], 1)
    f = np.array([(0, 2, 6), (0, 6, 1), (2, 4, 6), (1, 6, 3), (4, 5, 6), (3, 6, 5)]); return VV.reshape(-1, 3), (f[None] + np.arange(len(k))[:, None, None] * 7).reshape(-1, 3)


def flat_mat(name, col, rough=.6, metal=0.0, bump=.001, vary=.25, scale=60., spec=.4):
    import materials as M
    g = M.G(name); p = g.pos(); n = g.noise(p, scale, 4.); m = g.noise(p, scale / 7, 4.); return g.done(g.bsdf(Base_Color=g.v("SCALE", g.xyz(*col), scale=1 + (n - .5) * vary + (m - .5) * vary), Roughness=rough + (n - .5) * .2, Metallic=metal, Specular_IOR_Level=spec, Normal=g.bump(n * bump)))


# ---------------------------------------------------------------- feet
def sandal(p, side, mats, seed=0, sole=.009):
    """Leather sole cut round the foot, a toe thong and straps over the instep. Works on the posed foot, sole on the ground."""
    i = p.ix[f"foot.{side}"]; b = base(); m = np.unique(p.f[(p.vt[p.ft][:, :, 1] < .17).all(1) & (p.vt[p.ft][:, :, 0] < .372).all(1)]); m = m[p.v0[m][:, 2] < .25]; v = p.cur[m];  # that part of the skin map also holds a patch of the right hand
    v = v[(v[:, 0] > 0) == (p.v0[m][:, 0] > 0)] if False else v[p.v0[m][:, 0] * (1 if side == "L" else -1) > 0]
    from scipy.spatial import ConvexHull
    q = v[v[:, 2] < sole + .016][:, :2]; h = q[ConvexHull(q).vertices]; c = h.mean(0); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[h, h[:1]], axis=0), axis=1))]; s = np.linspace(0, d[-1], 72, endpoint=False); o = np.stack([np.interp(s, d, np.r_[h, h[:1]][:, k]) for k in (0, 1)], 1); o = o + unit(o - c) * .0045
    for _ in range(3): o = (np.roll(o, 1, 0) + 2 * o + np.roll(o, -1, 0)) / 4
    r = np.random.default_rng(seed); rings = [(.0005, .985), (.0015, 1.0), (sole - .002, 1.0), (sole - .0004, .99), (sole - .0008, .6), (sole - .0012, .02)]; n = len(o); V = np.concatenate([np.c_[c + (o - c) * k, np.full(n, z) + r.normal(0, .0002, n)] for z, k in rings]); f = np.concatenate([np.stack([a * n + np.arange(n), a * n + (np.arange(n) + 1) % n, (a + 1) * n + (np.arange(n) + 1) % n, (a + 1) * n + np.arange(n)], 1) for a in range(len(rings) - 1)])
    if (np.roll(o, -1, 0) - o)[0] @ np.array([-(o - c)[0][1], (o - c)[0][0]]) < 0: f = f[:, ::-1]
    out = [F.obj("sole", F.mesh("sole", V * U, f), mats[0])]; ax = unit((p.joint(f"foot.{side}", True) - p.joint(f"foot.{side}")) * [1, 1, 0]); si = np.array([-ax[1], ax[0], 0]); a0 = p.joint(f"foot.{side}"); t = (v - a0) @ ax; toe = t.max()
    def strap(t0, w, tilt=0.0, zlim=None):
        rows = []
        for k in np.linspace(-.5, .5, 5):
            e = t - (t0 + k * w) - tilt * v[:, 2]; g = np.abs(e) < .009; q = np.stack([(v[g] - a0) @ si, v[g][:, 2]], 1); hv = q[ConvexHull(q).vertices]; hv = hv[np.argsort(np.arctan2(hv[:, 1] - .02, hv[:, 0] - q[:, 0].mean()))]; hv = hv[hv[:, 1] > .004]; ang = np.arctan2(hv[:, 1] - .004, hv[:, 0] - q[:, 0].mean()); hv = hv[np.argsort(ang)]
            hv = np.r_[[[hv[0, 0] + .002, .002]], hv, [[hv[-1, 0] - .002, .002]]]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(hv, axis=0), axis=1))]; ss = np.linspace(0, L[-1], 44); z = np.stack([np.interp(ss, L, hv[:, j]) for j in (0, 1)], 1); z[1:-1] = (z[:-2] + 2 * z[1:-1] + z[2:]) / 4; cc = z.mean(0) * [1, .3]; z = z + unit(z - cc) * .0016; rows.append(a0 * [1, 1, 0] + ax * ((t0 + k * w) + tilt * z[:, 1])[:, None] + si * z[:, :1] + np.array([0, 0, 1]) * z[:, 1:])
        P = np.stack(rows, 1); vv, ff, uu = F.ribbon(P, .0022, uvscale=1.0) if False else ribbon(P, .0022); out.append(F.obj("strap", F.mesh("strap", vv * U, ff, uu), mats[1]))
    strap(toe * .52, .016, -.10); strap(toe * .30, .016, .15); strap(-.012, .013, .9) if False else None; return out


def ribbon(P, thick):
    """Grid (n along, m across, 3) to a closed band. Returns v, f, uv per corner in metres."""
    n, m = P.shape[:2]; f = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel(); f = np.stack([f, f + 1, f + m + 1, f + m], 1); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, 0], axis=0), axis=1))]; W = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))]; uv = np.stack(np.broadcast_arrays(W[None], L[:, None]), -1).reshape(-1, 2); return F.shell(P.reshape(-1, 3), f, uv[f].reshape(-1, 2), thick)


def ring_band(v, axis, z0, z1, w=5, n=200, clear=.0025, tilt=(0, 0), tight=7):
    """A belt laid round cloth: outermost points per direction, drawn over hollows. Returns grid (n + 1, w, 3)."""
    from scipy.spatial import ConvexHull
    out = []; a = np.linspace(0, 2 * np.pi, n, endpoint=False); D = np.stack([np.cos(a), np.sin(a)], 1)
    for z in np.linspace(z0, z1, w):
        zz = v[:, 2] - tilt[0] * (v[:, 0] - axis[0]) - tilt[1] * (v[:, 1] - axis[1]); q = v[np.abs(zz - z) < .012][:, :2] - axis[:2]; h = q[ConvexHull(q).vertices]; e = np.roll(h, -1, 0) - h; R = np.empty(n)
        for i, d in enumerate(D):
            den = d[0] * e[:, 1] - d[1] * e[:, 0]; den = np.where(np.abs(den) < 1e-12, 1e-12, den); t = (h[:, 0] * e[:, 1] - h[:, 1] * e[:, 0]) / den; s = (h[:, 0] * d[1] - h[:, 1] * d[0]) / den; g = (t > 0) & (s > -1e-6) & (s < 1 + 1e-6); R[i] = t[g].max()
        R = np.convolve(np.r_[R[-tight:], R, R[:tight]], np.ones(tight) / tight, "same")[tight:-tight] + clear; xy = D * R[:, None] + axis[:2]; out.append(np.c_[xy, z + tilt[0] * (xy[:, 0] - axis[0]) + tilt[1] * (xy[:, 1] - axis[1])])
    G = np.stack(out, 1); G[:, 1:-1] = (G[:, :-2] + 2 * G[:, 1:-1] + G[:, 2:]) / 4; return np.concatenate([G, G[:1]])


def tube(path, r, n=8, squash=1.0, flute=0.0, turns=0.0):
    """Round cord along a path (m, 3); r scalar or per point. Returns v, f."""
    P = np.asarray(path, float); r = np.broadcast_to(r, len(P)); P = np.concatenate([P[:1], P, P[-1:] + 1e-6]); P[0] -= 1e-6; r = np.r_[1e-5, r, 1e-5]; T = unit(np.gradient(P, axis=0)); T[0], T[-1] = T[1], T[-2]; N = np.zeros_like(P); x = unit(np.cross(T[0], (0.1, .3, 1))); 
    for i in range(len(P)): x = unit(x - T[i] * (x @ T[i])); N[i] = x
    B = np.cross(T, N); a = np.linspace(0, 2 * np.pi, n, endpoint=False); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; R = np.broadcast_to(r, len(P))[:, None] * (1 + flute * np.cos(3 * (a[None] + turns * L[:, None]))); V = P[:, None] + (N[:, None] * np.cos(a)[None, :, None] + B[:, None] * np.sin(a)[None, :, None] * squash) * R[..., None]
    m = len(P); k = np.arange((m - 1) * n).reshape(m - 1, n); return V.reshape(-1, 3), np.stack([k, np.roll(k, -1, 1), np.roll(k, -1, 1) + n, k + n], -1).reshape(-1, 4)


def tunic(trim=0.0, **kw):
    """The ancient cut from figure_lib, with the hem rounded up at the sides so it hangs level once the arms come down."""
    P3, P2, f, uv, sets = F.tunic(**kw); hem = kw["hem"]; top = kw["height"] - 2 * kw["cuff"]
    for a in (P3, P2): k = np.clip((top - a[:, 2]) / (top - kw["bottom"]), 0, 1) * np.clip(np.abs(P2[:, 0]) / hem, 0, 1) ** 2; a[:, 2] += trim * k ** 1.0
    return P3, P2, f, uv, sets


def soften_chest(v):
    """A plain, evenly rounded trunk under loose cloth; it is never seen, only draped over."""
    b = base(); f = b["f"]; q = v[:NBODY]; z = (q[:, 2] - q[:, 2].min()) / np.ptp(q[:, 2]); m = smoothstep(.60, .66, z) * smoothstep(.83, .79, z) * smoothstep(.02, -.02, q[:, 1]) * smoothstep(.20, .16, np.abs(q[:, 0])); r = F.relax(q, f, 160, .5); w = v.copy(); w[:NBODY] = q * (1 - m[:, None]) + (r + [0, -.006, 0]) * m[:, None]; return w
