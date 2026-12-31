"""Check sculpted parts against the measured model: right size, right place, nothing floating.

  python studio/check_assets.py [asset ...] [--self-test]        writes studio/work/checks/<asset>.json

Size and place: each part that a sculpture replaces must fill the same box as the measured part.
Floating: every separate piece of mesh must lead back, piece by touching piece, to the ground or to the measured building.
That test compares boxes, so it finds pieces hanging in clear air, not hairline gaps.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, core, numpy as np

CAST = json.loads((pathlib.Path(__file__).resolve().parent.parent / "src/game/cast.json").read_text()); REACH = 0.06; OUT = core.WORK / "checks"; OUT.mkdir(exist_ok=True)


def measured():
    """(component, part) -> list of boxes, in model space."""
    out = {}
    for s in ("tabernacle", "temple"):
        meta = json.loads((core.WORK / f"{s}.json").read_text()); raw = (core.WORK / f"{s}.bin").read_bytes()
        for r in meta["records"]:
            g = meta["geometries"][r["geometry"]]["position"]; p = np.frombuffer(raw, np.float32, g[1], g[0]).reshape(-1, 3); lo, hi = p.min(0), p.max(0)
            c = np.array([[x, y, z, 1] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]); M = np.frombuffer(raw, np.float32, r["matrices"][1], r["matrices"][0]).reshape(-1, 4, 4); exact = len(M) * len(p) < 4e6
            for m in M:
                q = (p @ m[:3, :3] + m[3, :3]) if exact else (c @ m)[:, :3]; out.setdefault((r["component"], r["part"]), []).append((q.min(0), q.max(0)))
    return out


def pieces(names, deps):
    """Every visible mesh, instances included: (component, part), object name, low and high corners of each separate piece."""
    known = {}
    for i in deps.object_instances:
        o = i.object; src = (i.parent if i.is_instance and i.parent else o).original
        if o.type != "MESH" or src.name not in names or src.hide_render: continue
        key = o.data.as_pointer() if i.is_instance else o.name
        if key not in known:
            m = o.data; n = len(m.vertices); v = np.empty(n * 3, np.float32); m.vertices.foreach_get("co", v); d = np.empty(len(m.edges) * 2, np.int32); m.edges.foreach_get("vertices", d); d = d.reshape(-1, 2); L = np.arange(n)
            while n:  # label propagation with pointer jumping
                k = np.minimum(L[d[:, 0]], L[d[:, 1]]); N = L.copy(); np.minimum.at(N, d[:, 0], k); np.minimum.at(N, d[:, 1], k); N = N[N]
                if (N == L).all(): break
                L = N
            known[key] = (v.reshape(-1, 3), np.unique(L, return_inverse=True)[1])
        v, k = known[key]
        if not len(v): continue
        M = np.array(i.matrix_world); v = v @ M[:3, :3].T + M[:3, 3]; v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1); c = k.max() + 1; lo = np.full((c, 3), 1e9); hi = -lo; np.minimum.at(lo, k, v); np.maximum.at(hi, k, v)
        yield (src.get("component"), src.get("part")), src.name, lo, hi


def main(names):
    ref = measured(); every = [b for bs in ref.values() for b in bs]; RL, RH = np.array([b[0] for b in every]), np.array([b[1] for b in every]); RK = [k for k, bs in ref.items() for _ in bs]
    for name in names:
        side = json.loads((core.ASSETS / f"{name}.json").read_text()); core.reset(); col = core.load_asset(name); bpy.context.view_layer.update(); deps = bpy.context.evaluated_depsgraph_get()
        if TEST: o = [q for q in col.all_objects if q and q.type == "MESH"][0]; o.location.z += 60; bpy.context.view_layer.update(); print("[self-test] lifted", o.name)
        box, L, H, who = {}, [], [], []; gone = {tuple(r) for r in side["replaces"]}
        for k, label, lo, hi in pieces({q.name for q in col.all_objects if q}, deps):
            b = box.setdefault(k, [lo.min(0), hi.max(0)]); b[0] = np.minimum(b[0], lo.min(0)); b[1] = np.maximum(b[1], hi.max(0)); L.append(lo); H.append(hi); who += [(k, label)] * len(lo)
        sizes = []
        for k in sorted(gone):
            if k not in ref: sizes.append({"part": "/".join(k), "problem": "not in the measured model"}); continue
            if k not in box: sizes.append({"part": "/".join(k), "problem": "replaced but nothing carries this name"}); continue
            a, b = np.min([q[0] for q in ref[k]], 0), np.max([q[1] for q in ref[k]], 0); off = np.maximum(np.abs(box[k][0] - a), np.abs(box[k][1] - b)); sizes.append({"part": "/".join(k), "measured": np.round(b - a, 3).tolist(), "sculpted": np.round(box[k][1] - box[k][0], 3).tolist(), "worst": round(float(off.max()), 3)})
        L, H = np.concatenate(L), np.concatenate(H); used = {k[0].split(".")[0] for k in gone if k[0]}
        used |= {{"tabernacle": "tab", "temple": "tmp"}[w] for w, c in CAST.items() if isinstance(c, list) and any("ppl_" + p["id"][4:] == name for p in c)}  # people stand on the floors of their building
        # solid neighbours from the measured model: walls, floors, boards. A hollow shell such as the tent has no thin side, so its box proves nothing.
        keep = np.array([k not in gone and k[0].split(".")[0] in used for k in RK]) & ((RH - RL).min(1) <= 6.1); bl, bh = RL[keep], RH[keep]
        held = L[:, 1] < REACH
        for i in range(0, len(bl), 256): held |= ((L[:, None] - REACH <= bh[None, i:i + 256]) & (H[:, None] + REACH >= bl[None, i:i + 256])).all(2).any(1)
        front = np.flatnonzero(held)
        while len(front):  # whatever touches something held is held too
            free = np.flatnonzero(~held); new = np.zeros(len(free), bool)
            for i in range(0, len(front), 256): f = front[i:i + 256]; new |= ((L[free][:, None] - REACH <= H[f][None]) & (H[free][:, None] + REACH >= L[f][None])).all(2).any(1)
            front = free[new]; held[front] = True
        loose = {}
        for i in np.flatnonzero(~held): loose.setdefault("/".join(map(str, who[i][0])), []).append(np.round((L[i] + H[i]) / 2, 2).tolist())
        rep = {"asset": name, "pieces": len(L), "sizes": sizes, "floating": {k: {"count": len(v), "first": v[:4]} for k, v in loose.items()}}; (OUT / f"{name}{'-selftest' if TEST else ''}.json").write_text(json.dumps(rep, indent=1))
        bad = [s for s in sizes if s.get("problem") or s["worst"] > 0.1]
        print(f"[{name}] {len(L)} pieces, {len(sizes)} parts, {len(bad)} to look at, floating {rep['floating'] or 'none'}")
        for s in bad: print("   ", s)


TEST = "--self-test" in sys.argv  # lifts one object into the air: the check must then report it
main([n for n in sys.argv[1:] if n != "--self-test"] or [p.stem for p in sorted(core.ASSETS.glob("*.json")) if not p.stem.startswith(("env_", "ppl_"))])
