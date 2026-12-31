"""env_sinai: the plain of er-Raha below Ras Safsafa and Jebel Musa, as a setting for the Tabernacle.

The site of Sinai is not known. This is the traditional place, used only as a setting. The skyline is measured (SRTM);
rock joints, gullies below 30 m and everything on the ground are dressing.

  python build_env_sinai.py [build] [web] [shots name,name]
"""
import json, math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, numpy as np
import core, sky, terrain_lib as tl
from terrain_lib import fbm, gnoise, cells, smooth, lerp

NAME = "env_sinai"; LAT, LON = 28.5655, 33.9560; M = 1 / core.CUBIT
FLAT, BLEND = 235.0, 900.0
NOTES = ("Setting only: the site of Sinai is unknown; this is the traditional plain of er-Raha below Ras Safsafa and Jebel Musa. "
         "Rock colours come from a Landsat 8 picture of June 2016 with haze and slope shading removed. Skyline from SRTM elevation, true north and true scale (1 cubit = 0.445 m). The floor is levelled within 235 cubits of the court. "
         "Call sky.apply() after loading; the far mountains need a camera clip_end of 80000.")
rng = np.random.default_rng(11)


# ---- heights -------------------------------------------------------------------------------
def make_relief():
    """Fine height grid for the 10 km around the camp: measured relief, cut by drainage, broken along granite joints."""
    cache = core.WORK / "sinai_relief.npz"; R = tl.Relief(["N28E033", "N28E034"], LAT, LON); z0 = float(np.median(R(*(np.random.default_rng(1).uniform(-200, 200, (2, 400))))))
    half, n = 5200 * M, 1601
    if cache.exists(): z = np.load(cache)["z"]
    else:
        X, Y = tl.Patch.coords(half, n); z = R(X, Y); cell = 2 * half / (n - 1); gx, gy = np.gradient(z, cell); s = np.hypot(gx, gy); rough = smooth(.12, .5, s)
        w = z + rough * (fbm(X / 260, Y / 260, 5, 5, ridged=True) - .2) * 26; e = tl.erode(w, cell, steps=45, k=.045, talus=1.5); d = e - z; d -= tl.blur(d, 7) * .85; z = (z + d * rough).astype(np.float32); np.savez_compressed(cache, z=z)
    return R, tl.Patch(z, half), z0


R, P, Z0 = None, None, 0.0


def rockness(X, Y, z=None):
    """Bare rock where the measured land is steep. Beyond the fine grid the slope comes from the raw elevation."""
    m = np.maximum(np.abs(X), np.abs(Y)); inside = smooth(5100 * M, 4600 * M, m); gx, gy = tl.slope_of(P, X, Y, 22.0); s = np.hypot(gx, gy)
    if (inside < 1).any(): gx, gy = tl.slope_of(R, X, Y, 60.0); s = s * inside + np.hypot(gx, gy) * 1.15 * (1 - inside)
    return smooth(.34, .72, s + .10 * gnoise(X / 70, Y / 70, 3)), s


SEEN, SOFT, PLAIN = None, None, np.array([.27, .19, .14], np.float32)
def seen(X, Y):
    """Colour of the land from orbit (Landsat 8, June 2016). Sharp on rock; on the plain only broad tints are kept, because the
    present town and roads stand there. Returns rock colour, and the plain's tint relative to its mean."""
    global SEEN, SOFT
    if SEEN is None: SEEN = tl.observed_colour("LC08_L1TP_175040_20160617_20170323_01_T1", R, LAT, LON, 15400 * M, 2050, core.WORK / "sinai_seen.npz"); SOFT = [tl.Patch(tl.blur(p.z, 14), p.half) for p in SEEN]
    h = 15350 * M; x, y = np.clip(X, -h, h), np.clip(Y, -h, h); a = np.stack([p(x, y) for p in SEEN], -1); b = np.stack([p(x, y) for p in SOFT], -1); a = np.clip(a, b * .45, b * 1.9); k = smooth(280, 1000, np.hypot(X, Y))[..., None]; return np.clip(a * 1.15, .02, .6).astype(np.float32), (1 + (np.clip(b / PLAIN, .6, 1.45) - 1) * k).astype(np.float32)


def washes(X, Y):
    """Braided dry channels across the plain: pale sand between darker, varnished gravel."""
    u, v = X / 95 + fbm(X / 170, Y / 170, 3, 141) * 1.5, Y / 150 + fbm(X / 170, Y / 170, 3, 142) * 1.5; a = np.abs(fbm(u, v, 3, 143)); b = np.abs(fbm(u * 2.7 + 9, v * 2.7, 3, 144)); return np.maximum(smooth(.085, .015, a), .7 * smooth(.06, .01, b)) * smooth(90, 330, np.hypot(X, Y))


def macro(X, Y):
    """Ground height without the finest relief, zero at the court."""
    r = np.hypot(X, Y); t = smooth(4600 * M, 5100 * M, np.maximum(np.abs(X), np.abs(Y))); z = np.where(t < 1, P(np.clip(X, -P.half * .999, P.half * .999), np.clip(Y, -P.half * .999, P.half * .999)), 0) * (1 - t) + R(X, Y) * t - Z0
    k = smooth(FLAT, BLEND, r); wash = fbm(X / 85, Y / 60, 4, 21) * .5 * smooth(FLAT * .8, FLAT * 1.6, r); return z * k + wash


def joints(X, Y, rock):
    """Weathered granite: rounded towers between clefts, at three sizes, stretched along the regional joint sets."""
    a = math.radians(28); u, v = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a); wx, wy = fbm(X / 150, Y / 150, 3, 31) * 60, fbm(X / 150, Y / 150, 3, 37) * 60; out = np.zeros(X.shape, np.float32); cleft = np.zeros(X.shape, np.float32)
    for size, amp, seed in ((150, 34, 41), (52, 15, 43), (17, 5.0, 47)):
        d1, d2, cid = cells((u + wx) / size, (v + wy) / (size * 1.7), seed); gap = smooth(.0, .20, d2 - d1); out += amp * ((cid - .5) * .9 + .55 * (1 - d1 * d1 * 1.4)) * gap - amp * .55 * (1 - gap); cleft += (1 - gap) * (.5 if size > 60 else .3)
    k = smooth(5100 * M, 4600 * M, np.maximum(np.abs(X), np.abs(Y))); return out * rock * k, np.clip(cleft, 0, 1) * rock * k


