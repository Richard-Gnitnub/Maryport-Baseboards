"""Build flush plates and modify six R14 webs. Run only in the assembly runtime."""
import math
import FreeCAD as App
import Part

from . import design as d
from .design import require

V = App.Vector
UP = V(0, 0, 1)
R = d.CUTTER / 2


def valid(shape, label):
    require(len(shape.Solids) == 1 and shape.isValid(), 'Invalid solid '+label)
    return shape.Solids[0]


def slots():
    """Cut one arm of the centre cross and one open notch through the opposite end of the seat."""
    inner, outer = d.SEAT
    w = 6 + d.SLOT_ALLOWANCE
    a, b = inner+d.SLOT_ALLOWANCE, outer-d.SLOT_ALLOWANCE
    middle = Part.makeBox(a+1, 2*w, d.THICK+2, V(-1, -w, -1))
    end = Part.makeBox(d.HALF_SPAN-b+2, 2*w, d.THICK+2, V(b, -w, -1))
    for y in (-w, w):
        middle = middle.fuse(Part.makeCylinder(R, d.THICK+2, V(a-R, y, -1)))
        end = end.fuse(Part.makeCylinder(R, d.THICK+2, V(b+R, y, -1)))
    return Part.makeCompound([middle.removeSplitter(), end.removeSplitter()])


def plate():
    r = d.HALF_SPAN
    outline = [V(x, y, 0) for x, y in [(r, 0), (0, r), (-r, 0), (0, -r), (r, 0)]]
    shape = Part.Face(Part.makePolygon(outline)).extrude(UP*d.THICK)
    cutter = slots()
    for i, (u, v) in enumerate(d.DIRECTIONS.values()):
        tool = cutter.copy()
        tool.rotate(V(), UP, 90*i)
        p = V(u*d.STATION, v*d.STATION, 0)
        radius = d.THROUGH/2
        shape = shape.cut(tool)
        shape = shape.cut(Part.makeCylinder(radius, d.THICK+2, p-UP))
        shape = shape.cut(Part.makeCone(d.HEAD/2, radius, d.HEAD/2-radius, p))
    return valid(shape.removeSplitter(), 'gusset')


def recess():
    """Leave the crossing and outer webs continuous. Only the two seat bands are milled."""
    a, b = d.SEAT
    tool = Part.makeBox(b-a, 16, d.THICK+1, V(a, -8, -1))
    for x in (a+R, b-R):
        relief = Part.makeCylinder(R, 16, V(x, -8, d.THICK), V(0, 1, 0))
        tool = tool.fuse(relief)
    tool = tool.removeSplitter()
    other = tool.copy()
    other.rotate(V(), UP, 180)
    return Part.makeCompound([tool, other])


def pilot(p):
    r = d.PILOT/2
    cone = r/math.tan(math.radians(d.POINT/2))
    drill = Part.makeCylinder(r, d.PILOT_DEPTH-cone+1, p-UP)
    return drill.fuse(Part.makeCone(r, 0, cone, p+UP*(d.PILOT_DEPTH-cone)))


def web(shape, centre, along_y):
    tool = recess()
    if along_y:
        tool.rotate(V(), UP, 90)
    tool.translate(centre)
    revised = shape.cut(tool)
    axis = V(0, 1, 0) if along_y else V(1, 0, 0)
    for s in (-1, 1):
        cut = pilot(centre+axis*(s*d.STATION)+UP*d.THICK)
        revised = revised.cut(cut)
    return valid(revised.removeSplitter(), 'recessed web')


def build(doc):
    require(len(doc.Objects) == 648, 'Expected R14 source')
    group = doc.addObject('App::DocumentObjectGroup', 'R15Gussets')
    group.Label = 'R15 · Flush internal gussets · underside'
    names = d.webs()
    master = plate()
    for site, (x, y, a, b) in d.SITES.items():
        centre = V(x, y, d.Z)
        for key in (a, b):
            obj = doc.getObject(names[key])
            require(obj.Role == 'Half-lapped grid', 'Unexpected panel '+key)
            obj.Shape = web(obj.Shape, centre, key == a)
        solid = master.copy()
        solid.translate(centre)
        obj = doc.addObject('Part::Feature', 'Gusset'+site)
        obj.Label = site+' · '+a+' × '+b+' · 6 mm flush gusset'
        obj.Shape = solid
        for key, value in [('Role', 'Internal gusset'), ('Site', site), ('WebPair', a+' / '+b)]:
            obj.addProperty('App::PropertyString', key, 'Joint')
            setattr(obj, key, value)
        group.addObject(obj)
    doc.Label = 'Maryport | R15 | Internal gussets'
    doc.Comment = 'Engineering review only. Check fixings, stock and workholding before release.'
    doc.recompute()
    require(len(doc.Objects) == 652, 'Incorrect inventory')


def export(doc, originals, folder):
    folder.mkdir()
    for key, name in d.webs().items():
        originals[name].exportBrep(str(folder/(key+'-R14.brep')))
        doc.getObject(name).Shape.exportBrep(str(folder/(key+'.brep')))
    for site in d.SITES:
        doc.getObject('Gusset'+site).Shape.exportBrep(str(folder/(site+'.brep')))
