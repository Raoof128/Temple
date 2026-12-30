"""Carved and gilded wall friezes and door panels (1 Kings 6:18, 29-35): cherubim, palm trees, open flowers and buds."""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Matrix, Vector
import core, sculpt_lib as S

RES = .0105; W, FIG, BAND = 2.5, 5.6, 1.5       # width of one bay, height of a figure row with its borders, height of a flower band
sin, cos, pi = math.sin, math.cos, math.pi


def cord(c, y, r, level, pitch, hand=1):
    """Twisted cord moulding across the full width. The pitch divides the bay, so neighbours join."""
    s = (slice(max(0, int((y - r) / c.res) - 1), int((y + r) / c.res) + 3), slice(None)); X, Y = c.X[s], c.Y[s]; v = (Y - y) / r; m = np.abs(v) < 1; h = level + r * .85 * np.sqrt(np.clip(1 - v * v, 0, 1)); k = np.mod((X + c.w / 2) / pitch + hand * v * .42, 1) - .5; h = h - r * .42 * np.exp(-(np.abs(np.abs(k) - .5) / .13) ** 2); c.H[s] = np.where(m, np.maximum(c.H[s], h), c.H[s]); c.mask[s] = np.maximum(c.mask[s], m)


def fillet(c, y0, y1, level):
    s = (slice(max(0, int(y0 / c.res) - 1), int(y1 / c.res) + 3), slice(None)); Y = c.Y[s]; a = S.smoothstep(y0 - .004, y0 + .018, Y) * S.smoothstep(y1 + .004, y1 - .018, Y); c.H[s] = c.H[s] * (1 - a) + level * a; c.mask[s] = np.maximum(c.mask[s], a)


def borders(c, lo=.30, seed=0):
    """Rails of a figure row: flat fillet, twisted cord, a line of buds, fillet."""
    for y, up in ((0, 1), (c.h, -1)):
        q = lambda a, b: tuple(sorted((y + up * a, y + up * b)))
        fillet(c, *q(.0, .055), .075); cord(c, y + up * .098, .040, .030, .1, up); fillet(c, *q(.142, .165), .060)
        n = 20
        for i in range(n):
            x = -c.w / 2 + (i + .5) * c.w / n; c.stroke([(x, y + up * .185, .010), (x, y + up * .215, .034), (x, y + up * .25, .036), (x, y + up * .283, .008)], .024, .034, lambda u, v, r: -.006 * np.exp(-((v - .0) / .14) ** 2), n=8)
        fillet(c, *q(.292, .315), .050)


