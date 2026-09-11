"""Build weathered sandstone pillars with wooded summits and broken ledges."""

import math
import random

import bpy

from garden_geometry import material, sphere, beam


def summit_tree(x, y, z, scale, bark, leaves):
    """Place a wind-shaped pine on a summit or rock shelf.

    Parameters:
        x: Trunk X position.
        y: Trunk Y position.
        z: Trunk base height.
        scale: Overall tree size.
        bark: Trunk material.
        leaves: Foliage material.
    """
    lean = random.uniform(-.35,.35)*scale
    beam('Cliff pine trunk',(x,y,z),(x+lean,y,z+scale*1.5),scale*.07,bark)
    for branch in range(3):
        angle = random.uniform(0,math.tau)
        end = (x+math.cos(angle)*scale*.6+lean,y+math.sin(angle)*scale*.6,z+scale*(.9+branch*.26))
        beam('Windswept pine branch',(x+lean*.5,y,z+scale*.7),end,scale*.035,bark)
        sphere('Pine canopy',end,(scale*.65,scale*.52,scale*.23),leaves,8)


def sandstone_pillar(x, y, radius, height, palette, leaves, bark):
    """Form an irregular fluted sandstone tower with strata, ledges and vegetation.

    Parameters:
        x: Footprint center X.
        y: Footprint center Y.
        radius: Nominal footprint radius.
        height: Summit elevation.
        palette: Rock materials ordered from dark weathering to pale sandstone.
        leaves: Vegetation materials.
        bark: Pine trunk material.
    """
    sides = 24
    layers = 38
    phase = random.uniform(0,math.tau)
    ribs = [random.uniform(.78,1.18) for _ in range(sides)]
    strata = [random.choice((2,3,3,4)) for _ in range(layers//3+1)]
    lean = (random.uniform(-.7,.7),random.uniform(-.7,.7))
    ledges = {random.randint(6,layers-5) for _ in range(5)}
    vertices = []
    for layer in range(layers+1):
        t = layer/layers
        taper = 1-.35*t+.08*math.sin(t*9+phase)
        shelf = .13 if layer in ledges else 0
        width = radius*(taper+shelf+random.uniform(-.035,.035))
        for side in range(sides):
            angle = side*math.tau/sides
            r = width*ribs[side]*(1+.055*math.sin(layer*.87+side*1.8)+random.uniform(-.035,.035))
            crown = math.sin(angle*3+phase)*1.2*t**9
            fracture = .22*math.sin(side*1.7+layer*.44)*math.sin(t*math.pi)
            vertices.append((x+math.cos(angle)*r+lean[0]*t,
                             y+math.sin(angle)*r+lean[1]*t,
                             -.35+height*t+crown+fracture))
    faces = []
    for layer in range(layers):
        for side in range(sides):
            a = layer*sides+side
            b = layer*sides+(side+1)%sides
            faces.extend(((a,b,b+sides),(a,b+sides,a+sides)))
    summit_center = (x+lean[0],y+lean[1],height-.35)
    vertices.append(summit_center)
    for side in range(sides):
        faces.append((len(vertices)-1,layers*sides+side,layers*sides+(side+1)%sides))
    mesh = bpy.data.meshes.new('Fractured sandstone strata')
    mesh.from_pydata(vertices,[],faces)
    for surface in palette:
        mesh.materials.append(surface)
    mesh.materials.append(leaves[0])
    obj = bpy.data.objects.new('Wooded sandstone pillar',mesh)
    bpy.context.collection.objects.link(obj)
    for face in mesh.polygons:
        layer = face.index//(sides*2)
        side = (face.index//2)%sides
        weathering = -1 if math.sin(side*1.5+layer*.39+phase)>.5 else 0
        face.material_index = max(0,min(len(palette)-1,strata[min(layer//3,len(strata)-1)]+weathering))
        if layer == layers:
            face.material_index = len(palette)
    for layer in sorted(ledges):
        for _ in range(random.randint(5,9)):
            side = random.randrange(sides)
            edge = vertices[layer*sides+side]
            px,py,z = edge
            px = x+(px-x)*.98
            py = y+(py-y)*.98
            sphere('Ledge vegetation',(px,py,z),(random.uniform(.45,.9),random.uniform(.4,.8),.3),random.choice(leaves),8)
    for _ in range(random.randint(4,9)):
        side = random.randrange(sides)
        a,b = vertices[layers*sides+side],vertices[layers*sides+(side+1)%sides]
        along,inward = random.random(),random.uniform(.15,.75)
        px,py,z = tuple(summit_center[j]*(1-inward)+(a[j]*(1-along)+b[j]*along)*inward for j in range(3))
        sphere('Wooded summit',(px,py,z),(.85,.65,.28),random.choice(leaves),8)
        if random.random()<.6:
            summit_tree(px,py,z,random.uniform(.6,1.15),bark,random.choice(leaves))


def build_sandstone_mountains():
    """Create staggered pillar ranges with varied heights, widths and clustered spires."""
    palette = [material(f'Sandstone weathering {i}',color) for i,color in enumerate([
        (.18,.20,.17),(.29,.29,.23),(.4,.38,.29),(.51,.47,.35),(.61,.56,.42),(.67,.61,.46)])]
    leaves = [material(f'Mountain foliage {i}',color) for i,color in enumerate([
        (.095,.17,.055),(.14,.23,.065),(.2,.28,.085)])]
    bark = material('Cliff pine bark',(.19,.16,.11))
    for ring,count in enumerate((17,25)):
        for index in range(count):
            angle = (index+random.uniform(-.35,.35))*math.tau/count+ring*.14
            distance = random.uniform(43,52) if ring == 0 else random.uniform(65,82)
            radius = random.uniform(1.8,3.8) if ring == 0 else random.uniform(2.7,5.5)
            height = random.uniform(12,26) if ring == 0 else random.uniform(18,35)
            x,y = math.cos(angle)*distance,math.sin(angle)*distance
            sandstone_pillar(x,y,radius,height,palette,leaves,bark)
            if index%5 == 0:
                sandstone_pillar(x+radius*1.35,y+radius*.5,radius*.58,height*.69,palette,leaves,bark)
