"""Build distant mountain and cityscape models for the permanent garden."""

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from garden_geometry import *
from export_web import export_web
from city_blocks import build_city


def prepare():
    """Start a scenery-only scene with no table or garden geometry."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    random.seed(47)


def mountain_terrain():
    """Build muted green foothill ground beneath the mountain ring and surrounding mist."""
    earth=material('Mountain meadow earth',(.16,.23,.13))
    vertices=[]
    count=65
    for row in range(count):
        y=-120+row*240/(count-1)
        for column in range(count):
            x=-120+column*240/(count-1)
            distance=math.hypot(x,y)
            rise=max(0,min(1,(distance-25)/15))
            height=-.38+rise*(.5+.55*math.sin(x*.13)*math.cos(y*.17)+.3*math.sin((x+y)*.21))
            vertices.append((x,y,height))
    faces=[(r*count+c,r*count+c+1,(r+1)*count+c+1,(r+1)*count+c) for r in range(count-1) for c in range(count-1)]
    mesh=bpy.data.meshes.new('Rolling mountain meadow')
    mesh.from_pydata(vertices,[],faces)
    obj=bpy.data.objects.new('Mountain foothill ground',mesh)
    bpy.context.collection.objects.link(obj)
    mesh_finish(obj,obj.name,earth)
    for face in mesh.polygons: face.use_smooth=True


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


if '--city-only' not in sys.argv:
    prepare()
    mountain_terrain()
    rock=material('Blue alpine slate',(.2,.28,.32))
    snow=material('Summit snow',(.83,.89,.91))
    for i in range(15):
        a=i*math.tau/15
        distance=random.uniform(43,51)
        mountain_peak(math.cos(a)*distance,math.sin(a)*distance,random.uniform(6,10),random.uniform(10,23),rock,snow)
    export_environment('mountain',(.35,.46,.55))
prepare()
build_city()
export_environment('cityscape',(.35,.43,.48))
