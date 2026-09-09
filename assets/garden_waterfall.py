"""Close the garden's open boundary with a rocky waterfall and pond-fed stream."""

from garden_details import *


def waterfall():
    """Build a continuous rock boundary, cascading water and a curved stream into the pond."""
    rock=material('Waterfall weathered limestone',(.27,.3,.26))
    moss=material('Waterfall moss',(.075,.17,.065))
    falling=material('Waterfall flowing water',(.24,.58,.64),.18)
    flowing=material('Stream flowing water',(.08,.32,.34),.2)
    random.seed(82)
    for i in range(39):
        x=-16+i*32/38
        height=2.2+random.uniform(-.35,.5)+1.7*math.exp(-((x+10)/2.1)**2)
        for tier in range(2):
            obj=sphere('Continuous boundary rock formation',(x,-12.2+tier*.13,height*(.25+tier*.33)),(.85,.8,height*.4),rock,10)
            obj.rotation_euler=(random.uniform(-.15,.15),random.uniform(-.15,.15),random.uniform(-.2,.2))
        if i%3==0:sphere('Moss on boundary rocks',(x,-11.57,height*.47),(.55,.12,.28),moss)
    for x,y,h in ((-11.3,-11.7,3.6),(-8.8,-11.7,3.4),(-10.8,-12.3,4.1),(-9.4,-12.4,3.9)):
        sphere('Waterfall crag',(x,y,h/2),(.7,.75,h/2),rock,12)
    levels=[(-12.15,3.55),(-11.72,3.54),(-11.43,3.18),(-11.31,2.55),(-11.18,1.8),(-11.05,1.05),(-10.8,.4),(-10.45,.22)]
    verts=[(-10+side*(.53+level*.027),y,z) for level,(y,z) in enumerate(levels) for side in (-1,1)]
    surface('Waterfall cascading sheet',verts,[(i*2,i*2+1,i*2+3,i*2+2) for i in range(len(levels)-1)],falling)
    sphere('Waterfall plunge pool',(-10,-10.3,.13),(1.25,1.2,.095),flowing,32)
    verts=[]
    for i in range(41):
        t=i/40
        y=-10.5+5.2*t
        x=-10-.5*math.sin(t*math.pi*2)+.1*t
        width=.58+.1*math.sin(t*math.pi)
        z=.21-.06*t
        verts.extend([(x-width,y,z),(x+width,y,z)])
        if i%3==0 and i<37:
            for side in (-1,1):
                sphere('Stream bank pebble',(x+side*(width+.16),y,.13),(.23,.27,.19),rock)
    surface('Curving stream into pond',verts,[(i*2,i*2+1,i*2+3,i*2+2) for i in range(40)],flowing)
    for obj in bpy.context.scene.objects:
        if obj.name.startswith(('Continuous boundary rock formation','Waterfall crag')):
            for vertex in obj.data.vertices:
                if abs(vertex.co.z)<.99:
                    vertex.co*=random.uniform(.94,1.08)
            for face in obj.data.polygons:
                face.use_smooth=False
