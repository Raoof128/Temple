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
ap.add_argument("--raw", action="store_true", help="store raw light, to be cleaned by develop.py, which needs less memory")
ap.add_argument("--strip", type=int, help="with --raw: only this strip, so that each can have a process of its own")
ap.add_argument("--seam", action="store_true", help="only a narrow strip across the join behind the viewer; develop.py lays it over the finished picture")
ap.add_argument("--outlook", action="store_true", help="with --box, for a room whose door stands open: what is seen outside, without the inner rooms. Needs a --scene of its own"); ap.add_argument("--box", help="with --raw: only this part, as name:left,top,right,bottom in pixels (left below 0 for a part that crosses the join behind the viewer), to lay over a finished picture (develop.py --patch <view>-<name>~box) when one small thing has changed")
ap.add_argument("--lod", type=int, default=0, help="with --lean: thin outdoor parts as if the picture were this wide")
ap.add_argument("--lean", action="store_true", help="leave out the parts that cannot be seen from these stations, thin out what is far away, and load textures in tiles, to save memory")
ap.add_argument("--pose", help="with --only-poses: this pose only. A second render in the same process needs about 2 GB more. `idle` gives a piece to lay over a finished panorama (develop.py --patch)")
ap.add_argument("--who", help="with --only-poses: this person only")
ap.add_argument("--fill", help="try another portrait light: watts,kelvin")
ap.add_argument("--scene", help="a .blend file. If it is missing, build the scene, save it there and stop. If it is there, open it and render: a process that starts from the thinned scene never holds the full one")
a = ap.parse_args(); TAG = "" if a.time == "day" else f"-{a.time}"  # t-gate-dusk.png beside t-gate.png
out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
CAST = json.loads((core.ROOT.parent / "src/game/cast.json").read_text())[a.structure]
S = json.loads((core.ROOT / "stations.json").read_text())[a.structure]; prefix = "tab." if a.structure == "tabernacle" else "tmp."
# Parts outside the rooms. The sky still lights the scene, and the measured model still stands in for walls and coverings.
OUTDOOR = {"tab.": {"env_sinai", "camp", "standards", "court_hangings", "bronzework"}, "tmp.": {"env_moriah", "sea", "stands", "bronzework"}}
VEILED = {"tab.": ({"t-door", "t-holy"}, {"cherub_ark_tab"}), "tmp.": ({"s-porch", "s-hall", "s-mid", "s-inner"}, {"cherub_ark_tmp"})}  # stations from which the veil hides the Ark
INDOOR = {"tab.": {"cherub_ark_tab"}, "tmp.": {"cherub_ark_tmp", "furniture_tmp", "reliefs", "veils"}}  # not seen from the court
COVERED = {"tab.veil", "tab.ark", "tab.table", "tab.lampstand", "tab.incense", "tab.linen"}  # inside the tent: from the court the door screen and the covers hide them
OUTER = {"tab.goat", "tab.ram", "tab.tachash"}  # covers above the linen: from inside they only keep the sun out, so the plain measured ones will do
DRESS = {("tab.boards", "board"): "goldWall"}  # sheet gold nailed over wood (Exodus 26:29), where the measured model only says gold
# The text names no lamp in the innermost room, and 1 Kings 8:12 speaks of thick darkness: with none, the picture is black. The only
# light it lets us carry in is the high priest's censer of coals (Leviticus 16:12), so a faint one stands beside the viewer. Conjecture.
# stops below the meter after sunset, where .45 is not enough: the porch is dark itself but looks out on the sky and into the lamplit hall
EVENING = {"s-porch": {"dusk": 1.1, "night": 1.8}}
WHITE = {"t-door": (4600, -15), "s-porch": (4600, -15),  # by the door daylight outweighs the lamps, so the camera is set between the two
         **dict.fromkeys(("s-hall", "s-mid", "s-inner"), (3600, -50)), "s-debir": (3200, -58)}  # floor, walls and ceiling of gold: light turns redder at each bounce. Measured in s-hall with LAMP_TEMPLE: hue 37 (pure gold 38, copper 17)
