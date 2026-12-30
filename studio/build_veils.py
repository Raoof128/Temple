"""The veil of the Most Holy Place, the screen of the tent door and the two halves of the temple veil.

  python build_veils.py [test]
"""
import math, sys
import bpy, numpy as np
import core, cloth_lib as C
from cloth_lib import noise, Mesh

MAPS = lambda n: {k: core.TEX / f"woven_{n}" / f"{k}.png" for k in ("diff", "nor", "rough")}


def wear(P, us, vs, seed, floor):
    """Indoors: a little floor dust on the hem, hand marks at the parting edges, slow fading."""
    U, V = np.meshgrid(us, vs); W = np.zeros((*U.shape, 4)); z = P[..., 2] - floor; W[..., 0] = np.clip(.22 * np.exp(-z / .22) * (1 + .6 * noise(U * 2, 0, seed)) + .03 * (1 + noise(U * .8, V * .5, seed + 1)), 0, .5)
    e = np.minimum(U - us.min(), us.max() - U); W[..., 1] = np.clip(.10 * np.exp(-e / .25) * np.exp(-((V - 3.2) / 1.2) ** 2) + .04 * (1 + noise(U * .5, V * .4, seed + 2)), 0, .3); W[..., 2] = .035 * noise(U * .35, V * .35, seed + 3); return W


def fringe(M, P, N, us, seed, length=.16, every=.045):
    """Warp ends knotted in small bundles below the hem."""
    rg = np.random.default_rng(seed); p, d = P[0], P[0] - P[2]; d /= np.linalg.norm(d, axis=1, keepdims=True)
    for u in np.arange(us.min() + .03, us.max() - .03, every):
        q = np.interp(u + rg.normal(0, .006), us, np.arange(len(us))); i = int(q); f = q - i; j = min(i + 1, len(us) - 1); a = p[i] * (1 - f) + p[j] * f; dd = d[i] + rg.normal(0, .06, 3); n = N[0, i]; L = length * rg.uniform(.75, 1.2); t = np.linspace(0, 1, 6)[:, None]
        path = a + n * -.006 + dd * L * t + n * (.02 * rg.normal()) * t ** 2 + np.array([rg.normal(0, .012), 0, 0]) * t ** 2; C.tube(M, path, [.0085, .0115, .0075, .0085, .008, .004], 5, wear=(.25, .05, 0, 0))


def one(name, comp, part, c, tgt, place, mats, seed, floor, hooks, uvf, webm, webmat, du, rows, layer=0, thick=.030, fr=True, fine=2):
    PL = c.grid(); iu, iv = np.linspace(0, c.nu - 1, (c.nu - 1) * fine + 1), np.linspace(0, c.nv - 1, (c.nv - 1) * fine + 1); P = place(C.resample(PL, iu, iv)); us, vs = np.interp(iu, range(c.nu), c.us), np.interp(iv, range(c.nv), c.vs); W = wear(P, us, vs, seed, floor); M, F, K, R = Mesh(), Mesh(), Mesh(), Mesh()
    N = C.sheet(M, P, us, vs, hem=dict(bottom=.16, top=.17, left=.09, right=.09), thick=thick, wear=W, uvf=uvf)
    for k, v in enumerate((.155, vs[-1] - .165)): j = int(np.argmin(np.abs(vs - v))); C.stitches(F, P[j] + N[j] * .002, N[j], pitch=.060, l=.028, r=.0036, seed=seed + k, wear=(.1, 0, 0, 0))
    for i in (0, -1): C.stitches(F, P[:, i + (3 if i == 0 else -3)] + N[:, i + (3 if i == 0 else -3)] * .002, N[:, i], pitch=.070, l=.026, r=.0034, seed=seed + 5 + i)
    if fr: fringe(R, P, N, us, seed)
    for x, y, z in tgt: path = hooks(x, y, z); C.tube(K, place(path[None])[0], .015, 9)
    o = [M.object(f"{comp}.{part}", [mats[0]], comp, part, layer=layer), F.object(f"{comp}.{part}.stitching", [mats[1]], comp, part, layer=layer), K.object(f"{comp}.{part}.hooks", [core.shared("gold")], comp, part, layer=layer)]
    if fr: o.append(R.object(f"{comp}.{part}.fringe", [mats[1]], comp, part, layer=layer))
    w = Mesh(); C.web_sheet(w, c, place, du, rows, uvf); web = w.object(f"web.{comp}.{part}", [C.web_mat(webmat)], comp, part, layer=layer); lo, hi = core.bounds(o[:1]); print("[bounds]", name, lo.round(3), hi.round(3), "size", (hi - lo).round(3)); return o, web


