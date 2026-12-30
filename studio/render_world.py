"""Assemble the dressed world and path-trace it.

  python studio/render_world.py <structure> <station,station|all|still:x,y,z:tx,ty,tz:lens> [--w 6144] [--spp 64] [--time day] [--noise .02] [--out dir]

A panorama holds everyone in their idle pose. For each person who faces that station, the other poses are rendered as small
crops of the same panorama, so the page can cross-fade a face without a second full render.
"""
import argparse, importlib, json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, core
from mathutils import Vector

ap = argparse.ArgumentParser(); ap.add_argument("structure"); ap.add_argument("what")
ap.add_argument("--w", type=int, default=6144); ap.add_argument("--h", type=int); ap.add_argument("--spp", type=int, default=64); ap.add_argument("--noise", type=float, default=0.02)
ap.add_argument("--time", default="day"); ap.add_argument("--out", default=str(core.WORK / "pano")); ap.add_argument("--removed", type=int); ap.add_argument("--no-guiding", action="store_true"); ap.add_argument("--no-assets", action="store_true"); ap.add_argument("--exposure", type=float, default=0); ap.add_argument("--no-poses", action="store_true"); ap.add_argument("--only-poses", action="store_true")
a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
CAST = json.loads((core.ROOT.parent / "src/game/cast.json").read_text())[a.structure]
S = json.loads((core.ROOT / "stations.json").read_text())[a.structure]; prefix = "tab." if a.structure == "tabernacle" else "tmp."
optional = lambda n: importlib.import_module(n) if (core.ROOT / f"{n}.py").exists() else None


def assemble(removed):
    core.reset(); mats, sky = optional("materials"), optional("sky")
    get = mats.get if mats else core.plain_material
    skip, names = set(), []
    for p in sorted(core.ASSETS.glob("*.json")) if not a.no_assets else []:
        d = json.loads(p.read_text()); mine = [r for r in d["replaces"] if r[0].startswith(prefix)]
        if mine or p.stem == ("env_sinai" if prefix == "tab." else "env_moriah"): skip |= {tuple(r) for r in mine}; names.append(p.stem)
    made = core.load_model(a.structure, skip=skip, material=get, max_layer_removed=removed)
    if mats and hasattr(mats, "prepare"):
        for o in made: mats.prepare(o)
    layers = {(r["component"], r["part"]): r["layer"] for r in json.loads((core.WORK / f"{a.structure}.json").read_text())["records"]}
    for n in names:
        for o in [q for q in core.load_asset(n, material=get).all_objects if q]:
            k = (o.get("component"), o.get("part")); c = str(k[0] or "")
            if c and not c.startswith(prefix): o.hide_render = True  # an asset may hold both structures
            if 0 < layers.get(k, o.get("layer", 0)) <= removed: o.hide_render = True
    if not any(n.startswith("env_") for n in names):  # stand-in ground until the landscape is built
        bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, -0.01 if prefix == "tab." else -0.3)); bpy.context.object.data.materials.append(get("sand"))
        for l in bpy.context.object.data.uv_layers[0].data: l.uv *= 900
    for c in CAST:
        n = "ppl_" + c["id"][4:]
        if a.no_assets or not (core.ASSETS / f"{n}.blend").exists(): continue
        names.append(n); core.load_asset(n, material=get)
    pose("idle")
    print("[assets]", names)
    if sky: sky.apply(a.time, a.structure); sky.lamps(a.structure)
    else: core.neutral_light()
    return sky


def pose(name, who=None):
    """Show one pose of one person, or of everyone."""
    for o in bpy.data.objects:
        if o.get("pose") and who in (None, o.get("component")): o.hide_render = o["pose"] != name


