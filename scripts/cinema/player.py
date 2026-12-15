"""Left-handed golfer, in metres. The origin is the lie, aim down -Y.
Pose evaluates absolute joint locations so that seeking has no animation state.
"""
import bpy
from math import sin, cos, pi, sqrt, radians
from mathutils import Vector as V, Quaternion as Q

X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))

def _obj(parent, name, data=None):
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    o.rotation_mode = 'QUATERNION'
    return o

def _material(name, rgb, metal=0, rough=.61):
    m = bpy.data.materials.new('Player ' + name)
    m.use_nodes = True
    shader = m.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*rgb, 1)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = rough
    return m

def _rings(parent, mat, profile, pos=(0,0,0), n=18, power=1):
    """Tailored elliptic cross sections (z, fore/aft radius, width radius, offset)."""
    def shape(v):
        return abs(v)**power * (-1 if v<0 else 1)
    vertices = [(x+rx*shape(cos(i*2*pi/n)),ry*shape(sin(i*2*pi/n)),z)
                for z,rx,ry,x in profile for i in range(n)]
    faces = [(j+i, j+(i+1)%n, j+(i+1)%n+n, j+i+n)
             for j in range(0,len(vertices)-n,n) for i in range(n)]
    faces.extend([tuple(reversed(range(n))),tuple(range(len(vertices)-n,len(vertices)))])
    data = bpy.data.meshes.new('Player profile')
    data.from_pydata(vertices,[],faces)
    data.materials.append(mat)
    for p in data.polygons[:-2]: p.use_smooth=True
    o = _obj(parent,mat.name,data)
    o.location = pos
    return o

def _round(parent,m,pos,x,y,z):
    return _rings(parent,m,[(z*sin(i*pi/8),x*cos(i*pi/8),y*cos(i*pi/8),0) for i in range(-4,5)],pos,14)

def _band(parent,m,pos,rx,ry,h,power=1):
    return _rings(parent,m,[(0,rx,ry,0),(h,rx,ry,0)],pos,16,power)

def _tube(parent,m,profile):
    return _rings(parent,m,[(z,r,r,0) for z,r in profile],n=14)

def _span(obj,a,b):
    d = b-a
    obj.location = a
    obj.rotation_quaternion = Z.rotation_difference(d.normalized())
    obj.scale.z = d.length

