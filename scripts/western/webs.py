"""Extend western web bodies to the reviewed curve, retaining all native joints.

Nominal clearance is the shortest planar distance from the entire rectangular
tip. A 2 mm axial setback would be too small on the sloping returns.
"""

import itertools
from math import hypot, sqrt

import FreeCAD as App
import Part

# Axis and direction of extension from each item 5 terminal face.
DIRECTIONS = {
    **{
        f"Module_{site}Web{num:02d}_1": (0, 1)
        for site, numbers in (
            ("C1A", (6, 7, 8)),
            ("C1B", (9,)),
            ("C2A", (8, 9, 10)),
            ("C2B", (7,)),
        )
        for num in numbers
    },
    "Module_C1BWeb03_1": (1, -1),
    "Module_C2BWeb03_1": (1, 1),
    "Module_C2BWeb04_1": (1, 1),
    "Frame_S1Web02": (0, 1),
    "Frame_S1Web03": (0, 1),
}
GAP = 2.0
EPS = 1e-5


def need(ok, why):
    if not ok:
        raise ValueError(why)


def point(poles, u):
    while len(poles) > 1:
        poles = [
            ((1 - u) * a[0] + u * b[0], (1 - u) * a[1] + u * b[1])
            for a, b in itertools.pairwise(poles)
        ]
    return poles[0]


def limit(curve, axis, transverse, side):
    """Locate the limiting corner on the normal offset of the arc or return."""
    cx, cy = curve["centre"]
    radius = curve["radius"]
    poles = curve["north" if side == 1 else "south"]
    velocity = [(b[0] - a[0], b[1] - a[1]) for a, b in itertools.pairwise(poles)]

    def offset(u):
        x, y = point(poles, u)
        dx, dy = point(velocity, u)
        scale = side * GAP / hypot(dx, dy)
        return x - scale * dy, y + scale * dx

    if axis == 0 and side * (transverse - offset(0)[1]) <= 0:
        return cx - sqrt((radius + GAP) ** 2 - (transverse - cy) ** 2)

    # The approved return is monotone along both axes. The outer X corner
    # rules a Y-running web. The corner nearest S1 rules an X-running one.
    sign = side if axis == 0 else 1
    lo, hi = 0.0, 1.0
    need(
        sign * (transverse - offset(lo)[1 - axis]) > 0
        and sign * (transverse - offset(hi)[1 - axis]) < 0,
        "Unbracketed return",
    )
    for _ in range(55):
        mid = (lo + hi) * 0.5
        if sign * (offset(mid)[1 - axis] - transverse) < 0:
            lo = mid
        else:
            hi = mid
    return offset((lo + hi) * 0.5)[axis]


def tip(shape, axis, sign):
    end = sign * max(sign * v.Point[axis] for v in shape.Vertexes)
    planes = [
        f
        for f in shape.Faces
        if isinstance(f.Surface, Part.Plane)
        and abs(f.CenterOfMass[axis] - end) < EPS
        and abs(f.Area - 12 * 76) < EPS
        and abs(f.BoundBox.ZMin - 1362) < EPS
        and abs(f.BoundBox.ZMax - 1438) < EPS
        and all(abs(v.Point[axis] - end) < EPS for v in f.Vertexes)
    ]
    need(len(planes) == 1, "Expected one 12 x 76 mm web end")
    return planes[0]


def extend(shape, curve, axis, sign, label):
    face = tip(shape, axis, sign)
    side = 1 if face.CenterOfMass.y > curve["centre"][1] else -1
    if axis == 0:
        transverse = side * min(side * v.Point.y for v in face.Vertexes)
    else:
        transverse = max(v.Point.x for v in face.Vertexes)
    target = limit(curve, axis, transverse, side)
    delta = target - face.CenterOfMass[axis]
    need(0 < sign * delta < 60, "Extension outside western study " + label)
    vec = App.Vector(delta, 0, 0) if axis == 0 else App.Vector(0, delta, 0)
    stock = face.extrude(vec)
    joined = shape.fuse(stock)
    need(len(joined.Solids) == 1 and joined.isValid(), "Invalid web " + label)
    result = joined.Solids[0]
    need(
        abs(result.Volume - shape.Volume - 12 * 76 * abs(delta)) < EPS,
        "Body stock " + label,
    )
    need(
        abs(tip(result, axis, sign).CenterOfMass[axis] - target) < EPS,
        "Position " + label,
    )
    return result


def apply(doc, curve_dict):
    """Return new shapes without modifying the source document."""
    need(
        curve_dict["centre"] == [5777.5, 1670.0]
        and curve_dict["radius"] == 5280.0
        and curve_dict["offset"] == 100.0
        and len(DIRECTIONS) == 13,
        "Wrong western study",
    )
    shapes = {}
    for name, (axis, sign) in DIRECTIONS.items():
        obj = doc.getObject(name)
        need(obj is not None and obj.Role == "Half-lapped grid", "Missing web " + name)
        shapes[name] = extend(obj.Shape.copy(), curve_dict, axis, sign, name)
    return shapes
