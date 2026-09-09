"""Generate the editable Blender garden and glTF assets used by the WebGL table."""

import math
from pathlib import Path
import random
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'frontend/public/models'
OUT.mkdir(parents=True, exist_ok=True)
random.seed(14)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def material(name, color, roughness=0.8, metallic=0):
    """Create a glTF-compatible material.

    Parameters:
        name: Material identifier.
        color: RGB surface color.
        roughness: Surface roughness.
        metallic: Metallic factor.
    Returns:
        Blender material.
    """
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    return mat


wood = [material(f'Walnut board {i}', (0.20 + i*.016, .085 + i*.009, .035 + i*.005)) for i in range(5)]
red = material('Cinnabar lacquer', (.36, .035, .025), .38)
gold = material('Aged brass', (.7, .43, .12), .35, .65)
roofmat = material('Jade roof tiles', (.025, .13, .13), .55)
stone = material('Warm granite', (.29, .31, .29))
lightstone = material('Limestone paths', (.49, .49, .39))
grass = material('Garden moss', (.045, .115, .062))
water = material('Pond water', (.025, .17, .18), .13, .4)
leaf = material('Pine needles', (.025, .15, .075))
bamboo = material('Bamboo stalks', (.18, .27, .075))
pink = material('Lotus petals', (.75, .27, .37))
lanternmat = material('Lantern silk', (.95, .32, .07))
shader = lanternmat.node_tree.nodes.get('Principled BSDF')
shader.inputs['Emission Color' if 'Emission Color' in shader.inputs else 'Emission'].default_value = (1, .22, .035, 1)
shader.inputs['Emission Strength'].default_value = 1.2


def mesh_finish(obj, name, mat):
    """Name and assign a material to an object.

    Parameters:
        obj: Blender object.
        name: Semantic name.
        mat: Surface material.
    Returns:
        Configured object.
    """
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def box(name, location, scale, mat, bevel=0):
    """Create a dimensioned solid cuboid.

    Parameters:
        name: Semantic name.
        location: XYZ center.
        scale: XYZ dimensions.
        mat: Surface material.
        bevel: Optional softened edge width.
    Returns:
        Mesh object.
    """
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = obj.modifiers.new('Crafted edges', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return mesh_finish(obj, name, mat)


def sphere(name, location, scale, mat, segments=12):
    """Create a low-poly rounded organic form.

    Parameters:
        name: Semantic name.
        location: XYZ center.
        scale: XYZ radii.
        mat: Surface material.
        segments: Horizontal tessellation.
    Returns:
        Mesh object.
    """
    rings=8
    vertices=[(math.sin(math.pi*j/rings)*math.cos(math.tau*i/segments),math.sin(math.pi*j/rings)*math.sin(math.tau*i/segments),math.cos(math.pi*j/rings)) for j in range(rings+1) for i in range(segments)]
    faces=[(j*segments+i,j*segments+(i+1)%segments,(j+1)*segments+(i+1)%segments,(j+1)*segments+i) for j in range(rings) for i in range(segments)]
    data=bpy.data.meshes.new(name)
    data.from_pydata(vertices,[],faces)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=location
    obj.scale=scale
    for poly in data.polygons:poly.use_smooth=True
    return mesh_finish(obj,name,mat)


def beam(name, start, end, radius, mat):
    """Join two points with a cylindrical beam.

    Parameters:
        name: Semantic name.
        start: XYZ start.
        end: XYZ end.
        radius: Cylinder radius.
        mat: Surface material.
    Returns:
        Mesh object.
    """
    delta=Vector(end)-Vector(start)
    vertices=[(radius*math.cos(i*math.tau/10),radius*math.sin(i*math.tau/10),z*delta.length/2) for z in (-1,1) for i in range(10)]
    faces=[(i,(i+1)%10,(i+1)%10+10,i+10) for i in range(10)]+[tuple(range(9,-1,-1)),tuple(range(10,20))]
    data=bpy.data.meshes.new(name)
    data.from_pydata(vertices,[],faces)
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=(Vector(start)+Vector(end))/2
    obj.rotation_euler=delta.to_track_quat('Z','Y').to_euler()
    for poly in data.polygons:poly.use_smooth=len(poly.vertices)==4
    return mesh_finish(obj,name,mat)


def roof(name, center, width, depth, height, mat):
    """Build a Chinese hipped roof with curved, lifted eaves.

    Parameters:
        name: Roof identifier.
        center: XYZ roof center.
        width: Half width.
        depth: Half depth.
        height: Ridge rise.
        mat: Tile material.
    """
    x, y, z = center
    rings = [(1, .2), (.8, .12), (.53, .45), (.18, height)]
    verts = [(x + sx*width*r, y + sy*depth*r, z+h) for r, h in rings for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    faces = [(j*4+i,j*4+(i+1)%4,(j+1)*4+(i+1)%4,(j+1)*4+i) for j in range(3) for i in range(4)]
    faces.append((12,13,14,15))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh_finish(obj, name, mat)
    for i in range(4):
        for j in range(3):
            beam('Roof corner brass', verts[j*4+i], verts[(j+1)*4+i], .045, gold)
    for t in range(-8, 9):
        f = t / 8
        for side in (-1, 1):
            beam('Tile rib', (x+width*f, y+depth*side, z+.22), (x+width*f*.2, y+depth*side*.2, z+height), .022, mat)