CITY = {"s-air", "s-open"}  # the views from above, which look over the wall of the court into the city (build_city_asset.py)
STREET = CITY | {"s-gate", "s-sea", "s-steps", "s-stands"}  # the court, whose gate stands open to the street
# Rooms of the Temple whose doors stand open. The room and all that is seen outside do not fit in 8 GB together, so the room is rendered
# first and then, with --outlook and --box, the opening alone, with the court, the land and the city but without the inner rooms.
OUTLOOK = {"s-porch", "s-hall", "s-mid", "s-inner"}
THIN = {"s-open": .3, "t-open": .5}  # the buildings open from above, inside and out: with 8 GB of memory they only fit with fewer points for each pixel
CENSER = {"t-most": (1.0, (.9, -.5, -1.3)), "s-debir": (12.0, (3.5, 1.5, 7.0))}  # strength and place, measured from the camera. In the Temple it hangs high: held low, the Ark mirrored it as a white patch
# The lamp keeper faces the doors, so only cool daylight falls on his front, and a camera balanced for lamps in a room of gold turned
# him teal, white linen included. A soft warm light in front of him, which touches nobody and nothing else, stands in for the one a photographer would set up.
FILL = {"ppl.lamps": (95, 2700)}  # watts and kelvin
optional = lambda n: importlib.import_module(n) if (core.ROOT / f"{n}.py").exists() else None


def mem(what):
    """Say how much memory this process holds, to find the step that fills it."""
    if a.lean and sys.platform == "darwin": from tools.guard import footprint; import os; print(f"[mem] {what}: {footprint(os.getpid()):.1f} GB", flush=True)


def scene(removed, stations):
    f = pathlib.Path(a.scene) if a.scene else None
    if f and f.exists():
        bpy.ops.wm.open_mainfile(filepath=str(f.resolve()), load_ui=False); bpy.context.scene.cycles.device = "GPU" if core.gpu() else "CPU"; mem("scene opened"); sky = optional("sky")
        if sky and bpy.context.scene.world.name.split(".")[0] != f"sky_{a.time}": sky.apply(a.time, a.structure)  # one saved scene serves every time of day
        if sky: sky.hearths(a.time)
        if bpy.data.objects.get("city_lamps"): optional("build_city_asset").evening(a.time)
        return sky
    sky = assemble(removed, stations); mend()
    if f:
        bpy.data.orphans_purge(do_recursive=True); tmp = f.with_suffix(".part.blend"); bpy.ops.wm.save_as_mainfile(filepath=str(tmp.resolve()), copy=True, compress=False, relative_remap=False)
        tmp.replace(f); mem("scene saved"); print(f"[scene] {f.name} {f.stat().st_size / 1e6:.0f} MB", flush=True); sys.exit()
    return sky


def mend():
    """Small repairs to stored landscapes that do not need the landscape built again."""
    for me in bpy.data.meshes:
        if me.name.split(".")[0] == "court_ground" and "dust" in me.attributes: import build_env_sinai; build_env_sinai.join_road(me); print("[mend] the path runs on into the road", flush=True)
    g, l = (next((o.data for o in bpy.data.objects if o.name.split(".")[0] == n), None) for n in ("court_ground", "land"))
    if g and l: import build_env_sinai; build_env_sinai.join_ground(g, l)
    import terrain_lib; terrain_lib.cut_out()