# ---------------------------------------------------------------- palm tree
def palm(kind=0, seed=1, h=FIG, w=W, plain=False, res=RES):
    c = S.Carving(w, h, res, .02, seed); r = np.random.default_rng(seed); j = lambda s: float(r.normal(0, s))
    if not plain: borders(c)
    y0 = .32 if not plain else .04; top = h - (.36 if not plain else .06); H = top - y0; k = H / 4.92; T = lambda x, y: (x * k * min(1, w / 2.5 / k * 1.0), y0 + y * k)
    def st(pts, *a, **kw): return c.stroke([(*T(x, y), q * k) for x, y, q in pts], *a, **kw)
    # mound and side shoots at the foot
    for s in (-1, 1):
        for i, (dx, hh) in enumerate(((.62, .30), (.40, .46), (.20, .58))): st([(s * .05, .03, .045), (s * dx * .55, hh * .35, .055), (s * dx, hh * .85, .040), (s * (dx + .13), hh, .014)], .03 + i * .012, .035, lambda u, v, q: -.008 * np.exp(-(v / .16) ** 2))
    for i in range(3): st([(-.52 + i * .15, .02 + i * .045, .045), (0, .075 + i * .05, .05), (.52 - i * .15, .02 + i * .045, .045)], .045 + i * .012, .025)
    # trunk: overlapping leaf bases, each a little shield, hand-spaced
    st([(0, .10, .200), (j(.01), .8, .165), (j(.012), 1.7, .145), (0, 2.75, .150)], .045, .060); rows = 15
    for i in range(rows):
        y = 2.72 - i * (2.56 / rows) + j(.008); hw = .145 + .055 * (1 - y / 2.8) ** 1.6
        for s, x in (((0, 0.0),) if i % 2 else ((-1, -hw * .56), (1, hw * .56))):
            ww = hw * (.62 if i % 2 else .50); st([(x + j(.004), y - .03, ww * .95), (x * 1.04, y + .085, ww * .80), (x * 1.12, y + .20 + j(.008), ww * .22)], .078 + .012 * (1 - abs(x) / hw) + i * .0006, .030, lambda u, v, q: -.010 * np.exp(-(v / .12) ** 2) * (u < .9) + .010 * u, flat=.3)
    # collar
    for i, y in enumerate((2.76, 2.83, 2.90)): st([(-.20 - .02 * i, y + .015, .030), (0, y - .012, .034), (.20 + .02 * i, y + .015, .030)], .085, .036)
    # date clusters hang below the volutes on curved stalks
    for s in (-1, 1):
        cx, cy = s * (.50 + j(.015)), 2.28 + j(.03); st([(s * .16, 2.86, .022), (s * .36, 2.88, .020), (s * .49, 2.72, .018), (cx, cy + .26, .015)], .05, .030)
        for a, b in ((0, .24), (-.06, .16), (.07, .15), (-.10, .06), (0, .08), (.11, .05), (-.055, -.02), (.06, -.03), (0, -.10), (-.11, -.05), (.115, -.06), (-.06, -.14), (.05, -.16), (0, -.23)): p = T(cx + a * (1 + abs(b)) * s, cy + b); c.stroke([(p[0], p[1] + .022 * k, .034 * k), (p[0] + j(.004), p[1] - .022 * k, .036 * k)], .048 + .012 * r.random(), .046, lambda u, v, q: -.004 * np.exp(-((u - .95) / .1) ** 2), n=4)
    # the pair of great volutes of the Proto-Aeolic capital, each a banded scroll with an eye
    for s in (-1, 1):
        pts = []
        for i in range(30):
            t = i / 29; a = pi * .62 - t * 2 * pi * 1.32; R = .335 * (1 - t) ** .80 + .045; pts.append((s * (.475 + cos(a) * R * 1.02), 3.12 + sin(a) * R, .078 * (1 - t * .55)))
        pts = [(s * .045, 2.93, .075), (s * .085, 3.12, .080), (s * .165, 3.32, .082)] + pts[2:]
        st(pts, .070, .050, lambda u, v, q: -.016 * np.exp(-((np.abs(v) - .40) / .13) ** 2) + .006 * np.exp(-(v / .2) ** 2), n=110, flat=.45); p = T(s * .475, 3.12); c.dot(p[0], p[1], .062 * k, .105, .030)
    c.shape([T(-.10, 2.96), T(.10, 2.96), T(.055, 3.22), T(0, 3.40), T(-.055, 3.22)], .085, .030, .05, detail=lambda x, y, d: -.012 * np.exp(-((d - .030) / .008) ** 2), n=3)       # drop between them
    # crown
    if kind == 0:                                       # arching pinnate fronds, back ones first
        n = 11; order = sorted(range(n), key=lambda i: -abs(i - (n - 1) / 2)); tips = []
        for o, i in enumerate(order):
            u = (i / (n - 1)) * 2 - 1; a = u * 1.95 + j(.02); L = (1.42 - .38 * abs(u) ** 1.5) * (1 + j(.02)); bx, by = sin(a), cos(a); droop = .34 * abs(u) ** 1.2 + .05; p = [(0 + .05 * u, 3.42), (bx * L * .38 + .04 * u, 3.42 + by * L * .42 + .10 * abs(u)), (bx * L * .74, 3.42 + by * L * .80 + .10 * abs(u) - droop * .25), (bx * L * .98, 3.42 + by * L - droop)]
            p = [(max(-1.17, min(1.17, x)), min(4.88, y)) for x, y in p]
            frond(c, [T(*q) for q in p], .145 * k * (1 - .12 * abs(u)), .042 + .0065 * o, r)
        for s, x, y in ((-1, -.07, 3.45), (1, .07, 3.45), (0, 0, 3.52)): st([(x, y - .10, .07), (x * 1.3, y + .06, .062), (x * 1.8, y + .20, .012)], .125, .028, lambda u, v, q: -.008 * np.exp(-(v / .16) ** 2))
    else:                                               # palmette of long lobes with curled ends
        n = 13; order = sorted(range(n), key=lambda i: -abs(i - (n - 1) / 2))
        for o, i in enumerate(order):
            u = (i / (n - 1)) * 2 - 1; a = u * 1.83 + j(.012); L = (1.36 - .46 * abs(u) ** 1.4) * (1 + j(.012)); d = np.array([sin(a), cos(a)]); q = np.array([cos(a), -sin(a)]) * (1 if u > 0 else -1); b = np.array([.03 * u, 3.44]); f = lambda t, o_: b + d * L * t + q * o_
            st([(*f(.10, 0), .026), (*f(.45, -.015 * abs(u)), .052), (*f(.80, .01 * abs(u)), .086), (*f(.94, .05 * abs(u)), .078)], .045 + .0055 * o, .046, lambda t, v, w_: -.018 * np.exp(-((np.abs(v) - .62) / .11) ** 2) * (t < .93) + .006 * np.exp(-(v / .14) ** 2), flat=.25)
        for i, R in enumerate((.17, .10)): p = T(0, 3.44); c.dot(p[0], p[1], R * k, .100 + i * .018, .030)
    return c.finish()


def frond(c, p, w, level, r):
    """A palm frond: ribs of leaflets either side of a stem."""
    P = S.catmull(np.array(p), 40); L = np.hypot(*np.diff(P, axis=0).T).sum(); wid = [w * v for v in (.30, .70, .92, 1.0, .95, .80, .52, .20)]; pts = [(*P[int(i * 39 / 7)], wid[i]) for i in range(8)]; ph = r.random()
    def det(u, v, q):
        a = np.abs(v); s = np.mod((u * L - a * q * .85) / .056 + ph, 1); leaf = np.abs(s - .5) * 2; return -.020 * S.smoothstep(.62, 1.0, leaf) * S.smoothstep(.10, .24, a) + .013 * np.exp(-(a / .10) ** 2) - .008 * a + .004 * (.5 - s) * (a > .12)
    c.stroke(pts, level, .026, det, flat=.55, n=48)


