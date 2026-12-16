"""Cross-check split volumes against independent area integration.

Run beside check_retained.py from the repository root
    python -B check_integrals.py CANDIDATE.FCStd RETAINED.json FRESH.json
"""

import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
from check_retained import EPS, LOCK, SOURCE, names, need

# Positive abscissae and weights for the eight-point Gauss-Legendre rule.
GAUSS = (
    (0.1834346424956498, 0.3626837833783620),
    (0.525532409916329, 0.3137066458778873),
    (0.7966664774136267, 0.2223810344533745),
    (0.9602898564975363, 0.1012285362903763),
)


def area(shape, z):
    """Integrate x dy around the oriented outer wire of the parent skin."""
    face = max(
        (
            f
            for f in shape.Faces
            if abs(f.BoundBox.ZMin - z) < EPS and abs(f.BoundBox.ZMax - z) < EPS
        ),
        key=lambda f: f.Area,
    )
    total = 0.0
    for edge in face.OuterWire.OrderedEdges:
        a, b = edge.FirstParameter, edge.LastParameter
        curve = edge.Curve
        if edge.Orientation == "Reversed":
            a, b = b, a
        mid, half = (a + b) / 2, (b - a) / 2
        for x, weight in GAUSS:
            for sign in (-1, 1):
                point, derivative = curve.getD1(mid + sign * half * x)
                total += half * weight * point.x * derivative.y
    return abs(total)


def main(candidate, report, output):
    ref = SOURCE.read_bytes()
    target = Path(candidate).read_bytes()
    evidence = Path(report).read_bytes()
    checked = json.loads(evidence)
    need(
        checked["status"] == "PASS"
        and checked["source_sha256"] == sha256(ref).hexdigest() == LOCK,
        "Item 5 source",
    )
    need(checked["candidate_sha256"] == sha256(target).hexdigest(), "Wrong candidate")
    rows = {}
    with tempfile.TemporaryDirectory() as root:
        docs = []
        for i, data in enumerate((ref, target)):
            p = Path(root) / f"model{i}.FCStd"
            p.write_bytes(data)
            doc = App.openDocument(str(p))
            doc.recompute()
            docs.append(doc)
        for name, _ in names():
            if not name.endswith("Former"):
                continue
            a, b = (d.getObject(name).Shape for d in docs)
            z = 1450 if "Upper" in name else 1362
            integrated = 12 * (area(b, z) - area(a, z))
            error = checked["parts"][name]["added_mm3"] - integrated
            need(integrated > 0 and abs(error) < EPS, name + " perimeter integral")
            rows[name] = {
                "integrated_mm3": integrated,
                "split_minus_integral_mm3": error,
                "whole_parts_minus_integral_mm3": b.Volume - a.Volume - integrated,
            }
        for doc in docs:
            App.closeDocument(doc.Name)
    need(len(rows) == 10, "Former count")
    with Path(output).open("x") as f:
        json.dump(
            {
                "source_sha256": LOCK,
                "candidate_sha256": sha256(target).hexdigest(),
                "retained_sha256": sha256(evidence).hexdigest(),
                "checker_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                "parts": rows,
                "status": "PASS",
            },
            f,
            indent=2,
            sort_keys=True,
        )
        f.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
