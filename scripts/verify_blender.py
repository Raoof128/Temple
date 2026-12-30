"""Second opinion on the finished models: Blender measures the exported GLB files and compares them with the verses.

    pip install bpy==5.3.1          (needs the Python version that bpy release supports)
    node scripts/export_glb.mjs && node scripts/dump_dims.mjs
    python scripts/verify_blender.py

Shares no measuring code with src/core/measure.js. Prints a table, writes docs/verification.json and exits 1 on any
mismatch. glTF is Y-up and Blender is Z-up: the importer turns (x, y, z) into (x, -z, y), so north stays +X, east
becomes -Y and height becomes +Z.
"""
import json
import logging
import math
import pathlib
import sys

try:
    import bpy
    import numpy as np
except ImportError:
    sys.exit("bpy is missing: pip install bpy==5.3.1, or set BLENDER_PYTHON to a Python that has it")

logging.disable(logging.INFO)  # the importer logs every node
ROOT = pathlib.Path(__file__).resolve().parent.parent
AXIS = {"x": 0, "y": 2, "z": 1}
CUBIT_M = {"common": 0.445, "royal": 0.525}


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return bpy.context.scene


def meshes_of(comp, parts):
    """Mesh objects of the named parts, taking the first unit only when a component is repeated."""
    units = sorted((o for o in comp.children if "unitOf" in o), key=lambda o: o.name)
    return [o for o in sorted((units[0] if units else comp).children, key=lambda o: o.name) if o.get("part") in parts], (units[0] if units else comp)


def arrays(obj, frame, first_copy):
    """Vertices in the component's own frame, plus polygon areas and edges. first_copy keeps one repeat of the part."""
    me, n = obj.data, int(obj.get("copies", 1)) if first_copy else 1
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    M = np.array(frame.matrix_world.inverted() @ obj.matrix_world)
    v = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    area = np.empty(len(me.polygons), np.float32)
    me.polygons.foreach_get("area", area)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    if n > 1:
        nv, np_ = len(v) // n, len(area) // n
        if len(v) % n or len(area) % n or ((e < nv).any(axis=1) != (e < nv).all(axis=1)).any():
            raise ValueError(f"{obj.name}: copies are not separate, equal pieces")
        v, area, e = v[:nv], area[:np_], e[(e < nv).all(axis=1)]
    return v, area, e


def hull_perimeter(pts):
    pts = sorted(set(map(tuple, np.round(pts, 6))))
    def half(seq):
        h = []
        for p in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    hull = half(pts) + half(reversed(pts))
    return sum(math.dist(a, b) for a, b in zip(hull, hull[1:] + hull[:1]))


def measure(comp, d):
    objs, frame = meshes_of(comp, d["part"])
    if not objs:
        raise ValueError(f"part not in the GLB: {d['part']}")
    each = d.get("each", False)
    got = [arrays(o, frame, each) for o in (objs[:1] if each else objs)]
    if d["axis"] == "area":
        return float(sum(a.sum() for _, a, _ in got))
    v = np.concatenate([g[0] for g in got])
    if d["axis"] != "girth":
        return float(np.ptp(v[:, AXIS[d["axis"]]]))
    lo, hi = v[:, 2].min(), v[:, 2].max()
    h, cut = lo + (hi - lo) * d.get("at", 0.5), []
    for vv, _, e in got:  # tape measure: hull of the points where edges cross the chosen height
        a, b = vv[e[:, 0]], vv[e[:, 1]]
        hit = (a[:, 2] - h) * (b[:, 2] - h) < 0
        a, b = a[hit], b[hit]
        cut.append((a + (b - a) * ((h - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None])[:, :2])
    return hull_perimeter(np.concatenate(cut))


def centre(comps, cid, part):
    objs, _ = meshes_of(comps[cid], [part])
    p = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in objs])
    return (p.min(axis=0) + p.max(axis=0)) / 2


# (what, component, part, component, part, axis, sign): the first must lie on that side of the second. North +X, east -Y.
SIDES = {
    "tabernacle": [
        ("table north of the lampstand, EXO 26:35", "tab.table", "frame", "tab.lampstand", "stand", 0, 1),
        ("ark west of the veil, EXO 26:33", "tab.ark", "chest", "tab.veil", "veil", 1, 1),
        ("altar east of the laver, EXO 30:18", "tab.altar", "body", "tab.laver", "basin", 1, -1),
        ("gate east of the altar, EXO 27:13", "tab.gate", "screen", "tab.altar", "body", 1, -1),
    ],
    "temple": [
        ("Boaz north of Jachin, 1KI 7:21", "tmp.boaz", "shaft", "tmp.jachin", "shaft", 0, 1),
        ("sea south of the house, 1KI 7:39", "tmp.sea", "basin", "tmp.walls", "southWall", 0, -1),
        ("sea east of the house, 1KI 7:39", "tmp.sea", "basin", "tmp.porch", "front", 1, -1),
        ("ark west of the main hall, 1KI 6:19", "tmp.ark", "chest", "tmp.hekhal", "floor", 1, 1),
    ],
}


def main():
    data = json.loads((ROOT / "exports/dims.json").read_text())
    if data["cubits"] != CUBIT_M:
        sys.exit(f"cubit lengths differ: {data['cubits']} here {CUBIT_M}")
    rows, sides, cubit = [], [], {}
    for name in ("tabernacle", "temple"):
        scene = load(ROOT / f"exports/{name}.glb")
        cubit[name] = scene["cubit"]
        m = CUBIT_M[scene["cubit"]]
        comps = {o["id"]: o for o in bpy.data.objects if "id" in o}
        for d in (d for d in data["dims"] if d["structure"] == name):
            row = {k: d.get(k) for k in ("id", "label", "ref", "axis", "cubits")}
            try:
                metres = measure(comps[d["id"]], d) if d["id"] in comps else None
                if metres is None:
                    raise ValueError("component not in the GLB")
                got = metres / (m * m if d["axis"] == "area" else m)
                row |= {"metres": round(metres, 4), "measured": round(got, 4), "ok": abs(got - d["cubits"]) <= d["tol"] * d["cubits"] + 1e-4}
            except ValueError as e:
                row |= {"ok": False, "error": str(e)}
            rows.append(row)
        for what, a, pa, b, pb, ax, sign in SIDES[name]:
            sides.append({"check": what, "ok": bool((centre(comps, a, pa) - centre(comps, b, pb))[ax] * sign > 0.1)})

    print(f"\nBlender {bpy.app.version_string}, cubit: {cubit}\n")
    print(f"{'':4}{'component':18}{'size':34}{'verse':14}{'claim':>9}{'measured':>10}{'metres':>10}")
    for r in rows:
        tail = f"{r['measured']:>10.3f}{r['metres']:>10.3f}" if "measured" in r else f"  {r['error']}"
        print(f"{'ok' if r['ok'] else '!!':4}{r['id']:18}{r['label'][:32]:34}{r['ref']:14}{r['cubits']:>9.3f}{tail}")
    for s in sides:
        print(f"{'ok' if s['ok'] else '!!':4}{s['check']}")
    failed = sum(not r["ok"] for r in rows + sides)
    print(f"\n{len(rows)} sizes and {len(sides)} positions checked, {failed} failed")
    (ROOT / "docs/verification.json").write_text(json.dumps({"tool": f"Blender {bpy.app.version_string}", "cubit": cubit, "sizes": len(rows), "positions": len(sides), "failed": failed, "rows": rows, "sides": sides}, indent=1) + "\n")
    if failed or not rows:
        sys.exit(1)


if __name__ == "__main__":
    main()
