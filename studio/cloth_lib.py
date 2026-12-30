"""Cloth tools for the textile assets: a small XPBD cloth solver in C, sheet and hem builders, rope, hides,
fabric shaders and the web export. Units are cubits, Z up, seconds.

The solver is compiled once with the system C compiler into studio/work. It is ours, not a download.
"""
import ctypes, hashlib, json, math, os, pathlib, subprocess, sys, time
import bpy, numpy as np
import core

ROOT = core.ROOT; WEB = ROOT.parent / "public" / "assets"; WEBTEX = WEB / "tex"
for p in (WEB, WEBTEX): p.mkdir(parents=True, exist_ok=True)
G = 9.81 / core.CUBIT  # gravity in cubits per second squared

SRC = r"""
#include <math.h>
#include <stdlib.h>
#include <string.h>
#ifdef _OPENMP
#include <omp.h>
void threads(int n){omp_set_num_threads(n);}
#else
void threads(int n){(void)n;}
#endif
typedef float F; typedef int I;
#define MAXC 4
static inline F cl(F a,F l,F h){return a<l?l:(a>h?h:a);}
/* signed distance and outward normal of a rounded box {cx,cy,cz,hx,hy,hz,r} */
static F sdbox(const F*b,const F*p,F*n){F q[3],s[3],o=0,m=-1e9;I a=0;for(I k=0;k<3;k++){F d=p[k]-b[k];s[k]=d<0?-1:1;q[k]=fabsf(d)-(b[3+k]-b[6]);if(q[k]>0)o+=q[k]*q[k];if(q[k]>m){m=q[k];a=k;}}
 if(m>0){o=sqrtf(o);for(I k=0;k<3;k++)n[k]=q[k]>0?s[k]*q[k]/o:0;return o-b[6];}n[0]=n[1]=n[2]=0;n[a]=s[a];return m-b[6];}
/* capsule {a,b,r} */
static F sdcap(const F*c,const F*p,F*n){F d[3],e[3],t=0,l=0;for(I k=0;k<3;k++){d[k]=c[3+k]-c[k];e[k]=p[k]-c[k];t+=d[k]*e[k];l+=d[k]*d[k];}t=cl(t/(l+1e-12f),0,1);F o=0;for(I k=0;k<3;k++){n[k]=e[k]-t*d[k];o+=n[k]*n[k];}o=sqrtf(o)+1e-9f;for(I k=0;k<3;k++)n[k]/=o;return o-c[6];}
static void closest(const F*p,const F*a,const F*b,const F*c,F*o,F*w){F ab[3],ac[3],ap[3];for(I k=0;k<3;k++){ab[k]=b[k]-a[k];ac[k]=c[k]-a[k];ap[k]=p[k]-a[k];}
#define D(x,y)(x[0]*y[0]+x[1]*y[1]+x[2]*y[2])
 F d1=D(ab,ap),d2=D(ac,ap),v=0,t=0;if(d1<=0&&d2<=0)goto e;{F bp[3]={p[0]-b[0],p[1]-b[1],p[2]-b[2]};F d3=D(ab,bp),d4=D(ac,bp);if(d3>=0&&d4<=d3){v=1;goto e;}F vc=d1*d4-d3*d2;if(vc<=0&&d1>=0&&d3<=0){v=d1/(d1-d3);goto e;}
 F cp[3]={p[0]-c[0],p[1]-c[1],p[2]-c[2]};F d5=D(ab,cp),d6=D(ac,cp);if(d6>=0&&d5<=d6){t=1;goto e;}F vb=d5*d2-d1*d6;if(vb<=0&&d2>=0&&d6<=0){t=d2/(d2-d6);goto e;}F va=d3*d6-d5*d4;if(va<=0&&(d4-d3)>=0&&(d5-d6)>=0){t=(d4-d3)/((d4-d3)+(d5-d6));v=1-t;goto e;}F q=1/(va+vb+vc);v=vb*q;t=vc*q;}
 e:w[0]=1-v-t;w[1]=v;w[2]=t;for(I k=0;k<3;k++)o[k]=a[k]+ab[k]*v+ac[k]*t;}
typedef struct {F h;I m;I*head;I*next;I*id;I n,cap;} Hash;
static inline unsigned hs(I x,I y,I z,I m){return ((unsigned)(x*73856093)^(unsigned)(y*19349663)^(unsigned)(z*83492791))%(unsigned)m;}
static void hadd(Hash*H,I x,I y,I z,I i){if(H->n==H->cap){H->cap*=2;H->next=realloc(H->next,sizeof(I)*H->cap);H->id=realloc(H->id,sizeof(I)*H->cap);}unsigned c=hs(x,y,z,H->m);H->id[H->n]=i;H->next[H->n]=H->head[c];H->head[c]=H->n++;}
typedef struct {
 I nv,ne,ng,nt,nbox,ncap,nct,ncv,steps,every; F dt,grav,damp,ground,mu,cgap,cdepth,sthick,sdepth,drag;
 F*x,*v,*w; const I*e; const F*rest,*comp; const I*grp; const I*tri; const F*box,*cap; const I*ctri; const F*cx,*cn; const F*acc,*wind,*uv,*gap;
} Sim;
int simulate(Sim*S){
 I n=S->nv; F*x=S->x,*v=S->v,dt=S->dt; const F*w=S->w; F*p=malloc(12*(size_t)n),*N=calloc(3*(size_t)n,4);
 I*cid=malloc(4*MAXC*(size_t)n); F*pl=malloc(24*(size_t)n); char*hp=calloc(n,1);
 Hash T={0}; if(S->nct){F avg=0;for(I i=0;i<S->nct&&i<2000;i++){const F*a=S->cx+3*S->ctri[3*i],*b=S->cx+3*S->ctri[3*i+1];F d=0;for(I k=0;k<3;k++)d+=(a[k]-b[k])*(a[k]-b[k]);avg+=sqrtf(d);}avg/=(S->nct<2000?S->nct:2000);
  T.h=fmaxf(avg*1.6f,S->cdepth);T.m=S->nct*2+7;T.head=malloc(4*(size_t)T.m);memset(T.head,255,4*(size_t)T.m);T.cap=S->nct*12;T.next=malloc(4*(size_t)T.cap);T.id=malloc(4*(size_t)T.cap);
  F R=S->cdepth;for(I i=0;i<S->nct;i++){F lo[3]={1e9,1e9,1e9},hi[3]={-1e9,-1e9,-1e9};for(I j=0;j<3;j++)for(I k=0;k<3;k++){F q=S->cx[3*S->ctri[3*i+j]+k];if(q<lo[k])lo[k]=q;if(q>hi[k])hi[k]=q;}
   for(I a=floorf((lo[0]-R)/T.h);a<=floorf((hi[0]+R)/T.h);a++)for(I b=floorf((lo[1]-R)/T.h);b<=floorf((hi[1]+R)/T.h);b++)for(I c=floorf((lo[2]-R)/T.h);c<=floorf((hi[2]+R)/T.h);c++)hadd(&T,a,b,c,i);}}
 I np=0,capp=n*8;I*pr=malloc(8*(size_t)capp);
 for(I s=0;s<S->steps;s++){
  if(s%S->every==0){
   if(S->nt){memset(N,0,12*(size_t)n);for(I i=0;i<S->nt;i++){const I*t=S->tri+3*i;F*a=x+3*t[0],*b=x+3*t[1],*c=x+3*t[2],e1[3],e2[3];for(I k=0;k<3;k++){e1[k]=b[k]-a[k];e2[k]=c[k]-a[k];}F m[3]={e1[1]*e2[2]-e1[2]*e2[1],e1[2]*e2[0]-e1[0]*e2[2],e1[0]*e2[1]-e1[1]*e2[0]};for(I j=0;j<3;j++)for(I k=0;k<3;k++)N[3*t[j]+k]+=m[k];}
    #pragma omp parallel for
    for(I i=0;i<n;i++){F l=1/(sqrtf(D((N+3*i),(N+3*i)))+1e-12f);for(I k=0;k<3;k++)N[3*i+k]*=l;}}
   #pragma omp parallel for schedule(static,512)
   for(I i=0;i<n;i++){I c=0;F q[3];for(I j=0;j<S->nbox&&c<MAXC;j++)if(sdbox(S->box+7*j,x+3*i,q)<.35f)cid[MAXC*i+c++]=j;for(I j=0;j<S->ncap&&c<MAXC;j++)if(sdcap(S->cap+7*j,x+3*i,q)<.35f)cid[MAXC*i+c++]=S->nbox+j;while(c<MAXC)cid[MAXC*i+c++]=-1;
    hp[i]=0;if(S->nct){F*P=x+3*i;F best=S->cdepth*S->cdepth;unsigned H=hs(floorf(P[0]/T.h),floorf(P[1]/T.h),floorf(P[2]/T.h),T.m);for(I h=T.head[H];h>=0;h=T.next[h]){const I*t=S->ctri+3*T.id[h];F o[3],b[3];closest(P,S->cx+3*t[0],S->cx+3*t[1],S->cx+3*t[2],o,b);F d=0;for(I k=0;k<3;k++)d+=(P[k]-o[k])*(P[k]-o[k]);if(d<best){best=d;hp[i]=1;F m[3]={0,0,0};for(I j=0;j<3;j++)for(I k=0;k<3;k++)m[k]+=b[j]*S->cn[3*t[j]+k];F l=1/(sqrtf(D(m,m))+1e-9f);for(I k=0;k<3;k++){pl[6*i+k]=o[k];pl[6*i+3+k]=m[k]*l;}}}}}
   if(S->sthick>0){np=0;F h=S->sthick*1.6f;Hash Q={h,n*2+7,malloc(4*(size_t)(n*2+7)),malloc(4*(size_t)n),malloc(4*(size_t)n),0,n};memset(Q.head,255,4*(size_t)Q.m);for(I i=0;i<n;i++)hadd(&Q,floorf(x[3*i]/h),floorf(x[3*i+1]/h),floorf(x[3*i+2]/h),i);
    for(I i=0;i<n;i++){I a=floorf(x[3*i]/h),b=floorf(x[3*i+1]/h),c=floorf(x[3*i+2]/h);for(I o=0;o<27;o++){for(I k=Q.head[hs(a+o%3-1,b+o/3%3-1,c+o/9-1,Q.m)];k>=0;k=Q.next[k]){I j=Q.id[k];if(j<=i)continue;F d=0;for(I m=0;m<3;m++){F q=x[3*i+m]-x[3*j+m];d+=q*q;}if(d>h*h)continue;F du=S->uv[2*i]-S->uv[2*j],dv=S->uv[2*i+1]-S->uv[2*j+1];if(du*du+dv*dv<S->sdepth*S->sdepth)continue;if(np==capp){capp*=2;pr=realloc(pr,8*(size_t)capp);}pr[2*np]=i;pr[2*np+1]=j;np++;}}}
    free(Q.head);free(Q.next);free(Q.id);}
  }
  F kd=expf(-S->damp*dt);
  #pragma omp parallel for
  for(I i=0;i<n;i++){F*V=v+3*i;if(w[i]>0){F a[3]={S->acc[3*i],S->acc[3*i+1],S->acc[3*i+2]-S->grav};if(S->drag>0){F r=0;for(I k=0;k<3;k++)r+=(S->wind[3*i+k]-V[k])*N[3*i+k];r*=S->drag*fmaxf(1,fabsf(r));for(I k=0;k<3;k++)a[k]+=r*N[3*i+k];}for(I k=0;k<3;k++)V[k]=(V[k]+a[k]*dt)*kd;}else V[0]=V[1]=V[2]=0;for(I k=0;k<3;k++){p[3*i+k]=x[3*i+k];x[3*i+k]+=V[k]*dt;}}
  F id=1/(dt*dt);
  for(I g=0;g<S->ng;g++){
   #pragma omp parallel for
   for(I c=S->grp[g];c<S->grp[g+1];c++){I i=S->e[2*c],j=S->e[2*c+1];F ws=w[i]+w[j];if(ws<=0)continue;F*a=x+3*i,*b=x+3*j,d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};F l=sqrtf(D(d,d))+1e-9f,C=l-S->rest[c],k=S->comp[c];if(k<0){if(C<0)continue;k=-k-1;}F t=-C/(ws+k*id)/l;for(I m=0;m<3;m++){a[m]+=w[i]*t*d[m];b[m]-=w[j]*t*d[m];}}}
  for(I c=0;c<np;c++){I i=pr[2*c],j=pr[2*c+1];F*a=x+3*i,*b=x+3*j,d[3]={a[0]-b[0],a[1]-b[1],a[2]-b[2]};F l=D(d,d);if(l>=S->sthick*S->sthick||w[i]+w[j]<=0)continue;l=sqrtf(l)+1e-9f;F t=.5f*(S->sthick-l)/l/(w[i]+w[j])*1.f;for(I m=0;m<3;m++){a[m]+=w[i]*t*d[m];b[m]-=w[j]*t*d[m];}}
  #pragma omp parallel for
  for(I i=0;i<n;i++){if(w[i]<=0)continue;F*X=x+3*i,*P=p+3*i,q[3];F push=0,nn[3]={0,0,0};F gp=S->gap[i];
   for(I c=0;c<MAXC;c++){I j=cid[MAXC*i+c];if(j<0)break;F d=(j<S->nbox?sdbox(S->box+7*j,X,q):sdcap(S->cap+7*(j-S->nbox),X,q))-gp;if(d<0){for(I k=0;k<3;k++){X[k]-=d*q[k];nn[k]=q[k];}push-=d;}}
   if(hp[i]){F*c=pl+6*i;F d=0;for(I k=0;k<3;k++)d+=(X[k]-c[k])*c[3+k];d-=S->cgap;if(d<0&&d>-S->cdepth*2){F m=fminf(-d,.02f);for(I k=0;k<3;k++){X[k]+=m*c[3+k];nn[k]=c[3+k];}push+=m;}}
   if(X[2]<S->ground){push+=S->ground-X[2];X[2]=S->ground;nn[0]=nn[1]=0;nn[2]=1;}
   if(push>0){F d[3]={X[0]-P[0],X[1]-P[1],X[2]-P[2]};F dn=D(d,nn),l=0;for(I k=0;k<3;k++){d[k]-=dn*nn[k];l+=d[k]*d[k];}l=sqrtf(l)+1e-9f;F f=fminf(1,S->mu*push/l);for(I k=0;k<3;k++)X[k]-=f*d[k];}
   for(I k=0;k<3;k++)v[3*i+k]=cl((X[k]-P[k])/dt,-60,60);}
 }
 free(p);free(N);free(cid);free(pl);free(hp);free(pr);if(S->nct){free(T.head);free(T.next);free(T.id);}return np;}
"""


