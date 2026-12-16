"""Slice only a staged copy. Run under isolated FreeCAD 1.1.4 from repository root."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part

V = App.Vector
STOCK = Path(
    "sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json"
)
RULE = Path("docs/crossings/rule.json")
WALLS = {
    "C1A": "09D-02",
    "C1B": "01D-05",
    "C2A": "02D-02",
    "C2B": "09C-01",
    "C3A": "06D-05",
    "C3B": "07D-04",
}
LAYERS = {"Upper": (1444, 1450), "Lower": (1356, 1350)}
AXES = {"+X": (1, 0), "-X": (-1, 0), "+Y": (0, 1), "-Y": (0, -1)}


def need(test, text):
    if not test:
        raise ValueError(text)


def verify(path, digest):
    need(
        sha256(path.read_bytes()).hexdigest() == digest,
        "Identity mismatch " + path.name,
    )


def path(wire):
    points = wire.discretize(Deflection=0.015)
    need(len(points) >= 4 and (points[0] - points[-1]).Length < 0.0001, "Open profile")
    return "M" + " ".join(f"{p.x:.3f},{-p.y:.3f}" for p in points[:-1]) + "Z"


def section(shape, z):
    slab = Part.makePlane(3000, 3600, V(-10, -10, z))
    return "".join(path(w) for f in shape.common(slab, 1e-7).Faces for w in f.Wires)


def end(shape, axis):
    b = shape.BoundBox
    dx, dy = axis
    x = b.XMin if dx == 1 else b.XMax if dx == -1 else b.Center.x
    y = b.YMin if dy == 1 else b.YMax if dy == -1 else b.Center.y
    return x, y


def connections(web, rail, tip, axis, layer):
    """Identify flush finger faces and coincident socket centres on the exterior.
    Only count countersinks matched to a web pilot on the specified layer.
    """
    dx, dy = axis
    x, y = tip
    z, outside = LAYERS[layer]
    midpoint = V(x, y, outside)
    vector = V(dx, dy, 0)
    side = V(-dy, dx, 0)
    across = Part.makeLine(midpoint - side * 6, midpoint + side * 6)
    face = max(
        (
            f
            for f in rail.Faces
            if f.BoundBox.ZLength < 1e-6 and abs(f.BoundBox.ZMin - outside) < 1e-6
        ),
        key=lambda f: f.Area,
    )
    need(
        Part.Face(face.OuterWire).isInside(midpoint, 1e-6, False), "Tip outside former"
    )
    info = {
        "inset": round(across.distToShape(face.OuterWire)[0], 5),
        "fingers": [],
        "pilots": [],
    }
    inside = 1 if z < 1400 else -1
    for w in face.Wires:
        b = w.BoundBox
        c = b.Center
        d = (c - midpoint).dot(vector)
        if abs((c - midpoint).dot(side)) > 0.001 or not 0 < d < 115:
            continue
        station = round(d, 6)
        if 10 < max(b.XLength, b.YLength) < 15:
            matches = [
                f
                for f in web.Faces
                if f.BoundBox.ZLength < 1e-6 and (f.BoundBox.Center - c).Length < 0.001
            ]
            need(len(matches) == 1, f"Missing web face {c}")
            box = matches[0].BoundBox
            width = box.XLength if dx else box.YLength
            need(abs(matches[0].Area - width * 12) < 0.001, "Finger face area")
            info["fingers"].append([station, round(width, 6)])
        elif abs(b.XLength - 6.2) < 0.0001 and abs(b.YLength - 6.2) < 0.0001:
            # A nearby unrelated seat can be present. Require a matching web pilot.
            pilot = [
                f
                for f in web.Faces
                if isinstance(f.Surface, Part.Cylinder)
                and abs(f.Surface.Radius - 1) < 1e-5
                and f.BoundBox.ZLength > 13
                and abs(f.BoundBox.Center.x - c.x) < 1e-5
                and abs(f.BoundBox.Center.y - c.y) < 1e-5
                and abs(
                    (f.BoundBox.ZMin if inside == 1 else f.BoundBox.ZMax)
                    - (outside + 12 * inside)
                )
                < 1e-5
            ]
            if pilot:
                info["pilots"].append(station)
    info["fingers"].sort()
    info["pilots"].sort()
    return info


def extract(doc, stock, rules):
    runs = {}
    for run, wall in WALLS.items():
        pre = "Module_" + run
        row = runs[run] = {
            "parts": [],
            "ends": {},
            "wall": wall,
            "clip": run in ("C1A", "C2A"),
        }
        for obj in doc.Objects:
            if not obj.Name.startswith(pre) or obj.TypeId != "Part::Feature":
                continue
            name = obj.Name[len(pre) :]
            if not name.startswith(
                (
                    "Web",
                    "UpperFormer",
                    "LowerFormer",
                    "Join",
                    "Perimeter",
                    "MatingCheek",
                )
            ):
                continue
            part = stock[obj.Name]
            role = (
                "former"
                if name.endswith("Former")
                else "web"
                if name.startswith("Web")
                else "wall"
                if part == wall
                else "other"
            )
            record = {"name": name, "id": part, "role": role}
            shape = obj.Shape
            need(len(shape.Solids) == 1 and shape.isValid(), "Defective solid " + part)
            if role != "former":
                record["context"] = section(shape, 1417)
            for layer, (z, _) in LAYERS.items():
                if role != "former" or group_name(layer) == name:
                    record[layer] = section(shape, z)
            row["parts"].append(record)
        for entry in rules:
            site = entry["end"]
            if not site.startswith(run):
                continue
            number = site[3:]
            name = pre + "Web" + number + "_1"
            need(stock[name] == entry["part"], "Changed web ID " + site)
            web = doc.getObject(name).Shape
            axis = AXES[entry["axis"]]
            point = end(web, axis)
            item = row["ends"][number] = {
                "id": stock[name],
                "tip": [round(v, 6) for v in point],
                "axis": list(axis),
            }
            for layer in LAYERS:
                rail = doc.getObject(pre + group_name(layer)).Shape
                item[layer] = connections(web, rail, point, axis, layer)
    return runs


def group_name(layer):
    return layer + "Former"


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("source", type=Path)
    args.add_argument("digest")
    args.add_argument("out", type=Path)
    opts = args.parse_args()
    verify(STOCK, "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7")
    verify(RULE, "ddeb71a3002399b6810b6e390060920e4a576011287fdc6404632de6f86a6d87")
    verify(opts.source, opts.digest)
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Native runtime",
    )
    registry = {
        p["cad_object"]: p["part_id"] for p in json.loads(STOCK.read_bytes())["parts"]
    }
    for run, part in WALLS.items():
        number = "04" if run.startswith("C1") else "01"
        registry[f"Module_{run}Perimeter{number}_1"] = part
    sites = json.loads(RULE.read_bytes())["ends"]
    with TemporaryDirectory() as tmp:
        model = Path(tmp) / opts.source.name
        copyfile(opts.source, model)
        verify(model, opts.digest)
        document = App.openDocument(str(model))
        need(len(document.Objects) == 651, "Inventory mismatch")
        before = extract(document, registry, sites)
        document.recompute()
        after = extract(document, registry, sites)
        need(after == before, "Profiles or measurements changed after recomputation")
        App.closeDocument(document.Name)
    verify(opts.source, opts.digest)
    report = {
        "sha": opts.digest,
        "runs": after,
        "freecad": "1.1.4",
        "occt": Part.OCC_VERSION,
        "recomputation": "PASS",
    }
    with opts.out.open("x") as output:
        json.dump(report, output, separators=(",", ":"), allow_nan=False)
