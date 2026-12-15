"""C2 plan study. Read a staged Web 07 file. Never edit or save a FreeCAD document."""

import json
import sys
from hashlib import sha256
from math import cos, sin
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part

MODEL = Path(__file__).resolve().parents[2] / "sources/Web07/Curves_Assembly.FCStd"
SHA = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
BASE = "1d5e5c12efc9376e290dd06d07bfe1256a75db65"
V = App.Vector
TARGET = 50.0
LIMIT = 40.0
LOCATIONS = {
    "C2A": ("08", "01A-05", "05D-05", 40, 56),
    "C2B": ("03", "02A-03", "06D-01", 54, 76),
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def xy(v):
    return [round(n, 6) for n in (v.x, v.y)]


def rim_path(rim, corner, up):
    # Walk from the actual common end of both cheeks to beyond the drawing crop.
    p = corner
    points = [xy(p)]
    while p.y < 736 if up else p.x < 746:
        links = []
        for e in rim.Edges:
            a, b = [v.Point for v in e.Vertexes]
            if (p - b).Length < 1e-5:
                a, b = b, a
            if (p - a).Length < 1e-5 and (b.y > p.y + 1e-5 if up else b.x > p.x + 1e-5):
                links.append((e, b))
        need(len(links) == 1, "Glue edge continuity")
        edge, q = links[0]
        samples = edge.discretize(Deflection=0.002)
        if (samples[0] - p).Length > 1e-5:
            samples.reverse()
        need(
            (samples[0] - p).Length < 1e-5 and (samples[-1] - q).Length < 1e-5,
            "Arc sense",
        )
        points.extend(xy(v) for v in samples[1:])
        p = q
    return points


def inset(region, centre, across):
    edge = Part.makeLine(centre - across * 6, centre + across * 6)
    gap = edge.distToShape(region.OuterWire)[0]
    return gap if region.isInside(centre, 1e-7, False) else -gap


def solve(region, cheek, z, up, across):
    # C2A has parallel faces. C2B touches the circular part of the 50 mm
    # offset. Parameterise its near corner, measuring the angle below +X.
    def centre(t):
        if up:
            return V(t, cheek.YMax + 6 + TARGET, z)
        return V(cheek.XMax + 6 + TARGET * cos(t), cheek.YMin - TARGET * sin(t), z)

    a, b = (588, 615) if up else (0.96, 0.65)
    need(
        inset(region, centre(a), across) > 2 > inset(region, centre(b), across),
        "Bad tip bracket",
    )
    for _ in range(40):
        mid = (a + b) / 2
        if inset(region, centre(mid), across) > 2:
            a = mid
        else:
            b = mid
    return centre((a + b) / 2)


def web_position(doc, m):
    number, web_id, cheek_id, high, low = LOCATIONS[m]
    up = m == "C2A"
    across = V(0, 1, 0) if up else V(1, 0, 0)
    along = V(1, 0, 0) if up else V(0, 1, 0)

    def part(s):
        shape = doc.getObject("Module_" + m + s).Shape
        need(len(shape.Solids) == 1 and shape.isValid(), m + s)
        return shape

    web = part("Web" + number + "_1")
    cheek = part("MatingCheek")
    b = web.BoundBox
    cb = cheek.BoundBox
    need(
        abs((b.YLength if up else b.XLength) - 12) < 1e-6
        and abs(cb.YLength - 12) < 1e-6,
        "Stock width",
    )
    current = V(b.XMax, b.Center.y, 0) if up else V(b.Center.x, b.YMax, 0)
    old_gap = web.distToShape(cheek)[0]
    seams = V(cb.XMax, cb.YMin if up else cb.YMax, 0)
    layers = {}
    for layer, z, station in [("Upper", 1450, high), ("Lower", 1350, low)]:
        rail = part(layer + "Former")
        face = max(
            (
                f
                for f in rail.Faces
                if f.BoundBox.ZLength < 1e-6 and abs(f.CenterOfMass.z - z) < 1e-6
            ),
            key=lambda f: f.Area,
        )
        region = Part.Face(face.OuterWire)
        old = V(current.x, current.y, z)
        trial = solve(region, cb, z, up, across)
        gaps = [inset(region, p, across) for p in (old, trial)]
        need(all(abs(g - 2) < 1e-5 for g in gaps), "Lost tip setback")
        # Compare the actual rear socket copied at the same distance from the
        # revised tip with the unmodified stock. This is a plan check only.
        original = old - along * station
        (slot,) = [
            w for w in face.Wires if (w.BoundBox.Center - original).Length < 1e-4
        ]
        footprint = Part.Face(slot.copy())
        footprint.translate(trial - old)
        available = footprint.common(face).Area
        need(available < footprint.Area - 1e-4, "Expected shoulder review")
        layers[layer] = {
            "tip": xy(trial),
            "setbacks": [round(g, 6) for g in gaps],
            "rear_station": station,
            "rear_socket_mm2": round(footprint.Area, 4),
            "outside_stock_mm2": round(footprint.Area - available, 4),
        }
        glue = rim_path(region.OuterWire, V(seams.x, seams.y, z), up)
        if layer == "Upper":
            contour = glue
        else:
            need(
                glue == contour and layers["Upper"]["tip"] == xy(trial),
                "Layer mismatch",
            )
    x, y = trial.x, trial.y
    # Use the whole stock envelope, extending to the fixed rear plane for
    # this position study. The full 3D cheek includes its end and all rebates.
    prism = (
        Part.makeBox(x, 12, 100, V(0, y - 6, 1350))
        if up
        else Part.makeBox(12, y, 100, V(x - 6, 0, 1350))
    )
    moved = prism.distToShape(cheek)[0]
    need(abs(moved - TARGET) < 1e-5 and old_gap < LIMIT, "Clearance")
    return {
        "web": m + number,
        "id": web_id,
        "cheek": cheek_id,
        "cheek_end": [round(u, 6) for u in (cb.XMax, cb.YMin, cb.YMax)],
        "current": xy(current),
        "proposed": xy(trial),
        "shift": round((trial - current).dot(across), 6),
        "trim": round((current - trial).dot(along), 6),
        "gaps": [round(old_gap, 6), round(moved, 6)],
        "layers": layers,
        "glue": contour,
    }


def main():
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    need(sha256(MODEL.read_bytes()).hexdigest() == SHA, "Parent")
    with TemporaryDirectory() as td:
        temp = Path(td) / MODEL.name
        copyfile(MODEL, temp)
        need(sha256(temp.read_bytes()).hexdigest() == SHA, "Staged copy")
        doc = App.openDocument(str(temp))
        try:
            need(len(doc.Objects) == 651, "Assembly")
            saved = {m: web_position(doc, m) for m in LOCATIONS}
            doc.recompute()
            need(all("Invalid" not in o.State for o in doc.Objects), "Solve")
            need(
                saved == {m: web_position(doc, m) for m in LOCATIONS},
                "Geometry changed on recompute",
            )
        finally:
            App.closeDocument(doc.Name)
    need(sha256(MODEL.read_bytes()).hexdigest() == SHA, "Changed source")
    with Path(sys.argv[1]).open("x") as f:
        json.dump(
            {
                "cad": SHA,
                "commit": BASE,
                "minimum": LIMIT,
                "target": TARGET,
                "parts": saved,
            },
            f,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        )
        f.write("\n")


if __name__ == "__main__":
    main()
