"""Second half of a large render. A 4096 pixel panorama with its helper passes, and cleaning the noise in it, needs several GB on top of
the scene, more than a small computer has. So `render_world.py --raw` stores the light itself in upright strips that overlap, and this
script, in a new process without the scene, cleans each strip, applies the camera settings stored beside it and fades them together.

  python studio/develop.py <folder>/<name> ...      reads <name>.exr or <name>.0.exr and so on, writes <name>.png and removes the raw files (--keep leaves them)
  python studio/develop.py --seam <folder>/<name>       lays <name>.seam.exr, from render_world.py --raw --seam, over the join of the finished picture
  python studio/develop.py --patch <folder>/<name>-<who>~idle   lays that person, from render_world.py --only-poses --pose idle, over the finished picture
"""
import json, pathlib, struct, subprocess, sys, time
import bpy


SEAM = 256  # half the width of the strip across the join


def store(path, whole=0):
    """Set the scene up to write raw light and the denoiser's helper passes, and note the camera settings."""
    s = bpy.context.scene; v = s.view_settings; path = pathlib.Path(path); path = path.with_name(path.name.removesuffix(".png") + ".exr"); s.cycles.use_denoising = False
    for l in s.view_layers: l.cycles.denoising_store_passes = True
    i = s.render.image_settings; i.media_type = "MULTI_LAYER_IMAGE"; i.file_format = "OPEN_EXR_MULTILAYER"; i.color_depth = "16"; i.exr_codec = "ZIP"; s.render.filepath = str(path)
    keys = ("view_transform", "look", "exposure", "gamma", "use_white_balance", "white_balance_temperature", "white_balance_tint")
    path.with_suffix(".view.json").write_text(json.dumps({"whole": whole, "display": s.display_settings.display_device, **{k: getattr(v, k) for k in keys}})); return path


def size(path):
    """Width and height from the header: Blender gives 0 x 0 for a file with several layers."""
    b = open(path, "rb").read(65536); k = b"dataWindow\0box2i\0"; x0, y0, x1, y1 = struct.unpack_from("<4i", b, b.index(k) + len(k) + 4); return x1 - x0 + 1, y1 - y0 + 1


def strips(w, wide=1400, over=128):
    """Left and right edge of each strip."""
    n = max(1, round(w / wide)) if w > 2048 else 1; c = [round(i * w / n) for i in range(n + 1)]; return [(max(0, c[i] - over), min(w, c[i + 1] + over)) for i in range(n)]


def develop(path, keep=False, over=128):
    import numpy as np
    from PIL import Image
    path = pathlib.Path(path); t = time.time(); many = sorted(path.parent.glob(f"{path.name}.[0-9].exr")); raw = many or [path.with_name(path.name + ".exr")]; at = [size(f) for f in raw]; h = at[0][1]
    w = at[0][0]
    if many: w = json.loads(raw[0].with_suffix(".view.json").read_text())["whole"]; assert len(raw) == len(strips(w)) and [b - a for a, b in strips(w)] == [a for a, _ in at], "strips are missing"
    for f in raw if many else []:  # one process for each strip: cleaning takes 5 GB at 8192 pixels, and a process keeps what it once held
        if not f.with_suffix(".clean.png").exists(): subprocess.run([sys.executable, __file__, "--clean", str(f)], check=True, stdout=subprocess.DEVNULL)
    whole = np.zeros((h, w, 3), np.float32); weight = np.zeros((1, w, 1), np.float32)
    for f, (x0, x1) in zip(raw, strips(w) if many else [(0, w)]):
        p = f.with_suffix(".clean.png"); many or clean(f, p, x1 - x0, h); a = np.asarray(Image.open(p).convert("RGB"), np.float32); x = np.arange(x0, x1) + .5
        k = np.ones(x1 - x0, np.float32); k = np.minimum(k, (x - x0) / (2 * over)) if x0 else k; k = np.minimum(k, (x1 - x) / (2 * over)) if x1 < w else k; k = k[None, :, None]; whole[:, x0:x1] += a * k; weight[:, x0:x1] += k
    Image.fromarray(np.clip(whole / weight + .5, 0, 255).astype(np.uint8)).save(path.with_name(path.name + ".png")); print(f"[develop] {path.name} {w} x {h} in {len(raw)} strips, {time.time() - t:.0f}s", flush=True)
    [f.with_suffix(".clean.png").unlink() for f in raw]
    if not keep: [q.unlink() for f in raw for q in (f, f.with_suffix(".view.json"))]


