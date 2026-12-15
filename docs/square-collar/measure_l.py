"""Reopen the supported C1-03 collar. Local XY outlines, assembly-space bore boxes."""

import hashlib
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
MODEL = (
    Path(__file__).resolve().parents[2] / "sources/ParallelWeb/Curves_Assembly.FCStd"
)
SHA = "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17"
BASE = "24f86166169e90814558cefb0cfa879839ed8d20"
NAMES = {
    "leg": "Module_C1ALeg03",
    "collar": "Module_C1ACollar03",
    "wall": "Module_C1APerimeter02_1",
    "cheek": "Module_C1AJoinC1_S1_1",
}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def vec(*values):
    return [round(v, 6) or 0 for v in values]


def box(shape):
    b = shape.optimalBoundingBox(False)
    return vec(b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)


def section(shape, z=1405):
    faces = shape.common(Part.makePlane(92, 92, V(0, 2005, z))).Faces
    need(len(faces) == 1, "Plan section")
    return faces[0]


def outline(wire):
    p = [vec(v.Point.x - 12, v.Point.y - 2017) for v in wire.OrderedVertexes]
    if sum(a * d - b * c for (a, b), (c, d) in zip(p, p[1:] + p[:1])) < 0:
        p.reverse()
    first = p.index(min(p))
    return p[first:] + p[:first]


def profile(collar, z, radius):
    face = section(collar, z)
    points = outline(face.OuterWire)
    arcs = [e for e in face.Edges if isinstance(e.Curve, Part.Circle)]
    need(len(points) == 13 and len(arcs) == 1, "Collar contour")
    arc = arcs[0]
    c = arc.Curve.Center
    need(
        vec(c.x - 12, c.y - 2017, arc.Curve.Radius) == [36.1, 36.1, radius]
        and abs(arc.Length - math.pi * radius / 2) < 1e-6
        and points[7:9] == [[36.1 + radius, 36.1], [36.1, 36.1 + radius]],
        "Quarter round",
    )
    return points


def bores(shape, radius, axis):
    return sorted(
        box(f)
        for f in shape.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and abs(f.Surface.Radius - radius) < 1e-6
        and abs(abs(f.Surface.Axis[axis]) - 1) < 1e-6
        and f.BoundBox.XMax < 100
        and f.BoundBox.YMax < 2097
        and abs(f.ParameterRange[1] - f.ParameterRange[0] - 2 * math.pi) < 1e-6
    )


def survey(doc):
    parts = {}
    for key, name in NAMES.items():
        obj = doc.getObject(name)
        need(obj and obj.Placement.isSame(obj.getGlobalPlacement(), 1e-7), name)
        need(len(obj.Shape.Solids) == 1 and obj.Shape.isValid(), name)
        parts[key] = obj.Shape
    collar, leg = parts["collar"], parts["leg"]
    need(
        box(collar) == [12, 2017, 1362, 82, 2087, 1434]
        and box(leg) == [12.1, 2017.1, 0, 52.1, 2057.1, 1438],
        "Stock",
    )
    need(
        leg.distToShape(collar)[0] < 1e-6 and abs(leg.common(collar).Volume) < 1e-5,
        "Leg fit",
    )
    leg_section = section(leg)
    core = outline(next(w for w in leg_section.Wires if len(w.Edges) == 40))
    need(
        all(abs(math.dist(p, [20.1, 20.1]) - 3.6) < 1e-6 for p in core),
        "Leg centre bore",
    )
    levels = sorted(
        vec(f.Surface.Radius, f.BoundBox.ZMin, f.BoundBox.ZMax)
        for f in collar.Faces
        if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius > 10
    )
    need(levels == [[14, 1362, 1418], [26, 1430, 1434]], "Body or cap")
    data = {
        "cad": SHA,
        "commit": BASE,
        "units": "mm",
        "station": "C1-03",
        "objects": NAMES,
        "origin": [12, 2017, 1362],
        "body_z": 1405,
        "head_z": 1433,
        "collar": box(collar),
        "leg": box(leg),
        "extrusion": outline(leg_section.OuterWire),
        "core": core,
        "body": profile(collar, 1405, 14),
        "head": profile(collar, 1433, 26),
        "arc_centre": [36.1, 36.1],
        "radius_zmin_zmax": levels,
        "leg_bores": [],
        "wing_bores": [],
        "contact_mm2": {},
        "wall_to_leg_mm": {},
    }
    for axis, key in enumerate(("wall", "cheek")):
        side = parts[key]
        data[key] = outline(section(side).OuterWire)
        area = sum(
            f.common(g).Area
            for f in side.Faces
            for g in collar.Faces
            if isinstance(f.Surface, Part.Plane)
            and isinstance(g.Surface, Part.Plane)
            and f.BoundBox.intersect(g.BoundBox)
        )
        gap = leg.distToShape(side)[0]
        need(
            abs(area - 2128.672568) < 1e-5
            and abs(collar.common(side).Volume) < 1e-5
            and abs(gap - 0.1) < 1e-6,
            key + " support",
        )
        data["contact_mm2"][key] = round(area, 6)
        data["wall_to_leg_mm"][key] = round(gap, 6)
        jaws, wings, pilots = (
            bores(collar, 3.1, axis),
            bores(collar, 1.6, axis),
            bores(side, 1, axis),
        )
        pilots = [
            p
            for p in pilots
            if abs(p[1 - axis] + 1 - (2078 if axis == 0 else 73)) < 1e-6
        ]
        for holes, levels, depth, station in (
            (jaws, [1382, 1412], 10, 20.1),
            (wings, [1376, 1394, 1412], 5, 61),
            (pilots, [1376, 1394, 1412], 9 - 1 / math.tan(math.radians(59)), 61),
        ):
            need(len(holes) == len(levels), key + " bores")
            for b, z in zip(holes, levels, strict=True):
                need(
                    abs(b[axis + 3] - b[axis] - depth) < 1e-6
                    and abs((b[2] + b[5]) / 2 - z) < 1e-6
                    and abs(
                        (b[1 - axis] + b[4 - axis]) / 2 - [2017, 12][axis] - station
                    )
                    < 1e-6,
                    key + " bore axes",
                )
        data["leg_bores"].extend(jaws)
        data["wing_bores"].extend(wings)
        data[key + "_pilots"] = pilots
    return data


def main(out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    with tempfile.TemporaryDirectory() as tmp:
        src = shutil.copyfile(MODEL, Path(tmp) / "Reference.FCStd")
        need(hashlib.sha256(src.read_bytes()).hexdigest() == SHA, "Assembly identity")
        doc = App.openDocument(str(src))
        try:
            doc.recompute()
            data = survey(doc)
        finally:
            App.closeDocument(doc.Name)
    with out.open("x") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
