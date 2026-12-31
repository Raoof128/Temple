"""Animals of the city: a donkey, a fat-tailed sheep and a goat, sculpted, posed and stored like the people of build_crowd.py.

  python build_beasts.py <id> look OUT   contact sheet of the shape and the walk (seconds, no render lock)
  python build_beasts.py <id> web        light copies for the page: public/assets/crowd/<id>.bin (walking), <id>_rest.bin (standing), <id>.jpg

No scan is used. Proportions follow small Near Eastern donkeys (1.1 m at the withers) and Awassi sheep, whose fat tail Exodus 29:22 names.
Which animals stood in this street is invented. Units are metres; the sculpt faces +y and is turned to -y, like the people, when it is stored.
"""
import json, math, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import core, sculpt_lib as S, figure_lib as F
from scipy.spatial import cKDTree
from scipy.optimize import brentq

FRAMES = 24; HIDE, CLOTH = 7, 2  # part numbers in the page: hide has its own picture, cloth is dyed
SCALE, LIFT = 1.25 / 32767, .85   # as in build_crowd.py
ss = S.smoothstep


# ---------------------------------------------------------------- shapes
def ear(F_, base, tip, width, facing, cup=.35, thick=.006, k=.012, blunt=.5):
    """A leaf rolled into a cup: `facing` is where its opening looks."""
    b, t, n = (np.asarray(q, float) for q in (base, tip, facing)); L = np.linalg.norm(t - b); ax = (t - b) / L; n = n - ax * (n @ ax); n /= np.linalg.norm(n); side = np.cross(ax, n)
    def f(X, Y, Z):
        q = np.stack(np.broadcast_arrays(X, Y, Z), -1) - b; u = q @ ax / L; v = q @ side; h = q @ n; c = np.clip(u, 0, 1); w = width * (np.clip(c + .10, 0, 1) ** .45) * np.clip(1 - c ** (2 / blunt), 0, 1) ** .6 + .004
        bow = h - cup * v ** 2 / width * 1.6 + .10 * width * np.sin(c * math.pi); return np.maximum(np.maximum(np.abs(bow) - thick, (np.abs(v) - w) * .8), np.maximum(-u - .06, u - 1) * L)
    c = (b + t) / 2; r = L / 2 + width; F_.fn(c - r, c + r, f, k=k)


def hoof(F_, x, y, r, h, cloven):
    """Wall of the hoof: wider at the ground, sloping forward."""
    def f(X, Y, Z):
        q = np.clip(Z, 0, h); front = y + r * 1.25 - q * .62; back = y - r * .95 - q * .25; m, a = (front + back) / 2, (front - back) / 2; w = r * .95 - q * .22; e = ((np.abs((X - x) / w) ** 2.3 + np.abs((Y - m) / a) ** 2.3) ** (1 / 2.3) - 1) * w * .85
        e = np.maximum(np.maximum(e, -Z), Z - h); return np.maximum(e, .0028 - np.abs(X - x) - .04 * np.clip(y - .3 * r - Y, 0, 1)) if cloven else e
    F_.fn((x - r * 1.3, y - r * 1.6, 0), (x + r * 1.3, y + r * 1.7, h), f, k=.004)


