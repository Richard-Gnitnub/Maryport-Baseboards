"""R13 interface repairs and off-machine checks. Dimensions in millimetres."""
from collections import defaultdict
from math import isfinite

# Independent of the assembly generator. These are the two backs of the retained
# cheek pair, measured on the mating Ø30 passage in the R12 review assembly.
EXITS = {'A': (2821.268522817, -1), 'B': (2845.268522817, 1)}
PANELS = ('Module_C1APerimeter04_1', 'Module_C2APerimeter01_1')
# Stock coordinates stay fixed. The C3 riser follows its rotated local frame.
RELOCATE = {'C2TrackRiser12': (-6., 13.),
            'C3TrackRiser13': (8*.0159669553052362 + 13*.9998725200435707,
                               8*.9998725200435707 - 13*.0159669553052362)}
# Tiny transverse gaps under five remaining rectangular feet. Distance along
# each foot from its original centre, measured from the R12 contact patches.
GROOVES = {'C1TrackRiser12': (40.86,), 'C1TrackRiser21': (-15.17, -4.56),
           'C2TrackRiser05': (68.50, 79.12), 'C3TrackRiser01': (182.97, 193.58),
           'C2TrackRiser11': (43.54,)}


def accept_wire(volumes):
    if set(volumes) != {'A', 'B'} or not all(0 <= v <= 1e-5 for v in volumes.values()):
        raise ValueError(f'Blocked or missing C1 exit {volumes}')


def accept_pilots(volumes):
    if len(volumes) != 126 or not all(0 <= v <= 1e-7 for v in volumes):
        raise ValueError('Missing or obstructed collar pilot')


def accept_feet(feet):
    if len(feet) != 107:
        raise ValueError('Missing riser')
    for name, sides in feet.items():
        if len(sides) != 2:
            raise ValueError(f'Missing contact plane on {name}')
        for area, supported, original in sides:
            if not (isfinite(original) and 0 < .945 * original <= area <= original + .08
                    and abs(area - supported) <= .08):
                raise ValueError(f'Riser contact loss {name} {sides}')


def accept_access(schedule):
    if len(schedule) != 386 or any(schedule.values()):
        raise ValueError('Missing or obstructed driver path')


def pilots(joints):
    return [j for j in joints if j['family'] == 'Collar pilot']


def wire_name(side):
    return 'Module_C1' + side + 'Web02_1'


def apply(doc, joints):
    import Part
    from FreeCAD import Vector as V
    for side, (exit_y, sign) in EXITS.items():
        obj = doc.getObject(wire_name(side))
        y = exit_y + sign * 25
        nose = Part.makeCylinder(16, 16, V(437, y, 1400), V(1, 0, 0))
        mouth = Part.makeBox(16, 26, 32, V(437, min(y, exit_y - sign), 1384))
        obj.Shape = obj.Shape.cut(nose.fuse(mouth).removeSplitter()).removeSplitter()
    selected = [j for j in pilots(joints) if j['receiving_feature'] in PANELS
                and j['inward_xyz'] == [1., 0., 0.]]
    if len(selected) != 6:
        raise ValueError(f'Expected six curved entrances, got {len(selected)}')
    for j in selected:
        obj = doc.getObject(j['receiving_feature'])
        d, p = V(*j['inward_xyz']), V(*j['entry_xyz_mm'])
        # Extend the same Ø2 wall outwards. Leave the original tip untouched.
        obj.Shape = obj.Shape.cut(Part.makeCylinder(1, 1.1, p - d*.6, d)).removeSplitter()
    for name, (dx, dy) in RELOCATE.items():
        obj = doc.getObject(name)
        obj.Placement.Base = obj.Placement.Base + V(dx, dy, 0)
    for name, stations in GROOVES.items():
        obj = doc.getObject(name)
        centre = obj.Shape.BoundBox.Center
        for offset in stations:
            p, d = (V(centre.x + offset, centre.y - 8, 1448.515), V(0, 1, 0)) if name in ('C3TrackRiser01', 'C2TrackRiser11') else (
                V(centre.x - 8, centre.y + offset, 1448.515), V(1, 0, 0))
            obj.Shape = obj.Shape.cut(Part.makeCylinder(1.5875, 16, p, d)).removeSplitter()
    # Keep the C2B support on its own side of the seam. This edge-face pocket
    # clears the existing Ø6.2 seat and requires an additional finishing setup.
    riser = doc.getObject('C2TrackRiser11')
    riser.Shape = riser.Shape.cut(Part.makeCylinder(3.5, 1.5, V(437.498, 628.6233119, 1449)))
    doc.recompute()


def physical(doc):
    return {o.Name: o for o in doc.Objects if o.TypeId == 'Part::Feature'
            and o.Role not in ('Reference', 'Door sweep')}


