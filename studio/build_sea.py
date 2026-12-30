"""The bronze Sea on twelve oxen (1 Kings 7:23-26, 2 Chronicles 4:2-5)."""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Matrix, Vector
import core, sculpt_lib as S

SCALE = 5.17       # bull-head scan units (metres) to cubits
_scan = None


def bull_scan():
    """Poly Haven bull_head (CC0): vertices as (x lateral, y forward, z up) around the poll, head part only."""
    global _scan
    if _scan is None:
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(core.TEX / "bull_head" / "bull_head.gltf")); new = set(bpy.data.objects) - before
        o = next(o for o in new if o.type == "MESH"); bpy.context.view_layer.update(); v, f = S.arrays(o.data); M = np.array(o.matrix_world); v = v @ M[:3, :3].T + M[:3, 3]
        for x in new: bpy.data.objects.remove(x)
        v = v * (0.4327 / (v[:, 2].max() - 0) if v[:, 2].max() > 0.5 else 1.0)          # importer may rescale to scene units
        k = 0.4327 / 0.9723; poll = np.array([0.0, 0.08, 0.835]) * k; v = v - poll; _scan = (np.stack([-v[:, 0] * 0.93, -v[:, 1], v[:, 2]], 1), f)
    return _scan


def _rot(pitch, yaw, roll):
    r = lambda d, a: np.array(Matrix.Rotation(math.radians(d), 3, a)); return r(yaw, "Z") @ r(pitch, "X") @ r(roll, "Y")


POSES = [
    dict(name="a", pitch=-4, yaw=0, roll=0, drop=0.0, fore=(0.10, -0.12), hind=(-0.10, 0.16), tail=0.05),
    dict(name="b", pitch=-12, yaw=11, roll=3, drop=-0.10, fore=(-0.05, 0.10), hind=(0.14, -0.08), tail=-0.10),
    dict(name="c", pitch=3, yaw=-9, roll=-2, drop=0.06, fore=(0.0, 0.02), hind=(0.02, 0.10), tail=0.12),
]