class Beast:
    """Joints are (y, z) in the standing pose. `fore` and `hind`: shoulder or hip, elbow or stifle, knee or hock, fetlock."""
    vox = .0075; period = 1.1; speed = .95; duty = .62; nod = 2.6; graze = 0.; cloth = False; strands = .10; idle = 6.5; hoof_r, hoof_h = .043, .062; cloven = False; reach = .22; tint = 1.
    def legs(self, F_):
        r = self.r
        for s in (-1, 1):
            x = s * self.xf; a, b, c, d = self.fore
            F_.ball((x * .92, a[0] - .03, a[1] + .02), r["shoulder"], (-22, 0, 0), k=.05); F_.chain([(x, *a, r["fore"][0] * 1.15), (x * 1.04, b[0] + .01, b[1], r["fore"][0]), (x, (b[0] * .45 + c[0] * .55), b[1] * .45 + c[1] * .55, r["fore"][1]), (x, *c, r["fore"][2])], k=.035)
            F_.ball((x, c[0] + .004, c[1]), (r["fore"][2] * 1.12, r["fore"][2] * 1.12, r["fore"][2] * 1.45), k=.012); self.shank(F_, x, c, d, r["cannon"][0])
            x = s * self.xh; a, b, c, d = self.hind
            F_.ball((x * .82, a[0] + .015, a[1] - .11), r["thigh"], (-10, 0, 0), k=.05); F_.ball((x * .98, b[0] - .01, b[1] + .01), r["stifle"], k=.04)
            F_.chain([(x * .98, b[0] - .035, b[1], r["hind"][0]), (x, b[0] * .5 + c[0] * .5 + .005, b[1] * .5 + c[1] * .5, r["hind"][1]), (x, c[0] + .008, c[1], r["hind"][2])], k=.035)
            q = c[1] * .10; F_.chain([(x, a[0] * .35 + c[0] * .65 - .02, b[1] - q * .3, r["hind"][2] * .8), (x, c[0] - r["hind"][2] * .75, c[1] + q, r["hind"][2] * .55)], k=.02); F_.ball((x, c[0] - r["hind"][2] * .3, c[1]), (r["hind"][2] * 1.05, r["hind"][2] * 1.2, r["hind"][2] * 1.6), k=.012); self.shank(F_, x, c, d, r["cannon"][1])
    def shank(self, F_, x, c, d, r):
        F_.chain([(x, c[0] + .003, c[1], r * 1.15), (x, (c[0] + d[0]) / 2 + .002, (c[1] + d[1]) / 2, r * .92), (x, d[0], d[1], r * 1.05)], k=.012); F_.chain([(x, c[0] - r * .85, c[1] - .01, r * .5), (x, d[0] - r * .95, d[1] + .01, r * .5)], k=.010)
        F_.ball((x, d[0] - r * .12, d[1]), r * 1.38, k=.012); t = (d[0] + self.toe, self.hoof_h * .9); F_.chain([(x, d[0], d[1], r * 1.1), (x, *t, self.hoof_r * .80)], k=.012, n=5); hoof(F_, x, d[0] + self.toe + .006, self.hoof_r, self.hoof_h, self.cloven)
    def eyes(self, F_, r):
        x, y, z = self.eye
        for s in (-1, 1): F_.ball((s * x * .97, y - r * .2, z + r * 1.25), (r * .8, r * 1.8, r * .7), (-35, 0, 0), k=.012); F_.ball((s * (x + r * .55), y, z), (r * .75, r * 1.35, r * .95), (-35, 0, 0), k=.007, mode="sub"); F_.ball((s * (x - r * .30), y, z), r * .98, k=.0015)

    # ---- mesh, colour and rig
    def build(self):
        t = time.time(); F_ = self.sculpt(); v, f = F_.mesh(); v = S.relax(v, f, 4); n = S.normals(v, f); self.n0 = n; self.cav = np.clip(F_.cavity(v, .012), -1, 1); v = v + n * self.coat(v, n)[:, None]; v[:, 2] = np.maximum(v[:, 2], 0); self.v, self.f = v.astype(float), f; self.n = S.normals(v, f).astype(float)
        g = self.f; keep = v[:, 0] > -1e9; self.names, segs, own = self.bones(); step = max(1, round(.016 / self.vox)); q = np.round(v / .017).astype(int); _, a, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); cnt = np.bincount(inv); cv = np.stack([np.bincount(inv, v[:, i]) / cnt for i in range(3)], 1); cf = inv[f]; cf = cf[[len(set(p)) >= 3 for p in cf.tolist()]]
        used, j = np.unique(cf, return_inverse=True); cf = j.reshape(cf.shape); cv = cv[used]; W = F.heat(cv, cf, segs, c=.7); W = np.stack([W[:, [i for i, o in enumerate(own) if o == k]].sum(1) for k in range(len(self.names))], 1); d, i = cKDTree(cv).query(v, k=4); w = 1 / np.maximum(d, 1e-4) ** 2; w /= w.sum(1, keepdims=True); self.W = np.einsum("ij,ijk->ik", w, W[i])
        self.col = self.paint(v, self.n); print(f"{self.id}: {len(v)} points, {time.time() - t:.0f} s, height {v[:, 2].max():.2f}, length {np.ptp(v[:, 1]):.2f}", flush=True); return self
    def coat(self, v, n): return .0006 * S.fbm(v, .03, 2, .5, 3)
    def bones(self):
        """Names, segments for the weights, and which bone each segment belongs to."""
        names = ["trunk", "neck", "head", "tail0", "tail1", "earL", "earR"]; seg, own = [], []; p = lambda x, q: np.array([x, *q], float)
        def add(a, b, k): seg.append((np.asarray(a, float), np.asarray(b, float))); own.append(names.index(k))
        for (a, b) in self.barrel: add(p(0, a), p(0, b), "trunk"); [add(p(s * .09, a), p(s * .09, b), "trunk") for s in (-1, 1)]
        add(p(0, self.nk[0]), p(0, self.nk[1]), "neck"); add(p(0, self.nk[1]), p(0, self.nose), "head"); add(p(0, self.tail[0]), p(0, self.tail[1]), "tail0"); add(p(0, self.tail[1]), p(0, self.tail[2]), "tail1")
        for s, k in ((1, "L"), (-1, "R")):
            add(np.array(self.ears[0]) * [s, 1, 1], np.array(self.ears[1]) * [s, 1, 1], "ear" + k)
            for leg, x in (("fore", self.xf), ("hind", self.xh)):
                J = [*getattr(self, leg)]; J.append((J[3][0] + self.toe + .02, .02))
                for i in range(4): names.append(f"{leg}{i}{k}"); add(p(s * x, J[i]), p(s * x, J[i + 1]), names[-1])
        return names, seg, own

    # ---- movement
    def planted(self, leg, t, stride):
        """Fetlock and tilt of the foot. The hoof stays where it lands; at the end it rolls over its toe."""
        J = getattr(self, leg)[3]; toe = np.array([J[0] + self.toe + self.hoof_r * 1.2, 0.]); off = np.array(J) - toe; T = self.duty
        lift = lambda t: 0 if t < T - .13 else -48 * ((t - T + .13) / .13) ** 1.6
        def down(t): q = math.radians(lift(t)); c, s = math.cos(q), math.sin(q); return toe + [stride * (T / 2 - t), 0] + [c * off[0] - s * off[1], s * off[0] + c * off[1]], lift(t)
        t = t % 1.
        if t <= T: return down(t)
        a, qa = down(T); b, _ = down(0.); u = (t - T) / (1 - T); h = 1 - T; e = u * u * (3 - 2 * u); v = -stride * h; y = a[0] * (2 * u ** 3 - 3 * u ** 2 + 1) + v * (u ** 3 - 2 * u ** 2 + u) + b[0] * (3 * u ** 2 - 2 * u ** 3) + v * (u ** 3 - u ** 2); up = self.step_h * math.sin(math.pi * u ** .8) ** 1.3
        return np.array([y, a[1] * (1 - e) + b[1] * e + up]), (qa * (1 - ss(0, .75, u)) + 14 * math.sin(math.pi * u) * u)
    def solve(self, leg, P0, foot, bend):
        """Where the joints go so that the leg spans from P0 to the fetlock, with `bend` degrees taken up by the knee or hock."""
        J = [np.array(q, float) for q in getattr(self, leg)]; rot = lambda a, q: np.array([math.cos(a) * q[0] - math.sin(a) * q[1], math.sin(a) * q[0] + math.cos(a) * q[1]]); cr = lambda a, b: a[0] * b[1] - a[1] * b[0]
        D = foot - P0; d = np.linalg.norm(D); l1 = np.linalg.norm(J[1] - J[0])
        for _ in range(12):  # a little less bend if the leg would be too short
            Q3 = J[2] + rot(math.radians(bend), J[3] - J[2]); l2 = np.linalg.norm(Q3 - J[1])
            if d <= (l1 + l2) * .999: break
            bend *= .7
        self.short = max(getattr(self, "short", 0), d - (l1 + l2)); d2 = np.clip(d, abs(l1 - l2) * 1.001, (l1 + l2) * .9995); a = (l1 ** 2 - l2 ** 2 + d2 ** 2) / (2 * d2); h = math.sqrt(max(l1 ** 2 - a ** 2, 0)); u = D / d; sg = np.sign(cr(J[3] - J[0], J[1] - J[0])); P1 = P0 + u * a + np.array([-u[1], u[0]]) * h * sg
        ang = lambda q: math.atan2(q[1], q[0]); P2 = P1 + rot(ang(foot - P1) - ang(Q3 - J[1]), J[2] - J[1]); return [P0, P1, P2, foot]
    def mats(self, t, moving=True):
        w = 2 * math.pi; ry = lambda a: (math.cos(a), math.sin(a)); M = {}
        def about(p, rx=0, rz=0, rr=0, move=(0, 0, 0)):  # pitch, turn and roll in degrees about a point; pitch lifts the front
            a, b, c = (math.radians(q) for q in (rx, rz, rr)); X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); Z = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]]); Y = np.array([[math.cos(c), 0, math.sin(c)], [0, 1, 0], [-math.sin(c), 0, math.cos(c)]]); R = Z @ X @ Y; m = np.eye(4); m[:3, :3] = R; m[:3, 3] = np.asarray(p, float) - R @ np.asarray(p, float) + move; return m
        H = self.fore[0][1]; g = self.graze; s1, s2, c1 = math.sin(w * t), math.sin(2 * w * t), math.cos(w * t); mid = (0, 0, H)
        if moving: tr = about(mid, .7 * math.sin(2 * w * (t + .10)), 1.2 * c1, 1.6 * s1, (.008 * s1, 0, -.012 + .008 * math.cos(2 * w * (t + .05)))); nk = (self.nod * math.sin(2 * w * (t + .02)) - 3, 1.5 * c1); hd = (-self.nod * .55 * math.sin(2 * w * (t + .02)) + 2, 0); er = (6 * s2, 0, 4 * s1, -4 * s1); ta = (3 * s1, 7 * math.sin(w * t + .6))
        else:
            flick = lambda c, d: math.exp(-((((t - c + .5) % 1) - .5) / d) ** 2); tr = about(mid, .4 * s1, .6 * c1, 1.2 * s1, (.012 * s1, 0, -.010 + .002 * s2)); look = 14 * math.sin(w * t + .4) + 5 * math.sin(2 * w * t + 1.); nib = g * (1 + .10 * math.sin(3 * w * t)); nk = (-nib - 4 + 4 * math.sin(w * t + 2.), look * (.3 if g else .5)); hd = (nib * .18 + 3 * math.sin(2 * w * t), look * (.2 if g else .6)); er = (0, 0, 26 * flick(.2, .03) + 10 * s1, -24 * flick(.62, .03) - 8 * s1); ta = (5 * flick(.45, .06), 24 * flick(.42, .05) - 20 * flick(.50, .05) + 14 * flick(.85, .05))
        M["trunk"] = tr; M["neck"] = tr @ about((0, *self.nk[0]), nk[0], nk[1]); M["head"] = M["neck"] @ about((0, *self.nk[1]), hd[0], hd[1]); M["tail0"] = tr @ about((0, *self.tail[0]), ta[0] * .4, ta[1] * .5); M["tail1"] = M["tail0"] @ about((0, *self.tail[1]), ta[0], ta[1])
        for k, s, a in (("L", 1, er[2]), ("R", -1, er[3])): M["ear" + k] = M["head"] @ about(np.array(self.ears[0]) * [s, 1, 1], er[0] - abs(a) * .5, a)
        for leg, side, ph in (("hind", "L", 0.), ("fore", "L", .25), ("hind", "R", .5), ("fore", "R", .75)):
            J = [np.array(q, float) for q in getattr(self, leg)]; x = (self.xf if leg == "fore" else self.xh) * (1 if side == "L" else -1); q3 = np.array([J[3][0] + self.toe, 0.])
            if moving: tt = (t - ph) % 1; foot, tilt = self.planted(leg, tt, self.speed * self.period); u = max(0, (tt - self.duty) / (1 - self.duty)); bend = (-68 if leg == "fore" else 34) * math.sin(math.pi * min(1, u * 1.12) ** .85) ** 1.2 if 0 < u < .89 else 0.
            else: foot, tilt, bend = J[3] + [{"L": .03, "R": -.035}[side] * (1 if leg == "fore" else -1), 0], 0., 0.
            top = (tr @ [x, *J[0], 1])[1:3]; top = top + [self.reach * (foot[0] - J[3][0]) * (1 if leg == "fore" else .25), 0]; P = self.solve(leg, top, foot, bend); P.append(None); dx = (tr @ [x, *J[0], 1])[0] - x
            for i in range(4):
                if i < 3: a = math.atan2(*(P[i + 1] - P[i])[::-1]) - math.atan2(*(J[i + 1] - J[i])[::-1])
                else: a = math.radians(tilt)
                m = about((x, *J[i]), math.degrees(a)); m[:3, 3] += [dx * (1 - i / 3.), *(P[i] - J[i])]; M[f"{leg}{i}{side}"] = m
        return np.stack([M[k] for k in self.names])


