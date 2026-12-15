"""Second unit. Frame numbers are tenths of a unit on the site's shot clock.
The impact rigs use cm like launch.py. The drone rig works in metres."""
import os, sys, time, subprocess
from pathlib import Path
from math import sin, cos, pi, radians, sqrt, exp
sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ['FRAMES']=''
import launch as studio
from launch import bpy, obj, mesh, mat, lathe, node, bump, ball, s, cam, aim, horizon, R, OUT, ROOT, Vector, Quaternion, ease
import numpy as np

def mix(a,b,u):return a+(b-a)*u
def remove(ob):
    for child in ob.children:remove(child)
    bpy.data.objects.remove(ob,do_unlink=True)
remove(studio.peg)
remove(studio.club)
remove(bpy.data.objects['Bentgrass'])
for ob in list(s.objects):
    if ob.type=='MESH' and ob not in (ball,horizon):remove(ob)

def place_camera(at,target,lens,shift=0,up=0,focus=None,stop=.22):
    cam.location=at
    aim(cam,target)
    cam.data.lens=lens
    cam.data.shift_x=-shift
    cam.data.shift_y=up
    cam.data.dof.focus_distance=max(.1,(Vector(focus if focus is not None else target)-cam.location).length-1.9)
    cam.data.dof.aperture_fstop=stop
    horizon.location=(cam.data.shift_x*780*36/lens,cam.data.shift_y*780*36/lens+24,-780)
    horizon.scale=(780*22/lens,780*14/lens,1)

# A cut cross-section of a real 108 mm cup: the painted lip is above
# the recessed liner. Dark soil and root fibres interrupt the white edge.
C=-609.6
def putting_green():
    turf=mat('Bentgrass velvet',(.13,.23,.021),.69)
    tr=turf.node_tree
    tr.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.13
    tex=node(tr,'TexImage',image=bpy.data.images.load(str(ROOT/'images/turf.webp')))
    tc=node(tr,'TexCoord')
    scale=node(tr,'VectorMath',operation='SCALE')
    scale.inputs['Scale'].default_value=.012
    tr.links.new(tc.outputs['Object'],scale.inputs[0])
    tr.links.new(scale.outputs[0],tex.inputs[0])
    mixcol=node(tr,'MixRGB',blend_type='MULTIPLY')
    mixcol.inputs[0].default_value=1
    mixcol.inputs[2].default_value=(.68,.72,.52,1)
    tr.links.new(tex.outputs[0],mixcol.inputs[1])
    tr.links.new(mixcol.outputs[0],tr.nodes.get('Principled BSDF').inputs['Base Color'])
    bump(turf,5500,.14)
    n=192
    v=[];f=[]
    for rad,z in [(5.38,-.24),(5.44,-.02),(5.55,0),(6,0),(100,0),(1800,0)]:
        for j in range(n):
            a=j*2*pi/n
            k=len(v)
            v.append((C+rad*cos(a),rad*sin(a),z))
            if k>=n:
                h=k+1 if j<n-1 else k-n+1
                f.append((k-n,k,h,h-n))
    mesh('Putting surface',v,f,turf)
    wall=mat('Painted edge',(.78,.785,.74),.66)
    liner=mat('Liner',(.58,.6,.6),.44)
    dirt=mat('Roots',(.048,.027,.012),.95)
    dark=mat('Drain',(.005,.005,.003),1)
    bump(wall,85,.09)
    for m,profile in [(wall,[(-.12,5.4),(-.5,5.35),(-1.25,5.36)]),
                      (dirt,[(-1.25,5.36),(-2.6,5.38)]),
                      (liner,[(-2.6,5.38),(-2.67,5.14),(-9.9,5.12)]),
                      (dark,[(-9.9,5.12),(-10.5,1.2),(-13,1.2)])]:
        vs=[];fs=[]
        for z,r in profile:
            for j in range(n):
                a=j*2*pi/n;k=len(vs)
                vs.append((C+r*cos(a),r*sin(a),z))
                if k>=n:
                    h=k+1 if j<n-1 else k-n+1
                    fs.append((k-n,h-n,h,k))
        mesh(m.name,vs,fs,m)
    lathe('Socket',[(-14,2),(-13,2)],dark,None).location.x=C
    # Keep the same golden-hour key as the tee but move the sky fill over the cup.
    for name in ('Cool sky','Hot rim'):
        bpy.data.objects[name].location.x+=C
    blades(C,True)
    blades(0,True)

