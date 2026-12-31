"""The two hammered gold cherubim on the mercy seat (Exodus 25:18-20), for the Tabernacle and for the Temple.

  python build_cherub_ark.py sim            pose the body, let the robe fall (cached)
  python build_cherub_ark.py build          both structures' assets
  python build_cherub_ark.py web            public/assets/cherub_ark_*.glb
  python build_cherub_ark.py shot [names]   test renders

Kneeling, not standing: scripture gives no posture, and the kneeling winged figure facing its pair across a sacred object is
the commonest arrangement on the Samaria and Arslan Tash ivories. It also brings the bowed faces close to the mercy seat.
"""
import sys, math, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Matrix
import core, figure_lib as F

NAME = "cherub_ark"; SIM = F.CACHE / "cherub_ark_sim.npz"; MIX = 0.55
ROBE = dict(cell=.010, half=.30, hem=.46, height=1.42, bottom=.05, sleeve=.47, cuff=.13, neck=.10, drop=.06, depth=.19)
FRAMES = 130


def kneel(rig):
    """Sitting back on the heels, body and head bowed towards the mercy seat, palms resting on the thighs."""
    K = {"thigh.L": [((0, 1, 0), -6), ("x", -72)], "shin.L": [("x", 150)], "foot.L": [("x", 64)], "toes.L": [("x", -5)], "pelvis": [("x", 4)], "spine1": [("x", 1)], "spine2": [("x", 4)],
         "chest": [("x", 5)], "neck": [("x", 7)], "neck2": [("x", 6)], "head": [("x", 10)], "clav.L": [("y", 4)]}
    K.update({f"{n}{i}.L": [("y", a)] for n, g in (("index", (4, 8, 6)), ("middle", (6, 11, 8)), ("ring", (8, 14, 9)), ("pinky", (9, 16, 10))) for i, a in enumerate(g)})
    F.pose(rig, F.mirror(K))
    for sd, sx in ((".L", 1), (".R", -1)):
        F.reach(rig, sd, (sx * .137, -.235, .884), (sx * .7, .5, -.2)); h = np.array(rig.pose.bones["hand" + sd].head); F.aim(rig, "hand" + sd, h + [sx * -.012, -.07, -.024]); F.palm(rig, sd, (sx * .30, -.25, 1))


def simulate():
    core.reset(); F.moving_body(MIX, kneel, 81, 12, 78, .012, leave=("fore", "hand", "index", "middle", "ring", "pinky", "thumb"))
    F.floor(); pat = F.tunic(**ROBE); g = F.garment("robe", pat, cinch=[(1.02, .05, .55, 40, 70, .35)]); F.cloth(g, FRAMES, quality=6, bend=.15, mass=.3); F.run(FRAMES, NAME, 10, "pinned" not in sys.argv)
    r = F.baked(g); np.savez(SIM, v=F.co(r.data), f=F.quads(r.data), uv=pat[3])


def posed_body(level=3):
    o, rig, J, eyes, W, names = F.body(MIX, level); f = F.quads(o.data); v = F.cherub_face(F.co(o.data), eyes); kneel(rig); M = F.bone_mats(rig); q = F.deform(v, W, M); up = np.array([0, 0, .012 - q[:, 2].min()])
    h = names.index("head"); return q + up, f, W, names, M[h][:3, :3], M[h][:3, 3] + up, eyes, {b.name: np.array(b.head) + up for b in rig.pose.bones}


