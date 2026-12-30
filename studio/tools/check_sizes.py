"""Triangle count of each part of the browser copies: python studio/tools/check_sizes.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import core, prop_lib as P, build_bronzework as B
core.reset(); P.Q = .4; total = 0
for o in B.uniq(B.build(B.PIECES)): n = P.tris(o); total += n; print(o["component"], o["part"], n)
print("bronzework web copy", total)
