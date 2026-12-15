"""Construct the replacement blanks and display-only wiring paths in FreeCAD 1.1.4."""
import math
import FreeCAD as App
import Part

from . import plan
from .plan import require

V = App.Vector
CHEEKS = set(sum(plan.CHEEKS.values(), ()))


def openings(shape):
    for f in shape.Faces:
        cyl = f.Surface
        if not isinstance(cyl, Part.Cylinder) or cyl.Radius < 14.9:
            continue
        u, v, a, b = f.ParameterRange
        if v-u > 6.28 and b-a > 11.99:
            yield cyl.Center + cyl.Axis*((a+b)/2), cyl.Axis, cyl.Radius, b-a, f


def blank(key, shape):
    """For new cheeks only, derive the blank before wiring, never patch finished timber."""
    if key not in CHEEKS:
        return shape.copy()
    old = list(openings(shape))
    require(len(old) == 2, f'{key} missing original holes')
    new = shape.copy()
    for c, d, r, length, _ in old:
        require(abs(r-15) < 1e-7 and abs(length-12) < 1e-6, f'{key} original hole changed')
        new = new.fuse(Part.makeCylinder(r, length, c-d*(length/2), d)).removeSplitter()
    require(abs(new.Volume-shape.Volume-2*math.pi*225*12) < .001 and not list(openings(new)),
            f'{key} cannot reproduce cheek blank')
    return new


def cut(shape, feature):
    n, c = V(*feature['normal']), V(*feature['centre'])
    r = feature['diameter']/2
    new = shape.cut(Part.makeCylinder(r, 16, c-n*8, n))
    require(abs(shape.Volume-new.Volume-math.pi*r*r*12) < .001 and
            len(new.Solids) == 1 and new.isValid(), f'Incomplete stock at {feature}')
    return new


def revised(key, original, features):
    new = blank(key, original)
    for spec in features:
        new = cut(new, spec)
    return new


def guide(path):
    points = [V(x, y, plan.Z) for x, y in path]
    pieces = [Part.makeCylinder(8, (b-a).Length, a, b-a) for a, b in zip(points, points[1:])]
    pieces.extend(Part.makeSphere(8, p) for p in points[1:-1])
    result = pieces[0]
    for piece in pieces[1:]:
        result = result.fuse(piece)
    require(result.isValid(), 'Invalid guide')
    return result


def build(doc):
    require(len(doc.Objects) == 624, 'R13 inventory mismatch')
    panels = plan.stock()
    for key, rows in plan.schedule().items():
        obj = doc.getObject(panels[key]['cad_object'])
        obj.Shape = revised(key, obj.Shape, rows)
    group = doc.addObject('App::DocumentObjectGroup', 'WiringGuides')
    group.Label = 'R14 wiring paths · display only · Space to hide'
    for name, path in plan.routes().items():
        obj = doc.addObject('Part::Feature', 'WiringGuide')
        obj.Label = name + ' · Ø16 display'
        obj.addProperty('App::PropertyString', 'Role', 'Study')
        obj.Role = 'Reference'
        obj.Shape = guide(path)
        group.addObject(obj)
    doc.Label = 'Maryport | R14 | Wiring review'
    doc.Comment = 'Review only. Proposed wiring patterns on R13. No manufacturing release.'
    doc.recompute()


def export(doc, directory):
    directory.mkdir()
    panels = plan.stock()
    for key in plan.schedule():
        panel = panels[key]
        m = App.Matrix(*sum(panel['rigid_transform'], []))
        require(abs(m.determinant()-1) < 1e-9, f'{key} non-rigid transformation')
        solid = doc.getObject(panel['cad_object']).Shape.copy()
        solid.transformShape(m)
        path = directory / (key + '.brep')
        solid.exportBrep(str(path))
        saved = Part.read(str(path))
        require(saved.isValid() and len(saved.Solids) == 1 and abs(saved.Volume-solid.Volume) < .002,
                f'{key} sheet transform failed')