def blades(x0,putt=False):
    rng=np.random.default_rng(18)
    n=95000 if putt else 133000
    a=rng.uniform(0,2*pi,n)
    r=88*rng.random(n)**1.34
    x=x0+r*np.cos(a);y=r*np.sin(a)
    angle=rng.uniform(0,2*pi,n)
    height=rng.uniform(.075,.265,n) if putt else rng.uniform(.4,1.16,n)
    width=rng.uniform(.014,.046,n)
    height*=np.clip((88-r)/32,0,1)
    dx=height*(.1+.49*np.sin(angle))
    dy=height*(.23+.49*np.cos(angle))
    wx=width*np.cos(angle);wy=-width*np.sin(angle)
    if x0==C:
        good=r>5.4
        x,y,height,wx,wy,dx,dy=(arr[good] for arr in (x,y,height,wx,wy,dx,dy))
        n=len(x)
    v=np.empty((n,4,3),'f')
    for j,(z,w) in enumerate([(0,-1),(0,1),(1,.23),(1,-.23)]):
        v[:,j,0]=x+dx*z+w*wx
        v[:,j,1]=y+dy*z+w*wy
        v[:,j,2]=height*z-.018
    grass=mesh('Clipped grass',v.reshape(-1,3).tolist(),np.arange(n*4).reshape(-1,4).tolist(),None)
    for k,col in enumerate([(.055,.14,.009),(.099,.193,.019),(.172,.26,.021),(.21,.29,.026)]):
        grass.data.materials.append(mat('Leaf',col,.53))
    grass.data.polygons.foreach_set('material_index',rng.integers(0,4,n,dtype=np.int32))

def putt(t):
    # 20 feet with rolling drag and a right-to-left break.
    u=min(1,max(0,(t-88.9)/6.1))
    u*=.045+.955*ease(0,.44,u)
    run=1.68*u-.68*u*u
    past=max(0,t-95)
    x=C*run-2.3*ease(0,.42,past)
    y=11*sin(pi*run)
    z=R+.09-10.25*ease(94.91,95.6,t)+1.4*sin(pi*ease(95.6,96.15,t))
    b=Vector((x,y,z))
    ball.location=b
    ball.rotation_mode='QUATERNION'
    ball.rotation_quaternion=Quaternion((0,-1,0),-x/R)@Quaternion((0,0,1),-.46)
    for name in ('Cool sky','Hot rim'):
        light=bpy.data.objects[name]
        light.location.x=x+(-10 if name=='Cool sky' else 10)
    if t<90.2:
        dt=t-88.9
        travel=-(min(60,-x*.625) if dt>=0 else -16*sin(pi*ease(85.9,88.9,t))-.45*ease(88.9,88.4,t))
        putter.location=(travel,0,.13+travel*travel*.006)
        putter.rotation_euler.y=-travel*.01
        start=ease(84,88.9,t)
        chase=ease(88.9,90.2,t)
        offset=Vector((-26+14*start+24*chase,-48+11*start,18-5*start+27*chase))
        place_camera(b+offset,b,54-14*chase,.105*(1-chase),.035-.02*chase,stop=.14+1.66*chase)
    else:
        putter.location=(140,0,0)
        # Pull ahead, arc around the hole and brake as the ball reaches the lip.
        v=ease(90.2,94.9,t)
        remaining=x-C
        lift=sin(pi*v)
        a=mix(.25,-1.26,v)
        d=44+68*lift-16*v
        center=Vector((x-min(remaining/2,16*sin(pi*v)**.6),y*(1-.18*v),mix(z,1,v)))
        center.x=max(C,center.x)
        height=40+82*lift-7*v+30*ease(95.3,98,t)
        place_camera(center+Vector((d*sin(a),-d*cos(a),height)),center,40+9*v,0,.015,focus=center,stop=1.8-1.24*v)


