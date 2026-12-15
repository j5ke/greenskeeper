"""Drone photography. Keep the downrange axis running to the bottom of frame."""
from math import sin,cos,pi,radians,exp,log
from mathutils import Vector,Quaternion
from launch import bpy,s,cam,horizon,ball,mesh,mat,lathe,obj,node,aim,ease,R
import coast, player
import numpy as np

def mix(a,b,t):return a+(b-a)*t
def zoom(a,b,t):return a*(b/a)**t
def clamp(v):return max(0,min(1,v))
lies=[(90,-13.25),(81.25,-272.5),(94.25,-407.5),(84.25,-498.404)]
hits=[5,41.2,68.55]
ends=[28,57,79]
cut=[35.5,63.6,84.1]

def path(i,t):
    start=hits[i]
    u=clamp((t-start)/(ends[i]-start))
    if i:u*=.008+.992*ease(0,.37,u)
    f=min(1,u/.82)
    along=1.31*u-.22*u*u if u<.82 else 1-(1-.82*(1.31-.22*.82))*((1-u)/.18)**2
    a,b=lies[i:i+2]
    x=mix(a[0],b[0],along)+[-9.25,4.5,0][i]*sin(along*pi)
    y=mix(a[1],b[1],along)
    height=4*f*(1-f) if u<.82 else .029*abs(sin((u-.82)*pi/.09))*((1-u)/.18)
    z=coast.height(x,y)
    z=mix(z,mix(coast.height(*a),coast.height(*b),f),min(1,height*2))
    return Vector((x,y,z+[31,22,19][i]*height))

