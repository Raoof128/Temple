"""Make a sculpted part lighter, so a scene fits a computer with 8 GB of memory.

  python studio/slim_asset.py cherub_ark_tab 700000            every mesh down to at most this many points
  python studio/slim_asset.py tent_coverings 90000 fibres,sewing   only meshes whose name holds one of these words

Points go where the surface is flat and stay where it bends. Sizes are measured before and after, and nothing is saved if
the bounds of any mesh move by more than 0.2% of its size. Only studio/work changes: the full version stays in studio/pack
(`python3 studio/pack.py unpack --force` brings it back), so do not run `pack.py pack` for a slimmed part unless that is the aim.
"""
import hashlib, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np, core


def box(me): a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); a = a.reshape(-1, 3); return a.min(0), a.max(0)


def slim(me, most, tol=.002):
    """A decimated copy of the mesh. Raises ValueError if it comes out empty or if its bounds moved by more than `tol` of its size."""
    n = len(me.vertices); lo, hi = box(me); o = bpy.data.objects.new("slim", me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = most / n; m.use_collapse_triangulate = True
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); bpy.data.objects.remove(o)
    if not len(new.vertices): raise ValueError(f"{me.name}: decimating gave an empty mesh")
    a, b = box(new); off = max(np.abs(a - lo).max(), np.abs(b - hi).max()) / max((hi - lo).max(), 1e-9)
    if off > tol: bpy.data.meshes.remove(new); raise ValueError(f"{me.name}: bounds moved by {off:.2%}")
    new.shade_smooth() if me.polygons[0].use_smooth else None; print(f"[slim] {me.name}: {n} -> {len(new.vertices)} points, bounds moved {off:.3%}", flush=True); return new


def main(name, most, words=()):
    core.reset(); f = core.ASSETS / f"{name}.blend"; tmp = f.with_suffix(".slim"); before = f.stat().st_size
    with bpy.data.libraries.load(str(f), link=False) as (s, d): d.collections = [name]
    col = d.collections[0]
    for me in {o.data for o in col.all_objects if o.type == "MESH"}:
        if len(me.vertices) <= most or (words and not any(w in me.name for w in words)): continue
        try: new = slim(me, most)
        except ValueError as e: sys.exit(f"{e}, nothing saved")
        n = me.name; me.user_remap(new); bpy.data.meshes.remove(me); new.name = n
    bpy.data.libraries.write(str(tmp), {col}, fake_user=True, compress=True); tmp.replace(f); print(f"[slim] {f.name}: {before / 1e6:.0f} -> {f.stat().st_size / 1e6:.0f} MB")


GROUND = {"land", "court_ground", "court_dust"}  # these surround the viewer and are already finer close by, so they are only thinned evenly


def chosen(o, only):
    """Does the name or the component of an object start with one of these?"""
    return o.name.startswith(only) or str(o.get("component") or "").startswith(only)


def by_distance(eyes, width, least=20000, density=1., only=""):
    """Level of detail for a panorama `width` pixels wide, seen from the points `eyes` (Blender axes). Geometry is what fills the memory
    of an outdoor view: about 400 bytes a triangle. Each heavy mesh keeps `density` points per pixel that its surface could cover from
    the nearest eye, in steps of two so that the copies in work/cache/lod can be used again. Scattered stones are left alone. `only`: thin nothing but objects whose name or component starts so."""
    from mathutils import Vector
    use, keep, ground = {}, set(), set(); bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or not chosen(o, only): continue
        if o.instance_type != "NONE" or o.modifiers or o.data.shape_keys or str(o.get("component") or "").startswith("env.") and o.name.split(".")[0] not in GROUND: keep.add(o.data); continue
        if o.hide_render: continue
        if o.name.split(".")[0] in GROUND: ground.add(o.data)
        c = np.array([o.matrix_world @ Vector(q) for q in o.bound_box]); lo, hi = c.min(0), c.max(0)
        d = min(np.linalg.norm(np.maximum(np.maximum(lo - e, e - hi), 0)) for e in np.array(eyes, float)); u = use.setdefault(o.data, [1e9, 0]); u[0] = min(u[0], max(d, .5)); u[1] = max(u[1], max(o.matrix_world.to_scale()))
    d = core.WORK / "cache" / "lod"; d.mkdir(parents=True, exist_ok=True); was = now = 0
    for me, (dist, scale) in use.items():
        n = len(me.vertices); was += n; now += n
        if me in keep or n < least or n > 4 * max(len(me.polygons), 1): continue
        a = np.empty(len(me.polygons), np.float32); me.polygons.foreach_get("area", a); want = max(least / 4, density * float(a.sum()) * (scale * width / (2 * np.pi * dist)) ** 2)
        k = int(np.floor(np.log2(n / want))) if want < n else 0
        if me in ground: k = 2 if width <= 2048 else 1
        if k < 1: continue
        lo, hi = box(me); f = d / f"{me.name.replace('/', '_')}-{n}-{hash_of(lo, hi)}-{k}.blend"; mats = list(me.materials)
        if f.exists():
            with bpy.data.libraries.load(str(f), link=False) as (s, t): t.meshes = s.meshes
            new = t.meshes[0]
        else:
            px = 2 * np.pi * dist / width / max(scale * float((hi - lo).max()), 1e-9)  # one pixel, as a share of the part: an outline may move by half of that and nobody can see it
            try: new = slim(me, n >> k, float(np.clip(px / 2, .004, .03)))
            except ValueError as e: print("[lod] kept whole:", e); continue
            for i in range(len(new.materials)): new.materials[i] = None
            bpy.data.libraries.write(str(f), {new}, fake_user=True, compress=True)
        for i, m in enumerate(mats): new.materials[i] = m
        name = me.name; me.user_remap(new); bpy.data.meshes.remove(me); new.name = name; now += len(new.vertices) - n
    print(f"[lod] {was / 1e6:.2f} -> {now / 1e6:.2f} M points in the parts")
    hair([np.array(e, float) for e in eyes], only=only)


def hair(eyes, near=6., only=""):
    """People further away than `near` cubits keep a share of their strands, falling with distance; the rest grow thicker to cover the same skin."""
    from mathutils import Vector
    for o in bpy.context.scene.objects:
        if o.type != "CURVES" or o.hide_render or o.get("thinned") or not chosen(o, only) or len(o.data.curves) < 500: continue
        c = np.array([o.matrix_world @ Vector(q) for q in o.bound_box]); d = min(np.linalg.norm(np.maximum(np.maximum(c.min(0) - e, e - c.max(0)), 0)) for e in eyes)
        if d <= near: continue
        n = len(o.data.curves); share = max(near / d * .6, .1); drop = np.nonzero(np.random.default_rng(1).random(n) > share)[0]; o.data.remove_curves(indices=drop.tolist()); o["thinned"] = share
        r = o.data.attributes.get("radius")
        if r: v = np.empty(len(r.data), np.float32); r.data.foreach_get("value", v); r.data.foreach_set("value", v * share ** -.7)
        print(f"[lod] {o.name}: {n} -> {len(o.data.curves)} strands at {d:.0f} cubits")


def hash_of(*a): return hashlib.sha1(b"".join(np.round(x, 4).tobytes() for x in a)).hexdigest()[:8]


if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",") if len(sys.argv) > 3 else ())
