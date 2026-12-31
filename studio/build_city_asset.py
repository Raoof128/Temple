"""The city as a part for the rendered views: the same streets and houses as in the page, with people and animals standing where they would walk.

  python build_city_asset.py      work/assets/city.blend

Everything comes from build_city.py and from the light figures of build_crowd.py and build_beasts.py. The text gives no plan of the
city, so all of it is invented. The people are placed by dice along the ways of the page; none of them comes nearer than its street.
"""
import json, math, pathlib, re, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import bpy, core, sky, terrain_lib as tl
import build_city as C

OUT = C.OUT; CROWD = core.ROOT.parent / "public/assets/crowd"; CUBIT = .445
EYES = np.array([(-84, 50, 122), (-32, 58, 14)], float)  # the two views from above
PEOPLE = 330
GROUND = (1.80, 2.06, 2.16)  # takes the red out of the street picture, so that it meets the hill of env_moriah in the same colour


def colours(js, name):
    """The dyes of the page, read from src/app/crowd.js, so that both crowds wear the same."""
    s = js[js.index(f"const {name} = [") + len(f"const {name} = "):]; return json.loads(re.sub(r"(?<![\d])\.(\d)", r"0.\1", re.sub(r"\s+", "", s[:s.index("]]") + 2])))


# ---------------------------------------------------------------- materials
def surface(name, build, rough=.95):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; n = tl.Nodes(t); b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .25; build(n, b, t)
    out = t.nodes["Material Output"]; last = out.inputs[0].links[0].from_socket; air = n("Group", out=None, node_tree=sky.air_group()); n.put(air.inputs[0], last); t.links.new(air.outputs[0], out.inputs[0]); return m


def picture(n, uv, scale, name, colour=False, turn=0):
    im = bpy.data.images.get(f"{name}.webp") or bpy.data.images.load(str(OUT / f"{name}.webp")); im.colorspace_settings.name = "sRGB" if colour else "Non-Color"; q = n("Mapping", uv); q.node.inputs["Scale"].default_value = (1 / scale,) * 3; q.node.inputs["Rotation"].default_value = (0, 0, turn); return n("TexImage", q, image=im)


def times(n, a, b): return n.mix(1.0, a, b, "MULTIPLY")
def grey(n, v): return n("CombineXYZ", v, v, v)


