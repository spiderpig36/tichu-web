"""Build contiguous urban blocks around a garden and its surrounding streets."""

import math
import random

import bpy

from garden_geometry import material


class CityMeshes:
    """Batch architectural cuboids by material while retaining named building meshes."""

    def __init__(self, name, origin=(0, 0), angle=0):
        """Initialize a local building coordinate system.

        Parameters:
            name: Building or street identifier.
            origin: XY position of the local origin.
            angle: Rotation around the vertical axis in radians.
        """
        self.name = name
        self.origin = origin
        self.angle = angle
        self.groups = {}

    def box(self, center, size, surface):
        """Append a cuboid to its material batch.

        Parameters:
            center: Local XYZ center.
            size: Full XYZ dimensions.
            surface: Blender material.
        """
        vertices, faces = self.groups.setdefault(surface, ([], []))
        offset = len(vertices)
        cosine, sine = math.cos(self.angle), math.sin(self.angle)
        for sx, sy, sz in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                           (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)):
            x, y, z = (center[i] + sign * size[i] / 2
                       for i, sign in enumerate((sx, sy, sz)))
            vertices.append((self.origin[0] + x*cosine - y*sine,
                             self.origin[1] + x*sine + y*cosine, z))
        faces.extend(tuple(offset + index for index in face) for face in
                     ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))

    def finish(self):
        """Create editable meshes for the accumulated material batches."""
        for surface, (vertices, faces) in self.groups.items():
            name = f'{self.name} | {surface.name}'
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vertices, [], faces)
            mesh.materials.append(surface)
            obj = bpy.data.objects.new(name, mesh)
            bpy.context.collection.objects.link(obj)


def city_palette():
    """Create complementary urban materials.

    Returns:
        Mapping of architectural surface names to Blender materials.
    """
    colors = {
        'asphalt': (.105,.12,.13), 'pavement': (.48,.47,.42),
        'curb': (.66,.65,.59), 'markings': (.86,.82,.63),
        'brick': (.43,.22,.16), 'sandstone': (.7,.58,.42),
        'ivory': (.76,.72,.61), 'rose': (.59,.39,.32),
        'slate': (.23,.3,.32), 'concrete': (.49,.51,.49),
        'glass': (.1,.27,.31), 'light glass': (.27,.43,.45),
        'metal': (.18,.22,.23), 'roof': (.22,.23,.22),
        'awning': (.2,.37,.3), 'warm window': (.52,.46,.3),
    }
    return {name: material(f'City {name}', color,
                           .24 if 'glass' in name else .8,
                           .3 if 'glass' in name or name == 'metal' else 0)
            for name, color in colors.items()}


def city_streets(palette):
    """Build four connected streets with unobstructed crossroads and sidewalks.

    Parameters:
        palette: Architectural materials by name.
    """
    mesh = CityMeshes('Street grid')
    mesh.box((0,0,-.43), (180,180,.5), palette['roof'])
    for axis in range(2):
        for sign in (-1,1):
            street = CityMeshes(f'Street {axis} {sign}', angle=axis*math.pi/2)
            spans = [(-80,80)] if axis == 0 else [(-80,-29),(-23,23),(29,80)]
            for start, end in spans:
                street.box(((start+end)/2,sign*26,-.12),
                           (end-start,6,.2), palette['asphalt'])
            for x in range(-76,77,4):
                if abs(abs(x)-26) > 4:
                    street.box((x,sign*26,-.012), (1.8,.085,.012), palette['markings'])
            for corner in (-26,26):
                for crossing in (-1,1):
                    for stripe in range(7):
                        street.box((corner+crossing*4.1,
                                    sign*26-2.25+stripe*.75,.001),
                                   (1.65,.35,.014), palette['markings'])
            for edge in (22.85,29.15):
                street.box((0,sign*edge,.025), (45.7,.3,.13), palette['curb'])
            street.box((0,sign*29.85,.015), (46,1.4,.11), palette['pavement'])
            street.finish()
    for x in (-1,1):
        for y in (-1,1):
            mesh.box((x*40,y*40,-.02), (22,22,.16), palette['pavement'])
    mesh.finish()


