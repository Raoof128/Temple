"""Cycles test of the priest's head only: skin, eyes, beard, brows, turban, with a linen wrap for the garments. Never yet rendered.

  python studio/figure_tools/priest_head_test.py abc     (letters are views; pictures go to studio/work/shots/fig_head_*.png)
"""
import sys, time, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import numpy as np, bpy, core, figure_lib as F, build_priest as B
t0=time.time(); core.reset(); rng=np.random.default_rng(3); b=B.posed_body(); M=B.mats(core.plain_material('gold')); k=B.GROW/core.CUBIT; print('body',time.time()-t0); off=np.zeros(3)
zc=b['org'][2]+1.445 if False else 1.44
for i,(v,f,uv) in enumerate(B.turban(None,b['Rm'],b['org'],rng)): F.obj('t%d'%i,F.mesh('t',v*k,f,uv[f.ravel()]),M['priest_turban'])
c,sh=B.skin_tint(b); keep=b['f'][b['v'][b['f']][:,:,2].min(1)>zc]; ids,q=np.unique(keep,return_inverse=True); me=F.mesh('skin',b['v'][ids]*k,q.reshape(keep.shape)); F.obj('skin',me,M['priest_skin'])
for n,a in (('tint',c[ids]),('sheen',np.repeat(sh[ids,None],3,1))): t=me.attributes.new(n,'FLOAT_COLOR','POINT'); t.data.foreach_set('color',np.concatenate([a,np.ones((len(a),1))],1).astype(np.float32).ravel())
for v,f,col,cv in B.eyes(b,rng):
    me=F.mesh('eye',v*k,f); t=me.attributes.new('tint','FLOAT_COLOR','POINT'); t.data.foreach_set('color',np.concatenate([col,np.ones((len(col),1))],1).astype(np.float32).ravel()); F.obj('eye',me,M['priest_eye']); F.obj('cor',F.mesh('cor',cv*k,f),M['priest_cornea'])
hf=b['f'][b['rest'][b['f']][:,:,2].min(1)>1.36]; u,i=np.unique(hf,return_inverse=True); r,w,i=b['rest'][u],b['v'][u],i.reshape(hf.shape)
for n,(X,rad,sd) in (('beard',B.strands(r,i,w,b['Rm'],b['org'],rng,26000)),('brows',B.brows(r,i,b['Rm'],b['org'],b['eyes'],rng)),('nape',B.nape(r,i,w,b['Rm'],b['org'],rng))): B.hair_object(n,X,rad,sd,k,off,M['priest_hair']); print(n,X.shape,time.time()-t0)
# linen wrap standing in for the garments
c0=b['J']['neck']; a=np.linspace(0,2*np.pi,120); G=np.stack([np.stack([c0[0]+R*np.sin(a)*1.35,c0[1]-R*np.cos(a),np.full(120,z)+.004*np.sin(9*a)],1) for R,z in ((.070,1.462),(.085,1.445),(.12,1.42),(.16,1.36),(.17,1.2))],1); v,f,uv=F.ribbon(G,.002,normal=np.array([0,0,1.])); F.obj('wrap',F.mesh('wrap',v*k,f,uv[f.ravel()]),M['priest_linen'])
F.look('studio_small_08',.8,1.2,(.05,.048,.045)); e=(b['eyes']['L']+b['eyes']['R'])/2@b['Rm'].T+b['org']; e=e*k; print('eye level',e.round(3))
V={'a':((-1.1,-2.9,.05),(0,0,-.10),95),'b':((-.4,-1.9,.02),(0,0,-.02),135),'c':((-2.8,-1.2,.1),(0,.2,-.10),95)}
for n in sys.argv[1]: p,t,l=V[n]; F.view(tuple(e+p),tuple(e+np.array(t)),l); core.render(core.SHOTS/f'fig_head_{n}.png',560,560,32); print(n,time.time()-t0)
