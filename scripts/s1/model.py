"""S1 only, local design trial, dimensions in mm. Use the isolated replay launcher."""

import math

import FreeCAD as App
import Part
from r14.plan import require

V = App.Vector
UP = V(0, 0, 1)
AXES = {
    "Frame_S1Web02": (1558 + 1 / 3, "09B-03", "round"),
    "Frame_S1Web03": (1781 + 2 / 3, "01C-02", "angle"),
}
FORMERS = {"Frame_S1UpperFormer": (1438.0, -1), "Frame_S1LowerFormer": (1350.0, 1)}
FACING = "Frame_S1Perimeter01"
EDGE = 411.5
TRIM = 2.0
GAP = 0.15
PITCH = 40.0
R = 3.175 / 2
POINT = 1 / math.tan(math.radians(59))


def clean(s, label):
    sh = s.removeSplitter()
    require(sh.isValid() and len(sh.Solids) == 1, "Bad shape " + label)
    return sh.Solids[0]


def old_edge(shape, z, ye, hi):
    # Retain each short original chord. Meet that chord exactly at the tangent.
    matches = []
    for edge in shape.Edges:
        b = edge.BoundBox
        if (
            b.YMin < ye < b.YMax
            and b.YLength > 5
            and hi - 16 < b.XMin
            and b.XMax < hi
            and b.ZLength < 1e-6
            and abs(b.ZMin - z) < 1e-6
        ):
            p, q = [v.Point for v in edge.Vertexes]
            m = (q.x - p.x) / (q.y - p.y)
            matches.append((p.x + (ye - p.y) * m, m))
    require(len(matches) == 1, "Original chord " + str((ye, matches)))
    return matches[0]


def fillet(p, q, t, r):
    a, b = p - q, t - q
    a.normalize()
    b.normalize()
    theta = a.getAngle(b) / 2
    length = r / math.tan(theta)
    u, v = q + a * length, q + b * length
    mid = a + b
    mid.normalize()
    return u, Part.Arc(u, q + mid * (r / math.sin(theta) - r), v).toShape(), v


def biarc(p, q, t, u):
    # Equal tangent distances meet at a common tangent. Both walls are cylinders.
    u.normalize()
    v = q - p
    c = v.dot(v)
    b = 2 * v.dot(t + u)
    a = 2 * (1 - t.dot(u))
    d = 2 * c / (b + math.sqrt(b * b + 4 * a * c))
    m = (p + q + (t - u) * d) * 0.5

    def arc(start, tan, end):
        chord = end - start
        n = UP.cross(tan)
        centre = start + n * (chord.dot(chord) / (2 * n.dot(chord)))
        radius = (centre - start).Length
        bis = (start + end) * 0.5 - centre
        bis.normalize()
        return Part.Arc(start, centre + bis * radius, end).toShape()

    e, f = arc(p, t, m), arc(q, -u, m)
    f.reverse()
    return [e, f]


def pad(s, z, y, style):
    # Replace only the inner margin, stopping short of the old finger slot.
    stop = 462.0 if z > 1400 else 439.0
    width = 69.0 if style == "round" else 60.0
    height = 16.0
    flanks = []
    for sign in (-1, 1):
        ye = y + sign * width
        xe, slope = old_edge(s, z, ye, stop)
        p = V(EDGE, y + sign * height, z)
        q = V(xe, ye, z)
        if style == "round":
            flanks.append((p, biarc(p, q, V(0, sign, 0), V(slope * sign, sign, 0)), q))
        else:
            # Straight diagonal with radius 4 transitions at both ends.
            joint = V(xe - sign * 8 * slope, ye - sign * 8, z)
            u, first, v = fillet(V(EDGE, y, z), p, joint, 4.0)
            w, second, t = fillet(p, joint, q, 4.0)
            flanks.append((u, [first, Part.makeLine(v, w), second, Part.makeLine(t, q)], q))
    (a, f1, b), (c, f2, d) = flanks
    left, right = V(stop, b.y, z), V(stop, d.y, z)
    edges = [
        Part.makeLine(a, c),
        *f2,
        Part.makeLine(d, right),
        Part.makeLine(right, left),
        Part.makeLine(left, b),
    ]
    for edge in reversed(f1):
        edge.reverse()
        edges.append(edge)
    outline = Part.Wire(edges)
    require(outline.isClosed() and outline.isValid(), "Incorrect pad wire")
    patch = Part.Face(outline).extrude(UP * 12)
    removal = Part.makeBox(stop - 387, 2 * width, 14, V(387, y - width, z - 1))
    return clean(s.cut(removal, 1e-6).fuse(patch, 1e-6), "added shoulder")


