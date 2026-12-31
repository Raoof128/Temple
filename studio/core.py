"""Shared Blender helpers for the photoreal build. Scene units are cubits, Z up.

Model space (three.js): +X north, +Y up, +Z east.  Blender space: x = X, y = -Z, z = Y.
So in Blender, +Y points west (towards the Holy of Holies) and the doors face -Y.
"""
import contextlib, fcntl, json, math, os, pathlib, subprocess, sys, time
if sys.platform == "darwin": os.environ.setdefault("CYCLES_CONCURRENT_STATES_FACTOR", "0.25")  # must be set before Blender starts its graphics device. On an M2: 1.4 GB instead of 3.2 GB for the same small room, at the same speed
import bpy, numpy as np
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parent
WORK = ROOT / "work"; ASSETS = WORK / "assets"; TEX = WORK / "textures"; SHOTS = WORK / "shots"
for p in (ASSETS, TEX, SHOTS): p.mkdir(parents=True, exist_ok=True)
CUBIT = 0.445  # metres, used only to size scans, people and light falloff
AXES = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def V(x, y, z):
    """Model space point to Blender space."""
    return Vector((x, -z, y))


def gpu():
    """Turn on the graphics card if TEMPLE_GPU names a backend (METAL on a Mac, OPTIX or CUDA on NVIDIA). Returns its name, or None."""
    kind = os.environ.get("TEMPLE_GPU", "").upper()
    if not kind: return None
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try: prefs.compute_device_type = kind
    except TypeError: print(f"[gpu] this Blender has no {kind} support, using the processor", file=sys.stderr); return None
    prefs.refresh_devices(); found = [d for d in prefs.devices if d.type == kind]
    for d in prefs.devices: d.use = d.type == kind
    if not found: print(f"[gpu] no {kind} device found, using the processor", file=sys.stderr); return None
    return found[0].name


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"; s.cycles.device = "GPU" if gpu() else "CPU"
    s.unit_settings.scale_length = CUBIT
    s.view_settings.view_transform = "AgX"
    return s


def plain_material(name):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name); m.use_nodes = True
    return m


def load_model(structure, only=None, skip=(), material=plain_material, max_layer_removed=0):
    """Build the measured model. `only`/`skip` hold component ids or (component, part) pairs."""
    meta = json.loads((WORK / f"{structure}.json").read_text()); raw = (WORK / f"{structure}.bin").read_bytes()
    f32 = lambda r: np.frombuffer(raw, np.float32, r[1], r[0]); u32 = lambda r: np.frombuffer(raw, np.uint32, r[1], r[0])
    hit = lambda s, r: r["component"] in s or (r["component"], r["part"]) in s
    meshes, out, inv = {}, [], AXES.inverted()
    root = bpy.data.collections.new(structure); bpy.context.scene.collection.children.link(root)
    cols = {}
    for r in meta["records"]:
        if (only and not hit(only, r)) or hit(skip, r) or 0 < r["layer"] <= max_layer_removed: continue
        key = (r["geometry"], r["material"])
        if key not in meshes:
            g = meta["geometries"][r["geometry"]]; p = f32(g["position"]).reshape(-1, 3); i = u32(g["index"])
            me = bpy.data.meshes.new(f"{r['component']}.{r['part']}")
            me.vertices.add(len(p)); me.vertices.foreach_set("co", np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).ravel())
            me.loops.add(len(i)); me.loops.foreach_set("vertex_index", i.astype(np.int32))
            n = len(i) // 3; me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, 3 * n, 3, dtype=np.int32))
            if g["uv"]: me.uv_layers.new(name="UVMap").data.foreach_set("uv", f32(g["uv"]).reshape(-1, 2)[i].ravel())
            me.update(calc_edges=True)
            q = f32(g["normal"]).reshape(-1, 3)[i]; me.normals_split_custom_set(np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1).tolist())
            me.materials.append(material(r["material"])); meshes[key] = me
        col = cols.get(r["component"])
        if not col: col = cols[r["component"]] = bpy.data.collections.new(r["component"]); root.children.link(col)
        for m in f32(r["matrices"]).reshape(-1, 4, 4):
            o = bpy.data.objects.new(f"{r['component']}.{r['part']}", meshes[key]); o.matrix_world = AXES @ Matrix(m.T.tolist()) @ inv
            o["component"], o["part"], o["layer"] = r["component"], r["part"], r["layer"]; col.objects.link(o); out.append(o)
    return out


def bounds(objs):
    """World bounds in Blender space, from vertices."""
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh(); a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); a = a.reshape(-1, 3)
        M = np.array(o.matrix_world); a = a @ M[:3, :3].T + M[:3, 3]; lo = np.minimum(lo, a.min(0)); hi = np.maximum(hi, a.max(0)); e.to_mesh_clear()
    return lo, hi


def save_asset(name, objects, replaces, notes="", fine=0):
    """Write objects (already in their final place) to work/assets/<name>.blend with a sidecar the assembler reads. fine=1: small figures, whose gold keeps its sharp detail."""
    col = bpy.data.collections.new(name)
    for o in objects: col.objects.link(o)
    bpy.data.libraries.write(str(ASSETS / f"{name}.blend"), {col}, fake_user=True, compress=True)
    (ASSETS / f"{name}.json").write_text(json.dumps({"name": name, "replaces": [list(r) for r in replaces], "notes": notes, **({"fine": fine} if fine else {})}, indent=1))


