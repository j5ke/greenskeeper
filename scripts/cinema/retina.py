"""Render both formats on one overscan sensor, with separate moving film gates."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ.update(WIDTH='1280',FRAMES='',SHOTS='')
import launch as L
s=L.s
out=L.OUT
s.render.resolution_y=1280
s.render.image_settings.compression=5
s.cycles.use_adaptive_sampling=False
s.cycles.samples=4
s.cycles.max_bounces=1
s.cycles.use_denoising=True

def render(prefix,i):
    path=out/f'{prefix}{i:03}.png'
    if path.exists(): return
    s.render.filepath=str(path)
    L.bpy.ops.render.render(write_still=True)

def macro(i):
    v=i*1.6
    for a,b,x,y in [(0,18,0,36),(18,34,36,51),(34,70,51,70),(70,100,70,97)]:
        if v<=b:
            t=(x+(v-a)*(y-x)/(b-a))/12
            break
    else:t=(79+(v-80))/12
    L.pose(t)
    # Extend the out-of-focus sky beyond both gates without changing its scale.
    L.horizon.scale.y*=2
    render('m',i)

def flyover(samples):
    import flyover as F
    s.cycles.samples=3
    s.render.image_settings.color_mode='RGBA'
    for i in samples:
        n=i*.8-64
        F.expose(n)
        s.render.film_transparent=n<8
        render('c',i)

if __name__=='__main__':
    for loop in L.horizon.data.uv_layers.active.data:
        loop.uv.y=(loop.uv.y-.5)*2+.5
    for i in map(int,os.getenv('MACRO','').split(',')) if os.getenv('MACRO') else []:
        macro(i)

    if os.getenv('AERIAL'):
        flyover(map(int, os.environ['AERIAL'].split(',')))