def socket(old, z, end, y):
    # Transfer the reviewed dogbone profile, including the original corner reliefs.
    blank = Part.makeBox(16, 16, 10, V(end - 18, y - 8, z + 1))
    void = clean(blank.cut(old, 1e-6), "socket copy")
    require(12.2 < void.BoundBox.XLength < 16 and 12.2 < void.BoundBox.YLength < 16, "Slot profile")
    (face,) = [
        f for f in void.Faces if f.BoundBox.ZLength < 1e-6 and abs(f.BoundBox.ZMin - z - 1) < 1e-6
    ]
    tool = face.extrude(UP * 14)
    tool.translate(V(-PITCH, 0, -2))
    return tool


def bore(x, y, z, sign):
    p = V(x, y, z + (12 if sign < 0 else 0))
    n = UP * sign
    cut = Part.makeCylinder(1.75, 14, p - n, n).fuse(Part.makeCone(3.1, 1.75, 1.35, p, n))
    pilot = Part.makeCylinder(1.0, 15.0 - POINT, p + n * 11, n).fuse(
        Part.makeCone(1.0, 0.0, POINT, p + n * (26.0 - POINT), n)
    )
    return cut, pilot


def make_web(old, y, end):
    # Top and bottom use the same inner finger. Preserve the original outboard finger.
    v = old.cut(Part.makeBox(4, 16, 104, V(end - TRIM, y - 8, 1348)))
    inside = end - 10 - PITCH
    a, b = inside - 6, inside + 6
    start = EDGE - GAP
    for z, sign in FORMERS.values():
        # Replace a band within the original 100 mm stock envelope, then cut reliefs.
        strip = Part.makeBox(end - 17 - start, 16, 13, V(start, y - 8, z - (1 if sign == 1 else 0)))
        v = v.cut(strip, 1e-6).fuse(Part.makeBox(12, 12, 12, V(a, y - 6, z)), 1e-6)
        surface = z + (12 if sign > 0 else 0)
        for x in (start + R, a - R, b + R, end - 16 - R):
            v = v.cut(Part.makeCylinder(R, 16, V(x, y - 8, surface), V(0, 1, 0)), 1e-6)
        _, pilot = bore(end - 10 - PITCH / 2, y, z, sign)
        v = v.cut(pilot, 1e-6)
    return clean(v, "web")


def assemble(doc):
    require(len(doc.Objects) == 652, "R15 object count")
    before = {k: doc.getObject(k).Shape.copy() for k in [*AXES, *FORMERS]}
    for key, (y, part, style) in AXES.items():
        end = before[key].BoundBox.XMax
        require(abs(end - 481.5966) < 0.001, part)
        doc.getObject(key).Shape = make_web(before[key], y, end)
    for key, (z, sign) in FORMERS.items():
        shape = before[key]
        for web, (y, part, style) in AXES.items():
            end = before[web].BoundBox.XMax
            shape = pad(shape, z, y, style)
            tool = socket(before[key], z, end, y)
            cut, _ = bore(end - 10 - PITCH / 2, y, z, sign)
            shape = clean(shape.cut(tool, 1e-6).cut(cut, 1e-6), "former " + key)
        doc.getObject(key).Shape = shape
    doc.recompute()
    doc.Label = "Maryport · S1 perimeter trial"
    doc.Comment = "One curved perimeter with a rounded and an angled transition. Geometric review only."
    return before
