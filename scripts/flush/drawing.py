"""Read the six visible panels from the recomputed S1 native file. Assembly coordinates in mm."""

import json
from pathlib import Path

import FreeCAD as App
import Part
from flush.source import MODELS, SOURCE
from r14.plan import digest, require

PANELS = ("UpperFormer", "LowerFormer", "Web02", "Web03", "JoinC1_S1", "JoinS1_C2")


def points(wire):
    pts = []
    for e in wire.OrderedEdges:
        if e.Length < 1.0e-6:
            continue
        segment = e.discretize(Deflection=0.10)
        if e.Orientation == "Reversed":
            segment.reverse()
        if pts and (pts[-1] - segment[0]).Length > 0.001:
            if (pts[-1] - segment[-1]).Length < 0.001:
                segment.reverse()
            elif (pts[0] - segment[0]).Length < 0.001:
                pts.reverse()
        require(not pts or (pts[-1] - segment[0]).Length < 0.001, "Open edge")
        pts.extend(segment if not pts else segment[1:])
    require(len(pts) > 3 and (pts[0] - pts[-1]).Length < 0.001, "Open wire")
    return [[round(p.x, 4), round(p.y - 1335, 4), round(p.z - 1350, 4)] for p in pts]


def extract(dest):
    name = "S1_Perimeter.FCStd"
    src = SOURCE / name
    require(digest(src) == MODELS[name], "Wrong S1 drawing source")
    doc = App.openDocument(str(src))
    doc.recompute()
    data = {"sha256": MODELS[name]}
    for part in PANELS:
        n = "Frame_S1" + part
        obj = doc.getObject(n)
        normal = (
            App.Vector(0, 0, 1) if part.endswith("Former") else App.Vector(0, -1, 0)
        )
        face = max(
            (
                f
                for f in obj.Shape.Faces
                if isinstance(f.Surface, Part.Plane)
                and (f.normalAt(0, 0) - normal).Length < 1.0e-6
            ),
            key=lambda f: f.Area,
        )
        data[n] = {
            "outer": points(face.OuterWire),
            "holes": [points(w) for w in face.Wires if not w.isSame(face.OuterWire)],
        }
    App.closeDocument(doc.Name)
    with dest.open("x") as f:
        json.dump(data, f, allow_nan=False)


if __name__ == "__main__":
    extract(Path("surfaces.json"))