def ox_field(pose, vox=0.02):
    F = S.Field((-1.12, -2.55, -0.04), (1.12, 3.75, 4.55), vox); hd = pose["drop"]
    # ---- trunk: y, z of the axis, half width, half height above, half height below
    F.strap([(-2.02, 2.98, .24, .30, .30), (-1.80, 2.92, .42, .51, .50), (-1.45, 2.84, .54, .65, .70), (-1.05, 2.74, .60, .75, .90), (-.55, 2.56, .68, .87, 1.02), (0, 2.46, .735, .93, 1.06), (.5, 2.42, .70, .98, 1.02), (.95, 2.42, .58, 1.03, .96), (1.35, 2.42, .46, .92, .74), (1.62, 2.45, .30, .62, .48)], 0.02, power=2.15)
    # neck: high crest, deep throat, running up to the back of the skull
    ny = math.radians(pose["yaw"]); P = np.array([0.30 * math.sin(-ny) * 0, 2.42, 3.72 + hd]) # poll
    F.strap([(1.05, 2.72, .46, .72, .80), (1.45, 2.80, .40, .66, .78), (1.85, 2.98 + .2 * hd, .345, .58, .66), (2.2, 3.12 + .5 * hd, .315, .52, .54), (2.42, 3.24 + .8 * hd, .28, .42, .44)], 0.22, power=2.0)
    # zebu hump, leaning back over the withers
    F.ball((0, 1.10, 3.36), (.27, .62, .42), (10, 0, 0), k=0.3); F.ball((0, .98, 3.62), (.19, .40, .30), (16, 0, 0), k=0.26); F.ball((0, .70, 3.60), (.12, .26, .16), (28, 0, 0), k=0.2)
    F.ball((0, 1.42, 1.80), (.27, .38, .44), (-22, 0, 0), k=0.28)                       # brisket
    F.ball((0, -.35, 1.50), (.16, .42, .10), (6, 0, 0), k=0.18); F.cone((0, -.62, 1.44), (0, -.40, 1.36), .055, .045, k=.08)   # navel fold, sheath
    F.cone((0, -1.95, 3.40), (0, -.4, 3.36), .10, .085, k=.16)                          # spine ridge
    for i, y in enumerate(np.linspace(-1.75, .55, 13)): F.ball((0, y, 3.445 - .012 * abs(i - 6)), (.05, .055, .018), k=.07)
    for s in (-1, 1):
        # pelvis: hook, thurl and pin bones with the hollow in front of the hook
        F.ball((s * .44, -1.08, 3.17), (.15, .24, .13), (0, s * 28, 0), k=.24); F.ball((s * .185, -2.02, 3.13), (.095, .13, .115), k=.13); F.ball((s * .47, -1.55, 2.86), (.14, .22, .19), k=.2)
        F.ball((s * .62, -.80, 2.94), (.13, .26, .21), (0, 0, s * 8), k=.2, mode="sub")  # paralumbar hollow
        F.ball((s * .27, -2.12, 2.78), (.10, .13, .30), k=.14, mode="sub")
        # shoulder: blade with its spine, point of shoulder, triceps
        F.ball((s * .40, 1.02, 2.74), (.16, .40, .62), (-20, s * -11, 0), k=.26); F.cone((s * .40, .90, 3.12), (s * .60, 1.24, 2.50), .035, .06, k=.17)
        F.ball((s * .47, 1.42, 2.37), (.17, .20, .26), (15, 0, 0), k=.16); F.ball((s * .52, .92, 2.24), (.165, .36, .42), (28, 0, 0), k=.15); F.ball((s * .56, 1.15, 2.05), (.12, .17, .30), (-6, 0, 0), k=.13)
        F.cone((s * .56, .52, 2.62), (s * .50, .72, 1.98), .05, .06, k=.13, mode="sub")    # furrow behind the shoulder
        # neck muscle and jugular furrow
        F.chain([(s * .24, 2.45, 3.42 + hd * .8, .10), (s * .33, 2.0, 3.18 + .4 * hd, .12), (s * .40, 1.62, 2.80, .13), (s * .44, 1.42, 2.50, .10)], k=.16)
        F.chain([(s * .30, 2.42, 2.98 + hd * .8, .035), (s * .37, 2.02, 2.74 + .4 * hd, .045), (s * .42, 1.72, 2.42, .04)], k=.13, mode="sub")
        F.chain([(s * .33, 2.0, 3.46 + .4 * hd, .02), (s * .44, 1.60, 3.20, .025), (s * .50, 1.42, 2.98, .015)], k=.14, mode="sub")
        # flank fold running from the belly to the stifle
        F.chain([(s * .52, -.35, 1.78, .05), (s * .55, -.72, 1.88, .065), (s * .53, -1.0, 2.12, .07)], k=.17)
        # ---- hind leg
        d = pose["hind"][0 if s < 0 else 1]; x = s * .43
        F.ball((s * .37, -1.50, 2.50), (.285, .56, .74), (-8, s * -4, 0), k=.22); F.ball((s * .47, -1.15, 2.16), (.175, .33, .48), (24, 0, 0), k=.18); F.ball((s * .44, -1.55, 1.98), (.17, .33, .36), (-18, 0, 0), k=.17)        # rump and thigh, quadriceps
        F.chain([(s * .30, -2.02, 2.92, .13), (s * .41, -1.96, 2.42, .175), (s * .45, -1.80 + d * .5, 1.95, .13)], k=.14)                                 # hamstring edge
        F.chain([(s * .42, -1.62, 2.72, .02), (s * .56, -1.60, 2.36, .03), (s * .57, -1.58 + d * .3, 2.04, .025)], k=.11, mode="sub")                      # split between them
        F.ball((s * .50, -.98 + d * .35, 1.96), (.125, .135, .165), k=.13)                                                                              # stifle
        F.chain([(s * .50, -1.12 + d * .35, 1.95, .24), (s * .47, -1.40 + d * .6, 1.62, .19), (x, -1.70 + d * .9, 1.30, .125)], k=.12)                     # gaskin
        F.chain([(s * .455, -1.66 + d * .6, 1.92, .12), (s * .44, -1.80 + d * .8, 1.62, .075), (x, -1.945 + d, 1.36, .055)], k=.09)                          # hamstring tendon
        F.ball((x, -1.95 + d, 1.315), (.062, .072, .095), (14, 0, 0), k=.07); F.ball((x, -1.775 + d, 1.19), (.115, .125, .165), k=.09); F.ball((x + s * .055, -1.76 + d, 1.13), (.07, .08, .09), k=.06)
        _shank(F, x, -1.775 + d, 1.06, -1.70 + d, s, .102)
        # ---- foreleg
        d = pose["fore"][0 if s < 0 else 1]; x = s * .415
        F.ball((s * .455, .76 + d * .2, 1.965), (.075, .10, .12), k=.10)                                                                                 # elbow
        F.chain([(s * .47, 1.03 + d * .2, 2.12, .225), (s * .445, 1.04 + d * .5, 1.72, .172), (x, 1.05 + d * .85, 1.27, .105)], k=.13); F.chain([(s * .49, 1.13 + d * .3, 1.95, .09), (s * .465, 1.13 + d * .6, 1.6, .075), (x, 1.10 + d * .9, 1.28, .045)], k=.06)
        F.ball((x, 1.085 + d, 1.145), (.118, .105, .155), k=.07); F.ball((x, 1.15 + d, 1.10), (.082, .055, .085), k=.05); F.ball((x, .965 + d, 1.185), (.062, .055, .075), k=.05)
        _shank(F, x, 1.07 + d, 1.01, 1.06 + d, s, .100)
    # ---- dewlap: a hanging sheet from the throat to between the forelegs
    edge = S.catmull([(2.52, 2.72 + hd * .8), (2.36, 2.36 + .6 * hd), (2.14, 2.06 + .3 * hd), (1.92, 1.72), (1.74, 1.40), (1.50, 1.20), (1.22, 1.20), (1.0, 1.42)], 40); top = np.array([(1.0, 2.2), (1.7, 2.75), (2.3, 3.1 + .5 * hd)]); poly = np.vstack([edge, top])
    def sheet(x, y, z):
        q = np.stack(np.broadcast_arrays(y[0], z[0]), -1); e = poly_sdf(q.reshape(-1, 2), poly).reshape(q.shape[:2]); wav = .030 * np.sin(q[..., 0] * 9 + q[..., 1] * 5.5) * S.smoothstep(-.02, -.30, -np.abs(e) * 0 + e * 0 + (q[..., 1] - 2.6)) ; t = .034 + .16 * S.smoothstep(0, .55, -e)
        return np.maximum(np.abs(x - wav[None]) - t[None], e[None] + .02)
    F.fn((-.25, .95, 1.1), (.25, 2.6, 3.2), sheet, k=.11)
    # ---- tail: dock, taper, switch of twisted locks
    t = pose["tail"]; F.chain([(0, -1.86, 3.36, .10), (0, -2.09, 3.33, .088), (t * .15, -2.245, 3.10, .070), (t * .4, -2.25, 2.70, .055), (t * .8, -2.215, 2.2, .045), (t, -2.20, 1.72, .042)], k=.05)
    r = np.random.default_rng(5)
    F.ball((t, -2.20, 1.42), (.075, .08, .30), k=.05)
    for i in range(15):
        a = i / 15 * 2 * math.pi + r.uniform(-.2, .2); R = r.uniform(.055, .095); L = r.uniform(.62, .92); tw = r.uniform(.5, 1.1)
        F.chain([(t + math.cos(a + tw * u * 2) * R * g, -2.20 + math.sin(a + tw * u * 2) * R * g, 1.70 - L * u, w) for u, g, w in ((0, .35, .02), (.3, .95, .032), (.62, 1.0, .028), (1, .35 + r.uniform(0, .5), .006))], k=.012, n=11)
    # ---- the scanned head, posed about the poll and grown into the neck
    v, f = bull_scan(); R = _rot(pose["pitch"], pose["yaw"], pose["roll"]); w = v * SCALE @ R.T + P
    c0 = np.array([0, .02, -.70]) @ R.T + P; nrm = R @ np.array([0, -.547, -.837])          # throat to nape plane, points back and down
    F.scan(w, f, k=.10, cut=lambda x, y, z: (x - c0[0]) * nrm[0] + (y - c0[1]) * nrm[1] + (z - c0[2]) * nrm[2])
    H = lambda *p: tuple(np.array(p) @ R.T + P); e = [pose["pitch"], pose["roll"], pose["yaw"]]
    for s in (-1, 1):
        F.ball(H(s * .60, -.27, -.385), (.215, .22, .115), tuple(e), k=0, mode="sub")          # trim the scan's paper-thin ear
        # eye: brow, socket, ball, lids and tear duct
        F.ball(H(s * .275, .150, -.330), (.07, .10, .055), (pose["pitch"] - 32, 0, pose["yaw"] - s * 10), k=.05); F.ball(H(s * .305, .185, -.415), (.060, .085, .055), (pose["pitch"] - 28, 0, pose["yaw"] - s * 14), k=.03, mode="sub")
        F.ball(H(s * .258, .180, -.405), .079, k=.004); F.ball(H(s * .338, .200, -.402), .021, k=.006, mode="sub")
        up = [(.275, .275, -.440, .012), (.328, .240, -.372, .014), (.345, .180, -.345, .016), (.322, .115, -.362, .014), (.285, .085, -.402, .010)]; lo = [(.275, .275, -.440, .010), (.318, .242, -.458, .010), (.328, .180, -.466, .011), (.312, .118, -.444, .010), (.285, .085, -.402, .009)]
        for c in (up, lo): F.chain([(*H(s * q[0] * .992, q[1], q[2] + (.010 if c is up else -.010)), q[3] * 1.3) for q in c], k=.010)
        F.chain([(*H(s * .30, .05, -.40), .012), (*H(s * .33, .16, -.505), .016), (*H(s * .285, .30, -.50), .010)], k=.03, mode="sub")
        # ear: a leaf-shaped cup, a little droop, thick rim
        b, t = np.array([s * .36, -.13, -.37]), np.array([s * .78, -.24, -.50 + .03 * s])
        def ear(X, Y, Z, s=s, b=b, t=t):
            q = (np.stack(np.broadcast_arrays(X, Y, Z), -1) - P) @ R - b; ax = (t - b) / np.linalg.norm(t - b); L = np.linalg.norm(t - b); u = q @ ax / L; side = np.cross([0, .85, .35], ax); side /= np.linalg.norm(side); up_ = np.cross(ax, side) * s; v = q @ side; h = q @ up_ * s
            w = .135 * np.sqrt(np.clip(np.clip(u + .12, 0, 1) * (1 - np.clip(u, 0, 1)) * 3.4, 1e-4, 1)); cup = h + .085 * (1 - (v / .135) ** 2) - .05 * u; a1 = np.maximum(np.abs(v) - w + .024, np.maximum(-u - .1, u - 1) * L + .024); b1 = np.abs(cup) - .004; return np.hypot(np.maximum(a1, 0), np.maximum(b1, 0)) + np.minimum(np.maximum(a1, b1), 0) - .024
        c = H(*((b + t) / 2)); F.fn(np.array(c) - .36, np.array(c) + .36, ear, k=.030); F.ball(H(s * .37, -.12, -.37), (.085, .09, .085), k=.06)
    F.head = (R, P); return F


