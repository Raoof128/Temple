"""A walk for the people of the city: one looping cycle posed on the Person of people_lib.

The planted foot never slides: its path is laid on the ground first and the legs are solved to it. The figure walks on the spot, facing -Y;
moving it forward by `speed` metres a second makes the planted foot stand still. Phase 0 is the left heel landing.
"""
import math
import numpy as np
import people_lib as P

STANCE = .61  # share of the cycle one foot is on the ground


def rx(deg): a = math.radians(deg); c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def rz(deg): a = math.radians(deg); c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def loop(t, keys):
    """Smooth closed curve through (phase, value) keys."""
    from scipy.interpolate import PchipInterpolator
    x, y = np.array(keys, float).T; x = np.concatenate([x - 1, x, x + 1]); return float(PchipInterpolator(x, np.tile(y, 3))(t % 1.0))


class Gait:
    """speed in m/s, period in seconds for two steps, width between the feet, and how the upper body carries itself."""
    def __init__(self, p, speed=1.15, period=1.12, width=.085, toe_out=5, lean=3, arm=1.0, bob=.017, sway=.018, crouch=.027, sole=.009):
        self.p, self.speed, self.period, self.toe_out, self.lean, self.arm, self.bob, self.sway, self.crouch, self.sole = p, speed, period, toe_out, lean, arm, bob, sway, crouch, sole
        self.stride = speed * period; p.pose({}); self.foot = {}
        for s, k in (("L", 1), ("R", -1)):
            a = p.joint(f"foot.{s}"); ball = p.joint(f"toe3-1.{s}"); v = p.v0[:P.NBODY]; w = p.W[:P.NBODY, p.ix[f"foot.{s}"]] > .5; heel = v[w][v[w][:, 1].argmax()]
            self.foot[s] = dict(x=width * k, ankle=a, ball=np.array([a[0], ball[1], 0.]) - a, heel=np.array([a[0], heel[1] - .012, 0.]) - a)
        self.hip = p.joint("upperleg01.L")[2]

    def pitch(self, t): return loop(t, [(0, -17), (.07, 0), (.32, 0), (.45, 13), (STANCE, 52), (.70, 34), (.80, 0), (.94, -18)])

    def ankle(self, s, t):
        """Ankle and downward pitch of the foot at phase t of that leg."""
        f = self.foot[s]; k = 1 if s == "L" else -1; yaw = rz(self.toe_out * k); t = t % 1.0
        def planted(t):
            q = self.pitch(t); y0 = -.262 * self.stride + self.stride * t  # carried back at walking speed, from ahead of the hips to behind them
            piv = f["heel"] if q < 0 else f["ball"]; return np.array([f["x"], y0, self.sole]) - yaw @ rx(q) @ piv + yaw @ piv * [1, 1, 0]
        if t <= STANCE: return planted(t), self.pitch(t)
        a, b = planted(STANCE), planted(0.0); u = (t - STANCE) / (1 - STANCE); e = 1e-3; h = 1 - STANCE; va, vb = (a - planted(STANCE - e)) / e * h, (planted(e) - b) / e * h
        c = a * (2 * u ** 3 - 3 * u ** 2 + 1) + va * (u ** 3 - 2 * u ** 2 + u) + b * (3 * u ** 2 - 2 * u ** 3) + vb * (u ** 3 - u ** 2); q = self.pitch(t); low = min((yaw @ rx(q) @ f[n])[2] for n in ("ball", "heel")); c[2] = max(c[2], self.sole + .014 * math.sin(math.pi * u) - low); return c, q

    def set(self, t):
        p, w = self.p, 2 * math.pi; list_ = 3.5 * math.cos(w * (t - .13)); yaw = 5 * math.cos(w * t); back = -1.5 * yaw
        A = self.arm; sw = {"L": -math.cos(w * (t - .03)), "R": math.cos(w * (t - .03))}
        P_ = {"root": [("x", self.lean * .4), ("y", list_), ("z", -yaw)], "spine04": [("y", -list_ * .5), ("z", -back * .35)], "spine02": [("y", -list_ * .5), ("z", -back * .4), ("x", self.lean * .6)], "spine01": [("z", -back * .25)], "neck01": [("x", 4), ("z", (yaw + back) * .5)], "head": [("x", -self.lean * .5 - 1 + .8 * math.cos(2 * w * t)), ("z", (yaw + back) * .5)]}
        z = -self.crouch + self.bob * -math.cos(2 * w * (t - .06)); p.pose(P_, np.array([self.sway * math.sin(w * (t - .06)), .015, z + self.sole]))
        for s, k in (("L", 1), ("R", -1)):
            c, q = self.ankle(s, t + (0 if s == "L" else .5)); p.reach(s, c, (.10 * k, -1, 0), chain=("upperleg01", "lowerleg01", "foot")); i = p.ix[f"foot.{s}"]; p.turn(f"foot.{s}", rz(self.toe_out * k) @ rx(q) @ p.R[i].T)
            if q > 0:
                for j in range(1, 6): n = f"toe{j}-1.{s}"; p.turn(n, rz(self.toe_out * k) @ rx(-min(q, 42)) @ rz(-self.toe_out * k))
            h = p.joint(f"upperarm01.{s}"); f = math.radians(A * (4 + 21 * sw[s])); L1 = np.linalg.norm(p.joint(f"lowerarm01.{s}") - h); L2 = np.linalg.norm(p.joint(f"wrist.{s}") - p.joint(f"lowerarm01.{s}")); e = h + L1 * np.array([.20 * k, -math.sin(f), -math.cos(f)]) / math.hypot(1, .20); g = f + math.radians(16 + 13 * max(0, sw[s]) * A)
            p.reach(s, e + L2 * np.array([-.02 * k, -math.sin(g), -math.cos(g)]), (.35 * k, 1, -.2)); p.orient(f"wrist.{s}", (-.02 * k, -math.sin(g + .12), -math.cos(g + .12)), (-1 * k, .25, 0)); p.curl(s, [(20, 28, 14), (26, 34, 18), (32, 38, 20), (38, 40, 22)], thumb=(12, 16, 18), thumb_in=6, spread=2)
        return p.state()


