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
    core.reset(); o, rig, J, eyes, W, names = F.body(MIX, 1); v, f = F.co(o.data), F.quads(o.data); bpy.data.objects.remove(o)
    k = [i for i, n in enumerate(names) if any(a in n for a in ("hand", "index", "middle", "ring", "pinky", "thumb", "head"))]; soft = np.where(W[:, k].sum(1) > .3, 0., 1.)
    c = F.collider(F.skinned("coll", F.relax(v, f, 25, .5, soft), f, W, names, rig)); low = lambda: F.deform(v, W, F.bone_mats(rig))[:, 2].min()
    F.pose(rig, F.mirror({"upper.L": [("y", -58)], "fore.L": [("y", -6)]})); a = {b.name: b.matrix_basis.to_quaternion() for b in rig.pose.bones}
    kneel(rig); b = {x.name: x.matrix_basis.to_quaternion() for x in rig.pose.bones}
    for fr in range(1, 82, 4):
        t = float(F.smoothstep(12, 78, fr))
        for x in rig.pose.bones: x.matrix_basis = a[x.name].slerp(b[x.name], t).to_matrix().to_4x4()
        bpy.context.view_layer.update(); z = low()
        for x in rig.pose.bones: x.keyframe_insert("rotation_quaternion", frame=fr)
        rig.location = (0, 0, .012 - z); rig.keyframe_insert("location", frame=fr)
    F.floor(); pat = F.tunic(**ROBE); g = F.garment("robe", pat, cinch=[(1.02, .05, .55, 40, 70, .35)]); F.cloth(g, FRAMES, quality=6, bend=.15, mass=.3); F.run(FRAMES, NAME, 10, "pinned" not in sys.argv)
    r = F.baked(g); np.savez(SIM, v=F.co(r.data), f=F.quads(r.data), uv=pat[3])


def posed_body(level=3):
    o, rig, J, eyes, W, names = F.body(MIX, level); f = F.quads(o.data); v = F.cherub_face(F.co(o.data), eyes); kneel(rig); M = F.bone_mats(rig); q = F.deform(v, W, M); up = np.array([0, 0, .012 - q[:, 2].min()])
    h = names.index("head"); return q + up, f, W, names, M[h][:3, :3], M[h][:3, 3] + up, eyes, {b.name: np.array(b.head) + up for b in rig.pose.bones}


def wing(rng, low=False, k=1.0):
    """Left wing: up from the shoulder blade behind the head, then forward over the mercy seat."""
    arm = [(0, (.070, .045, .80)), (.35, (.205, .160, 1.05)), (.7, (.265, .03, 1.42)), (1, (.245, -.20, 1.497))]
    trail = [(0, (.15, .30, -1)), (.35, (.02, -.02, -1)), (.55, (-.12, -.50, -.85)), (.7, (-.22, -.85, -.5)), (.85, (-.18, -1, -.25)), (1, (-.08, -1, -.03))]
    face = [(0, (.5, 1, .3)), (.35, (1, .35, .1)), (.55, (1, .1, .15)), (.7, (.95, 0, .35)), (1, (.7, 0, .8))]
    w = F.Wing(arm, trail, face, 1.0, rng, low, k); rad = ([0, .1, .35, .7, .9, 1], [.034, .036, .026, .022, .015, .006])
    w.row(.02, .26, 5, [(0, .40), (1, .36)], [(0, .085), (1, .08)], tip=.35, roll=8, bend=.05)                       # tertials
    w.row(.26, .70, 12, [(0, .36), (.5, .33), (1, .38)], .082, tip=.6, roll=8, bend=.06)                              # secondaries
    w.row(.705, .995, 10, [(0, .40), (.5, .455), (1, .455)], [(0, .08), (1, .062)], tip=.25, roll=8, bend=[(0, .07), (1, .05)], lead=.36)  # primaries
    for L, n, lift, wd in ((.225, 30, .012, .056), (.145, 34, .021, .046), (.095, 40, .029, .036)):
        w.row(.03, .985, n, [(0, L * 1.1), (.6, L), (1, L * .9)], wd, lift=lift, roll=9, tip=.75, bend=.07, nt=72, ns=11, splits=1, back=-.004)
    for L, n, lift, wd in ((.20, 26, -.016, .056), (.12, 32, -.024, .044)): w.row(.03, .985, n, L, wd, lift=lift, roll=9, tip=.75, bend=.05, nt=56, ns=9, splits=1, under=True)
    for j, ph in enumerate((205, 170, 135, 100, 65, 35, 10, -15)): w.wrap(.0, .985, 30 if low else 46, .052, .030, ph, rad, along=.55, phase=.5 * (j % 2), tip=.8, bend=.10)
    v, f, uv = w.done(); u = np.linspace(0, 1, 12 if low else 40); t = F.tube(F.interp(arm, u), np.interp(u, *rad), 8 if low else 14); return [(v, f, uv), t]


