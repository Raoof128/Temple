"""Sky, sun and lamps for the photoreal build.

  import sky
  sky.apply("day" | "dusk" | "night")        world, matching sun or moon lamp, air for distant terrain, exposure for outside
  sky.lamps("tabernacle" | "temple")         warm lamps at every lampstand flame, plus the altar fire
  sky.grade("inside", "day")                 exposure_for() plus the white balance a camera would use

Call apply() AFTER the settings are loaded, so their aerial perspective picks up the same sky.

Light levels are the photographed ones: the sky images are unclipped photographs, and the sun taken out of the image is put
back as a lamp of the same irradiance with the sun's true width (0.53 degrees). Sun directions follow src/app/world.js, so
shadows fall as in the browser version; the sky image is bent smoothly in height so its sun sits exactly on the lamp.

Three honest cheats, needed because a camera cannot show them together otherwise:
  * the oil lamps are about 600 times brighter relative to the sun than real ones, so the inside needs about +4.5 stops, not +14;
  * moonlight is 1/50 of daylight here, not 1/400000. Use the exposures below and both read as they should;
  * the oil lamps burn at 2700 K, in the Temple at 4200 K, whiter than a real flame, so that gold still reads as gold after several bounces.

Run `python sky.py` to rebuild the cached images and the web copies in public/assets.
"""
import json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Vector
import core, terrain_lib as tl

CACHE = core.WORK / "sky"; CACHE.mkdir(exist_ok=True)
SUN_ANGLE = math.radians(0.53)
# src: sky image; dir: towards the light, MODEL axes, as TIMES in src/app/world.js; col: light colour, None = as photographed
# Dusk is the exception: the sun stands five degrees high here and fourteen in the page, whose streets need the longer light.
TIMES = {
    "day": dict(src="kloofendal_48d_partly_cloudy_puresky", dir=(-62, 96, 74), bend=(), sky=1.25, col=(1.0, .945, .865), normal=4.9, aureole=4.0, cap=14, haze=(.95, .90, .80), gain=1.0, exposure=-0.45),
    "dusk": dict(src="qwantani_sunset_puresky", dir=(-48, 9.5, -96), bend=((40, 34),), physical=dict(altitude=600, air_density=1.35, aerosol_density=4.5, ozone_density=2.2), sky=.46, glow=((1.0, .36, .085), 9.0, 75, 11), tint=(1.10, .98, .90), col=(1.0, .47, .17), normal=2.3, gain=1.0, seen=(.36, 1.45), exposure=0.85),
    "night": dict(src="qwantani_moon_noon_puresky", stars="kloppenheim_02_puresky", dir=(58, 92, 40), bend=(), col=(.80, .88, 1.0), normal=None, fall=.8, cap=8, gain=0.02, dim=.55, exposure=2.1),
}
INSIDE = 4.4  # stops over the day setting for a gilded room lit by its lamps
LAMP = 2700  # kelvin. A small oil flame is nearer 1900 to 2100, but that light holds almost no blue and gold walls then turn to copper (third cheat, above)
LAMP_TEMPLE = 4200  # the Temple's rooms are gold all round, floor included, so light reddens far more on its way. At 2700 the camera had to be set so low that daylight at the doors turned teal
BALANCE = (3000, -40)  # camera white balance and tint for lamp light. Measured: linen hue 40, gold wall hue 35 (pure gold 38, copper 17). Tint 0 gives copper, -60 turns linen olive
VISIBLE = {"tabernacle": 60000 / 0.445, "temple": 24000 / 0.445}  # distance over which air hides 63% of a hill, in cubits


def exposure_for(place="outside", time="day"):
    """'outside' suits the chosen time. 'inside' suits lamp light and does not depend on the time."""
    return INSIDE if place == "inside" else TIMES[time]["exposure"]


def sun_dir(time):
    """Unit vector towards the sun or moon in Blender space."""
    return core.V(*TIMES[time]["dir"]).normalized()


