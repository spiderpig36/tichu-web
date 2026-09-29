"""Export compact glTF assets while retaining editable source Blender files."""

from pathlib import Path
import sys
import shutil
import subprocess
import bpy


def export_web(path):
    """Merge static meshes by material to reduce WebGL draw calls, then export.

    Parameters:
        path: Destination GLB path.
    """
    groups = {}
    for obj in list(bpy.context.scene.objects):
        if obj.type == 'MESH' and len(obj.data.materials) > 0 and obj.data.shape_keys is None:
            materials = tuple(surface.name for surface in obj.data.materials)
            groups.setdefault((materials, obj.parent.name if obj.parent else ''), []).append(obj)
    for (materials, parent), objects in groups.items():
        if len(objects) < 2:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.join()
        bpy.context.object.name = f'{parent} {materials[0]}'
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', export_cameras=False, export_lights=False)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    for kind in ['garden-detailed', 'mountain', 'cityscape']:
        bpy.ops.wm.open_mainfile(filepath=str(root / 'assets' / f'{kind}.blend'))
        export_web(root / 'frontend/public/models' / f'{kind}.glb')

    node = shutil.which('node')
    if node is None:
        raise RuntimeError('Node.js must be on PATH to export creatures.')
    subprocess.run([node, str(root / 'assets/build_specials.mjs')], check=True)
