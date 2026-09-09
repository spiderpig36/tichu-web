"""Create curved flagstone walks and broad-leaved flowering garden shrubs."""

from garden_details import *

flagstones=[material(f'Warm flagstone {i}',(.47+i*.025,.45+i*.024,.36+i*.02)) for i in range(4)]
shrub_leaves=[material(f'Rhododendron leaf {i}',(.025+i*.015,.105+i*.025,.035+i*.011),.48) for i in range(4)]
blossoms=[material('Ivory rhododendron flowers',(.92,.89,.77)),material('Lilac rhododendron flowers',(.5,.18,.52))]


def curved_path():
    """Lay irregular stepping stones along a continuous curve from terrace through gate."""
    curves=[((5,1),(8,1),(6.1,5),(6.4,9)),((6.4,9),(6.7,12),(6.1,14),(8,15)),((8,15),(8,16.3),(8,18),(8,19.5))]
    samples=[]
    for controls in curves:
        points=[Vector((*p,0)) for p in controls]
        for i in range(101):
            t=i/100
            samples.append(points[0]*(1-t)**3+points[1]*3*t*(1-t)**2+points[2]*3*t*t*(1-t)+points[3]*t**3)
    distance=0
    previous=samples[0]
    stones=[(previous,Vector((1,0,0)))]
    for i,p in enumerate(samples[1:],1):
        distance+=(p-previous).length
        if distance>=.68:
            stones.append((p,(p-samples[max(0,i-3)]).normalized()))
            distance=0
        previous=p
    for i,(center,tangent) in enumerate(stones):
        side=Vector((-tangent.y,tangent.x,0))
        outline=[]
        for j in range(8):
            a=j*math.tau/8
            outline.append(center+tangent*(math.cos(a)*random.uniform(.28,.33))+side*(math.sin(a)*random.uniform(.57,.66)))
        vertices=[(p.x,p.y,z) for z in (.015,.105) for p in outline]
        faces=[tuple(range(7,-1,-1)),tuple(range(8,16))]+[(j,(j+1)%8,(j+1)%8+8,j+8) for j in range(8)]
        surface('Curved walk individual flagstone',vertices,faces,flagstones[i%4])


def flowering_shrub(x,y,height=1.5,color=0):
    """Grow a rhododendron with woody stems, pointed evergreen leaves and flower trusses.

    Parameters:
        x: Plant center X coordinate.
        y: Plant center Y coordinate.
        height: Maximum shrub height.
        color: Blossom palette index, zero for ivory and one for lilac.
    """
    leaf_batches=[([],[]) for _ in shrub_leaves]
    petals,petal_faces=[],[]
    for branch in range(16):
        a=branch*2.399
        reach=random.uniform(.35,.9)*height
        tip=Vector((x+math.cos(a)*reach,y+math.sin(a)*reach,height*random.uniform(.6,1)))
        root=Vector((x,y,.06))
        fork=root.lerp(tip,.52)
        beam('Rhododendron woody stem',root,fork,.033,bark)
        beam('Rhododendron slender stem',fork,tip,.016,bark)
        for node in range(4):
            origin=fork.lerp(tip,node/3)
            for k in range(5):
                angle=a+k*math.tau/5+node*.5
                direction=Vector((math.cos(angle),math.sin(angle),random.uniform(-.35,.4)))
                length=random.uniform(.28,.43)
                end=origin+direction*length
                side=Vector((-direction.y,direction.x,0))*length*.24
                mid=origin.lerp(end,.5)+Vector((0,0,.035))
                vertices,faces=random.choice(leaf_batches)
                base=len(vertices)
                vertices.extend([origin,origin.lerp(end,.3)+side,origin.lerp(end,.7)+side*.85,end,origin.lerp(end,.7)-side*.85,origin.lerp(end,.3)-side,mid])
                faces.extend((base+6,base+j,base+(j+1)%6) for j in range(6))
        if branch%2==0:
            for flower in range(9):
                angle=flower*2.399
                center=tip+Vector((math.cos(angle)*.15,math.sin(angle)*.15,.1+random.uniform(-.04,.14)))
                for petal in range(5):
                    a=petal*math.tau/5+angle
                    u=Vector((math.cos(a),math.sin(a),0))
                    v=Vector((-math.sin(a),math.cos(a),0))
                    base=len(petals)
                    petals.extend([center,center+u*.075+v*.044+Vector((0,0,.035)),center+u*.14+v*.029+Vector((0,0,.085)),center+u*.155+Vector((0,0,.07)),center+u*.14-v*.029+Vector((0,0,.085)),center+u*.075-v*.044+Vector((0,0,.035))])
                    petal_faces.append(tuple(base+j for j in range(6)))
    for i,(vertices,faces) in enumerate(leaf_batches):
        surface('Pointed evergreen shrub leaves',vertices,faces,shrub_leaves[i])
    surface('Clustered rhododendron blossoms',petals,petal_faces,blossoms[color])