def build():
    root = _obj(None,'Player at lie')
    parts = {}
    def joint(key):
        parts[key] = _obj(root,key)
        return parts[key]
    cream = _material('Pearl',(.88,.84,.74))
    white = _material('Glove',(.97,.96,.91))
    khaki = _material('Sand twill',(.42,.342,.22))
    navy = _material('Ink',(.012,.024,.026))
    polo = _material('Pine cotton',(.014,.114,.076))
    leather = _material('Saddle',(.082,.035,.018))
    skin = _material('Skin',(.47,.21,.113))
    steel = _material('Satin steel',(.57,.59,.6),.86,.24)
    hair = _material('Hair',(.038,.018,.012))
    sole = _material('Sole',(.24,.19,.118))
    pelvis = joint('hips')
    _rings(pelvis,khaki,[(-.11,.04,.099,0),(-.08,.103,.155,-.01),(-.01,.132,.179,-.012),(.055,.13,.164,0),(.085,.119,.162,0)])
    _band(pelvis,leather,(0,0,.063),.129,.168,.037)
    _band(pelvis,steel,(.13,0,.068),.008,.027,.028,.27)
    chest = joint('torso')
    _rings(chest,polo,[(-.018,.122,.16,0),(.036,.142,.179,0),(.066,.14,.168,0),(.135,.132,.167,0),
        (.215,.14,.188,.006),(.31,.143,.205,.005),(.389,.123,.221,-.009),(.431,.11,.212,-.01),
        (.461,.086,.159,-.01),(.474,.075,.082,0)], power=.86)
    _band(chest,skin,(0,0,.441),.064,.066,.145)
    _rings(chest,polo,[(.451,.114,.128,0),(.48,.093,.103,0),(.506,.075,.08,0)])
    _band(chest,cream,(0,0,.502),.077,.081,.005)
    _round(chest,cream,(.124,-.096,.337),.009,.012,.011)
    head = joint('head')
    _rings(head,skin,[(-.113,.047,.045,.043),(-.08,.084,.07,.018),(-.024,.104,.087,0),(.051,.103,.09,0),(.103,.079,.067,0)])
    _round(head,hair,(-.037,0,.015),.08,.092,.104)
    _round(head,skin,(.097,0,-.025),.026,.018,.027)
    for side in (-1,1):
        _round(head,skin,(-.009,.084*side,-.018),.022,.013,.033)
        _round(head,navy,(.095,side*.04,.001),.014,.04,.023)
    _rings(head,cream,[(.032,.12,.098,0),(.049,.12,.099,0),(.09,.111,.095,0),(.126,.076,.068,-.008),(.143,.025,.026,-.01)],power=.88)
    _round(head,cream,(.111,0,.035),.089,.093,.012)
    _round(head,polo,(-.008,0,.144),.009,.009,.005)
    _round(head,polo,(.114,0,.076),.003,.018,.017)
    for side in (-1,1):
        foot = joint('shoe'+str(side))
        _rings(foot,sole,[(.002,.144,.05,.049),(.013,.148,.055,.049),(.021,.146,.055,.049)],power=.73)
        _rings(foot,cream,[(.017,.15,.056,.05),(.037,.149,.056,.05),(.059,.138,.055,.046),(.087,.081,.049,.001),(.101,.068,.048,-.011)],power=.78)
        _band(foot,navy,(-.008,0,.088),.056,.047,.036)
        _round(foot,leather,(.056,0,.073),.032,.054,.024)
        for i in range(4):
            _round(foot,white,(.038+.012*i,0,.099-.004*i),.003,.031,.002)
        thigh=joint('thigh'+str(side))
        _tube(thigh,khaki,[(-.08,.067),(.02,.074),(.27,.078),(.72,.095),(.98,.093),(1.1,.078)])
        shin=joint('shin'+str(side))
        _tube(shin,khaki,[(-.035,.063),(.022,.062),(.085,.068),(.165,.06),(.5,.064),(.91,.069),(.95,.074),(1.055,.069)])
        arm=joint('arm'+str(side))
        _tube(arm,skin,[(-.08,.027),(.025,.044),(.5,.052),(.95,.055)])
        _tube(arm,polo,[(.375,.066),(.46,.067),(.8,.076),(.99,.078),(1.12,.063),(1.2,.03)])
        _tube(arm,cream,[(.402,.067),(.421,.067)])
        fore=joint('fore'+str(side))
        _tube(fore,skin,[(-.06,.026),(.12,.029),(.55,.039),(.8,.046),(1.04,.04),(1.10,.026)])
        if side<0: _tube(fore,white,[(-.04,.035),(.135,.036)])
    shaft = joint('shaft')
    _tube(shaft,steel,[(-.16,.006),(.16,.006),(.921,.0048),(1,.0046)])
    _tube(shaft,navy,[(-.168,.014),(-.156,.014),(.127,.011)])
    _tube(shaft,white,[(-.16,.0143),(-.155,.0143)])
    _tube(shaft,navy,[(.927,.005),(.962,.008),(1,.009)])
    for side,m in ((1,skin),(-1,white)):
        _round(shaft,m,(0,.009*side,.051*side),.037,.034,.061)
        _round(shaft,m,(.022,-.009*side,.051*side+.018),.017,.017,.039)
    for kind in ['iron','wedge','putter']:
        blade=joint(kind)
        if kind=='putter':
            _band(blade,navy,(0,.022,.002),.057,.024,.025,.4)
            _band(blade,steel,(0,.006,.003),.058,.006,.025,.28)
            _band(blade,white,(0,.025,.027),.001,.014,.001,.4)
        else:
            loft=.032 if kind=='iron' else .05
            _rings(blade,steel,[(.002,.046,.01,.003),(.01,.05,.011,.003),(.042,.047,.005,.007),(.053,.035,.004,.016)],power=.56)
            for v in blade.children[0].data.vertices: v.co.y += v.co.z*loft/.053
    # Keep references per rig, allowing multiple players to share a scene.
    for key,value in parts.items(): root[key]=value
    pose(root,0,'iron')
    return root