def full(X, Y):
    rock, s = rockness(X, Y); j, cl = joints(X, Y, rock); z = macro(X, Y) + j; scree = smooth(.15, .4, s) * (1 - rock); z += scree * fbm(X / 9, Y / 9, 4, 51) * 1.6; return z, rock, s, cl, scree


# ---- court ground --------------------------------------------------------------------------
PATHS = [((1, -88), (0, -50), 2.6), ((0, -50), (-5.6, -36), 2.2), ((0, -50), (-7.5, -30), 1.8), ((-5.6, -36), (-5.2, -14), 1.8), ((-5.2, -14), (-1.5, -7.6), 1.4), ((-1.5, -7.6), (0, -1.2), 1.7), ((5.2, -35), (5.5, -24), 1.5), ((5.5, -24), (.5, -8), 1.5), ((-8.9, -27), (-13, -30), 1.6)]


def seg(X, Y, a, b):
    ax, ay = a; dx, dy = b[0] - ax, b[1] - ay; t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy), 0, 1); return np.hypot(X - ax - t * dx, Y - ay - t * dy), t


def trampled(X, Y):
    """0..1 where feet pass most: the gate, round the altar, to the laver and the tent door. Blender axes, x north, y west."""
    f = np.zeros(np.shape(X), np.float32); w = gnoise(X / 3.1, Y / 3.1, 61) * .7
    for a, b, wd in PATHS: d, _ = seg(X, Y, a, b); f = np.maximum(f, smooth(wd * 1.7, wd * .3, d + w))
    box = lambda cx, cy, hx, hy: np.hypot(np.maximum(np.abs(X - cx) - hx, 0), np.maximum(np.abs(Y - cy) - hy, 0))
    f = np.maximum(f, smooth(4.2, .8, box(0, -27, 3, 4.2) + w)); f = np.maximum(f, .9 * smooth(3, .5, np.abs(np.hypot(X + 1.5, Y + 10) - 1.6) + w * .6)); f = np.maximum(f, .8 * smooth(3.5, .5, box(0, -52, 9, 1.5) + w))
    return f


def drift(X, Y):
    """Sand banked against the foot of the hangings and the tent, more on the lee (south-east) side, and broken where feet pass."""
    dx, dy = np.abs(np.abs(X) - 24.75), np.abs(np.abs(Y) - 49.75); inx, iny = np.abs(X) < 26.5, np.abs(Y) < 51.5; d = np.minimum(np.where(iny, dx, 99), np.where(inx, dy, 99)); gate = smooth(8.5, 11.5, np.abs(X)) + smooth(-46, -40, Y); n = .5 + .5 * fbm(X / 5.3, Y / 5.3, 3, 71)
    lee = .65 + .35 * np.sign(np.where(dx < dy, -X, -Y) * 1.0) * .5 + .17; z = np.exp(-(d / (.45 + .9 * n)) ** 1.3) * .24 * (.25 + n) * lee * np.clip(gate, 0, 1)
    tx = np.maximum(np.abs(X) - 5.75, 0); ty = np.maximum(np.abs(Y - 15.6) - 15.9, 0); t = np.hypot(tx, ty); out = (tx > 0) | (Y > 31); return z + np.where(out, np.exp(-(t / (.3 + .7 * n)) ** 1.3) * .13 * (.2 + n), 0)


def footprints(n=2600):
    """Sandalled steps along the paths, both ways: position, heading, side."""
    out = []; g = np.random.default_rng(5); L = np.array([math.dist(a, b) for a, b, _ in PATHS]); k = np.array([1.6, 1.4, 1, 1, 1, 1, .8, .8, .8]) * L
    while len(out) < n:
        i = g.choice(len(PATHS), p=k / k.sum()); a, b, w = PATHS[i]; (ax, ay), (bx, by) = (a, b) if g.random() < .5 else (b, a); h = math.atan2(by - ay, bx - ax); off = g.normal(0, w * .55); t, side = g.uniform(0, 1.4), 1; ex = L[i]
        while t < ex:
            out.append((ax + math.cos(h) * t - math.sin(h) * (off + side * .17), ay + math.sin(h) * t + math.cos(h) * (off + side * .17), h + side * .12 + g.normal(0, .06), g.uniform(.5, 1))); t += g.normal(1.45, .12); side = -side
    for _ in range(900):  # round the altar and laver, in no order
        a = g.uniform(0, 6.28); c, r = ((0, -27), g.uniform(4.2, 6.5)) if g.random() < .7 else ((-1.5, -10), g.uniform(1.4, 3)); out.append((c[0] + math.cos(a) * r, c[1] + math.sin(a) * r, a + g.choice([1.57, -1.57]) + g.normal(0, .5), g.uniform(.5, 1)))
    return np.array(out)


def road(X, Y):
    """The way out of the gate through the camp, 0..1."""
    return .55 * smooth(3.5, .6, np.abs(np.where(Y < -74, X - 3 * np.sin(Y / 31), 99)) + gnoise(X / 4, Y / 4, 97)) * smooth(-420, -300, Y)


def join_road(me):
    """Let the trodden ground before the gate run over into the road outside. Without it the path ends in a straight line where the fine ground stops. Safe to repeat, also on a saved scene."""
    n = len(me.vertices); q = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", q); X, Y = q.reshape(-1, 3)[:, :2].T; k = smooth(-57, -73.5, Y); far = np.minimum(Y, -74.01); d = trampled(X, Y) * (1 - k) + road(X - 3 * np.sin(Y / 31) + 3 * np.sin(far / 31), far) * k
    me.attributes["dust"].data.foreach_set("value", d.astype(np.float32)); me.update()


