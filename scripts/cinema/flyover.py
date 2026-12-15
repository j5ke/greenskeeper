"""One uninterrupted tracking shot after the tee. 48 fps samples on a 24-unit clock."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['FRAMES']=''
import launch
from launch import bpy,s,ball,cam,horizon,aim,ease,Vector,R,OUT
import drone,coast
from math import sin,cos,pi,radians

# Reuse the course, lighting and flag rig, with no player or macro cameras.
for ob in list(s.objects):
    if ob.type=='MESH' and ob not in (ball,horizon):
        bpy.data.objects.remove(ob,do_unlink=True)
flag,trace,spline=drone.shoot(aerial=True)
lies=drone.lies+[(84.25,-504.5)]
starts=[-25,48,94,137]
ends=[42,88,131,161]

def path(i,t):
    u=drone.clamp((t-starts[i])/(ends[i]-starts[i]))
    a,b=lies[i:i+2]
    # Accelerate smoothly out of the macro time scale, then roll to a stop.
    if i==0: u*=.05+.95*ease(0,.49,u)
    elif i<3: u*=.22+.78*ease(0,.24,u)
    run=1-(1-u)**1.38 if i<3 else 1.65*u-.65*u*u
    x=drone.mix(a[0],b[0],run)+[0,2.2,-1.4,.11][i]*sin(pi*run)
    y=drone.mix(a[1],b[1],run)
    f=min(1,u/.84)
    height=[31,22,17,0][i]*(4*f*(1-f)+.022*abs(sin(pi*(u-.84)/.08))*(1-u)/.16*(u>.84))
    ground=coast.height(x,y)
    if i<3:
        baseline=drone.mix(coast.height(*a),coast.height(*b),run)
        ground=drone.mix(ground,baseline,ease(0,2,height))
    return Vector((x,y,ground+height))

def expose(n):
    flag(n/24)
    i=sum(n>=v for v in starts[1:])
    p=path(i,n)
    # The camera keeps travelling over each lie while the ball settles.
    center=p.copy()
    if i<3 and n>12:
        # Sample across shot boundaries, including the next takeaway in
        # the last few frames of each hold. A change of club cannot jump the camera.
        def track(t):
            return path(sum(t>=v for v in starts[1:]),t)
        tracking=sum((track(n+d) for d in range(-3,4)),Vector())/7
        center=center.lerp(tracking,ease(12,25,n)*(1-ease(115,130,n)))
    # Keep the optical axis down range from the launch through the green.
    # The camera starts 24 cm behind the spinning ball, rises over the
    # headland, and tracks the whole flight without reversing its heading.
    pull=ease(-24,17,n)
    distance=drone.zoom(.242,181,pull)
    distance=drone.zoom(distance,145,ease(40,91,n))
    distance=drone.zoom(distance,32,ease(100,141,n))
    distance=drone.zoom(distance,12,ease(141,175,n))
    center.y-=min(2.7,max(0,p.y+504.5)*.48)*ease(118,137,n)
    el=radians(-4.4+76*ease(-13,22,n)+7*ease(22,75,n)-24*ease(116,166,n))
    az=pi-.15*ease(-4,42,n)+.26*ease(42,101,n)-.19*ease(108,170,n)
    span=distance*36/38
    # Let the ball return to near physical scale as the camera closes in.
    putt=ease(141,158,n)
    rad=drone.mix((.021335**4+(span*.0065)**4)**.25,.031,putt)
    cup=bpy.data.objects['Cup']
    cup.scale.x=cup.scale.y=1+.22*putt
    sun=bpy.data.objects['Late sun']
    sun.data.color=(1-.22*putt,.78-.055*putt,.52+.24*putt)
    sun.data.energy=5.9-1.25*putt
    offset=Vector((0,0,rad))
    center+=offset
    cam.location=center+Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))*distance
    aim(cam,center)
    cam.data.lens=38
    cam.data.shift_y=-.082*(1-ease(-17,8,n))
    ball.scale=(rad/R,)*3
    ball.location=p+offset
    # Sink behind the near grass edge and keep the camera on the pin.
    ball.location.z-=.095*ease(160,161.5,n)
    ball.rotation_euler=(1.72+(n+24)*.21,0,pi)
    cam.data.dof.use_dof=n<1
    cam.data.dof.focus_distance=max(.16,distance-rad*.85)
    cam.data.dof.aperture_fstop=2.4+4*ease(-16,0,n)
    strength=(1-ease(ends[i]-5,ends[i]+5,n))*ease(starts[i],starts[i]+3,n)*ease(-1,10,n)
    strength*=1-ease(154,160,n)
    trace.hide_render=strength<=0
    trace.data.bevel_depth=span*.00165*strength
    for j,point in enumerate(spline.points):
        q=j/39
        pos=path(i,n-q*[19,16,14,11][i])
        point.co=(*pos,1)
        point.radius=(1-q)**1.15
for sample in map(int,filter(None,os.environ.get('SHOTS','').split(','))):
    n=sample/2-64
    expose(n)
    s.render.film_transparent=n<5
    s.render.image_settings.color_mode='RGBA'
    s.render.filepath=str(OUT/f'c{sample:03}.png')
    bpy.ops.render.render(write_still=True)