def pose(root,phase,kind):
    def part(name,side=''): return root[name+str(side)]
    def smooth(v):
        u=min(1,max(v,0))
        return u*u*(3-2*u)
    putting=kind=='putter'
    # Accelerate through the ball. The backswing and follow-through ease to
    # rest, but the derivatives either side of contact remain nonzero.
    if phase < .44:
        a=smooth((phase-.085)/.355)
    elif phase < .65:
        a=1-((phase-.44)/.21)**2
    else:
        a=-1+(1-min(1,(phase-.65)/.35))**3
    extent={'putter':.134,'iron':1,'wedge':.89}[kind]
    turn=a*extent
    tilt=.55 if putting else .494-.34*max(0,-turn)
    # Start unwinding the lower body while the club is still changing direction.
    transfer=0 if putting else smooth((phase-.39)/.24)*(1-smooth((phase-.65)/.35))
    yaw=turn*1.34-.24*transfer if not putting else 0
    spine=Q(Z,yaw) @ Q(Y,tilt) if turn<0 else Q(Y,tilt) @ Q(Z,yaw)
    hip=V((-.954 if not putting else -.818,.072*turn-.045*transfer,.927-.028*transfer))
    pelvis=part('hips')
    pelvis.location=hip
    pelvis.rotation_quaternion=Q(Z,turn*.79-.51*transfer)
    chest=part('torso')
    chest.location=hip+Z*.08
    chest.rotation_quaternion=spine
    shoulder=chest.location+spine@(Z*.402)
    head=part('head')
    head.location=chest.location+spine@(Z*.548)+V((.032,0,.052))
    head.rotation_quaternion=Q(Z,-1.32*smooth(-turn))@Q(Y,.96-.53*smooth(-turn))
    bend=turn*(1.56 if turn>0 else 1.81)
    arm0=V((.236 if putting else .354,0,-.535))
    hands=shoulder+arm0*cos(bend)+Y*(arm0.length*sin(bend))
    if not putting:
        # Fold the trail elbow at the top and wrap the hands above the
        # opposite shoulder at the finish. The lead arm stays extended.
        hands += (Z*.225-Y*(.097 if turn>0 else -.119)) * turn**2
    hands.y += .045*transfer
    # Fixed shaft length. Rotate the cutting edge about the hands.
    loft={'iron':.032,'wedge':.05,'putter':0}[kind]
    rest=V((-.04,.0213+loft*.49,.032))-V((hip.x+.402*sin(.55 if putting else .494)+arm0.x,0,1.007+.402*cos(.55 if putting else .494)+arm0.z))
    # Retain the wrist hinge into delivery and let the shaft release through impact.
    lag=0 if putting else .5*sin(pi*smooth((phase-.44)/.21))
    swing=Q(rest.cross(Y).normalized(),turn*(1.56 if putting else 4.25)+lag)
    tip=hands+swing@rest
    shaft=part('shaft')
    _span(shaft,hands,tip)
    blade=part(kind)
    for club in ('iron','wedge','putter'):
        for o in part(club).children: o.hide_render=club!=kind
    blade.location=tip+swing@V((.04,-loft*.49,-.032))
    blade.rotation_quaternion=swing
    for side in (-1,1):
        ankle=V((hip.x+.067,side*(.161 if putting else .222),.093))
        foot=part('shoe',side)
        foot.location=V((ankle.x,ankle.y,0))
        foot.rotation_quaternion=Q(Z,side*.24)
        if side==1 and not putting:
            # Pivot on the toe of the trail shoe as weight goes forward.
            lift=Q(Y,.65*smooth(-turn))
            toe=foot.rotation_quaternion @ (X*.18)
            foot.location += toe-lift@toe
            foot.rotation_quaternion=lift@foot.rotation_quaternion
            ankle=foot.location+lift@(Z*.093)
        thigh=hip+pelvis.rotation_quaternion@(Y*.081*side)
        knee=(ankle+thigh)*.5+V((.077,turn*.032,0))
        _span(part('shin',side),ankle,knee)
        _span(part('thigh',side),knee,thigh)
        joint=shoulder+spine@(Y*.188*side)
        wrist=hands+(tip-hands)*(.051*side)
        axis=(wrist-joint).normalized()
        fold=Y*(.65*side)-Z*.6-X*.63
        reach=(wrist-joint).length
        depth=sqrt(max(.0007,.345**2-(reach*.5)**2))
        elbow=(joint+wrist)*.5+(fold-axis*fold.dot(axis)).normalized()*depth
        _span(part('arm',side),elbow,joint)
        _span(part('fore',side),wrist,elbow)