def _shank(F, x, y0, z0, y1, s, r):
    """Cannon bone, tendons, fetlock, dewclaws and a cloven hoof."""
    F.chain([(x, y0, z0, r * 1.12), (x, (y0 + y1) / 2 + .01, .74, r * .88), (x, y1 + .01, .47, r * .98)], k=.06); F.chain([(x, y0 - .085, z0 + .03, .040), (x, (y0 + y1) / 2 - .078, .74, .036), (x, y1 - .085, .47, .046)], k=.035)
    for q in (-1, 1): F.chain([(x + q * .075, y0 - .045, z0, .016), (x + q * .078, y1 - .05, .52, .016)], k=.045, mode="sub", n=5)
    F.ball((x, y1, .405), (.118, .122, .105), k=.06)
    for q in (-1, 1):
        F.ball((x + q * .058, y1 - .108, .345), (.040, .042, .055), (25, 0, 0), k=.035)
        F.chain([(x + q * .045, y1 + .01, .38, .080), (x + q * .064, y1 + .055, .235, .083)], k=.03, n=4)
        cx, cy = x + q * .078, y1 + .10
        def hoof(X, Y, Z, cx=cx, cy=cy, q=q):
            h = np.clip(Z, 0, .32); front = cy + .175 - h * .62; back = cy - .150 - h * .10; mid = (front + back) / 2; half = (front - back) / 2; v = (Y - mid) / half; w = .088 - h * .035
            u = (X - cx + q * .016 * np.clip(v, 0, 1.2) ** 2) / w; e = ((np.abs(u) ** 2.6 + np.abs(v) ** 2.6) ** (1 / 2.6) - 1) * w * .8; ring = .0022 * np.sin((Z + .16 * v) * 105)
            return np.maximum(np.maximum(e + ring, -Z), Z - .205 + .055 * v)
        F.fn((cx - .12, cy - .22, 0), (cx + .12, cy + .30, .27), hoof, k=.018)
        F.ball((cx, cy - .045, .205), (.086, .118, .028), (-20, 0, 0), k=.035)             # coronet
    F.fn((x - .012, y1 - .02, -.02), (x + .012, y1 + .33, .20), lambda X, Y, Z: np.maximum(np.abs(X - x) - .010 - .02 * np.clip(Y - y1 - .12, 0, 1), Z - .19), k=.012, mode="sub")
    F.fn((x - .3, y1 - .35, -.2), (x + .3, y1 + .5, .0), lambda X, Y, Z: Z + 0 * X + 0 * Y, k=0.0, mode="sub")


