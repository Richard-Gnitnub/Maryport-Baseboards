"""Audit the two S1 seams by solid differences against the locked item 6 parent.

Use FreeCAD Python at repository root. Arguments are the candidate assembly and
a new JSON output path. This module is independent of the stock generator.
"""

import json
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part

BASE = Path("sources/Western/Curves_Assembly.FCStd")
LOCK = "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"
EPS = 1e-5
# Independent item 6 survey. Y at the joint, Y 12 mm into S1, exposed X at
# the joint, exposed X inboard, pilot centre X, notch displacement at Y seam.
NORTH = "Frame_S1JoinC1_S1"
SOUTH = "Frame_S1JoinS1_C2"
PANELS = {
    NORTH: (2005, 1993, 503.12807310928457, 502.4132794185427, 432.770675, 0.357395),
    SOUTH: (1335, 1347, 503.1280447166087, 502.4138143946599, 432.770925, 0.357115),
}
FORMERS = {"Frame_S1UpperFormer": 1438, "Frame_S1LowerFormer": 1350}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def coordinates(points):
    return tuple(sorted(tuple(round(v, 6) for v in p) for p in points))


def corners(s):
    return coordinates(v.Point for v in s.Vertexes)


def prism(x, y, dx, dy, z, depth):
    """Define a triangular difference by its 6 vertices and signed dimensions."""
    points = coordinates(
        (a, b, c) for a, b in ((x, y), (x + dx, y), (x, y + dy)) for c in (z, z + depth)
    )
    return points, abs(dx * dy) * depth / 2


def reference(key):
    gain, loss = {}, {}
    planes = []
    for name, (joint, back, tip, old, pilot, shift) in PANELS.items():
        if key in PANELS and key != name:
            continue
        cheek = key in PANELS
        z, height = (1350, 100) if cheek else (FORMERS[key], 12)
        # Full-height addition to each panel, with reciprocal layer-only
        # deductions on both formers. All notch transfers net to zero.
        pts, volume = prism(tip, back, old - tip, joint - back, z, height)
        (gain if cheek else loss)[pts] = volume
        planes.append((tip, joint, back, z, height, 1 if cheek else -1))
        for level in FORMERS.values() if cheek else (z,):
            for x, left in ((pilot - 13, True), (pilot + 13, False)):
                planes.append((x, joint, back, level, 12, 1 if left == cheek else -1))
                for y, half in ((joint, shift), (back, -shift)):
                    pts, volume = prism(x, y, half, (joint + back) / 2 - y, level, 12)
                    # Panel to left of the notch gains at its inboard half.
                    added = ((y == back) == left) == cheek
                    (gain if added else loss)[pts] = volume
    return gain, loss, planes


def check_planes(shape, planes):
    faces = {corners(f): f for f in shape.Faces if isinstance(f.Surface, Part.Plane)}
    for x, y0, y1, z, height, sign in planes:
        expected = coordinates((x, y, t) for y in (y0, y1) for t in (z, z + height))
        need(expected in faces, f"Missing square land X{x} Y{y0} Z{z}")
        face = faces[expected]
        need(
            len(face.Edges) == 4
            and abs(face.Area - 12 * height) < EPS
            and (face.normalAt(0, 0) - App.Vector(sign, 0, 0)).Length < 1e-8,
            "Damaged square land",
        )


def openings(shape):
    """Compare holes, reliefs and curved walls in the same frame as the parent."""
    return Counter(
        (f.Surface.TypeId, corners(f), coordinates([f.CenterOfMass]), round(f.Area, 6))
        for f in shape.Faces
        if not isinstance(f.Surface, Part.Plane)
    )


def verify_split(pieces, expected):
    seen = set()
    for solid in pieces:
        pts = corners(solid)
        need(
            pts in expected
            and pts not in seen
            and len(solid.Faces) == 5
            and all(isinstance(f.Surface, Part.Plane) for f in solid.Faces)
            and abs(solid.Volume - expected[pts]) < EPS
            and solid.isValid(),
            "Unexpected split solid",
        )
        seen.add(pts)
    need(seen == set(expected), "Missing split solid")


