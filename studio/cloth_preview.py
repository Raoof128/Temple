"""Fast preview of cloth without Cycles: own depth buffer, one sun with a shadow map, sky fill. Seconds, no render lock.

  python cloth_preview.py FILE.blend|asset:NAME CONTEXT AZ,EL WxH name:x,y,z:tx,ty,tz:lens ... [hide=NAMEPART]

Positions are in model space. Pictures go to work/shots/pre_*.png. Needs numpy, Pillow and a C compiler. A GLB comes in at the wrong size.
"""
import sys,os,ctypes,subprocess; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy, core, cloth_lib as C, numpy as np
SRC=r'''#include <math.h>
#include <stdlib.h>
#include <string.h>
/* raster tris. P: n*3*3 view-space (x right,y up,z depth>0) ; persp f (pixels) or ortho */
void ras(long n,const float*P,const int*id,int W,int H,float f,float cx,float cy,int ortho,float*Z,int*I,float*B){
 for(long t=0;t<n;t++){const float*a=P+9*t;float sx[3],sy[3],iz[3];int ok=1;for(int k=0;k<3;k++){float z=a[3*k+2];if(!ortho&&z<.02f){ok=0;break;}float q=ortho?1:1/z;sx[k]=cx+f*a[3*k]*q;sy[k]=cy-f*a[3*k+1]*q;iz[k]=ortho?-z:q;}if(!ok)continue;
  float A=(sx[1]-sx[0])*(sy[2]-sy[0])-(sx[2]-sx[0])*(sy[1]-sy[0]);if(fabsf(A)<1e-9f)continue;float mnx=fminf(sx[0],fminf(sx[1],sx[2])),mxx=fmaxf(sx[0],fmaxf(sx[1],sx[2])),mny=fminf(sy[0],fminf(sy[1],sy[2])),mxy=fmaxf(sy[0],fmaxf(sy[1],sy[2]));
  int x0=fmaxf(0,floorf(mnx)),x1=fminf(W-1,ceilf(mxx)),y0=fmaxf(0,floorf(mny)),y1=fminf(H-1,ceilf(mxy));
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float px=x+.5f,py=y+.5f;float w0=((sx[1]-px)*(sy[2]-py)-(sx[2]-px)*(sy[1]-py))/A,w1=((sx[2]-px)*(sy[0]-py)-(sx[0]-px)*(sy[2]-py))/A,w2=1-w0-w1;if(w0<-1e-4||w1<-1e-4||w2<-1e-4)continue;float q=w0*iz[0]+w1*iz[1]+w2*iz[2];long i=(long)y*W+x;if(q>Z[i]){Z[i]=q;I[i]=id[t];if(!ortho){w0*=iz[0]/q;w1*=iz[1]/q;w2*=iz[2]/q;}B[3*i]=w0;B[3*i+1]=w1;B[3*i+2]=w2;}}}
}
'''
src,ctx,sun,res,*shots=sys.argv[1:]; so=core.WORK/'cloth_preview.so'; (core.WORK/'cloth_preview.c').write_text(SRC); subprocess.run(['cc','-O3','-ffast-math','-shared','-fPIC','-o',str(so),str(core.WORK/'cloth_preview.c'),'-lm'],check=True); lib=ctypes.CDLL(str(so)); (core.WORK/'shots').mkdir(exist_ok=True)
st='tabernacle'
if ':' in ctx: st,ctx=ctx.split(':')
if src.startswith('asset:'):
    core.reset(); [core.load_asset(a) for a in src[6:].split('+')]
