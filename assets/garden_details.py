"""Build botanical foliage, glazed pavilion roofs and an open stone moon gate."""

from garden_geometry import *

plaster = material('Ivory lime plaster', (.78, .77, .66))
glaze = material('Golden ochre glazed tiles', (.72, .36, .065), .28, .12)
celadon = material('Painted celadon brackets', (.085, .32, .24), .48)
cream_trim = material('Ivory painted ornament', (.78, .72, .48))
bark = material('Weathered tree bark', (.105, .073, .045))
foliage = [material(f'Leaf green {i}', (.035+i*.018, .13+i*.031, .035+i*.01)) for i in range(4)]
maple = [material(f'Maple crimson {i}', (.26+i*.065, .015+i*.011, .035+i*.013)) for i in range(4)]


def surface(name, vertices, faces, mat):
    """Create one batched surface mesh.

    Parameters:
        name: Object name.
        vertices: Local vertex positions.
        faces: Polygon vertex indices.
        mat: Surface material.
    Returns:
        Linked mesh object.
    """
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return mesh_finish(obj, name, mat)


def tree(x, y, height=6, crimson=False, willow=False):
    """Grow a bent branching tree with individually modeled leaves.

    Parameters:
        x: Ground X coordinate.
        y: Ground Y coordinate.
        height: Tree height.
        crimson: Whether to grow a spreading red maple.
        willow: Whether to add pendant leafy sprays.
    """
    palette = maple if crimson else foliage
    batches = [([], []) for _ in palette]
    origin = Vector((x, y, 0))
    trunk = [origin, origin+Vector((.12, -.06, height*.24)), origin+Vector((-.15, .18, height*.48)), origin+Vector((.24, .05, height*.7))]
    for i in range(3):
        beam('Tapered leaning trunk', trunk[i], trunk[i+1], height*(.047-i*.009), bark)
    for branch in range(12):
        angle = branch*2.399
        reach = height*(.48 if crimson else .34)*random.uniform(.75,1.15)
        start = trunk[1].lerp(trunk[3], branch/16)
        tip = origin+Vector((math.cos(angle)*reach, math.sin(angle)*reach, height*(.48+branch*.035)))
        elbow = start.lerp(tip,.54)+Vector((0,0,.2))
        beam('Natural primary branch', start, elbow, height*.021, bark)
        beam('Tapered secondary branch', elbow, tip, height*.012, bark)
        for twig in range(7):
            a = angle+random.uniform(-1.2,1.2)
            end = tip+Vector((math.cos(a)*random.uniform(.25,.9), math.sin(a)*random.uniform(.25,.9), random.uniform(-.18,.55)))
            beam('Fine twig', tip, end, .023, bark)
            for spray in range(3 if willow else 1):
                center = end+Vector((random.uniform(-.35,.35),random.uniform(-.35,.35),-.55*spray))
                if willow:
                    beam('Pendant willow stem',end,center-Vector((0,0,.4)),.009,bark)
                for _ in range(38):
                    point = center+Vector((random.gauss(0,.38),random.gauss(0,.32),random.gauss(0,.16)))
                    length = random.uniform(.09,.17) if not willow else random.uniform(.12,.23)
                    a = random.random()*math.tau
                    u = Vector((math.cos(a),math.sin(a),random.uniform(-.5,.5)))*length
                    v = Vector((-math.sin(a),math.cos(a),random.uniform(-.25,.25)))*length*(.7 if crimson else .36)
                    verts, faces = random.choice(batches)
                    base = len(verts)
                    if crimson:
                        shape = [point-u,point-u*.35+v*.45,point+v,point+u*.15+v*.45,point+u*.85+v*.65,point+u*.55+v*.16,point+u*1.25,point+u*.55-v*.16,point+u*.85-v*.65,point+u*.15-v*.45,point-v,point-u*.35-v*.45]
                        verts.extend([point+Vector((0,0,.025)),*shape])
                        faces.extend((base,base+1+i,base+1+(i+1)%12) for i in range(12))
                    else:
                        verts.extend([point-u,point+v,point+u,point-v,point+Vector((0,0,.025))])
                        faces.extend((base+4,base+i,base+(i+1)%4) for i in range(4))
    for i,(verts,faces) in enumerate(batches):
        surface('Crimson maple leaves' if crimson else 'Individual green leaves',verts,faces,palette[i])


