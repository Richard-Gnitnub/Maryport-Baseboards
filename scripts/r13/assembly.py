"""Build, reopen and independently inspect the R13 corrective review assembly."""
import hashlib
import json
from pathlib import Path
import os
import sys

import FreeCAD as App
import Part

HERE = Path(__file__).resolve().parent
WORK = Path.cwd()
OUT = Path(os.environ['R13_RESULTS'])
TARGET = OUT / 'Maryport_R13_Corrective_Review.FCStd'
ORIGINAL = WORK / 'Maryport_R12_Closed_Perimeters_Review.FCStd'
HOLES = WORK / 'Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json'
sys.path[:0] = [str(HERE)] + [str(WORK / name) for name in ('wheel', 'Source', 'maryport-baseboard-regression')]
import shapely
import verify_all_shallow
import verify_perimeters
import finishing
import interfaces
import mount
import web


def require(condition, message):
    if not condition:
        raise ValueError(message)


def report(name, data):
    with (OUT / name).open('x') as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print('Recorded', name, flush=True)


def rejected(check, *args):
    try:
        check(*args)
    except ValueError as error:
        expected = {
            web.verify: 'missing or damaged through relief',
            interfaces.accept_wire: 'Blocked or missing C1 exit',
            interfaces.accept_pilots: 'Missing or obstructed collar pilot',
            interfaces.accept_feet: 'Riser contact loss',
            interfaces.accept_access: 'Missing or obstructed driver path',
        }
        if expected[check] not in str(error):
            raise
        return
    raise ValueError(f'{check.__name__} accepted a defective control')


def solve(path, expected):
    doc = App.openDocument(str(path))
    for o in doc.Objects:
        if o.TypeId == 'Part::Feature':
            o.touch()
    doc.recompute()
    require(len(doc.Objects) == expected and all('Invalid' not in o.State for o in doc.Objects),
            f'Native load or recomputation failed for {path.name}')
    return doc


def identity(doc):
    parts = {}
    for o in doc.Objects:
        if o.TypeId == 'Part::Feature':
            require(o.Placement.isSame(o.getGlobalPlacement(), 1e-7), f'Nested placement on {o.Name}')
            shape = o.Shape.exportBrepToString().encode()
            parts[o.Name] = (o.Role, hashlib.sha256(shape).hexdigest())
        else:
            parts[o.Name] = (o.TypeId, sorted(child.Name for child in getattr(o, 'Group', ())))
    return parts


def export(doc, before=False):
    directory = OUT / 'breps'
    if before:
        directory /= 'pre_relief'
    directory.mkdir(parents=True, exist_ok=True)
    for p in json.loads(web.ALIGNMENT.read_bytes())['parts']:
        key, name = p['part_id'], p['cad_object']
        if key not in web.WEBS and (before or name not in interfaces.GROOVES):
            continue
        s = doc.getObject(name).Shape.copy()
        m = App.Matrix(*sum(p['rigid_transform'], []))
        require(abs(m.determinant() - 1) < 1e-9, f'Non-rigid blank placement on {key}')
        s.transformShape(m)
        path = directory / (key + '.brep')
        s.exportBrep(str(path))
        saved = Part.read(str(path))
        require(saved.isValid() and len(saved.Solids) == 1 and abs(saved.Volume - s.Volume) < .002,
                f'Cannot round-trip {key}')


def build():
    doc = solve(ORIGINAL, 599)
    joints = json.loads(HOLES.read_bytes())['joints']
    interfaces.apply(doc, joints)
    export(doc, before=True)
    web.apply(doc)
    mount.apply(doc)
    doc.recompute()
    doc.saveAs(str(WORK / 'rebuild.FCStd'))
    App.closeDocument(doc.Name)
    rebuilt = solve(WORK / 'rebuild.FCStd', 624)
    signatures = identity(rebuilt)
    App.closeDocument(rebuilt.Name)
    candidate = solve(TARGET, 624)
    actual = identity(candidate)
    different = sorted(k for k in signatures.keys() | actual.keys() if signatures.get(k) != actual.get(k))
    require(not different, f'Delivered assembly differs from fresh construction on {different[:12]}')
    require(len(interfaces.physical(candidate)) == 338, 'Unexpected material inventory')
    export(candidate)
    report('rebuild.json', {'status': 'PASS', 'objects': len(actual), 'physical': 338,
                            'comparison': 'Recomputed BRep SHA-256, role and group membership',
                            'identity': actual})
    App.closeDocument(candidate.Name)


