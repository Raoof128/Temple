"""Library materials. `get(name)` returns the finished Cycles material; `python materials.py bake` writes the
process tiles (planishing, chisel, scratches) and the browser maps in public/assets/tex.

All lengths are cubits (1 cubit = 0.445 m); a Bump height of 0.001 means a thousandth of a cubit, about 0.45 mm.

Colour sources (linear Rec. 709):
  gold    (1.0000, 0.7099, 0.3148), edge tint (0.9408, 0.9636, 0.9099)   Adobe Standard Material metal table
  silver  (0.9868, 0.9830, 0.9667), edge tint (0.9929, 0.9961, 1.0000)   same table
          https://experienceleague.adobe.com/en/docs/substance-3d/general-knowledge/asm/metal-material-references
  copper  (0.932, 0.623, 0.522), brass (0.910, 0.778, 0.423)             https://physicallybased.info
  bronze  no published measurement was found for tin bronze, so the clean alloy is taken as 35% copper + 65% brass
          from the rows above: (0.918, 0.724, 0.458). The aged tones are matched by eye to museum bronzes.
"""
import json, math, pathlib, sys
import numpy as np
try: import bpy
except ImportError: bpy = None
HERE = pathlib.Path(__file__).resolve().parent; TEX = HERE / "work" / "textures"; LIB = TEX / "lib"; WEB = HERE.parent / "public" / "assets" / "tex"
CUBIT = 0.445
GOLD, GOLD_EDGE = (1.0, 0.7099, 0.3148), (0.9408, 0.9636, 0.9099)
SILVER, SILVER_EDGE = (0.9868, 0.9830, 0.9667), (0.9929, 0.9961, 1.0)
BRONZE, BRONZE_EDGE = (0.918, 0.724, 0.458), (0.99, 0.95, 0.80)
DUST = (0.34, 0.26, 0.175)
# Real width of each scan in metres, from the asset pages where stated, otherwise judged from the detail in it.
SCAN = {"rough_linen": .27, "hessian_380": .273, "Fabric032": .20, "Fabric016": .22, "Leather029": .45, "Leather023": .5, "leather_red_02": .6, "fabric_leather_02": .5,
        "teak_veneer": 1.0, "cherry_veneer": 1.0, "olive_veneer": 1.0, "rosewood_veneer_02": 1.0, "Wood092": .8, "bark_brown_02": 1.0, "burned_ground_01": 2.0, "coast_sand_01": 2.0,
        "worn_rock_natural_01": 2.0, "Travertine009": 1.6, "Metal048B": .6, "Metal007": .9, "Metal008": .9, "Metal058C": .7, "Metal047B": .6, "Metal049B": .6}
S2C = {k: v / CUBIT for k, v in SCAN.items()}
FILE = {"col": ("diff.jpg", "Color.jpg"), "nor": ("nor.jpg", "NormalGL.jpg"), "rough": ("rough.jpg", "Roughness.jpg"), "disp": ("disp.jpg", "Displacement.jpg"), "metal": ("metal.jpg", "Metalness.jpg")}


def scan(id, kind):
    for n in FILE[kind]:
        if (TEX / id / n).exists(): return TEX / id / n
    raise FileNotFoundError(f"{id} {kind}: run studio/fetch.py")


def _stats(id, kind="col"):
    """Mean linear colour of a scan, so tints land on their target. Cached."""
    f = LIB / "means.json"; d = json.loads(f.read_text()) if f.exists() else {}; k = f"{id}/{kind}"
    if k not in d:
        from PIL import Image
        a = np.asarray(Image.open(scan(id, kind)).convert("RGB").resize((256, 256)), np.float32) / 255
        if kind == "col": a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
        d[k] = [float(x) for x in a.reshape(-1, 3).mean(0)]; LIB.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(d, indent=1))
    return d[k]


# ------------------------------------------------------------------------------------------------ node helpers
class S:
    """A socket with arithmetic."""
    def __init__(s, g, k): s.g, s.k = g, k
    def __add__(s, o): return s.g.m("ADD", s, o)
    def __sub__(s, o): return s.g.m("SUBTRACT", s, o)
    def __mul__(s, o): return s.g.m("MULTIPLY", s, o)
    def __truediv__(s, o): return s.g.m("DIVIDE", s, o)
    def __radd__(s, o): return s.g.m("ADD", o, s)
    def __rsub__(s, o): return s.g.m("SUBTRACT", o, s)
    def __rmul__(s, o): return s.g.m("MULTIPLY", o, s)
    def __neg__(s): return s.g.m("MULTIPLY", s, -1)


