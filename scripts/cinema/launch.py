"""Offline macro shot. Blender 5.3 / Cycles, geometry in centimetres."""
import bpy, bmesh, math, os, random, time
from math import sin,cos,sqrt,pi,radians,exp
from pathlib import Path
from mathutils import Vector, Quaternion
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(os.getenv('GK_WORK','/tmp/address'))
rng=random.Random(639)
R=2.1335
Z=5.95
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.render.use_persistent_data=True
s.cycles.samples=int(os.getenv('SAMPLES',8))
s.cycles.max_bounces=2
s.cycles.diffuse_bounces=1
s.cycles.glossy_bounces=1
s.cycles.use_denoising=True
s.cycles.sample_clamp_indirect=4
s.render.resolution_x=int(os.getenv('WIDTH',960))
s.render.resolution_y=round(s.render.resolution_x*9/16)
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=12
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=.1

def obj(name,data,parent=None):
    ob=bpy.data.objects.new(name,data)
    s.collection.objects.link(ob)
    ob.parent=parent
    return ob

def mesh(name,v,f,mat=None,parent=None,smooth=True):
    m=bpy.data.meshes.new(name)
    m.from_pydata(v,[],f)
    if mat: m.materials.append(mat)
    if smooth: m.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    return obj(name,m,parent)

def node(tree,kind,**params):
    n=tree.nodes.new('ShaderNode'+kind)
    for k,v in params.items():setattr(n,k,v)
    return n

def mat(name,color,rough=.4,metal=0,coat=.0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',(*color,1)),('Roughness',rough),('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.14)]:
        bs.inputs[k].default_value=v
    return m

def bump(m,scale,amount):
    tr=m.node_tree
    tex=node(tr,'TexNoise')
    tex.inputs['Scale'].default_value=scale
    tex.inputs['Detail'].default_value=2
    b=node(tr,'Bump')
    b.inputs['Distance'].default_value=amount
    b.inputs['Strength'].default_value=.28
    tr.links.new(tex.outputs[0],b.inputs['Height'])
    tr.links.new(b.outputs[0],tr.nodes.get('Principled BSDF').inputs['Normal'])

def lathe(name,profile,material,parent,n=80):
    v=[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for z,r in profile for i in range(n)]
    f=[(k+i,k+(i+1)%n,k+(i+1)%n+n,k+i+n) for k in range(0,len(v)-n,n) for i in range(n)]
    f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    return mesh(name,v,f,material,parent)

def ball_print():
    # Separate the pale pin and putting surface from the green app tile.
    # Read the red channel in sRGB so the shading at the pin tip survives.
    logo=bpy.data.images.load(str(ROOT/'images/greenskeeper-logo.png'))
    logo.colorspace_settings.name='Non-Color'
    logo.scale(360,360)
    rgba=np.empty((360,360,4),dtype=np.float32)
    logo.pixels.foreach_get(rgba.ravel())
    coverage=np.clip((rgba[:,:,0]-.31)/.39,0,1)
    ink=bpy.data.images.load(str(OUT/'ink.public.png'))
    pixels=np.empty((1200,1200,4),dtype=np.float32)
    ink.pixels.foreach_get(pixels.ravel())
    pixels[581:941,420:780,:3]*=1-coverage[:,:,None]
    ink.pixels.foreach_set(pixels.ravel())
    ink.update()
    return ink

