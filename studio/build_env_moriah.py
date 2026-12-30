"""env_moriah: the hill of the Temple, with the measured relief of Jerusalem round it.

Relief from SRTM elevation, softened to drop modern buildings. Terraces, trees, scrub and the few houses are dressing: dry
farming terraces and olives are attested for Iron Age Judah, their places here are not. The present-day platform and city
are left out on purpose. Also dust and drifted soil for the court's paving.

  python build_env_moriah.py [build] [web] [shots name,name]
"""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
import core, sky, terrain_lib as tl, build_env_sinai as S
from terrain_lib import fbm, gnoise, cells, smooth, lerp

NAME = "env_moriah"; LAT, LON = 31.7780, 35.2354; M = 1 / core.CUBIT; rng = np.random.default_rng(29)
NOTES = ("Setting: the traditional hill, relief from SRTM elevation softened to drop modern buildings, true north and true scale. Mount of Olives to the east, Kidron below the court, the lower ridge to the south. "
         "Terraces, olive trees, scrub and the small houses are generic dressing. court_dust is loose soil in the paving. Call sky.apply() after loading; the skyline needs a camera clip_end of 80000.")
R, Z0 = None, 0.0


def court_dist(X, Y): return np.hypot(np.maximum(np.abs(X) - 65, 0), np.maximum(np.abs(Y + 4) - 103, 0))


def setup():
    global R, Z0
    R = tl.Relief(["N31E035"], LAT, LON, soften=1); a = np.linspace(-1, 1, 21); X, Y = np.meshgrid(a * 60, a * 100 - 4); Z0 = float(np.median(R(X, Y)))


def macro(X, Y):
    d = court_dist(X, Y); z = R(X, Y) - Z0; r = np.hypot(X, Y); z = z + fbm(X / 210, Y / 210, 4, 5) * 7 * smooth(150, 700, d)
    seat = .05 - .08 * smooth(16, 10, np.abs(X)) * smooth(-96, -100, Y) - .45 * smooth(63.8, 62.6, np.abs(X)) * smooth(97.8, 96.6, Y) * smooth(-103.9, -102.8, Y)  # earth lies against the wall's foot, level with the sill at the gate, and drops away under the paving
    near = seat - .020 * d - .5 * smooth(0, 30, d) + fbm(X / 22, Y / 22, 4, 7) * .5 * smooth(1, 14, d); k = smooth(22, 150, d); z = near * (1 - k) + z * k
    lim = .06 + np.maximum(d - 30, 0) * .10; return np.where(d < 420, np.minimum(z, lim + .12 * np.maximum(z - lim, 0)), z)


def slope(X, Y):
    gx, gy = tl.slope_of(macro, X, Y, 14.0); return np.hypot(gx, gy)


def shape(X, Y):
    """Heights with farmed terraces and natural limestone ledges. Returns z, terrace wall mask, ledge mask, farmed mask."""
    z = macro(X, Y); s = slope(X, Y); d = court_dist(X, Y); farm = smooth(-.02, .16, fbm(X / 330, Y / 330, 4, 13) + .04) * smooth(.05, .10, s) * smooth(.62, .42, s) * smooth(24, 80, d) * smooth(5200, 3600, d)
    def steps(h, warp, riser, seed):
        u = z / h + warp + gnoise(X / 60, Y / 60, seed) * .16; b = np.floor(u); f = u - b; k = smooth(1 - riser, 1, f); return ((b + k + (f - .5) * .12 * (1 - k)) - warp - gnoise(X / 60, Y / 60, seed) * .16) * h, smooth(1 - riser * 1.2, 1 - riser * .6, f) * (f < 1)
    zt, wt = steps(4.6, fbm(X / 240, Y / 240, 3, 17) * .8, .10, 19); zl, wl = steps(7.5, fbm(X / 130, Y / 130, 5, 23) * 2.1, .30, 27); led = smooth(-.10, .16, fbm(X / 170, Y / 170, 4, 31)) * smooth(.07, .20, s) * (1 - farm) * smooth(20, 90, d); out = z + (zt - z) * farm + (zl - z) * led * .8
    kar = led + .35 * smooth(.2, .4, s) * (1 - farm); d1, d2, cid = cells(X / 11 + fbm(X / 30, Y / 30, 3, 33), Y / 11, 35); out += kar * ((cid - .5) * 1.5 * smooth(0, .15, d2 - d1) - .5 * (1 - smooth(0, .15, d2 - d1))) * smooth(20, 90, d); out += fbm(X / 13, Y / 13, 4, 37) * .5 * smooth(20, 90, d) * (1 - .6 * farm)
    return out, wt * farm, np.clip(wl * led + kar * smooth(.0, .3, fbm(X / 37, Y / 37, 4, 39)), 0, 1), farm