# ---------------------------------------------------------------- open flowers and buds
def flower(c, x, y, R, level=.02, petals=8, seed=0, bezel=.0, turn=0.0, squash=1.0):
    r = np.random.default_rng(seed); st = lambda pts, *a, **k: c.stroke([(x + p[0], y + p[1] * squash, p[2]) for p in pts], *a, **k)
    for i in range(petals):                             # sepals between the petals
        a = (i + .5) / petals * 2 * pi + turn; d = np.array([sin(a), cos(a)]); st([(*d * R * .35, R * .10), (*d * R * .70, R * .115), (*d * R * .97, R * .02)], level + .010, .030, lambda u, v, q: -.008 * np.exp(-(v / .15) ** 2))
    for i in range(petals):
        a = i / petals * 2 * pi + turn + r.normal(0, .025); d = np.array([sin(a), cos(a)]); e = R * (1 + r.normal(0, .015)); st([(*d * R * .22, R * .10), (*d * R * .50, R * .19), (*d * e * .76, R * .235), (*d * (e * .975 - R * .15), R * .15)], level + .026 + .003 * (i % 2), .048, lambda u, v, q: -.016 * np.exp(-((np.abs(v)) / .22) ** 2) * S.smoothstep(1.0, .5, u) + .008 * np.exp(-((np.abs(v) - .82) / .12) ** 2) - .012 * S.smoothstep(.35, .0, u) + .0025 * np.cos(v * 16) * S.smoothstep(.25, .6, u), flat=.15)
    if bezel:
        c.dot(x, y, R * .30, level + .050, .035)
        for i in range(16): a = i / 16 * 2 * pi; c.dot(x + sin(a) * (bezel + .040), y + cos(a) * (bezel + .040), .017, level + .070, .022)
        c.dot(x, y, bezel + .024, level + .080, .045); s = c._win(np.array([[x, y]]), bezel + .03); d = np.hypot(c.X[s] - x, c.Y[s] - y); c.H[s] = np.where(d < bezel + .004, c.H[s] * 0 + level + .060, c.H[s])
    else:
        c.dot(x, y, R * .235, level + .062, .040)
        for i in range(11): a = i * 2.39996; q = R * .19 * math.sqrt(i / 11); c.dot(x + sin(a) * q, y + cos(a) * q, R * .040, level + .098, .018)


def gourd(c, x, y, s, level=.02, up=1):
    """Swelling bud or colocynth gourd on its stalk, ribbed, with the withered flower at the end."""
    f = lambda pts, *a, **k: c.stroke([(x + p[0] * s, y + p[1] * s * up, p[2] * s) for p in pts], *a, **k)
    for q in (-1, 1): f([(0, -.42, .035), (q * .16, -.30, .055), (q * .30, -.06, .040), (q * .36, .10, .010)], level + .010, .030, lambda u, v, w: -.008 * np.exp(-(v / .16) ** 2))
    f([(0, -.40, .07), (0, -.16, .20), (0, .10, .205), (0, .34, .09), (0, .47, .012)], level + .022, .078, lambda u, v, w: -.010 * np.exp(-((np.abs(v) - .36) / .07) ** 2) - .007 * np.exp(-((np.abs(v) - .74) / .06) ** 2), power=.6); f([(0, -.62, .040), (0, -.40, .062)], level + .03, .050)


def flower_band(seed=0, h=BAND, w=W, kind=0, res=RES):
    """One open flower to a bay, set for a stone, linked by arching stems to buds or gourds between."""
    c = S.Carving(w, h, res, .02, seed); m = h / 2
    for y, u in ((0, 1), (h, -1)):
        q = lambda a, b: tuple(sorted((y + u * a, y + u * b))); fillet(c, *q(0, .05), .075); cord(c, y + u * .090, .036, .030, .1, u); fillet(c, *q(.130, .150), .055)
    for s in (-1, 1):
        for up in (-1, 1): c.stroke([(s * .30, m + up * .28, .018), (s * .62, m + up * .47, .022), (s * .98, m + up * .44, .022), (s * 1.24, m + up * .30, .020), (s * 1.30, m + up * .26, .020)], .024, .030, lambda u, v, q: -.007 * np.exp(-(v / .2) ** 2), n=40)
        x = s * .86
        gourd(c, x, m - .03 * s * (1 if kind else -1), .50, .022, 1 if (s > 0) ^ bool(kind) else -1)
    # half a bud on each joint completes itself in the next bay
    for s in (-1, 1): c.stroke([(s * w / 2, m - .30, .035), (s * w / 2, m - .08, .085), (s * w / 2, m + .10, .080), (s * w / 2, m + .30, .010)], .03, .045, lambda u, v, q: -.010 * np.exp(-(v / .13) ** 2))
    flower(c, 0, m, .52, petals=8, seed=seed, bezel=.092, turn=0 if kind else pi / 8); return c.finish()


# ---------------------------------------------------------------- cherub: winged figure in profile, facing the palm
def _wing(c, T, k, arm, rows, r, level):
    """Feathers in overlapping rows below a leading edge. rows: (count, t range on the arm, angle range in degrees, length range, width, lift)."""
    P = S.catmull(np.array(arm), 60); at = lambda t: P[int(np.clip(t, 0, 1) * 59)]
    for n, (t0, t1), (a0, a1), (l0, l1, bulge), wd, lift in rows:
        for i in range(n):
            u = i / (n - 1); b = at(t0 + (t1 - t0) * u); a = math.radians(a0 + (a1 - a0) * u ** .92 + r.normal(0, .5)); L = (l0 + (l1 - l0) * u + bulge * sin(pi * u)) * (1 + r.normal(0, .012)); e = b + L * np.array([cos(a), sin(a)]); e[0] = max(e[0], -1.215); e[1] = min(e[1], 4.90)
            c.feather(T(*b), T(*e), wd * k * (1 + .12 * sin(pi * u)), level + lift + .0011 * i, .020, bend=.035 * (1 if a1 > 180 else -1) * c.flip, tilt=-.010 * c.flip)
    c.stroke([(*T(*at(t)), q * k) for t, q in ((0, .10), (.35, .115), (.75, .085), (1, .045))], level + .058, .034, lambda u, v, q: -.009 * np.clip(np.cos(u * 74 + v * 2.2), 0, 1) ** 3 * (np.abs(v) < .86), n=40)