def wire(doc):
    """Drive a continuous nearly full-diameter gauge through both cheeks and exits."""
    import Part
    from FreeCAD import Vector as V
    rows = {}
    for side, sign in (('A', -1.), ('B', 1.)):
        gauge = Part.makeCylinder(14.999, 37, V(432.269663565, 2833.268522817, 1400), V(0, sign, 0))
        rows[side] = sum(abs(o.Shape.common(gauge).Volume) for o in physical(doc).values()
                         if gauge.BoundBox.intersect(o.Shape.BoundBox))
    return rows


def entries(doc, joints):
    import Part
    from FreeCAD import Vector as V
    rows = {}
    for joint in pilots(joints):
        p, d = V(*joint['entry_xyz_mm']), V(*joint['inward_xyz'])
        tool = Part.makeCylinder(.999, .8, p - d*.4, d)
        shape = doc.getObject(joint['receiving_feature']).Shape
        rows[joint['joint_id']] = abs(shape.common(tool).Volume)
    return rows


def bearing(doc, previous=None):
    """Intersect actual co-planar faces. Do not count neighbouring holes as support."""
    import Part
    faces = defaultdict(lambda: defaultdict(list))
    bodies = physical(doc)
    for name, obj in bodies.items():
        for face in obj.Shape.Faces:
            b = face.BoundBox
            if b.ZLength > 1e-5 or not isinstance(face.Surface, Part.Plane):
                continue
            z = round(b.ZMin)
            if abs(b.ZMin - z) < 1e-5 and z in (1438, 1450, 1488):
                faces[z, 1 if face.normalAt(0, 0).z > 0 else -1][name].append((b, face))

    def contact(name, z, direction):
        own = faces[z, direction][name]
        area = sum(f.Area for _, f in own)
        parts = defaultdict(float)
        for b, f in own:
            for other, patches in faces[z, -direction].items():
                for c, g in patches:
                    if (min(b.XMax, c.XMax) - max(b.XMin, c.XMin) > 1e-6 and
                            min(b.YMax, c.YMax) - max(b.YMin, c.YMin) > 1e-6):
                        portion = f.common(g).Area
                        if portion > 1e-6:
                            parts[other] += portion
        return area, sum(parts.values()), parts

    feet, beds, legs = {}, {}, {}
    for name, obj in bodies.items():
        if obj.Role == 'Raised track-bed riser':
            feet[name] = []
            for i, plane in enumerate(((1450, -1), (1488, 1))):
                area, covered, parts = contact(name, *plane)
                total = previous[name][i][0] if previous else area
                feet[name].append((area, covered, total))
                if i == 1:
                    for bed, amount in parts.items():
                        if amount > .08 and bodies[bed].Role == 'Raised track bed':
                            beds.setdefault(bed, []).append(name)
        elif obj.Role == '4040 leg':
            area, supported, _ = contact(name, 1438, 1)
            legs[name] = area - supported
            if area <= 0 or abs(area - supported) > .08:
                raise ValueError(f'Unsupported leg {name}')
    if len(beds) != 14 or min(map(len, beds.values())) < 2 or len(legs) != 22:
        raise ValueError('Missing bed support or leg')
    return dict(feet=feet, beds=beds, legs=legs)


def assembly_order(doc, joints):
    """Local frame first, before adjacent modules, hardware, legs and trackwork."""
    from verify_all_shallow import GROUPS, FRAME_ROLES
    import Part
    from FreeCAD import Vector as V
    owners = {o.Name: name for name in GROUPS for o in doc.getObject(name).Group
              if getattr(o, 'Role', None) in FRAME_ROLES}
    solids = {k: (v.Shape.BoundBox, v.Shape) for k, v in physical(doc).items()}
    stages, late, groups = {}, {}, {}
    for j in joints:
        if 'driver_access_mm' not in j:
            continue
        key = j['joint_id']
        group = owners[j['clearance_feature']]
        if owners[j['receiving_feature']] != group or j['driver_access_mm'] != 45.:
            raise ValueError(f'{key} cannot be installed as scheduled')
        groups[key] = group
        p = V(*j['entry_xyz_mm'])
        driver = Part.makeCylinder(4, 45, p, -V(*j['inward_xyz']))
        late[key] = [name for name, (bounds, shape) in solids.items()
                     if driver.BoundBox.intersect(bounds) and abs(shape.common(driver).Volume) > 1e-5]
        stages[key] = [name for name in late[key] if owners.get(name) == group]
    return dict(module=groups, before_joining=stages, final=late)


def verify(doc, joints, before):
    wire_volumes = wire(doc)
    accept_wire(wire_volumes)
    entrances = entries(doc, joints)
    accept_pilots(entrances.values())
    contacts = bearing(doc, before)
    accept_feet(contacts['feet'])
    access = assembly_order(doc, joints)
    accept_access(access['before_joining'])
    return dict(wiring_mm3=wire_volumes, entries_mm3=entrances, contacts=contacts, access=access)
