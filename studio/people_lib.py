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