def join_ground(me, land):
    """The trodden path goes on over the join of the fine ground round the court and the land outside. The land's own points at the join had no path, so it stopped at a line there. Safe to repeat."""
    if land.get("joined"): return
    n = len(land.vertices); q = np.empty(n * 3, np.float32); land.vertices.foreach_get("co", q); X, Y = q.reshape(-1, 3)[:, :2].T.copy(); q[2::3] -= .035 * ((np.abs(X) < 31.6) & (Y > -73.6) & (Y < 55.6)); land.vertices.foreach_set("co", q); land["joined"] = True  # its cut edge goes under the fine ground, whose own edge goes under the land: they cross and leave no gap
    at = (np.abs(X) < 32) & (Y >= -74) & (Y < -55); x, y = X[at], Y[at]; k = smooth(-57, -73.5, y); a = land.attributes["dust"].data; d = np.empty(n, np.float32); a.foreach_get("value", d)
    d[at] = trampled(x, y) * (1 - k) + road(x - 3 * np.sin(y / 31) + 3 * np.sin(-74.01 / 31), np.full_like(y, -74.01)) * k; a.foreach_set("value", d)
    f = me.attributes["fine"].data; e = np.empty(len(f), np.float32); f.foreach_get("value", e); f.foreach_set("value", np.maximum(e, 1)); land.update(); me.update()  # full relief up to the join, as on the land


def court_height(X, Y, step=None):
    z = fbm(X / 16, Y / 16, 4, 81) * .06 + drift(X, Y); t = trampled(X, Y); z -= t * .035; z += gnoise(X / .7, Y / .7, 83) * .018 * t
    if step is not None:
        x0, y0 = X[0, 0], Y[0, 0]; pr = np.zeros(X.shape, np.float32); K = int(.6 / step)
        for x, y, h, d in footprints():
            i, j = int((x - x0) / step), int((y - y0) / step)
            if K < i < X.shape[0] - K and K < j < X.shape[1] - K:
                sl = (slice(i - K, i + K + 1), slice(j - K, j + K + 1)); dx, dy = X[sl] - x, Y[sl] - y; a, b = dx * math.cos(h) + dy * math.sin(h), -dx * math.sin(h) + dy * math.cos(h); wd = .115 + .025 * np.sin(a * 5 + .6)
                e = np.sqrt((a / .30) ** 2 + (b / wd) ** 2); old = pr[sl]; pr[sl] = np.where(e < 1.6, lerp(old, d * (-.034 * smooth(1.05, .8, e) - .012 * smooth(.35, .1, np.abs(a / .3 + .6)) * (e < 1) + .013 * np.exp(-((e - 1.2) / .16) ** 2)), smooth(1.6, 1.25, e)), old)
        z += pr
    return z


