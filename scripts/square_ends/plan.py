"""Read both western plan layers directly from a temporary native copy.

FreeCAD 1.1.4 Python and Shapely. Usage: plan.py ASSEMBLY.FCStd PLAN.json
Coordinates are world XY in mm. Each face has an outer ring then its hole rings.
The web rectangles are envelopes for illustration, not manufacturing outlines.
"""

import json
import math
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part
from shapely.geometry import LineString, Polygon

WEST = {
    "C1B": ("03", "09"),
    "C1A": ("06", "07", "08"),
    "S1": ("02", "03"),
    "C2A": ("08", "09", "10"),
    "C2B": ("03", "04", "07"),
}
SEAMS = (2890, 2833.268523, 2005, 1335, 634.623312, 450.0063)
# Pinned northbound 8-decimal track vertices from reviewed west5.json /tracks/PlanYard/0.
SIDING = "5232df010a905c6d1aaf45510db6ee362d40121a1a0f529fd46667f3c17f3b7b"
EPS = 0.00001
CHORD = 0.01


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def xy(v):
    return [round(v.x, 8), round(v.y, 8)]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def siding(doc):
    shape = doc.getObject("PlanYard").Shape
    need(
        len(shape.Wires) == 1
        and len(shape.Edges) == 1505
        and all(isinstance(e.Curve, Part.Line) for e in shape.Edges),
        "Native siding wire",
    )
    line = [xy(v.Point) for v in shape.Wires[0].OrderedVertexes]
    need(
        len(line) == 1506 and abs(LineString(line).length - shape.Length) < EPS,
        "Siding length",
    )
    need(
        sha256(json.dumps(line, separators=(",", ":")).encode()).hexdigest() == SIDING,
        "Siding reference",
    )
    return line


def component(doc, module, item):
    if module == "S1":
        name = "Frame_S1" + item
    else:
        name = "Module_" + module + item + ("_1" if item.startswith("Web") else "")
    obj = doc.getObject(name)
    need(obj is not None and len(obj.Shape.Solids) == 1, "Component " + name)
    return obj.Shape


def face_loops(face):
    outer = face.OuterWire
    wires = [outer] + [wire for wire in face.Wires if not wire.isSame(outer)]
    rings = []
    for wire in wires:
        ring = [xy(p) for p in wire.discretize(Deflection=CHORD)]
        need(wire.isClosed() and math.dist(ring[0], ring[-1]) < EPS, "Open face loop")
        ring[-1] = ring[0]
        rings.append(ring)
    geometry = Polygon(rings[0], rings[1:])
    need(
        len(rings) == len(face.Wires)
        and geometry.is_valid
        and abs(geometry.area - face.Area) <= CHORD * geometry.length,
        "Plan projection",
    )
    return rings


def rim(faces, module):
    segments = []
    for face in faces:
        for edge in face.OuterWire.Edges:
            c = edge.Curve
            if (isinstance(c, Part.BezierCurve) and c.Degree == 5) or (
                isinstance(c, Part.Circle) and abs(c.Radius - 5280) < EPS
            ):
                pts = [xy(p) for p in edge.discretize(Deflection=CHORD)]
                if pts[0][1] < pts[-1][1]:
                    pts.reverse()
                segments.append(pts)
    need(len(segments) == (2 if module in ("C1A", "C2A") else 1), "Rim edges " + module)
    line = []
    for segment in sorted(segments, key=lambda p: -p[0][1]):
        if line:
            need(math.dist(line[-1], segment[0]) < EPS, "Rim join " + module)
        line.extend(segment[1:] if line else segment)
    i = list(WEST).index(module)
    need(
        abs(line[0][1] - SEAMS[i]) < EPS and abs(line[-1][1] - SEAMS[i + 1]) < EPS,
        "Rim boundaries " + module,
    )
    return line


