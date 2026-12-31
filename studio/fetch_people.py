"""Source data for the people: base body, shape targets, painted skins, face expressions, eyes, teeth, tongue.

  python fetch_people.py          downloads what is missing, checks it, unpacks it into work/people

Every pack states CC0 in its own files. The first one is an add-on whose program code is GPL v3: only its data folder is read,
none of its code is run or copied. The asset site asks not to be downloaded from repeatedly, so archives are kept.
"""
import hashlib, pathlib, shutil, sys, urllib.request, zipfile
HERE = pathlib.Path(__file__).resolve().parent; W = HERE / "work/people"; SITE = "https://files.makehumancommunity.org/"
PACKS = [("dl_mpfb", "mpfb.zip", "https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip", "c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad", ("data/", "blender_manifest.toml"), "data/3dobjs/base.obj"),
         ("dl_sys", "sys.zip", SITE + "asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip", "b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107", ("eyebrows/", "eyelashes/", "eyes/", "packs/", "skins/", "teeth/", "tongue/"), "teeth/teeth_base/teeth.png"),
         ("dl_face", "f.zip", SITE + "functional/faceunits01.zip", "d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146", ("",), "targets/faceunits/cheekPuff.target"),
         ("dl_skins", "skins01.zip", SITE + "asset_packs/skins01/skins01_cc0.zip", "7495ab99287053bd19ff1636114e64b608994d9f7437fea6cc75ea387f96dba9", ("",), "packs/skins01.json"),
         ("dl_skins", "skins02.zip", SITE + "asset_packs/skins02/skins02_cc0.zip", "1613f1ef3afca53094511d26620ed7cf1d2dedc29ed3d384d60bdebe250698ae", ("",), "packs/skins02.json")]


def main():
    for folder, name, url, sha, keep, probe in PACKS:
        d = W / folder; x = d / "x"; z = d / name
        if (x / probe).exists(): print("have", folder, name); continue
        x.mkdir(parents=True, exist_ok=True)
        if not z.exists():
            print("fetching", url); q = urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}); t = z.with_suffix(".part")
            with urllib.request.urlopen(q, timeout=120) as r, open(t, "wb") as f: shutil.copyfileobj(r, f)
            t.rename(z)
        h = hashlib.sha256()
        with open(z, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
        if h.hexdigest() != sha: sys.exit(f"{z} is not the file this was built from")
        with zipfile.ZipFile(z) as a:
            for i in a.infolist():
                if not i.filename.startswith(keep) or i.is_dir(): continue
                if ".." in pathlib.PurePosixPath(i.filename).parts or i.filename.startswith("/"): sys.exit("unsafe path in archive")
                a.extract(i, x)
        print("unpacked", folder, name)


if __name__ == "__main__": main()