def wing(rng, low=False, k=1.0):
    """Left wing: up from the shoulder blade behind the head, then forward over the mercy seat."""
    arm = [(0, (.030, .012, .715)), (.12, (.085, .075, .82)), (.35, (.205, .160, 1.05)), (.7, (.265, .03, 1.42)), (1, (.245, -.20, 1.497))]
    trail = [(0, (.15, .30, -1)), (.35, (.02, -.02, -1)), (.55, (-.12, -.50, -.85)), (.7, (-.22, -.85, -.5)), (.85, (-.18, -1, -.25)), (1, (-.08, -1, -.03))]
    face = [(0, (.5, 1, .3)), (.35, (1, .35, .1)), (.55, (1, .1, .15)), (.7, (.95, 0, .35)), (1, (.7, 0, .8))]
    w = F.Wing(arm, trail, face, 1.0, rng, low, k); rad = ([0, .1, .35, .7, .9, 1], [.026, .034, .026, .022, .015, .006])
    w.row(.02, .26, 5, [(0, .40), (1, .36)], [(0, .085), (1, .08)], tip=.35, roll=8, bend=.05)                       # tertials
    w.row(.26, .70, 12, [(0, .36), (.5, .33), (1, .38)], .082, tip=.6, roll=8, bend=.06)                              # secondaries
    w.row(.705, .995, 10, [(0, .40), (.5, .455), (1, .455)], [(0, .08), (1, .062)], tip=.25, roll=8, bend=[(0, .07), (1, .05)], lead=.36)  # primaries
    for L, n, lift, wd in ((.225, 30, .012, .056), (.145, 34, .021, .046), (.095, 40, .029, .036)):
        w.row(.03, .985, n, [(0, L * 1.1), (.6, L), (1, L * .9)], wd, lift=lift, roll=9, tip=.75, bend=.07, nt=72, ns=11, splits=1, back=-.004)
    for L, n, lift, wd in ((.20, 26, -.016, .056), (.12, 32, -.024, .044)): w.row(.03, .985, n, L, wd, lift=lift, roll=9, tip=.75, bend=.05, nt=56, ns=9, splits=1, under=True)
    for j, ph in enumerate((205, 170, 135, 100, 65, 35, 10, -15)): w.wrap(.0, .985, 30 if low else 46, .052, .030, ph, rad, along=.55, phase=.5 * (j % 2), tip=.8, bend=.10)
    for j, ph in enumerate((235, 262, -42, -68)): w.wrap(.0, .55, 14 if low else 26, .050, .030, ph, rad, along=.6, phase=.5 * (j % 2), tip=.8, bend=.10)   # underside, seen from the front
    v, f, uv = w.done(); u = np.linspace(0, 1, 12 if low else 40); t = F.tube(F.interp(arm, u), np.interp(u, *rad), 8 if low else 14); return [(v, f, uv), t]


def parts(seed, low=False, level=3):
    """Everything for one cherub in its own frame, as name -> (verts, quads, uv per corner)."""
    return F.cherub(seed, posed_body(level), np.load(SIM), ROBE, wing, low)


# seat centre, top of the mercy seat, component. The figure faces -Y in its own frame; the west one of the pair looks to +X.
SITES = {"tab": ("tab.ark", 25.0, 1.6667), "tmp": ("tmp.ark", 51.0, 4.6867)}
X0, X1, TOP = -1.135, -.273, 1.538    # the measured part: back of the figure, tips of the wings, height above the seat
NOTES = "Kneeling pair in the manner of the Samaria and Arslan Tash ivories; faces to one another and bowed to the seat, wings up and forward over it (Exodus 25:18-20). No size is given in scripture; the pair fills the bounds of the measured part."


def fit(P):
    """Scale about the figure's own origin and the shift that sets it at the west end of the seat, facing +X."""
    lo = np.min([a[0].min(0) for a in P.values()], 0); hi = np.max([a[0].max(0) for a in P.values()], 0); s = min((X1 - X0) / (hi[1] - lo[1]), TOP / (hi[2] - lo[2])); return s, X0 + hi[1] * s, -lo[2] * s - .004


def pair(site, mat):
    comp, y0, z0 = SITES[site]; out = []
    for k, (seed, sx) in enumerate(((1, 1), (2, -1))): P = parts(seed); s, x, z = fit(P); print("[fit]", site, k, "scale", round(s, 4)); out.append(F.place(P, s, 90 * sx, (sx * x, y0, z0 + z), f"{NAME}_{site}_{k}", mat))
    return out