def assemble(removed, stations=()):
    core.reset(); r = bpy.context.scene.render; r.use_texture_cache = r.use_auto_generate_texture_cache = a.lean  # loads only the tiles and sizes the picture needs
    place = {s["place"] for s in S if s["id"] in stations} or {"inside"}; place = {"outside"} if a.outlook else place; indoors = a.lean and place == {"inside"}; outdoors = a.lean and place == {"outside"} and not removed; unseen = set()
    if indoors: unseen = OUTDOOR[prefix] | (VEILED[prefix][1] if stations and set(stations) <= VEILED[prefix][0] else set())
    elif outdoors: unseen = INDOOR[prefix]
    if a.outlook: unseen = INDOOR[prefix] | {"cherubim_debir", "ppl_lamps"}
    mats, sky = optional("materials"), optional("sky")
    get = mats.get if mats else core.plain_material
    skip, names, hidden = set(), [], []
    for p in sorted(core.ASSETS.glob("*.json")) if not a.no_assets else []:
        if p.stem in unseen: hidden.append(p.stem); skip |= {tuple(r) for r in json.loads(p.read_text())["replaces"]}; continue
        d = json.loads(p.read_text()); mine = [r for r in d["replaces"] if r[0].startswith(prefix) and not (indoors and r[0] in OUTER)]
        if mine or p.stem == ("env_sinai" if prefix == "tab." else "env_moriah"): skip |= {tuple(r) for r in mine}; names.append(p.stem)
    made = core.load_model(a.structure, skip=skip, material=get, max_layer_removed=removed)
    for o in made:
        n = DRESS.get((o["component"], o["part"]))
        if n: o.data.materials[0] = get(n)
    if mats and hasattr(mats, "prepare"):
        for o in made: mats.prepare(o)
    layers = {(r["component"], r["part"]): r["layer"] for r in json.loads((core.WORK / f"{a.structure}.json").read_text())["records"]}
    for n in names:
        for o in [q for q in core.load_asset(n, material=get).all_objects if q]:
            k = (o.get("component"), o.get("part")); c = str(k[0] or "")
            if indoors and c in OUTER or outdoors and (c in COVERED or "fibres" in o.name): bpy.data.objects.remove(o); continue
            other = c.startswith("tmp." if prefix == "tab." else "tab.")  # an asset may hold both structures; landscapes (env.) belong to neither
            if other or 0 < layers.get(k, o.get("layer", 0)) <= removed:
                o.hide_render = True
                if a.lean: bpy.data.objects.remove(o)
    if prefix == "tmp." and stations and set(stations) <= STREET | (OUTLOOK if a.outlook else set()) and not a.no_assets and (core.ASSETS / "city.blend").exists(): names.append("city"); core.load_asset("city", material=get)
    if not any(n.startswith("env_") for n in names):  # stand-in ground until the landscape is built
        bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, -0.01 if prefix == "tab." else -0.3)); bpy.context.object.data.materials.append(get("sand"))
        for l in bpy.context.object.data.uv_layers[0].data: l.uv *= 900
    mem("parts")
    for c in CAST:
        n = "ppl_" + c["id"][4:]
        if a.no_assets or n in unseen or not (core.ASSETS / f"{n}.blend").exists(): continue
        names.append(n); col = core.load_asset(n, material=get)
        if a.lean and stations:  # one person at a time, so that nine full ones are never held together
            here = c["station"] in stations and not a.no_poses
            for o in [o for o in col.all_objects if not here and o.get("pose") not in (None, "idle")]: bpy.data.objects.remove(o)
            bpy.data.orphans_purge(do_recursive=True)
            if place == {"outside"} and not here:
                import slim_asset
                slim_asset.by_distance([(s["position"][0], -s["position"][2], s["position"][1]) for s in S if s["id"] in stations], a.lod or a.w, density=min([THIN.get(i, 1.) for i in stations]), only=("ppl.",)); bpy.data.orphans_purge(do_recursive=True)
            mem(n)
    if a.lean and a.no_poses:
        for o in [o for o in bpy.data.objects if o.get("pose") not in (None, "idle")]: bpy.data.objects.remove(o)
    pose("idle"); bpy.data.orphans_purge(do_recursive=True) if a.lean else None
    full = set(stations) == {"s-debir"}  # four gold figures in one room do not fit in 8 GB either, but here nothing goes below what a 4096 pixel picture shows
    if a.lean and (place == {"outside"} or full):
        import slim_asset
        slim_asset.by_distance([(s["position"][0], -s["position"][2], s["position"][1]) for s in S if s["id"] in stations], max(a.w, 4096) if full else a.lod or a.w, least=3000 if set(stations) <= CITY else 20000, density=min([THIN.get(i, .5 if a.outlook else 1.) for i in stations])); bpy.data.orphans_purge(do_recursive=True)
    elif a.lean:  # rooms keep every carving; the people outside the door need only the points that can be seen
        import slim_asset
        slim_asset.by_distance([(s["position"][0], -s["position"][2], s["position"][1]) for s in S if s["id"] in stations], max(a.w, 4096), least=2000, only=("priest_", "ppl.")); bpy.data.orphans_purge(do_recursive=True)
    if a.outlook:  # fine dust on the paving is too small to see from a room
        for o in [o for o in bpy.data.objects if o.name.split(".")[0] == "court_dust"]: bpy.data.objects.remove(o)
        bpy.data.orphans_purge(do_recursive=True)
    if "city" in names: optional("build_city_asset").settle()  # after the thinning, which may bring a stored copy of the whole hill
    print("[assets]", names, "left out:", hidden)
    mem("thinned")
    if sky: sky.apply(a.time, a.structure); sky.lamps(a.structure)
    if "city" in names: optional("build_city_asset").evening(a.time)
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
        if c["station"] != station["id"] or a.who and c["id"] != "ppl." + a.who: continue
        mine = [o for o in bpy.data.objects if o.get("component") == c["id"] and o.get("pose")]
        if not mine: continue
        bpy.context.view_layer.update(); uv = []
        for o in mine:
            for q in o.bound_box:
                x, z, y = o.matrix_world @ Vector(q); d = Vector((x - eye[0], y - eye[1], -z - eye[2])).normalized(); uv.append((math.atan2(d.x, -d.z) / math.tau + .5, math.asin(d.y) / math.pi + .5))
        lo = [min(u[i] for u in uv) - .008 for i in (0, 1)]; hi = [max(u[i] for u in uv) + .008 for i in (0, 1)]
        if hi[0] - lo[0] > .5: print("[poses] crosses the seam of the panorama:", c["id"]); continue
        if a.pose == "idle":  # a piece to lay over the finished picture: a polished floor mirrors the person, so take the floor in front of the feet too
            lo = [lo[0] - .02, lo[1] - (.2 if station["place"] == "inside" else 0)]; hi = [hi[0] + .02, hi[1]]
        px = [max(0, math.floor(lo[0] * w)), max(0, math.floor(lo[1] * h)), min(w, math.ceil(hi[0] * w)), min(h, math.ceil(hi[1] * h))]
        r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = (px[0] + .01) / w, (px[1] + .01) / h, (px[2] + .01) / w, (px[3] + .01) / h
        for k in [a.pose] if a.pose else sorted({o["pose"] for o in mine} - {"idle"}):
            pose(k, c["id"]); core.render(out / f"{station['id']}-{c['id'][4:]}~{k}.png", w, h, a.spp, a.noise, guiding=station["place"] == "inside" and not a.no_guiding, raw=a.raw)
        pose("idle", c["id"]); r.use_border = r.use_crop_to_border = False
        if a.pose == "idle": (out / f"{station['id']}-{c['id'][4:]}~idle.json").write_text(json.dumps(px)); continue
        d = json.loads(f.read_text()) if f.exists() else {}
        d.setdefault(station["id"], {})[c["id"]] = {"box": [px[0] / w, px[1] / h, px[2] / w, px[3] / h], "poses": sorted({o["pose"] for o in mine} - {"idle"})}; f.write_text(json.dumps(d))