# ---- materials -----------------------------------------------------------------------------
def ground_material():
    """Gravelly wadi floor. Vertex attributes: rock, dust (trampled), sand (drift), scree, cleft, dyke, tone."""
    m = bpy.data.materials.new("sinai_ground"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = tl.Nodes(t); out = t.nodes.new("ShaderNodeOutputMaterial")
    pos = n("NewGeometry", out="Position"); s = n("SeparateXYZ", pos, out=None); flat = n("CombineXYZ", s.outputs[0], s.outputs[1], 0.0); A = {k: n.attr(k) for k in ("rock", "dust", "sand", "scree", "cleft", "dyke", "fine", "wash")}
    gd = lambda a: [tl.tex(a, "diff", True), tl.tex(a, "disp")]
    c1, h1 = tl.untiled(n, flat, 2.48 * M, gd("gravelly_sand"), 1.0); c2, h2 = tl.untiled(n, flat, 4.0 * M, gd("dry_ground_rocks"), 4.0); c3, h3 = tl.untiled(n, flat, 2.53 * M, gd("sandy_gravel_02"), 8.0)
    big = n.noise(flat, .021, 6, .6); mid = n.noise(flat, .23, 5, .6); patch = n("MapRange", n.math("ADD", n.math("MULTIPLY", big, .6), n.math("MULTIPLY", mid, .4)), .44, .58, 0.0, 1.0, interpolation_type="SMOOTHSTEP")
    c = n.mix(patch, c1, c2); h = n.mix(patch, h1, h2); soft = n.math("MAXIMUM", A["dust"], A["sand"], clamp=True); soft = n.math("MULTIPLY", soft, .92); c = n.mix(soft, c, c3); h = n.mix(soft, h, h3)
    grey = n("HueSaturation", inputs={"Saturation": .62, "Value": 1.12, "Color": c}); c = n.mix(1.0, grey, (1.02, .93, .84), "MULTIPLY"); c = n.mix(A["dust"], c, n.mix(.6, c, (.50, .395, .285))); c = n.mix(n.math("MULTIPLY", A["sand"], .7), c, (.45, .335, .215))
    c = n.mix(n.math("MULTIPLY", A["wash"], .7), c, (.47, .365, .25)); varnish = n.math("MULTIPLY", n("MapRange", n.noise(flat, .0061, 5, .6), .46, .60, 0.0, .5, interpolation_type="SMOOTHSTEP"), n.math("SUBTRACT", 1.0, A["wash"])); c = n.mix(varnish, c, n.mix(1.0, c, (.60, .54, .50), "MULTIPLY")); tone = n("MapRange", n.noise(flat, .0075, 7, .62), .3, .7, .84, 1.14); c = n.mix(1.0, c, n("CombineXYZ", tone, tone, tone), "MULTIPLY")
    # granite: two scans read at two sizes each, laid on by facing direction, in the red, tan and grey of the massif
    def box(asset, kind, size, col=False):
        warp = n.vmath("SCALE", n("TexNoise", inputs={"Vector": pos, "Scale": 1 / (size * 1.7), "Detail": 2.0}, out="Color")); warp.node.inputs["Scale"].default_value = size * .8; q = n.vmath("SCALE", n.vmath("ADD", pos, warp)); q.node.inputs["Scale"].default_value = 1 / size
        return n("TexImage", q, image=tl.tex(asset, kind, col), projection="BOX", projection_blend=.35)
    ra, rb, rc = box("marble_cliff_02", "diff", 58, True), box("marble_cliff_04", "diff", 235, True), box("rock_face_03", "diff", 14, True); ha, hb = box("marble_cliff_02", "disp", 58), box("marble_cliff_04", "disp", 235)
    lum = lambda q: n("RGBToBW", q); v = n.math("MULTIPLY", n.math("MULTIPLY", n("MapRange", lum(ra), .05, .42, .62, 1.35), n("MapRange", lum(rb), .1, .75, .7, 1.25)), n("MapRange", lum(rc), .05, .35, .78, 1.2))
    g = n("Attribute", attribute_name="seen", out="Color"); g = n.mix(n("MapRange", n.noise(pos, .011, 6, .65), .5, .72, 0.0, .3), g, n.mix(1.0, g, (.72, .68, .72), "MULTIPLY")); g = n.mix(n.math("MULTIPLY", A["dyke"], .6), g, (.055, .046, .042)); g = n.mix(n.math("MULTIPLY", A["cleft"], .45), g, n.mix(1.0, g, (.42, .40, .40), "MULTIPLY"))
    c = n.mix(1.0, n.mix(1.0, c, (.75, .705, .68), "MULTIPLY"), n("Attribute", attribute_name="tint", out="Color"), "MULTIPLY"); vv = n("CombineXYZ", v, v, v); g = n.mix(1.0, g, vv, "MULTIPLY"); sc = n.mix(1.0, n.mix(.65, (.24, .165, .115), n("Attribute", attribute_name="seen", out="Color")), vv, "MULTIPLY"); c = n.mix(n.math("MULTIPLY", A["scree"], .8), c, sc); c = n.mix(A["rock"], c, g)
    bs = n("BsdfPrincipled", out=None); n.put(bs.inputs["Base Color"], c); bs.inputs["Roughness"].default_value = .95; bs.inputs["Specular IOR Level"].default_value = .22
    hh = n.math("MULTIPLY", h, n("MapRange", soft, 0.0, 1.0, .085, .035)); rh = n.math("ADD", n.math("MULTIPLY", ha, 5.0), n.math("MULTIPLY", hb, 16.0)); far = n("Mix", out=None); far.data_type = "FLOAT"; n.put(far.inputs[0], A["rock"]); n.put(far.inputs[2], n.math("MULTIPLY", hh, 1.0)); n.put(far.inputs[3], rh)
    b = n("Bump", out=0); b.node.inputs["Distance"].default_value = 1.0; b.node.inputs["Strength"].default_value = .9; n.put(b.node.inputs["Height"], far.outputs[0]); n.put(bs.inputs["Normal"], b)
    air = n("Group", out=None, node_tree=sky.air_group()); n.put(air.inputs[0], bs.outputs[0]); t.links.new(air.outputs[0], out.inputs[0])
    d = n("Displacement", inputs={"Height": n.math("MULTIPLY", n.math("SUBTRACT", h, .5), n.math("MULTIPLY", n("MapRange", soft, 0.0, 1.0, .085, .035), A["fine"])), "Midlevel": 0.0, "Scale": 1.0}); t.links.new(d, out.inputs["Displacement"]); m.displacement_method = "BOTH"; return m


def dykes(X, Y):
    """Dark dykes: long straight walls of basalt that cross these mountains in parallel swarms."""
    d = np.zeros(X.shape, np.float32); g = np.random.default_rng(23); w = fbm(X / 500, Y / 500, 3, 91) * 45
    for i in range(26): a = math.radians(g.normal(48, 9)); c = g.uniform(-9000, 9000); wd = g.uniform(4, 13); d = np.maximum(d, smooth(wd, wd * .5, np.abs(X * math.cos(a) + Y * math.sin(a) + w - c)) * smooth(-.25, .1, gnoise(X / 700 + i, Y / 700, 93 + i)))
    return d


# ---- scans for scattering ------------------------------------------------------------------
def reduce_to(o, faces):
    k = faces / max(1, len(o.data.polygons))
    if k < 1:
        tl.close_seams(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = k; c = bpy.context.scene.collection; c.objects.link(o); dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); c.objects.unlink(o); o.modifiers.clear(); o.data = me
    return o


def unit(o, sink=0.12, ground=True):
    """Centre a stone, scale its longest side to 1 and lower it so `sink` of its height is under the surface."""
    P_ = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", P_); P_ = P_.reshape(-1, 3); lo, hi = P_.min(0), P_.max(0); L = (hi - lo).max(); P_ = (P_ - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] + (hi[2] - lo[2]) * sink]) / L; o.data.vertices.foreach_set("co", P_.astype(np.float32).ravel()); o.data.update(); return o


def stone_material(m, tint, sat=.8, dust=.45):
    """Warm the scan's own colours towards the local granite, vary each stone, and dust its foot and top."""
    t = m.node_tree; n = tl.Nodes(t); bs = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED"); sock = bs.inputs["Base Color"]; src = sock.links[0].from_socket if sock.links else sock.default_value[:]; rnd = n("ObjectInfo", out="Random")
    c = n("HueSaturation", inputs={"Saturation": sat, "Value": n("MapRange", rnd, 0.0, 1.0, .72, 1.3), "Color": src}); c = n.mix(n("MapRange", n.math("FRACT", n.math("MULTIPLY", rnd, 7.31)), 0.0, 1.0, .25, 1.0), c, tint, "MULTIPLY")
    z = n("SeparateXYZ", n("TexCoord", out="Object"), out=2); up = n("SeparateXYZ", n("NewGeometry", out="Normal"), out=2); foot = n("MapRange", z, .0, .10, 1.0, 0.0); f = n.math("MAXIMUM", foot, n("MapRange", up, .55, 1.0, 0.0, .5)); c = n.mix(n.math("MULTIPLY", f, dust), c, (.40, .30, .20)); n.put(sock, c)
    out = next(q for q in t.nodes if q.type == "OUTPUT_MATERIAL"); air = n("Group", out=None, node_tree=sky.air_group()); n.put(air.inputs[0], bs.outputs[0]); t.links.new(air.outputs[0], out.inputs[0]); return m


def plant_material(m, sat, val, tint=(1, 1, 1)):
    t = m.node_tree; n = tl.Nodes(t); bs = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED"); sock = bs.inputs["Base Color"]
    if sock.links: rnd = n("ObjectInfo", out="Random"); c = n("HueSaturation", inputs={"Saturation": sat, "Value": n("MapRange", rnd, 0.0, 1.0, val * .8, val * 1.2), "Color": sock.links[0].from_socket}); n.put(sock, n.mix(1.0, c, tint, "MULTIPLY"))
    out = next(q for q in t.nodes if q.type == "OUTPUT_MATERIAL"); src = out.inputs[0].links[0].from_socket; air = n("Group", out=None, node_tree=sky.air_group()); n.put(air.inputs[0], src); t.links.new(air.outputs[0], out.inputs[0]); return m


def tilt(X, Y, h, r, amount=1.0):
    """Euler angles that seat a thing on the slope with a random turn."""
    from mathutils import Vector, Quaternion
    gx, gy = tl.slope_of(h, X, Y, 3.0); out = np.empty((len(X), 3), np.float32)
    for i in range(len(X)): q = Vector((-gx[i] * amount, -gy[i] * amount, 1)).to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), r[i]); out[i] = q.to_euler()
    return out


