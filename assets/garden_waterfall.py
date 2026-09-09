"""Build a jagged waterfall escarpment with a summit pavilion and flowing stream."""

from garden_details import *


def crag(name, center, size, mat):
    """Create an irregular, leaning limestone shard.

    Parameters:
        name: Object identifier.
        center: Ground center XYZ.
        size: Half widths and total height.
        mat: Rock material.
    """
    x,y,z=center
    w,d,h=size
    angles=[i*math.tau/7+random.uniform(-.12,.12) for i in range(7)]
    radii=[random.uniform(.8,1.15) for _ in angles]
    lean=random.uniform(-.3,.3)*w
    verts=[(x+math.cos(a)*w*r*s+lean*t,y+math.sin(a)*d*r*s,z+h*(t+random.uniform(-.06,.06) if t else 0))
           for t,s in ((0,1),(.48,1.03),(.88,.7),(1,.25)) for a,r in zip(angles,radii)]
    faces=[tuple(range(6,-1,-1)),tuple(range(21,28))]
    faces.extend((j*7+i,j*7+(i+1)%7,(j+1)*7+(i+1)%7,(j+1)*7+i) for j in range(3) for i in range(7))
    surface(name,verts,faces,mat)


def water_ribbon(name, levels, mat):
    """Build a water ribbon with UV distance increasing downstream.

    Parameters:
        name: Surface identifier.
        levels: Ordered center X, Y, Z and half-width values.
        mat: Water material.
    """
    vertices=[]
    coords=[]
    distance=0
    for i,(x,y,z,width) in enumerate(levels):
        if i: distance+=(Vector((x,y,z))-Vector(levels[i-1][:3])).length
        for side in (-1,1):
            vertices.append((x+side*width,y,z))
            coords.append(((side+1)/2,distance))
    obj=surface(name,vertices,[(i*2,i*2+1,i*2+3,i*2+2) for i in range(len(levels)-1)],mat)
    uv=obj.data.uv_layers.new(name='Flow')
    for loop in obj.data.loops: uv.data[loop.index].uv=coords[loop.vertex_index]


