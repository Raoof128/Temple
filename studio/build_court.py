"""Court hangings of fine twined linen, the embroidered gate screen, and the cords and pegs.

  python build_court.py [test]      test: only the south-east corner, for quick looks
"""
import math, sys
import bpy, numpy as np
import core, cloth_lib as C
from cloth_lib import noise, Cloth, Mesh

TOP, EYE, DU = 4.965, 4.865, 0.075  # upper edge, eyelet height, thread grid of the simulation
MAPS = lambda n: {k: core.TEX / f"woven_{n}" / f"{k}.png" for k in ("diff", "nor", "rough")}
S = core.shared


def hang(name, L, posts, seed, fullness=.055, face=-.15, wind=1.0, grid=DU, seams=()):
    """One hanging of run length L, with posts at y = 0. Hooks sit on every post and along the rod between."""
    H = C.spaced(sorted(set([.05, L - .05] + [p for p in posts if .3 < p < L - .3])), .72, .98, seed); rg = np.random.default_rng(seed + 1); y = [face - .055 if min(abs(h - p) for p in posts) < .3 else -.09 - .02 * rg.random() for h in H]; b = []
    for p in posts: b += [[p, 0, 2.53, .15, .15, 2.43, .02], [p, 0, 4.145, .17, .17, .045, .01], [p, 0, 4.345, .17, .17, .045, .01], [p, 0, .07, .35, .35, .07, .02]]
    print("[court]", name); return (*C.panel(H, 5, TOP, EYE, y, seed, fullness, grid, wind, seams=seams, boxes=b, caps=[[-1, 0, 4.92, L + 1, 0, 4.92, .045]]), posts)


def wear(P, us, vs, seed):
    """Dust at the hem, a splash line above it, faint handling at the top, thread lots by length of cloth."""
    U, V = np.meshgrid(us, vs); W = np.zeros((*U.shape, 4)); z = P[..., 2]; line = .28 + .22 * noise(U * .7, 0, seed + 1) + .10 * noise(U * 3, 0, seed + 2)
    W[..., 0] = np.clip(.62 * np.exp(-np.clip(z, 0, 9) / (np.clip(line, .08, 1) * .9)) + .16 * np.exp(-z / 1.1) + .05 * noise(U * 1.1, V * .8, seed + 3) + .03, 0, .8); W[..., 1] = np.clip(.05 * noise(U * .6, V * .5, seed + 6) + .03, 0, .2)
    piece = np.floor(U / 11.3 + (V > 2.52) * .47).astype(int); W[..., 2] = .055 * C._hash(piece, (V > 2.52).astype(int), seed); return W


def dress(M, F, c, tgt, posts, place, seams, seed, mats, web, flip, uoff=0.0, fine=1):
    """Turn a simulated cloth into a hemmed sheet with stitches, seams and hooks, set in the world by `place`."""
    P = c.grid(); us, vs = c.us.astype(float), c.vs.astype(float); PW = place(P)
    if fine > 1: iu, iv = np.linspace(0, c.nu - 1, (c.nu - 1) * fine + 1), np.linspace(0, c.nv - 1, (c.nv - 1) * fine + 1); PW, P, us, vs = C.resample(PW, iu, iv), C.resample(P, iu, iv), np.interp(iu, range(c.nu), us), np.interp(iv, range(c.nv), vs)
    uvf = (lambda u, v: (u + uoff, v)); W = wear(P, us, vs, seed)
    if flip: PW, us2, W = PW[:, ::-1], us[::-1], W[:, ::-1]
    else: us2 = us
    N = C.sheet(M, PW, us2, vs, hem=dict(bottom=.15, top=.13, left=.08, right=.08), thick=.013, wear=W, uvf=uvf)
    for k, v in enumerate((.145, 4.875)): j = int(np.argmin(np.abs(vs - v))); C.stitches(F, PW[j] + N[j] * .001, N[j], pitch=.075, l=.040, r=.0042, wear=(.15, 0, 0, 0), seed=seed + k)
    for sv in seams:  # flat seam between two loom widths: a narrow lapped strip and two rows of stitches
        a = np.linspace(sv - .035, sv + .035, 7); q = np.interp(a, vs, np.arange(len(vs))); S_ = C.resample(PW, np.arange(PW.shape[1]), q); n = C.normals(S_); h = np.array([-.001, .006, .0095, .010, .0095, .006, -.001])[:, None, None]; M.add(S_ + n * h, C.quads(7, S_.shape[1]), np.stack(uvf(*np.meshgrid(us2, a)), -1), C.resample(W, np.arange(W.shape[1]), q).reshape(-1, 4))
        for i, row in enumerate((1, 5)): C.stitches(F, S_[row] + n[row] * h[row], n[row], pitch=.06, l=.034, r=.0036, slant=.5, seed=seed + 7 + i)
    # hooks: an S over the rod, or a staple in a post, piercing the heading below its edge
    for x, y, z in tgt:
        post = min(abs(x - p) for p in posts) < .3
        if post: q = [(-.13, 4.955), (-.165, 4.955), (y + .02, 4.93), (y + .012, z + .012), (y - .004, z - .018), (y - .030, z - .020), (y - .044, z + .004), (y - .040, z + .03)]
        else: t = np.linspace(-.5, math.pi, 8); q = [(.066 * math.cos(a), 4.92 + .066 * math.sin(a)) for a in t] + [(y + .012, z + .015), (y - .004, z - .018), (y - .030, z - .020), (y - .044, z + .004), (y - .040, z + .03)]
        yy = Yk = C.build_spline(q, 5); G_ = np.stack([np.full(len(yy), x) + .012 * noise(np.arange(len(yy)) * .2, x), yy[:, 0], yy[:, 1]], 1); C.tube(mats["hooks"], place(G_[None])[0], .0125, 8)
    C.web_sheet(web["mesh"], c, place, web["du"], web["rows"], uvf, flip)


