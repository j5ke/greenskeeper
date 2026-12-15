"""The coastal par five. All scene coordinates are metres, south is -Y."""
from pathlib import Path
from math import sin,cos,tau
from random import Random
import numpy as np
import bpy

ROOT=Path(__file__).resolve().parents[2]
_grid=None

def ease(a,b,v):
    t=np.clip((v-a)/(b-a),0,1)
    return t*t*(3-2*t)

def blur(m,n):
    for _ in range(n):
        p=np.pad(m,1,mode='edge')
        m=.25*p[1:-1,1:-1]+.125*(p[1:-1,2:]+p[1:-1,:-2]+p[2:,1:-1]+p[:-2,1:-1])+.0625*(p[2:,2:]+p[2:,:-2]+p[:-2,2:]+p[:-2,:-2])
    return m

def survey():
    global _grid
    if _grid is not None:return _grid
    image=bpy.data.images.load(str(ROOT/'images/hole.webp'),check_existing=True)
    w,h=image.size
    pixels=np.empty((h,w,4),np.float32)
    image.pixels.foreach_get(pixels.ravel())
    r,g,b=pixels[::-1,:,:3].transpose(2,0,1)
    x=np.arange(w)[None,:]/4
    d=np.arange(h)[:,None]/4
    # Trace the sand including the shaded west lips, recovering the bowl
    # by diffusion at two scales. The larger radius softens the turf shoulder.
    limits=(((d>298)&(d<399)&(x>94)&(x<130))|((d>497)&(d<533)&(x>41)&(x<129)))
    sand=limits & (b>.064)&(r>.10)&(b>.35*g)
    bowl=blur(sand.astype(np.float32),4)
    dip=blur(bowl[::4,::4],8).repeat(4,axis=0).repeat(4,axis=1)
    sandz=-1.35*bowl-.78*dip+.28*blur(bowl,10)
    # Blue coves and exposed pale rocks. Distance from the inland edge
    # provides the undercut at the top of the cliff.
    water=(b>r*1.13)&(b>.022)&(x>123)
    coast=np.interp(d.ravel(),np.arange(0,561,20),
       [119,119,127,140,124,130,129,122,120,125,136,129,124,128,134,
        135,135,137,131,131,127,127,141,135,133,139,145,144,141])[:,None]
    rough=np.sin(1.37*x+.81*d)+np.sin(.43*x+1.33*d)+np.sin(2.2*x-.23*d)
    shelf=ease(-5,13,x-coast+.75*rough)
    sea=blur(water.astype(np.float32),4)*ease(-3,10,x-coast)
    reef=np.minimum(1,1-blur(water.astype(np.float32),2))*(1-ease(164,181,x))
    rock=np.maximum(0,.4+1.7*np.sqrt(r)+rough*.44+np.sin(.51*d)*.52)
    cliff=blur((shelf*(1-sea)*rock*reef).astype('f'),2)
    cut=np.maximum(shelf,sea)
    _grid=image,sandz,cut,cliff
    return _grid

def elevation(x,d):
    _,sand,cut,rock=survey()
    i=np.clip(np.rint(x*4).astype(int),0,723)
    j=np.clip(np.rint(d*4).astype(int),0,2171)
    blend=1-ease(0,24,np.maximum(-d,d-543))
    # One long ridge crossing the playing line, then a flat putting surface.
    green=1-ease(21,39,np.hypot(x-84,d-504))
    waves=1.9*np.sin(d*.041+x*.018)+1.05*np.cos(d*.073-x*.104)+.43*np.sin(x*.202+d*.067)
    upland=ease(58,-80,x)+ease(0,160,np.maximum(-d,d-543))
    relief=23+11*np.sin(x*.038+d*.013)+7*np.cos(d*.05-x*.026)+3.2*np.sin(d*.133+x*.089)
    land=waves*(1-green)-.25*green + (1-ease(0,380,x-68))*upland*relief
    ridge=.22*ease(67,26,x)*(1.15*np.sin(x*.367+d*.3)+.76*np.sin(x*.72-d*.18)+.52*np.cos(x*1.12+d*.91))
    land+=ridge+sand[j,i]*blend+.2*np.sin(.45*x+.14*d)*(1-green)
    sea=-13+.15*np.sin(x*.7+d*.25)*np.sin(d*.54)
    cape=ease(129,150,x+10*np.sin(d*.051)+14*np.sin(d*.016))
    edge=(cut[j,i]*blend+cape*(1-blend))*(1-ease(168,181,x))+ease(168,181,x)
    return land*(1-edge)+sea*edge+rock[j,i]*blend

def height(x,y):
    """Sample at the same grid vertices used to build the mesh."""
    u,v=x*2,-y*2
    a,b=np.floor(u),np.floor(v)
    z=elevation(np.array([a,a+1,a,a+1])*.5,np.array([b,b,b+1,b+1])*.5)
    return float((z[0]*(1-u+a)+z[1]*(u-a))*(1-v+b)+(z[2]*(1-u+a)+z[3]*(u-a))*(v-b))

