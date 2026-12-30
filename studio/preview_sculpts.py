"""Quick looks at the sculpted assets without the renderer. Output goes to studio/work/previews.

  python preview_sculpts.py basin             the Sea's brim and body, traced
  python preview_sculpts.py panels            lion, cherub and bull panels of the stands in raking light
  python preview_sculpts.py reliefs           wall cherubim and palm in raking light
  python preview_sculpts.py web               the reduced web meshes, traced without their normal maps
  python preview_sculpts.py check             re-import each web copy; print bounds, winding, materials and part names

The ox:     python build_sea.py ox work/previews .0135 0 side quick
A stand:    python build_stands.py quick work/previews
A capital:  python build_pillars.py quick work/previews
Real renders take the lock: python build_<sea|stands|pillars|reliefs>.py shot <folder> <view,view>
"""
import json, math, struct, sys
import bpy, numpy as np
import core, sculpt_lib as S

OUT = core.WORK / "previews"; OUT.mkdir(parents=True, exist_ok=True); NAMES = ("sea", "stands", "pillars", "reliefs")


def basin():
    import build_sea as B
    core.reset(); it = [B.basin_mesh()]; G = B.gourd_meshes()
    for row, z in enumerate((3.705, 3.50)):
        for i in range(B.GOURDS):
            a = (i + row * .5) / B.GOURDS * 2 * math.pi; b = a + math.pi / 2
            if abs((b + math.pi) % (2 * math.pi) - math.pi) > .35: continue
            g = G[i % 3]; R = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]]); it.append((g[0] @ R.T + np.array([(B.R0 + .02) * math.cos(a), (B.R0 + .02) * math.sin(a), B.BASE + z]), g[1], g[2]))
    S.quick(OUT / "basin.png", it, [(20, 12), (0, 5, (0, -4.9, 7.9), 2.0), (0, 40, (0, -4.8, 8.3), 2.0)])


def panels():
    import build_sea as SEA, build_stands as B
    core.reset(); B.ANIMAL["lion"] = B.lion(); v, f, _, _ = SEA.build_ox(dict(SEA.POSES[1], yaw=0, roll=0, pitch=-10, fore=(-.42, .34), hind=(.36, -.30)), 4, .024); B.ANIMAL["bull"] = (v / 3.5, f)
    S.carve_quick(OUT / "panels.png", [B.panel(k, B.ANIMAL.get(k)) for k in ("lion", "cherub", "bull")])


def reliefs():
    import build_reliefs as R
    core.reset(); S.carve_quick(OUT / "reliefs.png", [R.cherub(0, 3, 1), R.palm(0, 1), R.cherub(1, 4, -1), R.flower_band(0), R.flower_band(1, kind=1)])


def load(name):
    core.reset(); bpy.context.scene.unit_settings.scale_length = 1; bpy.ops.import_scene.gltf(filepath=str(S.WEB / f"{name}.glb")); bpy.context.view_layer.update(); return [o for o in bpy.data.objects if o.type == "MESH"]


def web():
    for name, c, r, views in (("sea", core.V(-36, 0, 38), 99, [(20, 12, (0, 0, 4), 17), (10, 8, (0, -7, 3), 5)]), ("stands", core.V(-36, 0, 10), 3, [(28, 12, (0, 0, 2.6), 6.4)]), ("pillars", core.V(-5.4, 3, 20.5), 3, [(0, 3, (0, 0, 20.4), 6.4)])):
        it = []
        for o in load(name):
            m = np.array(o.matrix_world); m[:3, 3] -= np.array(c)
            if np.abs(m[:2, 3]).max() < r: v, f = S.arrays(o.data); it.append(((v @ m[:3, :3].T + m[:3, 3]).astype(S.F), f, np.zeros((len(v), 3)) + [.2, .1, 0]))
        S.quick(OUT / f"web_{name}.png", it, views, size=(700, 560))


def check():
    for name in NAMES:
        b = (S.WEB / f"{name}.glb").read_bytes(); g = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]]); objs = load(name); lo, hi = core.bounds(objs); tri = {o.data.name: len(S.arrays(o.data)[1]) for o in objs}
        print(name, lo.round(2), hi.round(2), "triangles", sum(tri[o.data.name] for o in objs), "mirrored", sum(o.matrix_world.determinant() < 0 for o in objs), sorted({m["name"] for m in g["materials"]}), sorted({"/".join((n["extras"]["component"], n["extras"]["part"])) for n in g["nodes"]}))


if __name__ == "__main__": {"basin": basin, "panels": panels, "reliefs": reliefs, "web": web, "check": check}[sys.argv[1]]()