class G:
    def __init__(s, name):
        m = bpy.data.materials.new(name); s.mat = m; m.use_nodes = True; s.t = m.node_tree; s.t.nodes.clear(); s.uvname = None; s.c = {}
    def put(s, sock, v):
        if v is None: return
        if isinstance(v, S): s.t.links.new(v.k, sock)
        elif hasattr(sock, "default_value"):
            if sock.type == "RGBA" and not np.isscalar(v) and len(v) == 3: v = (*v, 1)
            if sock.type == "RGBA" and np.isscalar(v): v = (v, v, v, 1)
            if sock.type == "VECTOR" and np.isscalar(v): v = (v, v, v)
            sock.default_value = v
    def node(s, kind, inputs=(), out=0, **props):
        n = s.t.nodes.new("ShaderNode" + kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (inputs.items() if isinstance(inputs, dict) else enumerate(inputs)): s.put(n.inputs[k], v)
        return n if out is None else S(s, n.outputs[out])
    def m(s, op, a, b=None, c=None, clamp=False): return s.node("Math", [a, b, c][: 1 + (b is not None) + (c is not None)], operation=op, use_clamp=clamp)
    def v(s, op, a, b=None, c=None, scale=None):
        n = s.node("VectorMath", [a, b, c][: 1 + (b is not None) + (c is not None)], None, operation=op)
        if scale is not None: s.put(n.inputs["Scale"], scale)
        return S(s, n.outputs["Value" if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else "Vector"])
    def xyz(s, x=0, y=0, z=0): return s.node("CombineXYZ", [x, y, z])
    def sep(s, v): n = s.node("SeparateXYZ", [v], None); return [S(s, o) for o in n.outputs]
    def step(s, x, lo, hi, a=0., b=1.): return s.node("MapRange", {"Value": x, "From Min": lo, "From Max": hi, "To Min": a, "To Max": b}, interpolation_type="SMOOTHSTEP")
    def lin(s, x, lo, hi, a=0., b=1.): return s.node("MapRange", {"Value": x, "From Min": lo, "From Max": hi, "To Min": a, "To Max": b})
    def mix(s, a, b, f, blend="MIX"):
        n = s.node("Mix", (), None, data_type="RGBA", blend_type=blend, clamp_factor=True); s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return S(s, n.outputs[2])
    def mixf(s, a, b, f): n = s.node("Mix", (), None, data_type="FLOAT"); s.put(n.inputs[0], f); s.put(n.inputs[2], a); s.put(n.inputs[3], b); return S(s, n.outputs[0])
    def mixv(s, a, b, f): n = s.node("Mix", (), None, data_type="VECTOR"); s.put(n.inputs[0], f); s.put(n.inputs[4], a); s.put(n.inputs[5], b); return S(s, n.outputs[1])
    def ramp(s, x, stops, interp="LINEAR"):
        n = s.node("ValToRGB", [x], None); r = n.color_ramp; r.interpolation = interp
        while len(r.elements) < len(stops): r.elements.new(0.5)
        for e, (p, c) in zip(r.elements, stops): e.position = p; e.color = (*(c if not np.isscalar(c) else (c, c, c)), 1)
        return S(s, n.outputs[0])
    def noise(s, vec, scale=1., detail=3., rough=.5, dist=0., out=0, w=None):
        n = s.node("TexNoise", (), None, noise_dimensions="4D" if w is not None else "3D")
        for k, v in {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist, **({"W": w} if w is not None else {})}.items(): s.put(n.inputs[k], v)
        return S(s, n.outputs[out])
    def white(s, x, y=0.): n = s.node("TexWhiteNoise", (), None, noise_dimensions="2D"); s.put(n.inputs["Vector"], s.xyz(x, y)); return S(s, n.outputs[0])
    def white3(s, x, y=0.): n = s.node("TexWhiteNoise", (), None, noise_dimensions="2D"); s.put(n.inputs["Vector"], s.xyz(x, y)); return S(s, n.outputs[1])
    def img(s, path, vec, data=True, out=0, interp="Linear"):
        p = str(path); im = next((i for i in bpy.data.images if i.filepath == p), None) or bpy.data.images.load(p)
        im.colorspace_settings.name = "Non-Color" if data else "sRGB"
        return s.node("TexImage", [vec], out, image=im, interpolation=interp)
    def lum(s, c): return s.node("RGBToBW", [c])
    def attr(s, name, out=0): return s.node("Attribute", (), out, attribute_name=name, attribute_type="GEOMETRY")

    # ---- coordinates
    def uv(s):
        if "uv" not in s.c: s.c["uv"] = s.node("UVMap") if s.uvname is None else s.node("UVMap", uv_map=s.uvname)
        return s.c["uv"]
    def pos(s):
        if "pos" not in s.c: s.c["pos"] = s.node("NewGeometry", (), "Position")
        return s.c["pos"]
    def rnd(s):
        """A number per object, so repeated furniture does not carry the same mark in the same place."""
        if "rnd" not in s.c: s.c["rnd"] = s.node("ObjectInfo", (), "Random")
        return s.c["rnd"]
    def tile(s, size, vec=None, off=None, swap=False):
        """Scan coordinates from cubits. `off` is a vector added in tiles, `swap` turns the scan a quarter."""
        vec = s.uv() if vec is None else vec
        if swap: x, y, _ = s.sep(vec); vec = s.xyz(y, x)
        w = s.v("SCALE", vec, scale=1 / size); return s.v("ADD", w, off) if off is not None else w

    # ---- normals
    def bevel(s, r, samples=3):
        if "bevel" not in s.c: s.c["bevel"] = s.node("Bevel", {"Radius": r}, samples=samples)
        return s.c["bevel"]
    def fine(s):
        """1 on objects marked `o["fine"] = 1.`: figures and other work far smaller than the furniture. 0 on everything else."""
        if "fine" not in s.c: s.c["fine"] = s.node("Attribute", (), "Fac", attribute_name="fine", attribute_type="OBJECT")
        return s.c["fine"]
    def edge(s, gain=6.):
        """0 on flats, 1 on a hard edge, read from how far the Bevel node turns the normal."""
        return s.m("MULTIPLY", 1 - s.v("DOT_PRODUCT", s.bevel(.01), s.node("NewGeometry", (), "Normal")), gain, clamp=True)
    def nmap(s, path, vec, strength):
        n = s.node("NormalMap", {"Color": s.img(path, vec), "Strength": strength}, None, uv_map=s.uvname or ""); return S(s, n.outputs[0])
    def add_n(s, base, nm):
        """Lay normal map `nm` (relative to the smooth normal) over `base`."""
        return s.v("NORMALIZE", s.v("ADD", base, s.v("SUBTRACT", nm, s.node("NewGeometry", (), "Normal"))))
    def bump(s, h, n=None, strength=1.): return s.node("Bump", {"Height": h, "Distance": 1.0, "Strength": strength, "Normal": n})

    # ---- layout
    def cell1(s, x, seed, j):
        """Split a line into unequal lengths averaging 1. Returns index, distance to the left cut, distance to the right cut."""
        i = s.m("FLOOR", x); f = x - i; b = s.white(i, seed) * j; inside = s.m("GREATER_THAN", f, b)
        idx = i - 1 + inside
        lo = s.mixf(s.white(i - 1, seed) * j - 1, b, inside); hi = s.mixf(b, s.white(i + 1, seed) * j + 1, inside)
        return idx, f - lo, hi - f
    def cells(s, W, H, jw=.5, jh=.2, seed=0., vec=None):
        """Coursed units W by H cubits. Gives per-unit random numbers and distances in cubits to each edge."""
        u, v, _ = s.sep(s.uv() if vec is None else vec); sd = s.rnd() * 91.7 + seed
        r, d0, d1 = s.cell1(v / H, sd, jh); c, e0, e1 = s.cell1(u / W + s.white(r, sd + 3.1) * 17., r + sd * 1.37, jw)
        du, dv = s.m("MINIMUM", e0, e1) * W, s.m("MINIMUM", d0, d1) * H; id = c + r * 57.31 + sd
        return dict(id=id, r=lambda k: s.white(id, k * 1.7 + .3), r3=lambda k: s.white3(id, k * 1.7 + 9.3), du=du, dv=dv, d=s.m("MINIMUM", du, dv), x=e0 * W, y=d0 * H, x1=e1 * W, y1=d1 * H, u=u, v=v)

    # ---- output
    def bsdf(s, **k):
        n = s.node("BsdfPrincipled", (), None)
        for a, b in k.items(): s.put(n.inputs[a.replace("_", " ")], b)
        return S(s, n.outputs[0])
    def done(s, surf, vol=None, **disp):
        o = s.node("OutputMaterial", {"Surface": surf, "Volume": vol} if vol else {"Surface": surf}, None); return s.mat


def tinted(g, id, target, vec, contrast=1.):
    """Scan brightness detail carried onto a target linear colour, keeping `contrast` of the scan's own variation."""
    mean = _stats(id); l = sum(a * b for a, b in zip(mean, (.2126, .7152, .0722)))
    k = g.lum(g.img(scan(id, "col"), vec, data=False)) / l
    return g.v("SCALE", g.node("RGB", ()) if False else g.xyz(*target), scale=g.m("MAXIMUM", (k - 1) * contrast + 1, .03))


def scan_col(g, id, target, vec, sat=1.):
    """Scan colour balanced so that its mean is `target`; hue differences inside the scan survive."""
    mean = _stats(id); return g.v("MULTIPLY", g.img(scan(id, "col"), vec, data=False), tuple(t / max(m, .01) for t, m in zip(target, mean)))


MAKERS = {}
def makes(*names, **kw):
    def deco(f):
        for n in names: MAKERS[n] = lambda n=n: f(n, **kw)
        return f
    return deco


# ------------------------------------------------------------------------------------------------ gold and silver
def _smear(g, id, vec):
    """Handling marks from a scanned metal: 0 clean, 1 dirty, centred on its mean."""
    m = _stats(id, "rough")[0]; return g.img(scan(id, "rough"), vec) - m

@makes("goldWall")
def gold_wall(name):
    g = G(name); g.c["uv"] = g.v("ADD", g.uv(), g.xyz(g.m("FLOOR", g.rnd() * 40.) * 1.5, g.rnd() * 31.))  # no two boards alike; whole boards along u, so their joints stay put
    c = g.cells(1.75, 1.3, .35, .12, 5.); uv = g.uv(); off = c["r3"](1.)
    # thin sheet dressed down over boards: slack between the nails, never a hammered pattern
    slack = g.step(c["d"], 0., .45); warp = (g.noise(uv, .85, 1.5, .45, w=c["r"](2.) * 40) - .5) * .062 * slack + (g.noise(uv, 3.1, 1., w=c["r"](3.) * 40) - .5) * .006
    board = g.m("ABSOLUTE", g.m("FRACT", c["u"] / 1.5) - .5); board = g.step(board, .5, .488) * -.0016  # joints of the boards print through
    planish = g.img(LIB / "planish.png", g.tile(1.0, off=off), interp="Cubic") * .00042
    lap = g.step(c["x"], .0, .006) * .0016 + g.step(c["y"], .0, .006) * .0016  # sheet lies over its neighbour on two sides
    # nails: along every seam, about two fingers apart, not perfectly spaced
    def nails(along, d, k):
        q = along / .15; i = g.m("FLOOR", q); j = (g.white(i, c["id"] + k) - .5); a = (q - i - .5 - j * .42) * .15; b = d - .034 - (g.white(i, c["id"] + k + 5.) - .5) * .014
        return g.m("SQRT", a * a + b * b)
    r = g.m("MINIMUM", nails(c["v"], c["x"], 1.), nails(c["u"], c["y"], 2.))
    dome = g.m("SQRT", g.m("MAXIMUM", 1 - g.m("POWER", r / .0085, 2.), 0.)) * .0022; dimple = g.m("EXPONENT", g.m("POWER", r / .034, 2.) * -1) * -.0024
    h = warp + board + planish + lap + dome + dimple
    n = g.bump(h, g.add_n(g.bevel(.012), g.nmap(scan("Metal048B", "nor"), g.tile(S2C["Metal048B"], off=off), .35)))
    scr = g.img(LIB / "scratch.png", g.tile(2.2, off=c["r3"](4.)))
    # dust settles beside laps and nails and thinly over the sheet
    crev = g.step(c["d"], .022, .0) * .55 + g.m("MULTIPLY", g.step(r, .022, .0085), g.step(r, .0075, .0095)) * .5
    film = g.step(g.noise(uv, 1.3, 5., .62, w=c["r"](6.) * 9), .45, .85) * .10; dust = g.m("MINIMUM", crev + film, .7)
    rough = .19 + (c["r"](7.) - .5) * .07 + _smear(g, "Metal048B", g.tile(S2C["Metal048B"], off=off)) * .55 + (g.noise(uv, 2.2, 4., .6) - .5) * .12 + scr * .10 + dust * .25
    tone = g.mix(GOLD, (.97, .66, .262), c["r"](8.)); tone = g.mix(tone, (.80, .50, .20), film * 2.2 + scr * .1)
    return g.done(g.bsdf(Base_Color=g.mix(tone, DUST, dust * .55), Metallic=1 - dust * .6, Roughness=g.lin(rough, .12, .62, .12, .62), Specular_Tint=GOLD_EDGE, Normal=n))

@makes("gold", "goldRelief", "silver")
def fine_metal(name):
    g = G(name); base, edge = (SILVER, SILVER_EDGE) if name == "silver" else (GOLD, GOLD_EDGE); id = "Metal049B" if name == "silver" else "Metal048B"
    o = g.v("SCALE", g.xyz(g.rnd() * 7.3, g.rnd() * 3.1), scale=1.); uv = g.uv(); p = g.v("ADD", g.pos(), o)
    if name == "goldRelief": h = (g.noise(p, 5., 2.) - .5) * .0022 + g.img(LIB / "planish.png", g.tile(.55, off=o), interp="Cubic") * .00016
    else: h = (g.noise(p, 2.2, 1.5) - .5) * .0045 + g.img(LIB / "planish.png", g.tile(.8, off=o), interp="Cubic") * .00022
    bev = g.bevel(.009 - g.fine() * .0082)  # rounding of .009 is wider than an eyelid on a figure one cubit tall, and melted the cherubim's faces
    n = g.bump(h * (1 - g.fine() * .75), g.add_n(bev, g.nmap(scan(id, "nor"), g.tile(S2C[id], off=o), .3)))
    ao = g.node("AmbientOcclusion", {"Distance": .09}, "AO", samples=3, only_local=False); recess = g.step(ao, .62, .12)
    scr = g.img(LIB / "scratch.png", g.tile(1.6, off=o)); edgem = g.edge(5.)
    dust = g.m("MULTIPLY", recess, .35 + g.noise(p, 9., 4.) * .7, clamp=True) * (.75 if name == "goldRelief" else .55)
    rough = (.17 if name != "goldRelief" else .2) + _smear(g, id, g.tile(S2C[id], off=o)) * .5 + (g.noise(p, 3.7, 4., .6) - .5) * .12 + scr * .10 + dust * .3 - edgem * .05 + g.fine() * .07
    deep = (.55, .52, .47) if name == "silver" else (.74, .43, .155)
    col = g.mix(g.mix(base, deep, recess * .75 + (g.noise(p, 1.7, 3.) - .5) * .25), DUST if name != "silver" else (.05, .045, .04), dust * .6)
    return g.done(g.bsdf(Base_Color=col, Metallic=1 - dust * .55, Roughness=g.lin(rough, .1, .65, .1, .65), Specular_Tint=edge, Normal=n))


# ------------------------------------------------------------------------------------------------ bronze
@makes("bronze", "bronzeDark")
def bronze(name):
    """Vertex colour `wear`: R polished edges, G grime in recesses, B verdigris. Without it the same three are read from shape."""
    g = G(name); dark = name == "bronzeDark"; o = g.v("SCALE", g.xyz(g.rnd() * 5.3, g.rnd() * 9.1), scale=1.); p = g.v("ADD", g.pos(), o); uv = g.uv()
    A = g.node("Attribute", (), None, attribute_name="wear", attribute_type="GEOMETRY"); has = S(g, A.outputs["Alpha"]); sep = g.node("SeparateColor", [S(g, A.outputs["Color"])], None)
    R, Gr, B = [S(g, x) for x in sep.outputs]
    ao = g.node("AmbientOcclusion", {"Distance": .16}, "AO", samples=3, only_local=False); up = g.sep(g.node("NewGeometry", (), "Normal"))[2]
    big = g.noise(p, 1.1, 5., .62); fine = g.noise(p, 11., 5., .65)
    edge = g.mixf(g.edge(5.), R, has); rec = g.mixf(g.step(ao, .7, .15), Gr, has); ver = g.mixf(g.step(big + rec * .25 - g.m("ABSOLUTE", up) * .05, .62, .8) * .55, B, has)
    edge = g.step(edge + (fine - .5) * .5, .25, .8); rec = g.step(rec + (fine - .5) * .6, .25, .95); ver = g.step(ver + (g.noise(p, 6., 6., .7) - .5) * .9, .35, .75)
    pat = g.lin(g.lum(g.img(scan("Metal047B", "col"), g.tile(S2C["Metal047B"] * 2.4, off=o), data=False)), .02, .22, 0., 1.)  # mottling of the oxide
    film = g.m("ADD", (.62 if dark else .34) + (pat - .5) * .45, (big - .5) * .9, clamp=True); film = g.m("MULTIPLY", film, 1 - edge * .85, clamp=True)
    metal = g.mix(BRONZE, (.87, .61, .345), big); oxide = g.mix((.29, .165, .082), (.13, .075, .042), pat)
    col = g.mix(g.mix(metal, oxide, film), (.028, .022, .017), rec * .8)
    green = g.mix((.10, .23, .17), (.23, .40, .32), g.noise(p, 14., 4.)); col = g.mix(col, green, ver * .85)
    scr = g.img(LIB / "scratch.png", g.tile(1.9, off=o))
    rough = .22 + film * .22 + rec * .3 + ver * .45 + _smear(g, "Metal008", g.tile(S2C["Metal008"], off=o)) * .5 + scr * .12 - edge * .06 + (fine - .5) * .08
    h = (g.noise(p, 1.6, 2.) - .5) * .008 + g.img(LIB / "planish.png", g.tile(1.35, off=o), interp="Cubic") * .0006 + (g.noise(p, 38., 4., .7) - .5) * .0011 * (.35 + film) + ver * .0012
    n = g.bump(h, g.add_n(g.bevel(.014), g.nmap(scan("Metal008", "nor"), g.tile(S2C["Metal008"], off=o), .6)))
    return g.done(g.bsdf(Base_Color=col, Metallic=g.m("MAXIMUM", 1 - ver * .95 - rec * .55, 0.), Roughness=g.lin(rough, .13, .95, .13, .95), Specular_Tint=BRONZE_EDGE, Normal=n))


# ------------------------------------------------------------------------------------------------ stone
@makes("stone", "stoneDark", "paving")
def stone(name):
    """Meleke limestone, saw-cut and dressed with a toothed chisel. Every block is its own piece: tone, bedding offset and chisel angle."""
    g = G(name); pave = name == "paving"; uv = g.uv()
    c = g.cells(2.3 if not pave else 1.9, 1.0 if not pave else 1.5, .55, .06 if not pave else .4, {"stone": 1., "stoneDark": 2., "paving": 3.}[name])
    d = c["d"] + (g.noise(uv, 9., 5., .65) - .5) * .016 - g.step(g.noise(uv, 3.3, 5., .7), .62, .8) * .02  # arrises are chipped
    joint = g.step(d, .009, .0015) if not pave else g.step(d, .02, .004); margin = .155 + (c["r"](1.) - .5) * .04
    rand = c["r3"](2.); ang = (c["r"](3.) - .5) * 1.5 + .8
    side = g.m("LESS_THAN", c["du"], c["dv"]); inb = g.step(d, margin - .012, margin + .022)
    ca, sa = g.m("COSINE", ang), g.m("SINE", ang); u, v = c["u"], c["v"]
    rot = g.xyz(u * ca - v * sa, u * sa + v * ca); mar = g.mixv(g.xyz(u, v), g.xyz(v, u), side)
    tool = g.img(LIB / "chisel.png", g.v("ADD", g.v("SCALE", g.mixv(mar, rot, inb), scale=.5), rand), interp="Cubic")
    worn = g.step(g.noise(uv, .7, 4., .6, w=c["r"](4.) * 20), .35, .7) if name != "stoneDark" else g.step(g.noise(uv, .7, 4., .6, w=c["r"](4.) * 20), .2, .55)
    boss = inb * (.010 if name == "stone" else .0) * (.5 + c["r"](5.)); depth = .0052 if not pave else .0022
    toolh = tool * depth * (1 - worn * (.55 if not pave else .85))
    rock = g.img(scan("worn_rock_natural_01", "disp"), g.tile(S2C["worn_rock_natural_01"], off=rand))
    pits = g.step(g.noise(uv, 34., 3., .6), .66, .74) * -.0028
    h = joint * (-.022 if not pave else -.02) + boss + toolh + rock * .010 + pits + g.step(d, .03, .0) * -.004 + (g.noise(uv, 1.3, 2., w=c["r"](6.) * 9) - .5) * .012 + (c["r"](7.) - .5) * (.006 if not pave else .02)
    h = h + (c["x"] * (c["r"](8.) - .5) + c["y"] * (c["r"](9.) - .5)) * (.006 if not pave else .012)
    base, honey, pale = {"stone": ((.62, .505, .345), (.56, .41, .235), (.71, .62, .48)), "stoneDark": ((.50, .40, .265), (.44, .325, .19), (.58, .49, .355)), "paving": ((.49, .40, .275), (.42, .32, .20), (.58, .50, .37))}[name]
    tone = g.mix(g.mix(base, honey, g.step(c["r"](10.), .45, 1.) * .85), pale, g.step(c["r"](11.), .5, 1.) * .8)
    bed = g.lum(g.img(scan("Travertine009", "col"), g.tile(S2C["Travertine009"], off=rand), data=False)) / sum(a * b for a, b in zip(_stats("Travertine009"), (.2126, .7152, .0722)))
    rk = g.lum(g.img(scan("worn_rock_natural_01", "col"), g.tile(S2C["worn_rock_natural_01"], off=rand), data=False)) / sum(a * b for a, b in zip(_stats("worn_rock_natural_01"), (.2126, .7152, .0722)))
    k = (1 + (bed - 1) * .7) * (1 + (rk - 1) * .38) * (.93 + tool * .10) * (.94 + c["r"](12.) * .12)
    col = g.v("SCALE", tone, scale=k)
    rust = g.step(g.noise(uv, 1.9, 6., .68, w=c["r"](13.) * 30), .58, .74) * g.step(c["r"](14.), .55, .8); col = g.mix(col, (.45, .27, .11), rust * .45)
    grime = g.noise(g.v("MULTIPLY", g.pos(), (1.6, 1.6, .28)), 1., 6., .62)
    dirt = g.m("ADD", joint * .8 + g.step(d, .05, .0) * .22 + pits * -110, g.step(grime, .52, .75) * (.22 if not pave else .35), clamp=True)
    col = g.mix(col, (.17, .125, .08) if not pave else (.30, .215, .13), dirt * .8)
    rough = .86 - worn * (.10 if not pave else .28) + dirt * .1
    return g.done(g.bsdf(Base_Color=col, Roughness=rough, Specular_IOR_Level=.38, Normal=g.bump(h, g.bevel(.022))))


# ------------------------------------------------------------------------------------------------ wood
WOODS = {  # scan, mean linear colour, contrast, board width
    "cedar": ("rosewood_veneer_02", (.335, .150, .062), 1.45, .62), "cypress": ("Wood092", (.46, .275, .125), 1.1, .5),
    "olive": ("olive_veneer", (.36, .215, .088), 2.6, .36), "acacia": ("teak_veneer", (.30, .150, .062), 1.35, .5)}

@makes(*WOODS)
def wood(name):
    """Boards with the grain along the long axis. `prepare(obj)` writes `grainUV` (across, along); without it grain runs up V."""
    id, target, con, W = WOODS[name]; g = G(name)
    A = g.node("Attribute", (), None, attribute_name="grainUV", attribute_type="GEOMETRY"); has = g.m("GREATER_THAN", g.v("LENGTH", S(g, A.outputs["Vector"])), 1e-6)
    vec = g.mixv(g.uv(), S(g, A.outputs["Vector"]), has); a, l, _ = g.sep(vec); c = g.cells(W, 11., .3, .5, 7., vec)
    # scans have grain along image X
    size = S2C[id]; rot = id == "Wood092"; off = c["r3"](1.); q = g.xyz(l, a) if not rot else g.xyz(a, l); t = g.v("ADD", g.v("SCALE", q, scale=1 / size), off)
    lumi = g.lum(g.img(scan(id, "col"), t, data=False)); k = lumi / sum(x * y for x, y in zip(_stats(id), (.2126, .7152, .0722)))
    fig = g.m("MAXIMUM", (k - 1) * con + 1, .12); hue = scan_col(g, id, target, t)
    tone = .78 + c["r"](2.) * .42; streak = g.noise(g.xyz(a * 7., l * .22, c["r"](3.) * 50), 1., 4., .6)
    col = g.v("SCALE", g.mix(g.v("SCALE", g.xyz(*target), scale=fig), hue, .45), scale=tone * (.8 + streak * .4))
    fibre = g.noise(g.xyz(a * 90., l * 2.2, c["r"](4.) * 30), 1., 3., .6)
    gap = g.step(c["d"], .007, .001); ease = g.step(c["d"], .035, .0); ao = g.node("AmbientOcclusion", {"Distance": .1}, "AO", samples=2)
    adze = g.noise(g.xyz(a * 2.6, l * 1.1, c["r"](5.) * 30), 1., 1.) * .006
    h = k * .0012 + fibre * .0011 + gap * -.03 + ease * -.004 + adze + (c["r"](6.) - .5) * .008
    dirt = g.m("MAXIMUM", gap, g.step(ao, .7, .2) * .6); handled = g.noise(g.pos(), 1.4, 4.)
    col = g.mix(col, (.045, .026, .014), dirt * .85); rough = .50 + (1 - fig) * .14 + (handled - .5) * .22 + fibre * .08 + dirt * .2
    return g.done(g.bsdf(Base_Color=col, Roughness=g.lin(rough, .3, .9, .3, .9), Specular_IOR_Level=.45, Coat_Weight=.06, Coat_Roughness=.35, Normal=g.bump(h, g.bevel(.012))))

def prepare(obj):
    """Give each separate piece of a wooden mesh its own grain direction and board offset (attribute `grainUV`)."""
    me = obj.data
    if "grainUV" in me.attributes or not len(me.polygons): return
    n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    _, weld = np.unique(np.round(co, 4), axis=0, return_inverse=True); weld = weld.ravel(); parent = np.arange(weld.max() + 1)
    ed = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = weld[ed].reshape(-1, 2)
    while True:  # label propagation
        a, b = parent[ed[:, 0]], parent[ed[:, 1]]; lo = np.minimum(a, b); new = parent.copy(); np.minimum.at(new, ed[:, 0], lo); np.minimum.at(new, ed[:, 1], lo); new = new[new]
        if (new == parent).all(): break
        parent = new
    lab = parent[weld]; vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
    nor = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", nor); nor = np.abs(nor.reshape(-1, 3)); out = np.zeros((len(vi), 3), np.float32)
    lv = lab[vi]; P = co[vi]
    for L in np.unique(lab):
        q = lv == L; pt = P[q]; c0 = pt.mean(0); e = np.linalg.eigh(np.cov((pt - c0).T) + np.eye(3) * 1e-9)[1][:, ::-1]; box = np.ptp(pt, 0); k = int(np.argmax(box))
        if box[k] > .97 * np.ptp((pt - c0) @ e[:, 0]) or box[k] > 1.3 * np.sort(box)[1]: e = np.roll(np.eye(3), -k, 0).T
        r = (pt - c0) @ e; na = np.abs(nor[q] @ e); rng = np.random.default_rng(int(L) + 7); across = np.where(na[:, 1] > na[:, 2], r[:, 2], r[:, 1]); s = rng.random(2) * 50
        out[q] = np.stack([across + np.floor(s[0]) * .62 + .31 + .15, r[:, 0] + s[1] + 100, np.zeros(len(r))], 1)
    me.attributes.new("grainUV", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", out.ravel())


# ------------------------------------------------------------------------------------------------ cloth and skins
CLOTH = {  # scan, linear colour, light through the weave, sheen
    "linen": ("rough_linen", (.74, .70, .60), .34, .25), "linenCherub": ("rough_linen", (.70, .65, .55), .22, .25), "veil": ("Fabric032", (.10, .035, .16), .12, .4), "screen": ("Fabric032", (.09, .06, .20), .12, .4),
    "goatHair": ("hessian_380", (.030, .021, .015), .05, .35), "tent": ("hessian_380", (.055, .038, .025), .05, .3),
    "blue": ("Fabric016", (.018, .040, .22), .08, .5), "purple": ("Fabric016", (.105, .014, .125), .08, .5), "scarlet": ("Fabric016", (.36, .016, .014), .10, .5)}

@makes(*CLOTH)
def cloth(name):
    g = G(name); id, col0, through, sheen = CLOTH[name]; d = TEX / f"woven_{name}"
    if (d / "diff.png").exists():
        t = json.loads((d / "tile.json").read_text()); vec = g.v("DIVIDE", g.uv(), (t["u"], t["v"], 1.)); col = g.img(d / "diff.png", vec, data=False); n = g.nmap(d / "nor.png", vec, 1.); rough = g.lum(g.img(d / "rough.png", vec)); h = 0.
    else:
        vec = g.tile(S2C[id] * (1.0 if name not in ("goatHair", "tent") else 1.7)); con = 1.4 if name in ("goatHair", "tent") else .9
        slub = g.noise(g.v("MULTIPLY", g.uv(), (.5, 26., 1.)), 1., 3.) * .5 + g.noise(g.v("MULTIPLY", g.uv(), (26., .5, 1.)), 1., 3.) * .5  # uneven thread
        col = g.v("SCALE", tinted(g, id, col0, vec, con), scale=.78 + slub * .3 + (g.noise(g.uv(), .6, 4.) - .5) * .22)
        if name in ("goatHair", "tent"): col = g.mix(col, (.13, .085, .05) if name == "goatHair" else (.16, .11, .07), g.step(slub, .55, .72) * .5)
        n = g.nmap(scan(id, "nor"), vec, 1.3); rough = .82
    soft = g.node("BsdfPrincipled", (), None)
    for k, v in {"Base Color": col, "Roughness": rough, "Normal": n, "Sheen Weight": sheen, "Sheen Roughness": .45, "Sheen Tint": g.mix(col, (1, 1, 1), .3), "Specular IOR Level": .25}.items(): g.put(soft.inputs[k], v)
    tr = g.node("BsdfTranslucent", {"Color": col, "Normal": n}); return g.done(g.node("MixShader", [through, S(g, soft.outputs[0]), tr]))

@makes("ramSkin", "tachash")
def hide(name):
    """Tanned hides sewn edge to edge; each hide takes the dye differently."""
    g = G(name); red = name == "ramSkin"; c = g.cells(2.7 if red else 3.2, 2.0 if red else 2.4, .5, .35, 4.); uv = g.uv()
    d = c["d"] + (g.noise(uv, 1.4, 3.) - .5) * .06; off = c["r3"](1.); id = "leather_red_02" if red else "fabric_leather_02"
    col0, col1 = ((.30, .032, .018), (.17, .020, .014)) if red else ((.105, .098, .092), (.055, .050, .048))
    blot = g.noise(uv, .9, 6., .65, w=c["r"](2.) * 20); col = g.mix(col0, col1, g.step(blot, .3, .7)); col = g.v("SCALE", col, scale=.75 + c["r"](3.) * .5)
    grain = g.img(scan(id, "disp"), g.tile(S2C[id], off=off)); fine = g.img(scan("Leather029", "disp"), g.tile(S2C["Leather029"], off=off)); col = g.v("SCALE", col, scale=.7 + fine * .55)
    along = g.mixf(c["u"], c["v"], g.m("LESS_THAN", c["du"], c["dv"])); st = g.step(g.m("ABSOLUTE", g.m("FRACT", along / .05) - .5), .3, .2) * g.step(g.m("ABSOLUTE", d - .035), .009, .005)
    h = g.step(d, .012, .0) * -.012 + g.step(d, .06, .02) * .006 + st * .005 + grain * .006 + fine * .0022 + (g.noise(uv, 1.7, 3., w=c["r"](5.) * 9) - .5) * .03
    col = g.mix(g.mix(col, (.02, .012, .01), g.step(d, .012, .0) * .8), (.30, .22, .14), st * .7); scuff = g.step(g.noise(uv, 5., 7., .72), .6, .75); col = g.mix(col, g.v("SCALE", col, scale=1.9), scuff * .4)
    return g.done(g.bsdf(Base_Color=col, Roughness=.52 + blot * .2 + scuff * .15, Sheen_Weight=.08, Normal=g.bump(h)))


# ------------------------------------------------------------------------------------------------ the rest
@makes("earth", "sand")
def ground(name):
    g = G(name); t = (.40, .265, .15) if name == "sand" else (.30, .19, .105); id = "coast_sand_01"; p = g.uv(); v = g.tile(S2C[id], p)
    v2 = g.v("ADD", g.v("SCALE", g.node("VectorRotate", {"Vector": p, "Angle": 1.1}), scale=1 / (S2C[id] * 1.63)), (.37, .11, 0)); f = g.step(g.noise(p, .35, 4.), .4, .6)
    k = g.mixf(g.lum(tinted(g, id, (1, 1, 1), v)), g.lum(tinted(g, id, (1, 1, 1), v2)), f); h = g.mixf(g.img(scan(id, "disp"), v), g.img(scan(id, "disp"), v2), f)
    return g.done(g.bsdf(Base_Color=g.v("SCALE", g.xyz(*t), scale=k * (.8 + g.noise(p, .2, 5.) * .4)), Roughness=.93, Specular_IOR_Level=.3, Normal=g.bump(h * .05 + g.noise(p, 1.6, 4.) * .05)))

@makes("skin")
def skin(name):
    g = G(name); p = g.pos(); red = g.noise(p, 7., 4.); pore = g.node("TexVoronoi", {"Vector": p, "Scale": 260.}, "Distance")
    col = g.mix((.36, .175, .095), (.27, .105, .055), red)  # between the published type IV and V, physicallybased.info
    return g.done(g.bsdf(Base_Color=col, Roughness=.44 + red * .14, Subsurface_Weight=.25, Subsurface_Radius=(1., .35, .18), Subsurface_Scale=.006, IOR=1.4, Normal=g.bump(pore * .0006 + g.noise(p, 60., 3.) * .0008)))

@makes("hair")
def hair(name):
    g = G(name); p = g.pos(); s = g.noise(g.v("MULTIPLY", p, (150., 150., 12.)), 1., 3.); return g.done(g.bsdf(Base_Color=g.mix((.012, .007, .004), (.045, .026, .015), s), Roughness=.42, Anisotropic=.6, Sheen_Weight=.2, Normal=g.bump(s * .008)))

@makes("bread")
def bread(name):
    """Vertex colour `bake`: R browning, G flour. Falls back to browning on top and paler sides."""
    g = G(name); p = g.v("ADD", g.pos(), g.xyz(g.rnd() * 30)); A = g.node("Attribute", (), None, attribute_name="bake", attribute_type="GEOMETRY"); has = S(g, A.outputs["Alpha"]); R, F, _ = [S(g, x) for x in g.node("SeparateColor", [S(g, A.outputs["Color"])], None).outputs]
    up = g.sep(g.node("NewGeometry", (), "Normal"))[2]; b = g.mixf(g.step(up, -.2, .9) * .55, R, has); f = g.mixf(g.step(up, .3, 1.) * .5, F, has)
    b = g.m("ADD", b * .8, (g.noise(p, 9., 6., .66) - .42) * .75, clamp=True); blister = g.node("TexVoronoi", {"Vector": g.v("ADD", p, g.v("SCALE", g.noise(p, 12., 2., out=1), scale=.05)), "Scale": 15.}, "Distance"); bl = g.step(blister, .42, .1)
    b = g.m("ADD", b, bl * .22 * g.noise(p, 4.), clamp=True); fine = g.noise(p, 70., 5., .7)
    col = g.ramp(b, [(0., (.60, .40, .20)), (.35, (.50, .27, .10)), (.65, (.30, .115, .032)), (.88, (.115, .038, .012)), (1., (.03, .012, .006))])
    fl = g.step(f + (g.noise(p, 26., 6., .75) - .5) * 1.3 - b * .15, .52, .85); col = g.mix(col, (.78, .70, .57), fl * .8)
    h = (g.noise(p, 5., 3.) - .5) * .022 + bl * .008 + fine * .0045 + g.step(g.noise(p, 45., 2.), .66, .72) * -.004 + fl * .0012
    return g.done(g.bsdf(Base_Color=col, Roughness=.72 + fl * .2 - b * .15, Subsurface_Weight=.12, Subsurface_Radius=(1., .6, .3), Subsurface_Scale=.01, Specular_IOR_Level=.35, Normal=g.bump(h)))

@makes("incense")
def incense(name):
    g = G(name); p = g.v("ADD", g.pos(), g.xyz(g.rnd() * 30)); n = g.noise(p, 22., 4.); powder = g.step(g.noise(p, 40., 5., .7), .42, .62)
    col = g.mix((.80, .55, .22), (.86, .74, .50), n); return g.done(g.bsdf(Base_Color=g.mix(col, (.84, .80, .70), powder * .6), Roughness=.35 + powder * .45, Transmission_Weight=g.mixf(.55, .05, powder), IOR=1.54, Subsurface_Weight=.5, Subsurface_Radius=(1., .6, .25), Subsurface_Scale=.03, Normal=g.bump(n * .008 + g.noise(p, 90., 3.) * .0015)))

def _heat(g, T, strength): return g.node("Emission", {"Color": g.node("Blackbody", [T]), "Strength": strength})

@makes("ember")
def ember(name):
    """Charcoal glowing through its cracks. Vertex colour `heat` R sets how hot; without it noise decides."""
    g = G(name); p = g.v("ADD", g.pos(), g.xyz(g.rnd() * 30)); A = g.node("Attribute", (), None, attribute_name="heat", attribute_type="GEOMETRY"); q = g.mixf(.55, S(g, A.outputs["Fac"]), S(g, A.outputs["Alpha"]))
    crack = g.node("TexVoronoi", {"Vector": g.v("ADD", p, g.v("SCALE", g.noise(p, 9., 3., out=1), scale=.09)), "Scale": 13.}, "Distance", feature="DISTANCE_TO_EDGE"); w = g.noise(p, 3.2, 5., .65)
    hot = g.m("ADD", g.step(crack, .16, .0) * .5 - .32, (w - .5) * 2.0 + q, clamp=True); up = g.sep(g.node("NewGeometry", (), "Normal"))[2]
    ashy = g.step(up * .35 + g.noise(p, 15., 5., .7) - hot * .3, .55, .8); col = g.mix((.012, .011, .010), (.42, .40, .38), ashy * .9)
    s = g.bsdf(Base_Color=col, Roughness=.9, Normal=g.bump(g.step(crack, .06, .0) * -.012 + g.noise(p, 30., 5., .7) * .008))
    # below about 1000 K the light is pure red, which film turns pink
    e = _heat(g, 1120. + hot * 480., g.m("POWER", hot, 2.6) * 9. * (1 - ashy * .75)); return g.done(g.node("AddShader", [s, e]))

@makes("ash")
def ash(name):
    g = G(name); p = g.pos(); a = g.noise(p, 2.3, 7., .68); b = g.noise(p, 28., 6., .72); coal = g.step(g.node("TexVoronoi", {"Vector": g.v("ADD", p, g.v("SCALE", g.noise(p, 14., 3., out=1), scale=.06)), "Scale": 16.}, "Color"), .86, .9); coal = g.m("MULTIPLY", coal, g.step(b, .4, .55))
    col = g.mix(g.ramp(a, [(.25, (.07, .062, .055)), (.45, (.22, .205, .185)), (.62, (.46, .44, .41)), (.8, (.33, .27, .21))]), (.012, .011, .010), coal); col = g.v("SCALE", col, scale=.7 + b * .6)
    return g.done(g.bsdf(Base_Color=col, Roughness=.97, Specular_IOR_Level=.2, Normal=g.bump(a * .05 + b * .022 + coal * .012)))

@makes("flame")
def flame(name):
    """Surface flame: clear at the foot, bright in the middle, torn at the tip, soft at the outline. Vertex colour `flame`: R height 0..1, G heat."""
    g = G(name); A = g.node("Attribute", (), None, attribute_name="flame", attribute_type="GEOMETRY"); has = S(g, A.outputs["Alpha"]); R, Q, _ = [S(g, x) for x in g.node("SeparateColor", [S(g, A.outputs["Color"])], None).outputs]
    z = g.mixf(g.sep(g.node("TexCoord", (), "Generated"))[2], R, has); q = g.mixf(.6, Q, has); face = g.node("LayerWeight", {"Blend": .5}, "Facing")
    soft = g.m("POWER", g.m("SUBTRACT", 1., face, clamp=True), 1.6); body = g.step(z, .0, .22) * g.step(z, 1.02, .72)
    p = g.v("ADD", g.v("MULTIPLY", g.pos(), (1., 1., .45)), g.xyz(g.rnd() * 40)); torn = g.step(g.noise(p, 5., 4., .6) + (1 - z) * .55 - .1, .38, .62)
    dens = g.m("MULTIPLY", soft * body, g.mixf(1., torn, g.step(z, .1, .6)), clamp=True); T = 2250. - g.m("POWER", z, 1.5) * 430. + (q - .6) * 300. - face * 260.
    e = g.node("AddShader", [_heat(g, T, 2.6 * (.35 + q)), g.node("BsdfTransparent")]); return g.done(g.node("MixShader", [dens, g.node("BsdfTransparent"), e]))

@makes("water")
def water(name):
    g = G(name); p = g.pos(); h = g.noise(p, 2.4, 3., .5, .6) * .012 + g.noise(p, 9., 2.) * .0016
    s = g.bsdf(Base_Color=(.80, .93, .91), Roughness=.015, Transmission_Weight=1., IOR=1.3325, Normal=g.bump(h)); lp = g.node("LightPath", (), "Is Shadow Ray")
    return g.done(g.node("MixShader", [lp, s, g.node("BsdfTransparent", {"Color": (.82, .92, .90)})]), g.node("VolumeAbsorption", {"Color": (.25, .62, .60), "Density": .55}))

@makes("onyx")
def onyx(name):
    g = G(name); p = g.pos(); w = g.sep(p)[2] * 14. + g.noise(p, 7., 3.) * 1.6; b = g.m("FRACT", w)
    col = g.ramp(b, [(0., (.008, .006, .005)), (.42, (.012, .008, .006)), (.47, (.19, .07, .03)), (.56, (.62, .56, .48)), (.63, (.60, .52, .42)), (.68, (.10, .035, .016)), (.75, (.008, .006, .005))])
    return g.done(g.bsdf(Base_Color=col, Roughness=.07 + g.noise(p, 30., 3.) * .05, IOR=1.54, Subsurface_Weight=.08, Subsurface_Scale=.004, Normal=g.bump(g.noise(p, 18., 2.) * .0015, g.bevel(.008))))

GEMS = {  # Exodus 28:17-20. colour, how clear, refractive index
    "gemRed": ((.46, .045, .012), .45, 1.54), "gemYellow": ((.82, .52, .10), .85, 1.62), "gemGreen": ((.03, .30, .11), .6, 1.58),
    "gemBlue": ((.012, .035, .22), .0, 1.5), "gemPale": ((.62, .72, .74), .35, 1.54), "gemViolet": ((.26, .075, .46), .8, 1.55)}
@makes(*GEMS)
def gem(name):
    """Carnelian, topaz, emerald, lapis lazuli, chalcedony and amethyst: hand-ground cabochon polish, zoned and flawed."""
    g = G(name); col, clear, ior = GEMS[name]; p = g.v("ADD", g.pos(), g.xyz(g.rnd() * 20)); z = g.noise(p, 9., 5., .6, 1.); flaw = g.step(g.noise(p, 26., 5., .7, 2.), .56, .7)
    c = g.mix(tuple(x * .55 for x in col), tuple(min(1, x * 1.5) for x in col), z); metal = 0.
    if name == "gemBlue": spar = g.step(g.noise(p, 13., 6., .72), .58, .72); c = g.mix(c, (.55, .56, .58), spar * .5); py = g.step(g.noise(p, 75., 2.), .70, .73); c = g.mix(c, (.75, .53, .20), py); metal = py
    else: c = g.mix(c, tuple(.5 * x + .3 for x in col), flaw * .35)
    return g.done(g.bsdf(Base_Color=c, Metallic=metal, Roughness=.06 + g.noise(p, 40., 3.) * .06 + flaw * .05, IOR=ior, Transmission_Weight=clear and g.mixf(clear, clear * .4, flaw), Subsurface_Weight=(1 - clear) * .5 if clear else 0., Subsurface_Radius=(.8, .6, .5), Subsurface_Scale=.02, Normal=g.bump(g.noise(p, 16., 2.) * .002, g.bevel(.009))))

@makes("dark")
def dark(name): g = G(name); return g.done(g.bsdf(Base_Color=(.006, .005, .004), Roughness=1.))

NAMES = list(MAKERS)
_made = {}
def get(name):
    """The finished library material. Each is built once per Blender file."""
    if not (LIB / "scratch.png").exists(): bake_tiles()
    m = _made.get(name)
    try: m and m.name
    except ReferenceError: m = None
    if m is None or m.name not in bpy.data.materials:
        old = bpy.data.materials.get(name); 
        if old: old.name = f"{name}.placeholder"
        m = _made[name] = MAKERS[name](); m.name = name; m["library"] = name
    return m


# ------------------------------------------------------------------------------------------------ process tiles
def field(n, beta, lo, hi, seed):
    """Periodic noise: random phase, power law, limited to wavelengths of n/hi .. n/lo pixels. Zero mean, unit deviation."""
    r = np.random.default_rng(seed); f = np.fft.fftfreq(n) * n; k = np.hypot(*np.meshgrid(f, f)); k[0, 0] = 1
    a = np.where((k >= lo) & (k <= hi), k ** (-beta), 0); z = np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) * a).real; return (z - z.mean()) / z.std()