def eased(v, c, r): return np.exp(-(((v - np.asarray(c)) / np.asarray(r)) ** 2).sum(1))
def mix(c, new, k): k = np.clip(k, 0, 1)[:, None]; return c * (1 - k) + np.asarray(new, float) * k


class Donkey(Beast):
    id = "donkey"; xf, xh, toe = .115, .118, .042; fore = ((.42, .80), (.28, .60), (.345, .345), (.345, .120)); hind = ((-.41, .87), (-.255, .60), (-.485, .405), (-.462, .125)); step_h = .055; cloth = True
    r = dict(shoulder=(.075, .15, .20), fore=(.060, .044, .034), thigh=(.090, .165, .235), stifle=(.075, .100, .125), hind=(.086, .058, .034), cannon=(.0235, .0265)); barrel = (((-.55, .95), (.36, .95)), ((-.40, .72), (.36, .68)), ((-.15, .62), (.25, .62)))
    nk = ((.46, .93), (.835, 1.275)); nose = (1.13, .93); tail = ((-.60, .985), (-.665, .78), (-.675, .36)); ears = ((.045, .835, 1.335), (.105, .775, 1.585)); eye = (.0735, .950, 1.212); mount = (0, .02, 1.055)
    def sculpt(self):
        F_ = S.Field((-.36, -.80, -.02), (.36, 1.26, 1.66), self.vox)
        F_.strap([(-.60, .93, .085, .085, .13), (-.50, .905, .165, .165, .20), (-.36, .875, .205, .215, .235), (-.15, .845, .218, .200, .265), (.05, .825, .228, .208, .280), (.22, .82, .212, .232, .262), (.36, .83, .172, .258, .205), (.47, .83, .135, .19, .165), (.55, .82, .085, .12, .12)], .01, power=2.1)
        F_.strap([(.34, .88, .115, .165, .20), (.48, .975, .092, .135, .175), (.62, 1.095, .073, .112, .145), (.75, 1.205, .063, .088, .115), (.835, 1.275, .058, .062, .085)], .07); self.legs(F_)
        F_.strap([(.845, 1.285, .056, .042, .080), (.910, 1.225, .074, .054, .112), (.980, 1.130, .066, .052, .100), (1.045, 1.040, .049, .044, .070), (1.105, .960, .043, .043, .052), (1.140, .918, .040, .034, .036)], .035)
        for s in (-1, 1):
            F_.ball((s * .046, .915, 1.150), (.026, .072, .082), (-38, 0, 0), k=.03); F_.chain([(s * .062, .99, 1.175, .010), (s * .045, 1.06, 1.06, .008)], k=.03); F_.ball((s * .030, 1.150, .950), (.022, .026, .028), k=.02); F_.ball((s * .036, 1.178, .952), (.010, .008, .017), (30, 0, s * 25), k=.008, mode="sub")
            ear(F_, (s * .045, .838, 1.330), (s * .108, .775, 1.590), .043, (s * .55, 1, .1), cup=.55, thick=.0095, k=.016)
        F_.ball((0, 1.128, .925), (.046, .044, .046), k=.02); self.eyes(F_, .0195)
        F_.fn((-.03, .42, 1.0), (.03, .90, 1.42), lambda X, Y, Z: np.maximum(np.abs(X) - .013, np.maximum(np.abs((Z - 1.06) - (Y - .44) * .82 - .012) - .072, np.abs(Y - .655) - .215)), k=.012)  # short upright mane
        F_.ball((0, .880, 1.322), (.017, .050, .022), (-35, 0, 0), k=.02); F_.ball((0, .33, 1.075), (.035, .13, .035), k=.05); F_.ball((0, -.56, .985), (.045, .07, .045), k=.04)
        F_.chain([(0, -.59, .985, .026), (0, -.645, .90, .021), (0, -.665, .74, .0165), (0, -.672, .60, .015)], k=.012); F_.ball((0, -.675, .46), (.028, .028, .16), k=.012); return F_
    def coat(self, v, n): return .0007 * S.fbm(np.stack([v[:, 0], v[:, 1] * .6, v[:, 2] * .25], 1), .012, 2, .5, 3)
    def paint(self, v, n):
        x, y, z = v.T; a = np.abs(x); c = np.tile([.205, .175, .145], (len(v), 1)) * (1 + .16 * S.fbm(v, .16, 3, .5, 8))[:, None]; pale = np.array([.50, .455, .39]); dark = np.array([.035, .027, .022])
        c = mix(c, pale, ss(.70, .60, z) * ss(.50, .56, z) * ss(-.45, -.30, y) * ss(.52, .40, y) * ss(.05, -.45, n[:, 2]) * .9); c = mix(c, [.30, .262, .215], ss(.62, .50, z) * .85); c = mix(c, pale, ss(.56, .40, z) * ss(.03, -.03, n[:, 0] * np.sign(x)) * .55); c = mix(c, pale, ss(1.045, 1.095, y + (.98 - z) * .4) * (z > .8)); c = mix(c, dark * 1.8, ss(.0045, .0015, np.abs(z - .912 + (y - 1.14) * .75)) * (y > 1.085) * (a > .008) * .8); c = mix(c, pale, sum(eased(v, (s * .07, .950, 1.212), (.05, .044, .036)) for s in (-1, 1)) * .95)
        c = mix(c, dark * 1.6, ss(.024, .010, a) * ss(-.60, -.55, y) * ss(.46, .36, y) * (z > .95) * .85); c = mix(c, dark * 1.6, ss(.030, .012, np.abs(y - .345 - .10 * (1.08 - z))) * ss(.80, .88, z) * (n[:, 0] ** 2 + n[:, 2] ** 2 > .4) * .8)  # stripe and shoulder cross
        crest = ss(.022, .014, a) * (z - 1.06 - (y - .44) * .82 > .006) * (y > .43) * (y < .93) * (z < 1.40); c = mix(c, dark, crest * .95); c = mix(c, dark, ss(.52, .44, z) * (y < -.60)); c = mix(c, dark, ss(1.50, 1.57, z) * .9); E = (z > 1.36) & (y < .87) & (a > .03); c = mix(c, [.40, .35, .29], E * ss(.0, .5, n[:, 1] + n[:, 0] * np.sign(x) * .4) * ss(1.54, 1.46, z) * .75)
        c = mix(c, [.075, .066, .060], ss(.066, .056, z)); eye = sum((np.linalg.norm(v - [s * (self.eye[0] - .006), *self.eye[1:]], axis=1) < .0215) for s in (-1, 1)); c = mix(c, [.010, .007, .006], eye); c = mix(c, [.03, .025, .022], sum(eased(v, (s * .036, 1.174, .952), (.010, .010, .014)) for s in (-1, 1)) * .9); return c * (1 - .30 * np.clip(self.cav, 0, 1))[:, None]