def pin():
    root=obj('Eighteenth',None)
    root.location=(84.25,-504.5,coast.height(84.25,-504.5))
    ivory=mat('Enamel',(.94,.94,.87))
    dark=mat('Black grip',(.009,.01,.008))
    lathe('Cup',[(-.03,.054),(.01,.054)],dark,root)
    for k in range(5):
        lathe('Flagstick',[(k*.48,.013),(k*.48+.48,.013)],dark if k%2==1 else ivory,root)
    lathe('Acorn',[(2.39,.024),(2.435,.024),(2.46,.008)],ivory,root)
    red=mat('Tournament scarlet',(.87,.033,.009),.76)
    vs=[];fs=[]
    for k in range(25):
        for j in range(10):
            vs.append((k*.03,0,2.39-j*.05))
            h=k*10+j
            if k*j:fs.append((h-11,h-1,h,h-10))
    cloth=mesh('Silk',vs,fs,red,root)
    cloth.data.materials.append(ivory)
    for p in cloth.data.polygons:
        if p.index%9 in (0,8):p.material_index=1
    def animate(t):
        for child in root.children:child.hide_render=t>=80
        for v in cloth.data.vertices:
            u=(v.index//10)/24
            w=(v.index%10)/9
            v.co=(u*.70,(.22+.116*sin(10*u+w-t*3.5))*u,2.39-.41*w-u*(.085+.055*sin(9*u-t*2)))
        cloth.data.update()
    return animate

def shoot():
    coast.build()
    horizon.hide_render=True
    for name in ('Cool sky','Hot rim'):bpy.data.objects[name].hide_render=True
    sun=bpy.data.objects['Late sun']
    sun.location=(-100,30,67);aim(sun,(0,0,0))
    sun.data.energy=5.9
    sun.data.color=(1,.78,.52)
    tree=s.world.node_tree
    bg=tree.nodes.get('Background')
    for link in list(bg.inputs[0].links):tree.links.remove(link)
    bg.inputs[0].default_value=(.47,.47,.62,1)
    bg.inputs[1].default_value=1
    cam.data.dof.use_dof=False
    s.cycles.use_denoising=True
    cam.data.clip_start=.04
    golfer=player.build()
    golfer.rotation_mode="XYZ"
    flag=pin()
    # Tapered volumetric shot tracer follows the actual trajectory.
    trail=bpy.data.curves.new('Trace','CURVE')
    trail.dimensions='3D'
    trail.bevel_depth=.1
    trail.bevel_resolution=2
    trace=obj('Ball flight',trail)
    trace.visible_shadow=False
    spline=trail.splines.new('POLY')
    spline.points.add(39)
    gold=mat('Light',(.94,.68,.26))
    bs=gold.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(1,.68,.26,1)
    bs.inputs['Emission Strength'].default_value=1.45
    trail.materials.append(gold)
    # Ball-flight cameras leave the golfer in the follow-through at the previous lie.
    def stance(lie):
        x,y=lie
        floor=coast.height(x,y)
        golfer.location=(x,y,floor-.006)
        # Align the soles to the sidehill lie while keeping the club on the ball.
        golfer.rotation_euler.y=np.arctan(coast.height(x-1,y)-floor)
        golfer.rotation_euler.x=np.arctan(coast.height(x-1,y+.5)-coast.height(x-1,y-.5))
    def expose(t):
        i=0 if t<36 else 1 if t<64 else 2
        end=ends[i]
        lie=lies[i+1]
        point=path(i,t)
        flag(t)
        # A reverse angle cuts from the landing to the player lining up.
        setup=t>=end+1
        for child in golfer.children_recursive:child.hide_render=not setup
        if setup:
            stance(lie)
            kind=['iron','wedge','putter'][i]
            phase=.16*sin(pi*ease(end+1,cut[i],t))
            player.pose(golfer,phase,kind)
            u=ease(end+1,cut[i]+.5,t)
            az=mix(-1.19,.72,u) if i!=1 else mix(1.54,.13,u)
            altitude=mix(10,2.5,u)
            target=point+Vector((-.4,0,.66))
            camera=target+Vector((sin(az)*5.3,-cos(az)*5.3,altitude))
            lens=mix(32,47,u)
            shift=.083*u
            tilt=0
        else:
            if i:
                for child in golfer.children_recursive:child.hide_render=False
                stance(lies[i])
                player.pose(golfer,.88+.12*ease(hits[i]+2,hits[i]+4,t),['','iron','wedge'][i])
            start=[12,43.6,70.6][i]
            progress=clamp((t-start)/(end-start))
            reveal=ease(0,.45,progress)
            dive=ease(.53,1.12,progress)
            # Pull back from the spinning ball into a high bank, then dive.
            top=[192,132,108][i]
            dist=zoom([26,22,24][i],top,reveal)
            dist=zoom(dist,18 if i==2 else 14,dive)
            elevation=radians(mix(27,82,reveal)-48*dive)
            az=mix([-1.03,1.16,-.88][i],[.32,-.22,.36][i],reveal)-.76*dive
            offset=Vector((sin(az)*cos(elevation),-cos(az)*cos(elevation),sin(elevation)))
            camera=point+offset*dist
            target=point.copy()
            if i==2: target.y-=3.15*dive
            lens=35+7*(1-reveal)+3*dive
            shift=0
            tilt=-.025+.06*reveal-.045*dive
        cam.location=camera
        aim(cam,target)
        cam.data.lens=lens
        cam.data.shift_x=-shift;cam.data.shift_y=tilt
        span=(camera-point).length*36/lens
        # A broadcast-scale ball remains legible even at 170 m.
        rad=max(.021335,span*.0062) if not setup else .032
        ball.scale=(rad/R,)*3
        ball.location=point+Vector((0,0,rad))
        ball.rotation_mode='QUATERNION'
        ball.rotation_quaternion=Quaternion((1,0,0),min(t,end)*11)
        amount=1-ease(end-1,end+.1,t)
        trace.hide_render=amount<=0
        if amount>0:
            trail.bevel_depth=span*.00148*amount
            for j,p in enumerate(spline.points):
                q=j/39
                loc=path(i,t-q*min(4,t-hits[i])*amount)
                p.co=(*loc,1)
                p.radius=(1-q)**1.4
    return expose
