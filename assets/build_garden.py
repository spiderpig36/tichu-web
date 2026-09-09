"""Generate the editable Blender garden and its WebGL glTF export."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_geometry import *
from export_web import export_web
from garden_details import tree, tiled_roof, pavilion_details, moon_gate, plaster
from garden_landscaping import curved_path, flowering_shrub
from garden_waterfall import waterfall

box('Garden ground', (0,0,-.3), (45,45,.5), grass)
box('Stone terrace', (0,0,-.01), (10,10,.18), stone, .1)
for x in range(-5, 5):
    for y in range(-5, 5):
        box('Terrace paver', (x+.5,y+.5,.095), (.97,.97,.045), lightstone)
for i in range(15):
    box('Solid walnut tabletop', ((i-7)*.39,0,1.55), (.38,4.3,.19), wood[i%5], .018)
for y in (-2.18,2.18):
    box('Table edge', (0,y,1.52), (6,.12,.3), wood[1], .035)
for x in (-2.35,2.35):
    for y in (-1.6,1.6):
        box('Carved table leg', (x,y,.76), (.22,.22,1.5), wood[0], .035)
        box('Brass foot', (x,y,.13), (.27,.27,.18), gold, .02)
for x,y,rot in ((0,3.1,0),(0,-3.1,0),(-3.8,0,math.pi/2),(3.8,0,math.pi/2)):
    seat = box('Garden bench', (x,y,.8), (2.1,.62,.18), wood[2], .035)
    seat.rotation_euler.z = rot
    for sign in (-1,1):
        dx,dy = math.cos(rot)*sign*.75, math.sin(rot)*sign*.75
        box('Bench foot', (x+dx,y+dy,.42), (.18,.4,.7), wood[0])
sphere('Pond', (-9.9,1,-.02), (4.1,7,.17), water, 64)
for i in range(60):
    a = i*math.tau/60
    if math.sin(a)<-.985:
        continue
    sphere('Pond border rock', (-9.9+4.1*math.cos(a),1+7*math.sin(a),.05), (.35+random.random()*.25,.35,.25), stone)
for i in range(18):
    x,y = -9.9+random.uniform(-2.7,2.7),1+random.uniform(-5,5)
    sphere('Lotus leaf', (x,y,.14), (.34,.28,.022), leaf)
    if i%3 == 0:
        for j in range(7):
            a = j*math.tau/7
            petal=sphere('Lotus flower', (x+.09*math.cos(a),y+.09*math.sin(a),.22), (.08,.16,.06), pink)
            petal.rotation_euler.z = a
for i in range(17):
    x = -13.7+i*.45
    z = .2+.65*math.sin(i/16*math.pi)
    box('Arched bridge plank', (x,-2,z), (.44,1.65,.12), wood[3])
    if i%4 == 0:
        for y in (-2.85,-1.15):
            beam('Bridge rail post', (x,y,z), (x,y,z+.8), .065, red)
    if i:
        oldx = x-.45
        oldz = .2+.65*math.sin((i-1)/16*math.pi)
        for y in (-2.85,-1.15):
            beam('Bridge handrail', (oldx,y,oldz+.8), (x,y,z+.8), .06, red)
box('Palace platform', (1,9,.25), (7,5,.65), stone, .12)
for i in range(3):
    box('Palace stair', (1,5.8+i*.38,.08+i*.11), (3,.42,.2), lightstone)
for x in (-2,1,4):
    for y in (7,11):
        beam('Palace column', (x,y,.6), (x,y,4.5), .13, red)
        box('Column brass base', (x,y,.7), (.37,.37,.22), gold, .02)
for y in (7,11):
    box('Palace lintel', (1,y,4.3), (6.5,.2,.35), red)
    for x in (-1.4,-.6,.2,1,1.8,2.6,3.4):
        box('Lattice', (x,y,3.9), (.04,.06,.5), gold)
tiled_roof('Palace sweeping roof', (1,9,4.5),4.2,3.4,1.6)
tiled_roof('Palace upper roof', (1,9,6),2.5,2,1.1)
pavilion_details()
for x in (-2,4):
    for y in (7,11):
        sphere('Palace lantern', (x,y,3.4), (.23,.23,.36), lanternmat)
        beam('Lantern tassel', (x,y,3.1),(x,y,2.8),.025,gold)
for x in (-16,16):
    box('Garden perimeter wall', (x,3,1.25), (.3,30,2.8), plaster)
    box('Wall coping', (x,3,2.7), (.65,30,.15), roofmat)
moon_gate()
waterfall()
for x,y,h,red_tree,willow in ((-13,9,7,False,True),(-12,-8,6,False,False),(9,10,5.8,True,False),(12,-6,6,False,False),(-4,14,7,False,True)):
    tree(x,y,h,red_tree,willow)
curved_path()
for x,y,h,color in ((8.5,.5,1.45,0),(9.3,2.9,1.7,0),(8.1,5.7,1.35,1),(10.8,5,1.6,0),(11.4,1.1,1.2,1)):
    flowering_shrub(x,y,h,color)
for x,y in ((-4,-4),(4,-4),(-4,4),(4,4),(7.8,8)):
    box('Stone lantern base',(x,y,.35),(.45,.45,.6),stone,.04)
    box('Stone lantern glow',(x,y,.85),(.3,.3,.4),lanternmat)
    roof('Stone lantern cap',(x,y,1.05),.42,.42,.3,roofmat)

bpy.context.scene.world.color = (.16,.2,.23)
bpy.ops.object.light_add(type='AREA', location=(2,-4,12))
bpy.context.object.data.energy = 2200
bpy.context.object.data.shape = 'DISK'
bpy.context.object.data.size = 10
bpy.ops.object.camera_add(location=(19,-24,17))
camera=bpy.context.object
camera.rotation_euler=(Vector((0,4,2.5))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.lens=43
bpy.context.scene.camera=camera
bpy.context.scene.render.engine='CYCLES'
bpy.context.scene.cycles.samples=24
bpy.context.scene.render.resolution_x=1400
bpy.context.scene.render.resolution_y=900
bpy.context.scene.render.resolution_percentage=100
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/garden-detailed.blend'))
export_web(OUT/'garden-detailed.glb')
bpy.context.scene.render.filepath=str(ROOT/'assets/garden-detailed-preview.png')
bpy.ops.render.render(write_still=True)