class Sheep(Beast):
    id = "sheep"; vox = .006; cloven = True; period = .84; speed = .72; duty = .63; nod = 2.0; graze = 40.; strands = .03; idle = 8.0; step_h = .035; hoof_r, hoof_h = .026, .036; xf, xh, toe = .078, .084, .022
    fore = ((.27, .47), (.195, .365), (.232, .205), (.232, .072)); hind = ((-.29, .52), (-.195, .37), (-.335, .245), (-.318, .078)); r = dict(shoulder=(.06, .10, .13), fore=(.040, .027, .0205), thigh=(.066, .11, .14), stifle=(.05, .06, .07), hind=(.048, .030, .0195), cannon=(.0145, .016))
    barrel = (((-.38, .55), (.30, .56)), ((-.30, .40), (.28, .40))); nk = ((.31, .57), (.525, .765)); nose = (.745, .62); tail = ((-.40, .55), (-.465, .42), (-.47, .30)); ears = ((.050, .548, .775), (.122, .570, .665)); eye = (.0455, .600, .752); mount = (0, 0, .68); fleece = .013
    def sculpt(self):
        F_ = S.Field((-.27, -.62, -.02), (.27, .84, .96), self.vox)
        F_.strap([(-.42, .49, .11, .12, .13), (-.30, .495, .170, .175, .175), (-.10, .480, .192, .190, .190), (.12, .475, .192, .190, .190), (.27, .49, .168, .185, .172), (.37, .51, .118, .13, .13)], .01, power=2.2)
        F_.strap([(.27, .545, .120, .125, .135), (.39, .635, .090, .095, .110), (.48, .725, .067, .070, .080), (.525, .770, .053, .048, .062)], .06); self.legs(F_)
        F_.strap([(.525, .785, .046, .036, .055), (.580, .757, .052, .045, .058), (.650, .702, .042, .043, .046), (.712, .645, .032, .033, .033), (.748, .614, .027, .025, .024)], .022)
        for s in (-1, 1): F_.ball((s * .028, .585, .712), (.018, .042, .040), (-38, 0, 0), k=.018); F_.ball((s * .015, .752, .628), (.012, .014, .014), k=.010); F_.ball((s * .017, .770, .630), (.0045, .005, .010), (30, 0, s * 30), k=.004, mode="sub"); ear(F_, (s * .046, .546, .778), (s * .125, .575, .660), .030, (s * .45, .9, -.1), cup=.35, thick=.0080, k=.010, blunt=.7)
        F_.ball((0, .742, .616), (.028, .024, .024), k=.012); self.eyes(F_, .0125)
        for s in (-1, 1): F_.ball((s * .048, -.455, .435), (.070, .052, .125), (8, 0, 0), k=.03)  # the fat tail hangs in two lobes
        F_.chain([(0, -.45, .36, .035), (0, -.480, .315, .020), (0, -.476, .285, .012)], k=.03); return F_
    def wool(self, v): y, z = v[:, 1], v[:, 2]; low = np.where(y > .05, ss(.300, .370, z), ss(.300, .400, z)); return low * ss(.545, .455, y + (z - .70) * .55)
    def coat(self, v, n):
        q = v / .030; g = np.floor(q); best = np.full(len(v), 9., np.float32); rg = np.random.default_rng(4); T = rg.random((64, 64, 64, 3))  # locks: distance to the nearest of scattered tufts
        for d in np.ndindex(3, 3, 3): c = g + np.array(d) - 1; i = c.astype(int) % 64; best = np.minimum(best, np.linalg.norm(q - c - T[i[:, 0], i[:, 1], i[:, 2]], axis=1))
        self.lock = best; return self.wool(v) * (self.fleece * (1.0 - best * 1.05) + .010 * S.fbm(v, .11, 2, .5, 6))
    def paint(self, v, n):
        x, y, z = v.T; w = self.wool(v); brown = np.array([.130, .062, .032]) * (1 + .15 * S.fbm(v, .05, 2, .5, 8))[:, None]; dirt = S.fbm(v, .13, 3, .5, 9) * .5 + .5; c = np.array([.60, .53, .42]) * (1 - .22 * dirt)[:, None] * (1.12 - .42 * np.clip(self.lock, 0, 1.2))[:, None]; c = mix(c, [.33, .25, .17], ss(.46, .30, z) * .6); c = brown * (1 - w[:, None]) + c * w[:, None]; c = mix(c, [.040, .022, .014], ss(.725, .765, y) * .8); c = mix(c, [.24, .135, .08], sum(eased(v, (s * .042, .600, .752), (.03, .030, .022)) for s in (-1, 1)) * .8)
        return self.finish(v, c)
    def finish(self, v, c):
        c = mix(c, [.05, .04, .035], ss(self.hoof_h * 1.05, self.hoof_h * .85, v[:, 2])); r = .0125; c = mix(c, [.012, .008, .006], sum((np.linalg.norm(v - [s * (self.eye[0] - .004), *self.eye[1:]], axis=1) < r * 1.1) for s in (-1, 1))); return c * (1 - .25 * np.clip(self.cav, 0, 1))[:, None]