def meter(key=0.17):
    """Expose like a camera: a tiny render, then stops so that the middle of the picture lands on `key`."""
    import numpy as np
    s = bpy.context.scene; f = core.WORK / "meter.exr"; r = s.render; keep = s.view_settings.exposure; s.view_settings.exposure = 0
    s.cycles.use_guiding = False; s.cycles.samples = 24; s.cycles.use_denoising = True; r.resolution_x, r.resolution_y = 256, 256 * r.resolution_y // max(1, r.resolution_x); r.image_settings.media_type = "IMAGE"; r.image_settings.file_format = "OPEN_EXR"; r.filepath = str(f)
    with core.cpu_lock("meter"): bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(f), check_existing=False); a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], -1)[..., :3]; bpy.data.images.remove(im); f.unlink(); s.view_settings.exposure = keep
    a = a[im_rows(a.shape[0])]; L = a @ np.array([.2126, .7152, .0722], np.float32); mid = math.exp(np.log(L + 1e-5).mean()); hi = np.percentile(L, 97)
    ev = min(math.log2(key / mid), math.log2(3.2 / max(hi, 1e-6))); print(f"[meter] mid {mid:.4f} high {hi:.3f} -> {ev:+.2f} stops"); return ev


def im_rows(h): return slice(h // 6, h - h // 6)  # ignore the poles, which a panorama over-counts


def fill(sky):
    """Portrait lights for people in the gold rooms. Light linking keeps them off the room, so gold and floor do not change."""
    for c in CAST:
        if c["id"] not in FILL: continue
        mine = [o for o in bpy.data.objects if o.get("component") == c["id"] and o.type in ("MESH", "CURVES")]
        if not mine or bpy.data.objects.get("portrait_" + c["id"]): continue
        watts, kelvin = map(float, a.fill.split(",")) if a.fill else FILL[c["id"]]; eye = next(s for s in S if s["id"] == c["station"])["position"]
        l = bpy.data.lights.new("portrait_" + c["id"], "AREA"); l.shape = "DISK"; l.size = 5; l.energy = watts; l.color = sky.blackbody(kelvin); o = bpy.data.objects.new(l.name, l); bpy.context.scene.collection.objects.link(o)
        at = core.V(*c["at"]) + Vector((0, 0, 3)); to = core.V(*eye) - at; to.z = 0; to.normalize(); o.location = at + to * 6 + Vector((-to.y, to.x, 0)) * 1.5 + Vector((0, 0, 3.5)); o.rotation_euler = (at - o.location).to_track_quat("-Z", "Y").to_euler()
        only = bpy.data.collections.new(l.name); [only.objects.link(q) for q in mine]; o.light_linking.receiver_collection = only; o.visible_camera = o.visible_glossy = False


def shoot(sky, name, place, w, h, exposure=0):
    if sky and place == "inside": fill(sky)
    if sky and place == "inside" and TAG: sky.outdoors({"dusk": .12, "night": .05}[a.time])
    for o in [o for o in bpy.data.objects if o.name.startswith("censer")]: bpy.data.objects.remove(o)
    if sky and name in CENSER:
        l = bpy.data.lights.new("censer", "POINT"); l.energy, at = CENSER[name]; l.shadow_soft_size = .12; l.color = sky.blackbody(sky.LAMP if prefix == "tab." else sky.LAMP_TEMPLE); o = bpy.data.objects.new("censer", l); o.location = bpy.context.scene.camera.location + Vector(at); bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera.data.clip_end = 80000  # the far mountains
    v = bpy.context.scene.view_settings; bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = w, h
    if sky: sky.grade(place, a.time)  # white balance; the exposure is set next
    if name in WHITE: v.white_balance_temperature, v.white_balance_tint = WHITE[name]
    v.exposure = (meter() - (EVENING.get(name, {}).get(a.time, .45) if TAG else 0) if place == "inside" else sky.exposure_for(place, a.time) if sky else 0) + exposure  # after sunset a room is a little darker than the meter wants
    if a.only_poses: return
    cuts, r = __import__("develop").strips(w) if a.raw else [(0, w)], bpy.context.scene.render
    if a.seam:  # the join behind the viewer, seen by the camera turned right round, so that it lies in the middle of a strip
        c = bpy.context.scene.camera; c.rotation_mode = "XYZ"; c.rotation_euler.z += math.pi; e = __import__("develop").SEAM; r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (w // 2 - e + .01) / w, (w // 2 + e + .01) / w, 0, 1
        core.render(out / f"{name}{TAG}.seam.png", w, h, a.spp, a.noise, guiding=place == "inside" and not a.no_guiding, raw=True); r.use_border = r.use_crop_to_border = False; return
    if a.box:
        n, q = a.box.split(":"); x0, y0, x1, y1 = map(int, q.split(",")); f = out / f"{name}{TAG}-{n}~box.png"; r.use_border = r.use_crop_to_border = True; f.with_suffix(".json").write_text(json.dumps([x0, h - y1, x1, h - y0]))
        if x0 < 0: c = bpy.context.scene.camera; c.rotation_mode = "XYZ"; c.rotation_euler.z += math.pi; x0 += w // 2; x1 += w // 2  # it crosses the join behind the viewer: turn the camera right round
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + .01) / w, (x1 + .01) / w, (h - y1 + .01) / h, (h - y0 + .01) / h
        core.render(f, w, h, a.spp, a.noise, guiding=place == "inside" and not a.no_guiding, raw=True); r.use_border = r.use_crop_to_border = False; return
    for i, (x0, x1) in enumerate(cuts):
        if a.strip not in (None, i): continue
        if len(cuts) > 1: r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + .01) / w, (x1 + .01) / w, 0, 1
        core.render(out / (f"{name}{TAG}.{i}.png" if len(cuts) > 1 else f"{name}{TAG}.png"), w, h, a.spp, a.noise, guiding=place == "inside" and not a.no_guiding, raw=a.raw)
    r.use_border = r.use_crop_to_border = False


if a.what.startswith("still:"):
    _, p, t, lens, *name = a.what.split(":"); sky = assemble(a.removed or 0)
    p, t = ([float(q) for q in v.split(",")] for v in (p, t)); core.camera(p, t, float(lens))
    inside = p[2] < (0 if prefix == "tab." else 14) and abs(p[0]) < 10 and p[1] < 33
    shoot(sky, name[0] if name else "still", "inside" if inside else "outside", a.w, a.h or a.w * 10 // 16, a.exposure)
else:
    todo = [s for s in S if a.what == "all" or s["id"] in a.what.split(",")]
    for removed in sorted({s.get("removed", 0) for s in todo}):
        sky = scene(removed, [s["id"] for s in todo if s.get("removed", 0) == removed])
        for s in todo:
            if s.get("removed", 0) != removed: continue
            core.camera(s["position"], pano=True); shoot(sky, s["id"], s["place"], a.w, a.w // 2, s.get("exposure", 0) + a.exposure)
            if not a.no_poses and not TAG: poses(s, a.w, a.w // 2)