def _hand(c, T, k, p, ang, level, grip=False, s=1.0):
    p = np.array(p); d = np.array([cos(ang), sin(ang)]); q = np.array([-d[1], d[0]]); f = lambda a, b: T(*(p + (d * a + q * b) * s))
    c.stroke([(*f(-.03, 0), .046 * k * s), (*f(.05, .0), .060 * k * s), (*f(.115, .005), .055 * k * s)], level, .034)
    if grip:
        for i in range(4): c.stroke([(*f(.13, .055 - i * .036), .019 * k * s), (*f(.085, .06 - i * .036 - .03), .020 * k * s), (*f(.03, .045 - i * .034 - .03), .017 * k * s)], level + .030, .018, n=8)
        c.stroke([(*f(.02, .06), .021 * k * s), (*f(.10, .085), .018 * k * s), (*f(.14, .05), .015 * k * s)], level + .034, .018, n=8)
    else:
        for i, (l, o) in enumerate(((.13, .048), (.165, .018), (.16, -.012), (.125, -.041))): c.stroke([(*f(.10, o), .0205 * k * s), (*f(.10 + l * .55, o * 1.15 + .004), .019 * k * s), (*f(.10 + l, o * 1.2 - .010), .013 * k * s)], level + .010 + .003 * i, .020, n=10)
        c.stroke([(*f(.0, .045), .024 * k * s), (*f(.055, .095), .022 * k * s), (*f(.115, .118), .014 * k * s)], level + .020, .020, n=10)