def materials():
    """After the shaders in src/app/city.js: field stone under worn mud plaster, trodden earth, wood, cloth, clay and leaves."""
    def base(n): return n("UVMap", uv_map="uv"), n.attr("tint", "Color"), n.attr("coat")
    def wall(n, b, t):
        uv, tint, coat = base(n); st, pl = picture(n, uv, 5.2, "wall_diff", True), picture(n, uv, 6.7, "plaster_diff", True); h = n("SeparateColor", picture(n, uv, 5.2, "wall_nor"), out=2); big = n("SeparateColor", picture(n, uv, 31, "plaster_diff", True), out=1)
        x = n.math("ADD", n.math("SUBTRACT", n.math("MULTIPLY", coat, 1.5), n.math("ADD", .42, n.math("MULTIPLY", h, .42))), n.math("MULTIPLY", n.math("SUBTRACT", n.math("MULTIPLY", big, 3.0), 1.4), .5)); k = n.ramp(x, -.10, .10); edge = n.math("MULTIPLY", n.math("MULTIPLY", k, n.math("SUBTRACT", 1.0, k)), 4.0)
        up = n("MapRange", n("SeparateXYZ", n("NewGeometry", out="True Normal"), out=2), .6, .9, 0.0, 1.0); pos = n("NewGeometry", out="Position"); stain = n("MapRange", n.noise(pos, .22, 5, .62), .36, .64, .62, 1.10); wash = n("MapRange", n.noise(pos, 1.3, 6, .7), .3, .7, .80, 1.12); house = n("MapRange", n.noise(pos, .07, 1, .5), .35, .65, 0.0, 1.0)  # flat roofs of rolled mud: rain stains, mended patches, no two of one colour
        c = times(n, times(n, n.mix(k, st, pl), tint), grey(n, n.math("MULTIPLY", 2.38, n.math("SUBTRACT", 1.0, n.math("MULTIPLY", edge, .22))))); old = times(n, times(n, c, grey(n, n.math("MULTIPLY", stain, wash))), n.mix(house, (.98, .90, .78), (.84, .82, .78))); n.put(b.inputs["Base Color"], n.mix(up, c, old))
        bump = n("Bump"); bump.node.inputs["Distance"].default_value = .16; n.put(bump.node.inputs["Height"], n.math("ADD", n.math("MULTIPLY", h, n.math("SUBTRACT", 1.0, k)), n.math("MULTIPLY", k, 1.0))); n.put(b.inputs["Normal"], bump)
    def ground(n, b, t):
        uv, tint, _ = base(n); c = n.mix(.45, picture(n, uv, 6.1, "street_diff", True), picture(n, uv, 17.3, "street_diff", True, .64)); n.put(b.inputs["Base Color"], times(n, times(n, c, tint), GROUND)); pos = n("NewGeometry", out="Position"); cover = n.attr("coat"); n.put(b.inputs["Alpha"], n.ramp(n.math("ADD", cover, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, .16, 8, .72), .5), .9)), .16, .44)); bump = n("Bump"); bump.node.inputs["Distance"].default_value = .05; n.put(bump.node.inputs["Height"], n("RGBToBW", c)); n.put(b.inputs["Normal"], bump)
    def wood(n, b, t):
        uv, tint, _ = base(n); q = n("Mapping", uv); q.node.inputs["Scale"].default_value = (60, 1.5, 1); g = n.noise(q, 1.0, 3, .6); n.put(b.inputs["Base Color"], times(n, tint, grey(n, n("MapRange", g, .3, .7, .65, 1.2))))
        # doorways and windows are painted nearly black; after sunset light stands in about half of them
        dark = n.math("LESS_THAN", n("RGBToBW", tint), .02); q = n.vmath("SCALE", n("NewGeometry", out="Position")); q.node.inputs["Scale"].default_value = 1 / 7; cell = n("TexWhiteNoise", n.vmath("FLOOR", q), out=0); v = n("Value"); v.node.name = v.node.label = "city_glow"; v.node.outputs[0].default_value = 0
        n.put(b.inputs["Emission Color"], (1, .42, .11, 1)); n.put(b.inputs["Emission Strength"], n.math("MULTIPLY", n.math("MULTIPLY", dark, n.math("GREATER_THAN", cell, .45)), v))
    def cloth(n, b, t):
        uv, tint, _ = base(n); n.put(b.inputs["Base Color"], tint); d = n("BsdfTranslucent", tint); mix = n("MixShader", .3, b.outputs[0], d); t.links.new(mix, t.nodes["Material Output"].inputs[0])
    def clay(n, b, t):
        uv, tint, _ = base(n); n.put(b.inputs["Base Color"], times(n, tint, grey(n, n("MapRange", n.noise(uv, 1.4, 4, .6), .3, .7, .72, 1.12))))
    def leaf(n, b, t):
        uv, tint, _ = base(n); s = n("SeparateXYZ", uv).node; av = n.math("ABSOLUTE", s.outputs[1]); u = s.outputs[0]; n.put(b.inputs["Base Color"], times(n, tint, grey(n, n.math("ADD", .75, n.math("MULTIPLY", n.math("FRACT", n.math("MULTIPLY", u, 6.5)), .5))))); gap = n.math("MULTIPLY", n.math("GREATER_THAN", av, .16), n.math("GREATER_THAN", n.math("FRACT", n.math("ADD", n.math("MULTIPLY", u, 13.0), n.math("MULTIPLY", av, 1.7))), .66)); n.put(b.inputs["Alpha"], n.math("SUBTRACT", 1.0, gap))
    return [surface(f"city_{k}", f, r) for k, f, r in (("wall", wall, .95), ("wood", wood, .85), ("cloth", cloth, 1), ("clay", clay, .8), ("leaf", leaf, .7), ("ground", ground, .97))]