class _Sim(ctypes.Structure):
    _fields_ = [(k, ctypes.c_int) for k in "nv ne ng nt nbox ncap nct ncv steps every".split()] + [(k, ctypes.c_float) for k in "dt grav damp ground mu cgap cdepth sthick sdepth drag".split()] + [
        (k, ctypes.c_void_p) for k in "x v w e rest comp grp tri box cap ctri cx cn acc wind uv gap".split()]


def _lib():
    p = core.WORK / f"cloth_{hashlib.sha1(SRC.encode()).hexdigest()[:10]}.so"
    if not p.exists():
        c = p.with_suffix(".c"); c.write_text(SRC); tmp = p.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(["cc", "-O3", "-march=native", "-ffast-math", *([] if sys.platform == "darwin" else ["-fopenmp"]), "-shared", "-fPIC", "-o", str(tmp), str(c), "-lm"], check=True); os.replace(tmp, p)
    lib = ctypes.CDLL(str(p)); lib.threads(int(os.environ.get("CLOTH_THREADS", "1"))); return lib  # one thread: the box is shared, and waiting threads cost more than they give


# ---- noise ---------------------------------------------------------------------------------
def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 144269) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffffff) / 0xffffff * 2 - 1


def noise(x, y=0.0, seed=0, octaves=3, gain=0.5, period=None):
    """Smooth value noise in about -1..1. `period` (px, py) in lattice cells makes it tile."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); s = np.zeros(x.shape); a = 1; t = 0; px, py = period or (None, None)
    for o in range(octaves):
        i, j = np.floor(x), np.floor(y); u, v = x - i, y - j; u, v = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)
        W = lambda q, p: q if p is None else np.mod(q, p)
        h = lambda di, dj: _hash(W(i + di, px), W(j + dj, py), seed + o * 57)
        s += a * ((h(0, 0) * (1 - u) + h(1, 0) * u) * (1 - v) + (h(0, 1) * (1 - u) + h(1, 1) * u) * v); t += a; a *= gain; x, y = x * 2, y * 2
        if px is not None: px, py = px * 2, py * 2
    return s / t


# ---- cloth ---------------------------------------------------------------------------------
class Cloth:
    """A rectangular sheet. us, vs are positions along the cloth itself, so lengths are true cloth lengths."""

    def __init__(self, us, vs, pos, mass=None, shear=2e-6, bend=2e-5, stretch=0.0, rest_noise=0.004, seed=1, keep=None, uscale=None, vscale=None):
        self.us, self.vs = np.asarray(us, np.float32), np.asarray(vs, np.float32); nu, nv = self.nu, self.nv = len(us), len(vs)
        self.x = np.ascontiguousarray(pos, np.float32).reshape(-1, 3).copy(); self.v = np.zeros_like(self.x); self.n = nu * nv
        self.w = np.ones(self.n, np.float32) if mass is None else (1 / np.asarray(mass, np.float32).ravel()).astype(np.float32)
        U, V = np.meshgrid(self.us, self.vs); self.uv = np.stack([U, V], -1).reshape(-1, 2).astype(np.float32)
        id = np.arange(self.n).reshape(nv, nu); self.id = id; E, R, K, g = [], [], [], [0]
        keep = np.ones(self.n, bool) if keep is None else keep.ravel(); self.keep = keep
        uscale = np.ones((nv, nu)) if uscale is None else uscale; vscale = np.ones((nv, nu)) if vscale is None else vscale

        def add(a, b, comp, axis):
            for q in range(2):
                for r in range(2):
                    if axis == "u": sl = (slice(None), slice(q, None, 2)); go = r == 0
                    elif axis == "v": sl = (slice(q, None, 2), slice(None)); go = r == 0
                    else: sl = (slice(q, None, 2), slice(r, None, 2)); go = True
                    if not go: continue
                    A, B = a[sl].ravel(), b[sl].ravel(); m = keep[A] & keep[B]; A, B = A[m], B[m]; d = self.uv[A] - self.uv[B]
                    sc = np.sqrt((d[:, 0] * uscale.ravel()[A]) ** 2 + (d[:, 1] * vscale.ravel()[A]) ** 2)
                    E.append(np.stack([A, B], 1)); R.append(sc * (1 + rest_noise * noise(self.uv[A, 0] * 1.7, self.uv[A, 1] * 1.7, seed))); K.append(np.full(len(A), comp)); g.append(g[-1] + len(A))

        add(id[:, :-1], id[:, 1:], stretch, "u"); add(id[:-1], id[1:], stretch, "v")
        add(id[:-1, :-1], id[1:, 1:], shear, "d"); add(id[:-1, 1:], id[1:, :-1], shear, "d")
        # skip-two links resist folding. Four phases keep each batch free of shared points.
        for q in range(4):
            for a, b in ((id[:, q:-2:4], id[:, q + 2::4]), (id[q:-2:4], id[q + 2::4])):
                k = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1]); A, B = a[:k[0], :k[1]].ravel(), b[:k[0], :k[1]].ravel(); m = keep[A] & keep[B]; A, B = A[m], B[m]; d = self.uv[A] - self.uv[B]
                E.append(np.stack([A, B], 1)); R.append(np.hypot(d[:, 0], d[:, 1])); K.append(np.full(len(A), bend)); g.append(g[-1] + len(A))
        self.e = [E, R, K, g]
        q = np.stack([id[:-1, :-1], id[:-1, 1:], id[1:, 1:], id[1:, :-1]], -1).reshape(-1, 4); q = q[keep[q].all(1)]; self.quads = q
        self.tri = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).astype(np.int32)
        self.w[~keep] = 0; self.acc = np.zeros_like(self.x); self.wind = np.zeros_like(self.x)
        self.box, self.cap, self.mesh = np.zeros((0, 7), np.float32), np.zeros((0, 7), np.float32), None; self.gap = np.full(self.n, 0.012, np.float32)

    def nearest(self, u, v): return int(np.argmin(np.abs(self.vs - v))) * self.nu + int(np.argmin(np.abs(self.us - u)))

    def link(self, pairs, rest, comp=0.0, slack=False):
        """Extra links, for example a loop or a tie. slack=True lets them go loose."""
        E, R, K, g = self.e
        for (a, b), r in zip(pairs, rest): E.append(np.array([[a, b]])); R.append(np.array([r])); K.append(np.array([-comp - 1 if slack else comp])); g.append(g[-1] + 1)

    def pin(self, ids, pos=None):
        self.w[ids] = 0
        if pos is not None: self.x[ids] = pos

    def run(self, seconds, dt=1 / 1200, damp=1.0, ground=0.012, mu=0.5, sthick=0.0, sdepth=None, drag=0.0, cgap=0.03, cdepth=0.25, every=12, chunk=None, before=None, gravity=G):
        E, R, K, g = self.e; e = np.ascontiguousarray(np.concatenate(E), np.int32); r = np.concatenate(R).astype(np.float32); k = np.concatenate(K).astype(np.float32); gr = np.array(g, np.int32)
        ptr = lambda a: a.ctypes.data; mesh = self.mesh or (np.zeros((0, 3), np.int32), np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32))
        lib = _lib(); total = int(round(seconds / dt)); done = 0; chunk = total if chunk is None else max(1, int(round(chunk / dt)))
        while done < total:
            if before: before(self, done * dt)
            st = min(chunk, total - done); bx, cp = np.ascontiguousarray(self.box, np.float32), np.ascontiguousarray(self.cap, np.float32)
            s = _Sim(self.n, len(e), len(gr) - 1, len(self.tri), len(bx), len(cp), len(mesh[0]), len(mesh[1]), st, every, dt, gravity, damp, ground, mu, cgap, cdepth, sthick, sdepth or sthick * 2.2, drag,
                     ptr(self.x), ptr(self.v), ptr(self.w), ptr(e), ptr(r), ptr(k), ptr(gr), ptr(self.tri), ptr(bx), ptr(cp), ptr(mesh[0]), ptr(mesh[1]), ptr(mesh[2]), ptr(self.acc), ptr(self.wind), ptr(self.uv), ptr(self.gap))
            lib.simulate(ctypes.byref(s)); done += st
        return self

    def grid(self): return self.x.reshape(self.nv, self.nu, 3).astype(np.float64)

    def strain(self):
        """Mean stretch along u and v as built, for the report."""
        P = self.grid(); a = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1) / (self.us[-1] - self.us[0]); b = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0) / (self.vs[-1] - self.vs[0])
        return float(np.median(a)), float(np.median(b))


def normals(P):
    du = np.gradient(P, axis=1); dv = np.gradient(P, axis=0); n = np.cross(du, dv); return n / (np.linalg.norm(n, axis=2, keepdims=True) + 1e-12)


def resample(P, iu, iv):
    """Catmull-Rom sample of a grid at fractional indices."""
    def ax(P, t, axis):
        n = P.shape[axis]; i = np.clip(np.floor(t).astype(int), 0, n - 2); f = (t - i); sh = [1] * P.ndim; sh[axis] = -1; f = f.reshape(sh)
        def T(k):
            j = i + k; q = np.take(P, np.clip(j, 0, n - 1), axis)
            lo, hi = j < 0, j > n - 1  # straight extrapolation keeps the edges in place
            if lo.any(): m = lo.reshape(sh); q = np.where(m, 2 * np.take(P, [0], axis) - np.take(P, [1], axis), q)
            if hi.any(): m = hi.reshape(sh); q = np.where(m, 2 * np.take(P, [n - 1], axis) - np.take(P, [n - 2], axis), q)
            return q
        a, b, c, d = T(-1), T(0), T(1), T(2)
        return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))
    return ax(ax(P, np.asarray(iv, float), 0), np.asarray(iu, float), 1)


def refine(c, k=2, **kw):
    """The same cloth on a finer grid, ready for more simulation."""
    nu, nv = (c.nu - 1) * k + 1, (c.nv - 1) * k + 1; iu, iv = np.arange(nu) / k, np.arange(nv) / k
    f = lambda a, i: np.interp(i, np.arange(len(a)), a)
    d = Cloth(f(c.us, iu), f(c.vs, iv), resample(c.grid(), iu, iv), **kw); d.box, d.cap, d.mesh = c.box, c.cap, c.mesh; d.gap[:] = c.gap.min(); return d


# ---- meshes --------------------------------------------------------------------------------
class Mesh:
    """Collects vertices, faces, uvs, a wear colour and material slots, then makes one Blender object."""

    def __init__(self): self.p, self.f, self.uv, self.c, self.m, self.n = [], [], [], [], [], 0

    def add(self, p, f, uv=None, col=None, mat=0):
        p = np.asarray(p, float).reshape(-1, 3); f = np.asarray(f); k = len(p); self.p.append(p); self.f.append(f + self.n); self.m.append(np.full(len(f), mat))
        self.uv.append(np.zeros((k, 2)) if uv is None else np.asarray(uv, float).reshape(-1, 2)); c = np.zeros((k, 4)) if col is None else np.broadcast_to(np.asarray(col, float), (k, 4)); self.c.append(c); self.n += k; return self.n - k

    def object(self, name, mats, component=None, part=None, smooth=True, layer=0, link=True):
        P = np.concatenate(self.p); V = np.concatenate(self.uv); C = np.concatenate(self.c); me = bpy.data.meshes.new(name)
        quads = [f for f in self.f if f.shape[1] == 4]; F = [f.ravel() for f in self.f]; sz = np.concatenate([np.full(len(f), f.shape[1]) for f in self.f]); L = np.concatenate(F).astype(np.int32)
        me.vertices.add(len(P)); me.vertices.foreach_set("co", P.astype(np.float32).ravel()); me.loops.add(len(L)); me.loops.foreach_set("vertex_index", L); me.polygons.add(len(sz)); me.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(sz)[:-1]]).astype(np.int32))
        me.polygons.foreach_set("material_index", np.concatenate(self.m).astype(np.int32)); me.uv_layers.new(name="UVMap").data.foreach_set("uv", V[L].astype(np.float32).ravel())
        if np.any(C): a = me.color_attributes.new("wear", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", C.astype(np.float32).ravel())
        me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.full(len(sz), smooth)); me.validate()
        for m in mats: me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        if component: o["component"], o["part"], o["layer"] = component, part, layer
        if link: bpy.context.scene.collection.objects.link(o)
        return o


def quads(nv, nu, flip=False, wrap=False):
    id = np.arange(nv * nu).reshape(nv, nu); b = np.roll(id, -1, 1) if wrap else id[:, 1:]; a = id if wrap else id[:, :-1]
    q = np.stack([a[:-1], b[:-1], b[1:], a[1:]], -1).reshape(-1, 4); return q[:, ::-1] if flip else q


def sheet(M, P, us, vs, hem=None, thick=0.014, wear=None, mat=0, mat_back=None, uvf=None, keep=None):
    """A single cloth surface whose edges are turned back and rounded like a sewn hem.

    hem: {"bottom": width, "top": width, "left": width, "right": width}; the turned part lies behind the face (minus normal).
    """
    nv, nu = P.shape[:2]; N = normals(P); U, V = np.meshgrid(us, vs); uvf = uvf or (lambda u, v: (u, v)); W = np.zeros((nv, nu, 4)) if wear is None else wear
    q = quads(nv, nu); keep = None if keep is None else keep.ravel()
    if keep is not None: q = q[keep[q].all(1)]
    M.add(P, q, np.stack(uvf(U, V), -1), W.reshape(-1, 4), mat)
    for side, hw in (hem or {}).items():
        s = {"bottom": lambda a: a, "top": lambda a: a[::-1], "left": lambda a: np.swapaxes(a, 0, 1), "right": lambda a: np.swapaxes(a, 0, 1)[::-1]}[side]
        R, NN, t, WW = s(P), s(N), vs if side in ("bottom", "top") else us, s(W); d = np.abs((t if side in ("bottom", "left") else t[::-1]) - (t[0] if side in ("bottom", "left") else t[-1]))
        k = max(1, int(np.searchsorted(d, hw))); out = R[0] - R[1]; out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
        rows = [R[0], R[0] + out * thick * .5 - NN[0] * thick * .12, R[0] + out * thick * .62 - NN[0] * thick * .5, R[0] + out * thick * .5 - NN[0] * thick * .88] + [R[i] - NN[i] * thick for i in range(k + 1)] + [R[k] - NN[k] * thick * .25]
        A = np.stack(rows); a = np.meshgrid(us if side in ("bottom", "top") else vs, np.concatenate([[0, .3 * thick, .7 * thick, thick], d[:k + 1] + thick, [d[k] + 2 * thick]]))
        uv = np.stack(uvf(a[0], a[1]) if side in ("bottom", "top") else uvf(a[1], a[0]), -1); fl = side in ("bottom", "right")
        M.add(A, quads(A.shape[0], A.shape[1], flip=fl), uv, np.concatenate([WW[[0] * 4], WW[:k + 1], WW[[k]]]).reshape(-1, 4), mat if mat_back is None else mat_back)
    return N


def slab(M, P, us, vs, thick=0.03, wear=None, mat=0, mat_back=None, uvf=None, lift=0.0):
    """Cloth or hide with a true front, back and rounded rim. P is the middle surface."""
    nv, nu = P.shape[:2]; N = normals(P); U, V = np.meshgrid(us, vs); uvf = uvf or (lambda u, v: (u, v)); W = np.zeros((nv, nu, 4)) if wear is None else wear; uv = np.stack(uvf(U, V), -1); h = thick / 2
    M.add(P + N * (h + lift), quads(nv, nu), uv, W.reshape(-1, 4), mat); M.add(P + N * (lift - h), quads(nv, nu, flip=True), uv, W.reshape(-1, 4), mat if mat_back is None else mat_back)
    ring = np.concatenate([[(0, i) for i in range(nu)], [(j, nu - 1) for j in range(1, nv)], [(nv - 1, i) for i in range(nu - 2, -1, -1)], [(j, 0) for j in range(nv - 2, 0, -1)]]); j, i = ring[:, 0], ring[:, 1]
    inn = np.stack([np.clip(j, 1, nv - 2), np.clip(i, 1, nu - 2)], 1); out = P[j, i] - P[inn[:, 0], inn[:, 1]]; out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
    A = np.stack([P[j, i] + N[j, i] * (lift + h * math.cos(a)) + out * h * math.sin(a) for a in np.linspace(0, math.pi, 5)]); f = quads(5, len(ring), wrap=True, flip=True)
    M.add(A, f, np.tile(uv[j, i], (5, 1)), np.tile(W[j, i], (5, 1)), mat)


def build_spline(pts, n=6):
    """Open smooth curve through points."""
    p = np.asarray(pts, float); t = np.linspace(0, len(p) - 1, (len(p) - 1) * n + 1); return resample(np.stack([p, p]), t, [0])[0]


def frames(path):
    t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12; up = np.array([0, 0, 1.0]) if abs(t[0, 2]) < .9 else np.array([1.0, 0, 0]); a = np.cross(t[0], up); a /= np.linalg.norm(a); A = [a]
    for i in range(1, len(path)): b = A[-1] - t[i] * np.dot(A[-1], t[i]); A.append(b / (np.linalg.norm(b) + 1e-12))
    A = np.array(A); return t, A, np.cross(t, A)


def tube(M, path, r, seg=8, uv_scale=1.0, wear=None, mat=0, caps=True):
    path = np.asarray(path, float); r = np.broadcast_to(np.asarray(r, float), (len(path),)); _, A, B = frames(path); th = np.linspace(0, 2 * np.pi, seg + 1); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    P = path[:, None] + r[:, None, None] * (A[:, None] * np.cos(th)[None, :, None] + B[:, None] * np.sin(th)[None, :, None]); u, v = np.meshgrid(th / (2 * np.pi) * uv_scale * 2 * np.pi * float(r.mean()), L)
    M.add(P, quads(len(path), seg + 1), np.stack([u, v], -1), wear, mat)
    if caps:
        for e, f in ((0, True), (-1, False)): c = M.add(np.concatenate([P[e, :-1], path[[e]]]), np.array([[i, (i + 1) % seg, seg] for i in range(seg)])[:, ::(-1 if f else 1)], None, wear, mat)


def twisted(M, path, r, strands=3, pitch=None, seg=7, step=None, wear=None, mat=0, seed=0, loosen=0.0):
    """Laid rope: real strands wound round each other."""
    path = np.asarray(path, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); pitch = pitch or r * 7; step = step or pitch / 9; n = max(4, int(L[-1] / step)); s = np.linspace(0, L[-1], n)
    q = np.stack([np.interp(s, L, path[:, k]) for k in range(3)], 1)
    for _ in range(2): q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
    _, A, B = frames(q); rs = r * (0.54 if strands == 3 else 0.5); ro = r - rs * 0.93
    ph = 2 * np.pi * s / pitch + 1.2 * noise(s * .9, seed, 11 + seed)
    for k in range(strands):
        a = ph + 2 * np.pi * k / strands; o = ro * (1 + 0.10 * noise(s * 3, k, 5 + seed) + loosen); tube(M, q + (o * np.cos(a))[:, None] * A + (o * np.sin(a))[:, None] * B, rs * (1 + .07 * noise(s * 4, k + 9, seed)), seg, wear=wear, mat=mat)


def scatter(M, P, F, uv, pos, R, wear=None, mat=0):
    """Copies of a small mesh: pos (n,3), R (n,3,3) whose columns are the local axes."""
    n, k = len(pos), len(P); Q = np.einsum("nij,kj->nki", R, P) + pos[:, None]; f = (F[None] + (np.arange(n) * k)[:, None, None]).reshape(-1, F.shape[1]); w = None if wear is None else np.repeat(np.asarray(wear), k, 0)
    M.add(Q.reshape(-1, 3), f, np.tile(uv, (n, 1)), w, mat)


def stitch_shape(l=0.05, r=0.006):
    """One stitch lying on the cloth: a short thread that dives in at both ends."""
    M = Mesh(); t = np.linspace(-1, 1, 7); tube(M, np.stack([t * l / 2, 0 * t, r * 1.3 * (1 - t ** 4) - r * .6], 1), r, 6, caps=False); return M.p[0], M.f[0], M.uv[0]


def stitches(M, line, N, pitch=0.09, l=0.055, r=0.006, slant=0.0, wear=None, mat=0, seed=0):
    """Hand stitches along a polyline on the cloth, with uneven length and angle."""
    line, N = np.asarray(line, float), np.asarray(N, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]); n = int(L[-1] / pitch); rg = np.random.default_rng(seed)
    if n < 1: return
    s = (np.arange(n) + .5 + rg.uniform(-.14, .14, n)) * pitch; f = lambda a: np.stack([np.interp(s, L, a[:, k]) for k in range(3)], 1); p, nn = f(line), f(N); nn /= np.linalg.norm(nn, axis=1, keepdims=True); t = np.stack([np.interp(s + .01, L, line[:, k]) - np.interp(s - .01, L, line[:, k]) for k in range(3)], 1)
    t -= nn * (t * nn).sum(1, keepdims=True); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12; b = np.cross(nn, t); a = slant + rg.normal(0, .10, n); sc = rg.uniform(.82, 1.15, n)[:, None]
    x = (t * np.cos(a)[:, None] + b * np.sin(a)[:, None]) * sc; y = np.cross(nn, x); P, F, uv = stitch_shape(l, r); scatter(M, P, F, uv, p, np.stack([x, y, nn], 2), None if wear is None else np.tile(wear, (n, 1)), mat)


def spaced(marks, lo, hi, seed, jitter=.16):
    """Hook places between the given marks: about even, as a hand would space them."""
    rg = np.random.default_rng(seed); H = [marks[0]]
    for a, b in zip(marks[:-1], marks[1:]):
        n = max(1, int(round((b - a) / rg.uniform(lo, hi)))); t = np.linspace(a, b, n + 1)[1:]; t[:-1] += rg.uniform(-jitter, jitter, n - 1) * (b - a) / n; H += list(t)
    return np.array(H)


def panel(H, height, top, eye, y_hook, seed, fullness=.055, grid=.075, wind=1.0, bend=6e-6, shear=8e-6, seams=(), boxes=(), caps=(), sthick=.05, gust_len=5.0, hem=1.9, lots=None, seconds=(3.2, 1.0), margin=.05, dt=1 / 1500, amp=.05):
    """Hang a cloth from hooks. Local axes: x along the run, y towards the posts, z up.

    H: hook places along x; y_hook: their depth; top: height of the upper edge; eye: height of the eyelets.
    Each interval gets its own slack, so no two folds are the same.
    """
    rg = np.random.default_rng(seed); H = np.asarray(H, float); lots = rg.uniform(.35, 1.55, 60) if lots is None else lots
    slack = np.array([fullness * lots[int(((a + b) / 2) // gust_len)] * rg.uniform(.45, 1.6) for a, b in zip(H[:-1], H[1:])]); uh = np.concatenate([[0], np.cumsum(np.diff(H) * (1 + slack))]) + margin
    W = uh[-1] + margin; us = np.linspace(0, W, int(round(W / grid)) + 1); vs = np.linspace(0, height, int(round(height / grid)) + 1); U, V = np.meshgrid(us, vs); s = np.interp(us, uh, H); s[us < uh[0]] = H[0] - (uh[0] - us[us < uh[0]]); s[us > uh[-1]] = H[-1] + us[us > uh[-1]] - uh[-1]
    y0 = np.interp(us, uh, y_hook); ev = height - (top - eye); D = np.clip(ev - V, 0, None); kf = 1 + 2.2 * fullness
    P = np.stack([np.broadcast_to(s, U.shape), y0[None] + amp * noise(U * 1.4 * kf, V * .25, seed, 2) * np.clip(D / 1.5, 0, 1) - .03 * np.clip(D, 0, 1), V - (height - top)], -1); P[..., 2] = np.maximum(P[..., 2], .02)
    mass = np.ones(U.shape); mass[V < .16] = hem; mass[V > ev - .06] = 1.9; vsc, usc = np.ones(U.shape), np.ones(U.shape); usc[V > height - .2] *= .985; q = V < .15; usc[q] *= 1 + .012 * noise(U[q] * .8, 0, seed + 4)
    for sv in seams: usc[np.abs(V - sv) < grid * .8] *= .972
    c = Cloth(us, vs, P, mass=mass, bend=bend, shear=shear, rest_noise=.010, seed=seed, uscale=usc, vscale=vsc); c.gap[:] = .014
    tgt = np.stack([H, y_hook, eye + rg.normal(0, .012, len(H))], 1); c.pin([c.nearest(u, ev) for u in uh], tgt); c.box, c.cap = np.array(boxes, np.float32).reshape(-1, 7), np.array(caps, np.float32).reshape(-1, 7); U1, V1 = U.ravel(), V.ravel()
    g = rg.uniform(-1, 1, 60); g = wind * np.where(rg.random(60) < .78, np.abs(g), -.6 * np.abs(g)); gust = np.interp(U1 / gust_len, np.arange(60) + .5, g)

    def breeze(cl, t):
        k = min(1, t / .6); q = gust * (.75 + .25 * noise(U1 * .5 + t * .7, V1 * .4, seed + 9, 2)) + .35 * wind * noise(U1 * .9 + t * 1.1, V1 * .5 - t * .4, seed + 2, 2); cl.wind[:, 1] = k * q * 3.4 * np.clip((height - V1) / 2, .15, 1); cl.wind[:, 0] = k * .5 * min(1, wind) * noise(U1 * .2 + t, 0, seed + 5)
    a, b = seconds; c.run(a, dt=dt, damp=1.4, drag=.55, chunk=.05, before=breeze, mu=.45, sthick=sthick, sdepth=max(.17, sthick * 2.4)); c.run(b, dt=dt * .75, damp=7, drag=.55, chunk=.05, before=lambda cl, t: breeze(cl, a), mu=.6, sthick=sthick, sdepth=max(.17, sthick * 2.4))
    print(f"[cloth] hooks {len(H)}, run {H[-1] - H[0] + 2 * margin:.2f}, cloth {W:.2f} x {height:.2f}, strain u,v {c.strain()[0]:.4f} {c.strain()[1]:.4f}, low {c.x.min(0).round(3)}, high {c.x.max(0).round(3)}"); return c, tgt


def web_sheet(M, c, place, du, rows, uvf, flip=False):
    """Coarse copy of a cloth grid for the page: every few threads, true positions."""
    n = int((c.us[-1] - c.us[0]) / du) + 1; ku = np.unique(np.round(np.linspace(0, c.nu - 1, n)).astype(int)); kv = np.unique(np.round(np.interp(rows, c.vs, np.arange(c.nv))).astype(int)); Q = place(c.grid())[kv][:, ku]; u = c.us[ku]
    if flip: Q, u = Q[:, ::-1], u[::-1]
    M.add(Q, quads(len(kv), len(ku)), np.stack(uvf(*np.meshgrid(u, c.vs[kv])), -1))


# ---- shaders -------------------------------------------------------------------------------
def image(path, data=False):
    i = bpy.data.images.load(str(path), check_existing=True)
    if data: i.colorspace_settings.name = "Non-Color"
    if not i.packed_file: i.pack()
    return i


def fabric(name, maps, tile, lib=None, tint=(1, 1, 1), gamma=1.0, mono=None, translucent=0.0, sheen=0.15, sheen_rough=0.5, rough=(0.0, 1.0), normal=1.0, dust=(0.52, 0.38, 0.24), detail=None, spec=0.25, patchy=0.10, rand=0.0, back=None):
    """Woven or hide shader. maps: dict with diff, nor, rough paths; tile: (u, v) cubits of one repeat.

    The point colour "wear" drives it: R dust, G darkening from soot, oil or damp, B a lighter or darker lot of thread, A free.
    mono recolours a scan: (dark rgb, light rgb) picked by its luminance, so a CC0 scan of one dye can stand for another.
    """
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    def nd(t, **k):
        x = nt.nodes.new(t)
        for a, b in k.items(): setattr(x, a, b)
        return x
    def mix(a, b, f, mode="MIX"):
        x = nd("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        for s, q in ((0, f), (6, a), (7, b)):
            if hasattr(q, "is_output") or hasattr(q, "node"): L(q, x.inputs[s])
            else: x.inputs[s].default_value = q if s == 0 else (*q, 1)[:4]
        return x.outputs[2]
    def math_(op, a, b=0.0, clamp=False):
        x = nd("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, q in ((0, a), (1, b)):
            if hasattr(q, "node"): L(q, x.inputs[s])
            else: x.inputs[s].default_value = q
        return x.outputs[0]
    uv = nd("ShaderNodeUVMap", uv_map="UVMap"); mp = nd("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / tile[0], 1 / tile[1], 1); L(uv.outputs[0], mp.inputs[0])
    tx = lambda k, data: (lambda n: (L(mp.outputs[0], n.inputs[0]), n)[1])(nd("ShaderNodeTexImage", image=image(maps[k], data)))
    wr = nd("ShaderNodeAttribute", attribute_name="wear"); sp = nd("ShaderNodeSeparateColor"); L(wr.outputs["Color"], sp.inputs[0])
    pos = nd("ShaderNodeNewGeometry")
    big = nd("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 0.55; big.inputs["Detail"].default_value = 5; L(pos.outputs["Position"], big.inputs["Vector"])
    col = tx("diff", False).outputs[0]
    if mono:
        r = nd("ShaderNodeValToRGB"); lo, hi, a, b = mono; r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = a, b; r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*lo, 1), (*hi, 1); bw = nd("ShaderNodeRGBToBW"); L(col, bw.inputs[0]); L(bw.outputs[0], r.inputs[0]); col = r.outputs[0]
    col = mix(col, (*tint, 1), 1.0, "MULTIPLY")
    v = math_("ADD", 1 - patchy * .5, math_("MULTIPLY", big.outputs["Fac"], patchy)); lot = math_("ADD", v, math_("MULTIPLY", sp.outputs["Blue"], 1.0)); lot = math_("MULTIPLY", lot, math_("SUBTRACT", 1.0, sp.outputs["Green"]))
    if rand: oi = nd("ShaderNodeObjectInfo"); lot = math_("MULTIPLY", lot, math_("ADD", 1 - rand / 2, math_("MULTIPLY", oi.outputs["Random"], rand)))
    cb = nd("ShaderNodeCombineColor"); [L(lot, cb.inputs[i]) for i in range(3)]; col = mix(col, cb.outputs[0], 1.0, "MULTIPLY")
    col = mix(col, (*dust, 1), math_("MULTIPLY", sp.outputs["Red"], math_("ADD", .55, math_("MULTIPLY", big.outputs["Fac"], .9)), True))
    b = nd("ShaderNodeBsdfPrincipled"); L(col, b.inputs["Base Color"]); b.inputs["Specular IOR Level"].default_value = spec; b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Sheen Roughness"].default_value = sheen_rough
    rg = nd("ShaderNodeMapRange"); rg.inputs["To Min"].default_value, rg.inputs["To Max"].default_value = rough; L(tx("rough", True).outputs[0], rg.inputs[0]); L(rg.outputs[0], b.inputs["Roughness"])
    nm = nd("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = normal; L(tx("nor", True).outputs[0], nm.inputs["Color"]); N = nm.outputs[0]
    if detail:  # (scale per cubit, strength, distance): hand-made unevenness that the tile cannot carry
        for sc, st, ds in detail: n2 = nd("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = sc; n2.inputs["Detail"].default_value = 4; L(uv.outputs[0], n2.inputs["Vector"]); bp = nd("ShaderNodeBump"); bp.inputs["Strength"].default_value = st; bp.inputs["Distance"].default_value = ds; L(n2.outputs["Fac"], bp.inputs["Height"]); L(N, bp.inputs["Normal"]); N = bp.outputs[0]
    L(N, b.inputs["Normal"]); out = nd("ShaderNodeOutputMaterial"); sh = b.outputs[0]
    if translucent:
        t = nd("ShaderNodeBsdfTranslucent"); L(col, t.inputs[0]); L(N, t.inputs["Normal"]); ms = nd("ShaderNodeMixShader"); ms.inputs[0].default_value = translucent; L(sh, ms.inputs[1]); L(t.outputs[0], ms.inputs[2]); sh = ms.outputs[0]
    L(sh, out.inputs[0]); m["library"] = lib or name; return m


def simple(name, color, rough=0.6, metal=0.0, bump=None, lib=None, vary=0.0, wear_dust=False):
    """Plain shader with noise-broken colour and roughness, for rope, pegs, wood and pots."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new; b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; m["library"] = lib or name
    if bump or vary:
        g = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = (bump or (6, 0))[0]; n.inputs["Detail"].default_value = 6; L(g.outputs["Object"], n.inputs["Vector"])
        if bump: bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump[1]; bp.inputs["Distance"].default_value = .02; L(n.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"])
        if vary:
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; L(n.outputs["Fac"], mx.inputs[0]); mx.inputs[6].default_value = (*[c * (1 - vary) for c in color], 1); mx.inputs[7].default_value = (*[min(1, c * (1 + vary)) for c in color], 1); L(mx.outputs[2], b.inputs["Base Color"])
            r = nt.nodes.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = max(0, rough - .15); r.inputs["To Max"].default_value = min(1, rough + .15); L(n.outputs["Fac"], r.inputs[0]); L(r.outputs[0], b.inputs["Roughness"])
    if wear_dust:  # point colour "wear": R dust, G soot
        w = nt.nodes.new("ShaderNodeAttribute"); w.attribute_name = "wear"; s = nt.nodes.new("ShaderNodeSeparateColor"); L(w.outputs["Color"], s.inputs[0]); base = b.inputs["Base Color"]
        for ch, c in (("Red", (.40, .29, .19)), ("Green", (.012, .010, .008))):
            x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; L(s.outputs[ch], x.inputs[0]); x.inputs[6].default_value = base.default_value; x.inputs[7].default_value = (*c, 1)
            if base.is_linked: L(base.links[0].from_socket, x.inputs[6])
            L(x.outputs[2], base)
    return m


# ---- web copy ------------------------------------------------------------------------------
def export_web(name, objs):
    """GLB in model axes. Materials are flat and carry the library names; the page dresses them."""
    old = [(o, o.select_get()) for o in bpy.context.scene.objects]
    for o, _ in old: o.select_set(False)
    for o in objs: o.select_set(True)
    p = WEB / f"{name}.glb"; bpy.ops.export_scene.gltf(filepath=str(p), use_selection=True, export_format="GLB", export_extras=True, export_yup=True, export_apply=False, export_materials="EXPORT", export_image_format="NONE", export_animations=False, export_tangents=False, export_vertex_color="NONE")
    t = {o.data.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in objs}; drawn = sum(t[o.data.name] for o in objs)
    print(f"[web] {p.name}: {sum(t.values())} unique triangles, {drawn} drawn, {p.stat().st_size / 1e6:.2f} MB"); return sum(t.values())


def web_mat(name):
    m = bpy.data.materials.get("web_" + name)
    if not m: m = bpy.data.materials.new("web_" + name); m.use_nodes = True; m.use_backface_culling = False
    return m


def name_web(objs):
    """Rename web materials to their library names just before export."""
    for m in {s.material for o in objs for s in o.material_slots}:
        if m.name.startswith("web_"):
            n = m.name[4:]; q = bpy.data.materials.get(n)
            if q and q is not m: q.name = n + "_src"
            m.name = n


# ---- test stage ----------------------------------------------------------------------------
def desert(sun_elev=38, sun_az=140, strength=1.0, ground=True, sky=1.0):
    """Clear desert light for judging cloth: hard sun, blue fill, sand bounce. sun_az is degrees from +Y towards +X."""
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]; tx = nt.nodes.new("ShaderNodeTexGradient"); tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); r = nt.nodes.new("ShaderNodeValToRGB"); nt.nodes.remove(tx)
    nt.links.new(tc.outputs["Generated"], sx.inputs[0]); nt.links.new(sx.outputs[2], r.inputs[0]); e = r.color_ramp.elements; e[0].color = (.66, .62, .55, 1); e[1].color = (.10, .20, .45, 1); e[1].position = .75; q = e.new(.12); q.color = (.46, .55, .66, 1); nt.links.new(r.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0 * sky
    l = bpy.data.lights.new("sun", "SUN"); l.energy = 7.0 * strength; l.angle = 0.0093; l.color = (1, .93, .82); o = bpy.data.objects.new("sun", l); s.collection.objects.link(o); a, z = math.radians(sun_az), math.radians(sun_elev)
    from mathutils import Vector
    d = Vector((math.sin(a) * math.cos(z), math.cos(a) * math.cos(z), math.sin(z))); o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); s.view_settings.exposure = -0.6
    if ground:
        m = Mesh(); x = np.linspace(-160, 160, 401); X, Y = np.meshgrid(x, x); Z = .035 * (noise(X * .5, Y * .5, 3) - .6) - .01; m.add(np.stack([X, Y, Z], -1), quads(401, 401), np.stack([X, Y], -1)); t = core.TEX / "coast_sand_01"
        sm = fabric("stage_sand", {"diff": t / "diff.jpg", "nor": t / "nor.jpg", "rough": t / "rough.jpg"}, (4.5, 4.5), mono=((.23, .15, .085), (.62, .46, .29), .05, .55), sheen=0, patchy=.25, detail=[(3, .4, .1)]); return m.object("stage_ground", [sm])


def stage_materials():
    """Stand-ins for the metal and wood that other hands supply, only for test renders."""
    c = dict(gold=((.80, .52, .18), .32, 1), silver=((.75, .75, .73), .35, 1), bronze=((.48, .30, .15), .45, 1), acacia=((.24, .12, .055), .6, 0), goldRelief=((.80, .52, .18), .3, 1))
    d = {k: simple("stage_" + k, v[0], v[1], v[2], bump=(5, .15), vary=.12) for k, v in c.items()}; return lambda n: d.get(n) or d["acacia"]


def stage_look(exposure=-0.6):
    v = bpy.context.scene.view_settings; v.view_transform = "AgX"
    try: v.look = "AgX - Medium High Contrast"
    except TypeError: pass
    v.exposure = exposure


def attach_uvs_note(objs):
    return {o.name: [round(float(x), 3) for x in np.concatenate(core.bounds([o]))] for o in objs}