def build():
    for site in SITES:
        core.reset(); o = pair(site, core.shared("gold")); lo, hi = core.bounds(o); print("[bounds]", site, lo.round(3), hi.round(3)); core.save_asset(f"{NAME}_{site}", o, [(SITES[site][0], "cherub")], NOTES, fine=1)


def web():
    """One coarse figure, placed twice per ark: 30k triangles each."""
    core.reset(); P = parts(1); s, x, z = fit(P); wl = F.wings(1, wing, True); nw = 2 * len(wl[1]); T = {"robe": 7000, "flesh": 4600, "eyes": 160, "collar": 1500, "sash": 300, "hair": 5600, "fillet": 400}; k = (29200 - nw) / sum(T.values()); print("wings", nw, "share", round(k, 2)); prims, im = F.cherub_web(P, wl, {a: int(b * k) for a, b in T.items()}, len(np.load(SIM)["f"]) * 16)
    for p in prims: p["v"] = p["v"] * s
    for site, (comp, y0, z0) in SITES.items():
        N = []
        for sx in (1, -1): a = np.radians(90 * sx); N.append(("cherub", comp, "cherub", np.array([[np.cos(a), -np.sin(a), 0, sx * x], [np.sin(a), np.cos(a), 0, y0], [0, 0, 1, z0 + z], [0, 0, 0, 1]])))
        F.write_glb(f"{NAME}_{site}", {"cherub": prims}, N, [F.GOLD_WEB], im, 60000, tight=True)


VIEWS = {"side": ((-.1, 21.9, 2.9), (0, 25, 2.28), 62), "three": ((-2.6, 22.6, 3.6), (0, 25, 2.25), 62), "face": ((-.02, 24.55, 2.62), (-.80, 25, 2.62), 55), "hands": ((-.05, 24.1, 2.9), (-.80, 25, 2.05), 50), "back": ((-3.2, 26.2, 3.0), (-.7, 25, 2.4), 60), "feather": ((-1.6, 24.0, 3.1), (-.85, 24.85, 2.95), 80)}


def shots(names, w=800, h=600, spp=32):
    """Test renders with the shared gold and the measured mercy seat, several views in one process."""
    import materials
    core.reset(); core.load_model("tabernacle", only={("tab.ark", "mercySeat"), ("tab.ark", "chest"), ("tab.ark", "molding")}, material=materials.get); core.load_asset(f"{NAME}_tab", materials.get); F.look("brown_photostudio_02", .9, 2.2, (.03, .03, .032))
    for n in names: p, t, l = VIEWS[n]; F.view(p, t, l); core.render(core.SHOTS / f"fig_ark_{n}.png", w, h, spp)


if __name__ == "__main__":
    if "build" in sys.argv: build()
    if "web" in sys.argv: web()
    if "shot" in sys.argv: shots([a for a in sys.argv[2:] if a in VIEWS] or ["side", "face"])
    if "sim" in sys.argv: simulate()
    if "peek" in sys.argv:
        from figure_tools.peek import peek
        core.reset(); t = time.time(); p = parts(1); print({k: len(a[0]) for k, a in p.items()}, time.time() - t); g = (.8, .62, .3); L = [(a[0], a[1], g) for a in p.values()]
        for k, a in p.items(): print(k, a[0].min(0).round(3), a[0].max(0).round(3))
        peek(str(core.SHOTS / "fig_ark1.png"), L, [((-3, -.5, 1.0), (0, -.2, .77), 1.65), ((-2, -2.6, 1.6), (0, -.2, .77), 1.65), ((2, 2.6, 1.6), (0, -.2, .77), 1.65)], 640)
        peek(str(core.SHOTS / "fig_ark2.png"), L, [((-1.2, -3, .9), (0, -.2, .95), .42), ((-3, -1, 1.0), (0, -.2, .85), .6), ((-1, -2.6, 1.6), (0, -.25, .3), .9)], 640)
