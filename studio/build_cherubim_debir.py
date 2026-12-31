"""The two olive-wood cherubim overlaid with gold in the inner room (1 Kings 6:23-28, 2 Chronicles 3:10-13).

  python build_cherubim_debir.py sim | build | web | shot [names]

Stated sizes: ten cubits high; each wing five cubits and ten from tip to tip; outer wings touch the walls, inner wings touch
each other; standing on their feet, facing the house. The build scales the figure to those numbers and prints the check.
"""
import sys, math, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
import core, figure_lib as F

NAME = "cherubim_debir"; SIM = F.CACHE / "debir_sim.npz"; MIX = 0.55; FRAMES = 150
ROBE = dict(cell=.0105, half=.29, hem=.47, height=1.42, bottom=.085, sleeve=.50, cuff=.13, neck=.10, drop=.06, depth=.19)
SPAN = .8403   # half span of the wings in the figure's own metres before the final fit


def stand(rig):
    """Upright and still, a little weight on the left foot, open hands held just forward of the thighs."""
    K = {"pelvis": [("y", 1.5)], "spine1": [("y", -1)], "chest": [("x", 1), ("y", -.8)], "neck": [("x", 2)], "head": [("x", 5)], "thigh.L": [("y", 5), ("x", 0)], "thigh.R": [("y", -4), ("x", -7)], "shin.R": [("x", 9)], "foot.R": [("x", -2)], "foot.L": [("z", 5)], "clav.L": [("y", 3)]}
    K.update({f"{n}{i}.L": [("y", a)] for n, g in (("index", (6, 12, 9)), ("middle", (9, 17, 12)), ("ring", (12, 21, 14)), ("pinky", (14, 24, 15))) for i, a in enumerate(g)}); F.pose(rig, F.mirror(K))
    for sd, sx, y in ((".L", 1, -.150), (".R", -1, -.165)):
        F.reach(rig, sd, (sx * .262, y, .905), (sx * .6, .8, -.1)); h = np.array(rig.pose.bones["hand" + sd].head); F.aim(rig, "hand" + sd, h + [sx * .006, -.045, -.07]); F.palm(rig, sd, (sx * 1, .10, .15))


def simulate():
    core.reset(); F.moving_body(MIX, stand, 61, 10, 58, 0., 30)
    F.floor(-.004); pat = F.tunic(**ROBE); g = F.garment("robe", pat, cinch=[(1.02, .05, .54, 45, 85, .33)]); F.cloth(g, FRAMES, quality=6, bend=.12, mass=.3); F.run(FRAMES, NAME, 10, "pinned" not in sys.argv)
    r = F.baked(g); np.savez(SIM, v=F.co(r.data), f=F.quads(r.data), uv=pat[3])


def posed_body(level=3):
    o, rig, J, eyes, W, names = F.body(MIX, level); f = F.quads(o.data); v = F.cherub_face(F.co(o.data), eyes, 9, 1); stand(rig); M = F.bone_mats(rig); q = F.deform(v, W, M); up = np.array([0, 0, -q[:, 2].min()])
    h = names.index("head"); return q + up, f, W, names, M[h][:3, :3], M[h][:3, 3] + up, eyes, {b.name: np.array(b.head) + up for b in rig.pose.bones}


def wing(rng, low=False, k=1.0):
    """Left wing, straight out to the side; coverts dressed on the front, where the hall sees them, and on the back."""
    arm = [(0, (.050, .070, 1.285)), (.35, (.200, .090, 1.385)), (.7, (.375, .060, 1.468)), (1, (.475, .030, 1.462))]
    trail = [(0, (.06, .05, -1)), (.35, (.02, .0, -1)), (.6, (.12, -.02, -1)), (.72, (.36, -.03, -1)), (.86, (.85, -.03, -.72)), (1, (1, -.02, -.10))]
    face = [(0, (0, -1, 0)), (.5, (.1, -1, .05)), (1, (.12, -1, .15))]; w = F.Wing(arm, trail, face, 1.0, rng, low, k); rad = ([0, .1, .35, .7, .9, 1], [.036, .036, .027, .022, .015, .007])
    w.row(.02, .27, 6, [(0, .50), (1, .46)], [(0, .082), (1, .080)], tip=.4, roll=8, bend=-.03)
    w.row(.27, .70, 13, [(0, .455), (.5, .43), (1, .47)], .078, tip=.6, roll=8, bend=-.03)
    w.row(.705, .995, 10, [(0, .475), (.5, .47), (.8, .425), (1, .372)], [(0, .076), (1, .056)], tip=.25, roll=8, bend=[(0, -.03), (1, -.02)], sweep=.03, lead=.36)
    for L, n, lift, wd in ((.255, 30, .012, .056), (.165, 34, .021, .047), (.105, 40, .029, .037)):
        w.row(.03, .985, n, [(0, L * 1.1), (.6, L), (1, L * .85)], wd, lift=lift, roll=9, tip=.75, bend=.03, nt=84, ns=11, splits=1, back=-.004)
    for L, n, lift, wd in ((.25, 28, -.016, .056), (.16, 32, -.025, .047), (.10, 38, -.032, .036)): w.row(.03, .985, n, L, wd, lift=lift, roll=9, tip=.75, bend=.03, nt=56, ns=9, splits=1, under=True)
    for j, ph in enumerate((205, 170, 135, 100, 65, 35, 10, -15)): w.wrap(.0, .985, 30 if low else 46, .052, .030, ph, rad, along=.55, phase=.5 * (j % 2), tip=.8, bend=.10)
    v, f, uv = w.done(); u = np.linspace(0, 1, 12 if low else 40); t = F.tube(F.interp(arm, u), np.interp(u, *rad), 8 if low else 14); return [(v, f, uv), t]


