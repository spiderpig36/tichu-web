"""Render the four exported animated creatures together for visual inspection."""

from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for kind,offset in [('dragon',(-2.2,1.7,0)),('phoenix',(2,1.4,0)),('dog',(-2,-2,0)),('bird',(2,-2,0))]:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'frontend/public/models'/f'{kind}.glb'))
    for obj in set(bpy.data.objects)-before:
        if obj.parent is None:obj.location+=Vector(offset)
scene=bpy.context.scene
scene.frame_set(9)
scene.world.color=(.22,.22,.22)
bpy.ops.object.light_add(type='AREA',location=(1,-4,9))
bpy.context.object.data.energy=1500
bpy.context.object.data.size=8
bpy.ops.object.light_add(type='AREA',location=(-5,3,5))
bpy.context.object.data.energy=850
bpy.context.object.data.size=6
bpy.ops.object.camera_add(location=(8,-12,11))
camera=bpy.context.object
camera.rotation_euler=(Vector((0,.1,.6))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'
camera.data.ortho_scale=10
scene.camera=camera
scene.render.engine='CYCLES'
scene.cycles.samples=24
scene.render.resolution_x=1400
scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.render.film_transparent=True
scene.render.filepath=str(ROOT/'assets/specials-preview.png')
bpy.ops.render.render(write_still=True)