def ball_shell():
    # Equalize an icosahedral six-frequency geodesic layout by repelling the
    # centres. Each recess is cut into the mesh, including its rolled edge.
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=1,radius=1)
    coords=set()
    for face in bm.faces:
        a,b,c=[v.co for v in face.verts]
        for i in range(7):
            for j in range(7-i):
                p=(a*i+b*j+c*(6-i-j)).normalized()
                coords.add(tuple(round(x,4) for x in p))
    centers=np.array(sorted(coords))
    assert len(centers)==362,len(centers)
    for _ in range(32):
        diff=centers[:,None]-centers
        dist=np.linalg.norm(diff,axis=2)+np.eye(len(centers))
        centers+=np.sum(diff*np.maximum(.198/dist-1,0)[:,:,None],axis=1)*.23
        centers/=np.linalg.norm(centers,axis=1)[:,None]
    pitch=np.min(dist,axis=1)
    bm.clear()
    bmesh.ops.create_icosphere(bm,subdivisions=8,radius=1)
    m=bpy.data.meshes.new('Cast urethane')
    bm.to_mesh(m);bm.free()
    count=len(m.vertices)
    xyz=np.empty((count,3),np.float32)
    m.vertices.foreach_get('co',xyz.ravel())
    depth=np.zeros(count)
    for center,d in zip(centers,pitch):
        r=d*.473
        a,b,c=center
        q=((xyz[:,0]-a)**2+(xyz[:,1]-b)**2+(xyz[:,2]-c)**2)/(r*r)
        # Fractional polynomial with a round shoulder, 0.245 mm depth.
        edge=np.maximum(0,1-q)
        depth+=.0245*edge*edge/(edge+.055)*1.055
    xyz*=(R-depth[:,None])
    m.vertices.foreach_set('co',xyz.ravel())
    m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool))
    # A cylindrical ink transfer follows the physical shell.
    idx=np.empty(len(m.loops),dtype=np.int32)
    m.loops.foreach_get('vertex_index',idx)
    uv=np.column_stack((.5+np.arctan2(xyz[:,0],-xyz[:,1])*.58,.5+np.arcsin(xyz[:,2]/(R-depth))*.58))
    corners=uv[idx].astype(np.float32).reshape(-1,3,2)
    seam=np.ptp(corners[:,:,0],axis=1)>.5
    corners[seam,:,0]=0
    m.uv_layers.new().data.foreach_set('uv',corners.ravel())
    shell=mat('Tour finish',(.87,.88,.86),.31,0,.26)
    tr=shell.node_tree
    ink=node(tr,'TexImage',image=ball_print(),extension='EXTEND')
    mix=node(tr,'MixRGB')
    mix.inputs[1].default_value=(.003,.037,.019,1)
    mix.inputs[2].default_value=(.88,.9,.86,1)
    tr.links.new(ink.outputs[0],mix.inputs[0])
    tr.links.new(mix.outputs[0],tr.nodes.get('Principled BSDF').inputs['Base Color'])
    bump(shell,510,.0006)
    m.materials.append(shell)
    return obj('Greenskeeper 1',m)

ball=ball_shell()
peg=obj('Tee pivot',None)
wood=mat('Oiled birch',(.76,.52,.25),.34,0,.14)
bump(wood,90,.005)
lathe('Turned wood',[(-.4,.155),(1.1,.17),(2.8,.195),(3.1,.22),(3.28,.27),(3.46,.36),(3.61,.48),(3.74,.57),(3.87,.586),(3.885,.57),(3.884,.53),(3.81,.28),(3.79,.02)],wood,peg)
green=mat('Ink',(.006,.055,.035),.42)
for z in [2.52,2.62]:lathe('Depth mark',[(z,.197),(z+.034,.197)],green,peg)
# Individual bent, folded blades. Each clump shares a root and direction.
def links_grass():
    bpy.ops.mesh.primitive_plane_add(size=54,location=(0,1,-.05))
    bpy.context.object.data.materials.append(mat('Root bed',(.006,.021,.002),1))
    mats=[]
    for k,col in enumerate([(.08,.16,.012),(.105,.23,.015),(.17,.25,.022),(.056,.14,.008),(.21,.24,.036)]):
        m=mat('Fescue '+str(k),col,.46)
        tr=m.node_tree
        out=tr.nodes.get('Material Output')
        trans=node(tr,'BsdfTranslucent')
        trans.inputs[0].default_value=(*col,1)
        mix=node(tr,'MixShader');mix.inputs[0].default_value=.34
        tr.links.new(trans.outputs[0],mix.inputs[2])
        tr.links.new(tr.nodes.get('Principled BSDF').outputs[0],mix.inputs[1])
        tr.links.new(mix.outputs[0],out.inputs['Surface'])
        mats.append(m)
    verts=[];faces=[];colors=[]
    u=rng.uniform
    for i in range(29000):
        x,y=(u(-21,19),u(-17,23)) if i<20500 else (u(-40,35),u(-30,66))
        if x*x+y*y<.044:continue
        a=u(0,2*pi)
        for j in range(4):
            h=u(.54,1.23)*(1+.07*sin(x*2+y))
            a+=u(.76,2.34)
            b=a+u(-.8,.8)
            dx,dy=cos(a)*u(.05,.62),sin(a)*u(.06,.59)
            w=u(.02,.073)
            n=len(verts)
            for z,r in [(0,1),(.65,.74),(1,.16)]:
                X=x+dx*z**1.55+.07*z
                Y=y+dy*z**1.55
                verts.extend(((X-w*r*sin(b),Y+w*r*cos(b),h*z),(X+w*r*sin(b),Y-w*r*cos(b),h*z)))
            faces.extend(((n,n+1,n+3,n+2),(n+2,n+3,n+5,n+4)))
            colors.extend([rng.randrange(len(mats))]*2)
    grass=mesh('Bentgrass',verts,faces)
    for m in mats:grass.data.materials.append(m)
    grass.data.polygons.foreach_set('material_index',np.array(colors,dtype=np.int32))
