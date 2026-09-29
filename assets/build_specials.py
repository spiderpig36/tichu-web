"""Generate the creature GLBs and retain editable Blender copies of those assets.

Run with Blender's Python after installing frontend dependencies. The shared
geometry and animation definitions live in build_specials.mjs and can also be
exported directly with Node when no graphics context is available.
"""

from pathlib import Path
import shutil
import subprocess
import bpy

ROOT = Path(__file__).resolve().parents[1]
node = shutil.which('node')
if node is None:
    raise RuntimeError('Node.js must be on PATH to generate the special-card models.')
subprocess.run([node, str(ROOT / 'assets/build_specials.mjs')], check=True)
for kind in ('dragon', 'phoenix', 'dog', 'bird'):
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / 'frontend/public/models' / f'{kind}.glb'))
    bpy.context.scene.render.fps = 24
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 49
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / 'assets' / f'{kind}.blend'))
