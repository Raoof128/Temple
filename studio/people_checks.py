"""Pictures for judging the people without a render: work/people/shots/.

  python people_checks.py faces porter huram ...     bald heads, three expressions, wrinkles and skin (about 25 s each)
  python people_checks.py barber huram ...           head with brows, beard, hair and cap from three sides (about 25 s each)
  python people_checks.py stance porter ...          posture, hands and things held, in a stand-in garment (about 5 s each)
"""
import sys
import core, build_people as B, people_lib as P, figure_lib as F, numpy as np
from PIL import Image


def faces(fig, out):
    hf = P.head_faces(); col, H, _ = P.head_maps(fig.paint, fig.tone, fig.rest, seed=fig.seed, **fig.look); ims = []; p = fig.p
    for k in B.POSES:
        E, fold = fig.faces[k]; h = H
        if fold: d = P.creases(fold, fig.seed + 40 + len(k), res=2); d = np.repeat(np.repeat(d, 2, 0), 2, 1)[:P.MH, :P.MW]; h = H + np.pad(d, ((0, P.MH - d.shape[0]), (0, P.MW - d.shape[1])))
        vx = p.express(E); p.pose({"neck02": [("z", 22 if k == "talk" else 0)]}); g = p.gaze((0, -3, 1.5)); w = p.deform(vx)[:P.NBODY]; v, f, uv = F.subdivide(w, p.f[hf], p.vt[p.ft[hf]].reshape(-1, 2), 3); u = F.corner_to_vert(uv, f, len(v)); v = v + F.vnormals(v, f) * P.hsample(h, u)[:, :1] * 1e-3
        its = [(v, f, P.hsample(col, u) * 1.6)] + [(p.part(n, vx, g if n == "eyes" else None), p.parts[n]["f"], c) for n, c in (("eyes", (.75, .72, .68)), ("teeth", (.75, .68, .55)), ("tongue", (.5, .2, .18)))]; z = p.joint("head")[2] + .045; t = str(P.HERE / "tmp" / f"{fig.id}_f{k}.png"); P.quick(t, its, (0, -1.7, z), (0, -.05, z - .015), 11, 420, 520, sun=(-.6, -.7, .6)); ims.append(Image.open(t))
    W = Image.new("RGB", (sum(i.width for i in ims), ims[0].height)); [W.paste(i, (420 * n, 0)) for n, i in enumerate(ims)]; W.save(out, quality=90)


if __name__ == "__main__":
    kind = sys.argv[1]; fn = {"faces": faces, "barber": B.barber, "stance": B.stance}[kind]; (P.HERE / "tmp").mkdir(exist_ok=True)
    for i in sys.argv[2:]: core.reset(); f = B.CAST[i](); f.poses(); fn(f, B.OUT / f"{i}_{'face' if kind == 'faces' else kind}.jpg"); print(i, flush=True)