def cherub(kind=0, seed=3, face=1, h=FIG, w=W, plain=False, res=RES):
    c = S.Carving(w, h, res, .02, seed); r = np.random.default_rng(seed); c.flip = 1
    if not plain: borders(c)
    y0 = .32 if not plain else .03; top = h - (.34 if not plain else .04); k = (top - y0) / 4.92; kx = min(k, w / 2.5); T = lambda x, y: (x * kx, y0 + y * k); c.flip = face; km = min(k, kx)
    st = lambda pts, *a, **kw: c.stroke([(*T(x, y), q * km) for x, y, q in pts], *a, **kw); sh = lambda pts, lv, ri, rr, **kw: c.shape([T(*p) for p in pts], lv, ri, rr * km, **kw); gr = lambda pts, wd, d: c.groove([T(*p) for p in pts], wd * km, d); tw = (lambda s: (s + r.normal(0, .8)))
    # ---- far wing raised behind the head, near wing swept down to the calf
    up_arm = [(.10, 3.62), (-.10, 3.98), (-.24, 4.30), (-.30, 4.62)]; _wing(c, T, km, up_arm, [(13, (.12, 1.0), (tw(196), tw(139)), (.96, .62, .22), .098, .0), (11, (.05, 1.0), (tw(192), tw(136)), (.60, .38, .10), .086, .020), (9, (0, 1.0), (tw(190), tw(134)), (.32, .20, .05), .076, .038)], r, .026)
    dn_arm = [(.12, 3.66), (-.10, 3.60), (-.28, 3.34), (-.36, 3.00)]; _wing(c, T, km, dn_arm, [(14, (.10, 1.0), (tw(197), tw(258)), (.78, 1.86, .10), .100, .0), (12, (.05, 1.0), (tw(200), tw(259)), (.50, 1.12, .06), .088, .020), (10, (0, 1.0), (tw(204), tw(260)), (.28, .56, .04), .078, .038)], r, .040)
    # ---- far arm lifted towards the tree
    if kind == 0: st([(.40, 3.60, .095), (.62, 3.36, .088), (.74, 3.33, .080)], .050, .042); st([(.72, 3.33, .078), (.86, 3.58, .068), (.95, 3.80, .050)], .058, .042); _hand(c, T, km, (.965, 3.86), 1.25, .062)
    else: st([(.40, 3.58, .095), (.64, 3.40, .088), (.76, 3.44, .080)], .050, .042); st([(.74, 3.43, .078), (.90, 3.62, .066), (1.0, 3.76, .050)], .058, .042); _hand(c, T, km, (1.02, 3.80), .95, .060)
    # ---- feet and ankles, one ahead of the other
    for dx, lv in ((.44, .046), (-.02, .062)):
        sh([(dx + .05, .46), (dx + .20, .46), (dx + .215, .30), (dx + .33, .20), (dx + .46, .135), (dx + .475, .075), (dx + .40, .055), (dx + .18, .058), (dx + .0, .055), (dx - .015, .13), (dx + .035, .26)], lv, .050, .085); st([(dx - .03, .045, .020), (dx + .22, .038, .022), (dx + .49, .045, .018)], lv, .030)
        for i in range(3): gr([(dx + .40 + i * .0, .118 - i * .022), (dx + .47, .112 - i * .022)], .006, .010)
        st([(dx + .10, .30, .018), (dx + .20, .22, .018), (dx + .25, .10, .018)], lv + .050, .012)
    # ---- robe
    robe = [(.12, 3.96), (.30, 3.94), (.44, 3.78), (.505, 3.50), (.49, 3.20), (.42, 2.92), (.43, 2.66), (.50, 2.36), (.545, 1.9), (.575, 1.35), (.62, .86), (.68, .42), (.40, .36), (.10, .36), (-.13, .42), (-.115, .9), (-.08, 1.5), (-.10, 2.1), (-.105, 2.46), (-.03, 2.78), (.0, 2.95), (-.05, 3.3), (-.06, 3.62), (.0, 3.86)]
    def cloth(X, Y, d):
        x, y = X / kx, (Y - y0) / k; below = S.smoothstep(2.80, 2.55, y); sw = (x - .12 - .10 * S.smoothstep(2.6, .4, y)) / (.30 + .07 * S.smoothstep(2.4, .4, y)); wav = .013 * np.sin(sw * 9.0 + 1.1 * np.sin(y * 1.5 + seed) + .5 * y) * (1 - .5 * np.abs(sw)); upper = S.smoothstep(2.95, 3.1, y) * .007 * np.sin((y * 1.2 + x * 1.5) * 17)
        return below * wav * S.smoothstep(.0, .05, d) + upper * (x < .45) + .010 * np.exp(-((x - .22) ** 2 + (y - 2.42) ** 2) / .05)
    sh(robe, .060, .058, .17, detail=cloth)
    # shawl drawn round the hips: thick wrapped edge with tassels falling from it
    edge = S.catmull(np.array([(.44, 2.74), (.40, 2.30), (.26, 1.82), (.06, 1.38), (-.12, 1.10)]), 34)
    for i in range(1, 34):
        x, y = edge[i]; L = .17 + .02 * r.random(); st([(x + .01, y - .01, .019), (x + .035, y - L * .55, .021), (x + .045 + r.normal(0, .004), y - L, .014)], .104, .018, lambda u, v, q: -.003 * np.cos(u * 34), n=8)
    st([(*p, .034) for p in edge[::5]], .112, .026, lambda u, v, q: -.008 * np.clip(np.cos((u * 46 + v * .9) * pi), 0, 1) ** 2, n=60)
    # hem: two woven bands, then fringe
    for y, q in ((.66, .022), (.60, .016)): st([(-.125, y, q), (.12, y - .035, q), (.40, y - .03, q), (.655, y + .02, q)], .100, .018, lambda u, v, w_: -.005 * np.clip(np.cos(u * 110), 0, 1), n=24)
    for i in range(30): u = i / 29; x = -.118 + u * .775; y = .575 - .035 * sin(pi * u) + .02 * u; st([(x, y, .0145), (x + .004, y - .09, .0165), (x + .006 + r.normal(0, .003), y - .185, .011)], .088, .020, n=6)
    # belt
    for y, q in ((2.93, .020), (2.86, .040), (2.785, .020)): st([(-.02, y, q), (.20, y - .02, q * 1.05), (.435, y + .005, q)], .112, .024, (lambda u, v, w_: -.008 * np.clip(np.cos(u * 60), 0, 1) ** 2) if q > .03 else None, n=20)
    # ---- neck, face, hair
    sh([(.17, 4.12), (.37, 4.12), (.385, 3.98), (.42, 3.86), (.26, 3.78), (.12, 3.84)], .070, .045, .09); face_ = [(.30, 4.62), (.44, 4.60), (.492, 4.54), (.512, 4.47), (.518, 4.425), (.506, 4.392), (.528, 4.345), (.568, 4.288), (.580, 4.262), (.566, 4.240), (.536, 4.232), (.546, 4.208), (.549, 4.194), (.533, 4.181), (.545, 4.165), (.541, 4.145), (.526, 4.130), (.537, 4.100), (.531, 4.066), (.497, 4.045), (.43, 4.062), (.35, 4.115), (.27, 4.20), (.22, 4.40)]
    def features(X, Y, d):
        x, y = X / kx, (Y - y0) / k; g = lambda a, b, s1, s2=None: np.exp(-((x - a) / s1) ** 2 - ((y - b) / (s2 or s1)) ** 2); return .012 * g(.43, 4.235, .05) - .016 * g(.468, 4.372, .040, .026) + .010 * g(.33, 4.12, .06, .04) - .007 * g(.500, 4.225, .014, .02) - .005 * g(.505, 4.137, .02, .010) - .004 * g(.40, 4.19, .03, .05)
    sh(face_, .080, .060, .115, detail=features, n=3, soft=RES * 1.3)
    # eye with lids, brow, nostril, lips
    st([(.420, 4.370, .006), (.450, 4.384, .015), (.480, 4.374, .010), (.496, 4.362, .004)], .118, .013, n=16); st([(.413, 4.368, .006), (.448, 4.402, .008), (.486, 4.388, .007), (.503, 4.366, .004)], .126, .012, n=16); st([(.420, 4.364, .005), (.452, 4.357, .006), (.492, 4.359, .004)], .124, .009, n=16); st([(.392, 4.420, .006), (.440, 4.452, .012), (.490, 4.442, .012), (.512, 4.424, .007)], .127, .013, n=16)
    st([(.522, 4.262, .010), (.545, 4.272, .013), (.562, 4.262, .010)], .108, .013, n=8); gr([(.500, 4.196), (.520, 4.192), (.548, 4.193)], .006, .012); st([(.510, 4.209, .005), (.532, 4.211, .008), (.546, 4.205, .006)], .110, .010, n=8); st([(.510, 4.176, .005), (.530, 4.171, .009), (.543, 4.170, .006)], .108, .010, n=8)
    hair = [(.485, 4.605), (.40, 4.72), (.24, 4.775), (.08, 4.72), (-.03, 4.55), (-.075, 4.30), (-.105, 4.02), (-.11, 3.80), (-.02, 3.71), (.11, 3.72), (.195, 3.82), (.225, 3.98), (.235, 4.14), (.275, 4.24), (.325, 4.33), (.335, 4.46), (.40, 4.545)]
    sh(hair, .096, .044, .10)
    for j in range(7):                                 # locks falling from the crown, each a string of small curls
        u = j / 6; p = S.catmull(np.array([(.44 - .30 * u, 4.655 + .08 * sin(pi * u)), (.30 - .29 * u, 4.52 + .05 * u), (.245 - .285 * u, 4.26), (.215 - .29 * u, 4.02), (.165 - .235 * u, 3.77 + .02 * abs(u - .5))]), 26)
        for i in range(3, 26): st([(p[i][0] - .012, p[i][1] + .008, .0145), (p[i][0] + .014, p[i][1] - .006, .0135)], .128 + .004 * sin(pi * u), .017, n=4)
        st([(*p[0], .013), (*p[2], .017), (*p[3], .014)], .130, .014, n=6)
    st([(.502, 4.560, .022), (.38, 4.600, .030), (.20, 4.590, .030), (.03, 4.500, .026), (-.045, 4.42, .020)], .146, .016, lambda u, v, q: -.006 * np.clip(np.cos(u * 62), 0, 1) ** 2 * (np.abs(v) < .7), n=30); st([(-.04, 4.44, .017), (-.10, 4.20, .020), (-.135, 3.90, .022), (-.13, 3.62, .012)], .120, .018, lambda u, v, q: -.004 * np.exp(-(v / .3) ** 2)); st([(.262, 4.335, .020), (.300, 4.372, .026), (.312, 4.318, .022), (.290, 4.268, .017)], .140, .018, lambda u, v, q: -.010 * np.exp(-(v / .45) ** 2), n=14)
    # collar
    for i, q in enumerate((.022, .026, .022)): st([(.10 - .025 * i, 3.80 - .035 * i, q), (.24, 3.735 - .055 * i, q), (.37 + .012 * i, 3.79 - .045 * i, q), (.41 + .015 * i, 3.86 - .045 * i, q * .8)], .118 - .002 * i, .020, lambda u, v, w_: -.006 * np.clip(np.cos(u * 58), 0, 1) ** 2, n=24)
    # ---- near arm in front of the body
    if kind == 0:
        st([(.10, 3.60, .125), (.13, 3.32, .112), (.20, 3.05, .096)], .116, .058); st([(.20, 3.05, .094), (.46, 3.05, .082), (.70, 3.14, .056)], .124, .046); _hand(c, T, km, (.75, 3.17), .35, .124, True); st([(.84, 2.56, .016), (.845, 2.90, .017), (.835, 3.20, .017), (.86, 3.48, .015)], .112, .026, n=20)
        for a, L, lv in ((-.75, .20, .120), (.75, .20, .120), (-.36, .25, .128), (.36, .25, .128), (0, .27, .136)): st([(.86, 3.46, .022), (.86 + sin(a) * L * .55, 3.46 + cos(a) * L * .55, .046), (.86 + sin(a) * L * 1.1, 3.46 + cos(a) * L, .010)], lv, .028, lambda u, v, q: -.006 * np.exp(-(v / .16) ** 2), n=14)
    else:
        st([(.10, 3.60, .125), (.09, 3.30, .112), (.15, 2.98, .096)], .116, .058); st([(.15, 2.98, .094), (.36, 2.72, .082), (.56, 2.50, .058)], .124, .046); _hand(c, T, km, (.60, 2.45), -.75, .124, True); st([(.60, 2.36, .012), (.64, 2.42, .014), (.74, 2.40, .012)], .120, .02)
        sh([(.53, 2.30), (.80, 2.30), (.83, 2.10), (.80, 1.90), (.69, 1.80), (.56, 1.86), (.51, 2.05)], .108, .060, .13, detail=lambda X, Y, d: -.008 * np.clip(np.cos((X / kx) * 62), 0, 1) ** 3 * ((Y - y0) / k < 2.12)); st([(.50, 2.31, .022), (.665, 2.29, .026), (.83, 2.31, .022)], .150, .024); st([(.545, 2.32, .012), (.60, 2.44, .013), (.735, 2.46, .013), (.79, 2.32, .012)], .128, .022)
    for q in (0, 1): st([((.62, .56)[q] if kind == 0 else (.45, .41)[q], (3.045, 3.02)[q] if kind == 0 else (2.55, 2.60)[q], .016), ((.605, .545)[q] if kind == 0 else (.53, .49)[q], (3.20, 3.17)[q] if kind == 0 else (2.665, 2.715)[q], .016)], .160, .014, n=4)
    st([(-.04, 3.475, .018), (.10, 3.425, .020), (.235, 3.475, .018)], .168, .014, n=10)              # sleeve edge
    return c.finish()


