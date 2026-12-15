"""S1 only. FreeCAD construction from the reviewed pre-fascia frame, in mm."""

import math

import Part
from r14.plan import require
from s1.model import AXES, FACING, FORMERS, UP, V, biarc, clean

CHEEKS = {"Frame_S1JoinS1_C2": (1335, 1347), "Frame_S1JoinC1_S1": (2005, 1993)}
# Restore each cheek independently. Keep the rear edge and rear joinery.
END_STOCK = 469.0
# Outboard of all retained finger reliefs. Inboard of both obsolete E seats per layer.
RIM = 479.4
MID_Y = 1670.0
MID_X = 480.5
BLEND = 125.0
SETBACK = 2.0


def tip(shape, y):
    pts = [
        v.Point.x
        for v in shape.Vertexes
        if abs(v.Point.y - y) < 1.0e-5 and v.Point.x > 500
    ]
    require(
        len(pts) >= 2 and max(pts) - min(pts) < 1.0e-5 and 502 < min(pts) < 504,
        "Cheek front registration",
    )
    return max(pts)


def restore(s, outer, inner):
    x0, x1 = tip(s, outer), tip(s, inner)
    p = V(END_STOCK, outer, 1350)
    section = Part.makePolygon(
        [p, V(x0, outer, 1350), V(x1, inner, 1350), V(END_STOCK, inner, 1350), p]
    )
    blank = Part.Face(section).extrude(UP * 100)
    tool = Part.makeBox(50, 14, 102, V(END_STOCK, min(inner, outer) - 1, 1349))
    return clean(s.cut(tool, 1.0e-6).fuse(blank, 1.0e-6), "cheek tip"), (
        x1,
        inner,
        (x1 - x0) / (inner - outer),
    )


def radius(webs, setback):
    # Distance to a circular edge is R minus the distance from its centre
    # to the web corner. The nearer corner governs both stations.
    require(1.8 <= setback <= 2.2, "Outside the S1 trial range")
    limits = []
    for web in webs:
        b = web.BoundBox
        gap = MID_X - b.XMax
        offset = min(abs(y - MID_Y) for y in (b.YMin, b.YMax))
        require(0 < gap < setback and 105 < offset < 106, "Web station or end changed")
        limits.append((offset**2 + gap**2 - setback**2) / (2 * (setback - gap)))
    return min(limits)


def rim(tips, z, r):
    # Two tangent arcs at each end meet a shallow central arc. Use the
    # existing bevel at each cheek, including the small handed difference.
    dx = math.sqrt(r * r - BLEND**2)
    a = V(MID_X + r - dx, MID_Y - BLEND, z)
    b = V(a.x, MID_Y + BLEND, z)
    (x0, y0, s0), (x1, y1, s1) = tips
    p, q = V(x0, y0, z), V(x1, y1, z)
    t = V(s0, 1, 0)
    t.normalize()
    u = V(BLEND, dx, 0)
    u.normalize()
    edges = [
        *biarc(p, a, t, V(-BLEND, dx, 0)),
        Part.Arc(a, V(MID_X, MID_Y, z), b).toShape(),
        *biarc(b, q, u, V(s1, 1, 0)),
    ]
    left, right = V(RIM, y0, z), V(RIM, y1, z)
    out = Part.Wire(
        [
            Part.makeLine(left, p),
            *edges,
            Part.makeLine(q, right),
            Part.makeLine(right, left),
        ]
    )
    require(out.isClosed() and out.isValid(), "S1 rim outline")
    return Part.Face(out).extrude(UP * 12)


def assemble(doc, setback=SETBACK):
    require(
        len(doc.Objects) in (652, 10) and doc.getObject(FACING) is not None,
        "Expected prior S1",
    )
    profile = []
    for name, ends in CHEEKS.items():
        o = doc.getObject(name)
        restored, points = restore(o.Shape.copy(), *ends)
        o.Shape = restored
        profile.append(points)
    r = radius([doc.getObject(k).Shape for k in AXES], setback)
    for name, (z, _) in FORMERS.items():
        o = doc.getObject(name)
        crop = Part.makeBox(50, 660, 14, V(RIM, 1340, z - 1))
        o.Shape = clean(
            o.Shape.cut(crop, 1.0e-6).fuse(rim(profile, z, r), 1.0e-6), name
        )
    doc.removeObject(FACING)
    doc.recompute()
    doc.Label = "Maryport · S1 curved perimeter"
    doc.Comment = "S1 only. Fascia added later to the exposed glue edges and adjoining front walls. Review only."
    return r