def clear_summit_rocks():
    """Trim supporting crags below the pavilion foundation so the floor remains unobstructed."""
    for obj in bpy.context.scene.objects:
        if obj.type!='MESH' or not obj.name.startswith(('Waterfall rear escarpment','Waterfall crag','Waterfall fractured ledge')):
            continue
        points=[obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
        if max(p.x for p in points)<-11.6 or min(p.x for p in points)>-8.4 or max(p.y for p in points)<-15.1 or min(p.y for p in points)>-12.3:
            continue
        for vertex in obj.data.vertices:
            point=obj.matrix_world @ vertex.co
            point.z=min(point.z,4.18)
            vertex.co=obj.matrix_world.inverted() @ point


def summit_pavilion():
    """Place a small open pavilion with curved jade tiles above the waterfall."""
    wood=material('Waterfall pavilion vermilion',(.27,.065,.035))
    jade=material('Waterfall pavilion jade tiles',(.045,.15,.13),.4)
    trim=material('Waterfall pavilion ivory trim',(.62,.57,.4))
    stone=material('Waterfall pavilion foundation',(.38,.4,.35))
    box('Waterfall pavilion foundation',(-10,-13.7,4.32),(3.1,2.7,.25),stone)
    for x in (-11.2,-8.8):
        for y in (-14.7,-12.7):
            beam('Waterfall pavilion post',(x,y,4.45),(x,y,6.3),.09,wood)
    for y in (-14.7,-12.7):
        beam('Waterfall pavilion lintel',(-11.35,y,6.18),(-8.65,y,6.18),.12,wood)
        beam('Waterfall pavilion railing',(-11.2,y,4.95),(-8.8,y,4.95),.045,wood)
        for i in range(13):
            x=-11.2+i*.2
            beam('Waterfall pavilion baluster',(x,y,4.48),(x,y,4.95),.025,trim)
    for x in (-11.2,-8.8):
        beam('Waterfall pavilion side lintel',(x,-14.8,6.18),(x,-12.6,6.18),.1,wood)
        beam('Waterfall pavilion side railing',(x,-14.7,4.95),(x,-12.7,4.95),.045,wood)
    before=set(bpy.context.scene.objects)
    tiled_roof('Waterfall pavilion roof',(-10,-13.7,6.2),1.85,1.6,1.1)
    for obj in set(bpy.context.scene.objects)-before:
        obj.name='Waterfall pavilion '+obj.name
        obj.data.materials.clear()
        obj.data.materials.append(jade)


def waterfall():
    """Build a deep rocky boundary, summit pavilion and seamless cascade-to-stream surface."""
    palette=[material('Waterfall limestone '+str(i),(.21+i*.045,.245+i*.045,.225+i*.04)) for i in range(5)]
    moss=material('Waterfall moss',(.075,.17,.065))
    falling=material('Waterfall flowing water',(.24,.58,.64),.18)
    flowing=material('Stream flowing water',(.025,.17,.18),.13,.4)
    random.seed(82)
    for i in range(40):
        x=-16+i*32/39
        h=2+random.uniform(-.35,.7)
        crag('Continuous boundary rock formation',(x,-12.6,0),(random.uniform(.65,1),.85,h),random.choice(palette))
    for row in range(3):
        for i in range(9):
            x=-13.6+i*.9
            y=-12.8-row*1.25+random.uniform(-.3,.2)
            h=3.2+random.uniform(-.4,1.1)+(.5 if row else 0)
            crag('Waterfall rear escarpment',(x,y,0),(.85,1.05,h),random.choice(palette))
    for side in (-1,1):
        for i in range(8):
            x=-10+side*(.97+(i%3)*.59)
            y=-11.85+(i//3)*.55
            h=4.1-(i//3)*1.05+random.uniform(-.4,.3)
            crag('Waterfall crag',(x,y,0),(.48,.65,h),random.choice(palette))
            crag('Moss on boundary rocks',(x,y+.51,h*.65),(.23,.12,.12),moss)
    for side in (-1,1):
        for i in range(9):
            x=-10+side*random.uniform(1.25,2.7)
            y=random.uniform(-12.3,-10.95)
            crag('Waterfall fractured ledge',(x,y,i*.35),(.65,random.uniform(.35,.65),random.uniform(.28,.6)),random.choice(palette))
    levels=[(-10,-12.1,4.17,.53),(-10,-11.65,4.12,.54),(-10,-11.43,3.9,.55),(-10,-11.3,3.3,.56),(-10,-11.15,2.5,.57),(-10,-11,1.55,.6),(-10,-10.85,.8,.65),(-10,-10.65,.27,.65),(-10,-10.5,.21,.65)]
    water_ribbon('Waterfall cascading sheet',levels,falling)
    levels=[]
    for i in range(61):
        t=i/60
        y=-10.5+5.8*t
        x=-10-.5*math.sin(t*math.pi*2)+.1*t
        mouth=max(0,min(1,(t-.72)/.28))
        mouth=mouth*mouth*(3-2*mouth)
        width=.65+.06*math.sin(t*math.pi)+.25*mouth
        pond_height=-.02+.17*math.sqrt(max(0,1-((x+9.9)/4.1)**2-((y-1)/7)**2))
        height=(.21-.06*t)*(1-mouth)+(pond_height+.006)*mouth
        levels.append((x,y,height,width))
        if i%4==0 and i<45:
            for side in (-1,1):
                crag('Stream bank pebble',(x+side*(width+.15),y,0),(.22,.25,random.uniform(.21,.36)),random.choice(palette))
    water_ribbon('Curving stream into pond',levels,flowing)
    clear_summit_rocks()
    summit_pavilion()