def tents():
    meta = json.loads((core.WORK / "tabernacle.json").read_text()); raw = (core.WORK / "tabernacle.bin").read_bytes(); r = next(r for r in meta["records"] if r["part"] == "tent"); m = np.frombuffer(raw, np.float32, r["matrices"][1], r["matrices"][0]).reshape(-1, 4, 4); return np.stack([m[:, 3, 0], -m[:, 3, 2]], 1)


def clear_of(X, Y, d_tent):
    """Keep things out of the court furniture, the tent and the camp's tents."""
    ok = ~((np.abs(X) < 6.2) & (Y > -.6) & (Y < 32)) & ~((np.abs(X) < 3.2) & (np.abs(Y + 27) < 3.2)) & ~((X < 0) & (X > -8.7) & (np.abs(Y + 27) < 1.8)) & (np.hypot(X + 1.5, Y + 10) > 1.2) & (np.hypot(X - 3.4, Y + 13) > .9)
    if d_tent:
        T = tents(); r = np.full(X.shape, 1e9)
        for x, y in T: r = np.minimum(r, np.hypot(X - x, Y - y))
        ok &= r > d_tent
    return ok


def build():
    global R, P, Z0
    core.reset(); R, P, Z0 = make_relief(); objs = []; mat = ground_material(); tag = lambda o, part: (o.__setitem__("component", "env.sinai"), o.__setitem__("part", part), o.__setitem__("layer", 0), objs.append(o))
    # court and gate apron: fine mesh, true relief, fades into the ring mesh at its edge
    st = .10; x, y = np.arange(-32, 32 + st, st), np.arange(-74, 56 + st, st); X, Y = np.meshgrid(x, y, indexing="ij"); X, Y = X.astype(np.float32), Y.astype(np.float32); edge = np.minimum(32 - np.abs(X), np.minimum(Y + 74, 56 - Y)); k = smooth(0, 5, edge)
    Z = court_height(X, Y, st) * k + coarse(X, Y) * (1 - k) - .05 * smooth(1.2, 0, edge); me = tl.grid_mesh("court_ground", X, Y, Z)
    dr, tr = drift(X, Y), trampled(X, Y); at = lambda nm, v: tl.attribute(me, nm, v.ravel()); at("dust", tr); at("sand", np.clip(dr / .09, 0, 1)); at("fine", .25 + .75 * k); tl.attribute(me, "tint", np.ones((X.size, 3), np.float32))
    join_road(me); me.materials.append(mat); tag(bpy.data.objects.new("court_ground", me), "ground")
    # everything else: rings from the court to the skyline
    H = lambda X, Y: macro(X, Y) + joints(X, Y, rockness(X, Y)[0])[0]; rr = tl.polar_radii(H, 24, 15000 * M, 580); naz = 1600; az = np.linspace(0, 2 * np.pi, naz, endpoint=False)
    rows = []
    for a in np.array_split(np.arange(len(rr)), 12): RR, AA = np.meshgrid(rr[a], az, indexing="ij"); X, Y = RR * np.sin(AA), RR * np.cos(AA); z, rock, s, cl, sc = full(X, Y); rows.append([X, Y, z + coarse(X, Y) * smooth(FLAT * 1.5, FLAT, RR), rock, sc, cl, dykes(X, Y) * rock, np.clip(1 - rock, 0, 1) * smooth(400, 100, RR), washes(X, Y) * (1 - rock), *np.moveaxis(np.concatenate(seen(X, Y), -1), -1, 0)])
    X, Y, Z, rock, sc, cl, dy, fine, wa, *se = (np.concatenate([q[i] for q in rows]).astype(np.float32) for i in range(15)); del rows; me = tl.grid_mesh("land", X, Y, Z, wrap=True); inside = (np.abs(X) < 31) & (Y > -73) & (Y < 55)
    f = np.empty(len(me.polygons) * 4, np.int32); me.loops.foreach_get("vertex_index", f); keep = ~inside.ravel()[f.reshape(-1, 4)].all(1); co = np.stack([X, Y, Z], -1).reshape(-1, 3); old = me; me = tl.poly_mesh("land", co, f.reshape(-1, 4)[keep][:, ::-1]); bpy.data.meshes.remove(old)
    for nm, v in (("rock", rock), ("scree", sc), ("cleft", cl), ("dyke", dy), ("fine", fine), ("wash", wa), ("seen", np.stack(se[:3], -1).reshape(-1, 3)), ("tint", np.stack(se[3:], -1).reshape(-1, 3))): tl.attribute(me, nm, v if v.shape[-1] == 3 else v.ravel())
    tl.attribute(me, "dust", road(X, Y).ravel()); me.materials.append(mat); tag(bpy.data.objects.new("land", me), "land")
    ground = lambda X, Y: np.where((np.abs(X) < 30) & (Y > -72) & (Y < 54), court_height(X, Y), full(X, Y)[0] + coarse(X, Y) * smooth(FLAT * 1.5, FLAT, np.hypot(X, Y)))
    # stones: many small, few large, thinned where feet pass
    small = [unit(reduce_to(o, 260), .30) for a in ("namaqualand_stones_01", "namaqualand_rocks_01") for o in tl.import_gltf(a)]; big = [unit(reduce_to(o, 6000), .16) for a in ("namaqualand_boulder_03", "namaqualand_boulder_04", "namaqualand_boulder_05", "namaqualand_boulder_06", "namaqualand_boulders_01") for o in tl.import_gltf(a)]
    for m in {s.material for o in small + big for s in o.material_slots}: stone_material(m, (.86, .62, .46), .75)
    def lay(name, srcs, X, Y, size, part, flatten=(.7, 1.0), seat=.8, extra=0.0):
        n = len(X); g = np.random.default_rng(len(name) * 7 + n); Zp = ground(X, Y) + extra; rot = tilt(X, Y, ground, g.uniform(0, 6.28, n), seat); rot[:, 0] += g.normal(0, .12, n); sc_ = np.stack([size, size * g.uniform(.8, 1.15, n), size * g.uniform(*flatten, n)], 1); tag(tl.scatter(name, np.stack([X, Y, Zp], 1), rot, sc_, g.integers(0, len(srcs), n), srcs), part); print(name, n)
    pw = lambda n, a, b, e: (a ** (1 - e) + rng.random(n) * (b ** (1 - e) - a ** (1 - e))) ** (1 / (1 - e))  # power-law sizes, in metres
    n = 95000; X, Y = rng.uniform(-31, 31, n), rng.uniform(-73, 55, n); q = rng.random(n); keep = clear_of(X, Y, 0) & (q > trampled(X, Y) * .9) & (q > np.clip(drift(X, Y) / .1, 0, .96)) & (rng.random(n) < .35 + .65 * smooth(-.2, .4, fbm(X / 7, Y / 7, 3, 101))); X, Y = X[keep], Y[keep]; lay("pebbles", small, X, Y, pw(len(X), .012, .085, 2.9) * M, "pebble", (.55, 1.0))
    n = 150000; r = np.exp(rng.uniform(math.log(28), math.log(420), n)); a = rng.uniform(0, 2 * np.pi, n); X, Y = r * np.sin(a), r * np.cos(a); keep = ~((np.abs(X) < 30.5) & (Y > -72) & (Y < 54)) & clear_of(X, Y, 2.6) & (rng.random(n) < .3 + .7 * smooth(-.2, .4, fbm(X / 16, Y / 16, 3, 103))); X, Y, r = X[keep], Y[keep], r[keep]; lay("gravel", small, X, Y, pw(len(X), .02, .16, 2.6) * M * (1 + r / 260), "pebble", (.55, 1.0))
    n = 60000; r = np.exp(rng.uniform(math.log(70), math.log(3600), n)); a = rng.uniform(0, 2 * np.pi, n); X, Y = r * np.sin(a), r * np.cos(a); _, rock, s, cl, sc = full(X, Y); keep = clear_of(X, Y, 5.5) & (rng.random(n) < np.where(r < 260, .018, .05 + .75 * sc + .25 * cl) * (.3 + .7 * smooth(-.1, .3, fbm(X / 40, Y / 40, 3, 107)))); X, Y, r = X[keep], Y[keep], r[keep]; size = pw(len(X), .28, 5.5, 2.3); size = np.where(r < 260, np.minimum(size, .9), size); lay("boulders", big, X, Y, size * M, "boulder", (.65, 1.05), .7)
    # desert scrub: low, grey-brown, widely spaced, thicker along the wash lines
    sh = tl.import_gltf("shrub_02") + [o for o in tl.import_gltf("wild_rooibos_bush")][:4]; hs = []
    for o in sh: unit(o, .02); hs.append(o)
    for m in {s.material for o in sh for s in o.material_slots}: plant_material(m, .55, .95, (1.0, .93, .80))
    n = 5200; r = np.exp(rng.uniform(math.log(62), math.log(2300), n)); a = rng.uniform(0, 2 * np.pi, n); X, Y = r * np.sin(a), r * np.cos(a); _, rock, s, cl, sc = full(X, Y); wash = smooth(.05, .35, -fbm(X / 85, Y / 60, 4, 21)); keep = clear_of(X, Y, 6) & (rock < .3) & (rng.random(n) < .10 + .5 * wash) & ((r > 180) | (rng.random(n) < .25)); X, Y = X[keep], Y[keep]; lay("scrub", hs, X, Y, rng.uniform(.45, 1.35, len(X)) * M, "shrub", (.7, 1.0), .3)
    # a few umbrella acacias where the wash gathers
    tree = tl.import_gltf("tree_small_02"); T = []
    for o in tree: T.append(unit(thin_leaves(o, .11, 2.1), .01))
    for m in {s.material for o in T for s in o.material_slots}: plant_material(m, .60, .85, (1.0, .92, .72))
    pts = np.array([(210, 150), (262, -96), (-205, 215), (-330, -120), (340, 260), (-150, -345), (120, 420), (-420, 330), (505, -210), (90, -560), (-610, 60), (640, 380), (-260, 640), (-700, -420)], float); X, Y = pts.T + rng.normal(0, 14, (2, len(pts))); lay("acacia", T, X, Y, rng.uniform(4.6, 7.4, len(X)) * M, "tree", (.62, .74), .1)
    tl.finish(NAME, objs, [], NOTES); print("saved", (core.ASSETS / f"{NAME}.blend").stat().st_size / 1e6, "MB"); return objs


