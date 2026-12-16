"""Measure all cheek and seam-panel crosscuts in the local board frame.

Run with the pinned FreeCAD Python from the repository root:
    python -B check_ends.py assembly.FCStd fresh-report.json
A missing part, unrecognised role, coverage loss or non-square end fails.
The two original recessed pilot seats are measured and reported separately.
"""

import json
import math
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
PARENT = Path("sources/Western/Curves_Assembly.FCStd")
SOURCE = "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"
EPS = 1e-5
CHEEK, SEAM = "Module mating cheek", "Seam panel"
LEVELS = {"lower": 1356.0, "body": 1425.0, "upper": 1444.0}
# x or y along the panel, minimum and maximum over its two broad faces.
# These are the two retained 25 mm high recess bottoms in item 6.
SEATS = {
    "Module_C2BJoinC2_S3_1": (438.0, 438.00027999),
    "Module_C3BJoinC3_S4_1": (2311.99980517, 2312.0),
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def discover(doc):
    parts = {}
    for o in doc.Objects:
        role = getattr(o, "Role", "")
        if role in (CHEEK, SEAM):
            need(hasattr(o, "Shape"), "No geometry " + o.Name)
            parts[o.Name] = o
        elif o.isDerivedFrom("Part::Feature"):
            hint = (o.Name + " " + o.Label + " " + str(role)).lower()
            need(
                not any(w in hint for w in ("cheek", "seam", "mating"))
                and "Join" not in o.Name,
                "Unclassified panel " + o.Name,
            )
    return parts


def coverage(parts, required):
    need(
        required.keys() <= parts.keys(),
        "Missing panel " + str(required.keys() - parts.keys()),
    )
    for k, o in parts.items():
        need(
            o.Role in (CHEEK, SEAM) and o.Role == required.get(k, o.Role),
            "Changed role " + k,
        )


def frame(s):
    need(not s.isNull() and len(s.Solids) == 1 and s.isValid(), "Invalid panel")
    bb = s.BoundBox
    need(abs(bb.ZMin - 1350) < EPS and abs(bb.ZMax - 1450) < EPS, "Missing layer")
    planes = [f for f in s.Faces if isinstance(f.Surface, Part.Plane)]
    broad = max(planes, key=lambda f: f.Area).normalAt(0, 0)
    need(abs(broad.z) < 1e-8, "Broad face")
    axis = V(-broad.y, broad.x, 0).normalize()
    if axis[0 if abs(axis.x) > 0.7 else 1] < 0:
        axis = -axis
    across = V(-axis.y, axis.x, 0)
    offsets = [v.Point.dot(across) for v in s.Vertexes]
    need(abs(max(offsets) - min(offsets) - 12) < EPS, "Thickness")
    return axis, across, min(offsets), planes


def section(s, axis, across, lo, layer):
    # Match both long sides of every tongue independently. Include an edge split
    # into several pieces after a Boolean operation by checking its whole span.
    z = LEVELS[layer]
    wires = s.slice(V(0, 0, 1), z)
    points = [
        (v.Point.dot(axis), v.Point.dot(across) - lo)
        for w in wires
        for v in w.OrderedVertexes
    ]
    sides = []
    for station in (0, 12):
        side = []
        for x in sorted(a for a, b in points if abs(b - station) < EPS):
            if not side or x - side[-1] > EPS:
                side.append(x)
        need(len(side) >= 2, "No crosscut " + layer)
        sides.append(side)
    if layer == "body":
        # Ignore intermediate wiring and fixing bores.
        sides = [[side[0], side[-1]] for side in sides]
    need(
        len(sides[0]) == len(sides[1]) and len(sides[0]) % 2 == 0,
        "Unmatched shoulders " + layer,
    )
    spans = []
    for wire in wires:
        for e in wire.Edges:
            if isinstance(e.Curve, Part.Line):
                ends = [
                    (v.Point.dot(across) - lo, v.Point.dot(axis)) for v in e.Vertexes
                ]
                if abs(ends[0][0] - ends[-1][0]) > EPS:
                    spans.append(ends)
    rows = []
    for a, b in zip(*sides, strict=True):
        # Check the entire width. A bowed or V-shaped cut can retain both corners.
        intervals = sorted(
            tuple(sorted(v for v, _ in span))
            for span in spans
            if all(abs(u - a - (b - a) * v / 12) <= EPS for v, u in span)
        )
        covered = 0
        for lo_mm, hi_mm in intervals:
            if lo_mm > covered + EPS:
                break
            covered = max(covered, hi_mm)
        need(abs(covered - 12) < EPS, "Non-square or discontinuous crosscut " + layer)
        rows.append(
            {
                "stations_mm": [a, b],
                "delta_mm": b - a,
                "off_square_deg": math.degrees(math.atan2(b - a, 12)),
            }
        )
    return rows


def inspect(s, key):
    axis, across, lo, planes = frame(s)
    layers = {k: section(s, axis, across, lo, k) for k in LEVELS}
    faults = []
    for name, rows in layers.items():
        for i, r in enumerate(rows):
            if abs(r["delta_mm"]) > EPS:
                place = (
                    "low end"
                    if i == 0
                    else "high end"
                    if i == len(rows) - 1
                    else f"shoulder {i}"
                )
                faults.append(name + " " + place)
    # Also screen every intervening planar face. A narrow local bevel between
    # sampling levels, or two oblique facets with square net ends, must fail.
    seats = []
    for f in planes:
        n = f.normalAt(0, 0)
        if abs(n.z) > 1.0 - 1e-13 or abs(n.dot(axis)) < 1e-10:
            continue
        delta = abs(n.dot(across)) * 12 / abs(n.dot(axis))
        if delta <= EPS and abs(n.z) * 12 <= EPS:
            continue
        bb = f.BoundBox
        v = [p.Point.dot(axis) for p in f.Vertexes]
        bounds = [min(v), max(v)]
        if (
            key in SEATS
            and math.dist(bounds, SEATS[key]) < EPS
            and abs(bb.ZMin - 1387.5) < EPS
            and abs(bb.ZMax - 1412.5) < EPS
            and len(f.Wires) == 2
            and abs(f.Area - (12 * 25 - math.pi)) < EPS
        ):
            seats.append(
                {
                    "bounds_mm": bounds,
                    "off_square_deg": math.degrees(math.atan2(delta, 12)),
                }
            )
        else:
            faults.append("inclined face at " + str(round(bounds[0], 6)))
    need(len(seats) == int(key in SEATS), "Recess changed " + key)
    return {
        "axis_xy": [axis.x, axis.y],
        "layers": layers,
        "retained_recesses": seats,
        "faults": faults,
    }


def valid(row):
    need(not row["faults"], "Non-square " + ", ".join(row["faults"]))


def reject(fn, text):
    try:
        fn()
    except ValueError as e:
        need(text in str(e), "Wrong failure " + str(e))
    else:
        raise ValueError("Rejected control passed " + text)


def controls(parts, required):
    absent = dict(parts)
    del absent["Frame_S1JoinC1_S1"]
    reject(lambda: coverage(absent, required), "Missing panel")

    # New square seam at an arbitrary plan angle. Damage just one end.
    def trial(delta, z, h):
        body = Part.makeBox(100, 12, 100, V(0, 0, 1350))
        if delta:
            wire = Part.makePolygon(
                [
                    V(x, y, z)
                    for x, y in [
                        (100, 0),
                        (101, 0),
                        (101, 12),
                        (100 - delta, 12),
                        (100, 0),
                    ]
                ]
            )
            body = body.cut(Part.Face(wire).extrude(V(0, 0, h)))
        body.rotate(V(), V(0, 0, 1), 31)
        valid(inspect(body, "FutureSeam"))

    trial(0, 1350, 100)
    curved = Part.makeBox(100, 12, 100, V(0, 0, 1350)).cut(
        Part.makeCylinder(3, 100, V(101, 6, 1350))
    )
    reject(lambda: valid(inspect(curved, "FutureSeam")), "Non-square")
    for z, h in [(1350, 100), (1438, 12), (1350, 12), (1399, 2)]:
        reject(lambda z=z, h=h: trial(0.3, z, h), "Non-square")
    return [
        "missing S1 panel",
        "bowed end with square corners",
        "rotated bevel",
        "upper bevel",
        "lower bevel",
        "local 2 mm high bevel",
    ]


def audit(doc, required):
    parts = discover(doc)
    coverage(parts, required)
    rows = {}
    for key, o in sorted(parts.items()):
        row = inspect(o.Shape, key)
        if key in required:
            # Minimum independent shoulder counts from the retained joint patterns.
            count = 8 if o.Role == SEAM else (6 if key.startswith("Module_C2") else 4)
            need(
                all(len(row["layers"][z]) == count for z in ("lower", "upper")),
                "Shoulder count " + key,
            )
        rows[key] = {"label": o.Label, "role": o.Role, **row}
    return {
        "parts": rows,
        "panel_count": len(parts),
        "external_sections": len(rows) * 6,
        "shoulders": sum(
            len(s) - 2 for r in rows.values() for s in r["layers"].values()
        ),
        "retained_recesses": sum(len(r["retained_recesses"]) for r in rows.values()),
        "faults": {k: r["faults"] for k, r in rows.items() if r["faults"]},
        "rejected_controls": controls(parts, required),
    }


def read(data, path):
    path.write_bytes(data)
    doc = App.openDocument(str(path))
    doc.recompute()
    need(all("Invalid" not in o.State for o in doc.Objects), "Invalid document")
    return doc


def main(candidate, out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Toolchain",
    )
    old = PARENT.read_bytes()
    new = candidate.read_bytes()
    need(sha256(old).hexdigest() == SOURCE, "Item 6 reference")
    need(not out.exists(), "Fresh output required")
    with tempfile.TemporaryDirectory() as tmp:
        parent = read(old, Path(tmp) / "Parent.FCStd")
        try:
            required = {k: o.Role for k, o in discover(parent).items()}
            need(
                len(required) == 22
                and sum(role == CHEEK for role in required.values()) == 6,
                "Reference inventory",
            )
        finally:
            App.closeDocument(parent.Name)
        doc = read(new, Path(tmp) / "Candidate.FCStd")
        try:
            report = audit(doc, required)
        finally:
            App.closeDocument(doc.Name)
    report.update(
        {
            "parent": SOURCE,
            "assembly": sha256(new).hexdigest(),
            "checker": sha256(Path(__file__).read_bytes()).hexdigest(),
            "Python": sys.version.split()[0],
            "FreeCAD": App.Version()[:3],
            "OCCT": Part.OCC_VERSION,
            "limit_mm": EPS,
            "status": "FAIL" if report["faults"] else "PASS",
        }
    )
    need(candidate.read_bytes() == new, "Candidate drift")
    with out.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    need(not report["faults"], "Non-square panels " + str(report["faults"]))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