def _bake(time, w=4096):
    """Equirectangular sky in radiance, centre looking west, light on its lamp direction, bright core removed."""
    T = TIMES[time]; h = w // 2; x, y, z = T["dir"]; el_out = math.degrees(math.atan2(y, math.hypot(x, z))); az_out = math.degrees(math.atan2(x, -z)) % 360
    def load(name):
        a = tl.read_image(core.TEX / name / f"{name}.hdr", linear=True)[..., :3].astype(np.float32); H, W = a.shape[:2]
        L = a @ np.array([.2126, .7152, .0722], np.float32); r, c = np.unravel_index(L[: H // 2].argmax(), L[: H // 2].shape); return a, 90 - (r + .5) / H * 180, (c + .5) / W * 360
    def place(a, el_in, az_in):  # turn to azimuth, then bend heights so the horizon and zenith stay put
        H, W = a.shape[:2]; el = 90 - (np.arange(h) + .5) / h * 180; xp, fp = np.array(sorted([(0, 0), (90, 90), (el_out, el_in), *T["bend"]]), float).T
        q = np.linspace(0, 90, 1801); f = tl.blur(np.interp(q, xp, fp)[None].repeat(3, 0), 40)[1]; f = np.interp(q, [0, 6, 84, 90], [0, 0, 0, 0]) + f; f += np.interp(q, [0, el_out, 90], [-f[0], el_in - np.interp(el_out, q, f), 90 - f[-1]])
        src = np.sign(el) * np.interp(np.abs(el), q, f); rr = (90 - src) / 180 * H - .5; cc = ((np.arange(w) + .5) / w * 360 + 180 - 180 + az_in - (az_out + 180) % 360) % 360 / 360 * W - .5
        b = np.concatenate([a, a[:, :2]], 1); return tl.bilinear(b, np.repeat(rr[:, None], w, 1), np.repeat((cc % W)[None], h, 0)).astype(np.float32)
    a, el_in, az_in = load(T["src"]); a = place(a, el_in, az_in)
    if T.get("physical"):  # clear air from Blender's scattering model, with the real thin cloud of the photograph laid over it
        wide = lambda v, r: tl.blur(np.concatenate([v[:, -3 * r:], v, v[:, :3 * r]], 1), r)[:, 3 * r:-3 * r]
        el = np.radians(90 - (np.arange(h) + .5) / h * 180)[:, None]; az = np.radians((np.arange(w) + .5) / w * 360 - 180)[None]; ang = np.degrees(np.arccos(np.clip(np.sin(el) * math.sin(math.radians(el_out)) + np.cos(el) * math.cos(math.radians(el_out)) * np.cos(az - math.radians(az_out)), -1, 1)))[: h // 2]
        L = a.mean(-1)[: h // 2]; ring = np.interp(ang, np.arange(181), np.array([np.median(L[(ang >= k) & (ang < k + 2)]) if ((ang >= k) & (ang < k + 2)).any() else 1 for k in range(181)])); L = L / ring  # what the clouds do, apart from the glow round the sun
        veil = np.ones((h, w), np.float32); veil[: h // 2] = 1 + (np.clip(L / np.maximum(wide(np.minimum(L, 3).astype(np.float32), w // 40), 1e-6), .75, 2.4) - 1) * tl.smooth(4, 16, ang) * tl.smooth(1, 9, np.degrees(el[: h // 2])); base = _clear_sky(T, w)
        if "glow" in T:  # the band of afterglow round the sunset, and a warmer white balance, as the eye has at this hour
            c, much, wide_, tall = T["glow"]; e_ = np.degrees(el); daz = np.degrees(np.abs(np.angle(np.exp(1j * (az - math.radians(az_out)))))); band = np.exp(-(daz / wide_) ** 2) * np.exp(-np.maximum(e_, 0) / tall) * (e_ > -8); base = (base + (np.array(c, np.float32) * much * T["sky"] / math.pi) * band[..., None]) * np.array(T["tint"], np.float32); up_ = (base @ np.array([.2126, .7152, .0722], np.float32) * np.cos(el) * np.sin(el))[: h // 2].sum() * (math.pi / h) * (2 * math.pi / w); base = (base * (T["sky"] / up_)).astype(np.float32)
        a = base * veil[..., None]
    el = np.radians(90 - (np.arange(h) + .5) / h * 180)[:, None]; az = np.radians((np.arange(w) + .5) / w * 360 - 180)[None]
    se, sa = math.radians(el_out), math.radians(az_out); ang = np.degrees(np.arccos(np.clip(np.sin(el) * math.sin(se) + np.cos(el) * math.cos(se) * np.cos(az - sa), -1, 1)))
    om = np.cos(el) * (math.pi / h) * (2 * math.pi / w)
    if "sky" in T and not T.get("physical"): d_ = ang < 6; e_ = (a @ np.array([.2126, .7152, .0722], np.float32) * om * np.sin(el) * ~d_)[: h // 2].sum(); print("photographed sky on level ground %.3f, set to %.2f" % (e_, T["sky"])); a = a * (T["sky"] / e_)
    if "haze" in T: q = tl.smooth(13, 0, np.degrees(el))[..., None] * .62; a = a * (1 - q) + np.array(T["haze"], np.float32) * (.75 + .25 * a / .6) * q  # dry-season dust low down
    # the light itself: swap lens glare for a plain aureole that joins the photographed sky, and measure what was taken out
    R = .5 if T.get("physical") else T.get("aureole", 9.0); near = ang < R; rim = np.median(a[(ang > R) & (ang < R + 1)], 0); g = np.minimum((R / np.maximum(ang[near], .3)) ** T.get("fall", 1.15), T.get("cap", 26))[:, None]
    k = tl.smooth(R, R * .55, ang[near])[:, None]; before = (a * om[..., None])[near].sum(0); a[near] = a[near] * (1 - k) + rim * g * k; light = before - (a * om[..., None])[near].sum(0)
    if time == "night":
        a *= T["dim"]
        # the photographed horizon carries town light: replace it by the clean sky above it, then add stars from a darker site
        row = lambda d: int((90 - d) / 180 * h); clean = np.median(a[row(26):row(18)], 0); clean = np.median(clean, 0) * np.array([.9, 1, 1.12]); t = tl.smooth(24, 4, np.degrees(el))
        a = a * (1 - t[..., None]) + (clean * np.array([1.05, 1.08, 1.1])) * t[..., None]
        s, e2, a2 = load(T["stars"]); s = s[:, ::-1]; H, W = s.shape[:2]; lum = s.mean(-1); pts = np.maximum(s - tl.blur(s, 3), 0); m = (pts.mean(-1) > 0.05 * tl.blur(lum, 6)); pts *= m[..., None]
        ee = 90 - (np.arange(H) + .5) / H * 180; pts *= tl.smooth(3, 16, ee)[:, None, None]; far = (np.abs(((np.arange(W) + .5) / W * 360 - (360 - a2) + 180) % 360 - 180)); pts *= (1 - (tl.smooth(30, 18, far)[None] * tl.smooth(34, 24, np.abs(ee - e2))[:, None]))[..., None]
        pts = np.where(pts.mean(-1, keepdims=True) > .12, np.minimum(pts, 4.0) * 5.0, pts * 1.5); pts = np.roll(pts, W // 3, 1); a += (pts if W == w else pts[::W // w, ::W // w]) * tl.smooth(0, 8, np.degrees(el))[..., None]
    disc = ang < math.degrees(SUN_ANGLE) / 2; tint = np.array(T["col"] or (light / light.max())); a[disc] = tint * (300 if time != "night" else 40)
    # below the horizon: what a pale dry ground would send back up, so nothing is lit by a mirrored sky
    n = light if T["normal"] is None else np.array(T["col"]) * T["normal"]; up = (a * om[..., None] * np.sin(el)[..., None])[: h // 2].sum((0, 1)) + n * math.sin(se)
    ground = np.array([.40, .31, .22]) * up / math.pi; hz = a[h // 2 - 6:h // 2 - 1].mean(0); b = tl.smooth(0, -7, np.degrees(el[h // 2:]))[..., None]; a[h // 2:] = hz[None] * (1 - b) + ground * b
    a *= T["gain"]; n = n * T["gain"]
    if T["col"] is not None and T["normal"] is None: n = np.array(T["col"]) * (n.max())
    path = CACHE / f"{time}.hdr"; tl.write_image(a, path, "HDR", float_=True)
    meta = {"dir": list(T["dir"]), "irradiance": [float(v) for v in n], "elevation": el_out, "sky_horizontal": [float(v) for v in (a * om[..., None] * np.sin(el)[..., None])[: h // 2].sum((0, 1))], "horizon": [float(v) for v in np.median(a[h // 2 - 40:h // 2 - 10], (0, 1))], "source": T["src"]}
    (CACHE / f"{time}.json").write_text(json.dumps(meta, indent=1)); return a, meta


def _clear_sky(T, w):
    """Equirectangular view of Blender's physical sky for this sun, centre looking west, scaled to T['sky'] on level ground."""
    s = bpy.data.scenes.new("sky_bake"); s.render.engine = "CYCLES"; s.cycles.samples = 1; s.cycles.use_denoising = False; s.cycles.use_adaptive_sampling = False; W = 2048
    s.render.resolution_x, s.render.resolution_y = W, W // 2; s.render.filter_size = .01; s.view_settings.view_transform = "Raw"; wd = bpy.data.worlds.new("sky_bake"); s.world = wd; wd.use_nodes = True; t = wd.node_tree
    k = t.nodes.new("ShaderNodeTexSky"); k.sky_type = "MULTIPLE_SCATTERING"; k.sun_disc = False
    for a, v in T["physical"].items(): setattr(k, a, v)
    d = core.V(*T["dir"]).normalized(); k.sun_elevation = math.asin(d.z); k.sun_rotation = math.atan2(d.x, d.y); t.links.new(k.outputs[0], t.nodes["Background"].inputs[0])
    c = bpy.data.cameras.new("sky_bake"); c.type = "PANO"; c.panorama_type = "EQUIRECTANGULAR"; o = bpy.data.objects.new("sky_bake", c); o.rotation_euler = (math.pi / 2, 0, 0); s.collection.objects.link(o); s.camera = o
    s.render.image_settings.file_format = "OPEN_EXR"; s.render.filepath = str(CACHE / "clear.exr")
    with core.cpu_lock("sky"): bpy.ops.render.render(write_still=True, scene=s.name)
    a = tl.read_image(CACHE / "clear.exr", linear=True)[..., :3]; (CACHE / "clear.exr").unlink(); bpy.data.scenes.remove(s); h = W // 2
    L = a[: h // 2] @ np.array([.2126, .7152, .0722]); el = np.radians(90 - (np.arange(h // 2) + .5) / h * 180)[:, None]; E = (L * np.cos(el) * np.sin(el)).sum() * (math.pi / h) * (2 * math.pi / W)
    i = np.unravel_index(L.argmax(), L.shape); print("clear sky: brightest at height %.1f, azimuth from west %.1f" % (math.degrees(el[i[0], 0]), i[1] / W * 360 - 180))
    a = a * (T["sky"] / E); a[h // 2:] = a[h // 2 - 2]; r = (np.arange(w // 2) + .5) * h / (w // 2) - .5; c = ((np.arange(w) + .5) * W / w - .5) % W; return tl.bilinear(np.concatenate([a, a[:, :2]], 1), np.repeat(r[:, None], w, 1), np.repeat(c[None], w // 2, 0)).astype(np.float32)


def baked(time):
    if not (CACHE / f"{time}.json").exists(): _bake(time)
    return CACHE / f"{time}.hdr", json.loads((CACHE / f"{time}.json").read_text())


def _env(time):
    p, meta = baked(time); im = bpy.data.images.get(f"sky_{time}") or bpy.data.images.load(str(p)); im.name = f"sky_{time}"; im.colorspace_settings.name = "Linear Rec.709"; return im, meta


def air_group():
    """Aerial perspective: distant surfaces fade to the sky seen just above them, by true distance. Used by the terrain."""
    g = bpy.data.node_groups.get("temple_air")
    if g: return g
    g = bpy.data.node_groups.new("temple_air", "ShaderNodeTree"); g.interface.new_socket("Shader", in_out="INPUT", socket_type="NodeSocketShader"); g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    n = tl.Nodes(g); i, o = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput"); cam = n("CameraData", out="View Distance"); lp = n("LightPath", out="Is Camera Ray")
    geo = n("NewGeometry", out="Incoming"); v = n.vmath("SCALE", geo); v.node.inputs["Scale"].default_value = -1; s = n("SeparateXYZ", v, out=None); flat = n("CombineXYZ", s.outputs[0], s.outputs[1], n.math("MAXIMUM", n.math("ABSOLUTE", s.outputs[2]), 0.035)); r = n("VectorRotate", rotation_type="Z_AXIS", inputs={"Vector": flat, "Angle": -math.pi / 2})
    e = n("TexEnvironment", r, out=None); e.name = "air_sky"; vis = n("Value", out=None); vis.name = "air_length"; vis.outputs[0].default_value = 1e9
    t = n.math("SUBTRACT", 1.0, n.math("EXPONENT", n.math("MULTIPLY", n.math("DIVIDE", cam, vis.outputs[0]), -1.0))); t = n.math("MULTIPLY", t, lp)
    m = n("MixShader", t, i.outputs[0], n("Emission", e.outputs[0], 1.0)); g.links.new(m, o.inputs[0]); return g


def apply(time="day", structure=None, clip=True):
    """Set the world, the sun or moon lamp and the outside exposure. Returns the lamp object."""
    s = bpy.context.scene; im, meta = _env(time)
    w = bpy.data.worlds.new(f"sky_{time}"); w.use_nodes = True; s.world = w; t = w.node_tree; bg = t.nodes["Background"]
    n = tl.Nodes(t); v = n("VectorRotate", rotation_type="Z_AXIS", inputs={"Vector": n("TexCoord", out="Generated"), "Angle": -math.pi / 2}); c_ = n("TexEnvironment", v, image=im); seen, rich = TIMES[time].get("seen", (1, 1))
    if seen != 1:  # what a photographer does at sunset with a grey filter over the sky: the camera sees it darker, the ground gets all of its light
        lp = n("LightPath", out="Is Camera Ray"); h_ = n("HueSaturation", inputs={"Color": c_}, out=None); t.links.new(n.math("ADD", 1.0, n.math("MULTIPLY", lp, rich - 1)), h_.inputs["Saturation"]); t.links.new(n.math("ADD", 1.0, n.math("MULTIPLY", lp, seen - 1)), h_.inputs["Value"]); c_ = h_.outputs[0]
    t.links.new(c_, bg.inputs[0]); w.cycles.sampling_method = "AUTOMATIC"
    for o in [o for o in bpy.data.objects if o.get("temple_sun")]: bpy.data.objects.remove(o)
    l = bpy.data.lights.new("sun", "SUN"); c = meta["irradiance"]; l.energy = max(c); l.color = [v / max(c) for v in c]; l.angle = SUN_ANGLE
    o = bpy.data.objects.new("sun", l); o["temple_sun"] = True; o.rotation_euler = sun_dir(time).to_track_quat("Z", "Y").to_euler(); s.collection.objects.link(o)
    names = {c.name.split(".")[0] for c in bpy.data.collections}; structure = structure or ("temple" if {"temple", "env_moriah", "masonry"} & names else "tabernacle")
    for g in bpy.data.node_groups:
        if g.name.split(".")[0] == "temple_air": g.nodes["air_sky"].image = im; g.nodes["air_length"].outputs[0].default_value = VISIBLE[structure]; next(q for q in g.nodes if q.type == "EMISSION").inputs["Strength"].default_value = seen
    if clip:  # the measured mountains are up to 20 km away
        for c in bpy.data.cameras: c.clip_end = max(c.clip_end, 80000)
    s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast" if time != "night" else "AgX - Base Contrast"; s.view_settings.exposure = exposure_for("outside", time); return o


def grade(place="outside", time="day"):
    """Exposure plus the camera's white balance: inside, a photographer sets it part of the way towards lamp light."""
    v = bpy.context.scene.view_settings; v.exposure = exposure_for(place, time); v.use_white_balance = place == "inside"
    if v.use_white_balance: v.white_balance_temperature, v.white_balance_tint = BALANCE; v.look = "AgX - Medium High Contrast"  # the softer look of the night sky turns lamplit gold into pink copper


def detach():
    """Drop the sky image from the air group before saving an asset, so the file stays small."""
    for g in bpy.data.node_groups:
        if g.name.split(".")[0] == "temple_air": g.nodes["air_sky"].image = None; g.nodes["air_length"].outputs[0].default_value = 1e9


def blackbody(k):
    """Linear Rec.709 colour of a glowing body, brightest channel 1 (Planck, CIE fit by Wyman and others)."""
    l = np.arange(380, 781, 5.0); p = l ** -5 / (np.exp(1.4388e7 / (l * k)) - 1); g = lambda m, a, b: np.exp(-.5 * ((l - m) / np.where(l < m, a, b)) ** 2)
    X = 1.056 * g(599.8, 37.9, 31) + .362 * g(442, 16, 26.7) - .065 * g(501.1, 20.4, 26.2); Y = .821 * g(568.8, 46.9, 40.5) + .286 * g(530.9, 16.3, 31.1); Z = 1.217 * g(437, 11.8, 36) + .681 * g(459, 26, 13.8)
    c = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]]) @ np.array([(p * q).sum() for q in (X, Y, Z)]); return np.clip(c / c.max(), 0, 1)


def flames(structure, component):
    """World positions (Blender space) of every flame of a component: top centre and height, from the measured model."""
    meta = json.loads((core.WORK / f"{structure}.json").read_text()); raw = (core.WORK / f"{structure}.bin").read_bytes(); out = []
    for r in meta["records"]:
        if r["component"] != component or r["part"] != "flame": continue
        g = meta["geometries"][r["geometry"]]["position"]; p = np.frombuffer(raw, np.float32, g[1], g[0]).reshape(-1, 3)
        for m in np.frombuffer(raw, np.float32, r["matrices"][1], r["matrices"][0]).reshape(-1, 4, 4):
            q = p @ m[:3, :3] + m[3, :3]; lo, hi = q.min(0), q.max(0); c = (lo + hi) / 2; out.append((core.V(c[0], hi[1], c[2]), float(hi[1] - lo[1])))
    return out


def lamps(structure, lamp_watts=None, fire_watts=None):
    """Oil lamps (LAMP kelvin) at each lampstand flame and the altar fire (2000 K). Returns the light objects."""
    s = bpy.context.scene; tab = structure == "tabernacle"; warm = blackbody(LAMP if tab else LAMP_TEMPLE); made = []
    def point(name, p, w, r, col):
        l = bpy.data.lights.new(name, "POINT"); l.energy = w; l.shadow_soft_size = r; l.color = col; o = bpy.data.objects.new(name, l); o.location = p; s.collection.objects.link(o); made.append(o)
    for p, h in flames(structure, "tab.lampstand" if tab else "tmp.lampstands"): point("oil_lamp", p - Vector((0, 0, h * .4)), lamp_watts or (3.2 if tab else 2.6), max(.035, h * .22), warm)
    f = flames(structure, "tab.altar" if tab else "tmp.altar"); P = np.array([p for p, _ in f]); c = P.mean(0); r = (np.abs(P - c).max(0))[:2]; n = 5
    for i in range(n): a = i * 2.4; q = .55 * i / n; point("altar_fire", (c[0] + math.cos(a) * r[0] * q, c[1] + math.sin(a) * r[1] * q, P[:, 2].min() - .1 + .12 * i), (fire_watts or (60 if tab else 420)) / n, .28 if tab else 1.1, blackbody(2000))
    for o in bpy.data.objects:  # the modelled flame must not shade the light inside it
        if o.get("part") == "flame" or o.name.split(".")[-1] == "flame": o.visible_shadow = False
    return made


def _dim(tree, socket, k):
    """Multiply what goes into a socket by k."""
    if not socket.is_linked: socket.default_value *= k; return
    a = socket.links[0].from_socket; n = tree.nodes.new("ShaderNodeMath"); n.operation = "MULTIPLY"; n.inputs[1].default_value = k; tree.links.new(a, n.inputs[0]); tree.links.new(n.outputs[0], socket)


def hearths(time, watts=22):
    """After sunset the hearths of the camp burn. That people cooked there is an inference; the ash stands in the goods of build_camp.py."""
    s = bpy.context.scene; ash = [o for o in bpy.data.objects if o.name.startswith("goods.") and ".ash" in o.name and not o.hide_render]  # only those of the camp: the altar has ash too
    for o in [o for o in bpy.data.objects if o.name.startswith("hearth_")]: bpy.data.objects.remove(o)
    if time == "day" or not ash: return
    import materials
    ash = ash + _open_fires(s)
    rg = np.random.default_rng(5); V, Q = [], []; b = 0
    for i in range(11):  # tongues of flame
        a = i * 2.4; r = .20 * math.sqrt(i / 11); h = rg.uniform(.35, .85) * (1.1 - r * 2.4); w = rg.uniform(.035, .065); z = np.linspace(0, 1, 9); t = np.linspace(0, 2 * np.pi, 10, endpoint=False); wide = w * np.sin(np.pi * np.clip(z * .8 + .2, 0, 1)) ** .8 + .002; lean = .13 * np.sin(z * 4 + i * 1.7)
        V.append(np.stack([(math.cos(a) * r * (1 - z * .5) + lean * z)[:, None] + wide[:, None] * np.cos(t), (math.sin(a) * r * (1 - z * .5))[:, None] + wide[:, None] * np.sin(t), np.repeat(z[:, None] * h, 10, 1)], -1).reshape(-1, 3)); k = np.arange(80); j = (k % 10 + 1) % 10 + k // 10 * 10; Q.append(np.stack([k, j, j + 10, k + 10], 1) + b); b += 90
    me = bpy.data.meshes.new("hearth_flame"); me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(Q).tolist()); me.shade_smooth()
    t = np.tile(np.repeat(np.linspace(0, 1, 9), 10), 11); at = me.color_attributes.new("flame", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.stack([t, .35 - .3 * t, 0 * t, 0 * t + 1], 1).astype(np.float32).ravel())  # the flame material reads height and heat here
    m = bpy.data.materials.get("hearth_flame") or materials.get("flame").copy(); m.name = "hearth_flame"; me.materials.append(m); s.cycles.transparent_max_bounces = max(32, s.cycles.transparent_max_bounces)  # eleven tongues are 22 clear surfaces; with 8 they turn black
    for n in m.node_tree.nodes:
        if n.type == "EMISSION" and "dim" not in n: n["dim"] = 1; _dim(m.node_tree, n.inputs["Strength"], .10 if time == "night" else .16)
    l = bpy.data.lights.new("hearth_light", "POINT"); l.energy = watts * (1 if time == "night" else .8); l.shadow_soft_size = .22; l.color = blackbody(1950); bpy.context.view_layer.update()
    for i, a in enumerate(ash):
        c = sum((a.matrix_world @ Vector(q) for q in a.bound_box), Vector()) / 8
        f = bpy.data.objects.new(f"hearth_flame.{i}", me); f.location = (c.x, c.y, c.z + .02); f.rotation_euler.z = rg.uniform(0, 6.28); f.scale = [rg.uniform(.8, 1.15)] * 3; f.visible_shadow = False; s.collection.objects.link(f); p = bpy.data.objects.new(f"hearth_light.{i}", l); p.location = (c.x, c.y, c.z + .55); s.collection.objects.link(p)
    print(f"[sky] {len(ash)} hearths burn", flush=True)


def _open_fires(s, n=14, seed=8):
    """Fires in the open between the nearest tents, for the evening only, because the hearths of the camp stand behind the cloth. Returns their ash heaps."""
    rg = np.random.default_rng(seed); src = [next((o for o in bpy.data.objects if o.name.startswith(f"goods.0.{k}") and not o.name.startswith("hearth")), None) for k in ("ash", "stones", "wood")]; tents = np.array([(o.matrix_world @ Vector((0, 0, 0)))[:2] for o in bpy.data.objects if o.name.startswith("tent.") and ".cloth" in o.name]); at, out = [], []
    for x, y in rg.uniform((-80, -112), (80, 90), (4000, 2)):
        if len(at) == n: break
        if (abs(x) < 36 and -66 < y < 58) or (abs(x + 1) < 7 and y < 0) or np.linalg.norm(tents - (x, y), axis=1).min() < 10.5 or any(math.hypot(x - a, y - b) < 19 for a, b in at): continue
        at.append((x, y)); turn = rg.uniform(0, 6.28)
        for q in src:
            if q: o = bpy.data.objects.new("hearth_" + q.name, q.data); o.location = (x, y, 0); o.rotation_euler.z = turn; o.scale = q.scale; s.collection.objects.link(o); out += [o] if q is src[0] else []
    bpy.context.view_layer.update(); return out


def outdoors(k):
    """Dim everything the sky and the sun send, for pictures from inside: at night the camera is set for lamps, and the moonlit court would look like day."""
    s = bpy.context.scene; s.world.node_tree.nodes["Background"].inputs[1].default_value = k
    for o in bpy.data.objects:
        if o.get("temple_sun"): o.data.energy *= k


if __name__ == "__main__":
    core.reset(); f = tl.PUBLIC / "sky.json"; info = json.loads(f.read_text()) if f.exists() else {}
    for time in [t for t in sys.argv[1:] if t in TIMES] or TIMES:
        a, meta = _bake(time); ex = {"day": .62, "dusk": .62, "night": .62 / .02 * .45}[time]
        d = a * ex; d = d * (1 + d / 9) / (1 + d)  # soft shoulder, white at 3x
        out = np.clip(tl.srgb(d), 0, 1)
        for q in (94, 88, 80, 70, 60):
            tl.write_image(out, tl.PUBLIC / f"sky_{time}.webp", "WEBP", q); size = (tl.PUBLIC / f"sky_{time}.webp").stat().st_size
            if size < 1.15e6: break
        small = a.reshape(64, 32, 128, 32, 3).mean((1, 3))
        tl.write_image(np.repeat(np.repeat(small, 2, 0), 2, 1), tl.PUBLIC / f"sky_{time}_light.hdr", "HDR", float_=True)
        info[time] = {**meta, "webp": "sRGB of d*(1+d/9)/(1+d), d = radiance * scale", "scale": ex}; print(time, size, meta)
    (tl.PUBLIC / "sky.json").write_text(json.dumps(info, indent=1))
