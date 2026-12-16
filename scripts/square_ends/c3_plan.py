"""Read the C3 rear joint from an assembly using FreeCAD Python and Shapely.
python -B c3_plan.py Curves_Assembly.FCStd output.json
The plan is viewed from above, with a rigid rotation into cheek coordinates.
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
from shapely import unary_union
from shapely.geometry import Polygon, box

ORIGIN = (2195.0319339102994, 13.999745040091938)
AXIS = (0.01596695514965235, 0.9998725200460552)
LEVELS = (("Upper", 1450, 23), ("Lower", 1350, 47))
EPS = 1e-5


def need(ok, label):
    if not ok:
        raise ValueError(label)


def uv(pt):
    x, y = pt.x - ORIGIN[0], pt.y - ORIGIN[1]
    i, j = AXIS
    return (j * x - i * y, i * x + j * y)


def section(shape, z, stop):
    """Crop actual planar faces, preserving any split between old and added stock."""
    window = box(-14.0, stop - 9.0, 14.0, stop + 9.0)
    faces = []
    for f in shape.Faces:
        if (
            not isinstance(f.Surface, Part.Plane)
            or abs(f.BoundBox.ZMin - z) > EPS
            or abs(f.BoundBox.ZMax - z) > EPS
        ):
            continue
        outer = f.OuterWire
        rings = []
        for wire in [outer] + [w for w in f.Wires if not w.isSame(outer)]:
            points = [uv(v) for v in wire.discretize(Deflection=0.001)]
            need(
                wire.isClosed() and math.dist(points[0], points[-1]) < EPS, "Open face"
            )
            points[-1] = points[0]
            rings.append(points)
        poly = Polygon(rings[0], rings[1:])
        need(poly.is_valid, "Invalid face " + str(poly.bounds))
        if poly.intersects(window):
            crop = poly.intersection(window)
            if crop.area > EPS:
                faces.append(crop)
    poly = unary_union(faces, grid_size=1e-8)
    need(
        poly.geom_type == "Polygon" and poly.is_valid and not poly.interiors,
        "Unexpected section geometry " + str(poly),
    )
    vertices = [[round(x, 8), round(y, 8)] for x, y in poly.exterior.coords]
    near = [(u, v) for u, v in vertices if abs(u) < 12.1 and abs(v - stop) < 2.0]
    need(len(near) >= 2, "Missing section ends")
    return vertices


def inspect(doc):
    layers = {}
    for layer, z, stop in LEVELS:
        parts = {}
        for side in "AB":
            key = "Module_C3" + side
            cheek = doc.getObject(key + "MatingCheek").Shape
            former = doc.getObject(key + layer + "Former").Shape
            need(
                len(cheek.Solids) == len(former.Solids) == 1
                and cheek.isValid()
                and former.isValid(),
                "C3 solids",
            )
            for u in (0, -12 if side == "A" else 12):
                need(
                    any(
                        math.dist(uv(p.Point), (u, 0)) < EPS
                        and abs(p.Point.z - 1362) < EPS
                        for p in cheek.Vertexes
                    ),
                    "Moved rear datum",
                )
            parts[side] = {
                "cheek": section(cheek, z, stop),
                "former": section(former, z, stop),
            }
        layers[layer] = {"z": z, "parts": parts}
    return layers


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main(path, out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Toolchain",
    )
    h = digest(path)
    with tempfile.TemporaryDirectory() as work:
        src = Path(shutil.copyfile(path, Path(work) / "C3.FCStd"))
        need(digest(src) == h, "Staging")
        doc = App.openDocument(str(src))
        try:
            doc.recompute()
            need(
                len(doc.Objects) == 647
                and not any("Invalid" in obj.State for obj in doc.Objects),
                "Assembly",
            )
            layers = inspect(doc)
        finally:
            App.closeDocument(doc.Name)
    need(digest(path) == h, "Source change")
    with out.open("x") as f:
        json.dump(
            {"sha256": h, "origin": ORIGIN, "axis": AXIS, "layers": layers},
            f,
            indent=2,
            allow_nan=False,
        )
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
