"""Square C3 rear tabs and their four seats in the frame of the skew cheeks."""

import FreeCAD as App
import Part

V = App.Vector
GAP = 0.012
EPS = 1e-5
# The common 76 mm rear body end is the datum. Round the largest setback
# in each pair up to the next millimetre as on the opposite (item 5) end.
LEVELS = (("Upper", 1438, 36, 23), ("Lower", 1350, 60, 47))


def need(condition, why):
    if not condition:
        raise ValueError(why)


def datum(a, b):
    # Retained rear, centre section, local +t points into the body.
    common = [
        p.Point
        for p in a.Vertexes
        if p.Point.y < 20
        and abs(p.Point.z - 1362) < EPS
        and any((p.Point - q.Point).Length < EPS for q in b.Vertexes)
    ]
    need(len(common) == 1, "C3 rear datum")
    origin = common[0]
    origin.z = 0
    faces = [
        f
        for f in a.Faces
        if abs(f.Area - 12 * 76) < EPS
        and f.CenterOfMass.y < 20
        and isinstance(f.Surface, Part.Plane)
    ]
    need(len(faces) == 1, "C3 rear face")
    t = -faces[0].normalAt(0, 0)
    need(abs(t.y - 0.99987252) < EPS and abs(t.z) < EPS, "C3 axis")
    return origin, t


def wedge(points, origin, t, stop):
    a, b = sorted(points, key=lambda p: p.x)

    def lift(p):
        delta = stop - (p - origin).dot(t)
        need(0.7 < delta < 1.25, "Unexpected C3 thickness change")
        return p + t * delta

    profile = Part.makePolygon([a, b, lift(b), lift(a), a])
    return Part.Face(profile).extrude(V(0, 0, 12))


def stations(shape, z, y):
    pts = [
        v.Point
        for v in shape.Vertexes
        if abs(v.Point.z - z) < EPS
        and abs(v.Point.y - y) < EPS
        and 2180 < v.Point.x < 2210
    ]
    need(len(pts) == 2 and 11.99 < (pts[0] - pts[1]).Length < 12.02, "Expected C3 seat")
    return pts


def modify(base, tool, addition, name):
    out = base.fuse(tool) if addition else base.cut(tool)
    need(len(out.Solids) == 1 and out.isValid(), "C3 solid " + name)
    result = out.Solids[0]
    # Measure the actual change in stock. Whole-solid integrals over the
    # original long curved surfaces have larger integration errors.
    big, small = (result, base) if addition else (base, result)
    delta = big.cut(small)
    need(
        not small.cut(big).Solids
        and len(delta.Solids) == 1
        and abs(delta.Volume - tool.Volume) < EPS,
        "C3 stock " + name,
    )
    need(
        not delta.cut(tool).Solids and not tool.cut(delta).Solids,
        "C3 change location " + name,
    )
    return result


def changes(doc):
    names = ["Module_C3" + side for side in "AB"]
    origin, t = datum(*(doc.getObject(key + "MatingCheek").Shape for key in names))
    result = {}
    for key in names:
        name = key + "MatingCheek"
        shape = doc.getObject(name).Shape.copy()
        for layer, z, y, d in LEVELS:
            f = key + layer + "Former"
            former = doc.getObject(f).Shape.copy()
            trim = wedge(stations(shape, z, y), origin, t, d)
            add = wedge(stations(former, z, y - GAP), origin, t, d - GAP)
            shape = modify(shape, trim, False, name)
            result[f] = modify(former, add, True, f)
        result[name] = shape
    return result
