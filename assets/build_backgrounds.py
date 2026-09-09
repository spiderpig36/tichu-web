"""Build mountain and cityscape environments around the existing playable table."""

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from garden_geometry import *
from export_web import export_web


def prepare():
    """Reuse the garden's exact table, benches and terrace coordinates in a fresh scene."""
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/garden-detailed.blend'))
    keep=('Stone terrace','Terrace paver','Solid walnut tabletop','Table edge','Carved table leg','Brass foot','Garden bench','Bench foot')
    for obj in list(bpy.data.objects):
        if not obj.name.startswith(keep):bpy.data.objects.remove(obj,do_unlink=True)
    random.seed(47)


def mountain_peak(x,y,radius,height,rock,snow):
    """Construct an irregular layered rocky summit with a snow cap.

    Parameters:
        x: Summit ground X coordinate.
        y: Summit ground Y coordinate.
        radius: Footprint radius.
        height: Peak height.
        rock: Rock material.
        snow: Snow material.
    """
    count=13
    verts=[]
    for size,z in ((1,-2),(.72,height*.3),(.4,height*.62),(.17,height*.85),(.015,height)):
        for i in range(count):
            a=i*math.tau/count
            r=radius*size*random.uniform(.85,1.15)
            verts.append((x+r*math.cos(a)+z*.07,y+r*math.sin(a),z+random.uniform(-.25,.25)))
    faces=[(j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i) for j in range(4) for i in range(count)]
    mesh=bpy.data.meshes.new('Craggy mountain')
    mesh.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new('Snow capped mountain',mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(rock);mesh.materials.append(snow)
    for face in mesh.polygons:face.material_index=1 if face.index>=count*2 else 0


def pine(x,y,height,trunk,needles):
    """Create a tiered alpine conifer with tapered foliage.

    Parameters:
        x: Ground X coordinate.
        y: Ground Y coordinate.
        height: Tree height.
        trunk: Bark material.
        needles: Foliage material.
    """
    beam('Alpine pine trunk',(x,y,-.1),(x,y,height*.8),.095,trunk)
    for j in range(4):
        bpy.ops.mesh.primitive_cone_add(vertices=10,radius1=height*(.26-j*.045),radius2=0,depth=height*.46,location=(x,y,height*(.37+j*.16)))
        mesh_finish(bpy.context.object,'Layered alpine pine',needles)


def export_environment(name,sky):
    """Save editable and web assets and render a preview.

    Parameters:
        name: Environment filename stem.
        sky: RGB world illumination color.
    """
    scene=bpy.context.scene
    scene.world.color=sky
    bpy.ops.object.light_add(type='AREA',location=(0,-5,18))
    bpy.context.object.data.energy=3200
    bpy.context.object.data.size=12
    bpy.ops.object.camera_add(location=(16,-22,15))
    camera=bpy.context.object
    camera.rotation_euler=(Vector((0,6,4))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=34
    scene.camera=camera
    scene.render.engine='CYCLES'
    scene.cycles.samples=24
    scene.render.resolution_x=1400
    scene.render.resolution_y=900
    scene.render.resolution_percentage=100
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets'/f'{name}.blend'))
    export_web(OUT/f'{name}.glb')
    scene.render.filepath=str(ROOT/'assets'/f'{name}-preview.png')
    bpy.ops.render.render(write_still=True)


prepare()
rock=material('Blue alpine slate',(.2,.28,.32))
snow=material('Summit snow',(.83,.89,.91))
meadow=material('Alpine meadow',(.11,.23,.16))
needles=material('Evergreen needles',(.025,.12,.09))
trunk=material('Alpine bark',(.13,.085,.045))
lake=material('Turquoise glacial lake',(.035,.29,.34),.19,.25)
box('Mountain landscape',(0,0,-.6),(90,90,.8),meadow)
sphere('Glacial lake',(-14,7,-.08),(7,14,.12),lake,64)
for i in range(15):
    a=i*math.tau/15
    distance=random.uniform(29,37)
    mountain_peak(math.cos(a)*distance,math.sin(a)*distance,random.uniform(6,10),random.uniform(10,23),rock,snow)
for i in range(28):
    a=i*2.399
    distance=random.uniform(10,22)
    x,y=math.cos(a)*distance,math.sin(a)*distance
    if x<-7 and -8<y<23:continue
    pine(x,y,random.uniform(2.8,5.5),trunk,needles)
for i in range(27):
    a=i*math.tau/27
    sphere('Terrace alpine boulder',(math.cos(a)*7.2,math.sin(a)*7.2,-.04),(.55,.45,.35),rock)
export_environment('mountain',(.35,.46,.55))

prepare()
concrete=material('Rooftop basalt',(.13,.17,.23))
cityground=material('City streets',(.055,.07,.11))
metals=material('Brushed rooftop metal',(.3,.4,.46),.3,.6)
facades=[material(f'Skyline facade {i}',(.055+i*.018,.09+i*.017,.15+i*.018),.33,.35) for i in range(4)]
window=material('Amber illuminated windows',(.9,.58,.21))
shader=window.node_tree.nodes.get('Principled BSDF')
shader.inputs['Emission Color' if 'Emission Color' in shader.inputs else 'Emission'].default_value=(1,.52,.13,1)
shader.inputs['Emission Strength'].default_value=1.8
cyan=material('Cyan crown light',(.07,.53,.66))
shader=cyan.node_tree.nodes.get('Principled BSDF')
shader.inputs['Emission Color' if 'Emission Color' in shader.inputs else 'Emission'].default_value=(.04,.65,.9,1)
shader.inputs['Emission Strength'].default_value=2
box('City below terrace',(0,0,-6.2),(110,110,.5),cityground)
box('Rooftop tower base',(0,0,-3.15),(17.7,17.7,5.3),facades[0])
box('Rooftop promenade',(0,0,-.3),(18,18,.45),concrete)
for side in (-1,1):
    for i in range(13):
        v=-8.5+i*17/12
        beam('Roof perimeter upright',(side*8.5,v,0),(side*8.5,v,.9),.035,metals)
        beam('Roof perimeter upright',(v,side*8.5,0),(v,side*8.5,.9),.035,metals)
    for z in (.5,.9):
        beam('Roof perimeter rail',(side*8.5,-8.5,z),(side*8.5,8.5,z),.035,metals)
        beam('Roof perimeter rail',(-8.5,side*8.5,z),(8.5,side*8.5,z),.035,metals)
for i in range(26):
    a=i*math.tau/26
    distance=random.uniform(23,38)
    x,y=math.cos(a)*distance,math.sin(a)*distance
    width=random.uniform(2.8,4.7)
    depth=random.uniform(2.8,4.7)
    height=random.uniform(10,27)
    box('City tower',(x,y,-6+height/2),(width,depth,height),facades[i%4])
    box('Illuminated skyscraper crown',(x,y,height-5.9),(width+.12,depth+.12,.14),cyan if i%3==0 else metals)
    for z in range(1,int(height)):
        for column in range(3):
            if random.random()<.3:continue
            dx=(column-1)*width*.26
            dy=(column-1)*depth*.26
            for sign in (-1,1):
                box('Lit city window',(x+dx,y+sign*(depth/2+.015),z-5.6),(.4,.025,.48),window)
                box('Lit city window',(x+sign*(width/2+.015),y+dy,z-5.6),(.025,.4,.48),window)
    if i%5==0:beam('Skyline spire',(x,y,height-6),(x,y,height-2.5),.055,cyan)
export_environment('cityscape',(.14,.19,.31))
