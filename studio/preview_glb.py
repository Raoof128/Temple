"""Quick look at a .glb without a GPU or Blender, for checking layout, holes and winding.

  python preview_glb.py <file.glb> <out.png> camx camy camz targetx targety targetz lens

Model axes and cubits. Triangles that cross the camera plane are left out, so ground under the camera can look missing."""
import sys,json,struct,io,numpy as np
from PIL import Image
f,out=sys.argv[1:3]; P=np.array(sys.argv[3:6],float); T=np.array(sys.argv[6:9],float); lens=float(sys.argv[9]); W,H=800,500
d=open(f,'rb').read(); n=struct.unpack('<I',d[12:16])[0]; j=json.loads(d[20:20+n]); B=d[28+n:]
CT={5120:np.int8,5121:np.uint8,5123:np.uint16,5125:np.uint32,5126:np.float32}; NC={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def acc(i):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t=np.dtype(CT[a['componentType']]); c=NC[a['type']]; st=v.get('byteStride',t.itemsize*c); o=v.get('byteOffset',0)+a.get('byteOffset',0)
    r=np.lib.stride_tricks.as_strided(np.frombuffer(B,np.uint8,offset=o)[:],(a['count'],t.itemsize*c),(st,1)).copy().view(t).reshape(-1,c).astype(np.float64)
    if a.get('normalized'): r/={5120:127,5123:65535,5121:255}[a['componentType']]
    return r
imgs=[]
for im in j.get('images',[]): v=j['bufferViews'][im['bufferView']]; imgs.append((np.asarray(Image.open(io.BytesIO(B[v['byteOffset']:v['byteOffset']+v['byteLength']])).convert('RGBA')).astype(np.float32)/255))
fw=T-P; fw/=np.linalg.norm(fw); rt=np.cross(fw,[0,1,0]); rt/=np.linalg.norm(rt); up=np.cross(rt,fw); foc=lens/36*W
Z=np.full((H,W),1e12); C=np.zeros((H,W,3))+[.55,.68,.85]; sun=np.array([-62,96,74.]); sun/=np.linalg.norm(sun)
def draw(p,nr,uv,col,idx,mat):
    q=p-P; x,y,z=q@rt,q@up,q@fw; tri=idx.reshape(-1,3); a,b,c=tri.T
    m=mat['pbrMetallicRoughness']; base=np.array(m.get('baseColorFactor',[1,1,1,1]))[:3]; tex=m.get('baseColorTexture'); im=None
    if tex: t=j['textures'][tex['index']]; im=imgs[t.get('source',t.get('extensions',{}).get('EXT_texture_webp',{}).get('source'))]
    sh=(np.clip(nr@sun,0,1)*1.35+.35*(.6+.4*nr[:,1]))[:,None]*base*(col[:,:3] if col is not None else 1)
    near=.3; ok=(z[tri]>near).all(1); sx=W/2+foc*x/np.maximum(z,near); sy=H/2-foc*y/np.maximum(z,near)
    X,Y=sx[tri],sy[tri]; ok&=(X.max(1)>=0)&(X.min(1)<W)&(Y.max(1)>=0)&(Y.min(1)<H); ar=(X[:,1]-X[:,0])*(Y[:,2]-Y[:,0])-(X[:,2]-X[:,0])*(Y[:,1]-Y[:,0]); ok&=abs(ar)>1e-9
    if not mat.get('doubleSided'): ok&=ar<0
    for k in np.nonzero(ok)[0]:
        x0,x1=max(int(X[k].min()),0),min(int(X[k].max())+1,W-1); y0,y1=max(int(Y[k].min()),0),min(int(Y[k].max())+1,H-1)
        if x1<x0 or y1<y0: continue
        gx,gy=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5); (ax,bx,cx),(ay,by,cy)=X[k],Y[k]
        w1=((gx-ax)*(cy-ay)-(cx-ax)*(gy-ay))/((bx-ax)*(cy-ay)-(cx-ax)*(by-ay)); w2=((bx-ax)*(gy-ay)-(gx-ax)*(by-ay))/((bx-ax)*(cy-ay)-(cx-ax)*(by-ay)); w0=1-w1-w2; i=tri[k]; iz=w0/z[i[0]]+w1/z[i[1]]+w2/z[i[2]]; zz=1/np.maximum(iz,1e-12); s=Z[y0:y1+1,x0:x1+1]; hit=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)&(zz<s)
        if not hit.any(): continue
        wt=np.stack([w0/z[i[0]],w1/z[i[1]],w2/z[i[2]]],-1)*zz[...,None]; c=wt@(sh[i] if sh.shape[1]==3 else np.repeat(sh[i],3,1))
        if im is not None:
            u=wt@uv[i]; h_,w_=im.shape[:2]; t=im[(u[...,1]%1*h_).astype(int)%h_,(u[...,0]%1*w_).astype(int)%w_]; c=c*np.where(t[...,:3]<=.04045,t[...,:3]/12.92,((t[...,:3]+.055)/1.055)**2.4)
            if mat.get('alphaMode')=='MASK': hit&=t[...,3]>mat.get('alphaCutoff',.5)
        s[hit]=zz[hit]; C[y0:y1+1,x0:x1+1][hit]=c[hit]
def quat(q): x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
for nd in j['nodes']:
    for pr in j['meshes'][nd['mesh']]['primitives']:
        a=pr['attributes']; p=acc(a['POSITION']); nr=acc(a['NORMAL']); uv=acc(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else None; col=acc(a['COLOR_0']) if 'COLOR_0' in a else None; ix=acc(pr['indices']).astype(int).ravel(); mat=j['materials'][pr['material']]; e=nd.get('extensions',{}).get('EXT_mesh_gpu_instancing')
        if not e: draw(p,nr,uv,col,ix,mat); continue
        t,r,s=(acc(e['attributes'][k]) for k in('TRANSLATION','ROTATION','SCALE'))
        for tt,rr,ss in zip(t,r,s):
            if (tt-P)@fw<-5: continue
            R=quat(rr); draw((p*ss)@R.T+tt,(nr/ss)@R.T/np.linalg.norm((nr/ss),axis=1,keepdims=True),uv,col,ix,mat)
C=np.clip(C/np.pi*2.6,0,1) if False else np.clip(C*.95,0,None); C=C/(1+C*.25); Image.fromarray((np.clip(np.where(C<=.0031308,C*12.92,1.055*np.clip(C,1e-9,None)**(1/2.4)-.055),0,1)*255).astype(np.uint8)).save(out)
