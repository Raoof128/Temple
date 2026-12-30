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
    core.reset(); o, rig, J, eyes, W, names = F.body(MIX, 1); v, f = F.co(o.data), F.quads(o.data); bpy.data.objects.remove(o)
    k = [i for i, n in enumerate(names) if any(a in n for a in ("hand", "index", "middle", "ring", "pinky", "thumb", "head"))]; soft = np.where(W[:, k].sum(1) > .3, 0., 1.)
    F.collider(F.skinned("coll", F.relax(v, f, 30, .5, soft), f, W, names, rig)); F.pose(rig, F.mirror({"upper.L": [("y", -58)], "fore.L": [("y", -6)]})); a = {b.name: b.matrix_basis.to_quaternion() for b in rig.pose.bones}
    stand(rig); b = {x.name: x.matrix_basis.to_quaternion() for x in rig.pose.bones}
    for fr in range(1, 62, 4):
        t = float(F.smoothstep(10, 58, fr))
        for x in rig.pose.bones: x.matrix_basis = a[x.name].slerp(b[x.name], t).to_matrix().to_4x4()
        bpy.context.view_layer.update(); z = F.deform(v, W, F.bone_mats(rig))[:, 2].min()
        for x in rig.pose.bones: x.keyframe_insert("rotation_quaternion", frame=fr)
        rig.location = (0, 0, -z); rig.keyframe_insert("location", frame=fr)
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


if __name__ == "__main__":
    if "sim" in sys.argv: simulate()