def poses(station, w, h):
    """Crops of the panorama in the other poses, for everyone who faces this station. Exposure is left as the panorama set it."""
    eye, r = station["position"], bpy.context.scene.render
    f = out / "poses.json"
    for c in CAST:
        if c["station"] != station["id"]: continue
        mine = [o for o in bpy.data.objects if o.get("component") == c["id"] and o.get("pose")]
        if not mine: continue
        bpy.context.view_layer.update(); uv = []
        for o in mine:
            for q in o.bound_box:
                x, z, y = o.matrix_world @ Vector(q); d = Vector((x - eye[0], y - eye[1], -z - eye[2])).normalized(); uv.append((math.atan2(d.x, -d.z) / math.tau + .5, math.asin(d.y) / math.pi + .5))
        lo = [min(u[i] for u in uv) - .008 for i in (0, 1)]; hi = [max(u[i] for u in uv) + .008 for i in (0, 1)]
        if hi[0] - lo[0] > .5: print("[poses] crosses the seam of the panorama:", c["id"]); continue
        px = [max(0, math.floor(lo[0] * w)), max(0, math.floor(lo[1] * h)), min(w, math.ceil(hi[0] * w)), min(h, math.ceil(hi[1] * h))]
        r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = (px[0] + .01) / w, (px[1] + .01) / h, (px[2] + .01) / w, (px[3] + .01) / h
        for k in sorted({o["pose"] for o in mine} - {"idle"}):
            pose(k, c["id"]); core.render(out / f"{station['id']}-{c['id'][4:]}~{k}.png", w, h, a.spp, a.noise, guiding=station["place"] == "inside" and not a.no_guiding)
        pose("idle", c["id"]); r.use_border = r.use_crop_to_border = False
        d = json.loads(f.read_text()) if f.exists() else {}
        d.setdefault(station["id"], {})[c["id"]] = {"box": [px[0] / w, px[1] / h, px[2] / w, px[3] / h], "poses": sorted({o["pose"] for o in mine} - {"idle"})}; f.write_text(json.dumps(d))


def meter(key=0.17):
    """Expose like a camera: a tiny render, then stops so that the middle of the picture lands on `key`."""
    import numpy as np
    s = bpy.context.scene; f = core.WORK / "meter.exr"; r = s.render; keep = s.view_settings.exposure; s.view_settings.exposure = 0
    s.cycles.use_guiding = False; s.cycles.samples = 24; s.cycles.use_denoising = True; r.resolution_x, r.resolution_y = 256, 256 * r.resolution_y // max(1, r.resolution_x); r.image_settings.file_format = "OPEN_EXR"; r.filepath = str(f)
    with core.cpu_lock("meter"): bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(f), check_existing=False); a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], -1)[..., :3]; bpy.data.images.remove(im); f.unlink(); s.view_settings.exposure = keep
    a = a[im_rows(a.shape[0])]; L = a @ np.array([.2126, .7152, .0722], np.float32); mid = math.exp(np.log(L + 1e-5).mean()); hi = np.percentile(L, 97)
    ev = min(math.log2(key / mid), math.log2(3.2 / max(hi, 1e-6))); print(f"[meter] mid {mid:.4f} high {hi:.3f} -> {ev:+.2f} stops"); return ev


def im_rows(h): return slice(h // 6, h - h // 6)  # ignore the poles, which a panorama over-counts


def shoot(sky, name, place, w, h, exposure=0):
    v = bpy.context.scene.view_settings; bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = w, h
    v.exposure = (meter() if place == "inside" else sky.exposure_for(place, a.time) if sky else 0) + exposure
    if not a.only_poses: core.render(out / f"{name}.png", w, h, a.spp, a.noise, guiding=place == "inside" and not a.no_guiding)


if a.what.startswith("still:"):
    _, p, t, lens, *name = a.what.split(":"); sky = assemble(a.removed or 0)
    p, t = ([float(q) for q in v.split(",")] for v in (p, t)); core.camera(p, t, float(lens))
    inside = p[2] < (0 if prefix == "tab." else 14) and abs(p[0]) < 10 and p[1] < 33
    shoot(sky, name[0] if name else "still", "inside" if inside else "outside", a.w, a.h or a.w * 10 // 16, a.exposure)
else:
    todo = [s for s in S if a.what == "all" or s["id"] in a.what.split(",")]
    for removed in sorted({s.get("removed", 0) for s in todo}):
        sky = assemble(removed)
        for s in todo:
            if s.get("removed", 0) != removed: continue
            core.camera(s["position"], pano=True); shoot(sky, s["id"], s["place"], a.w, a.w // 2, s.get("exposure", 0) + a.exposure)
            if not a.no_poses: poses(s, a.w, a.w // 2)