class Stand(Gait):
    """Someone who stays in one place: weight on one leg, breathing, looking about, and talking with a hand or holding both hands at the belt."""
    def __init__(self, p, period=6.0, talk=1.0, side="R", width=.10, turn=6): super().__init__(p, speed=0.0, period=period, width=width, toe_out=9); self.talk, self.side, self.turn = talk, side, turn

    def set(self, t):
        p, w = self.p, 2 * math.pi; s1, c1, s2 = math.sin(w * t), math.cos(w * t), math.sin(2 * w * t + .7); k0 = 1 if self.side == "L" else -1; rest = "R" if self.side == "L" else "L"; m = self.p.spec.get("metres", 1.7) / 1.7 if hasattr(self.p, "spec") else 1.0
        hip = .022 * -k0 + .008 * s1; P_ = {"root": [("y", 2.2 * k0), ("z", 1.5 * s1)], "spine04": [("y", -1.6 * k0)], "spine02": [("x", 1.0 + .5 * s2), ("y", -1.0 * k0), ("z", self.turn * .3 * c1)], "spine01": [("x", .5 * s2)], "neck01": [("x", 3), ("z", self.turn * .5 * c1)], "head": [("x", 1.5 * self.talk * s2 + 1), ("y", 2.0 * s1), ("z", self.turn * c1)]}
        p.pose(P_, np.array([hip, .0, -.012 + self.sole]))
        for s, k in (("L", 1), ("R", -1)):
            yaw = rz(self.toe_out * k); c = self.foot[s]["ankle"] * [0, 0, 1] + [self.foot[s]["x"], .045 if s == self.side else -.02, self.sole]; p.reach(s, c, (.16 * k, -1, 0), chain=("upperleg01", "lowerleg01", "foot")); i = p.ix[f"foot.{s}"]; p.turn(f"foot.{s}", yaw @ p.R[i].T)
        chest = p.joint("spine02")
        for s, k in (("L", 1), ("R", -1)):
            if s == rest or not self.talk: x = np.array([.075 * k, -.235, -.11 + .004 * s2]) if not self.talk else np.array([.115 * k, -.215, -.13 + .004 * s2]); d, n = (-.8 * k, -.45, .05), (0, .55, -.8)  # at the belt
            else: x = np.array([(.185 + .035 * c1) * k, -.33 - .035 * s2, .02 + .055 * max(-.4, math.sin(2 * w * t))]); d, n = (-.15 * k, -.8, .45 + .2 * s2), (-.35 * k, .35, .85)  # an open hand, palm up, that makes the point
            h = p.joint(f"upperarm01.{s}"); at = np.array([h[0] * .35, h[1], chest[2]]) + x * m; p.reach(s, at, (.55 * k, .8, -.6)); p.orient(f"wrist.{s}", d, n); p.curl(s, [(14, 20, 10), (18, 24, 12), (22, 28, 14), (26, 30, 16)], thumb=(8, 12, 14), thumb_in=4, spread=5)
        return p.state()


def report(g, n=48):
    """Angles against the usual range for a walking adult, and how far the planted foot slides."""
    p = g.p; hip, knee, slide, miss = [], [], [], []
    for i in range(n):
        t = i / n; g.set(t); a, b, c = (p.joint(f"{q}.L") for q in ("upperleg01", "lowerleg01", "foot")); th, sh = b - a, c - b; hip.append(math.degrees(math.atan2(-th[1], -th[2]))); knee.append(math.degrees(math.acos(np.clip(P.unit(th) @ P.unit(sh), -1, 1)))); miss.append(np.linalg.norm(c - g.ankle("L", t)[0]))
        if .09 < t < .32: slide.append(c[1] - g.speed * g.period * t)
    print(f"stride {g.stride:.2f} m, {120 / g.period:.0f} steps a minute | hip {min(hip):.0f}..{max(hip):.0f} (walkers: about -10..30) | knee {min(knee):.0f}..{max(knee):.0f} (about 5..60) | planted foot slides {np.ptp(slide) * 1000:.1f} mm | leg falls short {max(miss) * 1000:.1f} mm")


if __name__ == "__main__":
    import sys; from PIL import Image
    out = sys.argv[1]; p = P.Person(dict(sex=1, age=.55, muscle=.5, weight=.45, height=.5, metres=1.70, warp=P.soften_chest)); g = Gait(p); report(g); f = P.base()["f"]; ims = []
    for i in range(8):
        g.set(i / 8); v = p.deform(p.v0)[:P.NBODY]
        for j, pos in enumerate(((3.6, 0, .95), (0, -3.6, .95))): n = f"{out}_{i}_{j}.png"; P.quick(n, [(v, f, (.62, .45, .35))], pos, (0, 0, .88), fov=30, w=300, h=430); ims.append(n)
    W = Image.new("RGB", (2400, 860)); [W.paste(Image.open(n).convert("RGB").resize((300, 430)), (300 * (k // 2), 430 * (k % 2))) for k, n in enumerate(ims)]; W.save(out + ".jpg", quality=88)