def main():
    core.reset(); veil = C.fabric("veil_tapestry", MAPS("veil"), (5, 10), lib="veil", translucent=.03, sheen=.35, sheen_rough=.45, normal=1.25, patchy=.12, detail=[(5, .12, .03)], spec=.15); screen = C.fabric("door_embroidery", MAPS("screen"), (5, 5), lib="screen", translucent=.08, sheen=.18, normal=1.15, patchy=.10, detail=[(5, .10, .02)], spec=.18); thread = C.simple("veil_thread", (.55, .46, .32), .9, vary=.25, bump=(30, .2), lib="linen")
    objs, webs = [], []; rows = [0, .3, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9.6, 9.8, 10]
    # veil: rod through the four rings of the measured model, at y = 19.75, z = 9.885. Local y = 0 is the rod, posts at +0.25.
    L = 9.94; X0 = -4.97; posts = [p - X0 for p in (-3.75, -1.25, 1.25, 3.75)]; WALL = [[-.23, 0, 5, .2, 3, 6, .02], [L + .23, 0, 5, .2, 3, 6, .02]]; H = C.spaced([.05] + posts + [L - .05], .50, .72, 5); b = WALL + [[p, .25, 5.085, .16, .16, 4.95, .02] for p in posts]
    c, tgt = C.panel(H, 9.955, 9.968, 9.79, np.full(len(H), -.085), 5, .075, .075, wind=.22, bend=2.0e-6, shear=5e-6, boxes=b, caps=[[-1, 0, 9.885, L + 1, 0, 9.885, .045]], sthick=.06, gust_len=2.5, seconds=(4.0, 1.2), amp=.09); c_ = lambda x, y, z: C.build_spline([(x, .063 * math.cos(a), 9.885 + .063 * math.sin(a)) for a in np.linspace(-.6, math.pi, 8)] + [(x, y + .010, z + .02), (x, y - .006, z - .02), (x, y - .045, z - .024), (x, y - .065, z + .004), (x, y - .058, z + .035)], 5)
    hook = c_; E = lambda P: np.stack([X0 + P[..., 0], 19.75 + P[..., 1], P[..., 2]], -1); uv = lambda u, v: (u - .10, 10 - (9.955 - v))
    o, w = one("veil", "tab.veil", "veil", c, tgt, E, (veil, thread), 5, 0, hook, uv, None, "veil", .10, rows); objs += o; webs.append(w); R = Mesh(); C.tube(R, [(x, 19.75, 9.885 - .012 * math.sin(math.pi * (x + 5) / 2.5) ** 2) for x in np.linspace(-4.985, 4.985, 60)], .045, 14); objs.append(R.object("tab.veil.rod", [core.shared("gold")], "tab.veil", "veil"))
    # door screen, on a rod before the five pillars and under their capitals
    posts = [p - X0 for p in (-4.7, -2.35, 0, 2.35, 4.7)]; H = C.spaced([.05] + posts[1:-1] + [L - .05], .52, .76, 9); b = WALL + [[p, .28, 4.9, .18, .18, 4.75, .02] for p in posts] + [[p, .28, 9.785, .26, .26, .15, .02] for p in posts] + [[p, .28, .0675, .35, .30, .0675, .02] for p in posts]
    c, tgt = C.panel(H, 9.52, 9.575, 9.41, np.full(len(H), -.080), 9, .135, .075, wind=.8, bend=3e-6, shear=6e-6, boxes=b, caps=[[-1, 0, 9.50, L + 1, 0, 9.50, .04]], sthick=.055, gust_len=2.4, seconds=(4.5, 1.2), amp=.12)
    hk = lambda x, y, z: C.build_spline([(x, .058 * math.cos(a), 9.50 + .058 * math.sin(a)) for a in np.linspace(-.6, math.pi, 8)] + [(x, y + .010, z + .02), (x, y - .006, z - .02), (x, y - .045, z - .024), (x, y - .065, z + .004), (x, y - .058, z + .035)], 5)
    E = lambda P: np.stack([X0 + P[..., 0], -.50 + P[..., 1], P[..., 2]], -1); o, w = one("door", "tab.door", "screen", c, tgt, E, (screen, thread), 9, 0, hk, lambda u, v: (u + .3, v + .48), None, "screen", .10, rows, thick=.02); objs += o; webs.append(w); R = Mesh(); C.tube(R, [(x, -.50, 9.50 - .010 * abs(math.sin(math.pi * x / 2.35))) for x in np.linspace(-4.985, 4.985, 60)], .04, 14)
    for p in (-4.7, -2.35, 0, 2.35, 4.7): C.tube(R, C.build_spline([(p, -.36, 9.58), (p, -.44, 9.575), (p, -.50, 9.555), (p, -.552, 9.505), (p, -.50, 9.445), (p, -.455, 9.47)], 6), .018, 8)
    objs.append(R.object("tab.door.rod", [core.shared("gold")], "tab.door", "screen"))
    # temple veil: two halves drawn aside on rings over the existing rod (y = 40.75, z = 12.05)
    for s, seed in ((-1, 31), (1, 47)):
        L = 1.70; H = C.spaced([.03, L - .03], .15, .19, seed, .12); rg = np.random.default_rng(seed); yh = .11 * np.where(np.arange(len(H)) % 2, 1, -1) * rg.uniform(.5, 1.1, len(H)); c, tgt = C.panel(H, 8.93, 8.945, 8.83, yh, seed, .72, .055, wind=.10, bend=2.6e-6, shear=6e-6, sthick=.050, boxes=[[-.32, 0, 5, .2, 3, 6, .02], [L + .32, 0, 5, .2, 3, 6, .02]], lots=rg.uniform(.82, 1.18, 60), gust_len=1, seconds=(4.5, 1.5), margin=.02, amp=.10, dt=1 / 1800)
        E = (lambda P, x0=(-3.6 if s < 0 else 1.9): np.stack([x0 + P[..., 0], 40.75 + P[..., 1], 3 + P[..., 2]], -1)); hk = lambda x, y, z: np.array([(x + .02 * math.sin(a), .105 * math.cos(a) * (1 if y > 0 else -1), 9.043 + .115 * math.sin(a)) for a in np.linspace(-1.2, 2 * math.pi - 1.2, 40)]); hk2 = hk
        o, w = one(f"temple {s}", "tmp.veil", "half", c, tgt, E, (veil, thread), seed, 3, hk2, (lambda u, v, q=(0 if s < 0 else 2.6): (u * 1.05 + q, 10 - (8.945 - v) * 1.112)), None, "veil", .075, rows, layer=5, thick=.03)
        o[0].name += "_L" if s < 0 else "_R"; objs += o; webs.append(w)
        K = Mesh(); [C.tube(K, E(C.build_spline([(x, y * .85, 8.945), (x, y * .98, 8.90), (x, y, z + .012), (x, y - .02, z - .015), (x, y - .05, z), (x, y - .045, z + .03)], 5)[None])[0], .011, 8) for x, y, z in tgt]; objs.append(K.object("tmp.veil.half.eyes", [core.shared("gold")], "tmp.veil", "half", layer=5))
    if "test" in sys.argv: [setattr(o, "hide_render", True) for o in webs]; bpy.ops.wm.save_as_mainfile(filepath="/tmp/claude-0/s/241150495703/scratchpad/cloth/veils_test.blend"); return
    C.name_web(webs); C.export_web("veils", webs); [bpy.data.objects.remove(o) for o in webs]
    core.save_asset("veils", objs, [("tab.veil", "veil"), ("tab.door", "screen"), ("tmp.veil", "half")], "Veil ten cubits wide between the walls and just under ten high, as inferred in the measured model. The gold hooks are stated; the rods that carry them, the fringe and the stitching are inferred. The cherubim are drawn as striding winged creatures with a human head after Levantine ivories; the text gives no shape. The door screen has flowers and bands only, since Exodus 26:36 names embroidery without cherubim. The temple veil hangs in two halves drawn aside so the doorway stays open.")


if __name__ == "__main__": main()