# ---------------------------------------------------------------- placing
C2B = core.AXES.to_3x3()
ONB = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))       # tile axes (across, up, out) to Blender axes for a tile facing -Y


def tile_mesh(name, c, tris):
    CARVED[name] = c
    v, f, w = c.mesh(); me = S.to_mesh(name, v, f, "goldRelief", w); me = S.decimated(me, tris, name); me.shade_smooth(); me["w"], me["h"] = c.w, c.h; print(name, len(S.arrays(me)[1]), "tris, depth", round(float(c.H.max()), 3), flush=True); return S.box_uv(me)


def frame_of(o):
    """Origin, across, up and outward directions of a measured carving."""
    M = o.matrix_world; q = lambda v: (M.to_3x3() @ Vector(v)).normalized(); return M.translation.copy(), q((1, 0, 0)), q((0, 0, 1)), q((0, -1, 0)), (M.to_3x3() @ Vector((0, 0, 1))).length


def tile_matrix(p, x, n, sx=1.0, sy=1.0):
    y = Vector((0, 0, 1)); x = y.cross(n).normalized(); return Matrix(((x.x * sx, y.x * sy, n.x, p.x), (x.y * sx, y.y * sy, n.y, p.y), (x.z * sx, y.z * sy, n.z, p.z), (0, 0, 0, 1)))