def material(name):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    t=m.node_tree
    def add(kind,**kwargs):
        node=t.nodes.new('ShaderNode'+kind)
        for k,v in kwargs.items():setattr(node,k,v)
        return node
    def link(src,dst):
        if hasattr(src,'node'):t.links.new(src,dst)
        else:dst.default_value=src
    def mix(a,b,f,mode='MIX'):
        n=add('MixRGB',blend_type=mode)
        for i,v in enumerate((f,a,b)):link(v,n.inputs[i])
        return n.outputs[0]
    return m,t.nodes.get('Principled BSDF'),add,link,mix

def surface():
    m,bs,add,link,mix=material('Cypress coast • turf, sand and tidal shelf')
    p=add('TexCoord').outputs['Object']
    uv=add('TexCoord').outputs['UV']
    plate=add('TexImage',image=survey()[0],extension='MIRROR')
    link(uv,plate.inputs[0])
    border=add('Attribute',attribute_name='Outskirts')
    far=add('Attribute',attribute_name='Offshore')
    sea=add('Attribute',attribute_name='Breakers')
    grain=add('TexNoise')
    link(p,grain.inputs[0])
    grain.inputs['Scale'].default_value=.14
    grain.inputs['Detail'].default_value=6
    wood=mix((.006,.016,.003,1),(.104,.133,.022,1),grain.outputs[0])
    deep=mix((.002,.017,.026,1),(.013,.145,.161,1),grain.outputs[0])
    col=mix(plate.outputs[0],wood,border.outputs['Fac'])
    col=mix(col,deep,far.outputs['Fac'])
    tile=add('TexImage',image=bpy.data.images.load(str(ROOT/'images/turf.webp'),check_existing=True))
    scale=add('VectorMath',operation='SCALE')
    scale.inputs['Scale'].default_value=.23
    link(p,scale.inputs[0]);link(scale.outputs[0],tile.inputs[0])
    detail=add('RGBToBW');link(tile.outputs[0],detail.inputs[0])
    mod=add('Math',operation='MULTIPLY')
    link(detail.outputs[0],mod.inputs[0]);link(3.35,mod.inputs[1])
    # Recover surface grain and compensate the amber tint on the grass.
    grass=add('Attribute',attribute_name='Rye')
    col=mix(col,(.74,.96,1.52,1),grass.outputs['Fac'],'MULTIPLY')
    link(mix(col,mod.outputs[0],.95,'MULTIPLY'),bs.inputs['Base Color'])
    link(col,bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value=.21
    bump=add('Bump')
    bump.inputs['Strength'].default_value=.31
    bump.inputs['Distance'].default_value=.029
    link(detail.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    link(mix((.91,)*4,(.3,)*4,sea.outputs['Fac']),bs.inputs['Roughness'])
    bs.inputs['Specular IOR Level'].default_value=.19
    return m

def terrain():
    def domain(width):
        outer=np.r_[np.arange(1,65,1),np.arange(66,151,2),np.arange(155,355,5),np.arange(375,2075,25)]
        return np.r_[-outer[::-1],np.arange(0,width+.1,.5),width+outer].astype('f')
    X,D=domain(181),domain(543)
    x,d=np.meshgrid(X,D)
    z=elevation(x,d)
    shape=x.shape
    n=x.size
    points=np.stack((x,-d,z),axis=-1).astype('f')
    idx=np.arange(n,dtype='i').reshape(shape)[:-1,:-1].ravel()
    faces=(idx[:,None]+np.array([0,len(X),len(X)+1,1],dtype='i')).ravel()
    mesh=bpy.data.meshes.new('Headland')
    mesh.vertices.add(n);mesh.vertices.foreach_set('co',points.ravel())
    mesh.loops.add(faces.size);mesh.loops.foreach_set('vertex_index',faces)
    mesh.polygons.add(idx.size)
    mesh.polygons.foreach_set('loop_start',np.arange(idx.size,dtype='i')*4)
    mesh.polygons.foreach_set('use_smooth',np.ones(idx.size,dtype=bool))
    mesh.update()
    shore=np.maximum(-d,d-543)
    warp=ease(0,10,shore)
    u=x+warp*(2*np.sin(.17*x+.7*d)+4*np.cos(.25*d))
    v=d+warp*(2*np.cos(.6*x+.7*d)+2*np.sin(.85*x))
    uv=np.stack((u/181,1-v/543),axis=-1).astype('f').reshape(-1,2)
    mesh.uv_layers.new().data.foreach_set('uv',uv[faces].ravel())
    end=ease(0,10,shore)
    sand=survey()[1]
    mask=ease(45,61,x)*(1-ease(114,124,x))*(ease(-.45,-.08,sand[np.clip((d*4).astype(int),0,2171),np.clip((x*4).astype(int),0,723)]))
    for name,values in [('Rye',mask),('Outskirts',np.maximum(end,ease(13,-6,x))),('Offshore',np.maximum(ease(168,185,x),end*ease(-6,-12,z))),('Breakers',ease(-10,-13,z))]:
        mesh.attributes.new(name,'FLOAT','POINT').data.foreach_set('value',values.astype('f').ravel())
    mesh.materials.append(surface())
    o=bpy.data.objects.new('Links • 18',mesh)
    bpy.context.collection.objects.link(o)
    return o

def build():
    land=terrain()
    cypress()
    return land

def cypress():
    """Bent Monterey cypress with tiered, wind-pruned canopies."""
    rng=Random(313)
    u=rng.uniform
    # Shared variants keep the forest affordable at aerial scale.
    bark=bpy.data.materials.new('Cypress • fissured bark')
    bark.diffuse_color=(.094,.056,.031,1)
    foliage=[]
    for col in [(.023,.047,.007),(.038,.076,.013),(.068,.098,.017),(.09,.124,.022)]:
        m,bs,add,link,mix=material('Cypress • needle sprays')
        bs.inputs['Roughness'].default_value=.85
        noise=add('TexNoise')
        noise.inputs['Scale'].default_value=3.4
        noise.inputs['Detail'].default_value=4
        link(add('TexCoord').outputs['Object'],noise.inputs[0])
        ramp=add('ValToRGB')
        ramp.color_ramp.elements[0].position=.32
        ramp.color_ramp.elements[0].color=tuple(.17*c for c in col)+(1,)
        ramp.color_ramp.elements[1].position=.66
        ramp.color_ramp.elements[1].color=tuple(2*c for c in col)+(1,)
        link(noise.outputs[0],ramp.inputs[0])
        link(ramp.outputs[0],bs.inputs['Base Color'])
        bump=add('Bump')
        bump.inputs['Strength'].default_value=.75
        bump.inputs['Distance'].default_value=.16
        link(noise.outputs[0],bump.inputs['Height'])
        link(bump.outputs[0],bs.inputs['Normal'])
        foliage.append(m)
    variants=[]
    for k in range(6):
        pts=[];faces=[];colors=[]
        def ring(x,y,z,r,N=7,wobble=.09,squash=1):
            o=len(pts)
            for j in range(N):
                a=tau*j/N
                v=r*(1+u(-wobble,wobble))
                pts.append((x+v*cos(a),y+squash*v*sin(a),z+u(-.35,.35)*wobble*r))
            return o
        def bridge(a,b,mat,N=7):
            for j in range(N):
                i=(j+1)%N
                faces.append((a+j,a+i,b+i,b+j))
                colors.append(mat)
        trunk=ring(0,0,-.65,.49)
        lean=u(-1,2.4)
        for j in range(1,7):
            end=ring(lean*j/6+.28*sin(j),.19*cos(j),j*1.52,.46-.057*j)
            bridge(trunk,end,0)
            trunk=end
        for j in range(17):
            theta=j*2.4
            f=j/17
            z=6.2+4.7*f+u(-.64,.64)
            x=lean*f+.3
            y=.19*cos(6*f)
            stem=ring(x,y,z-3.7,.16)
            radius=u(3.5,6)*(1-.75*f*f)
            for i in range(1,5):
                s=i/4
                bx=x+radius*s*cos(theta)+lean*.61*s
                by=y+radius*s*sin(theta)
                bz=z-3.7+3.7*s**1.7
                nxt=ring(bx,by,bz,.16-.028*i)
                bridge(stem,nxt,0)
                stem=nxt
            for i in range(14):
                a=u(0,tau)
                r=u(.06,1.7)
                X=bx+r*cos(a);Y=by+r*sin(a)
                Z=bz+.56-.32*r+u(-.24,.24)
                size=u(.49,1.36)
                tone=rng.randrange(1,4)
                start=ring(X,Y,Z-size*.51,.02)
                for t,(h,w) in enumerate([(-.23,.8),(.08,1),(.33,.71),(.45,.04)]):
                    nxt=ring(X,Y,Z+size*h,size*w,7,.34,.84)
                    bridge(start,nxt,tone+(t>1))
                    start=nxt
        mesh=bpy.data.meshes.new('Windswept cypress')
        mesh.from_pydata(pts,[],faces)
        for mat in [bark]+foliage:mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',np.asarray(colors,dtype='i'))
        mesh.polygons.foreach_set('use_smooth',np.ones(len(colors),dtype=bool))
        variants.append(mesh)
    for row,x in enumerate((34,17,0,-20,-44,-72,55,73,92,113)):
        for j in range(-6,39):
            d=j*16+u(-7,7)
            X=x+u(-7,7)+4*sin(.038*d)-6*ease(456,501,d)
            if row>5 and -6<d<551:continue
            scale=u(.58,1.37)
            if row==0 and rng.random()<.18:continue
            ob=bpy.data.objects.new('Pacific grove',rng.choice(variants))
            ob.location=(X,-d,height(X,-d)-.12)
            ob.rotation_euler.z=u(-2.1,2.1)
            ob.scale=(scale,scale,scale*u(.83,1.12))
            bpy.context.collection.objects.link(ob)