def parts(seed, low=False, level=3):
    """Everything for one cherub in its own frame, as (name, verts, quads, uv per corner)."""
    rng = np.random.default_rng(seed); q, f, W, names, Rm, org, eyes, J = posed_body(level); s = np.load(SIM); out = {}
    rv, rf, ruv = F.subdivide(s["v"], s["f"], s["uv"], 1 if low else 2); vt = F.corner_to_vert(ruv, rf, len(rv)); rel = F.hem_relief(vt, ROBE["bottom"]) + np.where(np.abs(vt[:, 0] - np.where(vt[:, 0] > 1, 4 * ROBE["hem"], 0)) > ROBE["sleeve"] - .028, .0016, 0)
    out["robe"] = F.shell(rv, rf, ruv, .005, rel)
    keep = F.skin_faces(f, W, names); bv, bf = F.compact(q, keep); hk = W[:, [names.index(n) for n in ("head", "neck", "neck2")]].sum(1) > .5; hv, hf = F.compact(q, f[hk[f].all(1)])
    out["flesh"] = (bv, bf, None); eb = [F.eyeball(Rm @ eyes[k] + org, Rm @ np.array([0, -1, -.45]), n=16 if low else 48) for k in "LR"]; out["eyes"] = (*F.join("e", eb)[:2], None)
    soft = F.scans(1); robe1 = F.subdivide(s["v"], s["f"], None, 1)[:2]; torso = F.compact(q, f[(W[:, [i for i, n in enumerate(names) if n in ("chest", "neck", "neck2", "head", "clav.L", "clav.R", "spine2")]].sum(1)[f] > .5).all(1)])
    sk = F.Skin(robe1, torso); face = F.Skin((hv, hf)); cen = (J["neck"] + J["neck2"]) / 2 + [0, -.012, 0]
    col = F.broad_collar(sk, cen, rng, low); out["collar"] = F.join("c", col)
    band = F.cast_band(sk, J["spine1"] + [0, -.0, 0], J["spine1"][2] + .015, J["spine1"][2] + .062, 48 if low else 200, 5 if low else 21, clear=.004); m = band.shape[1]; x = np.linspace(-1, 1, m)
    out["sash"] = F.ribbon(band, .004, normal=band - J["spine1"], relief=np.broadcast_to(np.where(np.abs(x) > .78, .002, 0) + np.where(np.abs(x) < .15, .0012, 0), band.shape[:2]).copy(), closed=True)
    hairskin = F.Skin(robe1, torso, F.compact(*out["collar"][:2])); hair = F.cherub_wig(hairskin, face, rng, Rm, org, low); out["hair"] = F.join("h", hair); out["fillet"] = F.fillet(F.Skin(out["hair"][:2], (hv, hf)), Rm, org, low=low)
    W2 = [];
    for sx in (1, -1):
        for v, g, uv in wing(np.random.default_rng(seed * 10 + (sx > 0)), low): W2.append((v * [sx, 1, 1], g if sx > 0 else g[:, ::-1], uv))
    out["wings"] = F.join("w", W2); return out