class Goat(Sheep):
    """A black hill goat with hanging ears, hair to the knee and horns swept back."""
    id = "goat"; speed = .80; period = .88; graze = 0.; nod = 1.6; fleece = 0.; strands = .22; idle = 7.0
    fore = ((.28, .50), (.20, .39), (.240, .225), (.240, .078)); hind = ((-.31, .56), (-.21, .40), (-.355, .265), (-.336, .084)); barrel = (((-.40, .60), (.30, .60)), ((-.30, .45), (.28, .44))); nk = ((.33, .61), (.535, .855)); nose = (.765, .715); tail = ((-.42, .66), (-.475, .70), (-.51, .715)); ears = ((.047, .555, .868), (.105, .595, .715)); eye = (.0440, .612, .842); mount = (0, 0, .72)
    def sculpt(self):
        F_ = S.Field((-.25, -.64, -.02), (.25, .86, 1.14), self.vox)
        F_.strap([(-.42, .565, .085, .095, .12), (-.31, .565, .130, .140, .17), (-.10, .540, .152, .160, .20), (.12, .530, .152, .165, .20), (.28, .545, .125, .175, .18), (.38, .56, .090, .12, .13)], .01, power=2.0)
        F_.strap([(.29, .605, .085, .115, .140), (.40, .705, .064, .080, .105), (.49, .805, .052, .060, .078), (.535, .862, .046, .044, .060)], .05); self.legs(F_)
        F_.strap([(.535, .877, .044, .034, .054), (.592, .849, .050, .042, .058), (.662, .795, .040, .037, .046), (.728, .740, .031, .031, .033), (.766, .710, .026, .024, .024)], .022)
        for s in (-1, 1):
            F_.ball((s * .026, .595, .803), (.017, .040, .040), (-38, 0, 0), k=.018); F_.ball((s * .015, .770, .724), (.012, .014, .014), k=.010); F_.ball((s * .017, .788, .726), (.0045, .005, .010), (30, 0, s * 30), k=.004, mode="sub")
            ear(F_, (s * .043, .553, .872), (s * .108, .600, .708), .032, (s * .5, .9, 0), cup=.4, thick=.0080, k=.010, blunt=.7); F_.chain([(s * .022, .560, .905, .0170), (s * .032, .545, .965, .0150), (s * .052, .500, 1.020, .0125), (s * .082, .435, 1.045, .0090), (s * .112, .375, 1.035, .0045)], k=.008)
        F_.ball((0, .760, .710), (.027, .024, .024), k=.012); F_.chain([(0, .715, .690, .014), (0, .712, .635, .013), (0, .700, .580, .005)], k=.010); self.eyes(F_, .0125); F_.chain([(0, -.41, .655, .028), (0, -.465, .695, .022), (0, -.515, .715, .010)], k=.02); return F_
    def wool(self, v): y, z = v[:, 1], v[:, 2]; return ss(.27, .40, z) * ss(.60, .50, y + (z - .80) * .55)
    def coat(self, v, n): self.lock = np.abs(S.fbm(np.stack([v[:, 0] / .016, v[:, 1] / .016, v[:, 2] / .11], 1), 1., 2, .5, 5)); return self.wool(v) * (.016 * (.6 - self.lock * 1.5)) + .022 * self.wool(v) * ss(.52, .36, v[:, 2]) * ss(.27, .36, v[:, 2])
    def paint(self, v, n):
        x, y, z = v.T; c = np.array([.030, .022, .018]) * (1 + .9 * np.clip(self.lock, 0, 1) + .2 * S.fbm(v, .1, 2, .5, 8))[:, None]; tan = [.15, .085, .045]; c = mix(c, tan, ss(.30, .20, z) * .55 + ss(.68, .74, y) * (z > .6) * .8 + (z < .87) * (y > .55) * (np.abs(x) > .056) * .55); horn = (z > .915) & (y < .60) | (z > .985); c = mix(c, [.19, .155, .115], horn * (1. - .3 * np.sin((y + z) * 400) ** 2)); return self.finish(v, c)