def coarse(X, Y): return fbm(X / 16, Y / 16, 4, 81) * .06


def thin_leaves(o, keep, grow, wood=60000):
    """Drop most separate leaf faces and enlarge the rest about their own centre, so far trees stay light."""
    me = o.data; leaf = {i for i, m in enumerate(me.materials) if "leaves" in m.name}; mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi); lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_start", ls)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); par = np.arange(len(co)); T = np.stack([vi[ls], vi[ls + 1], vi[ls + 2]], 1)
    lf = np.isin(mi, list(leaf)); E = np.concatenate([T[lf][:, :2], T[lf][:, 1:]])
    for _ in range(60):
        a, b = par[E[:, 0]], par[E[:, 1]]; m = np.minimum(a, b); q = par.copy(); np.minimum.at(q, a, m); np.minimum.at(q, b, m); q = q[q]
        if (q == par).all(): break
        par = q
    g = np.random.default_rng(3); pick = g.random(len(co)) < keep; kf = ~lf | pick[par[T[:, 0]]]; cnt = np.bincount(par, minlength=len(co)).clip(1); cen = np.stack([np.bincount(par, co[:, i], len(co)) / cnt for i in range(3)], 1)[par]; isleaf = np.zeros(len(co), bool); isleaf[T[lf].ravel()] = True; co = np.where(isleaf[:, None], cen + (co - cen) * grow, co)
    T, L, mm = T[kf], np.stack([ls, ls + 1, ls + 2], 1)[kf], mi[kf]
    def part(k, nm):
        used, inv = np.unique(T[k], return_inverse=True); q = tl.poly_mesh(me.name + nm, co[used], inv.reshape(-1, 3)); q.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[L[k].ravel()].ravel())
        for m in me.materials: q.materials.append(m)
        q.polygons.foreach_set("material_index", mm[k].astype(np.int32)); return q
    import bmesh
    isl = np.isin(mm, list(leaf)); w = bpy.data.objects.new("wood", part(~isl, "_wood"))
    if (~isl).sum() > wood: reduce_to(w, wood)  # limbs of trees that stand well away
    b = bmesh.new(); b.from_mesh(w.data); b.from_mesh(part(isl, "_leaf")); new = bpy.data.meshes.new(me.name + "_thin"); b.to_mesh(new); b.free()
    for m in me.materials: new.materials.append(m)
    bpy.data.objects.remove(w); o.data = new; print("leaves", lf.sum(), "faces kept", len(new.polygons)); return o