def poly_sdf(p, poly):
    """Signed distance from (n, 2) points to a closed polygon."""
    p = np.asarray(p, S.F); a = np.asarray(poly, S.F); b = np.roll(a, -1, 0); d = np.full(len(p), 1e9, S.F); s = np.ones(len(p), S.F)
    for u, v in zip(a, b):
        e = v - u; w = p - u; t = np.clip((w @ e) / max(e @ e, 1e-12), 0, 1); q = w - t[:, None] * e; d = np.minimum(d, (q * q).sum(1))
        c1, c2, c3 = p[:, 1] >= u[1], p[:, 1] < v[1], e[0] * w[:, 1] > e[1] * w[:, 0]; s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def ox_skin(v, n, pose, seed):
    """What the wax modeller would press in: ribs, neck folds, veins, a little hair on poll and shoulder."""
    x, y, z = v.T; side = S.smoothstep(.30, .60, np.abs(x)); d = np.zeros(len(v), S.F)
    ribs = side * S.smoothstep(-1.0, -.55, y) * S.smoothstep(.62, .15, y) * S.smoothstep(1.65, 2.0, z) * S.smoothstep(3.15, 2.8, z); d += ribs * .009 * np.sin((y + (z - 2.4) * -.22 + .02 * S.vnoise(v, .4, seed)) * 2 * math.pi / .215) * (.6 + .7 * S.vnoise(v, .45, seed))
    def folds(a, b, width, length, sd, sharp=2.0):          # creases running along b, spaced irregularly across a
        q = np.stack([a / width + .55 * S.vnoise(np.stack([a, b], 1), .5, sd), b / length, x * 0 + sd], 1); r = 1 - np.abs(S.vnoise(q, 1.0, sd + 3)) * 1.7; return np.clip(r, 0, 1) ** sharp
    fold = S.smoothstep(1.2, 1.5, y) * S.smoothstep(2.5, 2.1, y) * S.smoothstep(3.3, 2.9, z) * S.smoothstep(.10, .22, np.abs(x)); d -= fold * .034 * folds(y + (z - 2.6) * .55, z - y * .5, .17, 1.1, seed + 11, 1.5)
    dl = S.smoothstep(2.35, 1.95, z) * S.smoothstep(.95, 1.25, y) * S.smoothstep(.40, .22, np.abs(x)); a = y * .9 - (z - 1.8) * .5; d += dl * (.020 * S.fbm(np.stack([a / .15, (z + y) / .9, np.sign(x) * 3], 1), 1.0, 2, .4, seed + 1) - .026 * folds(a, z + y, .15, 1.0, seed + 17, 1.5))
    fl = S.smoothstep(-1.25, -1.0, y) * S.smoothstep(-.45, -.7, y) * S.smoothstep(2.5, 2.2, z) * S.smoothstep(1.7, 1.95, z) * side; d -= fl * .028 * folds(y * .8 + z * .75, z - y, .15, .8, seed + 23, 1.5)
    sh = S.smoothstep(.15, .40, y) * S.smoothstep(1.15, .85, y) * S.smoothstep(1.75, 2.0, z) * S.smoothstep(3.35, 3.0, z) * side; d -= sh * .024 * folds(y - (z - 2.4) * .30, z, .19, .9, seed + 29, 1.6)          # hide gathered over the shoulder
    ha = S.smoothstep(-1.35, -1.6, y) * S.smoothstep(1.7, 2.0, z) * S.smoothstep(3.1, 2.7, z) * side; d -= ha * .016 * folds(y + z * .5, z, .24, 1.0, seed + 37, 1.6)
    coat = np.clip(S.smoothstep(.95, 1.5, y) * S.smoothstep(2.4, 1.9, y) * S.smoothstep(2.7, 3.2, z) + S.smoothstep(2.3, 1.8, z) * S.smoothstep(1.0, 1.3, y) * .8 + S.smoothstep(3.55, 3.75, z) * S.smoothstep(1.9, 2.2, y) * .5, 0, 1); lock = np.stack([x / .065 + .5 * S.vnoise(v, .3, seed + 41), y / .070 + z / .30, z / .26], 1); d += coat * .0105 * (np.abs(S.fbm(lock, 1.0, 2, .5, seed + 43)) * 2.2 - .5)
    return v + n * (d + .0055 * S.fbm(v, .16, 3, .55, seed + 5) * S.smoothstep(.5, 1.0, z))[:, None]


def build_ox(pose, seed, vox=0.02):
    F = ox_field(pose, vox); v, f = F.mesh(); v = S.relax(v, f, 5); n = S.normals(v, f); cf, cw = F.cavity(v, .035), F.cavity(v, .14)
    v = ox_skin(v, n, pose, seed); v = S.cast_skin(v, S.normals(v, f), seed, .7); v[:, 2] = np.maximum(v[:, 2], 0)
    return v, f, cf, cw


def to_blender(v): return np.stack([-v[:, 0], -v[:, 1], v[:, 2]], 1)      # faces -Y, towards the viewer's side of the model



# ---------------------------------------------------------------- the vessel
BASE, HB, R0 = 3.546, 1 / 6, 30 / (2 * math.pi)       # foot of the bowl, a handbreadth, radius whose line is thirty
WATER = BASE + 4.35 + .005; PETALS, GOURDS, LILY = 28, 300, 3.98