links_grass()

def aim(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,loc,energy,color,kind='AREA',size=10):
    data=bpy.data.lights.new(name,kind);data.energy=energy;data.color=color
    if kind=='AREA':data.shape='DISK';data.size=size
    if kind=='SUN':data.angle=.052
    ob=obj(name,data);ob.location=loc;aim(ob,(0,0,Z))
    return ob
s.world=bpy.data.worlds.new('Evening')
s.world.use_nodes=True
tree=s.world.node_tree
env=node(tree,'TexEnvironment',image=bpy.data.images.load(bpy.utils.resource_path('LOCAL')+'/datafiles/studiolights/world/forest.exr'))
bg=tree.nodes.get('Background')
tree.links.new(env.outputs[0],bg.inputs[0])
bg.inputs['Strength'].default_value=.225
light('Late sun',(16,16,12),17,(1,.57,.24),'SUN')
light('Cool sky',(-10,-7,19),450,(.71,.82,1),size=18)
light('Hot rim',(10,10,9),720,(1,.63,.27),size=4)
cam=obj('Macro',bpy.data.cameras.new('Macro'))
s.camera=cam
cam.data.lens=62
cam.data.dof.use_dof=True
cam.data.dof.aperture_fstop=.085
cam.data.dof.aperture_blades=9
cam.data.clip_end=3000
# Far field, out of focus. Separate the photographed background from the
# lighting environment so reflections have full hemispherical coverage.
back=mat('Cypress point',(1,1,1))
tr=back.node_tree
image=node(tr,'TexImage',image=bpy.data.images.load(str(ROOT/'images/tee.webp')),extension='EXTEND')
emit=node(tr,'Emission')
emit.inputs[1].default_value=.86
tr.links.new(image.outputs[0],emit.inputs[0])
tr.links.new(emit.outputs[0],tr.nodes.get('Material Output').inputs[0])
bpy.ops.mesh.primitive_plane_add(size=2)
horizon=bpy.context.object
horizon.data.materials.append(back)
horizon.visible_shadow=horizon.visible_diffuse=horizon.visible_glossy=False
horizon.parent=cam;horizon.location=(0,0,-780)
horizon.scale=(245,138,1)

club=obj('Driver pivot',None)
graphite=mat('Clear coated graphite',(.009,.013,.019),.19,.63,.5)
crown=mat('Midnight lacquer',(.007,.013,.025),.145,.56,.72)
bump(crown,430,.002)
titanium=mat('Brushed titanium',(.083,.089,.103),.43,.76,.09)
rim=mat('Milled steel',(.54,.52,.48),.245,.97,.12)
groove=mat('Score lines',(.025,.024,.02),.48,.62)
trim=mat('Champagne edge',(.59,.32,.105),.26,.91,.16)
rubber=mat('Carbon composite',(.006,.009,.011),.34,.37,.11)
silver=mat('Ceramic score paint',(.82,.85,.87),.34,.17)
satin=mat('Satin nickel',(.48,.46,.415),.31,.47,.19)
bump(satin,270,.005)
bump(titanium,340,.006)
bump(graphite,430,.002)
# Contoured perimeter loft with heel and toe weights, crown and rolled sole.
# Local negative X is the striking normal, origin at the sweet spot.
def signpow(x,p):return math.copysign(abs(x)**p,x)
def face(y,z):
    return .181*z+.016*y*y+.019*z*z
