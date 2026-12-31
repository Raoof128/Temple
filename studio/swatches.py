"""Material swatches: a 1.5 cubit slab and a turned, bevelled form for each material.

  python swatches.py sun  gold,goldWall,bronze [out.png]
  python swatches.py lamp gold,goldWall,bronze [out.png]
  python swatches.py sheet                       every library material in both lights, joined into swatches.png
"""
import math, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import bpy, bmesh, core, materials, prop_lib as P, sky
from mathutils import Vector

FLAME = sky.LAMP


def station(name, x, y=0., z=0.):
    """Slab and form for one material, standing at (x, y, z)."""
    m = materials.get(name); cloth = name in materials.CLOTH
    if cloth:  # hung cloth, so folds show the weave turning
        f = lambda s, t: (s, .10 * math.sin(s * 9 + t * .6) * (.35 + .65 * t) + .03 * math.sin(s * 23 + 1), 1.55 - 1.5 * t)
        slab = P.grid(f, 140, 60, (0, 1.5), (0, 1), uvs=(1.5 * 1.25, 1.5)); slab.location = (x - .95, .25, 0)
    else:
        slab = P.box(1.5, .16, 1.5, bevel=.018, seg=3); slab.location = (x - .22, .32, .75); slab.rotation_euler = (math.radians(-9), 0, math.radians(6))
    prof = [(0, 0), (.24, 0), (.27, .03), (.27, .08), (.17, .13), (.15, .19), (.27, .33), (.33, .47), (.31, .60), (.20, .70), (.18, .74), (.235, .79), (.225, .82), (.17, .79), (0, .76)]
    form = P.lathe(prof, 72, sharp=False); form.location = (x + .62, -.62, 0)
    for o in (slab, form):
        o.location.y += y; o.location.z += z
        o.data.materials.append(m)
        if name in materials.WOODS: materials.prepare(o)


def stage(light, names):
    s = core.reset(); gap = 2.35; two = len(names) > 4; per = (len(names) + 1) // 2 if two else len(names); mid = (per - 1) * gap / 2
    for i, n in enumerate(names): station(n, i % per * gap - mid, 1.5 * (i >= per), 1.45 * (i >= per))
    if two: b = P.box(per * gap + .6, 2.2, 1.45, .03); b.location = (0, 1.6, .725); b.data.materials.append(materials.get("stoneDark"))
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
    wide = per * gap
    if light == "sun":
        t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = bpy.data.images.load(str(core.TEX / "goegap" / "goegap.hdr")); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value[2] = math.radians(-35)
        c = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(c.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0]); nt.links.new(t.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .9
        fl = P.box(60, 60, .1); fl.location.z = -.05; fl.data.materials.append(materials.get("sand")); s.view_settings.exposure = -.2
    else:
        bg.inputs[1].default_value = .0; deep = max(wide * 1.45, 4.2) + 6; room = P.box(wide + 5, deep, 6); room.location = (0, 3.6 - deep / 2, 3); room.data.materials.append(materials.get("cedar")); materials.prepare(room)
        fl = P.box(wide + 5, deep, .02); fl.location = (0, 3.6 - deep / 2, -.0); fl.data.materials.append(materials.get("stoneDark"))
        for i in range(7):
            for x, y, z in ((-mid - 1.5 + i * (wide + .8) / 6, -3.1 - .25 * math.cos(i), 2.3 + .12 * math.sin(i * 2)),):
                l = bpy.data.lights.new("flame", "POINT"); l.shadow_soft_size = .035; l.energy = 9; l.use_nodes = True; e = l.node_tree.nodes["Emission"]; b = l.node_tree.nodes.new("ShaderNodeBlackbody"); b.inputs[0].default_value = FLAME; l.node_tree.links.new(b.outputs[0], e.inputs[0])
                o = bpy.data.objects.new("flame", l); o.location = (x, y, z); s.collection.objects.link(o)
        s.view_settings.exposure = 1.4; s.view_settings.use_white_balance = True; s.view_settings.white_balance_temperature, s.view_settings.white_balance_tint = sky.BALANCE
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); s.collection.objects.link(o); s.camera = o; c.lens = 50; c.clip_start = .02
    d = max(wide * 1.45, 4.2); o.location = (.0, -d, 1.55 + d * .06); o.rotation_euler = (Vector((0, 0, 1.4 if two else .68)) - o.location).to_track_quat("-Z", "Y").to_euler()
    return s


def shoot(light, names, out, spp=32):
    stage(light, names); core.render(out, *((700, 560) if len(names) == 1 else (800, 270 if len(names) <= 4 else 500)), spp)


if __name__ == "__main__":
    if sys.argv[1] == "sheet":
        from PIL import Image
        names = [n for n in materials.NAMES if n != "dark"]; rows = []; start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        for i in range(0, len(names), 6):
            for l in ("sun", "lamp"): 
                p = core.SHOTS / f"sw_{l}_{i:02}.png"; rows.append(p)
                if i >= start: shoot(l, names[i:i + 6], p)
        im = [Image.open(p).convert("RGB") for p in rows]; W = max(i.width for i in im); S = Image.new("RGB", (W, sum(i.height for i in im))); y = 0
        for i in im: S.paste(i, (0, y)); y += i.height
        S.save(core.SHOTS / "swatches.jpg", quality=90)
    else: shoot(sys.argv[1], sys.argv[2].split(","), sys.argv[3] if len(sys.argv) > 3 else core.SHOTS / f"sw_{sys.argv[1]}.png")
