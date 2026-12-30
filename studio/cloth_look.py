"""Path-traced test views of cloth. Waits for the render lock before it loads the scene; 800 px and 32 samples at most.

  python cloth_look.py FILE.blend|asset:NAME[+NAME] CONTEXT AZ,EL WxH SAMPLES name:x,y,z:tx,ty,tz:lens ...

CONTEXT: "-" or a comma list of component or component/part of the measured model; "temple:..." for the temple.
Positions are in model space (x, height, z). Pictures go to work/shots.
"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bpy, core, cloth_lib as C, numpy as np
src,ctx,sun,res,spp,*shots=sys.argv[1:]
import contextlib
lock=core.cpu_lock('look'); lock.__enter__(); core.cpu_lock=lambda *a:contextlib.nullcontext()
st,ctx=(ctx.split(':')+['tabernacle'])[:2][::-1] if ':' in ctx else ('tabernacle',ctx)
if src.startswith('asset:'):
    core.reset()
    for a in src[6:].split('+'): core.load_asset(a)
else:
    bpy.ops.wm.open_mainfile(filepath=src)
s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'
stage=C.stage_materials()
if ctx!='-':
    only=set()
    for c in ctx.split(','): only.add(tuple(c.split('/')) if '/' in c else c)
    core.load_model(st,only=only,material=stage)
for m in list(bpy.data.materials):
    if m.get('shared'):
        r=stage(m.name.split('.')[0]); m.user_remap(r)
az,el=map(float,sun.split(',')[:2]); C.desert(el,az); C.stage_look(-0.5)
w,h=map(int,res.split('x')); h=h*min(w,800)//w; w=min(w,800); spp=min(int(spp),32)
for q in shots:
    n,p,t,l=q.split(':'); core.camera(tuple(map(float,p.split(','))),tuple(map(float,t.split(','))),float(l)); core.render(str(core.WORK/'shots'/f'{n}.png'),w,h,int(spp),noise=.04)