def save16(path, a):
    from PIL import Image
    a = (a - a.min()) / (np.ptp(a) + 1e-9); Image.fromarray((a * 65535).astype(np.uint16)).save(path)

def planish_tile(n=1024, count=620, seed=3):
    """Overlapping blows of a slightly domed hammer: each leaves a shallow dish, the surface is the lowest of them, edges burnished soft."""
    r = np.random.default_rng(seed); g = int(count ** .5); P = np.array([[(i + .5 + r.uniform(-.45, .45)) / g, (j + .5 + r.uniform(-.45, .45)) / g] for i in range(g) for j in range(g)]) * n; H = np.full((n, n), 0., np.float64)
    rad = int(n / g * 2.1); y, x = np.mgrid[-rad:rad + 1, -rad:rad + 1]
    for px, py in P:
        s = r.uniform(.8, 1.25) * n / g; a, e = r.uniform(0, 3.14), r.uniform(.75, 1.3); u, v = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        d = ((u * e) ** 2 + (v / e) ** 2) / s ** 2 + r.uniform(-.25, .25); ix, iy = (x + int(px)) % n, (y + int(py)) % n; H[iy, ix] += np.exp(-7 * d)
    return -np.log(H + 1e-6) / 7

def chisel_tile(n=2048, tile=2.0, seed=5):
    """Toothed chisel: short strokes three to four centimetres wide, six or seven teeth, laid in loose rows."""
    r = np.random.default_rng(seed); px = n / tile; H = np.zeros((n, n), np.float32); rows = 26
    for row in range(rows):
        x = 0.
        while x < tile:
            w, L = r.uniform(.055, .085), r.uniform(.10, .19); a = np.pi / 2 + r.normal(0, .10); cx, cy = x + w / 2, (row + r.uniform(-.25, .25)) * tile / rows; x += w * r.uniform(.72, 1.0)
            R = int((L / 2 + w) * px) + 2; yy, xx = np.mgrid[-R:R + 1, -R:R + 1] / px; l, t = xx * np.cos(a) + yy * np.sin(a), -xx * np.sin(a) + yy * np.cos(a); teeth = r.integers(5, 8)
            prof = np.clip(1 - np.abs(((t / w + .5) * teeth) % 1 - .5) * 2.6, 0, 1); s = l / L + .5; env = np.clip(s * 5, 0, 1) * np.clip((1 - s) * 1.6, 0, 1) * (np.abs(t) < w / 2) * r.uniform(.55, 1.)
            iy, ix = (yy * px + cy * px).astype(int) % n, (xx * px + cx * px).astype(int) % n; H[iy, ix] = np.minimum(H[iy, ix], -(prof * env).astype(np.float32))
    H += .10 * field(n, 1.0, 30, 700, seed) + .12 * field(n, 1.4, 3, 60, seed + 1); f = np.fft.fft2(H); k = np.hypot(*np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n))); return np.fft.ifft2(f * np.exp(-(k / .22) ** 2)).real

