"""Extract the chapters this project cites from the World English Bible (public domain).

Usage: python3 scripts/build_scripture.py <folder with unzipped engwebp_usfm.zip>
Source: https://ebible.org/Scriptures/engwebp_usfm.zip
Writes data/scripture.json as {"EXO": {"25": {"1": "text"}}}. Verse text is not altered.
"""
import glob
import json
import pathlib
import re
import sys

WANT = {
    "EXO": [20, *range(25, 32), *range(35, 41)],
    "LEV": [8, 9, 16, 24],
    "NUM": [1, 2, 3, 4, 7, 8, 9],
    "1KI": [5, 6, 7, 8, 10],
    "2KI": [16, 25],
    "1CH": [28],
    "2CH": [2, 3, 4, 5, 6, 7, 13],
    "PRO": [9, 11, 12, 15, 16, 17, 20, 24, 25, 27],
    "JER": [52],
    "EZK": [1, 10, 40, 41, 43],
    "HEB": [8, 9],
}


def load(folder, code):
    raw = open(glob.glob(f"{folder}/*{code}engwebp.usfm")[0], encoding="utf-8").read()
    raw = re.sub(r"\\f .*?\\f\*", "", raw, flags=re.S)
    raw = re.sub(r"\\x .*?\\x\*", "", raw, flags=re.S)
    raw = re.sub(r"\\\+?w ([^|\\]*)\|[^\\]*\\\+?w\*", r"\1", raw)
    out, chapter, verse = {}, None, None
    for line in raw.split("\n"):
        m = re.match(r"\\c (\d+)", line)
        if m:
            chapter, verse = int(m[1]), None
            continue
        if re.match(r"\\(s|ms|d|r|h|toc|mt|id|ide|cl|sp)\d*\b", line):
            continue
        for i, piece in enumerate(re.split(r"\\v (\d+)\s*", line)):
            if i % 2:
                verse = int(piece)
                continue
            piece = re.sub(r"\\\+?[a-z]+\d*\*?\s?", "", piece).strip()
            if piece and chapter and verse:
                book = out.setdefault(chapter, {})
                book[verse] = f"{book.get(verse, '')} {piece}".strip()
    return out


if __name__ == "__main__":
    data = {}
    for code, chapters in WANT.items():
        book = load(sys.argv[1], code)
        data[code] = {str(c): {str(v): t for v, t in book[c].items()} for c in chapters}
    target = pathlib.Path(__file__).parent.parent / "data" / "scripture.json"
    target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(target, target.stat().st_size, "bytes", sum(len(v) for b in data.values() for v in b.values()), "verses")