def ground_material():
    m = bpy.data.materials.new("moriah_ground"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = tl.Nodes(t); out = t.nodes.new("ShaderNodeOutputMaterial"); pos = n("NewGeometry", out="Position"); s = n("SeparateXYZ", pos, out=None); flat = n("CombineXYZ", s.outputs[0], s.outputs[1], 0.0); A = {k: n.attr(k) for k in ("wall", "rock", "farm", "track", "far")}
    gd = lambda a: [tl.tex(a, "diff", True), tl.tex(a, "disp")]; c1, h1 = tl.untiled(n, flat, 2.0 * M, gd("rocks_ground_02"), 1.0); c2, h2 = tl.untiled(n, flat, 2.0 * M, gd("withered_grass"), 4.0); c3, h3 = tl.untiled(n, flat, 3.0 * M, gd("gravel_ground_01"), 8.0)
    lum = lambda q: n("RGBToBW", q); shade = lambda c, col, lo, hi: n.mix(1.0, col, n("CombineXYZ", *[n("MapRange", lum(c), lo, hi, .55, 1.45)] * 3), "MULTIPLY")
    soil, grass, grit = shade(c1, (.355, .268, .178), .03, .36), shade(c2, (.450, .378, .245), .12, .52), shade(c3, (.500, .430, .320), .12, .5)
    big, mid = n.noise(flat, .012, 7, .62), n.noise(flat, .11, 6, .62); g1 = n("MapRange", n.math("ADD", n.math("MULTIPLY", big, .55), n.math("MULTIPLY", mid, .45)), .42, .58, 0.0, 1.0, interpolation_type="SMOOTHSTEP"); g2 = n("MapRange", n.noise(flat, .045, 7, .65), .47, .62, 0.0, .9, interpolation_type="SMOOTHSTEP")
    c = n.mix(g1, soil, grass); c = n.mix(g2, c, grit); c = n.mix(n.math("MULTIPLY", A["farm"], .45), c, soil); c = n.mix(n.math("MULTIPLY", A["track"], .85), c, n.mix(.4, grit, (.47, .385, .27))); h = n.mix(g1, h1, h2)
    def box(asset, kind, size, col=False): q = n.vmath("SCALE", pos); q.node.inputs["Scale"].default_value = 1 / size; return n("TexImage", q, image=tl.tex(asset, kind, col), projection="BOX", projection_blend=.3)
    ra, ha = box("marble_cliff_05", "diff", 45, True), box("marble_cliff_05", "disp", 45); rb, hb = box("rocks_ground_05", "diff", 7, True), box("rocks_ground_05", "disp", 7); rock = n.mix(1.0, shade(ra, (.52, .465, .375), .12, .55), n("CombineXYZ", *[n("MapRange", lum(rb), .08, .6, .72, 1.25)] * 3), "MULTIPLY"); rock = n.mix(n("MapRange", n.noise(pos, .09, 6, .7), .5, .66, 0.0, .5), rock, (.27, .245, .205))
    wd, wh = box("broken_wall", "diff", 6.7, True), box("broken_wall", "disp", 6.7); wall = shade(wd, (.45, .39, .295), .06, .5); c = n.mix(A["rock"], c, rock); c = n.mix(A["wall"], c, wall)
    tone = n("MapRange", n.noise(flat, .0042, 8, .62), .3, .7, .78, 1.2); c = n.mix(1.0, c, n("CombineXYZ", tone, tone, tone), "MULTIPLY")
    # beyond the modelled trees, the scrub and groves read as darker flecks
    fleck = n("TexVoronoi", flat, voronoi_dimensions="2D"); fleck.node.inputs["Scale"].default_value = .055; fl = n.math("MULTIPLY", n("MapRange", fleck, .18, .34, 1.0, 0.0), n("MapRange", n.noise(flat, .0035, 6, .6), .46, .60, 0.0, 1.0)); c = n.mix(n.math("MULTIPLY", n.math("MULTIPLY", fl, A["far"]), .75), c, (.085, .088, .050))
    bs = n("BsdfPrincipled", out=None); n.put(bs.inputs["Base Color"], c); bs.inputs["Roughness"].default_value = .95; bs.inputs["Specular IOR Level"].default_value = .2; hh = n("Mix", out=None); hh.data_type = "FLOAT"; n.put(hh.inputs[0], n.math("MAXIMUM", A["rock"], A["wall"])); n.put(hh.inputs[2], n.math("MULTIPLY", h, .11)); n.put(hh.inputs[3], n.math("ADD", n.math("MULTIPLY", ha, 1.6), n.math("MULTIPLY", n.math("MULTIPLY", wh, .5), A["wall"])))
    b = n("Bump", out=0); b.node.inputs["Distance"].default_value = 1.0; b.node.inputs["Strength"].default_value = .9; n.put(b.node.inputs["Height"], hh.outputs[0]); n.put(bs.inputs["Normal"], b); air = n("Group", out=None, node_tree=sky.air_group()); n.put(air.inputs[0], bs.outputs[0]); t.links.new(air.outputs[0], out.inputs[0]); return m


def house_material():
    m = bpy.data.materials.new("fieldstone"); m.use_nodes = True; t = m.node_tree; n = tl.Nodes(t); bs = t.nodes["Principled BSDF"]; pos = n("TexCoord", out="Object"); q = n.vmath("SCALE", pos); q.node.inputs["Scale"].default_value = 1 / 5.2
    im = lambda k, c=False: n("TexImage", q, image=tl.tex("rustic_stone_wall_02", k, c), projection="BOX", projection_blend=.15); l = n("RGBToBW", im("diff", True)); up = n("SeparateXYZ", n("NewGeometry", out="Normal"), out=2); mud = n("MapRange", up, .5, .8, 0.0, 1.0); dab = n("MapRange", n.noise(pos, .35, 6, .65), .46, .60, 0.0, .8)
    st = n.mix(1.0, (.44, .375, .28), n("CombineXYZ", *[n("MapRange", l, .06, .5, .5, 1.45)] * 3), "MULTIPLY"); c = n.mix(n.math("MAXIMUM", mud, dab), st, (.43, .335, .225)); r = n("MapRange", n("ObjectInfo", out="Random"), 0.0, 1.0, .82, 1.15); n.put(bs.inputs["Base Color"], n.mix(1.0, c, n("CombineXYZ", r, r, r), "MULTIPLY")); bs.inputs["Roughness"].default_value = .95
    b = n("Bump"); b.node.inputs["Distance"].default_value = .22; n.put(b.node.inputs["Height"], n.math("MULTIPLY", im("disp"), n.math("SUBTRACT", 1.0, n.math("MAXIMUM", mud, dab)))); n.put(bs.inputs["Normal"], b); out = t.nodes["Material Output"]; air = n("Group", out=None, node_tree=sky.air_group()); n.put(air.inputs[0], bs.outputs[0]); t.links.new(air.outputs[0], out.inputs[0]); return m


def house(seed, mat, dark):
    """A plain flat-roofed house of field stone and mud: thick walls, parapet, one door, small high windows, roof beams showing."""
    import build_masonry as B
    g = np.random.default_rng(seed); L, D, H = g.uniform(15, 24), g.uniform(12, 17), g.uniform(5.6, 6.8); parts = []; t = 1.3
    def b(lo, hi, m=mat, res=.6): lo, hi = np.array(lo, float), np.array(hi, float); me = B.block_mesh(tuple(hi - lo), int(g.integers(9999)), "boss" if m is mat else "plain", res=res); parts.append((B.placed(me, (lo + hi) / 2), m))
    def body(x0, x1, y0, y1, z1, door):
        dx = (x0 + x1) / 2 + g.uniform(-2, 2)
        if door: b((x0, y0, -3), (dx - 1.1, y0 + t, z1)); b((dx + 1.1, y0, -3), (x1, y0 + t, z1)); b((dx - 1.3, y0 + .02, 4.1), (dx + 1.3, y0 + t, z1)); b((dx - 1.1, y0 + .9, 0), (dx + 1.1, y0 + 1.0, 4.1), dark)
        else: b((x0, y0, -3), (x1, y0 + t, z1))
        b((x0, y1 - t, -3), (x1, y1, z1)); b((x0, y0 + .1, -3), (x0 + t, y1 - .1, z1)); b((x1 - t, y0 + .1, -3), (x1, y1 - .1, z1)); b((x0 + .5, y0 + .5, z1 - 1.5), (x1 - .5, y1 - .5, z1 - .85), mat, 1.2)
        for i in range(int((x1 - x0) / 1.7)): x = x0 + .9 + i * 1.7 + g.normal(0, .08); b((x - .14, y0 - .45 + g.normal(0, .08), z1 - 1.75), (x + .14, y0 + .3, z1 - 1.48), dark, .5)
        for i in range(2): x = g.uniform(x0 + 2, x1 - 2); b((x - .35, y0 - .02, z1 - 2.9), (x + .35, y0 + .2, z1 - 2.2), dark, .5)
    body(-L / 2, L / 2, -D / 2, D / 2, H, True)
    if g.random() < .7: w = L * g.uniform(.35, .5); x = -L / 2 if g.random() < .5 else L / 2 - w; body(x, x + w, D / 2 - D * .55, D / 2, H + g.uniform(4.2, 5), False)
    me = B.merge("house", parts); return bpy.data.objects.new("house", me)


def court_dust(X, Y):
    """Height of the loose soil lying in the paving: below the slabs in most places, over them in corners and hollows."""
    box = lambda cx, cy, hx, hy: np.hypot(np.maximum(np.abs(X - cx) - hx, 0), np.maximum(np.abs(Y - cy) - hy, 0)); wall = np.minimum(62 - np.abs(X), np.minimum(Y + 104, 96 - Y)); wall = np.where((np.abs(X) < 7) & (Y < -98), 9, wall); foot = np.minimum(box(0, 35, 28, 43), np.minimum(box(0, -17, 16, 9), np.minimum(box(0, -62, 10, 10), box(-21, -62, 13, 3)))); d = np.minimum(np.maximum(wall, 0), np.where(foot < .01, 0, foot))
    n = .5 + .5 * fbm(X / 6, Y / 6, 4, 41); z = -.047 + .034 * n + .012 * fbm(X / 1.1, Y / 1.1, 3, 43); z += np.exp(-(d / (.35 + 1.1 * n)) ** 1.2) * .13 * (.25 + n); way = smooth(7, 2, np.abs(X)) * smooth(-30, -34, Y); return z - .012 * way


def dust_material():
    m = bpy.data.materials.new("court_dust"); m.use_nodes = True; t = m.node_tree; n = tl.Nodes(t); bs = t.nodes["Principled BSDF"]; pos = n("NewGeometry", out="Position"); c, h = tl.untiled(n, pos, 1.5 * M, [tl.tex("gravel_ground_01", "diff", True), tl.tex("gravel_ground_01", "disp")], 3.0); l = n("MapRange", n("RGBToBW", c), .12, .5, .68, 1.3)
    d = n.vmath("SUBTRACT", pos, (0, -62, 0)); s = n("SeparateXYZ", d, out=None); r = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", s.outputs[0], s.outputs[0]), n.math("MULTIPLY", s.outputs[1], s.outputs[1]))); soot = n("MapRange", n.math("ADD", r, n.math("MULTIPLY", n.noise(pos, .5, 5, .7), 8.0)), 15.0, 26.0, .75, 0.0); k = n.mix(1.0, (.365, .275, .175), n("CombineXYZ", l, l, l), "MULTIPLY"); n.put(bs.inputs["Base Color"], n.mix(soot, k, (.10, .092, .084))); bs.inputs["Roughness"].default_value = .96; bs.inputs["Specular IOR Level"].default_value = .15; b = n("Bump"); b.node.inputs["Distance"].default_value = .03; n.put(b.node.inputs["Height"], h); n.put(bs.inputs["Normal"], b); return m


def build():
    core.reset(); setup(); objs = []; mat = ground_material(); tag = lambda o, part: (o.__setitem__("component", "env.moriah"), o.__setitem__("part", part), o.__setitem__("layer", 0), objs.append(o))
    H = lambda X, Y: shape(X, Y)[0]; naz = 1700; az = np.linspace(0, 2 * np.pi, naz, endpoint=False); rr = tl.polar_radii(H, 52, 16000 * M, 590, eyes=(4, 45), flat=1.6); rows = []
    for a in np.array_split(np.arange(len(rr)), 12):
        RR, AA = np.meshgrid(rr[a], az, indexing="ij"); X, Y = RR * np.sin(AA), RR * np.cos(AA); z, w, l, f = shape(X, Y); d = court_dist(X, Y); tr = track(X, Y); rows.append([X, Y, z, w, l, f, tr, smooth(1500, 2600, d)])
    X, Y, Z, w, l, f, tr, far = (np.concatenate([q[i] for q in rows]) for i in range(8)); inside = (np.abs(X) < 62) & (Y > -104) & (Y < 96); fc = tl.grid_mesh("land", X, Y, Z, wrap=True); q = np.empty(len(fc.polygons) * 4, np.int32); fc.loops.foreach_get("vertex_index", q); q = q.reshape(-1, 4); q = q[~inside.ravel()[q].all(1)][:, ::-1]; me = tl.poly_mesh("land", np.stack([X, Y, Z], -1).reshape(-1, 3), q); bpy.data.meshes.remove(fc)
    for nm, v in (("wall", w), ("rock", l), ("farm", f), ("track", tr), ("far", far)): tl.attribute(me, nm, v.ravel())
    me.materials.append(mat); tag(bpy.data.objects.new("land", me), "land")
    def lay(name, srcs, X, Y, size, part, flat=(.7, 1.0), seat=.7, jit=.12, turn=None):
        n = len(X); g = np.random.default_rng(len(name) * 5 + n); rot = S.tilt(X, Y, H, g.uniform(0, 6.28, n) if turn is None else turn, seat); rot[:, 0] += g.normal(0, jit, n); tag(tl.scatter(name, np.stack([X, Y, H(X, Y)], 1), rot, np.stack([size, size * g.uniform(.85, 1.15, n), size * g.uniform(*flat, n)], 1), g.integers(0, len(srcs), n), srcs), part); print(name, n)
    def spread(n, r0, r1): r = np.exp(rng.uniform(math.log(r0), math.log(r1), n)); a = rng.uniform(0, 2 * np.pi, n); return r * np.sin(a), r * np.cos(a)
    pw = lambda n, a, b, e: (a ** (1 - e) + rng.random(n) * (b ** (1 - e) - a ** (1 - e))) ** (1 / (1 - e))
    small = [S.unit(S.reduce_to(o, 260), .3) for o in tl.import_gltf("namaqualand_rocks_01") + tl.import_gltf("namaqualand_stones_01")]; big = [S.unit(S.reduce_to(o, 5000), .22) for a in ("namaqualand_boulder_05", "namaqualand_boulders_01", "namaqualand_boulder_03") for o in tl.import_gltf(a)]
    for m in {s.material for o in small + big for s in o.material_slots}: S.stone_material(m, (1.0, .97, .90), .28, .35); lighten(m, 1.9)
    X, Y = spread(90000, 60, 700); k = (court_dist(X, Y) > .6) & (rng.random(len(X)) < .3 + .7 * smooth(-.2, .3, fbm(X / 19, Y / 19, 3, 51))) & (track(X, Y) < .5); X, Y = X[k], Y[k]; lay("stones", small, X, Y, pw(len(X), .03, .30, 2.5) * M * (1 + np.hypot(X, Y) / 900), "pebble", (.6, 1.0))
    X, Y = spread(60000, 75, 4200); _, w_, l_, f_ = shape(X, Y); k = (court_dist(X, Y) > 3) & (rng.random(len(X)) < .03 + .55 * l_ + .35 * w_) & (track(X, Y) < .3); X, Y = X[k], Y[k]; lay("rocks", big, X, Y, pw(len(X), .35, 2.8, 2.5) * M, "boulder", (.6, 1.0))
    tree = []
    for a, kp in (("island_tree_02", .17), ("island_tree_01", .13)):
        for o in tl.import_gltf(a): tree.append(S.unit(S.thin_leaves(o, kp, 1.9), .01))
    for m in {s.material for o in tree for s in o.material_slots}: S.plant_material(m, .48, 1.05, (.98, 1.0, .88)) if "leaves" in m.name else S.plant_material(m, .5, 1.0, (1, .96, .9))
    X, Y = spread(26000, 150, 5200); z, w_, l_, f_ = shape(X, Y); k = (court_dist(X, Y) > 45) & (rng.random(len(X)) < .015 + .62 * f_ * smooth(-.05, .2, fbm(X / 210, Y / 210, 3, 61))) & (w_ < .2) & (track(X, Y) < .1); X, Y = X[k], Y[k]; X, Y = apart(X, Y, 13); X, Y = away(X, Y, sites(), 17); lay("olive", tree, X, Y, rng.uniform(4.2, 6.8, len(X)) * M, "tree", (.72, .95), .1, .03)
    sh = tl.import_gltf("shrub_02") + tl.import_gltf("othonna_cerarioides")[1:5] + [o for o in tl.import_gltf("searsia_burchellii") if "small" in o.name]
    for o in sh: S.unit(o, .03)
    for m in {s.material for o in sh for s in o.material_slots}: S.plant_material(m, .55, .85, (1.0, .97, .80))
    X, Y = spread(60000, 72, 4200); z, w_, l_, f_ = shape(X, Y); k = (court_dist(X, Y) > 5) & (rng.random(len(X)) < (.05 + .38 * smooth(-.02, .25, fbm(X / 95, Y / 95, 4, 71))) * (1 - .8 * f_) + .12 * w_) & (track(X, Y) < .1); X, Y = X[k], Y[k]; X, Y = away(X, Y, sites(), 12); lay("scrub", sh, X, Y, rng.uniform(.5, 1.7, len(X)) * M, "shrub", (.6, 1.0), .3)
    hm = house_material(); dk = bpy.data.materials.new("old_timber"); dk.use_nodes = True; dk.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.055, .038, .025, 1); dk.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9
    st = sites(); hs = [house(80 + i, hm, dk) for i in range(6)]; n = len(st); turn = st[:, 2]; zz = np.minimum.reduce([H(st[:, 0] + a, st[:, 1] + b) for a in (-6, 6) for b in (-5, 5)]) + .3; rot = np.zeros((n, 3)); rot[:, 2] = turn; tag(tl.scatter("houses", np.stack([st[:, 0], st[:, 1], zz], 1), rot, np.ones((n, 3)), np.arange(n) % len(hs), hs), "house")
    # loose soil in the court's paving; only what can be seen is kept
    st_ = .16; X, Y = np.meshgrid(np.arange(-62, 62 + st_, st_), np.arange(-104, 96 + st_, st_), indexing="ij"); Z = court_dust(X, Y); me = tl.grid_mesh("court_dust", X, Y, Z); q = np.empty(len(me.polygons) * 4, np.int32); me.loops.foreach_get("vertex_index", q); q = q.reshape(-1, 4); ok = (Z > -.040).ravel()[q].any(1); c = np.stack([X, Y, Z], -1).reshape(-1, 3); hid = ((np.abs(X) < 27.5) & (Y > -7.5) & (Y < 77.5)) | ((np.abs(X) < 9.5) & (Y > -71.5) & (Y < -52.5)); ok &= ~hid.ravel()[q].all(1); us, inv = np.unique(q[ok], return_inverse=True); bpy.data.meshes.remove(me); me = tl.poly_mesh("court_dust", c[us], inv.reshape(-1, 4)); me.materials.append(dust_material()); tag(bpy.data.objects.new("court_dust", me), "court_dust"); print("dust faces", len(me.polygons))
    X, Y = rng.uniform(-61.8, 61.8, 60000), rng.uniform(-103.8, 95.8, 60000); z = court_dust(X, Y); k = (z > -.034) & (rng.random(len(X)) < smooth(-.036, .02, z)); k &= ~(((np.abs(X) < 28) & (Y > -8) & (Y < 78)) | ((np.abs(X) < 16) & (Y > -32) & (Y < 0)) | ((np.abs(X) < 10) & (Y > -72) & (Y < -52)) | ((X < 0) & (X > -34) & (np.abs(Y + 62) < 3))); X, Y, z = X[k], Y[k], z[k]; n = len(X); sz = pw(n, .006, .035, 2.6) * M; tag(tl.scatter("court_grit", np.stack([X, Y, np.maximum(z, -.015)], 1), np.stack([rng.normal(0, .3, n), rng.normal(0, .3, n), rng.uniform(0, 6.28, n)], 1), np.stack([sz, sz, sz * .8], 1), rng.integers(0, len(small), n), [o.copy() for o in small]), "court_grit"); print("grit", n)
    tl.finish(NAME, objs, [], NOTES); print("saved %.0f MB" % ((core.ASSETS / f"{NAME}.blend").stat().st_size / 1e6))


