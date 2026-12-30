"""Carry the studio's working files through Git. GitHub refuses files over 100 MB, so larger ones are split.

  python3 studio/pack.py pack      studio/work -> studio/pack   (what to take is listed in studio/pack.txt)
  python3 studio/pack.py unpack    studio/pack -> studio/work   (checks every file; keeps files that differ unless --force)
  python3 studio/pack.py check     are the pieces in studio/pack complete and undamaged?

Needs only Python 3. Scans that can be downloaded again are not packed: see studio/fetch_all.sh.
"""
import hashlib, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent; WORK = HERE / "work"; PACK = HERE / "pack"; PART = 90 * 1024 * 1024; INDEX = PACK / "index.json"


def digest(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()


def pack():
    PACK.mkdir(exist_ok=True); old = json.loads(INDEX.read_text()) if INDEX.exists() else {}; new = {}; files = set()
    for line in (HERE / "pack.txt").read_text().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        found = [p for p in WORK.glob(line) if p.is_file()]
        if not found: print("nothing matches", line)
        files |= set(found)
    for p in sorted(files):
        rel = p.relative_to(WORK).as_posix(); sha = digest(p)
        if old.get(rel, {}).get("sha256") == sha and all((PACK / q).exists() for q in old[rel]["parts"]): new[rel] = old[rel]; continue
        parts = []; n = max(1, -(-p.stat().st_size // PART)); (PACK / rel).parent.mkdir(parents=True, exist_ok=True)
        with open(p, "rb") as f:
            for i in range(n): name = rel if n == 1 else f"{rel}.part{i + 1:02d}"; (PACK / name).write_bytes(f.read(PART)); parts.append(name)
        new[rel] = {"bytes": p.stat().st_size, "sha256": sha, "parts": parts}
    keep = {q for v in new.values() for q in v["parts"]}
    for v in old.values():
        for q in v["parts"]:
            if q not in keep: (PACK / q).unlink(missing_ok=True)
    INDEX.write_text(json.dumps(new, indent=1) + "\n"); print(f"{len(new)} files, {sum(v['bytes'] for v in new.values()) / 1e6:.0f} MB, {len(keep)} pieces")


def whole(v):
    h = hashlib.sha256()
    for q in v["parts"]:
        if not (PACK / q).exists(): return f"missing {q}"
        with open(PACK / q, "rb") as f:
            while b := f.read(1 << 20): h.update(b)
    return None if h.hexdigest() == v["sha256"] else "damaged: " + v["parts"][0]


def check():
    bad = [w for v in json.loads(INDEX.read_text()).values() if (w := whole(v))]; print("\n".join(bad) or "all pieces are complete"); return bad


def unpack(force):
    if check(): sys.exit("Nothing was unpacked. Run git pull and try again.")
    done = same = kept = 0
    for rel, v in json.loads(INDEX.read_text()).items():
        p = (WORK / rel).resolve(); assert p.is_relative_to(WORK.resolve())
        if p.exists():
            if digest(p) == v["sha256"]: same += 1; continue
            if not force: print("kept your own", rel); kept += 1; continue
        p.parent.mkdir(parents=True, exist_ok=True); t = p.with_name(p.name + ".new")
        with open(t, "wb") as f:
            for q in v["parts"]: f.write((PACK / q).read_bytes())
        t.replace(p); done += 1
    print(f"{done} unpacked, {same} already there, {kept} kept")


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a == "pack": pack()
    elif a == "check": sys.exit(1 if check() else 0)
    elif a == "unpack": unpack("--force" in sys.argv)
    else: sys.exit(__doc__)
