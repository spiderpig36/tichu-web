"""Render the permanent garden with each distant backdrop and an interior waterfall view."""

from pathlib import Path
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
for name in ('garden-detailed','mountain','cityscape','waterfall'):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/garden-detailed.blend'))
    scene=bpy.context.scene
    if name in ('mountain','cityscape'):
        bpy.ops.import_scene.gltf(filepath=str(ROOT/'frontend/public/models'/f'{name}.glb'))
    camera=scene.camera
    if name=='waterfall':
        camera.location=(-5,-3,6)
        camera.rotation_euler=(Vector((-10,-12,3.3))-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.lens=32
    scene.render.filepath=str(ROOT/'assets'/f'{name}-preview.png')
    bpy.ops.render.render(write_still=True)
