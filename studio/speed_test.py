"""How fast can this computer render? Needs no working files, only Blender's Python module.

  TEMPLE_GPU=METAL python studio/speed_test.py      on a Mac with Apple silicon
  python studio/speed_test.py                       processor only

It path-traces a small gold-lined room lit by lamps, which is the slowest kind of view in this project,
and repeats it for about four minutes, because a computer without a fan can slow down as it warms up.
"""
import sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bpy, core

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 240
W, H, SPP = 768, 384, 32


def material(name, colour, rough, metal=0.0, glow=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*colour, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if glow: b.inputs["Emission Color"].default_value = (1, .55, .2, 1); b.inputs["Emission Strength"].default_value = glow
    if metal:  # hammered surface
        t = m.node_tree; n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 6; p = t.nodes.new("ShaderNodeBump"); p.inputs["Strength"].default_value = .25
        t.links.new(n.outputs[0], p.inputs["Height"]); t.links.new(p.outputs[0], b.inputs["Normal"])
    return m


s = core.reset(); gold = material("gold", (1, .72, .3), .28, 1); linen = material("linen", (.7, .66, .58), .9); flame = material("flame", (1, .6, .2), .5, glow=60)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 5)); room = bpy.context.object; room.scale = (10, 20, 10); room.data.materials.append(gold)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 9.5, 5), rotation=(1.5708, 0, 0)); veil = bpy.context.object; veil.scale = (9.8, 9.8, 1); veil.data.materials.append(linen)
for i in range(7):
    x = (i - 3) * .8; h = 3.2
    bpy.ops.mesh.primitive_cylinder_add(radius=.09, depth=h, location=(x, 3, h / 2), vertices=48); bpy.context.object.data.materials.append(gold)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.12, location=(x, 3, h + .16)); bpy.context.object.scale = (.6, .6, 1.5); bpy.context.object.data.materials.append(flame)
cam = bpy.data.cameras.new("eye"); cam.type = "PANO"; cam.panorama_type = "EQUIRECTANGULAR"; eye = bpy.data.objects.new("eye", cam); s.collection.objects.link(eye); eye.location = (0, -5, 3.5); eye.rotation_euler = (1.5708, 0, 0); s.camera = eye
print("[speed] using", core.gpu() or "the processor"); out = core.SHOTS / "speed_test.png"; times = []; start = time.time()
while not times or time.time() - start < SECONDS:
    t = time.time()
    core.render(out, W, H, SPP, 0.0001); times.append(time.time() - t)
    print(f"[speed] picture {len(times)}: {times[-1]:.1f} s", flush=True)
rate = lambda t: W * H * SPP / t / 1e6; n = max(1, len(times) // 4); body = times[1:] or times  # the first picture includes set-up
late = sorted(body[-n:])[len(body[-n:]) // 2]; best = min(body)
print(f"[speed] best {rate(best):.2f} million samples a second, at the end {rate(late):.2f}")
print(f"[speed] a 6144 x 3072 panorama at 48 samples would take about {6144 * 3072 * 48 / rate(late) / 1e6 / 60:.0f} minutes at the final speed (a rough guide: the real scenes are heavier)")