def scratch_tile(n=2048, seed=9):
    from PIL import Image, ImageDraw
    r = np.random.default_rng(seed); out = np.zeros((n, n), np.float32)
    for w, count in ((1, 1500), (2, 130)):
        im = Image.new("L", (n * 2, n * 2)); d = ImageDraw.Draw(im)
        for _ in range(count):
            a = r.normal(.5, .9) if r.random() < .6 else r.uniform(0, 3.14); L = r.lognormal(4.6, .8) * 2; x, y = r.uniform(0, 2 * n, 2); c = r.normal(0, .0012); pts = [(x + np.cos(a + c * t) * t, y + np.sin(a + c * t) * t) for t in np.linspace(0, L, 9)]
            for ox in (0, -2 * n): 
                for oy in (0, -2 * n): d.line([(p + ox, q + oy) for p, q in pts], fill=int(r.uniform(40, 220)), width=w * 2)
        out = np.maximum(out, np.asarray(im.resize((n, n), Image.LANCZOS), np.float32) / 255)
    return out

def bake_tiles():
    from PIL import Image
    LIB.mkdir(parents=True, exist_ok=True); save16(LIB / "planish.png", planish_tile()); save16(LIB / "chisel.png", chisel_tile()); Image.fromarray((scratch_tile() * 255).astype(np.uint8)).save(LIB / "scratch.png")
    for k in SCAN:
        if (TEX / k).exists():
            try: _stats(k)
            except FileNotFoundError: pass