HALLS = ("tmp.hekhal", "tmp.debir"); DOORS = {"tmp.doorsHekhal": (1.15, 2.4), "tmp.doorsDebir": (1.86, 2.0)}
PARTS = [(h, p) for h in HALLS for p in ("palm", "cherubCarving", "openFlower")] + [(d, p) for d in DOORS for p in ("carving", "openFlower")]


def tiles():
    T = {}
    for i, (kd, sd) in enumerate(((0, 1), (1, 2), (0, 7))): T["palm", i] = tile_mesh(f"relief.palm{i}", palm(kd, sd), 78000)
    for i, (kd, sd) in enumerate(((0, 3), (1, 4))):
        for fc in (1, -1): T["cherub", i, fc] = tile_mesh(f"relief.cherub{i}{'R' if fc > 0 else 'L'}", cherub(kd, sd + (0 if fc > 0 else 10), fc), 92000)
    for i in range(3): T["flower", i] = tile_mesh(f"relief.flower{i}", flower_band(20 + i, kind=i % 2), 34000)
    for d, (w, h) in DOORS.items():
        r = .0085 if w < 1.5 else .0095
        for i, fc in enumerate((1, -1)): T[d, "cherub", fc] = tile_mesh(f"relief.{d[4:]}.cherub{i}", cherub(i, 30 + i, fc, h, w, True, r), 60000)
        T[d, "palm", 1] = tile_mesh(f"relief.{d[4:]}.palm", palm(1 if w < 1.5 else 0, 33, h, w, True, r), 50000)
        fh = (.50, .46)[w > 1.5]; T[d, "flower", 1] = tile_mesh(f"relief.{d[4:]}.flower", door_flowers(w, fh, r), 22000)
    return T


def door_flowers(w, h, res):
    c = S.Carving(w, h, res, .02, 40); n = 1 if w < 1.5 else 3; R = h * .42
    for y in (.012, h - .012): c.stroke([(-w / 2, y, .012), (w / 2, y, .012)], .035, .020)
    for i in range(n): flower(c, (i - (n - 1) / 2) * w / n, h / 2, R, petals=8, seed=50 + i, turn=pi / 8 * (i % 2))
    for i in range(n + 1): x = (i - n / 2) * w / n * (.88 if n == 1 else .985); x = max(-w / 2 + .12, min(w / 2 - .12, x)); gourd(c, x, h / 2, .36, .022, 1 if i % 2 else -1)
    return c.finish()


