"""Centimetre-scale impact props. Local -X is downrange and +Y is the heel."""
from math import cos, sin, radians, pi, sqrt
import bpy
from mathutils import Vector


def build(kind):
    loft = radians({'iron': 26, 'wedge': 42, 'putter': 3}[kind])
    wedge = kind == 'wedge'
    putt = kind == 'putter'
    radius = 2.1335

    def face(z):
        # Plane with normal (-cos(loft), 0, sin(loft)), tangent to the ball.
        return (radius + (z-radius)*sin(loft))/cos(loft)

    def attach(name, data):
        ob = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    root = attach(kind.capitalize() + ' • contact', None)

    def finish(name, color, rough, metal=1, grain=0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        tree = m.node_tree
        bs = tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value = (*color, 1)
        bs.inputs['Roughness'].default_value = rough
        bs.inputs['Metallic'].default_value = metal
        if grain:
            # Object coordinates keep the brushing pitch constant on all parts.
            coords = tree.nodes.new('ShaderNodeTexCoord')
            stretch = tree.nodes.new('ShaderNodeVectorMath')
            stretch.operation = 'MULTIPLY'
            stretch.inputs[1].default_value = (1, .09, 1)
            tree.links.new(coords.outputs['Object'], stretch.inputs[0])
            texture = tree.nodes.new('ShaderNodeTexNoise')
            texture.inputs['Scale'].default_value = 85
            texture.inputs['Detail'].default_value = 2
            tree.links.new(stretch.outputs[0], texture.inputs['Vector'])
            bump = tree.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value = grain
            bump.inputs['Strength'].default_value = .22
            tree.links.new(texture.outputs[0], bump.inputs['Height'])
            tree.links.new(bump.outputs['Normal'], bs.inputs['Normal'])
        return m

    chrome = finish('Mirror steel', (.74,.76,.78), .145)
    steel = finish('Forged satin', (.63,.66,.69), .305, .95, .0022)
    smoke = finish('Black nickel', (.09,.105,.125), .25, .88, .002)
    black = finish('Ferrule enamel', (.006,.01,.014), .175, .24)
    deep = finish('Score recess', (.045,.054,.06), .44, .78)
    gold = finish('Bronze', (.74,.375,.13), .24, .9)
    white = finish('Ivory infill', (.92,.91,.82), .35, .12)
    blast = finish('Laser etched steel', (.38,.41,.43), .47, .80, .0035)
    body = smoke if wedge or putt else steel

    def mesh(name, vertices, faces, material, bevel=0, smooth=True):
        data = bpy.data.meshes.new(name)
        data.from_pydata(vertices, [], faces)
        data.materials.append(material)
        data.polygons.foreach_set('use_smooth', [smooth]*len(faces))
        ob = attach(name, data)
        ob.parent = root
        if bevel:
            mod = ob.modifiers.new('Edge roll', 'BEVEL')
            mod.width = bevel
            mod.segments = 4
            mod.limit_method = 'ANGLE'
            mod.angle_limit = radians(24)
            mod.harden_normals = True
            ob.modifiers.new('Machined normals', 'WEIGHTED_NORMAL')
        return ob

    def lathe(name, origin, axis, profile, material, sides=64):
        p = Vector(origin)
        n = Vector(axis).normalized()
        a = n.orthogonal().normalized()
        b = n.cross(a)
        verts = [p + z*n + r*(a*cos(t*2*pi/sides)+b*sin(t*2*pi/sides))
                 for z,r in profile for t in range(sides)]
        faces = []
        for k in range(len(profile)-1):
            for j in range(sides):
                u = k*sides+j
                v = k*sides+(j+1)%sides
                faces.append((u,v,v+sides,u+sides))
        faces += [tuple(reversed(range(sides))), tuple(range(len(verts)-sides,len(verts)))]
        return mesh(name, verts, faces, material)

    def box(name, xr, yr, zr, material, bevel=.04):
        verts = [(x,y,z) for z in zr for x,y in
                 [(xr[0],yr[0]),(xr[1],yr[0]),(xr[1],yr[1]),(xr[0],yr[1])]]
        faces = [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
        return mesh(name,verts,faces,material,bevel)

    if putt:
        # A crowned blade, stepped bumpers and a contrasting brass insert.
        toe = 5.65
        blade = box('303 blade', (face(.27),3.36),(-toe,toe),(.13,2.97),smoke,.19)
        # Tilt all four front corners to match the milled insert.
        for vert in blade.data.vertices:
            if vert.co.x < 2.6:
                vert.co.x = face(vert.co.z) + .042
        box('Lower flange',(2.95,5.38),(-5.45,5.45),(.15,1.09),smoke,.23)
        box('Sight line',(3.4,5.12),(-.04,.04),(1.084,1.101),white,.007)
        for side in (-1,1):
            yr = sorted([side*2.83,side*5.55])
            box('Heel and toe bumper',(3.12,5.42),yr,(.22,1.99),smoke,.22)
            p = (4.28,side*4.23,1.986)
            lathe('Weight port',p,(0,0,1),[(0,.85),(.032,.82)],black)
            lathe('Tungsten cap',p,(0,0,1),[(.03,.755),(.055,.73),(.055,.59),(.04,.56)],chrome)
            lathe('Bronze washer',p,(0,0,1),[(.04,.55),(.057,.53)],gold)
            lathe('Hex socket',p,(0,0,1),[(.057,.23),(.059,.22)],deep,6)
        for y in (-1.6,0,1.6):
            lathe('Rear cavity dot',(3.358,y,2.05),(1,0,0),[(0,.445),(.032,.413),(.032,.34),(.016,.32)],chrome)
            lathe('Enamel',(3.373,y,2.05),(1,0,0),[(0,.32),(.012,.296)],gold)
        for w,lo,hi,depth,finish_mat in [(4.98,.32,2.72,.022,chrome),(4.86,.408,2.63,0,steel)]:
            insert = box('Milled insert',(0,.135),(-w,w),(lo,hi),finish_mat,.04)
            for v in insert.data.vertices:
                v.co.x += face(v.co.z)+depth
        # Shallow arched mill passes across the face with narrow polished lips.
        verts=[]; faces=[]
        for i in range(65):
            for j in range(24):
                z = .49+j*.089
                mid = (i-32)*.143+.097*(1-((z-1.52)/1.06)**2)
                k=len(verts)
                verts.extend([(face(z)-.002,mid+offset,z) for offset in (-.01,.01)])
                if j:faces.append((k-2,k,k+1,k-1))
        mesh('Fly cut passes',verts,faces,blast)
        box('Plumber neck',(2.48,3.17),(3.11,3.88),(2.7,5.19),smoke,.11)
        box('Offset',(1.65,3.14),(3.17,3.92),(4.53,5.2),smoke,.1)
        origin=(1.94,3.55,4.55)
        axis=Vector((-.015,.36,1)).normalized()
        sleeve=2.2
    else:
        # Cross sections at the toe, scoring field and heel. Each profile
        # follows the sole camber and the variable-height trailing muscle.
        stations = [
            (-4.95,2.82,3.28),(-4.91,2.32,3.89),(-4.76,1.62,4.48),
            (-4.47,.98,4.92),(-4.09,.58,5.12),(-3.6,.31,5.15),
            (-3.25,.21,5.12),(-3.18,.198,5.105),(-3.12,.19,5.09),
            (-2.4,.14,4.96),(-1.6,.10,4.81),(-.8,.08,4.64),(0,.07,4.46),
            (.8,.08,4.27),(1.6,.10,4.08),(2.43,.14,3.87),(2.49,.15,3.86),
            (2.55,.16,3.84),(3,.25,3.72),(3.5,.48,3.57),(3.98,.89,3.41),
            (4.28,1.54,3.18),(4.35,2.09,2.9)]
        vs=[]; fs=[]; finishes=[]
        for i,(y,low,high) in enumerate(stations):
            if wedge:
                high+=.2*max(0,1-(y/4.95)**2)
            front=low+.163
            lip=high-.097
            height=lip-front
            size=min(1,height/2.25)
            depth=(1.94 if wedge else 2.12)*min(1, .34+max(0, y+4.86)*.45)
            width=.56 if wedge else .68
            field=-3.18<=y<=2.49
            cut=-3.12<=y<=2.43
            flat=blast if field else body
            ring=[(face(front),front,flat)]
            for line in range(15):
                # Collapse grooves beyond their radiused ends into a plain toe.
                z=.50+line*.218
                for rise,offset,mat in [(-.039,0,flat),(-.026,.003,chrome),(-.014,.029,deep),
                                        (.014,.029,deep),(.026,.003,deep),(.039,0,chrome)]:
                    level=z+rise
                    if y < -3.25 or y > 2.55:
                        level=front+height*(level-.37)/3.35
                    ring.append((face(level)+(offset if cut else 0),level,mat if field else body))
            ring.append((face(lip),lip,flat))
            # Continuous forged radius on the leading edge and topline.
            ring.extend([(face(high)+.055*size,high-.018,chrome),
                         (face(high)+.17*size,high,chrome),
                         (face(high)+width*size*.83,high-.03,body),
                         (face(high)+width*size,high-.128,body)])
            for fraction,thickness,mat in [(.71,width,body),(.51,width+.045,body),
                (.48,width+.105,chrome),(.382,depth*.84,body),
                (.35,depth*.91,body),(.31,depth*.94,body),(.08,depth,body)]:
                level=front+fraction*height
                ring.append((face(level)+thickness*size,level,mat))
            ring.extend([(face(front)+depth*.96*size,low+.09,body),
                         (face(front)+depth*.72*size,low+.03,chrome),
                         (face(front)+depth*.24*size,low,chrome),
                         (face(front)+depth*.06*size,low+.025,chrome),
                         (face(front)+.024*size,low+.084,chrome)])
            n=len(ring)
            vs.extend((x,y,z) for x,z,_ in ring)
            if i:
                for j in range(n):
                    a=(i-1)*n+j
                    b=(i-1)*n+(j+1)%n
                    fs.append((a,b,b+n,a+n))
                    finishes.append(ring[(j+1)%n][2] if i!=17 else body)
        fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
        head=mesh('Forged scoring blade',vs,fs,body)
        palette=[body,chrome,deep,blast]
        for m in palette[1:]:head.data.materials.append(m)
        for poly,finish_mat in zip(head.data.polygons,finishes):
            poly.material_index=palette.index(finish_mat)
        sub=head.modifiers.new('Forged edge radius','SUBSURF')
        sub.render_levels=1
        origin=(face(1.76)+.68,3.33,1.28)
        axis=Vector((-.105,.54,1)).normalized()
        sleeve=5.7
    lathe('Tapered socket',origin,axis,[(0,.50),(.35,.72),(.81,.8),
          (sleeve-.4,.683),(sleeve-.05,.665),(sleeve,.63)],body)
    lathe('Shaft collar',origin,axis,[(sleeve-.075,.67),(sleeve,.666),(sleeve+.03,.635)],chrome)
    lathe('Ferrule',origin,axis,[(sleeve,.64),(sleeve+.32,.625),
          (sleeve+1.47,.488),(sleeve+1.53,.457)],black)
    for offset,r in [(.16,.639),(.28,.636)]:
        lathe('Ferrule rings',origin,axis,[(sleeve+offset,r),(sleeve+offset+.052,r)],gold)
    shaft=[(sleeve+1.46,.464)]
    for i in range(10):
        dist=sleeve+10+5*i
        shaft.extend([(dist,.464+.023*i),(dist+.16,.487+.023*i)])
    shaft.append((92,.75))
    lathe('Stepped chrome shaft',origin,axis,shaft,chrome)
    lathe('Grip',origin,axis,[(69,.77),(69.4,.94),(92,1.34),(92.4,1.33)],black)
    return root