# seat centre, top of the mercy seat, component. The figure faces -Y in its own frame; the west one of the pair looks to +X.
SITES = {"tab": ("tab.ark", 25.0, 1.6667), "tmp": ("tmp.ark", 51.0, 4.6867)}
X0, X1, TOP = -1.135, -.273, 1.538    # the measured part: back of the figure, tips of the wings, height above the seat
NOTES = "Kneeling pair in the manner of the Samaria and Arslan Tash ivories; faces to one another and bowed to the seat, wings up and forward over it (Exodus 25:18-20). No size is given in scripture; the pair fills the bounds of the measured part."


def pair(site, mat, low=False, level=3):
    comp, y0, z0 = SITES[site]; out = []
    for k, (seed, sx) in enumerate(((1, 1), (2, -1))):
        P = parts(seed, low, level); lo = np.min([a[0].min(0) for a in P.values()], 0); hi = np.max([a[0].max(0) for a in P.values()], 0); s = min((X1 - X0) / (hi[1] - lo[1]), TOP / (hi[2] - lo[2])); print("[fit]", site, k, "scale", round(s, 4), "own size", (hi - lo).round(3))
        off = (sx * (X0 + hi[1] * s), y0, z0 - lo[2] * s - .004); out.append(F.place(P, s, 90 * sx, off, f"{NAME}_{site}_{k}", mat))
    return out


def build():
    for site in SITES:
        core.reset(); o = pair(site, core.shared("gold")); lo, hi = core.bounds(o); print("[bounds]", site, lo.round(3), hi.round(3)); core.save_asset(f"{NAME}_{site}", o, [(SITES[site][0], "cherub")], NOTES)


VIEWS = {"side": ((-.1, 21.9, 2.9), (0, 25, 2.28), 62), "three": ((-2.6, 22.6, 3.6), (0, 25, 2.25), 62), "face": ((-.02, 24.55, 2.62), (-.80, 25, 2.62), 55), "hands": ((-.05, 24.1, 2.9), (-.80, 25, 2.05), 50), "back": ((-3.2, 26.2, 3.0), (-.7, 25, 2.4), 60), "feather": ((-1.6, 24.0, 3.1), (-.85, 24.85, 2.95), 80)}


def shots(names, w=800, h=600, spp=32):
    """Test renders with the shared gold and the measured mercy seat, several views in one process."""
    import materials
    core.reset(); core.load_model("tabernacle", only={("tab.ark", "mercySeat"), ("tab.ark", "chest"), ("tab.ark", "molding")}, material=materials.get); core.load_asset(f"{NAME}_tab", materials.get); F.look("brown_photostudio_02", .9, 2.2, (.03, .03, .032))
    for n in names: p, t, l = VIEWS[n]; F.view(p, t, l); core.render(core.SHOTS / f"fig_ark_{n}.png", w, h, spp)


if __name__ == "__main__":
    if "build" in sys.argv: build()
    if "shot" in sys.argv: shots([a for a in sys.argv[2:] if a in VIEWS] or ["side", "face"])
    if "sim" in sys.argv: simulate()
    if "peek" in sys.argv:
        sys.path.insert(0, sys.argv[-1]); from peek import peek
        core.reset(); t = time.time(); p = parts(1); print({k: len(a[0]) for k, a in p.items()}, time.time() - t); g = (.8, .62, .3); L = [(a[0], a[1], g) for a in p.values()]
        for k, a in p.items(): print(k, a[0].min(0).round(3), a[0].max(0).round(3))
        peek(sys.argv[-1] + "/ark1.png", L, [((-3, -.5, 1.0), (0, -.2, .77), 1.65), ((-2, -2.6, 1.6), (0, -.2, .77), 1.65), ((2, 2.6, 1.6), (0, -.2, .77), 1.65)], 640)
        peek(sys.argv[-1] + "/ark2.png", L, [((-1.2, -3, .9), (0, -.2, .95), .42), ((-3, -1, 1.0), (0, -.2, .85), .6), ((-1, -2.6, 1.6), (0, -.25, .3), .9)], 640)
