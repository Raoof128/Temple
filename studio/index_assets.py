"""List the web copies of the sculpted assets in public/assets/index.json, with what each one stands in for.

  python3 studio/index_assets.py
"""
import json, pathlib, struct
root = pathlib.Path(__file__).parent; pub = root.parent / "public" / "assets"; cast = json.loads((root.parent / "src/game/cast.json").read_text())
people = {f"ppl_{p['id'][4:]}": (s, p["id"]) for s in ("tabernacle", "temple") for p in cast[s]}
out = []
for f in sorted(pub.glob("*.glb")):
    head = f.read_bytes(); n = struct.unpack("<I", head[12:16])[0]; g = json.loads(head[20:20 + n]); side = root / "work" / "assets" / f"{f.stem}.json"
    if f.stem in people: s, c = people[f.stem]; out.append({"file": f.name, "structure": s, "replaces": [[c, "person"]]}); continue
    if f.stem in ('env_sinai', 'env_moriah'): out.append({"file": f.name, "structure": "tabernacle" if f.stem == "env_sinai" else "temple", "setting": True, "replaces": []}); continue
    ids = {x.get("extras", {}).get("component", "") for x in g["nodes"]} - {""}
    rep = json.loads(side.read_text())["replaces"] if side.exists() else sorted({(x["extras"]["component"], x["extras"]["part"]) for x in g["nodes"] if x.get("extras", {}).get("component") and x["extras"].get("part")})
    for s, p in (("tabernacle", "tab."), ("temple", "tmp.")):
        mine = [list(r) for r in rep if r[0].startswith(p)]
        if mine or any(i.startswith(p) for i in ids): out.append({"file": f.name, "structure": s, "replaces": mine})
(pub / "index.json").write_text(json.dumps(out, indent=1) + "\n"); print(len(out), "entries,", sum(f.stat().st_size for f in pub.glob("*.glb")) // 1000, "kB")
