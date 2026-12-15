"""Read the two curved collar interfaces in an isolated Web 07 copy. No CAD output."""

import hashlib
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import FreeCAD as App
import Part

MODEL = Path(__file__).resolve().parents[2] / "sources/Web07/Curves_Assembly.FCStd"
SHA = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
BASE = "1d5e5c12efc9376e290dd06d07bfe1256a75db65"
V = App.Vector


def need(ok, what):
    if not ok:
        raise ValueError(what)


def vec(*args):
    return [round(x, 6) or 0 for x in args]


def survey(doc, key, num, joint, block, side):
    def part(s):
        name = "Module_" + key + s
        obj = doc.getObject(name)
        need(
            obj is not None and len(obj.Shape.Solids) == 1 and obj.Shape.isValid(), name
        )
        return obj.Shape

    leg = part("Leg" + num)
    collar = part("Collar" + num)
    packing = part("Collar" + num + "Packing")
    web = part("Web02_1")
    support = part("Perimeter" + block + "_1")
    cheek = part("Join" + joint + "_1")
    a = part("UpperFormer")
    b = part("LowerFormer")
    c = collar.optimalBoundingBox(False)
    x, y = c.XMin, c.YMin if side == 1 else c.YMax
    need(abs(c.ZMin - 1362) < 1e-6 and abs(c.ZMax - 1434) < 1e-6, "Collar height")

    def box(s):
        q = s.optimalBoundingBox(False)
        return vec(q.XMin, q.YMin, q.ZMin, q.XMax, q.YMax, q.ZMax)

    def xy(p):
        return vec(p.x - x, side * (p.y - y))

    def cross(s, z):
        crop = Part.makePlane(108, 110, V(408, 1997 if side == 1 else 1233, z))
        faces = s.common(crop).Faces
        need(len(faces) == 1, "Crop")
        return faces[0]

    def outline(w):
        return [xy(v.Point) for v in w.OrderedVertexes]

    def layer(s, z):
        f = cross(s, z)
        slot = [w for w in f.Wires if len(w.Edges) > 60]
        need(len(slot) == 1, "Web 02 socket")
        holes = [w for w in f.Wires if len(w.Edges) == 1]
        need(len(holes) == 1, "Cheek fixing")
        arcs = []
        for e in f.OuterWire.Edges:
            if isinstance(e.Curve, Part.Circle):
                arcs.append([*xy(e.Curve.Center), round(e.Curve.Radius, 6)])
        need(len(arcs) == 3, "Glue edge arcs")
        return {
            "outline": outline(f.OuterWire),
            "slot": outline(slot[0]),
            "arcs": sorted(arcs, key=lambda a: a[2]),
            "cheek": xy(holes[0].CenterOfMass),
        }

    def holes(s, radius):
        return sorted(
            box(f)
            for f in s.Faces
            if isinstance(f.Surface, Part.Cylinder)
            and abs(f.Surface.Radius - radius) < 1e-6
            and 420 < f.BoundBox.XMin < 500
        )

    def path_result(dx):
        # Probe the unmodified block. No proposed solids are added to the document.
        p = V(x + dx, y + side * 59, 1434)
        driver = Part.makeCylinder(4, 45, p, V(0, 0, -1))
        pilot = Part.makeCylinder(1, 9, p + V(0, 0, 4))
        # Existing outboard wing is retired. The retained back wall ends at
        # v=50.1 past u=53. This crop is used only for the access measurement.
        cut = Part.makeBox(
            20, 22, 76, V(x + 53, y + (50.1 if side == 1 else -72.1), 1361)
        )
        clear = driver.distToShape(collar.cut(cut))[0]
        need(
            clear > 0 and abs(a.common(pilot).Volume - math.pi * 9) < 1e-6,
            f"Driver or blind pilot {dx} {clear} {a.common(pilot).Volume}",
        )
        need(b.isInside(V(p.x, p.y, 1356), 1e-7, True), "B below axis")
        return {
            "xy": vec(p.x, p.y),
            "driver_to_retained_body": round(clear, 6),
            "pilot_inside_A": True,
            "B_blocks_axis": True,
        }

    tip = web.BoundBox.YMin if side == 1 else web.BoundBox.YMax
    data = {
        "origin": vec(x, y, c.ZMin),
        "y_sign": side,
        "leg": box(leg),
        "collar": box(collar),
        "packing": box(packing),
        "support": box(support),
        "gap_above": round(a.optimalBoundingBox(False).ZMin - c.ZMax, 6),
        "web_02_start": round(side * (tip - y), 6),
        "cheek_pilots": holes(cheek, 1),
        "leg_bores": holes(collar, 3.1),
        "wing_bores": holes(collar, 1.6),
        "upper": layer(a, 1444),
        "lower": layer(b, 1356),
        "body": outline(cross(collar, 1399).OuterWire),
        "head": outline(cross(collar, 1433).OuterWire),
        "extrusion": outline(cross(leg, 1400).OuterWire),
        "old_block": outline(cross(support, 1399).OuterWire),
        "old_packer": outline(cross(packing, 1399).OuterWire),
        "trials": [path_result(dx) for dx in (9, 61)],
    }
    need(len(data["leg_bores"]) == 4 and len(data["wing_bores"]) == 6, "Bore count")
    return data


def read_interfaces(model, digest):
    need(
        hashlib.sha256(model.read_bytes()).hexdigest() == digest,
        "Unrecognised assembly",
    )
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    with tempfile.TemporaryDirectory() as tmp:
        src = shutil.copyfile(model, Path(tmp) / "Assembly.FCStd")
        need(hashlib.sha256(src.read_bytes()).hexdigest() == digest, "Staged assembly")
        doc = App.openDocument(str(src))
        try:
            doc.recompute()
            data = {
                "units": "mm",
                "C1A": survey(doc, "C1A", "02", "C1_S1", "04", 1),
                "C2A": survey(doc, "C2A", "04", "S1_C2", "01", -1),
            }
        finally:
            App.closeDocument(doc.Name)
    return data


def main(out):
    reference = read_interfaces(MODEL, SHA)
    integrated = read_interfaces(
        MODEL.parents[1] / "ParallelWeb/Curves_Assembly.FCStd",
        "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17",
    )
    need(reference == integrated, "Changed collar interface after Web 08 move")
    data = {**reference, "cad": SHA, "commit": BASE}
    with out.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