def basin_mesh(seg=1848, rows=430):
    """Bowl, foot ring and lily brim as one casting."""
    outer = [(3.42, -.085, "c"), (3.52, -.105), (4.06, -.105), (4.16, -.085, "c"), (4.17, .02), (4.12, .07, "c"), (4.12, .16), (4.16, .22), (4.24, .40), (4.32, .60, "c"), (4.42, .76), (4.62, 1.08), (R0 - .035, 1.42), (R0, 1.80), (R0, 2.7), (R0, 3.28, "c"),
             (R0 + .022, 3.30), (R0 + .030, 3.335), (R0 + .022, 3.37), (R0 - .006, 3.39, "c"), (R0 - .008, 3.60), (R0 - .002, 3.82, "c"), (R0 + .022, 3.845), (R0 + .030, 3.88), (R0 + .022, 3.915), (R0 + .002, 3.935, "c"), (R0 + .002, 4.10), (R0 + .010, 4.35), (R0 + .038, 4.58), (R0 + .088, 4.77), (R0 + .150, 4.90), (R0 + .200, 4.975), (4.986, 4.995), (4.978, 5.0)]
    inner = [(4.978, 5.0), (4.958, 4.990), (4.905, 4.925), (R0 + .02, 4.78), (R0 - HB + .035, 4.60), (R0 - HB, 4.40), (R0 - HB, 1.75), (R0 - HB - .06, 1.35), (4.28, .92), (3.62, .42), (2.6, HB + .02), (1.2, HB), (0.02, HB)]
    bottom = [(0.02, 0), (2.4, 0), (3.05, .06), (3.38, .10, "c"), (3.42, -.085)]
    P, _ = S.profile([*bottom[:-1], *outer], rows * 4); dens = 1 + 3.2 * S.smoothstep(3.2, 3.32, P[:, 1]) + 1.2 * (P[:, 1] < .7); c_ = np.r_[0, np.cumsum(dens[1:] * np.linalg.norm(np.diff(P, axis=0), axis=1))]; u_ = np.linspace(0, c_[-1], rows); P = np.stack([np.interp(u_, c_, P[:, i]) for i in (0, 1)], 1); Q, _ = S.profile(inner, rows // 3); P = np.vstack([P, Q[1:]]); P[:, 1] += BASE; R, A, Z, f = S.lathe(P, seg); h = Z - BASE; out = np.zeros(len(P), bool); out[:rows] = True; out = out[:, None]
    # lily brim: two overlapping ranks of pointed petals, rolled edges, midrib and veins, the tips curling out
    q = np.clip((h - LILY) / (5.0 - LILY), 0, 1); on = S.smoothstep(LILY - .01, LILY + .05, h); u_ = A * PETALS / (2 * np.pi); inner_ = np.where(out, 1.0, .25)
    def rank(shift, seed):
        k = np.floor(u_ + .5 + shift) % PETALS; t = np.mod(u_ + .5 + shift, 1) - .5; rnd = S.vnoise(np.stack([k * 7.7, k * 0 + seed], -1).reshape(-1, 2), 1.0, seed).reshape(A.shape); t = t + rnd * .025 * q
        w = (.235 + .235 * np.sin(np.pi * np.clip(q / .84, 0, 1)) ** 1.2) * (1 - np.clip((q - .36) / .64, 0, 1) ** 2.3) + .012; return t, w, w - np.abs(t), rnd
    t1, w1, e1, r1 = rank(0, 4); t2, w2, e2, r2 = rank(.5, 6); pit = 2 * np.pi * R0 / PETALS
    def leaf(t, w, e, r):          # cross-section: rolled rim, dished blade, midrib, fan of veins
        d = e * pit; s_ = np.clip(np.abs(t) / np.maximum(w, .02), 0, 1); fan = t / np.maximum(w, .05); vein = np.cos(fan * 24 + 1.6 * np.sin(q * 4) * np.sign(t)) * S.smoothstep(.02, .10, d) * S.smoothstep(1.0, .75, q) * S.smoothstep(.10, .22, np.abs(fan)); return S.smoothstep(-.022, .034, d) * (.040 + .017 * np.exp(-((d - .026) / .020) ** 2) - .034 * S.smoothstep(.03, .24, d) * (1 - .4 * s_ ** 2) + (.036 * np.exp(-(t * pit / .026) ** 2) - .008 * np.exp(-((np.abs(t) * pit - .055) / .020) ** 2)) * S.smoothstep(1.02, .55, q) + .0062 * vein), S.smoothstep(-.022, .030, d)
    b1, m1 = leaf(t1, w1, e1, r1); b2, m2 = leaf(t2, w2, e2, r2); groove = np.exp(-((e1 * pit + .018) / .016) ** 2) * m2 * .006; blade = np.where(m1 > .5, b1 + .004 + .018 * m2 * 0, b2 * .62 * (1 - m1) + b1) - groove; petal = on * blade * inner_
    top = np.clip((q - .45) / .55, 0, 1) ** 2.6; tip = np.clip(np.exp(-(t1 / .26) ** 2) + .72 * np.exp(-(t2 / .24) ** 2), 0, 1); curl = top * (1 - tip); zone = on; th = t1
    R = R + petal - curl * .050 + np.where(out, .030, .024) * top * tip; Z = Z - top * .052 * (1 - tip) * (1 + .3 * r1)
    # cord moulding under the gourds, twisted
    c = np.exp(-((h - 3.335) / .036) ** 4) * out; R = R + c * .011 * np.sin(A * 252 + (h - 3.335) * 70)
    c = np.exp(-((h - 3.88) / .036) ** 4) * out; R = R + c * .010 * np.sin(A * 252 - (h - 3.88) * 70)
    # loam casting: slightly out of round, joints of the outer mould chased down, square plugs over the chaplet holes, a repair or two
    body = out * S.smoothstep(.1, .35, h) * S.smoothstep(3.28, 3.16, h); d = np.zeros_like(R); rng = np.random.default_rng(11); marks = np.zeros_like(R)
    for k in range(8):
        a0 = k * np.pi / 4 + rng.uniform(-.06, .06) + .22; da = (A - a0 + np.pi) % (2 * np.pi) - np.pi + .004 * np.sin(h * 3 + k) ; s = da * R0; d += body * (.0075 * np.exp(-(s / .011) ** 2) * (.45 + .55 * np.sin(h * 2.3 + k * 2) ** 2) + .004 * np.tanh(s / .02) * np.exp(-(s / .30) ** 2)); marks += body * np.exp(-(s / .02) ** 2) * .5
    for zl in (1.92,): s = h - zl - .008 * np.sin(A * 5); d += body * (.006 * np.exp(-(s / .010) ** 2) * (.4 + .6 * np.sin(A * 9) ** 2) + .003 * np.tanh(s / .02) * np.exp(-(s / .25) ** 2)); marks += body * np.exp(-(s / .018) ** 2) * .5
    for k in range(34):
        a0, z0, w, hh, sk = rng.uniform(0, 2 * np.pi), rng.uniform(1.2, 3.05), rng.uniform(.045, .085), rng.uniform(.04, .075), rng.uniform(-.25, .25); da = ((A - a0 + np.pi) % (2 * np.pi) - np.pi) * R0; dz = h - z0; u, v = da + sk * dz, dz - sk * da
        e = np.maximum(np.abs(u) / w, np.abs(v) / hh); near = np.exp(-((e - 1) / .10) ** 2); d += body * (-.0055 * near + .0022 * (e < 1)); marks += body * near * .8
    R = R + d; oval = 1 + .0016 * np.cos(2 * A + .7) * S.smoothstep(4.9, 4.3, h) * S.smoothstep(0, 1, h); R = R * oval; v = S.polar(R, A, Z); n = S.normals(v, f)
    v = S.cast_skin(v, n, 3, 1.0, 1.4); n = S.normals(v, f)
    # keep the measured numbers exact: ten across the brim, five high
    rr = np.hypot(v[:, 0], v[:, 1]); k = 1 + (5.0 / rr.max() - 1) * S.smoothstep(3.95, 4.95, h.ravel()); v[:, 0] *= k; v[:, 1] *= k
    H = h.ravel(); O = np.repeat(out, seg, 1).ravel(); a_, th_ = A.ravel(), th.ravel(); edge_ = np.maximum(np.exp(-((e1 * pit - .02) / .016) ** 2), np.exp(-((e2 * pit - .02) / .016) ** 2) * (e1 < 0)).ravel(); p2 = np.stack([a_ * R0, H], 1)
    ground = zone.ravel() * np.clip(1.1 - petal.ravel() / .020, 0, 1); warp = .22 * S.vnoise(np.stack([a_ * R0 / .5, H / .35], 1), 1.0, 31); drip = S.fbm(np.stack([a_ * R0 / .10 + warp, H / 2.6 + .7 * S.vnoise(np.stack([a_ * R0 / .07, H * 0], 1), 1.0, 33)], 1), 1.0, 4, .5, 5); blot = S.fbm(v, .9, 5, .6, 8); fine = S.fbm(v, .09, 3, .6, 9)
    runs = S.smoothstep(.05, .55, drip + .25 * np.cos((a_ * PETALS)) * .8) * S.smoothstep(.5, 3.4, H) * (H < 3.96)
    W = np.zeros((len(v), 3), S.F); W[:, 0] = np.where(O, .85 * S.smoothstep(4.90, 4.99, H) + edge_ * .60 * zone.ravel() + .55 * np.exp(-((H - 3.335) / .025) ** 2) + .5 * np.exp(-((H - 3.88) / .025) ** 2) + .55 * np.exp(-((H + .10) / .03) ** 2), .5 * S.smoothstep(4.86, 4.98, H)) * (.75 + .45 * blot)
    W[:, 1] = np.where(O, .75 * ground + .50 * np.exp(-((H - 3.42) / .03) ** 2) + .50 * np.exp(-((H - 3.80) / .02) ** 2) + .55 * np.exp(-((H - 3.95) / .02) ** 2) + .35 * np.exp(-((H - 3.6) / .03) ** 2) + .70 * np.exp(-((H - .62) / .05) ** 2) + .9 * (H < .1) * (rr < 3.44) + .35 * runs + marks.ravel() * .55, .45 * S.smoothstep(.9, .2, H) + .85 * np.exp(-((H - 4.33) / .05) ** 2)) + .12 * fine
    W[:, 2] = np.where(O, .62 * runs * S.smoothstep(-.2, .4, blot) + .45 * ground * S.smoothstep(-.3, .3, blot) + .35 * S.smoothstep(.2, .6, blot) * S.smoothstep(1.4, .5, H), .75 * np.exp(-((H - 4.40) / .09) ** 2) * S.smoothstep(-.6, .3, blot + fine) + .42 * S.smoothstep(4.3, 4.0, H)) + .1 * fine
    return v, f, W


def gourd_meshes():
    """Three colocynth gourds with stalk and blossom scar, faintly ribbed, as they come out of one wax mould and two retouched ones."""
    out = []
    for i in range(3):
        P, _ = S.profile([(.0006, -.0625), (.006, -.0615), (.012, -.057), (.030, -.045), (.041, -.018), (.0405, .010), (.031, .034), (.017, .046), (.0095, .053), (.0085, .060), (.0065, .0625), (.0006, .0628)], 26); R, A, Z, f = S.lathe(P, 28); g = np.clip(R / .041, 0, 1)
        R = R * (1 + .055 * np.cos(A * 8 + i) * g ** 2) * (1 + .03 * np.sin(A * 2 + i * 2)); v = S.polar(R, A, Z); v[:, 0] += [.0, .004, -.003][i] * np.sin((v[:, 2] + .06) * 25); v[:, 1] += .003 * i * np.cos(v[:, 2] * 30); n = S.normals(v, f)
        gv = np.clip(-np.cos(A.ravel() * 8 + i), 0, 1) * g.ravel(); w = np.stack([.75 * np.clip(n[:, 1] * -1, 0, 1) ** 2 * (1 - gv * .5), .25 * gv + .8 * S.smoothstep(.25, -.5, -n[:, 1]) + .45 * np.exp(-((v[:, 2] - .046) / .006) ** 2), .30 * gv + .25 * S.smoothstep(.1, .8, n[:, 2])], 1); out.append((v, f, w))
    return out


def water_mesh():
    """Still water with a breath of wind on it and a meniscus at the wall."""
    r = np.r_[0.001, np.linspace(.06, 4.45, 90), np.linspace(4.47, R0 - HB + .022, 26)]; R, A, Z, f = S.lathe(np.stack([r, np.zeros_like(r)], 1), 420); v = S.polar(R, A, Z); q = v[:, :2] @ np.array([[.8, .6], [-.6, .8]])
    calm = S.smoothstep(4.6, 3.6, R.ravel()) * .6 + .4; v[:, 2] = WATER + calm * (.0042 * S.vnoise(q / np.array([.55, 1.0]), .55, 3) + .0024 * S.vnoise(q / np.array([.5, 1.0]), .23, 5) + .0009 * S.vnoise(q, .09, 6)) + .018 * np.exp(-(R0 - HB - R.ravel()) / .025) * (R.ravel() > 4.4); return v, f


def ox_wear(v, n, cf, cw, ao, seed):
    """Touched parts bright: muzzle, brow, horns, shoulder, knees. Drips from the brim down rump, back and flanks."""
    W = S.wear_from(v, n, cf, cw, ao, 0, seed); x, y, z = v.T; b = S.fbm(v, .6, 4, .55, seed + 70)
    hand = np.clip(S.smoothstep(2.35, 2.75, y) * .75 + S.smoothstep(3.75, 3.9, z) * S.smoothstep(2.0, 2.3, y) * .4 + .45 * S.smoothstep(.9, 1.4, y) * S.smoothstep(1.9, 2.5, z) * S.smoothstep(3.4, 2.9, z) * S.smoothstep(.35, .55, np.abs(x)) + .35 * S.smoothstep(.2, 1.0, n[:, 1]) * S.smoothstep(1.4, .8, z), 0, 1) * np.clip(1 - ao * 1.4, 0, 1) * np.clip(1 - np.clip(cf, 0, 1) * 4, 0, 1)
    W[:, 0] = np.clip(W[:, 0] + hand * (.50 + .45 * b), 0, 1); tarn = S.smoothstep(-.15, .45, S.fbm(v, .75, 5, .62, seed + 90)); run = S.smoothstep(.0, .5, S.fbm(np.stack([y / .10, z / 1.3, np.sign(x) * 5], 1), 1.0, 4, .6, seed + 80)); W[:, 2] = np.clip(W[:, 2] + S.smoothstep(.2, -.6, y) * run * S.smoothstep(1.3, 3.2, z) * .30 + S.smoothstep(.5, .95, n[:, 2]) * S.smoothstep(.0, -.8, y) * .22 * np.clip(.5 + 1.6 * S.fbm(v, .22, 4, .6, seed + 85), 0, 1), 0, 1) * (1 - .8 * W[:, 0]); W[:, 1] = np.clip(W[:, 1] * 1.55 + np.clip(cw, 0, 1) * 1.6 + tarn * .46 * (1 - hand) + .30 * S.smoothstep(-.1, -.8, n[:, 2]) + S.smoothstep(.55, .0, z) * .35 * (1 + b), 0, 1) * (1 - .55 * hand); return W


def places():
    """Same spots as the measured model: three to a side, hindquarters inward. Returns (matrix in Blender space, pose)."""
    out = []
    for q in range(4):
        for i, k in enumerate((-1, 0, 1)): out.append((core.V(-36, 0, 38), Matrix.Rotation(q * math.pi / 2, 4, "Z") @ Matrix.Translation((k * 2.15, -5.0, 0)), (i + q * 2) % 3 if q % 2 == 0 else (2 - i + q) % 3))
    return [(Matrix.Translation(c) @ m, p) for c, m, p in out]


def build(vox=.0135, web=True):
    core.reset(); objs, low = [], []; C = Matrix.Translation(core.V(-36, 0, 38)); add = lambda n, me, m, part, dst: dst.append(S.obj(n, me, m, "tmp.sea", part))
    v, f, w = basin_mesh(); me = S.decimated(S.to_mesh("sea.basin", v, f, "bronze", w), 1150000, "sea.basin"); me.shade_smooth(); S.box_uv(me); add("sea.basin", me, C, "basin", objs); print("basin", len(f) * 2, "tris", v.min(0).round(3), v.max(0).round(3), flush=True)
    G = [S.box_uv(S.to_mesh(f"sea.gourd{i}", *a[:2], "bronze", a[2])) for i, a in enumerate(gourd_meshes())]; rng = np.random.default_rng(2); spots = []
    for row, z in enumerate((3.705, 3.50)):
        for i in range(GOURDS):
            a = (i + row * .5) / GOURDS * 2 * math.pi + rng.normal(0, .0005); r = R0 + .020; m = C @ Matrix.Translation((r * math.cos(a), r * math.sin(a), BASE + z + rng.normal(0, .002))) @ Matrix.Rotation(a + math.pi / 2, 4, "Z") @ Matrix.Rotation(-.10 + rng.normal(0, .03), 4, "X") @ Matrix.Rotation(rng.normal(0, .05), 4, "Y"); k = int(rng.integers(3)); spots.append((m, k)); add("sea.gourd", G[k], m, "gourd", objs)
    v, f = water_mesh(); add("sea.water", S.box_uv(S.to_mesh("sea.water", v, f, "water")), C, "water", objs); oxen = []
    for i, p in enumerate(POSES):
        v, f, cf, cw = build_ox(p, i, vox); n = S.normals(v, f); t = S.to_mesh("ao", v, f); vv, tt = S.arrays(t); ao = S.occlusion(v[::1], n, [(S.BVHTree.FromPolygons(vv.tolist(), tt.tolist()), None)], 12, .55) if AO else np.zeros(len(v)); W = ox_wear(v, n, cf, cw, ao, i); me = S.to_mesh(f"sea.ox{i}", to_blender(v), f, "bronze", W); me = S.decimated(me, 310000, f"sea.ox{i}"); me.shade_smooth(); oxen.append(S.box_uv(me)); print("ox", i, len(S.arrays(me)[1]), "tris", v.min(0).round(3), v.max(0).round(3), flush=True)
    for m, p in places(): add("sea.ox", oxen[p], m, "ox", objs)
    lo, hi = core.bounds(objs); print("sea bounds", lo.round(3), hi.round(3), flush=True)
    core.save_asset("sea", objs, [("tmp.sea", p) for p in ("basin", "gourd", "petal", "ox", "water")], "Brim 10.00 across, bowl 5.00 high above a foot ring 0.105 deep that rests on the twelve backs, line of 30 at the body, wall 1/6. Lily petals are part of the bowl casting. Two rows of 300 gourds.")
    if web: web_copy(objs, oxen, spots)
    return objs


def shots(out, names, w=800, h=560, spp=32):
    """Judging renders of the saved asset with the finished materials."""
    core.reset(); col = core.load_asset("sea"); S.preview(list(col.all_objects)); S.court_light(sun=(.80, 0, -.75)); c = core.V(-36, 0, 38); P = lambda x, y, z: Vector(c) + Vector((x, y, z))
    views = {"wide": (P(9.5, -17.5, 4.3), P(0, -.4, 4.1), 42), "oxen": (P(5.2, -12.2, 3.1), P(.3, -6.2, 2.9), 40), "rim": (P(2.6, -9.6, 8.9), P(.2, -4.6, 7.9), 50), "top": (P(7, -12, 14), P(0, 0, 7.4), 45), "head": (P(1.9, -10.2, 3.9), P(.05, -7.7, 3.35), 50), "under": (P(5.2, -7.2, 2.0), P(1.6, -2.6, 3.0), 32)}
    for k in names: S.eye(*views[k]); core.render(pathlib.Path(out) / f"sea_{k}.png", w, h, spp)


AO = True


def web_basin(seg=1848, rows=430, per=6):
    """Reduced bowl in three pieces: plain body and inside with tinted vertices, and a brim whose map repeats with every petal."""
    v, f, w = basin_mesh(seg, rows); nr = len(v) // seg; V = v.reshape(nr, seg, 3); W = w.reshape(nr, seg, 3); step = seg // (PETALS * per); prof = np.stack([np.hypot(V[..., 0], V[..., 1]).mean(1), V[..., 2].mean(1)], 1); start = int(np.argmin(np.abs(prof[:rows, 1] - BASE - 3.24))); cols = np.arange(0, seg, step); n = len(cols); out = []
    def quads(r): i = np.arange(r * n).reshape(r, n); return i, np.roll(i, -1, 1)
    for name, ids in (("body", S.thin(prof[:start + 1], .012)), ("inside", [rows - 1 + k for k in S.thin(prof[rows - 1:], .012)])):
        i, j = quads(len(ids)); q = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4); p = V[ids][:, cols].copy(); a = np.arctan2(p[..., 1], p[..., 0])
        for k in (0, -1):                                     # meet the brim ring exactly
            if ids[k] in (start, rows - 1): p[k] = np.stack([np.cos(a[k]) * prof[ids[k], 0], np.sin(a[k]) * prof[ids[k], 0], np.full(n, prof[ids[k], 1])], 1)
        out.append(S.web_mesh(S.to_mesh("web.basin." + name, p.reshape(-1, 3), q, "bronze", W[ids][:, cols].reshape(-1, 3)), "bronze"))
    ids = [start + k for k in S.thin(prof[start:rows], .010)]; r = len(ids); a = cols / seg * 2 * np.pi; p = np.stack([np.cos(a)[None] * prof[ids, :1], np.sin(a)[None] * prof[ids, :1], np.repeat(prof[ids, 1:], n, 1)], -1); i, j = quads(r); order = np.arange(n).reshape(PETALS, per); q = np.concatenate([np.stack([i[:-1][:, c], j[:-1][:, c], j[1:][:, c], i[1:][:, c]], -1).reshape(-1, 4) for c in order]); hs = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof[ids], axis=0), axis=1))]; hs = hs / hs[-1]
    u0 = np.tile(np.arange(per) / per, r - 1); v0 = np.repeat(hs[:-1], per); v1 = np.repeat(hs[1:], per); uv = np.stack([np.stack([u0, v0], 1), np.stack([u0 + 1 / per, v0], 1), np.stack([u0 + 1 / per, v1], 1), np.stack([u0, v1], 1)], 1); me = S.to_mesh("web.basin.brim", p.reshape(-1, 3), q, "bronze"); me.uv_layers.new(name="bake").data.foreach_set("uv", np.tile(uv, (PETALS, 1, 1)).astype(S.F).ravel())
    c = np.arange(-24, seg // PETALS + 25) % seg; hv = V[start - 6:rows][:, c]; g = np.arange(hv.shape[0] * len(c)).reshape(hv.shape[0], len(c)); hf = np.stack([g[:-1, :-1], g[:-1, 1:], g[1:, 1:], g[1:, :-1]], -1).reshape(-1, 4); hi = S.to_mesh("brim.high", hv.reshape(-1, 3), hf, "bronze"); nor, col = S.bake_normal(hi, me, 1024, .10, "brim", first=per * (r - 1), paint=S.tint(W[start - 6:rows][:, c].reshape(-1, 3))); col = col[::2, ::2].copy(); cut = int(len(col) * .60); col[cut:] = col[cut:].mean(1, keepdims=True); out.append(S.web_mesh(me, "bronze", nor, col)); return out


def web_copy(objs, oxen, spots):
    C = Matrix.Translation(core.V(-36, 0, 38)); out = []; add = lambda n, me, m, part: out.append(S.obj(n, me, m, "tmp.sea", part))
    for me in web_basin(): add("basin", me, C, "basin")
    for i, o in enumerate(oxen): l = S.decimated(o, 4700, f"web.ox{i}"); l.shade_smooth(); nm = S.bake_normal(o, l, 1024, .05, f"ox{i}.nor"); oxen[i] = S.web_mesh(l, "bronze", nm)
    for m, p in places(): add("ox", oxen[p], m, "ox")
    P, _ = S.profile([(.001, -.0615), (.034, -.036), (.036, .020), (.001, .0625)], 4); R, A, Z, f = S.lathe(P, 5); g = S.web_mesh(S.to_mesh("web.gourd", S.polar(R, A, Z), f, "bronze"), "bronze")
    for m, k in spots: add("gourd", g, m, "gourd")
    r = np.array([.01, 1.5, 3, R0 - HB + .02]); R, A, Z, f = S.lathe(np.stack([r, np.zeros_like(r) + WATER], 1), 48); add("water", S.web_mesh(S.to_mesh("web.water", S.polar(R, A, Z), f, "water"), "water"), C, "water"); S.save_glb("sea", out, 90000)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "ox":
    import time
    core.reset(); vox = float(sys.argv[3]) if len(sys.argv) > 3 else .022; out = pathlib.Path(sys.argv[2])
    for i in map(int, (sys.argv[4] if len(sys.argv) > 4 else "0").split(",")):
        t = time.time(); v, f, cf, cw = build_ox(POSES[i], i, vox); n = S.normals(v, f); print("ox", i, len(v), v.min(0), v.max(0), round(time.time() - t, 1), flush=True)
        w = ox_wear(v, n, cf, cw, np.zeros(len(v)), i); me = S.to_mesh(f"ox{i}", to_blender(v), f, "bronze", w); o = S.obj("ox", me, Matrix.Translation((i * 3.4, 0, 0)))
    if "quick" in sys.argv:
        it = [(S.arrays(o.data)[0] + np.array(o.location), S.arrays(o.data)[1], S.get_wear(o.data)) for o in bpy.data.objects if o.name.startswith("ox")]
        S.quick(out / "quick.png", it, [(90, 4), (35, 12), (75, 5, (0, -2.6, 3.2), 1.0), (35, 8, (0, -2.6, 3.2), 1.4)]); sys.exit()
    clay = "clay" in sys.argv
    if clay:
        m = bpy.data.materials.new("clay"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.36, .33, .30, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .55
        for x in bpy.data.meshes:
            if x.name.startswith("ox"): x.materials[0] = m
    else: S.preview([o for o in bpy.data.objects if o.type == "MESH"])
    S.court_light(); views = {"side": ((11, -.6, 2.4), (0, -.6, 2.0), 50), "q": ((6.5, -8.5, 3.0), (0, -.6, 2.05), 50), "rear": ((5.5, 8.0, 3.2), (0, .3, 1.9), 50), "front": ((1.2, -11, 2.2), (0, 0, 2.05), 50), "head": ((2.6, -6.4, 3.6), (0, -2.55, 3.2), 60)}
    for k in (sys.argv[5] if len(sys.argv) > 5 else "side,q").split(","): S.eye(*views[k]); core.render(out / f"ox_{k}.png", 900, 700, 32)

elif __name__ == "__main__" and "shot" in sys.argv:
    i = sys.argv.index("shot")
    shots(sys.argv[i + 1], sys.argv[i + 2].split(","))
elif __name__ == "__main__" and "noweb" in sys.argv: build(web=False)
elif __name__ == "__main__": build()