elif src.endswith('.glb'): core.reset(); bpy.ops.import_scene.gltf(filepath=src)
else: bpy.ops.wm.open_mainfile(filepath=src)
if ctx!='-': core.load_model(st,only={tuple(c.split('/')) if '/' in c else c for c in ctx.split(',')})
hide=[a[5:] for a in shots if a.startswith('hide=')]; shots=[a for a in shots if not a.startswith('hide=')]
bpy.context.view_layer.update()
def tex(im):
    w,h=im.size; a=np.empty(w*h*4,np.float32); cs=im.colorspace_settings.name; im.colorspace_settings.name='Non-Color'; im.pixels.foreach_get(a); im.colorspace_settings.name=cs
    a=(a.reshape(h,w,4)[...,:3]*255).astype(np.uint8); k=max(1,w//2048)
    return a[::k,::k]
cols={'gold':(.8,.55,.2),'silver':(.7,.7,.7),'bronze':(.5,.32,.17),'acacia':(.25,.14,.07),'olive':(.4,.3,.15)}
T,N,UV,W,MI,mats=[],[],[],[],[],{}
for o in bpy.context.scene.objects:
    if o.type!='MESH' or o.hide_render or any(h in o.name for h in hide) or len(o.data.polygons)==0: continue
    me=o.data; me.calc_loop_triangles(); n=len(me.loop_triangles); v=np.empty(3*n,np.int32); me.loop_triangles.foreach_get('vertices',v); l=np.empty(3*n,np.int32); me.loop_triangles.foreach_get('loops',l); mi=np.empty(n,np.int32); me.loop_triangles.foreach_get('material_index',mi)
    co=np.empty(3*len(me.vertices),np.float32); me.vertices.foreach_get('co',co); no=np.empty(3*len(me.vertices),np.float32); me.vertices.foreach_get('normal',no); M=np.array(o.matrix_world,np.float32); co=co.reshape(-1,3)@M[:3,:3].T+M[:3,3]; no=no.reshape(-1,3)@M[:3,:3].T; no/=np.linalg.norm(no,axis=1,keepdims=True)+1e-9
    T.append(co[v]); N.append(no[v]); uv=np.zeros((len(l),2),np.float32)
    if me.uv_layers: a=np.empty(2*len(me.loops),np.float32); me.uv_layers[0].data.foreach_get('uv',a); uv=a.reshape(-1,2)[l]
    UV.append(uv); w=np.zeros((len(v),4),np.float32); ca=me.color_attributes.get('wear')
    if ca and ca.domain=='POINT': a=np.empty(4*len(me.vertices),np.float32); ca.data.foreach_get('color',a); w=a.reshape(-1,4)[v]
    W.append(w); names=[m.name if m else '-' for m in me.materials] or ['-']; idx=[mats.setdefault(q,len(mats)) for q in names]; MI.append(np.array(idx)[np.minimum(mi,len(idx)-1)])
T=np.concatenate(T).reshape(-1,3,3);N=np.concatenate(N).reshape(-1,3,3);UV=np.concatenate(UV).reshape(-1,3,2);W=np.concatenate(W).reshape(-1,3,4);MI=np.concatenate(MI); print('tris',len(T))
def info(name):
    m=bpy.data.materials.get(name); base=name.split('.')[0]
    if m and m.use_nodes:
        im=[n for n in m.node_tree.nodes if n.type=='TEX_IMAGE']; mp=[n for n in m.node_tree.nodes if n.type=='MAPPING']
        if im:
            r=[n for n in m.node_tree.nodes if n.type=='VALTORGB']; tint=next((n.inputs[7].default_value[:3] for n in m.node_tree.nodes if n.type=='MIX' and n.blend_type=='MULTIPLY' and not n.inputs[7].is_linked),(1,1,1)); ramp=None
            if r: e=r[0].color_ramp.elements; ramp=(e[0].position,e[1].position,np.array(e[0].color[:3]),np.array(e[1].color[:3]))
            return tex(im[0].image),tuple(mp[0].inputs['Scale'].default_value[:2]),np.array(tint),ramp
        b=m.node_tree.nodes.get('Principled BSDF')
        if b and base not in cols: return np.array(b.inputs['Base Color'].default_value[:3]) if not m.name.startswith('web') else np.array((.5,.45,.4))
    return np.array(cols.get(base,(.45,.4,.33)))
I=[info(k) for k in mats]
az,el=[np.radians(float(q)) for q in sun.split(',')]; S=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]); w,h=map(int,res.split('x'))
def ras(P,W_,H,f,cx,cy,ortho):
    P=np.ascontiguousarray(P,np.float32); Z=np.full(W_*H,-1e9 if ortho else 0,np.float32); ID=np.full(W_*H,-1,np.int32); B=np.zeros((W_*H,3),np.float32); ids=np.arange(len(P),dtype=np.int32); p=lambda a:a.ctypes.data_as(ctypes.c_void_p); F=ctypes.c_float
    lib.ras(ctypes.c_long(len(P)),p(P),p(ids),W_,H,F(f),F(cx),F(cy),int(ortho),p(Z),p(ID),p(B)); return Z,ID,B