def city_building(name, origin, angle, width, depth, floors, style, palette):
    """Construct a varied street-front building with a shared party-wall footprint.

    Parameters:
        name: Editable building identifier.
        origin: XY center of the street-facing facade.
        angle: Local-to-world rotation in radians; local positive Y faces away from the street.
        width: Exact lot width, shared with neighboring buildings.
        depth: Building depth.
        floors: Number of upper floors above the shop level.
        style: Architectural variant from zero through four.
        palette: Architectural materials by name.
    """
    mesh = CityMeshes(name, origin, angle)
    height = 2.2 + floors*1.4
    facade = palette[('brick','ivory','slate','sandstone','rose')[style]]
    trim = palette['ivory'] if style != 2 else palette['metal']
    mesh.box((0,depth/2,height/2+.06), (width,depth,height), facade)
    mesh.box((0,depth/2,height+.14), (width,depth,.2), trim)
    mesh.box((0,depth/2,height+.26), (width-.45,depth-.45,.12), palette['roof'])
    columns = max(3, round(width/1.35))
    bay = (width-.6)/columns
    for column in range(columns):
        x = (column-(columns-1)/2)*bay
        mesh.box((x,-.026,1.05), (bay-.13,.055,1.65), palette['glass'])
        mesh.box((x,-.16,1.95), (bay-.08,.35,.18), palette['awning'] if style in (0,3) else trim)
    mesh.box((0,-.08,2.15), (width,.17,.2), trim)
    for floor in range(floors):
        z = 2.95 + floor*1.4
        for column in range(columns):
            x = (column-(columns-1)/2)*bay
            glazing = palette['light glass'] if (floor+column)%5 == 0 else palette['glass']
            if style == 2:
                mesh.box((x,-.05,z), (bay-.08,.11,1.32), glazing)
            else:
                mesh.box((x,-.033,z), (bay*.65,.07,.92), glazing)
                mesh.box((x,-.09,z-.5), (bay*.76,.2,.09), trim)
            if style in (1,4) and column%2 == 0:
                mesh.box((x,-.33,z-.57), (bay*.92,.7,.09), trim)
                mesh.box((x,-.65,z-.23), (bay*.87,.04,.55), palette['light glass'])
                mesh.box((x,-.65,z+.06), (bay*.92,.055,.055), palette['metal'])
                for side in (-1,1):
                    mesh.box((x+side*bay*.45,-.33,z-.23), (.04,.66,.59), palette['metal'])
        if style in (2,3):
            mesh.box((0,-.065,z+.68), (width,.14,.09), trim)
    for side in (-1,1):
        mesh.box((side*(width/2-.1),-.05,height/2), (.17,.13,height), trim)
        for floor in range(floors):
            for column in range(3):
                mesh.box((side*(width/2+.008),depth*(column+1)/4,2.95+floor*1.4),
                         (.012,.72,.9), palette['glass'])
    if style == 0:
        for step in range(3):
            mesh.box((0,.45,height+.3+step*.24), (width*(.8-step*.2),.5,.25), facade)
    elif style in (1,2):
        mesh.box((0,depth*.58,height+.95), (width*.65,depth*.6,1.5), facade)
        mesh.box((0,depth*.58,height+1.74), (width*.68,depth*.63,.12), trim)
    else:
        for side in (-1,1):
            mesh.box((side*(width/2-.13),depth/2,height+.45), (.22,depth,.6), facade)
        mesh.box((0,depth-.12,height+.45), (width,.22,.6), facade)
    mesh.box((width*.22,depth*.65,height+.65), (.7,1,.6), palette['metal'])
    mesh.finish()


def build_city():
    """Create four continuous mixed-use blocks and corner blocks separated by streets.

    Raises:
        AssertionError: If lot widths do not fill a street frontage exactly.
    """
    palette = city_palette()
    city_streets(palette)
    for side in range(4):
        angle = side*math.pi/2
        widths = [6,7,5,8,6,7,7]
        random.shuffle(widths)
        start = -23
        for index, width in enumerate(widths):
            center = start+width/2
            origin = (center*math.cos(angle)-30.5*math.sin(angle),
                      center*math.sin(angle)+30.5*math.cos(angle))
            style = (index+side*2)%5
            floors = [6,10,15,8,12][style]+random.randint(-1,1)
            city_building(f'Block {side+1} building {index+1}', origin, angle,
                          width, random.uniform(7,10), floors, style, palette)
            start += width
        assert start == 23, 'Street frontage must fill the block without gaps.'
    for x in (-1,1):
        for y in (-1,1):
            city_building(f'Corner {x} {y}', (x*38,y*30.5),
                          0 if y == 1 else math.pi, 15, 14,
                          11 if x == y else 16, 2 if x == y else 3, palette)
