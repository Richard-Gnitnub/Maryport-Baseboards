"""Verify recomputation and the four C3 rear seats independently of the builder."""

import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part
from western.check_retained import check, compare_openings, need, open_native

PARENT = Path("sources/Western/Curves_Assembly.FCStd")
SHA = "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"
EPS = 1e-5
# Fixed C3 rear centre end, axis and datums in the item 6 assembly frame.
O = App.Vector(2195.0319339102994, 13.999745040091938, 0)
T = App.Vector(0.01596695514965222, 0.9998725200460552, 0)
H = App.Vector(T.y, -T.x, 0)
LAYER = {"Upper": (1438, 23.0, 36.0), "Lower": (1350, 47.0, 60.0)}
SITES = ("Module_C3A", "Module_C3B")
CHANGED = {
    "Frame_S1JoinC1_S1",
    "Frame_S1JoinS1_C2",
    "Frame_S1LowerFormer",
    "Frame_S1UpperFormer",
} | {s + k for s in SITES for k in ("MatingCheek", "UpperFormer", "LowerFormer")}


def change(name, a, b):
    big, small = (a, b) if name.endswith("Cheek") else (b, a)
    need(
        len(a.Solids) == len(b.Solids) == 1 and not small.cut(big).Solids,
        name + " change direction",
    )
    extras = big.cut(small).Solids
    need(len(extras) == (2 if name.endswith("Cheek") else 1), name + " change count")
    return extras


def end(change, side, layer, former):
    z, d, y = LAYER[layer]
    gap = 0.012 if former else 0
    stop = d - gap
    s = -1 if side.endswith("A") else 1
    # Independent analytic trapezoid. All eight vertices must occupy the
    # two retained boundary lines at the original Y and at the new stop.
    pts = [v.Point for v in change.Vertexes]
    need(
        len(pts) == 8
        and len(change.Faces) == 6
        and all(isinstance(f.Surface, Part.Plane) for f in change.Faces),
        "Rear prism topology",
    )
    for p in pts:
        need(min(abs(p.z - z), abs(p.z - z - 12)) < EPS, "Layer")
        need(
            min(abs((p - O).dot(T) - stop), abs(p.y - y + gap)) < EPS, "Rear seat depth"
        )
        u = (p - O).dot(H) * s
        need(min(abs(u), abs(u - 12 - gap)) < EPS, "Transverse extent")
    terminal = [v for v in pts if abs((v - O).dot(T) - stop) < EPS]
    need(
        len(terminal) == 4
        and len({(round((v - O).dot(H), 4), round(v.z, 4)) for v in terminal}) == 4,
        "Square stop",
    )
    edge = [v for v in pts if abs(v.y - y + gap) < EPS and abs(v.z - z) < EPS]
    need(len(edge) == 2, "Rear shoulder")
    width = abs((edge[1] - edge[0]).dot(H))
    expected = width * 12 * sum(stop - (p - O).dot(T) for p in edge) / 2
    need(abs(expected - change.Volume) < EPS, "Rear stock")
    return change.Volume


def verify(old, new):
    result = {}
    for side in SITES:
        name = side + "MatingCheek"
        a, b = [doc.getObject(name).Shape for doc in (old, new)]
        solids = change(name, a, b)
        for layer, (z, d, y) in LAYER.items():
            key = side + layer + "Former"
            c, f = [doc.getObject(key).Shape for doc in (old, new)]
            (region,) = change(key, c, f)
            (trim,) = [p for p in solids if abs(p.BoundBox.ZMin - z) < EPS]
            removed = end(trim, side, layer, False)
            added = end(region, side, layer, True)
            result[key] = {
                "removed_from_cheek_mm3": removed,
                "added_to_former_mm3": added,
                "rear_stop_mm": d,
                "gap_mm": 0.012,
            }
    return result


def main(path, out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    a = PARENT.read_bytes()
    b = path.read_bytes()
    need(sha256(a).hexdigest() == SHA and not out.exists(), "Reference or output")
    with tempfile.TemporaryDirectory() as tmp:
        old, basemap = open_native(a, Path(tmp) / "Parent.FCStd")
        new, trial = open_native(b, Path(tmp) / "Preview.FCStd")
        try:
            need(
                trial.keys() == basemap.keys()
                and {k for k in trial if trial[k] != basemap[k]} == CHANGED,
                "Changed scope",
            )
            check(old, new, basemap)
            openings = {
                name: compare_openings(
                    name, old.getObject(name).Shape, new.getObject(name).Shape
                )
                for name in sorted(CHANGED)
            }
            c3 = verify(old, new)
        finally:
            for doc in (old, new):
                App.closeDocument(doc.Name)
    need(b == path.read_bytes() and a == PARENT.read_bytes(), "File drift")
    with out.open("x") as stream:
        json.dump(
            {
                "assembly": sha256(b).hexdigest(),
                "checker": sha256(Path(__file__).read_bytes()).hexdigest(),
                "parent": SHA,
                "status": "PASS",
                "unchanged": len(trial) - len(CHANGED),
                "valid_after_recompute": len(trial),
                "retained_inner_wires": openings,
                "C3": c3,
            },
            stream,
            indent=2,
        )
        stream.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