def mesh(name, v, f, uv, tint, coat, mat):
    """v in the page's axes, quads or triangles, everything stored per point."""
    me = bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set("co", np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).astype(np.float32).ravel()); k = f.shape[1]; me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, k, dtype=np.int32))
    if uv is not None: me.uv_layers.new(name="uv").data.foreach_set("uv", uv[f.ravel()].astype(np.float32).ravel())
    if tint is not None: me.attributes.new("tint", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[tint, np.ones(len(tint))].astype(np.float32).ravel()); me.attributes.new("coat", "FLOAT", "POINT").data.foreach_set("value", coat.astype(np.float32))
    if mat: me.materials.append(mat)
    me.update(); me.validate(); return me


def town():
    """Houses, stalls and streets, unshaded: here the light is real."""
    C.GRID = C.ground(); C.city(); V, Q, UV, K, M = (np.concatenate(a) for a in (C.S.V, C.S.Q, C.S.UV, C.S.C, C.S.M)); X, Z, k = C.GRID; H = C.H; k = k.copy(); at = (np.abs(X) < 66) & (Z == 104); k[at] = np.roll(k, -1, 1)[at]; sel = k > .02; g = np.stack([X, H, Z], -1).reshape(-1, 3); i = np.arange(X.size).reshape(X.shape)[:-1, :-1]; w = X.shape[1]
    cell = (sel[:-1, :-1] | sel[1:, :-1] | sel[:-1, 1:] | sel[1:, 1:]) & ~((np.abs(X[:-1, :-1]) < 66) & (Z[:-1, :-1] < 103.5));  # the street runs in under the gate to the paving at 104
    i = i[cell]; gq = np.stack([i, i + 1, i + w + 1, i + w], 1); gc = np.outer(np.exp(.12 * tl.fbm(g[:, 0] / 19, g[:, 2] / 19, 3, 61)), [.44, .385, .305]); out = []; mats = materials()
    for m, name in enumerate(C.NAMES[:5]): a, inv = np.unique(Q[M == m], return_inverse=True); out.append(bpy.data.objects.new(f"city_{name}", mesh(f"city_{name}", V[a], inv.reshape(-1, 4), UV[a], K[a, :3], K[a, 3], mats[m])))
    a, inv = np.unique(gq, return_inverse=True); me = mesh("city_ground", g[a], inv.reshape(-1, 4), g[a][:, [0, 2]], gc[a], k.ravel()[a], mats[5]); me.shade_smooth(); out.append(bpy.data.objects.new("city_ground", me)); return out


# ---------------------------------------------------------------- people and animals
def dyed(name, part):
    def f(n, b, t): q = n("Attribute", attribute_name=part, attribute_type="OBJECT", out="Color"); n.put(b.inputs["Base Color"], times(n, q, grey(n, .8)))
    return surface(f"crowd_{name}", f, .96)


def skin(atlas):
    def f(n, b, t):
        im = bpy.data.images.get(f"{atlas}.jpg") or bpy.data.images.load(str(CROWD / f"{atlas}.jpg")); n.put(b.inputs["Base Color"], times(n, n("TexImage", n("UVMap", uv_map="uv"), image=im), n("Attribute", attribute_name="cSkin", attribute_type="OBJECT", out="Color")))
    return surface(f"crowd_skin_{atlas}", f, .6)


def roofs(r, blocks, share=.22):
    """Places on flat roofs with nothing above and an arm's length of free floor all round, one or two people on some of the houses."""
    from mathutils import Vector; from mathutils.bvhtree import BVHTree
    V, Q = np.concatenate(C.S.V), np.concatenate(C.S.Q); tree = BVHTree.FromPolygons(V.tolist(), Q.tolist()); out = []
    def top(x, z): h, n, _, _ = tree.ray_cast(Vector((x, 400., z)), Vector((0, -1, 0))); return (h.y, abs(n.y)) if h else (-999, 0)
    for c in blocks:
        if r.random() > share: continue
        c = np.array(c, float); two = r.random() < .45
        for _ in range(12):
            w = r.dirichlet(np.ones(len(c))); x, z = w @ c; y, n = top(x, z)
            if n < .95 or y < float(C.high(x, z)) + 5: continue
            if any(abs(top(x + R * math.cos(t), z + R * math.sin(t))[0] - y) > .25 for R in (.7, 1.5) for t in np.linspace(0, 5.5, 8)): continue
            a = r.uniform(0, 6.28); out.append((x, z, y, a))
            if two: q = (x + 1.35 * math.sin(a), z + 1.35 * math.cos(a)); abs(top(*q)[0] - y) < .25 and out.append((*q, y, a + math.pi))
            break
    return out