def approach_setup(kind):
    import irons
    put=kind=='wedge'
    head=irons.build(kind)
    blades(0)
    bpy.ops.mesh.primitive_circle_add(vertices=96,radius=200,fill_type="NGON",location=(0,0,-.015))
    bed=mat('Fringe',(.017,.041,.003),.95)
    bed.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.03
    bump(bed,890,.25)
    bpy.context.object.data.materials.append(bed)
    # Small cuttings and fragments of soil come off the leading edge.
    rng=np.random.default_rng(78)
    leaf=mat('Cuttings',(.18,.31,.019),.39)
    root=mat('Loam',(.049,.025,.009),.78)
    cut=[]
    for i in range(96):
        length=rng.uniform(.11,.83)
        piece=mesh('Divot',[(0,-.038,0),(.08,.03,0),(-length,.018,.11),(-length,.006,.17)],
                   [(0,1,2),(0,2,3),(1,3,2),(0,3,1)],root if i%4==1 else leaf)
        cut.append((piece,Vector((-rng.uniform(.4,3.6),rng.uniform(-3.4,3.4),0)),
                    Vector((-rng.uniform(2,31),rng.uniform(-7,7),rng.uniform(2,15))),rng.uniform(0,.29)))
    loft=radians(42 if put else 26)
    # Apply deformation in clubface space independently of backspin.
    contact=obj('Contact normal',None)
    contact.rotation_euler.y=loft
    ball.parent=contact
    ball.rotation_mode='QUATERNION'
    unrotate=Quaternion((0,1,0),-loft)
    def shot(t):
        dt=t-(68.55 if put else 41.2)
        # Ramp into high-speed photography without stopping the club.
        travel=2.15*dt+8.6*dt**3
        u=max(0,travel)
        speed=1.28 if put else 1.43
        launch=.65 if put else .34
        # Integrate speed during contact. Normal displacement gives the
        # remaining overlap, with elastic recovery before separation.
        duration=2.05 if put else 1.78
        move=speed*(.5*u*u/duration if u<duration else u-.5*duration)
        overlap=(u-move)*cos(loft)-(.087*u+launch*move)*sin(loft)
        squash=max(0,overlap/R)
        radial=(1-squash)**-.5
        contact.scale=(1-squash,radial,radial)
        center=Vector((-move,0,R+.37+move*launch))
        contact.location=center
        ball.location=(0,0,0)
        ball.rotation_quaternion=unrotate@Quaternion((0,1,0),move*(.138 if put else .086))@Quaternion((0,0,1),-.65 if put else -.44)
        head.location=(-travel,.003*travel**2,.37-.087*travel+.005*travel**2)
        head.rotation_euler=(0,-.009*travel,.007*travel)
        for piece,origin,velocity,delay in cut:
            p=max(0,dt-.19-delay)
            piece.location=origin+velocity*p-Vector((0,0,5*p*p))
            piece.rotation_euler=(p*16,p*8,delay*33+p*7)
        # Look down across the strike so the ball separates against grass.
        pivot=ease(-1.45,.1,dt)
        chase=ease(.28,1.5,dt)
        angle=mix(-.42,-.16,pivot)+chase*.42
        dist=mix(37,21,pivot)+chase*18
        lift=mix(14,5,pivot)+chase*11
        offset=Vector((dist*sin(angle),-dist*cos(angle),lift))
        place_camera(center+offset,center,55,.105*(1-ease(-1.3,0,dt)),.01,stop=.105)
        horizon.location.x+=220
    return shot

frames=list(map(int,os.environ['SHOTS'].split(',')))
if min(frames)>=864:
    putting_green()
    bpy.data.objects["Late sun"].data.color=(1,.68,.38)
    bpy.data.objects["Late sun"].data.energy=12
    if min(frames)<902:
        import irons
        putter=irons.build('putter')
    else:putter=obj('Dummy',None)
    pose=putt
elif 399<=min(frames)<=425 or 673<=min(frames)<=698:
    pose=approach_setup('iron' if min(frames)<500 else 'wedge')
else:
    import drone
    pose=drone.shoot()
for frame in frames:
    reveal=pose(frame/10)
    s.render.filepath=str(OUT/('r%04d.png'%frame))
    tic=time.time()
    bpy.ops.render.render(write_still=True)
    if reveal and reveal[1]>0:
        visible,opacity=reveal
        for ob in visible: ob.hide_render=False
        output=Path(s.render.filepath)
        clean=output.with_suffix('.clean.png')
        output.rename(clean)
        actor=output.with_suffix('.actor.png')
        s.render.filepath=str(actor)
        bpy.ops.render.render(write_still=True)
        subprocess.run(['ffmpeg','-loglevel','error','-y','-i',actor,'-i',clean,
                        '-filter_complex',f'blend=all_opacity={opacity}',output],check=True)
        clean.unlink()
        actor.unlink()
    print('Frame',frame,'seconds',time.time()-tic,flush=True)