def inspect():
    joints = json.loads(HOLES.read_bytes())['joints']
    old = solve(ORIGINAL, 599)
    rejected(web.verify, old)
    lost = interfaces.wire(old)
    require(min(lost.values()) > 3900, 'Expected the original masked exits')
    rejected(interfaces.accept_wire, lost)
    lips = interfaces.entries(old, joints)
    residuals = {k: v for k, v in lips.items() if v > 1e-7}
    expected = {f'Collar Frame_{leg} wing 2 at {h} mm'
                for leg in ('C1Leg02', 'C2Leg04') for h in (14, 32, 50)}
    require(set(residuals) == expected, 'Unexpected original pilot findings')
    rejected(interfaces.accept_pilots, lips.values())
    old_feet = interfaces.bearing(old)['feet']
    failures = {k for k, sides in old_feet.items() if any(abs(a-b) > .08 for a, b, _ in sides)}
    require(failures == interfaces.GROOVES.keys() | interfaces.RELOCATE.keys(), 'R12 bearing findings differ')
    rejected(interfaces.accept_feet, old_feet)

    doc = solve(TARGET, 624)
    interfaces_result = interfaces.verify(doc, joints, old_feet)
    late = interfaces_result['access']['final']
    blocked = sorted(k for k, v in late.items() if v)
    require(len(blocked) == 36 and hashlib.sha256('\n'.join(blocked).encode()).hexdigest()
            == 'd054d05d600f97a0f34a67c981626e775ff8991d07f304aafdd931f782f04c18',
            'Expected all 36 independently identified late driver obstructions')
    rejected(interfaces.accept_access, late)
    report('interfaces.json', interfaces_result)
    result = dict(mounts=mount.verify(doc), mount_controls=mount.controls(doc),
                  webs=web.verify(doc), finishing=finishing.run(OUT / 'finishing', doc))
    # Deliberately damage isolated copies of the candidate. Probe original defects
    # independently of the construction equations and require every rejection.
    obj = doc.getObject(interfaces.wire_name('A'))
    saved = obj.Shape
    obj.Shape = saved.fuse(Part.makeBox(12, 2, 12, App.Vector(439, 2808, 1394)))
    rejected(interfaces.accept_wire, interfaces.wire(doc))
    obj.Shape = saved
    joint = next(j for j in joints if j['joint_id'] in expected)
    obj = doc.getObject(joint['receiving_feature'])
    saved = obj.Shape
    obj.Shape = saved.fuse(Part.makeCylinder(1.05, .03, App.Vector(*joint['entry_xyz_mm']), App.Vector(1, 0, 0)))
    rejected(interfaces.accept_pilots, interfaces.entries(doc, joints).values())
    obj.Shape = saved
    obj = doc.getObject('C2TrackRiser11')
    saved = obj.Shape
    obj.Placement.Base = obj.Placement.Base + App.Vector(0, 0, .2)
    rejected(interfaces.accept_feet, interfaces.bearing(doc, old_feet)['feet'])
    obj.Shape = saved
    row = next(iter(web.plan().values()))
    obj = doc.getObject(web.WEBS[row['part']]['cad_object'])
    axis = App.Vector(*web.WEBS[row['part']]['stock_normal'])
    obj.Shape = obj.Shape.cut(Part.makeCylinder(2, 16, App.Vector(*row['centre']) - 8 * axis, axis))
    rejected(web.verify, doc)
    App.closeDocument(doc.Name)
    App.closeDocument(old.Name)
    result.update(status='PASS', manufacturing='BLOCKED', obstructed_if_assembled=blocked,
                  r12_pilot_residuals_mm3=residuals, r12_obstructed_mm3=lost,
                  r12_unsupported_feet=sorted(failures),
                  rejected=['wire_bridge', 'pilot_lip', 'raised_foot', 'oversize_relief', 'late_installation'])
    report('corrections.json', result)


def whole():
    doc = solve(TARGET, 624)
    perimeter = verify_perimeters.verify(doc, WORK)
    report('perimeter.json', perimeter)
    require(perimeter['passed'] and perimeter['layers_checked'] == 24, 'Perimeter regression')
    App.closeDocument(doc.Name)
    assembly = verify_all_shallow.regression(TARGET, HOLES, WORK, diagnostic=False)
    report('assembly.json', assembly)
    require(assembly['passed'] and assembly['checks']['solid_clashes']['part_solids_checked'] == 338,
            f"Whole assembly regression {assembly['failures'][:10]}")


if __name__ == '__main__':
    require(__debug__ and ('.'.join(App.Version()[:3]), Part.OCC_VERSION, shapely.__version__)
            == ('1.1.4', '7.8.1', '2.1.2'), 'Unqualified assembly runtime')
    {'build': build, 'inspect': inspect, 'whole': whole}[os.environ['R13_STAGE']]()