CAST = {c.id: c for c in (Donkey, Sheep, Goat)}


# ---------------------------------------------------------------- pictures to check the shape
def turned(v): return np.stack([-v[:, 0], -v[:, 1], v[:, 2]], 1)


def look(b, out):
    import people_lib as P; from PIL import Image
    L, H = np.ptp(b.v[:, 1]), b.v[:, 2].max(); c = (0, -(b.v[:, 1].max() + b.v[:, 1].min()) / 2, H * .47); ims = []; far = max(L, H) * 2.4; w, h = 460, 400
    def shot(v, d, tgt=c, fov=30): n = f"{out}_{len(ims)}.png"; P.quick(n, [(turned(v), b.f, b.col * 1.5)], np.asarray(tgt) + np.asarray(d, float) / np.linalg.norm(d) * (far if tgt is c else far * .55), tgt, fov=fov, w=w, h=h); ims.append(n)
    for d in ((1, 0, .1), (.6, -1, .25), (0, -1, .12), (-.5, 1, .35)): shot(b.v, d)
    e = turned(np.array([[0, b.eye[1], b.eye[2]]]))[0]
    for d in ((1, -.15, .05), (.5, -1, .1), (0, -1, .1), (.8, -.6, .5)): shot(b.v, d, e, 26)
    for i in range(8): shot(F.deform(b.v, b.W, b.mats(i / 8)), (1, -.12, .08))
    for i in range(4): shot(F.deform(b.v, b.W, b.mats(i / 4, False)), (.9, -.5, .15))
    W = Image.new("RGB", (w * 4, h * 5)); [W.paste(Image.open(q).convert("RGB").resize((w, h)), (w * (k % 4), h * (k // 4))) for k, q in enumerate(ims)]; W.save(out + ".jpg", quality=88); [pathlib.Path(q).unlink() for q in ims]; print(f"legs fall short by {max(0, b.short) * 1000:.0f} mm at worst")


# ---------------------------------------------------------------- light copies for the page
SIZE = 1024; AXES = {"side": (1, 2), "top": (1, 0), "under": (1, 0), "front": (0, 2), "back": (0, 2)}


def facing(n):
    """Which way a face looks, as an index into AXES."""
    k = np.stack([np.abs(n[:, 0]) * 1.2, n[:, 2], -n[:, 2], n[:, 1], -n[:, 1]], 1); return k.argmax(1)


def atlas(b):
    """Flat pictures of the hide from five sides, body and head apart, because the head is seen from close by. Left and right share theirs."""
    from PIL import Image
    head = b.v[:, 1] > b.nk[1][0] - .01; w = facing(b.n); P, rects = {}, []
    for h in (0, 1):
        for i, (k, (p, q)) in enumerate(AXES.items()):
            m = (head == bool(h)) & (w == i)
            if m.sum() < 30: continue
            lo = b.v[m][:, [p, q]].min(0) - .012; hi = b.v[m][:, [p, q]].max(0) + .012; P[h, i] = dict(lo=lo, hi=hi, axes=(p, q), grow=2.0 if h else 1.0)
    def pack(s):
        x = y = tall = 0; out = {}
        for k, r in sorted(P.items(), key=lambda t: -(t[1]["hi"] - t[1]["lo"])[1] * t[1]["grow"]):
            a, c = (np.ceil((r["hi"] - r["lo"]) * s * r["grow"]).astype(int) + 4)
            if x + a > SIZE: x, y, tall = 0, y + tall, 0
            if a > SIZE or y + c > SIZE: return None
            out[k] = (x + 2, y + 2, s * r["grow"]); x += a; tall = max(tall, c)
        return out
    s = 900.
    while (at := pack(s)) is None: s *= .985
    im = np.ones((SIZE, SIZE, 3), np.float32) * b.col.mean(0); rg = np.random.default_rng(7); body = b.col * (.72 + .28 * np.clip((b.n * b.n0).sum(1), 0, 1) ** 2)[:, None]
    for k, r in P.items():
        x, y, q = at[k]; r.update(x=x, y=y, s=q); W, H = np.ceil((r["hi"] - r["lo"]) * q).astype(int); d = b.n @ np.array([[1, 0, 0], [0, 0, 1], [0, 0, -1], [0, 1, 0], [0, -1, 0]][k[1]], float); m = (head == bool(k[0])) & (d > .15) if k[1] else (head == bool(k[0])) & (b.n[:, 0] > .15)
        gx, gy = np.meshgrid((np.arange(-2, W + 2) + .5) / q + r["lo"][0], (np.arange(-2, H + 2) + .5) / q + r["lo"][1]); t = cKDTree(b.v[m][:, r["axes"]]); dist, j = t.query(np.stack([gx.ravel(), gy.ravel()], 1), k=10); near = b.v[m] @ np.array([[1, 0, 0], [0, 0, 1], [0, 0, -1], [0, 1, 0], [0, -1, 0]][k[1]], float); near = near[j]; w4 = np.exp((near - near.max(1, keepdims=True)) / .012) / np.maximum(dist, 5e-4) ** 2;  # what lies behind, such as a hoof under the back, must not show through
        w4 /= w4.sum(1, keepdims=True); c = np.einsum("ij,ijk->ik", w4, body[m][j]).reshape(H + 4, W + 4, 3)
        hair = rg.normal(size=(H + 4, W + 4)); hair = sum(np.roll(hair, i, 0) for i in range(7)) / 7 ** .5 if k[1] in (0, 3, 4) else sum(np.roll(hair, i, 1) for i in range(7)) / 7 ** .5; c = c * np.exp(b.strands * hair)[..., None]; y1 = SIZE - y; im[y1 - H - 2:y1 + 2, x - 2:x + W + 2] = c[::-1][-(y1 + 2 - max(0, y1 - H - 2)):]
    srgb = np.where(im <= .0031308, im * 12.92, 1.055 * np.clip(im, 1e-6, None) ** (1 / 2.4) - .055); b.at = P; return Image.fromarray((np.clip(srgb, 0, 1) * 255).astype(np.uint8)), s


def web(b):
    import build_crowd as C; from mathutils.bvhtree import BVHTree; from mathutils import Vector
    out = core.ROOT.parent / "public/assets/crowd"; mid = (b.v[:, 1].max() + b.v[:, 1].min()) / 2; pic, s = atlas(b); pic.save(out / f"{b.id}.jpg", quality=86, optimize=True); high = cKDTree(b.v); tall = float(b.v[:, 2].max()); page = lambda a: np.stack([-a[..., 0], a[..., 2], a[..., 1]], -1)
    def low(f, n):
        x, t, _ = C.thin(b.v, f, np.zeros(f.shape + (2,)), n)
        for s_ in (x[:, 0] > 0, x[:, 0] <= 0):  # few triangles cut the hooves off: the lowest points of each leg go back to the ground
            for e in (x[:, 1] > mid, x[:, 1] <= mid):
                m = s_ & e & (x[:, 2] < .35)
                if m.sum() and x[m, 2].min() > .004: x[m & (x[:, 2] < x[m, 2].min() + .05), 2] = 0
        N = S.normals(x, t); _, j = high.query(x, k=12); good = (b.n[j] * N[:, None]).sum(2) > .2; j = j[np.arange(len(x)), good.argmax(1)]; return x, t, j
    def coat(n):
        """Triangles of the hide with their places on the picture; points on a border between two pictures are doubled."""
        x, t, j = low(b.f, n); fn = np.cross(x[t[:, 1]] - x[t[:, 0]], x[t[:, 2]] - x[t[:, 0]]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12; w = facing(fn); hd = (x[t][:, :, 1].mean(1) > b.nk[1][0] - .01).astype(int); T, U, V = [], [], []; k0 = 0
        for h in (0, 1):
            for i in range(5):
                m = (w == i) & (hd == h)
                if not m.any(): continue
                r = b.at.get((h, i)) or b.at.get((0, i)); q = np.unique(t[m]); back = np.full(len(x), -1); back[q] = np.arange(len(q)) + k0; T.append(back[t[m]]); uv = (np.clip(x[q][:, r["axes"]], r["lo"], r["hi"]) - r["lo"]) * r["s"] / SIZE + np.array([r["x"], r["y"]]) / SIZE; uv[:, 1] = 1 - uv[:, 1]; U.append(uv); V.append(q); k0 += len(q)
        q = np.concatenate(V); return dict(x=x[q], j=j[q], t=np.concatenate(T), uv=np.concatenate(U), part=np.full(k0, HIDE, np.uint8))
    def blanket(n):
        c = b.v[b.f].mean(1); g = b.n[b.f].mean(1); m = (np.abs(c[:, 1] - b.mount[1]) < .25) & (c[:, 2] > .69 + .02 * np.sin(c[:, 1] * 40)) & (g[:, 2] > -.35); x, t, j = low(b.f[m], n); return dict(x=x + b.n[j] * .002, j=j, t=t, uv=np.stack([x[:, 1], x[:, 2] + np.abs(x[:, 0])], 1), part=np.full(len(x), CLOTH, np.uint8))
    levels = []
    for n in (4600, 1500, 600):
        q = [coat(n)] + ([blanket(n // 9)] if b.cloth else []); k = np.cumsum([0] + [len(a["x"]) for a in q]); L = {a: np.concatenate([c[a] for c in q]) for a in ("x", "j", "uv", "part")}; L["t"] = np.concatenate([c["t"] + i for c, i in zip(q, k)]); L["n"], L["W"] = b.n[L["j"]], b.W[L["j"]]
        rays = np.random.default_rng(1).normal(size=(20, 3)); rays /= np.linalg.norm(rays, axis=1)[:, None]; rays[:, 2] = np.abs(rays[:, 2]) * .9 + .1; tree = BVHTree.FromPolygons(L["x"].tolist(), L["t"].tolist()); ao = []
        for x, m in zip(L["x"], L["n"]):
            a = Vector(x + m * .010); d = [(r @ m, r) for r in rays if r @ m > .05]; ao.append(sum(q * (tree.ray_cast(a, Vector(r), .6)[0] is None) for q, r in d) / max(sum(q for q, _ in d), 1e-6))
        L["ao"] = np.array(ao); levels.append(L)
    ix = out / "index.json"; index = json.loads(ix.read_text())
    for name, moving in ((b.id, True), (f"{b.id}_rest", False)):
        blob = bytearray(); lods = []; M = [b.mats(k / FRAMES, moving) for k in range(FRAMES)]
        def put(a): at = len(blob); blob.extend(np.ascontiguousarray(a).tobytes()); blob.extend(b"\0" * (-len(blob) % 4)); return at
        for L in levels:
            X = np.stack([F.deform(L["x"], L["W"], m) for m in M]); N = np.stack([F.deform(L["x"] + L["n"] * .01, L["W"], m) for m in M]) - X; N /= np.linalg.norm(N, axis=2, keepdims=True); Y = page(X - [0, mid, 0]) - [0, LIFT, 0]; assert np.abs(Y).max() < SCALE * 32767, f"a point lies outside the stored range: {np.abs(Y).max():.2f} m"
            lods.append(dict(points=len(L["x"]), triangles=len(L["t"]), index=put(L["t"].astype(np.uint16)), uv=put(L["uv"].astype(np.float32)), part=put(L["part"]), shade=put(np.clip(np.round(L["ao"] * 255), 0, 255).astype(np.uint8)), path=put(np.concatenate([np.round(Y / SCALE).astype(np.int16), C.octa(page(N))[..., None]], -1))))
        at = lambda bone, p: [[round(float(q), 4) for q in page((m[b.names.index(bone)] @ [*p, 1])[:3] - [0, mid, 0])] for m in M]
        (out / f"{name}.bin").write_bytes(blob); e = dict(id=name, animal=True, skin=b.id, stands=not moving, speed=b.speed if moving else 0., period=b.period if moving else b.idle, height=round(tall, 3), length=round(float(np.ptp(b.v[:, 1])), 3), mount=at("trunk", b.mount), muzzle=at("head", (0, *b.nose)), lods=lods)
        index["people"] = sorted([q for q in index["people"] if q["id"] != name] + [e], key=lambda q: q["id"]); print(name, len(blob) // 1024, "KB", [(l["points"], l["triangles"]) for l in lods], f"{s:.0f} pixels a metre", flush=True)
    ix.write_text(json.dumps(index, indent=1))


if __name__ == "__main__":
    b = CAST[sys.argv[1]]().build(); jobs = sys.argv[2:]
    if "look" in jobs: look(b, jobs[jobs.index("look") + 1])
    if "web" in jobs: web(b)