def shell():
    # Offset, half-width, half-height, toe shift, crown rise, exponent, finish.
    sections=[
        (0,.08,.04,0,0,.72,titanium),(0,1.7,1,0,0,.72,titanium),
        (0,3.85,2.03,0,0,.72,titanium),(0,4.84,2.48,0,0,.72,titanium),
        (.02,4.88,2.52,0,0,.72,groove),(.038,4.92,2.55,0,0,.72,rim),
        (.12,5.03,2.63,0,0,.72,crown),(.4,5.29,2.74,0,.02,.73,crown),
        (.85,5.53,2.84,0,.04,.75,crown),(1.4,5.78,2.9,-.06,.06,.8,crown),
        (2.4,6.04,2.95,-.11,.06,.85,crown),(3.4,6.09,2.92,-.21,.04,.9,crown),
        (4.8,5.96,2.7,-.33,0,.94,crown),(6,5.68,2.31,-.5,-.08,.98,crown),
        (7.5,5.16,1.79,-.75,-.18,1,crown),(9,4.25,1.11,-1,-.29,1,crown),
        (9.85,3.44,.71,-1.13,-.34,1,crown),(10.54,2.46,.42,-1.2,-.38,.98,crown),
        (10.91,1.58,.21,-1.2,-.4,.95,crown),(11.21,.05,.04,-1.2,-.4,.94,crown)]
    v=[];f=[];mats=[];N=128
    for k,(x,w,h,oy,oz,e,material) in enumerate(sections):
        for j in range(N):
            a=2*pi*j/N
            y=w*signpow(cos(a),e)+oy
            # Full high toe with a narrower heel and a swept sole.
            y*=1+.126*signpow(sin(a),e)*max(0,1-x/8)
            z=h*signpow(sin(a),e)+oz-.073*y
            # Tapered nickel inlay follows the toe under the lacquered crown.
            if 8<=k<=18 and 56<=j<=81:
                u=(x-1.4)/9.51
                depth=max(0,min(1,1.4*sin(pi*u)))
                lip=62+1.6*u
                if j<64: q=56+(lip-56)*(j-56)/8
                elif j<=72: q=lip+(j-64)*(.035+.98*depth)
                else: q=lip+8*(.035+.98*depth)+(81-lip-8*(.035+.98*depth))*(j-72)/9
                a=2*pi*q/N
                y=(w*signpow(cos(a),e)+oy)*(1+.126*signpow(sin(a),e)*max(0,1-x/8))
                z=h*signpow(sin(a),e)+oz-.073*y
                if 64<=j<=72:y+=.032

            v.append((x+face(y,z)*max(0,1-x/6),y,z))
            if k:
                i=(k-1)*N+j;n=(k-1)*N+(j+1)%N
                f.append((i,n,n+N,i+N))
                use=material
                if k>=9 and 73<=j<=98:use=rubber
                if 9<=k<=18 and 64<=j<72:use=satin
                if 9<=k<=18 and j in (63,72):use=groove

                mats.append(use)
    f.extend((tuple(reversed(range(N))),tuple(range(len(v)-N,len(v)))))
    m=mesh('460 cc driver',v,f,None,club)
    materials=[titanium,crown,groove,rim,trim,rubber,satin]
    for a in materials:m.data.materials.append(a)
    for p,material in zip(m.data.polygons,mats):p.material_index=materials.index(material)
    sub=m.modifiers.new('Polished seams','SUBSURF');sub.render_levels=2
    # Four banks of laser scoring with longer tapered sight lines.
    for side in (-1,1):
        for group in range(4):
            for row in range(7):
                major=row==6
                if major and group==3:continue
                z=(group-1.5)*1.14+(.57 if major else (row-2.5)*.146)
                edge=4.56*max(0,1-abs(z/2.39)**(2/.72))**(.72/2)
                start=1.65+.045*z
                v=[];f=[]
                for i in range(33):
                    u=i/32
                    y=side*(start+(edge-start)*u)*(1+.126*z/2.48)
                    width=.051*sin(pi*u)**.54 if major else .016
                    for dz in (-width,width):
                        Z=z-.073*y+dz
                        v.append((face(y,Z)-.016,y,Z))
                    if i:f.append((2*i-2,2*i-1,2*i+1,2*i))
                mesh('Laser score',v,f,silver,club)

shell()
for name,z1,z2,r1,r2,finish in [
 ('Adapter',0,2,.76,.625,graphite),('Ring',2,2.085,.625,.615,trim),
 ('Tuning sleeve',2.085,2.55,.615,.605,rubber),('Ring',2.55,2.6,.605,.605,rim),
 ('Ferrule',2.6,3.51,.605,.431,graphite),('Graphite',3.51,115,.431,.71,graphite),
 ('Index',3.55,3.59,.44,.44,trim),('Index',3.68,3.71,.44,.44,trim)]:
    part=lathe(name,[(z1,r1),(z2,r2)],finish,club)
    part.location=(1.91,4.22,1.04)
    part.rotation_euler=(radians(-31),radians(-3),0)