for q in shots:
    n,p,t,lens=q.split(':'); p,t=[np.array([float(a) for a in s.split(',')]) for s in (p,t)]; p,t=[np.array([a[0],-a[2],a[1]]) for a in (p,t)]
    d=t-p; dist=np.linalg.norm(d); d/=dist; r=np.cross(d,[0,0,1]); r/=np.linalg.norm(r); u=np.cross(r,d); R=np.stack([r,u,d]); f=w*float(lens)/36
    V=(T-p)@R.T; Z,ID,B=ras(V,w,h,f,w/2,h/2,0); hit=ID>=0; i=ID[hit]; b=B[hit][...,None]; P3=(T[i]*b).sum(1); nn=(N[i]*b).sum(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True); uv=(UV[i]*b).sum(1); wr=(W[i]*b).sum(1); vd=p-P3; vd/=np.linalg.norm(vd,axis=1,keepdims=True); nn*=np.sign((nn*vd).sum(1,keepdims=True)+1e-9)
    ys,xs=np.nonzero(hit.reshape(h,w)); 
    # shadow map round target
    sr=np.cross(S,[0,0,1]); sr/=np.linalg.norm(sr); su=np.cross(sr,S); SR=np.stack([sr,su,-S]); ext=max(8,np.percentile(np.linalg.norm(P3-t,axis=1),90)*1.1); sm=3000; k=sm/2/ext; Q=(T-t)@SR.T; ZS,_,_=ras(Q,sm,sm,k,sm/2,sm/2,1); ZS=ZS.reshape(sm,sm); q3=(P3+nn*.02-t)@SR.T; sx=np.clip((sm/2+k*q3[:,0]),0,sm-1).astype(int); sy=np.clip((sm/2-k*q3[:,1]),0,sm-1).astype(int); lit=(-q3[:,2]>ZS[sy,sx]-.06-1.5/k).astype(float)
    col=np.zeros((len(i),3)); mm=MI[i]
    for j,inf in enumerate(I):
        s=mm==j
        if not s.any(): continue
        if isinstance(inf,tuple): im,sc,tint,ramp=inf; H_,W_=im.shape[:2]; c=im[(np.floor(uv[s,1]*sc[1]*H_).astype(int))%H_,(np.floor(uv[s,0]*sc[0]*W_).astype(int))%W_].astype(np.float32)/255; c=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); 
        if isinstance(inf,tuple):
            if ramp is not None: l=(c@[.2126,.7152,.0722]); a=np.clip((l-ramp[0])/(ramp[1]-ramp[0]),0,1)[:,None]; c=ramp[2]*(1-a)+ramp[3]*a
            c=c*tint*(1+wr[s,2:3])*(1-wr[s,1:2]); du=np.clip(wr[s,:1],0,1); c=c*(1-du)+np.array([.5,.36,.22])*du
        else: c=np.broadcast_to(inf,(s.sum(),3))
        col[s]=c
    ndl=np.clip((nn@S),0,1)*lit; amb=.30+.25*nn[:,2]; bnc=np.clip(-nn[:,2]+.4,0,1)*.10; L=col*(ndl[:,None]*3.0*np.array([1,.93,.82])+amb[:,None]*np.array([.8,.95,1.25])+bnc[:,None]); L=L*.75; L=L/(1+L*.35); out=np.empty((h*w,3)); out[:]=(.42,.52,.66); out[hit]=L
    gy=np.linspace(1,0,h*w); out=np.where(out<=.0031308,out*12.92,1.055*np.clip(out,0,1)**(1/2.4)-.055); from PIL import Image
    Image.fromarray((np.clip(out,0,1)*255).astype(np.uint8).reshape(h,w,3)).save(str(core.WORK/'shots'/f'pre_{n}.png')); print('ok',n)