# ------------------------------------------------------------------------------------------------ browser maps
def lin(a): return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def srgb(a): a = np.clip(a, 0, 1); return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
def sstep(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
mixc = lambda a, b, f: np.asarray(a) * (1 - f[..., None]) + np.asarray(b) * f[..., None]


class Tile:
    """A periodic patch in numpy: row 0 is the top (largest v). Size in cubits, n pixels square."""
    def __init__(s, U, Vv, n, seed=0): s.U, s.V, s.n = U, Vv, n; s.seed = seed; s.u, s.v = np.meshgrid((np.arange(n) + .5) / n * U, (1 - (np.arange(n) + .5) / n) * Vv); s.sl = np.zeros((n, n, 2), np.float32)
    def load(s, id, kind, reps=1, mode="RGB", offs=None):
        """Scan repeated `reps` (across, up) times; offs = per-pixel shift in scan widths, used to give each block its own patch."""
        from PIL import Image
        rx, ry = (reps, reps) if np.isscalar(reps) else reps; im = Image.open(scan(id, kind)).convert(mode); w, h = max(8, round(s.n / rx)), max(8, round(s.n / ry)); a = np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255
        y, x = np.mgrid[:s.n, :s.n]; 
        if offs is not None: x = x + (offs[..., 0] * w).astype(int); y = y + (offs[..., 1] * h).astype(int)
        return a[(y * h * ry // s.n if False else y) % h, x % w]
    def lum(s, id, reps, offs=None): a = lin(s.load(id, "col", reps, offs=offs)) @ np.array([.2126, .7152, .0722]); return a / a.mean()
    def nz(s, lo, hi, beta=1.6, k=0): return field(s.n, beta, lo, hi, s.seed * 31 + k)
    def slopes(s, id, reps, strength, offs=None): a = s.load(id, "nor", reps, offs=offs) * 2 - 1; s.sl += a[..., :2] / np.maximum(a[..., 2:], .2) * strength
    def height(s, h): s.sl += np.stack([-(np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * s.U / s.n), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * s.V / s.n)], -1)
    def cells(s, cols, rows, jw):
        """Coursed units in a periodic patch. Same fields as G.cells."""
        r = np.random.default_rng(s.seed + 77); H = s.V / rows; ri = np.minimum((s.v / H).astype(int), rows - 1); id, x, x1 = np.zeros((s.n, s.n), int), np.zeros((s.n, s.n)), np.zeros((s.n, s.n))
        for k in range(rows):
            c = np.sort((np.arange(cols) + r.uniform(-jw / 2, jw / 2, cols) + r.random()) / cols * s.U % s.U); m = ri == k; q = np.searchsorted(c, s.u[m], side="right") - 1; a = np.where(q < 0, c[-1] - s.U, c[q]); b = np.append(c, c[0] + s.U)[q + 1]; id[m] = (q % cols) + k * cols; x[m] = s.u[m] - a; x1[m] = b - s.u[m]
        y, y1 = s.v - ri * H, (ri + 1) * H - s.v; du, dv = np.minimum(x, x1), np.minimum(y, y1); rnd = lambda k: np.random.default_rng(s.seed * 97 + k).random(cols * rows)[id]; return dict(id=id, x=x, y=y, x1=x1, y1=y1, du=du, dv=dv, d=np.minimum(du, dv), r=rnd, off=np.stack([rnd(901), rnd(902)], -1))
    def normal(s): z = np.ones((s.n, s.n)); v = np.stack([s.sl[..., 0], s.sl[..., 1], z], -1); return v / np.linalg.norm(v, axis=-1, keepdims=True) * .5 + .5
    def lib(s, name, size, offs=None, swap=None):
        """Process tile laid at `size` cubits, bilinear. swap: per-pixel mask that turns it a quarter."""
        from PIL import Image
        a = np.asarray(Image.open(LIB / f"{name}.png"), np.float32); a /= a.max(); m = a.shape[0]; u, v = s.u / size, s.v / size
        if swap is not None: u, v = np.where(swap, v, u), np.where(swap, u, v)
        if offs is not None: u, v = u + offs[..., 0], v + offs[..., 1]
        x, y = u * m, v * m; i, j = np.floor(x).astype(int), np.floor(y).astype(int); f, g = x - i, y - j; A = lambda q, w: a[(-1 - w) % m, q % m]; return A(i, j) * (1 - f) * (1 - g) + A(i + 1, j) * f * (1 - g) + A(i, j + 1) * (1 - f) * g + A(i + 1, j + 1) * f * g


def w_goldwall():
    t = Tile(7., 7.8, 2048, 1); c = t.cells(4, 6, .35); d = c["d"]; slack = sstep(d, 0, .45); warp = t.nz(4, 14, 1.5) * .0062 * slack; pl = t.lib("planish", 1.) * .00042; lap = (sstep(c["x"], 0, .008) + sstep(c["y"], 0, .008)) * .0014; r = np.full(d.shape, 9.); rg = np.random.default_rng(4).random((64, 128, 2)) - .5
    for a, b in ((t.v, c["x"]), (t.u, c["y"])): q = a / .15; i = np.floor(q).astype(int); j = rg[c["id"] % 64, i % 128]; r = np.minimum(r, np.hypot((q - i - .5 - j[..., 0] * .4) * .15, b - .034 - j[..., 1] * .014))
    h = warp + pl + lap + np.sqrt(np.maximum(1 - (r / .0095) ** 2, 0)) * .0026 - np.exp(-(r / .034) ** 2) * .0024; t.height(h); t.slopes("Metal048B", 5, .35); sm = t.load("Metal048B", "rough", 5, "L"); sm = sm - sm.mean(); cl = t.nz(2, 60, 1.6, 3); scr = t.lib("scratch", 2.2); film = sstep(cl, .1, 2.4)
    dust = np.clip(sstep(-d, -.022, 0) * .55 + sstep(-r, -.022, -.0085) * .4 + film * .12, 0, .7); col = mixc(GOLD, (.97, .66, .262), c["r"](8)); col = mixc(col, (.80, .50, .20), np.clip(film * .5 + scr * .1, 0, 1)); col = mixc(col, DUST, dust * .45); return t, col, .19 + (c["r"](7) - .5) * .07 + sm * .55 + cl * .025 + scr * .10 + dust * .25, 1.

def w_metal(name):
    if name in ("gold", "goldRelief", "silver"):
        t = Tile(2.7, 2.7, 1024, 2 + (name == "goldRelief") + 3 * (name == "silver")); id = "Metal049B" if name == "silver" else "Metal048B"; t.height(t.nz(2, 7, 1.3) * .0011 + t.lib("planish", .9 if name != "goldRelief" else .54) * .00022); t.slopes(id, 2, .3); sm = t.load(id, "rough", 2, "L"); scr = t.lib("scratch", 2.7); cl = t.nz(1, 40, 1.6, 3); base, deep = ((SILVER, (.70, .67, .61)) if name == "silver" else (GOLD, (.80, .50, .19))); return t, mixc(base, deep, np.clip(.18 + cl * .14 + scr * .15, 0, 1)), .185 + (sm - sm.mean()) * .5 + cl * .025 + scr * .1, 1.
    dark = name == "bronzeDark"; t = Tile(4.05, 4.05, 1024, 7 + dark); big, fine = t.nz(1, 60, 1.7), t.nz(14, 300, 1.2, 2); pat = t.lum("Metal047B", 3); pat = np.clip((pat - .4) / 1.4, 0, 1); film = np.clip((.74 if dark else .56) + (pat - .5) * .30 + big * .055 + fine * .02, 0, 1); ver = sstep(big * .7 + t.nz(6, 200, 1.4, 5) * .5, 1.3 if dark else 1.8, 2.9) * .45; col = mixc(mixc(BRONZE, (.87, .61, .345), sstep(big, -2, 2)), np.array((.29, .165, .082)), film); col = mixc(col, (.16, .32, .25), ver); scr = t.lib("scratch", 2.025)
    t.height(t.nz(2, 8, 1.4, 6) * .0018 + t.lib("planish", 1.35) * .0006 + fine * .00022); t.slopes("Metal008", 2, .6); sm = t.load("Metal008", "rough", 2, "L"); return t, col, .22 + film * .22 + ver * .4 + (sm - sm.mean()) * .5 + scr * .12, .96 if dark else 1.

def w_stone(name):
    pave = name == "paving"; W, H, cols, rows = (1.9, 1.5, 4, 5) if pave else (2.3, 1., 4, 9); t = Tile(W * cols, H * rows, 2048 if name != "stoneDark" else 1024, {"stone": 11, "stoneDark": 12, "paving": 13}[name]); c = t.cells(cols, rows, .55); fine, mid = t.nz(40, 500, 1.1), t.nz(9, 200, 1.5, 2)
    d = c["d"] + fine * .0016 + mid * .0018 - sstep(mid, 1.2, 2.6) * .016; joint = sstep(-d, -.010, -.002) if not pave else sstep(-d, -.02, -.004); margin = .155 + (c["r"](1) - .5) * .04; inb = sstep(d, margin - .012, margin + .022); swap = (c["du"] < c["dv"]) & (inb < .5) | (inb >= .5) & (c["r"](3) > .5); tool = t.lib("chisel", 2., c["off"], swap); worn = sstep(t.nz(2, 40, 1.6, 3), -.8, 1.)
    rock = t.load("worn_rock_natural_01", "disp", (2, 2), "L", c["off"]); h = joint * -.020 + inb * (.009 if name == "stone" else 0) * (.5 + c["r"](5)) + tool * (.0022 if pave else .0052) * (1 - worn * (.85 if pave else .55)) + rock * .010 - sstep(-d, -.03, 0) * .004 + mid * .0009 + (c["r"](7) - .5) * .006; t.height(h)
    base, honey, pale = {"stone": ((.62, .505, .345), (.56, .41, .235), (.71, .62, .48)), "stoneDark": ((.50, .40, .265), (.44, .325, .19), (.58, .49, .355)), "paving": ((.49, .40, .275), (.42, .32, .20), (.58, .50, .37))}[name]; tone = mixc(mixc(base, honey, sstep(c["r"](10), .45, 1.) * .85), pale, sstep(c["r"](11), .5, 1) * .8)
    k = (1 + (t.lum("Travertine009", (3, 3), c["off"]) - 1) * .7) * (1 + (t.lum("worn_rock_natural_01", (2, 2), c["off"]) - 1) * .38) * (.93 + tool * .10) * (.94 + c["r"](12) * .12); col = tone * k[..., None]; col = mixc(col, (.45, .27, .11), sstep(t.nz(4, 200, 1.5, 7), .6, 2.) * sstep(c["r"](14), .55, .8) * .4); dirt = np.clip(joint * .8 + sstep(-d, -.05, 0) * .22, 0, 1); return t, mixc(col, (.17, .125, .08) if not pave else (.30, .215, .13), dirt * .8), .86 - worn * (.10 if not pave else .28) + dirt * .1, 0.

def w_wood(name):
    id, target, con, W = WOODS[name]; t = Tile(4 * W, 2 * S2C[id], 1024, 20 + list(WOODS).index(name)); from PIL import Image
    im = Image.open(scan(id, "col")).convert("RGB"); im = im.rotate(90, expand=True) if id != "Wood092" else im; pw, ph = round(S2C[id] / t.U * t.n), t.n // 2; a = lin(np.asarray(im.resize((pw, ph), Image.LANCZOS), np.float32) / 255); y, x = np.mgrid[:t.n, :t.n]; b = np.minimum((t.u / W).astype(int), 3); rg = np.random.default_rng(t.seed); ox, oy, tn = rg.integers(0, pw, 4)[b], rg.integers(0, ph, 4)[b], rg.random(4)[b]; s = a[(y + oy) % ph, (x + ox) % pw]; l = s @ np.array([.2126, .7152, .0722]); k = l / l.mean()
    fig = np.maximum((k - 1) * con + 1, .12); hue = s * (np.array(target) / s.reshape(-1, 3).mean(0)); d = np.minimum(t.u - b * W, (b + 1) * W - t.u); gap = sstep(-d, -.007, -.001); fib = np.repeat(np.random.default_rng(3).standard_normal((1, t.n)), t.n, 0) * .3 + t.nz(60, 400, .6); col = (np.array(target) * fig[..., None] * .55 + hue * .45) * (.80 + tn * .4)[..., None]; col = mixc(col, (.045, .026, .014), gap * .85); t.height(k * .0012 + fib * .00012 - gap * .02 - sstep(-d, -.035, 0) * .004); return t, col, .50 + (1 - fig) * .14 + t.nz(1, 30, 1.6, 8) * .03 + gap * .2, 0.

def w_cloth(name):
    id, col0, _, _ = CLOTH[name]; coarse = name in ("goatHair", "tent"); reps = 3 if not coarse else 2; size = S2C[id] * (1.7 if coarse else 1) * reps; t = Tile(size, size, 1024, 40 + list(CLOTH).index(name)); k = 1 + (t.lum(id, reps) - 1) * (1.4 if coarse else .9); y = np.fft.irfft(np.fft.rfft(np.random.default_rng(5).standard_normal(t.n)) * (np.arange(t.n // 2 + 1) < 160), t.n); y /= y.std(); slub = (y[None] + np.roll(y, 77)[:, None]) * .5
    col = np.array(col0) * (np.maximum(k, .05) * (1 + slub * .07 + t.nz(1, 8, 1.2) * .045))[..., None]
    if coarse: col = mixc(col, (.13, .085, .05), sstep(slub + t.nz(20, 300, 1., 9) * .5, .9, 2.2) * .4)
    t.slopes(id, reps, 1.3); return t, col, np.full(k.shape, .86), 0.

def w_hide(name):
    red = name == "ramSkin"; t = Tile(8.1 if red else 9.6, 8. if red else 9.6, 1024, 50 + red); c = t.cells(3, 4, .5); d = c["d"] + t.nz(3, 40, 1.6) * .008; blot = t.nz(2, 120, 1.5, 2); cols = ((.30, .032, .018), (.17, .020, .014)) if red else ((.105, .098, .092), (.055, .050, .048)); col = mixc(*cols, sstep(blot, -1, 1)) * (.75 + c["r"](3) * .5)[..., None]; id = "leather_red_02" if red else "fabric_leather_02"; g = t.load(id, "disp", 6, "L"); seam = sstep(-d, -.014, 0); al = np.where(c["du"] < c["dv"], t.v, t.u); st = sstep(-np.abs((al / .05) % 1 - .5), -.3, -.2) * sstep(-np.abs(d - .035), -.012, -.005)
    col = mixc(mixc(col, (.02, .012, .01), seam * .8), (.30, .22, .14), st * .6) * (.8 + g * .4)[..., None]; t.height(-seam * .012 + sstep(-d, -.06, -.02) * .006 + st * .004 + g * .005 + blot * .0022); return t, col, .56 + blot * .04, 0.

def w_misc(name):
    if name in ("sand", "earth"): t = Tile(9., 9., 1024, 60); k = t.lum("coast_sand_01", 2); t.slopes("coast_sand_01", 2, 1.); return t, np.array((.40, .265, .15) if name == "sand" else (.30, .19, .105)) * (k * (1 + t.nz(1, 12, 1.5) * .07))[..., None], np.full(k.shape, .93), 0.
    if name == "bread":
        t = Tile(1., 1., 1024, 61); a, m, f = t.nz(3, 40, 1.7), t.nz(16, 90, .8, 4), t.nz(40, 500, 1., 2); b = np.clip(.34 + a * .10 + sstep(m, .9, 2.3) * .34 + f * .035, 0, 1); xs = (0, .35, .65, .88, 1); cs = np.array([(.60, .40, .20), (.50, .27, .10), (.30, .115, .032), (.115, .038, .012), (.03, .012, .006)]); col = np.stack([np.interp(b, xs, cs[:, i]) for i in range(3)], -1); fl = sstep(t.nz(5, 200, 1.4, 5) + f * .4, .2, 2.4); t.height(a * .0022 + sstep(m, .6, 2.2) * .003 + f * .0005); return t, mixc(col, (.72, .60, .44), fl * .55), .72 + fl * .2, 0.
    if name in ("ash", "ember"):
        t = Tile(2., 2., 1024, 62 + (name == "ember")); a, f = t.nz(2, 200, 1.6), t.nz(20, 500, 1.1, 2); t.height(a * .006 + f * .0012)
        if name == "ash": q = np.clip(.5 + a * .22, 0, 1); xs = (0, .3, .5, .7, 1); cs = np.array([(.03, .027, .025), (.10, .09, .08), (.24, .225, .205), (.46, .44, .41), (.36, .30, .24)]); return t, np.stack([np.interp(q, xs, cs[:, i]) for i in range(3)], -1) * (.85 + f * .1)[..., None], np.full(a.shape, .97), 0.
        hot = sstep(a + f * .3, .2, 1.8); return t, mixc((.03, .026, .024), (1., .16, .012), hot) + (np.array((0., .30, .03)) * sstep(hot, .6, 1.)[..., None]), np.full(a.shape, .9), 0.
    if name == "charred":  # burnt logs: U around, V along; checked charcoal, ash bloom, a few live cracks
        t = Tile(1.6, 1.6, 1024, 70); r = np.random.default_rng(5); nu, nv = 14, 9; wx, wy = t.nz(4, 60, 1.4, 1) * .035, t.nz(4, 60, 1.4, 2) * .035; x, y = (t.u + wx) / t.U * nu, (t.v + wy) / t.V * nv; i, j = np.floor(x).astype(int), np.floor(y).astype(int); P_ = r.uniform(.12, .88, (nv, nu, 2)); D = []
        for a in (-1, 0, 1):
            for b in (-1, 0, 1): c = P_[(j + b) % nv, (i + a) % nu]; D.append(np.hypot((i + a + c[..., 0] - x) * .9, (j + b + c[..., 1] - y)))
        D = np.sort(np.array(D), 0); e = D[1] - D[0]; cr = 1 - sstep(e, .0, .13); f, m = t.nz(20, 500, 1.1, 3), t.nz(2, 60, 1.6, 4); t.height(-cr * .016 + f * .0010 + m * .003); col = mixc((.030, .026, .023), (.055, .046, .040), sstep(f, -1, 2)); col = mixc(col, (.42, .40, .37), sstep(m + f * .5, .7, 2.4) * (1 - cr) * .75); return t, mixc(col, (.006, .005, .004), cr * .8), .74 + f * .05, 0.
    if name == "skin": t = Tile(.5, .5, 1024, 64); a, f = t.nz(3, 40, 1.4), t.nz(80, 480, .4, 2); t.height(f * .00012); return t, mixc((.36, .175, .095), (.27, .105, .055), sstep(a, -1.5, 1.5)), .47 + a * .03, 0.
    if name == "hair": t = Tile(.5, .5, 1024, 65); s = np.random.default_rng(1).standard_normal(1024); s = np.convolve(np.tile(s, 3), [.25, .5, .25], "same")[1024:2048][None] + t.nz(2, 30, 1.) * .3; t.height(np.repeat(s[:1], 1024, 0) * .0006 if s.shape[0] == 1 else s * .0006); return t, mixc((.012, .007, .004), (.045, .026, .015), sstep(s, -1.5, 1.5)), np.full(s.shape, .5), 0.
    if name == "incense": t = Tile(.5, .5, 1024, 66); a = t.nz(3, 300, 1.4); t.height(a * .0012); return t, mixc((.80, .55, .22), (.86, .78, .62), sstep(a, -1.2, 1.)), .5 + sstep(a, -.5, 1) * .3, 0.
    t = Tile(.4, .4, 1024, 67); w = (t.v * 15 + t.nz(1, 14, 1.8) * .16) % 1; xs = (0, .42, .47, .56, .63, .68, .75, 1); cs = np.array([(.008, .006, .005), (.012, .008, .006), (.19, .07, .03), (.62, .56, .48), (.60, .52, .42), (.10, .035, .016), (.008, .006, .005), (.008, .006, .005)]); return t, np.stack([np.interp(w, xs, cs[:, i]) for i in range(3)], -1), np.full(w.shape, .1), 0.

RECIPE = {"goldWall": w_goldwall, **{k: (lambda k=k: w_metal(k)) for k in ("gold", "goldRelief", "silver", "bronze", "bronzeDark")}, **{k: (lambda k=k: w_stone(k)) for k in ("stone", "stoneDark", "paving")}, **{k: (lambda k=k: w_wood(k)) for k in WOODS}, **{k: (lambda k=k: w_cloth(k)) for k in ("linen", "goatHair", "tent", "blue", "purple", "scarlet")}, **{k: (lambda k=k: w_hide(k)) for k in ("ramSkin", "tachash")}, **{k: (lambda k=k: w_misc(k)) for k in ("earth", "sand", "bread", "ash", "ember", "skin", "hair", "incense", "onyx", "charred")}}
PLAIN = {"flame": dict(baseColor=(.0, .0, .0), metalness=0., roughness=1., emissive=(1., .42, .09), emissiveIntensity=3.), "water": dict(baseColor=(.10, .20, .20), metalness=0., roughness=.03, opacity=.72), "dark": dict(baseColor=(.006, .005, .004), metalness=0., roughness=1.), **{k: dict(baseColor=c, metalness=0., roughness=.08) for k, (c, _, _) in GEMS.items()}}

def save_webp(path, a, limit=450_000):
    from PIL import Image
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    for q in (92, 88, 84, 80, 75, 70, 64, 58, 52, 46, 40, 34, 28):
        im.save(path, quality=q, method=5)
        if path.stat().st_size <= limit: return q
    return q

def bake_web(only=None):
    """public/assets/tex/<name>_{diff,nor,rough}.webp and tiles.json. Linear colour = diff (sRGB) * baseColor; roughness = rough * factor."""
    WEB.mkdir(parents=True, exist_ok=True); f = WEB / "tiles.json"; T = json.loads(f.read_text()) if f.exists() else {}
    for name, make in RECIPE.items():
        if only and name not in only: continue
        t, col, rough, metal = make(); base = np.clip(np.percentile(col.reshape(-1, 3), 99, axis=0), .004, 1.); rough = np.clip(rough, .06, 1.); rf = float(min(1., np.percentile(rough, 99.5))); q = [save_webp(WEB / f"{name}_diff.webp", srgb(col / base)), save_webp(WEB / f"{name}_nor.webp", t.normal()), save_webp(WEB / f"{name}_rough.webp", rough / rf)]
        T[name] = dict(tile=[round(t.U, 4), round(t.V, 4)], baseColor=[round(float(x), 4) for x in base], metalness=metal, roughness=round(rf, 3), maps={k: f"{name}_{k}.webp" for k in ("diff", "nor", "rough")}); print(name, t.U, t.V, "quality", q, flush=True)
        if name == "ember": T[name].update(emissive=[1., 1., 1.], emissiveIntensity=2.5, emissiveMap="ember_diff.webp")
    for k, v in PLAIN.items(): T[k] = {"tile": None, "maps": None, **v}
    for k in ("linenCherub", "veil", "screen"): T[k] = {**T["linen"], "baseColor": [round(x, 4) for x in CLOTH[k][1]], "woven": f"woven_{k}"} if "linen" in T else {}
    T["_note"] = "Tile sizes in cubits, UVs in cubits, wood grain runs along V. Linear colour = sRGB map x baseColor, roughness = map x roughness. Normal maps are OpenGL (+Y up)."; f.write_text(json.dumps(T, indent=1) + "\n")


if __name__ == "__main__" and "bake" in sys.argv: bake_tiles(); bake_web()
elif __name__ == "__main__" and "web" in sys.argv: bake_web(sys.argv[2:] or None)