def web():
    """public/assets/env_sinai.glb: land to the skyline, stones, scrub and trees as instances."""
    global R, P, Z0
    core.reset(); R, P, Z0 = make_relief(); lum = lambda c: c @ np.array([.2126, .7152, .0722], np.float32)
    def H(X, Y): r = np.hypot(X, Y); f = full(X, Y); c = (np.abs(X) < 30) & (Y > -72) & (Y < 54); return np.where(c, court_height(X, Y), f[0] + coarse(X, Y) * smooth(FLAT * 1.5, FLAT, r)).astype(np.float32)
    def colour(X, Y):
        z, rock, s, cl, sc = full(X, Y); r = np.hypot(X, Y); inc = (np.abs(X) < 30) & (Y > -72) & (Y < 54); tr = np.where(inc, trampled(X, Y), .55 * smooth(3.5, .6, np.abs(np.where(Y < -74, X - 3 * np.sin(Y / 31), 99)) + gnoise(X / 4, Y / 4, 97)) * smooth(-420, -300, Y)); sd = np.where(inc, np.clip(drift(X, Y) / .09, 0, 1), 0)
        q = lambda a, S_: tl.sample(a, "diff", X, Y, S_ * M); mx = lambda t, a, b: a + (b - a) * (t if np.ndim(t) == 3 else np.asarray(t)[..., None]); patch = smooth(-.12, .16, .6 * fbm(X / 48, Y / 48, 5, 121) + .4 * fbm(X / 4.3, Y / 4.3, 4, 122)); c = mx(patch, q("gravelly_sand", 2.48), q("dry_ground_rocks", 4.0)); c = mx(np.maximum(tr, sd) * .92, c, q("sandy_gravel_02", 2.53)); g = lum(c)[..., None]; c = (g + (c - g) * .62) * 1.12 * np.array([1.02, .93, .84]); c = mx(tr * .5, c, np.array([.50, .395, .285])); c = mx(sd * .7, c, np.array([.45, .335, .215])); wa = washes(X, Y); c = mx(wa * .7, c, np.array([.47, .365, .25])); c = c * (1 - (.5 * smooth(-.08, .22, fbm(X / 164, Y / 164, 5, 145)) * (1 - wa))[..., None] * np.array([.40, .46, .50])); c = c * np.clip(1 + .3 * fbm(X / 133, Y / 133, 6, 123), .84, 1.14)[..., None]
        st = lambda a, S_: (lambda v: v / max(1e-4, float(np.median(v))))(lum(tl.sample(a, "diff", X + z * .7, Y + z * .5, S_))); v = np.clip(st("marble_cliff_02", 58), .6, 1.4) * np.clip(st("marble_cliff_04", 235), .7, 1.3); k, tint = seen(X, Y); c = c * np.array([.75, .705, .68]) * tint; base = k; k = k * (1 - (.3 * smooth(.02, .3, fbm(X / 90, Y / 90, 5, 125)))[..., None] * np.array([.28, .32, .28])); k = mx(.6 * dykes(X, Y) * rock, k, np.array([.055, .046, .042])); k = k * (1 - (cl * .45)[..., None] * .59); w = v[..., None]; c = mx(sc * .8, c, mx(.65, np.array([.24, .165, .115]), base) * w); c = mx(rock, c, k * w); return c.astype(np.float32), np.where(inc, court_height(X, Y), z).astype(np.float32)
    Hm = lambda X, Y: macro(X, Y) + joints(X, Y, rockness(X, Y)[0])[0]; near = [(r, 48) for r in (.5, 2, 4, 7, 11)] + [(r, 96) for r in (15, 20, 26, 33, 42, 54, 70)] + [(r, 180) for r in (90, 115, 146, 184, 225)]; mid = list(tl.polar_radii(Hm, 260, 2600, 27, eyes=(4, 45))); far = list(tl.polar_radii(Hm, 2700, 15000 * M, 53, eyes=(4, 45))); rings = near + [(r, 360) for r in mid] + [(r, 620) for r in far]
    g = tl.web_land(NAME, "env.sinai", H, colour, rings, 2.0, haze=((.47, .54, .64), 60000 * M), near=260); start = g.tris; m = g.material("sinai_stone", rough=.95, own=True); g_ = np.random.default_rng(77); srcs = [unit(o, .22) for a in ("namaqualand_boulder_03", "namaqualand_boulder_05", "namaqualand_boulders_01") for o in tl.import_gltf(a)][:5]; pw = lambda n, a, b, e: (a ** (1 - e) + g_.random(n) * (b ** (1 - e) - a ** (1 - e))) ** (1 / (1 - e))
    def put(nm, mesh, X, Y, size, part, flat=(.65, 1.0)): n = len(X); rot = tilt(X, Y, H, g_.uniform(0, 6.28, n), .8 if part != "tree" else 0); g.node(nm, mesh, "env.sinai", part, (np.stack([X, H(X, Y), -Y], 1), tl.model_quat(rot), np.stack([size, size * g_.uniform(*flat, n), size * g_.uniform(.85, 1.15, n)], 1)))
    def ring(n, r0, r1, keep): r = np.exp(g_.uniform(math.log(r0), math.log(r1), n * 12)); a = g_.uniform(0, 2 * np.pi, n * 12); X, Y = r * np.sin(a), r * np.cos(a); k = keep(X, Y); return X[k][:n], Y[k][:n]
    for i, o in enumerate(srcs):
        p, n, c, t = tl.lite_stone(o, 64, (.98, .74, .56)); me = g.mesh(f"boulder_{i}", p, n, None, t.ravel(), m, col=c); X, Y = ring(52, 85, 2600, lambda X, Y: clear_of(X, Y, 5.5) & (g_.random(len(X)) < .03 + full(X, Y)[4])); put(f"boulder_{i}", me, X, Y, np.minimum(pw(len(X), .35, 5.0, 2.1) * M, np.hypot(X, Y) / 28), "boulder")
        p, n, c, t = tl.lite_stone(o, 20, (.98, .74, .56)); me = g.mesh(f"pebble_{i}", p, n, None, t.ravel(), m, col=c); X, Y = g_.uniform(-29, 29, 900), g_.uniform(-70, 52, 900); k = clear_of(X, Y, 0) & (g_.random(900) > trampled(X, Y)); put(f"pebble_{i}", me, X[k][:170], Y[k][:170], pw(min(170, k.sum()), .035, .13, 2.6) * M, "pebble")
    sh = [unit(o, .02) for o in tl.import_gltf("shrub_02")[:3]]; tr = [unit(thin_leaves(o, .30, 1.45), .01) for o in tl.import_gltf("tree_small_02")[:1]]; f = core.WORK / "sinai_cards.webp"; tl.card(sh + tr, f, 512, .6, (.98, .90, .74)); k = len(sh + tr); cm = g.material("sinai_plants", rough=1.0, map=g.image(f), double=True, cutoff=.42, own=True)
    for i in range(len(sh)): me = g.mesh(f"shrub_{i}", *(lambda a: (a[0], a[1], a[2], a[3].ravel()))(tl.card_mesh(i, k)), cm); X, Y = ring(150, 75, 1500, lambda X, Y: clear_of(X, Y, 6) & (rockness(X, Y)[0] < .3)); put(f"shrub_{i}", me, X, Y, g_.uniform(.6, 1.5, len(X)) * M, "shrub", (.8, 1.0))
    X, Y = np.array([(210, 150), (262, -96), (-205, 215), (-330, -120), (340, 260), (-150, -345), (120, 420), (-420, 330), (505, -210), (90, -560), (-610, 60), (640, 380), (-260, 640), (-700, -420)], float).T; me = g.mesh("acacia", *(lambda a: (a[0], a[1], a[2], a[3].ravel()))(tl.card_mesh(k - 1, k, 4)), cm); put("acacia", me, X, Y, g_.uniform(4.6, 7.4, len(X)) * M, "tree", (.8, .9)); g.save(tl.PUBLIC / f"{NAME}.glb"); print("land", start, "instanced", g.tris - start)