def lighten(m, k):
    t = m.node_tree; bs = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED"); s = bs.inputs["Base Color"]; n = tl.Nodes(t); n.put(s, n.mix(.35, n.mix(1.0, s.links[0].from_socket, (k, k, k), "MULTIPLY"), (.50, .44, .345)))


def track(X, Y):
    """Beaten paths: up from the south ridge along the east side to the gate, and down into the valley."""
    f = np.zeros(np.shape(X), np.float32); w = gnoise(X / 17, Y / 17, 81) * 2.4
    for a, b, wd in (((2, -109), (-6, -138), 5), ((-6, -138), (-70, -150), 4), ((-70, -150), (-190, -128), 3.6), ((-190, -128), (-430, -160), 3.2), ((-430, -160), (-760, -215), 3), ((-6, -138), (60, -260), 2.6), ((60, -260), (-20, -420), 2.4), ((-20, -420), (150, -760), 2.2), ((-190, -128), (-330, -40), 2.4), ((-330, -40), (-600, -60), 2.2)): d, _ = S.seg(X, Y, a, b); f = np.maximum(f, smooth(wd, wd * .45, d + w * .5))
    return np.maximum(f, .8 * smooth(9, 2, np.hypot(X / 1.6, Y + 112)) * (Y < -106))