def rope_and_peg(R, B, a, b, seed, web, r=.03):
    """A guy rope from a (tied to the post or the cover) to a driven bronze peg near b, with hitch and tail."""
    rg = np.random.default_rng(seed); a, b = np.array(a, float), np.array(b, float); out = b - a; out[2] = 0; out /= np.linalg.norm(out); side = np.cross([0, 0, 1], out); lean = out * rg.uniform(.10, .26) + side * rg.normal(0, .05); axis = np.array([lean[0], lean[1], 1.0]); axis /= np.linalg.norm(axis); yaw = rg.uniform(0, 6.28); g = np.array([b[0], b[1], 0]) + side * rg.normal(0, .04)
    # peg: hammered square bar, spread head, slight bend; two thirds in the ground
    hd = rg.uniform(.30, .37); z = np.array([-.18, 0, .12, .22, .29, .315, .34, .352]); hw = np.array([.022, .034, .037, .040, .046, .064, .066, .050]) * rg.uniform(.92, 1.08); e = np.cross(axis, side); X, Y = side * math.cos(yaw) + e * math.sin(yaw), -side * math.sin(yaw) + e * math.cos(yaw); n = 16; th = np.arange(n + 1) / n * 2 * np.pi; cs, sn = np.cos(th), np.sin(th); sq = 1 / np.maximum(np.abs(cs), np.abs(sn)) ** .72
    P = np.stack([g + axis * zz * hd / .352 + out * .012 * math.sin(zz * 9) + (X * (cs * sq)[:, None] + Y * (sn * sq)[:, None]) * h * (1 + .05 * noise(th[:, None] * 1.3, zz * 9 + seed, seed)) for zz, h in zip(z, hw)]); B.add(P, C.quads(len(z), n + 1), np.stack(np.meshgrid(th * .04, z), -1)); top = g + axis * hd; B.add(np.concatenate([P[-1][:-1], (top + axis * .012)[None]]), np.array([[i, (i + 1) % n, n] for i in range(n)]))
    tie = g + axis * hd * .66; L = np.linalg.norm(a - tie); t = np.linspace(0, 1, 40)[:, None]; p = a * (1 - t) + tie * t; p[:, 2] -= (.012 * L * 4 * t * (1 - t))[:, 0] * rg.uniform(.4, 1.8); turns = np.linspace(0, 2 * np.pi * 2.4, 34); rr = .062 + .0 * turns; coil = tie + axis * np.linspace(.03, -.035, 34)[:, None] + (X * np.cos(turns)[:, None] + Y * np.sin(turns)[:, None]) * rr[:, None]
    start = np.argmin(np.linalg.norm(coil[:12] - p[-3], axis=1)); path = np.concatenate([p[:-2], coil[start:]]); C.twisted(R, path, r, seed=seed, pitch=.20, wear=(.10, 0, .06 * rg.normal(), 0))
    k = p[-6]; d = (a - tie) / L; q = np.linspace(0, 2 * np.pi * 2.6, 40); f1, f2 = side, np.cross(d, side); knot = k + d * np.linspace(-.05, .06, 40)[:, None] + (f1 * np.cos(q)[:, None] + f2 * np.sin(q)[:, None]) * (r * 1.7); drop = np.cumsum(np.concatenate([[knot[-1] - knot[-1]], np.tile(-axis * .02 + out * .008 + side * rg.normal(0, .010), (12, 1))]), 0) + knot[-1]; drop[:, 2] = np.maximum(drop[:, 2], .03)
    C.twisted(R, np.concatenate([knot, drop[1:]]), r * .82, seed=seed + 1, pitch=.17, wear=(.15, 0, 0, 0)); end = drop[-1]
    for i in range(7): v = -axis * rg.uniform(.05, .09) + rg.normal(0, .02, 3); w = np.stack([end - v * .2, end + v * .5, end + v + rg.normal(0, .012, 3)]); w[:, 2] = np.maximum(w[:, 2], .015); C.tube(R, w, .005, 4, caps=False)
    web["rope"].append((a, tie, p[20])); web["peg"].append((g, axis, hd))