SHOTS = {  # name: position, target (model space), lens, time, width, height
    "eye": ((-14, 3.6, 41), (-2, 3.0, 8), 24, "day"), "south": ((-10, 3.6, 6), (60, 14, 62), 24, "day"), "air": ((-47, 30, 78), (0, 3, 2), 28, "day"), "feet": ((-3.5, 3.6, 45), (-1.5, 0, 39.5), 35, "day"), "far": ((-140, 4.2, 190), (0, 26, -40), 30, "day"), "dusk": ((14, 3.6, 40), (-10, 5, -10), 24, "dusk"), "safsafa": ((20, 3.6, -30), (-700, 200, 700), 28, "day")}


def shots(names, w=800, h=500, spp=32, load=True):
    if load: core.reset(); core.load_asset(NAME)
    import importlib; mats = importlib.import_module("materials")
    core.load_model("tabernacle", material=mats.get)
    for nm in names: p, t, lens, time = SHOTS[nm]; core.camera(p, t, lens); sky.apply(time, "tabernacle"); core.render(core.SHOTS / f"{NAME}_{nm}.png", w, h, spp)


if __name__ == "__main__":
    a = sys.argv[1:] or ["build", "web"]
    if "build" in a: build()
    if "draft" in a: web()
    elif "web" in a:
        with tl.turn(): web()
    if "shots" in a:
        with tl.turn(): shots(a[a.index("shots") + 1].split(","))