def parts(seed, low=False, level=3):
    P = F.cherub(seed, posed_body(level), np.load(SIM), ROBE, wing, low, (.012, .064), ((1, .012, .34), (-1, -.014, .30)), (.011, .00045), .30); return P


COMP = "tmp.cherubim"; TALL, REACH, FLOOR, Y0 = 10.0, 5.0, 3.0, 51.0    # 1 Kings 6:23-26: ten cubits high, each wing five cubits
NOTES = "1 Kings 6:23-28, 2 Chronicles 3:10-13: ten cubits high, each wing five cubits, tip to tip ten, outer tips at the walls, inner tips meeting, standing on their feet, faces to the hall. Olive wood overlaid with gold; the robed, winged human type follows Phoenician ivories."


def fit(P):
    """Height to ten cubits, then each wing drawn to exactly five cubits from the middle of the body."""
    V = np.concatenate([a[0] for k, a in P.items() if k != "wings"]); s = TALL / (V[:, 2].max() - V[:, 2].min()); w = REACH / s / np.abs(P["wings"][0][:, 0]).max(); return s, w, -V[:, 2].min() * s


def build():
    core.reset(); out = []
    for k, (seed, x) in enumerate(((3, -5.0), (4, 5.0))):
        P = parts(seed); s, w, z = fit(P); v, f, uv = P["wings"]; tip = [np.abs(v[v[:, 0] * sx > 0, 0]).max() for sx in (1, -1)]; v = v.copy(); v[:, 0] *= np.where(v[:, 0] > 0, REACH / s / tip[0], REACH / s / tip[1]); P["wings"] = (v, f, uv); print("[fit]", k, "scale", round(s, 4), "wing stretch", round(w, 4)); out.append(F.place(P, s, 0, (x, Y0, FLOOR + z), f"{NAME}_{k}", core.shared("gold") if not out else out[0].data.materials[0]))
    for o in out: lo, hi = core.bounds([o]); print("[bounds]", o.name, lo.round(3), hi.round(3), "height", round(hi[2] - lo[2], 3), "span", round(hi[0] - lo[0], 3))
    core.save_asset(NAME, out, [(COMP, "cherub")], NOTES)


def web():
    core.reset(); P = parts(3); s, w, z = fit(P); wl = F.wings(3, wing, True); x = np.abs(wl[0][:, 0]).max(); wl = (wl[0] * [REACH / s / x, 1, 1], *wl[1:]); P["wings"] = wl; nw = 2 * len(wl[1]); T = {"robe": 14000, "flesh": 11000, "eyes": 400, "collar": 3500, "sash": 1200, "hair": 14000, "fillet": 900}; k = (59000 - nw) / sum(T.values()); print("wings", nw, "share", round(k, 2)); prims, im = F.cherub_web(P, wl, {a: int(b * k) for a, b in T.items()}, len(np.load(SIM)["f"]) * 16)
    for p in prims: p["v"] = p["v"] * s
    F.write_glb(NAME, {"cherub": prims}, [("cherub", COMP, "cherub", np.array([[1, 0, 0, x], [0, 1, 0, Y0], [0, 0, 1, FLOOR + z], [0, 0, 0, 1.]])) for x in (-5.0, 5.0)], [F.GOLD_WEB], im, 120000, tight=True)


VIEWS = {"front": ((0, 34, 7.6), (0, 51, 8.0), 34), "one": ((-8.5, 41, 6.2), (-5, 51, 8.1), 40), "face": ((-6.0, 46.6, 11.6), (-5, 50.6, 12.0), 85), "hands": ((-6.6, 46.8, 8.6), (-5, 50.6, 8.4), 62), "hem": ((-6.6, 46.6, 5.0), (-5, 50.8, 4.2), 60), "feather": ((-8.4, 46.6, 10.6), (-8.0, 51, 10.6), 60)}


def shots(names, w=800, h=600, spp=32):
    import materials
    core.reset(); core.load_asset(NAME, materials.get); F.look("brown_photostudio_02", .9, 2.2, (.03, .03, .032)); F.floor(FLOOR)
    for n in names: p, t, l = VIEWS[n]; F.view(p, t, l); core.render(core.SHOTS / f"fig_debir_{n}.png", w, h, spp)


if __name__ == "__main__":
    if "sim" in sys.argv: simulate()
    if "build" in sys.argv: build()
    if "web" in sys.argv: web()
    if "shot" in sys.argv: shots([a for a in sys.argv[2:] if a in VIEWS] or ["one", "face"])
    if "peek" in sys.argv:
        from figure_tools.peek import peek
        core.reset(); P = parts(3); L = [(a[0], a[1], (.8, .62, .3)) for a in P.values()]; print({k: (len(a[0]), a[0].min(0).round(3), a[0].max(0).round(3)) for k, a in P.items()})
        peek(str(core.SHOTS / "fig_deb1.png"), L, [((0, -3, 1.0), (0, 0, .87), 1.8), ((-2.6, -2.0, 1.3), (0, 0, .87), 1.8), ((2, 2.6, 1.3), (0, 0, .87), 1.8)], 640)
        peek(str(core.SHOTS / "fig_deb2.png"), L, [((-.9, -3, 1.5), (0, -.05, 1.52), .42), ((-1.0, -3, 1.2), (0, -.05, 1.0), .75), ((-1, -2.6, .8), (0, -.05, .25), .75)], 640)