def tiled_roof(name, center, width, depth, height):
    """Build a glazed hipped roof with curved tile courses and raised corners.

    Parameters:
        name: Roof name.
        center: XYZ base center.
        width: Half width.
        depth: Half depth.
        height: Ridge elevation above base.
    """
    x,y,z = center
    rings = [(1,.34),(.9,.06),(.72,.22),(.48,.67),(.24,height)]
    verts = [(x+sx*width*r,y+sy*depth*r,z+h) for r,h in rings for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    surface(name,verts,[(j*4+i,j*4+(i+1)%4,(j+1)*4+(i+1)%4,(j+1)*4+i) for j in range(4) for i in range(4)]+[(16,17,18,19)],glaze)
    for side in range(4):
        count = round((width if side%2==0 else depth)*13)
        for k in range(count+1):
            f = k/count
            for j in range(4):
                a = Vector(verts[j*4+side]).lerp(Vector(verts[j*4+(side+1)%4]),f)+Vector((0,0,.025))
                b = Vector(verts[(j+1)*4+side]).lerp(Vector(verts[(j+1)*4+(side+1)%4]),f)+Vector((0,0,.025))
                beam('Glazed barrel tile course',a,b,.049,glaze)
            p = Vector(verts[side]).lerp(Vector(verts[(side+1)%4]),f)
            sphere('Round glazed tile end',p,(.064,.064,.064),glaze,8)
        for j in range(4):
            beam('Raised hip ridge',verts[j*4+side],verts[(j+1)*4+side],.085,glaze)
        corner = Vector(verts[side])
        outward = Vector((corner.x-x,corner.y-y,0)).normalized()
        beam('Upturned eave finial',corner,corner+outward*.28+Vector((0,0,.48)),.075,glaze)
    beam('Golden ridge crest',(x-width*.24,y,z+height+.08),(x+width*.24,y,z+height+.08),.105,glaze)


def pavilion_details():
    """Decorate the existing pavilion with painted brackets, lattice and stone rails."""
    for y in (7,11):
        box('Painted deep fascia',(1,y,4.35),(6.65,.32,.42),celadon)
        for z in (4.19,4.51):
            box('Ivory fascia border',(1,y-.18,z),(6.65,.035,.035),cream_trim)
        for x in (-2,1,4):
            for step in range(3):
                box('Dougong cross bracket',(x,y,3.85+step*.14),(.42+step*.24,.44+step*.16,.095),celadon)
                box('Dougong ivory edge',(x,y-.25-step*.08,3.9+step*.14),(.45+step*.24,.04,.04),cream_trim)
        for x in [i*.36-1.88 for i in range(17)]:
            piece=box('Painted diamond frieze',(x,y-.19,4.35),(.12,.035,.12),cream_trim)
            piece.rotation_euler.y=math.pi/4
    for x in (-1.35,-.55,2.55,3.35):
        box('Wooden screen panel',(x,10.92,2.03),(.73,.1,2.65),wood[0])
        box('Celadon window field',(x,10.84,2.5),(.59,.04,1.42),celadon)
        for dx in (-.22,0,.22):
            box('Window lattice upright',(x+dx,10.8,2.5),(.035,.04,1.42),cream_trim)
        for z in (1.83,2.06,2.29,2.52,2.75,2.98,3.2):
            box('Window lattice crosspiece',(x,10.8,z),(.6,.04,.032),cream_trim)
    for x in (-2.3,4.3):
        for y in (6.6,7.5,8.4,9.3,10.2,11.2):
            box('Carved balustrade post',(x,y,1.02),(.18,.18,.95),lightstone,.025)
            sphere('Stone post crown',(x,y,1.55),(.14,.14,.1),lightstone)
        for z in (.72,1.35):
            box('Stone balustrade rail',(x,8.9,z),(.16,4.6,.12),lightstone,.015)


def moon_gate():
    """Create a real circular opening in the rear plaster wall with stone voussoirs."""
    cx,cy,cz,r = 8,17,1.25,1.63
    for a,b in ((-16,cx-r),(cx+r,16)):
        box('Plaster garden wall',((a+b)/2,cy,1.65),(b-a,.36,3.6),plaster)
    verts=[]
    faces=[]
    for i in range(48):
        a=math.pi*i/48
        b=math.pi*(i+1)/48
        xa,za=cx+r*math.cos(a),cz+r*math.sin(a)
        xb,zb=cx+r*math.cos(b),cz+r*math.sin(b)
        for ha,hb,cap in ((za,zb,3.45),(max(-.15,2*cz-za),max(-.15,2*cz-zb),-.15)):
            base=len(verts)
            verts.extend([(xa,cy-.18,ha),(xb,cy-.18,hb),(xb,cy-.18,cap),(xa,cy-.18,cap),(xa,cy+.18,ha),(xb,cy+.18,hb),(xb,cy+.18,cap),(xa,cy+.18,cap)])
            strips=((3,2,1,0),(4,5,6,7),(1,5,4,0),(3,7,6,2))
            faces.extend(tuple(base+j for j in (face if cap>cz else tuple(reversed(face)))) for face in strips)
    surface('Wall above circular opening',verts,faces,plaster)
    for i in range(36):
        a=math.tau*i/36+.009
        b=math.tau*(i+1)/36-.009
        points=[(cx+rad*math.cos(t),cy+depth,cz+rad*math.sin(t)) for depth in (-.25,.25) for rad,t in ((r,a),(r,b),(r+.2,b),(r+.2,a))]
        surface('Segmented stone moon gate',points,[tuple(reversed(face)) for face in ((0,1,2,3),(7,6,5,4),(0,4,5,1),(3,2,6,7),(1,5,6,2),(0,3,7,4))],lightstone)
    for i in range(128):
        x=-16+i*.25
        beam('Wall golden coping tile',(x,cy-.37,3.44),(x,cy+.37,3.44),.12,glaze)
