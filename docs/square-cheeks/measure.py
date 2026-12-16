"""Inspect all mating ends and test local square shoulder envelopes. No CAD output."""

import json
import math
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
SHA = "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
COMMIT = "d74fcbd5d0f992c4bd0bf9e74d8423a0de44bc9b"
IDS = {
    "C1A": "06D-03",
    "C1B": "06D-04",
    "C2A": "05D-05",
    "C2B": "06D-01",
    "C3A": "02D-10",
    "C3B": "02D-11",
}
EPS = 1e-5
GAP = 0.012


def need(ok, label):
    if not ok:
        raise ValueError(label)


def vec(point):
    return [round(v, 6) or 0 for v in point]


def basis(a, b, key):
    # The two 12 x 76 mm end faces meet on the exposed edge. Find it from
    # native geometry so the C3 pair stays in its rotated assembly frame.
    def corners(shape):
        return [v.Point for v in shape.Vertexes if abs(v.Point.z - 1362) < 1e-6]

    common = [v for v in corners(a) if any((v - q).Length < EPS for q in corners(b))]
    axis = int(key == "C3")
    origin = max(common, key=lambda p: p[axis])
    origin.z = 0
    along = max(
        (
            f.normalAt(0, 0)
            for f in a.Faces
            if isinstance(f.Surface, Part.Plane) and abs(f.Area - 912) < 1e-4
        ),
        key=lambda p: p[axis],
    )
    normal = V(-along.y, along.x, 0) * (-1 if key == "C1" else 1)
    for s in (a, b):
        need(
            any(
                abs(f.Area - 912) < 1e-4 and (f.normalAt(0, 0) - along).Length < EPS
                for f in s.Faces
            ),
            "Square centre body " + key,
        )
    return origin, along, normal


def end_profile(s, frame, z, former):
    origin, t, n = frame
    if former:
        s = max(
            (
                f
                for f in s.Faces
                if abs(f.BoundBox.ZMin - z) < EPS and f.BoundBox.ZLength < EPS
            ),
            key=lambda f: f.Area,
        )
    points = []
    for vertex in s.Vertexes:
        p = vertex.Point
        if abs(p.z - z) > EPS:
            continue
        d, h = t.dot(origin - p), n.dot(p - origin)
        if 10 < d < 95 and -0.001 < h < 12.1:
            points.append((d, h))
    points.sort(key=lambda p: p[1])
    need(
        len(points) >= 3
        and abs(points[0][1]) < EPS
        and abs(points[-1][1] - 12 - (GAP if former else 0)) < EPS,
        "End profile",
    )
    return points


def prism(frame, points, z):
    origin, t, n = frame
    vertices = [origin - t * d + n * h + V(0, 0, z) for d, h in points]
    face = Part.Face(Part.makePolygon(vertices + [vertices[0]]))
    return face.extrude(V(0, 0, 12))


def change(frame, points, stop, z):
    return prism(frame, [*points, (stop, points[-1][1]), (stop, points[0][1])], z)


def screen(parts, boxes, frame, module, layer, cheek, former, stop):
    name = "Module_" + module
    board, rail = name + "MatingCheek", name + layer + "Former"
    z = 1438 if layer == "Upper" else 1350
    trim = change(frame, cheek, stop, z)
    # The two views crop the original former at the body end. Verify its
    # interior is continuous to this datum while keeping the measured seam
    # rounding (up to 0.000003 mm) outside the coverage gauge.
    old_tip = change(frame, former, 0.001, z)
    strip = prism(frame, [(0, 0.001), (95, 0.001), (95, 12), (0, 12)], z)
    need(
        abs(old_tip.common(strip).cut(parts[rail]).Volume) < EPS,
        "Former extent " + rail,
    )
    fill = change(frame, former, stop - GAP, z)
    need(trim.Volume > 0 and fill.Volume > 0, "Empty trial")
    need(abs(trim.cut(parts[board]).Volume) < EPS, "Missing cheek stock " + board)
    # A new former only occupies the old tongue after trimming. Check every
    # bounding-box candidate, including the original former and the opposite leaf.
    shortened = parts[board].cut(trim)
    need(shortened.isValid() and len(shortened.Solids) == 1, "Trim " + board)
    # The 12 mm centre body still contacts the former on the horizontal face.
    end = prism(frame, [(stop, 0), (stop, 12), (stop + 1, 12), (stop + 1, 0)], z)
    need(abs(end.cut(shortened).Volume) < EPS, "End land " + module)
    need(abs(fill.distToShape(end)[0] - GAP) < EPS, "Trial gap " + module)
    checks = 1
    mate = (
        "Module_" + module[:2] + ("B" if module.endswith("A") else "A") + "MatingCheek"
    )
    for key, box in boxes.items():
        if key == mate:
            continue
        if not box.intersect(fill.BoundBox):
            continue
        checks += 1
        test = shortened if key == board else parts[key]
        common = abs(fill.common(test).Volume)
        need(common < EPS, f"Added material hits {key} at {module} {layer}: {common}")
    return (
        {
            "module": module,
            "layer": layer,
            "part": IDS[module],
            "cheek": board,
            "former": rail,
            "current": [vec(p) for p in cheek],
            "mating": [vec(p) for p in former],
            "setback": stop,
            "former_setback": stop - GAP,
            "trim_mm3": round(trim.Volume, 6),
            "add_mm3": round(fill.Volume, 6),
            "pairs_screened": checks,
            "end_gap_mm": round(fill.distToShape(end)[0], 6),
        },
        fill,
        shortened,
    )