def compare(key, base, revised):
    gain, loss, planes = reference(key)
    check_planes(revised, planes)
    kept = openings(base)
    need(kept and kept == openings(revised), key + " altered curved face")
    need(
        len(base.Faces) == len(revised.Faces)
        and len(base.Vertexes) == len(revised.Vertexes),
        key + " topology",
    )
    union, (a, b) = base.Solids[0].generalFuse([revised.Solids[0]])
    shares = [first for first in a if any(first.isSame(second) for second in b)]
    need(
        len(shares) == 1 and len(union.Solids) == len(gain) + len(loss) + 1,
        key + " unexpected partition",
    )
    verify_split([s for s in a if not s.isSame(shares[0])], loss)
    verify_split([s for s in b if not s.isSame(shares[0])], gain)
    delta = revised.Volume - base.Volume
    need(abs(delta - sum(gain.values()) + sum(loss.values())) < EPS, key + " volume")
    return {
        "square_lands": len(planes),
        "retained_nonplanar_faces": sum(kept.values()),
        "added_regions": len(gain),
        "removed_regions": len(loss),
        "added_mm3": sum(gain.values()),
        "removed_mm3": sum(loss.values()),
        "net_mm3": delta,
    }


def require_parts(shapes):
    need(set(shapes) == PANELS.keys() | FORMERS.keys(), "Missing S1 part")
    for key, shape in shapes.items():
        need(shape.isValid() and len(shape.Solids) == 1, key + " solid")


def controls(base, revised):
    def reject(fn, message):
        try:
            fn()
        except ValueError as err:
            need(message in str(err), "Unexpected rejection " + str(err))
        else:
            raise ValueError("Defect accepted " + message)

    reject(
        lambda: require_parts({k: v for k, v in revised.items() if k != NORTH}),
        "Missing S1 part",
    )
    for key in (NORTH, SOUTH, *FORMERS):
        reject(
            lambda key=key: check_planes(base[key], reference(key)[2]),
            "Missing square land",
        )

    # Remove one upper corner and obstruct one existing pilot in private solids.
    panel = revised[NORTH]
    chip = panel.cut(Part.makeBox(1, 1, 1, App.Vector(502.8, 2004.5, 1449.5)))
    need(chip.isValid() and chip.Volume < panel.Volume, "Invalid chip")
    reject(lambda: check_planes(chip, reference(NORTH)[2]), "Missing square land")
    fill = panel.fuse(Part.makeCylinder(1, 2, App.Vector(432.770675, 1999, 1436)))
    need(fill.isValid() and fill.Volume > panel.Volume, "Invalid plug")
    reject(lambda: compare(NORTH, base[NORTH], fill), "altered curved face")
    return [
        "missing north panel",
        "reverted north",
        "reverted south",
        "reverted upper",
        "reverted lower",
        "chipped tip",
        "obstructed pilot",
    ]


def load(data, path):
    path.write_bytes(data)
    doc = App.openDocument(str(path))
    try:
        doc.recompute()
        need(
            len(doc.Objects) == 647
            and all("Invalid" not in o.State for o in doc.Objects),
            "Recompute",
        )
        shapes = {
            obj.Name: obj.Shape.copy()
            for obj in doc.Objects
            if obj.Name in PANELS.keys() | FORMERS.keys()
        }
        require_parts(shapes)
        return shapes
    finally:
        App.closeDocument(doc.Name)


def main(path, output):
    parent = BASE.read_bytes()
    candidate = path.read_bytes()
    need(sha256(parent).hexdigest() == LOCK and not output.exists(), "Parent or output")
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    with tempfile.TemporaryDirectory() as root:
        base = load(parent, Path(root) / "source.FCStd")
        revised = load(candidate, Path(root) / "proposed.FCStd")
    report = {
        "status": "PASS",
        "assembly": sha256(candidate).hexdigest(),
        "parent": LOCK,
        "checker": sha256(Path(__file__).read_bytes()).hexdigest(),
        "FreeCAD": App.Version()[:3],
        "OCCT": Part.OCC_VERSION,
        "parts": {k: compare(k, base[k], revised[k]) for k in sorted(base)},
        "defects_rejected": controls(base, revised),
    }
    need(path.read_bytes() == candidate and BASE.read_bytes() == parent, "Input drift")
    with output.open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