def seam(path, keep=False):
    """The left and right edge of a panorama meet behind the viewer. The cleaning cannot see across, and in the gold rooms that left a faint
    upright line. Lay the strip that was rendered across the join over the finished picture and fade it out on both sides."""
    import numpy as np
    from PIL import Image
    path = pathlib.Path(path); f = path.with_name(path.name + ".seam.exr"); o = path.with_name(path.name + ".png"); n, h = size(f); assert n == 2 * SEAM
    p = f.with_suffix(".clean.png"); clean(f, p, n, h); b = np.asarray(Image.open(p).convert("RGB"), np.float32); p.unlink(); a = np.asarray(Image.open(o).convert("RGB"), np.float32); w = a.shape[1]; assert a.shape[0] == h
    a = np.roll(a, w // 2, 1); at = slice(w // 2 - SEAM, w // 2 + SEAM); x = np.abs(np.arange(n) + .5 - SEAM) / SEAM; k = np.clip((.9 - x) / .6, 0, 1)[None, :, None]; k = k * k * (3 - 2 * k)
    a[:, at] = a[:, at] * (1 - k) + b * k; Image.fromarray(np.clip(np.roll(a, -(w // 2), 1) + .5, 0, 255).astype(np.uint8)).save(o); print(f"[develop] {path.name} join laid over", flush=True)
    if not keep: [q.unlink() for q in (f, f.with_suffix(".view.json"))]


def patch(path, door=False, edge=24):
    """Lay one person over the finished panorama again, when only the person changed. The piece fades out over `edge` pixels, inside the margin around the person.
    `door`: the view out of a doorway. It ends sharply at the sides, and gold that stands in front of it there (door leaves and their carvings) stays."""
    import numpy as np
    from PIL import Image
    path = pathlib.Path(path); st, who = path.name.split("~")[0].rsplit("-", 1); o = path.with_name(st + ".png"); a = np.asarray(Image.open(o).convert("RGB"), np.float32).copy(); b = np.asarray(Image.open(path.with_name(path.name + ".png")).convert("RGB"), np.float32)
    H, W = a.shape[:2]; h, w = b.shape[:2]; x, y0, x1, y1 = json.loads(path.with_name(path.name + ".json").read_text()); y = H - y1; assert (x1 - x, y1 - y0) == (w, h), "the piece was rendered at another size"
    turn = W // 2 if x < 0 else 0; a = np.roll(a, turn, 1); x += turn  # a piece across the join behind the viewer
    ramp = lambda n: np.clip((np.minimum(np.arange(n), np.arange(n)[::-1]) + .5) / edge, 0, 1); k = np.minimum(ramp(h)[:, None], ramp(w)[None])[..., None]; k = k * k * (3 - 2 * k); part = a[y:y + h, x:x + w]
    if door: v = ramp(h)[:, None, None]; v = v * v * (3 - 2 * v); gold = np.clip((part[..., :1] - part[..., 2:] - 14) / 26, 0, 1); gold[:, 16:-16] = 0; k = np.repeat(v, w, 1) * (1 - gold)
    print(f"[develop] {who} laid over {o.name}, rim differs by {np.abs(part - b)[(k < .5)[..., 0]].mean():.1f} of 255", flush=True); a[y:y + h, x:x + w] = part * (1 - k) + b * k; a = np.roll(a, -turn, 1); Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8)).save(o)


def clean(path, out, w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; im = bpy.data.images.load(str(path))
    g = bpy.data.node_groups.new("develop", "CompositorNodeTree"); g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); s.compositing_node_group = g
    a, d, o = (g.nodes.new(k) for k in ("CompositorNodeImage", "CompositorNodeDenoise", "NodeGroupOutput")); a.image = im; name = {q.name: q for q in a.outputs}
    pick = lambda *k: next(name[n] for n in name if all(x in n for x in k))
    noisy = next((name[n] for n in name if n in ("Noisy Image", "Combined", "Image")), None); assert noisy is not None, list(name)
    for q, to in ((noisy, "Image"), (pick("Denoising", "Albedo"), "Albedo"), (pick("Denoising", "Normal"), "Normal")): g.links.new(q, d.inputs[to])
    g.links.new(d.outputs["Image"], o.inputs[0])
    c = json.loads(path.with_suffix(".view.json").read_text()); s.display_settings.display_device = c.pop("display"); v = s.view_settings; v.view_transform = c.pop("view_transform"); c.pop("whole", None)
    for k, x in c.items(): setattr(v, k, x)
    r = s.render; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100; r.use_compositing = True; r.image_settings.file_format = "PNG"; r.filepath = str(out)
    q = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(q); s.camera = q; r.engine = "BLENDER_WORKBENCH"; bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--clean" in sys.argv: f = pathlib.Path(sys.argv[-1]); clean(f, f.with_suffix(".part.png"), *size(f)); f.with_suffix(".part.png").replace(f.with_suffix(".clean.png")); sys.exit()
    for p in [x for x in sys.argv[1:] if not x.startswith("--")]: patch(p, "--door" in sys.argv) if "--patch" in sys.argv else (seam if "--seam" in sys.argv else develop)(p, "--keep" in sys.argv)
