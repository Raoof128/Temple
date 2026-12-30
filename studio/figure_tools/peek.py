"""Light single-thread shape preview: samples points on faces, z-buffers them, shades with a matcap-like light. No render lock needed."""
import numpy as np
from PIL import Image
def peek(path, parts, views, res=700, dens=2.0):
    """parts: [(v,f(quads),color)], views: [(pos,target,width)] orthographic"""
    ims=[]
    for pos,tgt,w in views:
        pos,tgt=np.array(pos,float),np.array(tgt,float); z=pos-tgt; z/=np.linalg.norm(z); x=np.cross([0,0,1],z); x/=np.linalg.norm(x); y=np.cross(z,x); step=w/res/dens**.5
        ZB=np.full(res*res,-1e9,np.float32); IM=np.full((res*res,3),.12,np.float32); L=np.array([-.5,.6,.65]); Hh=np.array([L[0],L[1],L[2]+1]); Hh/=np.linalg.norm(Hh)
        for v,f,c in parts:
            q=(np.asarray(v,np.float32)-tgt.astype(np.float32))@np.stack([x,y,z],1).astype(np.float32); f=np.asarray(f)
            if f.shape[1]==3: f=np.c_[f,f[:,2]]
            fc=q[f].mean(1); vis=(np.abs(fc[:,0])<w*.55)&(np.abs(fc[:,1])<w*.55); f=f[vis]
            for s0 in range(0,len(f),200000):
                a,b,d,e=(q[f[s0:s0+200000,i]] for i in range(4)); n=np.cross(d-a,e-b); ar=np.linalg.norm(n,axis=1)/2; n/=np.maximum(ar*2,1e-15)[:,None]; n=np.where(n[:,2:]<0,-n,n)
                el=np.maximum(np.linalg.norm((d-a)[:,:2],axis=1),np.linalg.norm((e-b)[:,:2],axis=1)); k=np.clip(np.ceil(el/step*.75),1,120).astype(int)
                l=np.clip(n@L,0,1); hh=np.clip(n@Hh,0,1)**30; col=(np.array(c)[None]*(.18+.75*l)[:,None]+.35*hh[:,None]).astype(np.float32)
                for kk in np.unique(k):
                    ii=np.where(k==kk)[0]; g=(np.arange(kk)+.5)/kk; s,t=[r.ravel()[None,:,None].astype(np.float32) for r in np.meshgrid(g,g)]
                    for c0 in range(0,len(ii),max(1,2000000//(kk*kk))):
                        i=ii[c0:c0+max(1,2000000//(kk*kk))]; p=a[i,None]*((1-s)*(1-t))+b[i,None]*(s*(1-t))+d[i,None]*(s*t)+e[i,None]*((1-s)*t); p=p.reshape(-1,3); cc=np.repeat(i,kk*kk)
                        u=((p[:,0]/w+.5)*res).astype(np.int32); h=((.5-p[:,1]/w)*res).astype(np.int32); m=(u>=0)&(u<res)&(h>=0)&(h<res); id=h[m]*res+u[m]; dz=p[m,2]; cc=cc[m]
                        o=np.argsort(dz); id,dz,cc=id[o],dz[o],cc[o]; best=np.full(res*res,-1,np.int64); best[id]=np.arange(len(id)); w_=np.where(best>=0)[0]; b2=best[w_]; win=dz[b2]>ZB[w_]; ZB[w_[win]]=dz[b2[win]]; IM[w_[win]]=col[cc[b2[win]]]
        zb=ZB.reshape(res,res); e=np.zeros_like(zb)
        for ax,s in ((0,1),(0,-1),(1,1),(1,-1)): r=np.roll(zb,s,ax); e=np.maximum(e,np.clip(r-zb,0,w*.02)/(w*.02)*(r>-1e8))
        ims.append(IM.reshape(res,res,3)*(1-.55*e[...,None]))
    Image.fromarray((np.clip(np.concatenate(ims,1),0,1)**(1/2.2)*255).astype(np.uint8)).save(path)
