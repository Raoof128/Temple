"""Quick shaded preview of the dressed priest without Cycles. Uses the cloth simulation if it exists, else (or with `fake`) the uncut robe pattern.

  python studio/figure_tools/priest_garment_test.py [fake]     (writes studio/work/shots/fig_priest_peek1.png and 2)
"""
import sys, time, pathlib; H = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(H.parent), str(H)]
import numpy as np, core, bpy, figure_lib as F, build_priest as B, pathlib
from peek import peek
core.reset(); t0=time.time(); b=B.posed_body(3); print('body',time.time()-t0)
if B.SIM.exists() and 'fake' not in sys.argv: sim=dict(np.load(B.SIM))
else:
    a=F.tunic(**B.TUNIC); c=F.tunic(**B.ROBE); sq=lambda v:v*[.78,.72,1]; tv=sq(a[0]); tv[:,2]=np.where(np.abs(tv[:,0])>.24,tv[:,2]-(np.abs(tv[:,0])-.24)*1.6,tv[:,2]); sim=dict(tv=tv*[.7,.8,1],tf=a[2],tuv=a[3],rv=sq(c[0]),rf=c[2],ruv=c[3])
rng=np.random.default_rng(3); G=B.garments(b,sim,rng); print('garments',time.time()-t0)
C={'gold':(.85,.62,.25),'priest_linen':(.85,.8,.7),'priest_blue':(.16,.24,.55),'priest_turban':(.88,.85,.78),'priest_ephod':(.62,.42,.45),'priest_breast':(.55,.35,.5),'yarn_blue':(.15,.25,.65),'yarn_purple':(.45,.12,.45),'yarn_scarlet':(.7,.12,.1)}
L=[]
for (p,m),l in G.items():
    v,f=F.join('x',[(a[0],a[1],np.zeros((len(a[0]),2))) for a in l])[:2]; print(p,m,len(v),v.min(0).round(3),v.max(0).round(3)); L.append((v,f,C.get(m,(.35,.55,.45))))
k=F.skin_faces(b['f'],b['W'],b['names']); L.append((*F.compact(b['v'],k),(.75,.55,.42)))
peek(str(core.SHOTS/'fig_priest_peek1.png'),L,[((-1.2,-3,1.3),(0,0,.86),1.85),((-3,-.4,1.2),(0,0,.86),1.85),((1.0,3,1.3),(0,0,.86),1.85)],640)
peek(str(core.SHOTS/'fig_priest_peek2.png'),L,[((-.2,-3,1.35),(0,-.05,1.22),.50),((-1.2,-3,1.0),(0,-.1,.37),.45),((-.5,-3,1.75),(.01,-.05,1.58),.34)],640)
