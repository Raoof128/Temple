"""Convert rendered panoramas to WebP for the page and list them in public/photo/index.json.

  python studio/publish_panos.py [folder]                 every view in the folder; the lists are written new
  python studio/publish_panos.py <folder> t-gate,s-sea    only these views; the lists keep all the others
"""
import json, pathlib, re, sys
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
src = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent / "work" / "pano"); out = pathlib.Path(__file__).parent.parent / "public" / "photo"; out.mkdir(parents=True, exist_ok=True)
only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
old = lambda n: json.loads((out / n).read_text()) if only and (out / n).exists() else {}
index = old("index.json")
if only and (lost := [v for v in only if not (src / f"{v}.png").exists()]): sys.exit(f"not in {src}: {lost}")
for p in sorted(src.glob("*.png")):
    m = re.fullmatch(r"([ts]-[a-z]+)(?:-(dusk|night))?", p.stem)
    if not m or only and p.stem not in only: continue
    im = Image.open(p).convert("RGB"); q = 86; f = out / f"{p.stem}.webp"
    while True:
        im.save(f, quality=q, method=6)
        if f.stat().st_size < 3_600_000 or q < 60: break
        q -= 6
    im.resize((1536, 768), Image.LANCZOS).save(out / f"{p.stem}-small.webp", quality=74, method=6)
    index[m[1]] = [t for t in index.get(m[1], []) if t != (m[2] or "day")] + [m[2] or "day"]; print(p.stem, im.size, q, f.stat().st_size // 1000, "kB")
people = src / "poses.json"
if people.exists():
    d = {k: v for k, v in json.loads(people.read_text()).items() if not only or k in only}
    for st, folk in d.items():
        for who, v in folk.items():
            for k in v["poses"]:
                n = f"{st}-{who[4:]}~{k}"; Image.open(src / f"{n}.png").convert("RGB").save(out / f"{n}.webp", quality=86, method=6)
    (out / "poses.json").write_text(json.dumps(dict(sorted((old("poses.json") | d).items()))) + "\n")
(out / "index.json").write_text(json.dumps(dict(sorted(index.items()))) + "\n")