def load_asset(name, material=None):
    with bpy.data.libraries.load(str(ASSETS / f"{name}.blend"), link=False) as (src, dst): dst.collections = [name]
    col = dst.collections[0]; bpy.context.scene.collection.children.link(col)
    for d in [*bpy.data.volumes, *(i for i in bpy.data.images if not i.packed_file)]:  # saved on another computer: look in our own work folder
        old = d.filepath.replace("\\", "/")
        if "/work/" in old and not pathlib.Path(bpy.path.abspath(old)).exists():
            new = WORK / old.split("/work/")[-1]
            if new.exists(): d.filepath = str(new)
            else: print(f"[asset] {name}: missing file {new}", file=sys.stderr)
    side = ASSETS / f"{name}.json"; fine = json.loads(side.read_text()).get("fine", 0) if side.exists() else 0
    for o in col.all_objects if fine else (): o["fine"] = float(fine)  # read by materials.py
    only = json.loads(side.read_text())["replaces"] if side.exists() else []
    for o in col.all_objects if len(only) == 1 else ():  # a part that stands for one thing may leave its name out
        if not o.get("component"): o["component"], o["part"] = only[0]
    if material:  # any material that carries a library name is swapped for the shared one
        for o in col.all_objects:
            for s in o.material_slots:
                base = s.material and s.material.name.split(".")[0].removesuffix("_src")  # the cloth scripts saved gold and bronze as gold_src, bronze_src
                if base and s.material.get("shared", False): s.material = material(base)
    return col


def shared(name):
    """Placeholder that the assembler replaces with materials.get(name). Use this for every library material."""
    m = plain_material(name); m["shared"] = True; return m


def camera(pos, target=None, lens=35, pano=False):
    """Positions in MODEL space (x north, y up, z east), like src/app/views.js."""
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); bpy.context.scene.collection.objects.link(o)
    o.location = V(*pos); c.lens = lens; c.clip_start = 0.02; c.clip_end = 5000
    if pano: c.type = "PANO"; c.panorama_type = "EQUIRECTANGULAR"; o.rotation_euler = (math.pi / 2, 0, 0)  # centre looks along +Y, west
    else: o.rotation_euler = (V(*target) - o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o; return o


def priority(n):
    """Give way to the job that holds the lock. Linux keeps this per thread, so every thread is set."""
    for t in pathlib.Path("/proc/self/task").glob("*"):
        try: os.setpriority(os.PRIO_PROCESS, int(t.name), n)
        except OSError: pass  # the thread has ended, or this user may not raise a priority


def room(gb, minutes, why=""):
    """Wait for free memory, because the system kills the largest job when it runs out. Goes ahead after `minutes`, so nothing waits for ever."""
    f = pathlib.Path("/proc/meminfo")
    if sys.platform == "darwin":  # the limits were chosen on a computer with 16 GB, so a smaller one waits for a smaller amount
        ask = lambda k: int(subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout or 0); size = ask("hw.memsize") / 2 ** 30; gb = min(gb, gb * size / 16)
        free = lambda: ask("kern.memorystatus_level") / 100 * size
    else: free = lambda: int(f.read_text().split("MemAvailable:")[1].split()[0]) / 1048576 if f.exists() else 1e9
    t = time.time()
    while free() < gb and time.time() - t < minutes * 60: time.sleep(5)
    if time.time() - t > 2: print(f"[memory] waited {time.time() - t:.0f}s for {gb} GB, {free():.1f} GB free {why}", file=sys.stderr)


room(4, 10, "to start")
priority(12)  # simulations and modelling wait politely; cpu_lock lifts this for renders


@contextlib.contextmanager
def cpu_lock(why=""):
    """One heavy job at a time on this 4-core box. Wrap every render and long simulation in it."""
    with open(WORK / "cpu.lock", "w") as f:
        t = time.time(); fcntl.flock(f, fcntl.LOCK_EX)
        if time.time() - t > 2: print(f"[lock] waited {time.time() - t:.0f}s {why}", file=sys.stderr)
        room(3, 3, why); priority(0)
        try: yield
        finally: priority(12)


def render(path, w=960, h=600, spp=48, noise=0.03, fmt="PNG", guiding=False, raw=False):
    s = bpy.context.scene; c = s.cycles
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = noise; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 10; c.diffuse_bounces = 5; c.glossy_bounces = 6; c.sample_clamp_indirect = 8; c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = True; c.use_guiding = guiding and c.device == "CPU"  # guiding runs on the processor only
    s.render.use_persistent_data = not raw  # keeping the scene ready for a second render costs memory
    if raw: import develop; path = develop.store(path, w)  # cleaned later by develop.py
    else: s.render.image_settings.media_type = "IMAGE"; s.render.image_settings.file_format = fmt; s.render.filepath = str(path)
    with cpu_lock(str(path)):
        t = time.time(); bpy.ops.render.render(write_still=True); print(f"[render] {path} {time.time() - t:.0f}s")


def neutral_light(strength=1.0):
    """Soft studio light for judging an asset on its own."""
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.7, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.5 * strength
    l = bpy.data.lights.new("key", "SUN"); l.energy = 3 * strength; l.angle = 0.03; o = bpy.data.objects.new("key", l); o.rotation_euler = (0.9, 0.15, -0.7); s.collection.objects.link(o)