def ends_loop(R, a, d, seed, r=.03, post=None):
    """Turns of the cord round the head of a post."""
    x, y, z = a; n = 90; t = np.linspace(0, 2 * np.pi * 2.3, n) + math.atan2(d[1], d[0]); k = 1 / np.maximum(np.abs(np.cos(t)), np.abs(np.sin(t))); k = np.minimum(k, 1.22); q = np.stack([x + (.15 + r) * k * np.cos(t), y + (.15 + r) * k * np.sin(t), z + np.linspace(-.05, .07, n)], 1); C.twisted(R, q, r, seed=seed, pitch=.20)




def main():
    test = "test" in sys.argv; s = core.reset(); bpy.context.preferences.filepaths.save_version = 0
    linen = C.fabric("court_linen", MAPS("linen"), (1.22, 1.22), lib="linen", translucent=.30, sheen=.06, normal=.9, patchy=.09, detail=[(5, .10, .02)], dust=(.50, .36, .22), spec=.2)
    screen = C.fabric("court_screen", MAPS("screen"), (5, 5), lib="screen", translucent=.12, sheen=.12, normal=1.1, patchy=.10, detail=[(4, .10, .02)], dust=(.50, .36, .22), spec=.2)
    thread = C.simple("court_thread", (.62, .54, .40), .85, lib="linen"); rope = C.simple("court_rope", (.46, .36, .22), .9, bump=(60, .5), vary=.35, lib="linen"); silver, bronze = S("silver"), S("bronze")
    objs, webs = [], []; report = {}
    def item(comp, part, L, posts, place, seed, seams, flip, mat, webmat, full=.055, du=.115, uoff=0.0, fine=1, wind=1.0, layer=0):
        c, tgt, ps = hang(part, L, posts, seed, fullness=full, seams=seams, wind=wind); M, F, Hk = Mesh(), Mesh(), Mesh(); w = dict(du=du, rows=[0, .5, 1.2, 2, 2.8, 3.6, 4.4, 4.75, 5], mesh=Mesh()); dress(M, F, c, tgt, ps, place, seams, seed, dict(hooks=Hk), w, flip, uoff, fine)
        o = [M.object(f"{comp}.{part}", [mat], comp, part), F.object(f"{comp}.{part}.stitching", [thread], comp, part), Hk.object(f"{comp}.{part}.hooks", [silver], comp, part)]; objs.extend(o); webs.append(w["mesh"].object(f"web.{comp}.{part}", [C.web_mat(webmat)], comp, part)); report[part] = core.bounds(o[:1])
    # local (x along run, y towards the posts, z)
    E = lambda x0, y, sgn: (lambda P: np.stack([x0 + P[..., 0], y + sgn * P[..., 1], P[..., 2]], -1)); Nn = lambda x, y0, sgn: (lambda P: np.stack([x + sgn * P[..., 1], y0 + P[..., 0], P[..., 2]], -1))
    seam = [2.52]
    # Blender axes: north is +x, west is +y. South: x = -25, run along y from -50 to 50; posts lie away from the court.
    if not test: item("tab.court", "hangingNorth", 99.5, [y + 49.75 for y in range(-45, 51, 5)] + [-.25], Nn(25, -49.75, 1), 11, seam, True, linen, "linen", uoff=.3)
    if not test: item("tab.court", "hangingWest", 49.68, [x + 24.84 for x in range(-25, 26, 5)], E(-24.84, 50, 1), 23, seam, False, linen, "linen", uoff=.7)
    if test:
        item("tab.court", "hangingSouth", 25, [-.25] + [5 * k - .25 for k in range(1, 6)], Nn(-25, -49.75, -1), 37, seam, False, linen, "linen", uoff=.1)
    else: item("tab.court", "hangingSouth", 99.5, [y + 49.75 for y in range(-50, 46, 5)] + [99.75], Nn(-25, -49.75, -1), 37, seam, False, linen, "linen", uoff=.1)
    item("tab.court", "hangingEastS", 14.86, [-.16, 4.84, 9.84, 14.84], E(-24.84, -50, -1), 41, seam, True, linen, "linen", uoff=.45)
    if not test: item("tab.court", "hangingEastN", 14.86, [.02, 5.02, 10.02, 15.02], E(9.98, -50, -1), 53, seam, True, linen, "linen", uoff=.9)
    item("tab.gate", "screen", 19.96, [.0 - .02 + 0, 4.98, 9.98, 14.98, 19.98], E(-9.98, -50, 1), 67, [], False, screen, "screen", full=.05, du=.105, wind=.8)
    # cords and pegs, at the places the measured model gives
    R, B = Mesh(), Mesh(); w = dict(rope=[], peg=[]); half = 5 + 4 / 24 + .13 + .02 + .13 + .03; zb = 30 + 2 * 4 / 24 + .15
    jobs = [((sx * (half + .5), 1.5 + i * 3.4, 6.5), (sx * (half + 3.1), 1.5 + i * 3.4), None) for sx in (-1, 1) for i in range(9)] + [((-3.9 + i * 2.6, zb + .75, 5.4), (-3.9 + i * 2.6, zb + 3.4), None) for i in range(4)]
    P = [(25 - i * 5, -50) for i in range(10)] + [(-25, -50 + i * 5) for i in range(20)] + [(-25 + i * 5, 50) for i in range(10)] + [(25, 50 - i * 5) for i in range(20)]
    for x, y in P: ox, oy = math.copysign(1, x) if abs(x) == 25 else 0, math.copysign(1, y) if abs(y) == 50 else 0; jobs.append(((x, y, 4.62), (x + ox * 2, y + oy * 2), (ox, oy)))
    assert len(jobs) == 82
    for i, (a, b, post) in enumerate(jobs):
        rr = .024 if post else .032
        if post: d = np.array([*post, 0.0]); d /= np.linalg.norm(d); ends_loop(R, a, d, i, rr); a = np.array(a) + d * (.15 + rr * 1.6)
        rope_and_peg(R, B, a, (*b, 0), 100 + i, w, rr)
    objs += [R.object("tab.pins.cord", [rope], "tab.pins", "cord"), B.object("tab.pins.pin", [bronze], "tab.pins", "pin")]
    WR = Mesh(); [C.tube(WR, np.stack([a, m, b]), .026, 4, caps=False) for a, b, m in w["rope"]]; webs.append(WR.object("web.tab.pins.cord", [C.web_mat("linen")], "tab.pins", "cord")); proto = Mesh(); C.tube(proto, [(0, 0, -.1), (0, 0, .2), (0, 0, .30), (0, 0, .35)], [.03, .038, .062, .05], 8); pm = proto.object("web.pin", [C.web_mat("bronze")], "tab.pins", "pin")
    from mathutils import Matrix, Vector
    for i, (g, ax, hd) in enumerate(w["peg"]): o = pm if i == 0 else bpy.data.objects.new("web.pin", pm.data); (i and bpy.context.scene.collection.objects.link(o)); o["component"], o["part"], o["layer"] = "tab.pins", "pin", 0; o.matrix_world = Matrix.Translation(Vector(g)) @ Vector(ax).to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(i * 1.7, 4, "Z"); webs.append(o)
    bpy.context.view_layer.update()
    for k, (lo, hi) in report.items(): print("[bounds]", k, np.round(lo, 3), np.round(hi, 3), "size", np.round(hi - lo, 3))
    if not test:
        C.name_web(webs); C.export_web("court_hangings", webs); [bpy.data.objects.remove(o) for o in webs]
        core.save_asset("court_hangings", objs, [("tab.court", p) for p in ("hangingNorth", "hangingSouth", "hangingWest", "hangingEastN", "hangingEastS")] + [("tab.gate", "screen"), ("tab.pins", "cord"), ("tab.pins", "pin")],
            "Hangings five cubits high along the cloth. The runs keep 100, 50, 15 and 20 cubits within one percent; about five percent more cloth than the run is taken up in folds, which the text does not state. Silver hooks, stitching and the lapped seam between two loom widths are inferred. Pegs and cords sit where the measured model puts them; lengths and number are not in the text.")
    else: [setattr(o, "hide_render", True) for o in webs]
    return objs


if __name__ == "__main__":
    import contextlib
    with contextlib.nullcontext() if "test" in sys.argv else core.cpu_lock("court"): main()
    if "test" in sys.argv: bpy.ops.wm.save_as_mainfile(filepath="/tmp/claude-0/s/241150495703/scratchpad/cloth/court_test.blend")