def place(T, add):
    src = core.load_model("temple", only=set(PARTS)); rng = np.random.default_rng(6); runs = {}
    for o in src:
        p, x, y, n, sy = frame_of(o); key = (o["component"], tuple(round(v, 2) for v in n), round(p.z, 2)); runs.setdefault(key, []).append((o, p, x, n, sy))
    for (comp, nn, z), items in sorted(runs.items(), key=lambda i: str(i[0])):
        n = Vector(nn).normalized(); across = Vector((0, 0, 1)).cross(n); items.sort(key=lambda i: i[1].dot(across))
        if comp in HALLS:
            pos = [i[1].dot(across) for i in items]; gaps = np.diff(pos); pitch = float(gaps[gaps > .1].min()) if len(gaps) else 2.5; band = items[0][0]["part"] == "openFlower"; order = [i for i, it in enumerate(items)]
            for i, (o, p, x, _, sy) in enumerate(items):
                b = p - n * .02; sx = pitch / W
                if band: m = T["flower", (i + int(z * 3)) % 3]; b.z += .5 - BAND / 2; add(comp, "openFlower", m, tile_matrix(b, None, n, sx)); continue
                s = sy / 5.0; b.z -= .30 * s
                if o["part"] == "palm": add(comp, "palm", T["palm", (i // 2 + int(z)) % 3], tile_matrix(b, None, n, sx, s))
                else:
                    near = [j for j in (i - 1, i + 1) if 0 <= j < len(items) and items[j][0]["part"] == "palm" and abs(items[j][1].dot(across) - p.dot(across)) < pitch * 1.2]; rank = sum(1 for q in items[:i] if q[0]["part"] != "palm"); fc = 1 if rank % 2 == 0 else -1
                    if near and (i + fc) not in near: fc = near[0] - i
                    add(comp, "cherubCarving", T["cherub", (rank // 2 + int(z)) % 2, fc], tile_matrix(b, None, n, sx, s))
        else:
            for o, p, x, _, sy in items:
                b = p - n * .010
                if o["part"] == "openFlower": b.z += .25 - T[comp, "flower", 1]["h"] / 2; add(comp, "openFlower", T[comp, "flower", 1], tile_matrix(b, None, n))
                else:
                    tall = len(o.data.polygons) > 900; fc = 1 if (hash((round(p.x, 1), round(p.y, 1))) % 2) else -1; add(comp, "carving", T[comp, "palm", 1] if tall else T[comp, "cherub", fc], tile_matrix(b, None, n))
    for o in src: bpy.data.objects.remove(o)


def build(web=True):
    core.reset(); objs = []; add = lambda c, p, me, m: objs.append(S.obj(f"{c[4:]}.{p}", me, m, c, p)); place(tiles(), add)
    lo, hi = core.bounds(objs); print("reliefs", len(objs), "tiles", lo.round(2), hi.round(2), flush=True)
    core.save_asset("reliefs", objs, PARTS, "Figure rows are 5.6 cubits tall with their borders, on bays of 2.5 cubits (2.45 in the inner sanctuary). Relief stands up to 0.18 cubit (8 cm) from the panel. Open flowers are centred where the measured flowers were, so the gems seat in their bezels. Buds and gourds link the flowers (1 Kings 6:18).")
    if web: web_copy(objs)
    return objs


def web_copy(objs):
    """Tiles of a few hundred triangles; the carving is carried by one shared normal map taken straight from the height fields."""
    A, info = S.Atlas(2048), {}; names = {o.data.name: o.data for o in objs}; keys = sorted(names, key=lambda n: -CARVED[n].h * (1.0 if CARVED[n].w == W else .6))
    for k in keys: c = CARVED[k]; A.add(k, c, 114 if c.w == W and c.h > 3 else 165 if c.w == W else 190)
    nor = S.jpeg(A.nor, 91); col = S.jpeg((A.col[::2, ::2] + A.col[1::2, ::2] + A.col[::2, 1::2] + A.col[1::2, 1::2]) / 4, 84)
    for k in keys:
        c = CARVED[k]; keep = c.H; c.H = S.blur(c.H, 3); v, f, _ = c.mesh(); n = c.nx * c.ny; c.H = keep; q = f[(f < n).all(1)]; me = S.to_mesh("web." + k, v[:n], q, "goldRelief"); target = (330 if c.w == W else 260) if c.h > 1.6 else (150 if c.w == W else 90)
        l = S.decimated(me, target, "webtile." + k); A.uv(l, k, c.w, c.h); info[names[k]] = S.web_mesh(l, "goldRelief", nor, col, flat=(0, 0, 1))
    out = [S.obj(o.name + ".web", info[o.data], o.matrix_world, o["component"], o["part"]) for o in objs]; S.save_glb("reliefs", out, 110000)


CARVED = {}


def shots(out, names, w=800, h=600, spp=32):
    core.reset(); col = core.load_asset("reliefs"); rest = core.load_model("temple", only={("tmp.hekhal", "panelling"), ("tmp.hekhal", "floor"), ("tmp.hekhal", "gem"), ("tmp.debir", "panelling"), ("tmp.debir", "partition"), ("tmp.doorsHekhal", "frame"), ("tmp.doorsHekhal", "leaf"), ("tmp.doorsDebir", "leaf"), ("tmp.doorsDebir", "frame")}, material=core.shared); S.preview(list(col.all_objects) + rest)
    wd = bpy.data.worlds.new("w"); bpy.context.scene.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (1, .86, .68, 1); wd.node_tree.nodes["Background"].inputs[1].default_value = .10
    def lamp(p, e, size=.35): l = bpy.data.lights.new("lamp", "AREA"); l.energy = e; l.size = size; l.color = (1, .74, .45); o = bpy.data.objects.new("lamp", l); o.location = core.V(*p); bpy.context.scene.collection.objects.link(o); return o
    def aim(o, t): o.rotation_euler = (core.V(*t) - o.location).to_track_quat("-Z", "Y").to_euler()
    aim(lamp((3, 13, -8), 900, 1.2), (10, 6, -16)); aim(lamp((2, 7, -22), 260, .8), (10, 6, -18)); aim(lamp((-1, 9, 1), 500, 1.0), (-2, 8, -1))
    v = {"wall": ((-3.5, 7.5, -12), (10, 8.2, -17.5), 32), "near": ((6.3, 6.6, -14.0), (10, 6.4, -16.4), 40), "face": ((8.4, 8.0, -15.4), (10, 7.9, -16.4), 50), "band": ((7.6, 10.4, -12.4), (10, 10.1, -14.6), 45), "door": ((-1.0, 7.0, 5.2), (-2.6, 7.2, -.4), 35)}
    for k in names: core.camera(*v[k]); core.render(pathlib.Path(out) / f"relief_{k}.png", w, h, spp)


if __name__ == "__main__":
    if "shot" in sys.argv:
        i = sys.argv.index("shot")
        with S.held("views"): shots(sys.argv[i + 1], sys.argv[i + 2].split(","))
    elif "noweb" in sys.argv: build(False)
    else:
        with S.held("web copy"): build()