def sites():
    """Two dozen houses along the lower southern ridge: x north, y west, heading."""
    g = np.random.default_rng(7); out = []
    while len(out) < 26:
        t = g.uniform(0, 1); x, y = -245 - 520 * t + g.normal(0, 10), -118 - 85 * t + g.normal(0, 34)
        if all(math.hypot(x - a, y - b) > 27 for a, b, _ in out) and track(np.array([x]), np.array([y]))[0] < .02: out.append((x, y, .35 + g.normal(0, .25) + g.choice([0, math.pi / 2, math.pi, -math.pi / 2])))
    return np.array(out)


def away(X, Y, st, d):
    k = np.ones(len(X), bool)
    for x, y, _ in st: k &= np.hypot(X - x, Y - y) > d
    return X[k], Y[k]


def apart(X, Y, d):
    """Drop points that crowd an earlier one."""
    seen, keep = {}, []
    for i, (x, y) in enumerate(zip(X, Y)):
        c = (int(x // d), int(y // d))
        if all(math.hypot(x - a, y - b) > d for p in (-1, 0, 1) for q in (-1, 0, 1) for a, b in seen.get((c[0] + p, c[1] + q), ())): seen.setdefault(c, []).append((x, y)); keep.append(i)
    return X[keep], Y[keep]


def hug(X, Y):
    """Rings of nominal radius 130 follow the court wall (its middle line, and the paving's edge on the gate side) and turn into circles by 420."""
    r = np.hypot(X, Y) + 1e-9; u, v = X / r, Y / r; box = np.minimum(63.4 / np.maximum(np.abs(u), 1e-6), np.where(v > 0, 97.4, 104.0) / np.maximum(np.abs(v), 1e-6)); k = smooth(130, 420, r); q = np.where(r < 420, r / 130 * box * (1 - k) + r * k, r) / r; return (X * q).astype(np.float32), (Y * q).astype(np.float32)


def web():
    """public/assets/env_moriah.glb: land to the skyline, olives, scrub, stones and houses as instances."""
    core.reset(); setup(); lum = lambda c: c @ np.array([.2126, .7152, .0722], np.float32); g_ = np.random.default_rng(78); H = lambda X, Y: shape(X, Y)[0].astype(np.float32)
    def colour(X, Y):
        z, w, l, f = shape(X, Y); tr = track(X, Y); d = court_dist(X, Y); mx = lambda t, a, b: a + (b - a) * np.asarray(t)[..., None]; v = lambda a, S_: np.clip((lambda q: q / max(1e-4, float(np.median(q))))(lum(tl.sample(a, "diff", X + z * .7, Y + z * .5, S_))), .55, 1.45)[..., None]
        soil, grass, grit = np.array([.355, .268, .178]) * v("rocks_ground_02", 4.5), np.array([.450, .378, .245]) * v("withered_grass", 4.5), np.array([.500, .430, .320]) * v("gravel_ground_01", 6.7); g1 = smooth(-.16, .16, .55 * fbm(X / 83, Y / 83, 6, 131) + .45 * fbm(X / 9, Y / 9, 5, 132)); c = mx(g1, soil, grass); c = mx(.9 * smooth(-.05, .24, fbm(X / 22, Y / 22, 6, 133)), c, grit); c = mx(f * .45, c, soil); c = mx(tr * .85, c, grit * .6 + np.array([.47, .385, .27]) * .4)
        rock = np.array([.52, .465, .375]) * v("marble_cliff_05", 45) * (.5 + .5 * v("rocks_ground_05", 7)); rock = mx(.5 * smooth(.0, .3, fbm(X / 11, Y / 11, 5, 134)), rock, np.array([.27, .245, .205])); c = mx(l, c, rock); c = mx(w, c, np.array([.45, .39, .295]) * v("broken_wall", 6.7)); c = c * np.clip(1 + .5 * fbm(X / 238, Y / 238, 7, 135), .78, 1.2)[..., None]
        d1, _, cid = cells(X / 22, Y / 22, 136); fl = smooth(.42, .22, d1 + .25 * gnoise(X / 5, Y / 5, 137)) * smooth(-.1, .18, fbm(X / 285, Y / 285, 5, 138)) * smooth(900, 2000, d) * .8; c = mx(fl, c, np.array([.085, .088, .050])); return c.astype(np.float32), (z + fl * 5).astype(np.float32)
    near = [(r, 240) for r in (130, 132, 134.5, 138, 143, 150, 160, 173, 190, 210, 235, 265, 300)]; mid = [(r, 360) for r in tl.polar_radii(H, 330, 2400, 38, eyes=(4, 45))]; far = [(r, 540) for r in tl.polar_radii(H, 2500, 16000 * M, 47, eyes=(4, 45))]
    g = tl.web_land(NAME, "env.moriah", H, colour, near + mid + far, 60.0, haze=((.52, .58, .66), 24000 * M), near=420, detail="paving", warp=hug); start = g.tris; m = g.material("moriah_stone", rough=.95, own=True)
    pw = lambda n, a, b, e: (a ** (1 - e) + g_.random(n) * (b ** (1 - e) - a ** (1 - e))) ** (1 / (1 - e))
    def put(nm, mesh, X, Y, size, part, flat=(.7, 1.0)): n = len(X); rot = S.tilt(X, Y, H, g_.uniform(0, 6.28, n), .8 if part == "boulder" else 0); g.node(nm, mesh, "env.moriah", part, (np.stack([X, H(X, Y), -Y], 1), tl.model_quat(rot), np.stack([size, size * g_.uniform(*flat, n), size * g_.uniform(.85, 1.15, n)], 1)))
    def ring(n, r0, r1, keep): r = np.exp(g_.uniform(math.log(r0), math.log(r1), n * 14)); a = g_.uniform(0, 2 * np.pi, n * 14); X, Y = r * np.sin(a), r * np.cos(a); k = keep(X, Y); return X[k][:n], Y[k][:n]
    for i, o in enumerate([S.unit(o, .22) for a in ("namaqualand_boulder_05", "namaqualand_boulders_01", "namaqualand_boulder_03") for o in tl.import_gltf(a)][:5]): p, n, c, t = tl.lite_stone(o, 54, (1.0, .92, .78), 1.15); me = g.mesh(f"boulder_{i}", p, n, None, t.ravel(), m, col=c); X, Y = ring(70, 75, 1800, lambda X, Y: (court_dist(X, Y) > 3) & (track(X, Y) < .3) & (g_.random(len(X)) < .06 + shape(X, Y)[2])); put(f"boulder_{i}", me, X, Y, np.minimum(pw(len(X), .4, 2.8, 2.2) * M, np.hypot(X, Y) / 25), "boulder")
    ob = [S.unit(S.thin_leaves(o, .42, 1.35), .01) for o in tl.import_gltf("island_tree_02")[:1]] + [S.unit(S.thin_leaves(o, .30, 1.35), .01) for o in tl.import_gltf("island_tree_01")[:1]] + [S.unit(o, .03) for o in tl.import_gltf("shrub_02")[:1] + tl.import_gltf("searsia_burchellii")[:1]]; f = core.WORK / "moriah_cards.webp"; tl.card(ob, f, 512, .5, (.98, .98, .86)); cm = g.material("moriah_plants", rough=1.0, map=g.image(f), double=True, cutoff=.42, own=True); four = lambda i, k: (lambda a: (a[0], a[1], a[2], a[3].ravel()))(tl.card_mesh(i, 4, k)); st = sites()
    for i in range(2): me = g.mesh(f"olive_{i}", *four(i, 4), cm); X, Y = ring(255, 150, 3600, lambda X, Y: (court_dist(X, Y) > 45) & (g_.random(len(X)) < .02 + shape(X, Y)[3]) & (track(X, Y) < .1)); X, Y = apart(X, Y, 13); X, Y = away(X, Y, st, 17); put(f"olive_{i}", me, X, Y, g_.uniform(4.2, 6.8, len(X)) * M, "tree", (.75, .95))
    for i in (2, 3): me = g.mesh(f"shrub_{i}", *four(i, 3), cm); X, Y = ring(420, 72, 2200, lambda X, Y: (court_dist(X, Y) > 5) & (track(X, Y) < .1) & (g_.random(len(X)) < .3)); X, Y = away(X, Y, st, 12); put(f"shrub_{i}", me, X, Y, g_.uniform(.6, 1.8, len(X)) * M, "shrub", (.7, 1.0))
    import build_masonry as B
    hm = g.material("moriah_house", rough=.95, own=True); old = B.block_mesh; B.block_mesh = B.plain_box; wall, dark = bpy.data.materials.new("w"), bpy.data.materials.new("d")
    for i in range(3):
        o = house(80 + i, wall, dark); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update(); p, n, _, mi = tl.arrays(o); n = np.repeat(np.cross(p[1::3] - p[::3], p[2::3] - p[::3]), 3, 0); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; k = np.repeat(mi, 3); c = np.where(k[:, None] == 0, np.where(n[:, 2:3] > .6, np.array([.40, .315, .215]), np.array([.41, .345, .255])), np.array([.05, .036, .025])) * (1 - .25 * smooth(1.2, -.5, p[:, 2:3])); p, n, _, c, ix = tl.weld(p, n, np.zeros((len(p), 2)), c); me = g.mesh(f"house_{i}", p, n, None, ix, hm, col=c); q = st[i::3]; X, Y = q[:, 0], q[:, 1]; rot = np.zeros((len(q), 3)); rot[:, 2] = q[:, 2]; Z = np.minimum.reduce([H(X + a, Y + b) for a in (-6, 6) for b in (-5, 5)]) + .3; g.node(f"house_{i}", me, "env.moriah", "house", (np.stack([X, Z, -Y], 1), tl.model_quat(rot), np.ones((len(q), 3)))); bpy.context.scene.collection.objects.unlink(o)
    B.block_mesh = old; g.save(tl.PUBLIC / f"{NAME}.glb"); print("land", start, "instanced", g.tris - start)


SHOTS = {"air": ((-84, 50, 122), (0, 10, 6), 26, "day"), "gate": ((16, 3.6, 95), (0, 13, 10), 22, "day"), "olives": ((40, 26, 60), (60, -30, 900), 26, "day"), "outside": ((-40, 1.5, 190), (0, 7, 100), 26, "day"), "south": ((-58, 40, 40), (-520, -60, 180), 26, "day"), "sea": ((-24, 3.9, 50), (-36, 2.4, 38), 24, "day"), "dusk": ((-84, 40, 150), (0, 12, 0), 26, "dusk")}


def shots(names, w=800, h=500, spp=32, out=None):
    core.reset(); import materials as MM, build_masonry as B
    core.load_asset(NAME); have = (core.ASSETS / "masonry.blend").exists()
    if have: core.load_asset("masonry", material=MM.get)
    core.load_model("temple", skip=set(B.REPLACES) if have else (), material=MM.get)
    for nm in names: p, t, lens, time = SHOTS[nm]; core.camera(p, t, lens); sky.apply(time, "temple"); core.render(core.SHOTS / f"{NAME}_{nm}.png", w, h, spp)


if __name__ == "__main__":
    a = sys.argv[1:] or ["build", "web"]
    if "build" in a: build()
    if "draft" in a: web()
    elif "web" in a:
        with tl.turn(): web()
    if "shots" in a:
        with tl.turn(): shots(a[a.index("shots") + 1].split(","))
