"""Model and animate original creatures inspired by the scanned Tichu special cards."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from garden_geometry import *
from export_web import export_web

ivory=material('White mane horns and whiskers',(.92,.93,.84),.65)
black=material('Ink black details',(.008,.016,.019),.48)
vermilion=material('Card vermilion',(.78,.035,.028),.45)
emerald=material('Card emerald green',(.025,.49,.12),.4)
yellow=material('Golden yellow belly',(.95,.64,.045),.4)
blue=material('Card peacock blue',(.018,.27,.63),.38)
turquoise=material('Guardian turquoise fur',(.025,.47,.55),.62)


def pivot(name, location=(0,0,0)):
    """Create an articulated part's animation pivot.

    Parameters:
        name: Unique joint identifier.
        location: XYZ pivot position.
    Returns:
        Empty Blender object.
    """
    obj=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(obj)
    obj.location=location
    return obj


def attach(obj, joint):
    """Attach a mesh to a pivot while preserving its modeled position.

    Parameters:
        obj: Mesh to attach.
        joint: Parent pivot.
    Returns:
        Attached object.
    """
    obj.parent=joint
    obj.location-=joint.location
    return obj


def tube(name, points, radius, mat, joint=None):
    """Build a smooth flowing tubular detail from a series of points.

    Parameters:
        name: Detail name.
        points: XYZ centerline samples.
        radius: Tube radius.
        mat: Surface material.
        joint: Optional animated parent.
    Returns:
        Converted mesh object.
    """
    data=bpy.data.curves.new(name,'CURVE')
    data.dimensions='3D'
    data.bevel_depth=radius
    data.bevel_resolution=2
    spline=data.splines.new('BEZIER')
    spline.bezier_points.add(len(points)-1)
    for i,(p,co) in enumerate(zip(spline.bezier_points,points)):
        p.co=co
        p.radius=.08 if i==len(points)-1 else (.75 if i==0 else 1)
        p.handle_left_type='AUTO'
        p.handle_right_type='AUTO'
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.convert(target='MESH')
    mesh_finish(obj,name,mat)
    if joint:attach(obj,joint)
    return obj


def motion(joint, axis, amount, phase=0, frames=49):
    """Keyframe a seamless articulated motion into a named shared NLA clip.

    Parameters:
        joint: Animated pivot.
        axis: Euler rotation component index.
        amount: Maximum angular displacement.
        phase: Phase offset in radians.
        frames: Last frame of the loop.
    """
    for frame in range(1,frames+1,4):
        joint.rotation_euler[axis]=amount*math.sin((frame-1)/(frames-1)*math.tau+phase)
        joint.keyframe_insert(data_path='rotation_euler',frame=frame)
    action=joint.animation_data.action
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='BEZIER'
    track=joint.animation_data.nla_tracks.new()
    track.name='CreatureLoop'
    strip=track.strips.new(action.name,1,action)
    strip.repeat=48/(frames-1)
    joint.animation_data.action=None


def export_creature(kind):
    """Save editable animated Blender and optimized glTF assets.

    Parameters:
        kind: Creature asset name.
    """
    scene=bpy.context.scene
    scene.render.fps=24
    scene.frame_start=1
    scene.frame_end=49
    scene.frame_set(1)
    for obj in scene.objects:
        if obj.type=='MESH':
            for poly in obj.data.polygons:poly.use_smooth=True
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets'/f'{kind}.blend'))
    export_web(OUT/f'{kind}.glb')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)


for i in range(14):
    t=i/13
    x=-1.85+t*3.2
    y=math.sin(t*math.tau)*.48
    z=.65+math.sin(t*math.pi)*.65
    joint=pivot(f'Dragon undulation {i}',(x,y,z))
    for j in range(3):
        dx=(j-1)*.075
        attach(sphere('Emerald overlapping scales',(x+dx,y,z),(.18,.19,.21),emerald,16),joint)
        attach(sphere('Segmented yellow belly',(x+dx,y-.13,z-.105),(.12,.095,.115),yellow),joint)
    tube('Pointed black flowing mane',[(x+.05,y,z+.15),(x-.05,y,z+.38),(x-.24,y,z+.45)],.075,black,joint)
    if i%3==0:
        for side in (-1,1):
            attach(beam('Red dragon limb',(x,y,z),(x+.15,y+side*.4,z-.27),.085,vermilion),joint)
            for claw in range(3):
                attach(beam('White dragon talon',(x+.15,y+side*.4,z-.27),(x+.32+claw*.065,y+side*(.45+claw*.04),z-.4),.026,ivory),joint)
    motion(joint,2,.22,t*math.tau)
head=pivot('Dragon nodding head',(1.5,0,.78))
attach(sphere('Long green dragon skull',(1.53,0,.83),(.4,.28,.3),emerald,20),head)
attach(sphere('Dragon long muzzle',(1.88,-.01,.67),(.36,.21,.16),emerald,20),head)
attach(sphere('Red open dragon mouth',(1.95,-.01,.59),(.27,.19,.07),vermilion),head)
for side in (-1,1):
    attach(sphere('Golden dragon eye',(1.69,side*.245,.92),(.115,.045,.085),yellow),head)
    attach(sphere('Black dragon pupil',(1.73,side*.278,.94),(.03,.022,.05),black),head)
    tube('White antler horn',[(1.4,side*.16,1),(1.23,side*.29,1.36),(1.42,side*.35,1.57)],.045,ivory,head)
    tube('Curling white whisker',[(2.02,side*.13,.75),(2.36,side*.35,.84),(2.24,side*.52,1.12),(2.05,side*.5,1.05)],.022,ivory,head)
    for i in range(3):
        attach(beam('Dragon teeth',(1.8+i*.12,side*.16,.65),(1.83+i*.12,side*.16,.54),.023,ivory),head)
motion(head,1,.16)
export_creature('dragon')

for kind in ('phoenix','bird'):
    phoenix=kind=='phoenix'
    sphere('Dark feathered body',(0,0,.62),(.28,.49,.32),black if phoenix else emerald,20)
    sphere('Red breast',(0,-.28,.66),(.25,.3,.31),vermilion)
    head=pivot('Curious head',(0,-.48,.94))
    attach(sphere('Red crowned head',(0,-.48,.94),(.21,.23,.24),vermilion,20),head)
    attach(beam('Golden pointed beak',(0,-.65,.93),(0,-.91,.88),.07,yellow),head)
    for side in (-1,1):
        attach(sphere('Bird white eye',(side*.177,-.56,1),(.043,.04,.043),ivory),head)
        attach(sphere('Bird pupil',(side*.204,-.576,1),(.021,.021,.025),black),head)
        wing=pivot(f'{kind} wing {side}',(side*.2,-.05,.75))
        for i in range(10):
            obj=sphere('Striped flight feather',(side*(.35+i*.115),.1+i*.053,.72-i*.022),(.13,.48-i*.015,.05),[emerald,black,vermilion if phoenix else emerald][i%3],16)
            obj.rotation_euler.z=-side*(.45+i*.045)
            attach(obj,wing)
        motion(wing,1,side*.65,0,25 if not phoenix else 49)
        leg=pivot(f'{kind} tucked foot {side}',(side*.12,0,.42))
        attach(beam('Bird leg',(side*.12,0,.42),(side*.12,-.12,.18),.024,yellow),leg)
        for toe in range(3):
            attach(beam('Bird toe',(side*.12,-.12,.18),(side*.12+(toe-1)*.08,-.28,.15),.017,black),leg)
    motion(head,2,.2,.7)
    for i in range(7):
        tail=pivot(f'{kind} tail feather {i}',(0,.36,.53))
        offset=(i-3)*.16
        if phoenix:
            tube('Long curling tail feather',[(offset,.36,.53),(offset*1.8,1.2,.44),(offset*2.3,2,.3),(offset*2.6,2.65,.67),(offset*2.2,2.82,.91)],.055,[emerald,vermilion,blue,black][i%4],tail)
        else:
            obj=sphere('Green fan tail',(offset*.7,.8,.5),(.08,.48,.035),emerald)
            obj.rotation_euler.z=-offset*.5
            attach(obj,tail)
        motion(tail,0,.16,i*.45)
    if phoenix:
        for i in range(3):tube('Phoenix fine crest',[(0,-.43,1.08),((i-1)*.11,-.32,1.35),((i-1)*.18,-.18,1.39)],.021,black,head)
    export_creature(kind)

sphere('Turquoise guardian body',(0,0,.62),(.6,.31,.34),turquoise,20)
head=pivot('Guardian expressive head',(.47,0,.88))
attach(sphere('Broad blue guardian head',(.47,0,1),(.33,.32,.32),turquoise,20),head)
for i in range(14):
    a=i*math.tau/14
    attach(sphere('Curled white guardian mane',(.35,math.cos(a)*.31,1+math.sin(a)*.32),(.16,.12,.14),ivory),head)
attach(sphere('White lion dog muzzle',(.73,0,.87),(.23,.26,.17),ivory,20),head)
attach(sphere('Black guardian nose',(.94,0,.94),(.08,.12,.075),black),head)
for side in (-1,1):
    attach(sphere('Yellow guardian eye',(.66,side*.25,1.13),(.085,.065,.075),yellow),head)
    attach(sphere('Dark guardian pupil',(.7,side*.29,1.14),(.025,.025,.04),black),head)
    attach(sphere('Blue curled ear',(.33,side*.26,1.29),(.14,.13,.16),blue),head)
    for x in (-.4,.4):
        leg=pivot(f'Bounding guardian leg {x} {side}',(x,side*.22,.57))
        attach(beam('Blue guardian leg',(x,side*.22,.57),(x+.06,side*.26,.16),.105,turquoise),leg)
        attach(sphere('Broad guardian paw',(x+.14,side*.26,.12),(.19,.14,.1),turquoise),leg)
        for toe in range(3):
            attach(sphere('White guardian claw',(x+.28,side*.26+(toe-1)*.065,.12),(.065,.026,.037),ivory),leg)
        motion(leg,1,.45,0 if x*side>0 else math.pi)
motion(head,2,.18)
tail=pivot('Guardian wagging plume',(-.45,0,.68))
tube('Curling blue guardian tail',[(-.45,0,.68),(-.83,0,1),(-.92,0,1.35),(-.63,0,1.5),(-.51,0,1.28)],.09,turquoise,tail)
for i in range(6):
    a=i*math.tau/6
    attach(sphere('White tail plume',(-.63+math.cos(a)*.13,math.sin(a)*.08,1.4),(.13,.1,.15),ivory),tail)
motion(tail,0,.5)
export_creature('dog')