def secondary(doc):
    rows = {}
    for o in doc.Objects:
        if getattr(o, "Role", "") != "Seam panel":
            continue
        planes = [
            f
            for f in o.Shape.Faces
            if isinstance(f.Surface, Part.Plane) and abs(f.normalAt(0, 0).z) < 1e-6
        ]
        n = max(planes, key=lambda f: f.Area).normalAt(0, 0)
        angles = [
            math.degrees(math.asin(min(1, abs(n.dot(f.normalAt(0, 0))))))
            for f in planes
        ]
        rows[o.Name] = vec(sorted(a for a in angles if 0.0001 < a < 89.9999))
    need(len(rows) == 16, "Seam inventory")
    return rows


def survey(doc):
    parts = {
        o.Name: o.Shape
        for o in doc.Objects
        if o.TypeId == "Part::Feature" and o.Role != "Reference"
    }
    boxes = {name: s.BoundBox for name, s in parts.items()}
    need(
        {o.Name for o in doc.Objects if getattr(o, "Role", "") == "Module mating cheek"}
        == {"Module_" + k + "MatingCheek" for k in IDS},
        "Cheek inventory",
    )
    report = {
        "cad": SHA,
        "commit": COMMIT,
        "units": "mm",
        "frames": {},
        "ends": {},
        "seam_angles_deg": secondary(doc),
        "status": "Local envelopes only",
        "manufacturing": "BLOCKED",
    }
    report["rear_angles_deg"] = {}
    for key in ("C1", "C2", "C3"):
        boards = [parts["Module_" + key + m + "MatingCheek"] for m in "AB"]
        o, t, n = basis(*boards, key)
        for m, board in zip("AB", boards, strict=True):
            angles = [
                math.degrees(math.acos(min(1, abs(t.dot(f.normalAt(0, 0))))))
                for f in board.Faces
                if isinstance(f.Surface, Part.Plane)
                and t.dot(o - f.CenterOfMass) > 450
                and abs(f.Area - 144) < 0.1
            ]
            report["rear_angles_deg"][key + m] = vec(sorted(angles))
        report["frames"][key] = {"origin": vec(o), "along": vec(t), "towards_A": vec(n)}
        for layer, z in [("Upper", 1450), ("Lower", 1350)]:
            rows = []
            for m, board, side in zip("AB", boards, (n, -n), strict=True):
                frame = (o, t, side)
                rail = parts["Module_" + key + m + layer + "Former"]
                c = end_profile(board, frame, z, False)
                f = end_profile(rail, frame, z, True)
                rows.append((frame, key + m, layer, c, f))
            stop = math.ceil(max(d for *_, chain, _ in rows for d, h in chain))
            fills = []
            trimmed = []
            for row in rows:
                result, fill, shortened = screen(parts, boxes, *row, stop)
                report["ends"][row[1] + layer] = result
                fills.append(fill)
                trimmed.append(shortened)
            need(abs(fills[0].common(fills[1]).Volume) < EPS, "New pair interference")
            for add, opposite in zip(fills, reversed(trimmed), strict=True):
                need(abs(add.common(opposite).Volume) < EPS, "Opposite trim")
            print(key, layer, stop, flush=True)
    return report


def main(out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "CAD runtime",
    )
    with tempfile.TemporaryDirectory() as tmp:
        copy = shutil.copyfile(MODEL, Path(tmp) / "Reference.FCStd")
        need(sha256(copy.read_bytes()).hexdigest() == SHA, "Native identity")
        doc = App.openDocument(str(copy))
        try:
            doc.recompute()
            report = survey(doc)
        finally:
            App.closeDocument(doc.Name)
    with out.open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