def sections(doc, side, z):
    modules = {}
    chain = []
    for module in WEST:
        shape = component(doc, module, side + "Former")
        faces = [
            f
            for f in shape.Faces
            if isinstance(f.Surface, Part.Plane)
            and abs(f.BoundBox.ZMin - z) < EPS
            and abs(f.BoundBox.ZMax - z) < EPS
        ]
        need(faces, "Missing planes " + side + module)
        faces.sort(key=lambda face: -face.Area)
        line = rim(faces, module)
        if chain:
            need(math.dist(chain[-1], line[0]) < EPS, "Mating cheek " + side + module)
        chain.extend(line[1:] if chain else line)
        loops = [face_loops(face) for face in faces]
        contours = [LineString(g[0]) for g in loops]
        need(
            min(
                LineString(line).difference(contour.buffer(2 * CHORD)).length
                for contour in contours
            )
            < EPS,
            "Projected rim " + module,
        )
        modules[module] = {"faces": loops, "rim": line}
    need(
        LineString(chain).is_simple
        and abs(LineString(chain).length - 2841.441442) < 0.05,
        "Western sweep",
    )
    return modules


def webs(doc):
    result = {}
    for module, numbers in WEST.items():
        for number in numbers:
            box = component(doc, module, "Web" + number).BoundBox
            need(
                abs(min(box.XLength, box.YLength) - 12) < EPS,
                "Web body " + module + number,
            )
            result[module + number] = [
                [round(box.XMin, 8), round(box.YMin, 8)],
                [round(box.XMax, 8), round(box.YMax, 8)],
            ]
    need(len(result) == 13, "Web count")
    return result


def panels(doc):
    """Closed section loops ordered from the larger outer profiles to smaller rings."""
    names = [
        "Module_C1BMatingCheek",
        "Module_C1AMatingCheek",
        "Module_C1AJoinC1_S1_1",
        "Frame_S1JoinC1_S1",
        "Frame_S1JoinS1_C2",
        "Module_C2AJoinS1_C2_1",
        "Module_C2AMatingCheek",
        "Module_C2BMatingCheek",
    ]
    result = {}
    for name in names:
        shape = doc.getObject(name).Shape
        loops = []
        for wire in shape.slice(App.Vector(0, 0, 1), 1425):
            points = wire.discretize(Deflection=CHORD)
            need(
                wire.isClosed() and all(abs(p.z - 1425) < EPS for p in points),
                "Panel plane " + name,
            )
            loop = [xy(p) for p in points]
            need(math.dist(loop[0], loop[-1]) < EPS, "Panel closure " + name)
            loop[-1] = loop[0]
            need(Polygon(loop).is_valid, "Panel outline " + name)
            loops.append(loop)
        need(loops, "Missing section " + name)
        result[name] = sorted(loops, key=lambda ring: -Polygon(ring).area)
    return result


def main(path, out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "FreeCAD runtime",
    )
    initial = digest(path)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(shutil.copyfile(path, Path(tmp) / "Plan.FCStd"))
        need(digest(copy) == initial, "Assembly copy")
        doc = App.openDocument(str(copy))
        try:
            doc.recompute()
            need(
                len(doc.Objects) == 647
                and all("Invalid" not in obj.State for obj in doc.Objects),
                "Recompute",
            )
            data = {
                "sha256": initial,
                "Upper": sections(doc, "Upper", 1450),
                "Lower": sections(doc, "Lower", 1350),
                "webs": webs(doc),
                "siding": siding(doc),
                "panels": panels(doc),
            }
            for module in WEST:
                top, bottom = (
                    LineString(data[key][module]["rim"]) for key in ("Upper", "Lower")
                )
                need(
                    top.hausdorff_distance(bottom) < CHORD * 2,
                    "Layer mismatch " + module,
                )
        finally:
            App.closeDocument(doc.Name)
    need(digest(path) == initial, "Source drift")
    with out.open("x") as f:
        json.dump(data, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