def ease(a,b,t):
    x=min(1,max(0,(t-a)/(b-a)))
    return x*x*(3-2*x)

def pose(t):
    hit=5
    # Cinematic time dilation. 46 m/s at contact, 69 m/s off the face.
    dt=t-hit
    travel=(8.85*dt+2.6*dt**3)*(.30+.70*ease(0,.68,abs(dt)))
    # Integrate a rising velocity during compression and restitution.
    u=max(0,travel)
    move=.755*u*u/.79 if u<.79 else 1.51*(u-.395)
    center=Vector((-move,0,Z+move*.226-.000098*move**2))
    crush=max(0,u-move)/R
    ball.location=center
    ball.rotation_mode='QUATERNION'
    ball.rotation_quaternion=Quaternion((0,1,0),move*.038)@Quaternion((0,0,1),-.405)@Quaternion((1,0,0),.03)
    ball.scale=(1-crush,1+crush*.48,1+crush*.48)
    peg.rotation_euler.y=-1.6*ease(5.08,5.92,t)
    club.location=(R-.054-travel,travel**2*.0033,Z-.46+.03*travel+.00455*travel**2)
    club.rotation_euler=(0,-.009*travel,.010*travel)
    # Start from the toe, ease around to follow the launch.
    angle=-.51+.10*ease(0,5,t)+2.04*ease(5.02,9,t)
    dist=39-3*ease(0,5,t)+6*ease(5,8,t)+max(0,t-7.3)**3*4.2
    cam.location=center+Vector((dist*sin(angle),-dist*cos(angle),-.6+2.6*ease(0,5,t)-.14*dist*ease(5.1,8.6,t)))
    aim(cam,center)
    cam.data.dof.focus_distance=(cam.location-center).length-1.97
    cam.data.shift_x=-.195+.16*ease(1,5,t)+.035*ease(5,7,t)
    cam.data.shift_y=-.047+.02*ease(1,5,t)-.103*ease(5.2,8.4,t)+.1*ease(9,12,t)
    # Rack focus from the dimples to the setting sun in the cypress.
    pan=ease(5.7,10.8,t)
    widen=ease(1.2,6.9,t)
    width=314+78*widen+249*pan
    height=186+46*widen+148*pan
    horizon.location.x=cam.data.shift_x*453-23+175*widen-558*pan
    horizon.location.y=cam.data.shift_y*453+30*ease(0,5,t)-137*ease(5,10,t)
    horizon.scale=(width,height,1)
    # The shadowed hemisphere faces the lens at the end of the drive.
    sun=bpy.data.objects['Late sun']
    sun.location=(16-32*pan,16-17*pan,12-3.5*pan)
    aim(sun,(0,0,Z))
    sun.data.energy=17-7*pan
for frame in map(int,filter(None,os.getenv('FRAMES','0').split(','))):
    pose(frame/12)
    s.render.filepath=str(OUT/('f%03d.png'%frame))
    tic=time.time()
    bpy.ops.render.render(write_still=True)
    print('Frame',frame,'seconds',time.time()-tic,flush=True)

# Sample the accelerated opening directly, including subframes at impact.
if os.getenv('SHORT_MACRO'):
    for a,b,i,j in [(0,18,0,36),(18,34,36,51),(34,70,51,70),(70,80,70,79)]:
        for frame in range(a,b):
            pose((i+(frame-a)*(j-i)/(b-a))/12)
            s.render.filepath=str(OUT/f'b{frame:03}.png')
            bpy.ops.render.render(write_still=True)

# Render the same printed ball in isolation for the overhead camera.
if os.getenv('OVERHEAD'):
    pose(0)
    for ob in s.objects:
        if ob.type=='MESH' and ob!=ball:
            ob.hide_render=True
    cam.data.type='ORTHO'
    cam.data.ortho_scale=4.34
    cam.data.shift_x=cam.data.shift_y=0
    cam.data.dof.use_dof=False
    cam.location=ball.location+Vector((-15.7,-36,1.1))
    aim(cam,ball.location)
    s.render.resolution_x=s.render.resolution_y=768
    s.render.film_transparent=True
    s.render.image_settings.color_mode='RGBA'
    s.render.filepath=str(OUT/'overhead.png')
    bpy.ops.render.render(write_still=True)