def folk(seed=7):
    d = json.loads((CROWD / "index.json").read_text()); plan = json.loads((OUT / "city.json").read_text()); js = (core.ROOT.parent / "src/app/crowd.js").read_text(); wool, pale, sash = (colours(js, k) for k in ("WOOL", "PALE", "SASH")); r = np.random.default_rng(seed); kinds = {p["id"]: p for p in d["people"]}; made, objs, taken = {}, [], []
    cloth = {k: dyed(k, k) for k in ("cTunic", "cShawl", "cSash", "cHair")}; skins = {}; pick = lambda a: a[int(r.integers(len(a)))]; dye = lambda a: [float(c * k) for k in [.7 + r.random() * .3] for c in pick(a)]
    def body(who, frame, lod):
        if (who, frame, lod) in made: return made[who, frame, lod]
        p = kinds[who]; b = (CROWD / f"{who}.bin").read_bytes(); l = p["lods"][lod]; n = l["points"]; a = np.frombuffer(b, np.int16, n * 4, l["path"] + frame * n * 8).reshape(-1, 4)[:, :3] * d["scale"]; a = a + (0, d["lift"], 0); uv = np.frombuffer(b, np.float32, n * 2, l["uv"]).reshape(-1, 2) * (1, -1) + (0, 1); part = np.frombuffer(b, np.uint8, n, l["part"]).astype(int); f = np.frombuffer(b, np.uint16, l["triangles"] * 3, l["index"]).reshape(-1, 3)
        me = mesh(f"crowd.{who}.{frame}.{lod}", a / CUBIT, f, uv, None, None, None); atlas = p.get("skin") or who; skins.setdefault(atlas, skin(atlas)); [me.materials.append(m) for m in (skins[atlas], cloth["cTunic"], cloth["cShawl"], cloth["cSash"], cloth["cHair"])]
        q = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("normal", q); grow = np.choose(np.minimum(part, 4), [0, .007, .021, .009, 0]) / CUBIT; v = np.empty_like(q); me.vertices.foreach_get("co", v); me.vertices.foreach_set("co", v + q * np.repeat(grow, 3))  # cloth lies outside the skin, as in the page
        f = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", f); face = np.median(part[f.reshape(-1, 3)], axis=1).astype(int); me.polygons.foreach_set("material_index", np.array([0, 1, 2, 3, 2, 4, 0, 0])[face].astype(np.int32)); me.shade_smooth(); me.update(); made[who, frame, lod] = me; return me
    def stand(who, x, z, yaw, frame, size, beast=False, y=None):
        y = float(C.high(x, z)) if y is None else y; e = np.linalg.norm(EYES - (x, y, z), axis=1).min(); o = bpy.data.objects.new(f"crowd_{len(objs)}", body(who, frame, 0 if e < 45 else 1 if e < 170 else 2)); o.location = (x, -z, y); o.rotation_euler.z = yaw; o.scale = (size,) * 3; dark = .78 + r.random() * .34
        tone = (.7 + r.random() * 1.1 if "goat" in who else .5 + r.random() * .75 if "donkey" in who else .8 + r.random() * .25) if beast else dark; o["cSkin"] = [tone * 1.05, tone, tone * .95] if beast else [dark, dark * 1.02, dark * 1.07]; o["cTunic"], o["cShawl"], o["cSash"] = dye(wool), dye(pale), pick(sash); o["cHair"] = [dark * .30, dark * .24, dark * .20]; objs.append(o); taken.append((x, z))
    free = lambda x, z, gap: not (abs(x) < 66 and z < 108) and all(math.hypot(x - a, z - b) > gap for a, b in taken)
    for x, z, yaw, who in plan["posts"]: stand(who, x, z, yaw, int(r.integers(4)) * 6, .95 + r.random() * .09)
    for x, z, yaw, who in plan["tethers"]: stand(f"{who}_rest", x, z, yaw, int(r.integers(4)) * 6, .93 + r.random() * .13, True)
    up = roofs(r, plan["blocks"])
    for x, z, y, yaw in up: stand(str(r.choice(["listener", "trader"])), x, z, yaw, int(r.integers(4)) * 6, .95 + r.random() * .09, y=y)
    ways = [(np.array(w["points"], float), w["half"], w["kind"]) for w in plan["paths"]]; street = [w for w in ways if w[2] == "street"]; rest = [w for w in ways if w[2] != "street"]; long = lambda w: np.linalg.norm(np.diff(w[0], axis=0), axis=1).sum(); share = np.array([long(w) * (1.4 if w[2] == "lane" else .7) for w in rest]); share /= share.sum(); walkers = [i for i, p in kinds.items() if not p.get("stands") and not p.get("animal")]; n = tries = 0
    def spot(w, u, v): s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(w[0], axis=0), axis=1))]; i = min(np.searchsorted(s, u, "right") - 1, len(s) - 2); t = (w[0][i + 1] - w[0][i]) / (s[i + 1] - s[i]); p = w[0][i] + t * (u - s[i]) + np.array([t[1], -t[0]]) * v; return float(p[0]), float(p[1]), t
    for k in range(12):  # donkeys on a halter and small flocks behind a shepherd
        w = street[0]; way = 1 if k % 2 else -1; u = 40 + (long(w) - 70) * (k + r.random() * .6) / 12; v = r.uniform(1.2, 2.3) * way; x, z, t = spot(w, u, v)
        if not free(x, z, 1.6): continue
        yaw = math.atan2(*(t * way)); stand(pick(["man1", "man2", "man3", "elder"]), x, z, yaw, int(r.integers(4)) * 6, 1.0); flock = k % 3 == 2
        for j in range(int(r.integers(4, 8)) if flock else 1):
            a, b, _ = spot(w, u - way * ((3.4 + j // 2 * 3.1 + r.random() * .8) if flock else 5.2), v + ((-1) ** j * .85 if flock else .3)); free(a, b, 1.0) and stand(pick(["sheep", "sheep", "goat"]) if flock else "donkey", a, b, yaw + r.normal(0, .12), int(r.integers(4)) * 6, .93 + r.random() * .13, True)
    while n < PEOPLE and tries < 9000:
        tries += 1; w = street[0] if r.random() < .66 else rest[int(r.choice(len(rest), p=share))]; way = 1 if r.random() < .5 else -1; x, z, t = spot(w, r.uniform(0, long(w)), way * r.uniform(.35, max(.4, w[1] - .2)))
        if free(x, z, 1.35): stand(pick(walkers), x, z, math.atan2(*(t * way)) + r.normal(0, .1), int(r.integers(4)) * 6, .95 + r.random() * .09); n += 1
    print(f"[city] {len(up)} on the roofs, {n} walk, {len(objs)} figures in all, {len(made)} meshes, {sum(len(o.data.polygons) for o in objs) / 1e3:.0f} thousand triangles drawn", flush=True); return objs


def settle():
    """Make room on the rendered hill: the land sinks under the streets, and trees, stones and the old scattered houses there go. Called by render_world.py."""
    d = json.loads((OUT / "city.json").read_text())["ground"]; cover = np.frombuffer((OUT / "city.bin").read_bytes(), np.uint8, d["nx"] * d["nz"], d["cover"]).reshape(d["nx"], d["nz"]) / 255
    def under(p): i = np.round((p[:, 0] - d["x"]) / d["step"]).astype(int); k = np.round((-p[:, 1] - d["z"]) / d["step"]).astype(int); ok = (i >= 0) & (k >= 0) & (i < d["nx"]) & (k < d["nz"]); c = np.zeros(len(p)); c[ok] = cover[i[ok], k[ok]]; return np.where((-p[:, 1] > 105) | (p[:, 0] < -66), c, 0)
    gone = {}
    for o in [o for o in bpy.data.objects if o.get("component") == "env.moriah" and o.type == "MESH"]:
        me = o.data; p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); p = p.reshape(-1, 3); k = under(p)
        if o.name.split(".")[0] == "land": p[:, 2] -= (np.where(k > .02, .12, 0) + 3.2 * np.clip((k - .45) / .3, 0, 1)).astype(np.float32); me.vertices.foreach_set("co", p.ravel()); me.update()
        elif o.name.split(".")[0] == "houses": bpy.data.objects.remove(o)  # the scattered stand-ins of the empty hill
        elif o.modifiers and "pick" in me.attributes and (k > .12).any(): import bmesh; b = bmesh.new(); b.from_mesh(me); b.verts.ensure_lookup_table(); bmesh.ops.delete(b, geom=[b.verts[int(i)] for i in np.flatnonzero(k > .12)], context="VERTS"); b.to_mesh(me); b.free(); gone[o.name] = int((k > .12).sum())
    print("[city] the hill makes room:", gone, flush=True)


def evening(time):
    """After sunset lamps burn along the streets and light stands in some of the windows. Called by render_world.py for each time of day."""
    for o in [o for o in bpy.data.objects if o.name.startswith("city_light")]: bpy.data.objects.remove(o)
    lamps = bpy.data.objects.get("city_lamps"); on = {"dusk": .6, "night": 1.}.get(time, 0)
    for m in bpy.data.materials:
        v = m.node_tree and m.node_tree.nodes.get("city_glow")
        if v: v.outputs[0].default_value = 1.6 * on
    if not lamps or not on: return
    l = bpy.data.lights.new("city_light", "POINT"); l.energy = 16 * on; l.shadow_soft_size = .1; l.color = sky.blackbody(1950)
    m = bpy.data.materials.new("city_light"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = (*sky.blackbody(1950)[:3], 1); b.inputs["Emission Strength"].default_value = 60 * on
    import bmesh; k = bmesh.new(); bmesh.ops.create_icosphere(k, subdivisions=1, radius=.09); me = bpy.data.meshes.new("city_light"); k.to_mesh(me); k.free(); me.materials.append(m)
    for i, v in enumerate(lamps.data.vertices):
        for d, up in ((me, 0), (l, .25)): o = bpy.data.objects.new(f"city_light.{i}", d); o.location = v.co; o.location.z += up; o.visible_shadow = False; bpy.context.scene.collection.objects.link(o)
    print(f"[city] {len(lamps.data.vertices)} lamps burn", flush=True)


def main():
    t = time.time(); core.reset(); objs = town(); objs += folk()
    lamps = np.array(json.loads((OUT / "city.json").read_text())["lamps"]); me = bpy.data.meshes.new("city_lamps"); me.from_pydata(np.stack([lamps[:, 0], -lamps[:, 2], lamps[:, 1]], 1).tolist(), [], []); o = bpy.data.objects.new("city_lamps", me); o.hide_render = True; objs.append(o)
    for o in objs: o["component"], o["part"], o["layer"] = "env.city", "folk" if o.name.startswith("crowd_") else o.name.split("_")[1], 0; o.name in bpy.context.scene.collection.objects or bpy.context.scene.collection.objects.link(o)
    tl.finish("city", objs, [], "The city on the ridge south of the court, as in the page (build_city.py), with people and animals standing along its ways. A reconstruction: the text gives no plan, and every street, house and person is invented. render_world.py calls settle(), which clears the hill under it.")
    print(f"[city] {(core.ASSETS / 'city.blend').stat().st_size / 1e6:.0f} MB, {time.time() - t:.0f} s")


if __name__ == "__main__": main()
