"""Download CC0 scans. Everything lands in studio/work/textures/<id>/ and is logged in studio/CREDITS.json.

  python fetch.py ph-tex <id> [res]     Poly Haven texture (diff, nor_gl, rough, disp, arm)
  python fetch.py ph-hdri <id> [res]    Poly Haven HDRI
  python fetch.py ph-model <id> [res]   Poly Haven model (glTF + textures)
  python fetch.py acg <AssetId> [1K|2K|4K]   ambientCG material zip
"""
import json, pathlib, sys, urllib.request, zipfile, io, fcntl
HERE = pathlib.Path(__file__).resolve().parent; TEX = HERE / "work" / "textures"
UA = {"User-Agent": "temple-asset-fetch/1.0"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180).read()

def credit(key, source, url):
    p = HERE / "CREDITS.json"
    with open(HERE / "work" / "credits.lock", "w") as l:
        fcntl.flock(l, fcntl.LOCK_EX); d = json.loads(p.read_text()) if p.exists() else {}
        d[key] = {"source": source, "url": url, "licence": "CC0 1.0"}; p.write_text(json.dumps(dict(sorted(d.items())), indent=1) + "\n")

def ph(kind, id, res):
    files = json.loads(get(f"https://api.polyhaven.com/files/{id}")); d = TEX / id; d.mkdir(parents=True, exist_ok=True)
    if kind == "ph-hdri": u = files["hdri"][res]["hdr"]["url"]; (d / f"{id}.hdr").write_bytes(get(u))
    elif kind == "ph-tex":
        for k, n in {"Diffuse": "diff", "nor_gl": "nor", "Rough": "rough", "Displacement": "disp", "AO": "ao", "Metal": "metal"}.items():
            if k in files and res in files[k]: f = files[k][res]; e = "jpg" if "jpg" in f else "png"; (d / f"{n}.{e}").write_bytes(get(f[e]["url"]))
    else:
        g = files["gltf"][res]["gltf"]; (d / f"{id}.gltf").write_bytes(get(g["url"]))
        for rel, f in g["include"].items():
            q = (d / rel).resolve(); assert q.is_relative_to(d.resolve()); q.parent.mkdir(parents=True, exist_ok=True); q.write_bytes(get(f["url"]))
        for k, v in files.items():  # the glTF points at JPG pictures, which cannot hold the cut-out of the leaves
            if k.lower().endswith("alpha") and "png" in v.get(res, {}): u = v[res]["png"]["url"]; (d / "textures" / u.rsplit("/", 1)[1]).write_bytes(get(u))
    credit(id, "Poly Haven", f"https://polyhaven.com/a/{id}"); print(d, sorted(x.name for x in d.iterdir()))

def acg(id, res="2K"):
    d = TEX / id; d.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(get(f"https://ambientcg.com/get?file={id}_{res}-JPG.zip"))) as z:
        for n in z.namelist():
            if n.lower().endswith((".jpg", ".png")): (d / pathlib.Path(n).name.replace(f"{id}_{res}-JPG_", "")).write_bytes(z.read(n))
    credit(id, "ambientCG", f"https://ambientcg.com/a/{id}"); print(d, sorted(x.name for x in d.iterdir()))

if __name__ == "__main__":
    k, id, *r = sys.argv[1:]
    acg(id, *(r or ["2K"])) if k == "acg" else ph(k, id, *(r or ["4k" if k == "ph-hdri" else "2k"]))
