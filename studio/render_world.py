"""Assemble the dressed world and path-trace it.

  python studio/render_world.py <structure> <station,station|all|still:x,y,z:tx,ty,tz:lens> [--w 6144] [--spp 64] [--time day] [--noise .02] [--out dir]
"""
import argparse, importlib, json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, core

ap = argparse.ArgumentParser(); ap.add_argument("structure"); ap.add_argument("what")
ap.add_argument("--w", type=int, default=6144); ap.add_argument("--h", type=int); ap.add_argument("--spp", type=int, default=64); ap.add_argument("--noise", type=float, default=0.02)
ap.add_argument("--time", default="day"); ap.add_argument("--out", default=str(core.WORK / "pano")); ap.add_argument("--removed", type=int); ap.add_argument("--no-guiding", action="store_true"); ap.add_argument("--no-assets", action="store_true"); ap.add_argument("--exposure", type=float, default=0)
a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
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
        for o in core.load_asset(n, material=get).all_objects:
            k = (o.get("component"), o.get("part")); c = str(k[0] or "")
            if c and not c.startswith(prefix): o.hide_render = True  # an asset may hold both structures
            if 0 < layers.get(k, o.get("layer", 0)) <= removed: o.hide_render = True
    if not any(n.startswith("env_") for n in names):  # stand-in ground until the landscape is built
        bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, -0.01 if prefix == "tab." else -0.3)); bpy.context.object.data.materials.append(get("sand"))
        for l in bpy.context.object.data.uv_layers[0].data: l.uv *= 900
    print("[assets]", names)
    if sky: sky.apply(a.time); sky.lamps(a.structure)
    else: core.neutral_light()
    return sky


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
    core.render(out / f"{name}.png", w, h, a.spp, a.noise, guiding=place == "inside" and not a.no_guiding)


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
