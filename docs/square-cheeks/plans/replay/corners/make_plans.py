"""Create six independent item 5 FreeCAD review plans. No production CAD edits.

Run with FreeCAD 1.1.4 and OCCT 7.8.1 using the Python interpreter:
python -B make_plans.py assembly.FCStd sections.json output [C1 C2 C3]
Keep docs/square-cheeks/measure.py alongside this file. Inputs are read only.
The caller can add GUI attributes and a top camera after this headless pass.
"""

import hashlib
import json
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
EPS = 1e-5
MODEL_SHA = "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
SURVEY_SHA = "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075"
CODE_SHA = "ddf4706ec025d9d36836dddf56e0f1c44c3211923dbb65d9907adc7e332d3462"
BOARDS = {
    "C1A": ("03A-01", "04A-01"),
    "C1B": ("01B-01", "02B-01"),
    "C2A": ("05A-01", "06A-01"),
    "C2B": ("08A-01", "09A-01"),
    "C3A": ("03A-02", "04A-02"),
    "C3B": ("01A-01", "02A-01"),
}
STOPS = {"C1": (69, 40), "C2": (67, 38), "C3": (77, 45)}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def verify(path, digest):
    require(
        hashlib.sha256(path.read_bytes()).hexdigest() == digest, "Identity " + path.name
    )


def band(z, thickness):
    return Part.makeBox(3000, 3500, thickness, V(-50, -50, z))


def feature(doc, meta, source, shape, role, board, label):
    require(shape.isValid() and len(shape.Solids) > 0 and shape.Volume > 0, source.Name)
    obj = doc.addObject("Part::Feature", source.Name)
    require(obj.Name == source.Name, "Native identity")
    obj.Shape = shape
    obj.Label = board + " · " + label
    for key, value in [("Role", role), ("Board", board), ("Source", source.Name)]:
        obj.addProperty("App::PropertyString", key, "Plan")
        setattr(obj, key, value)
    obj.Visibility = True
    meta[obj.Name] = {
        "role": role,
        "board": board,
        "source": source.Name,
        "label": obj.Label,
        "volume": shape.Volume,
        "solids": len(shape.Solids),
    }


def sheet(master, out, m, reference, key, layer):
    upper = layer == "Upper"
    z = 1438 if upper else 1350
    fname = key + "-" + layer
    path = out / (fname + ".FCStd")
    meta_path = out / (fname + ".json")
    require(not path.exists() and not meta_path.exists(), "Choose fresh output")
    doc = App.newDocument("Review" + key + layer)
    doc.Label = "Item 5 trial · " + key + " · " + layer + " plan"
    cheeks = [master.getObject("Module_" + key + side + "MatingCheek") for side in "AB"]
    origin, t, n = m["basis"](cheeks[0].Shape, cheeks[1].Shape, key)
    stop = STOPS[key][upper]
    crop = band(z, 12)
    meta = {}
    changes = []
    for side, board, normal in zip("AB", cheeks, (n, -n), strict=True):
        module = key + side
        row = reference["ends"][module + layer]
        require(
            row["setback"] == stop and row["cheek"] == board.Name, "Survey identity"
        )
        rail = master.getObject(row["former"])
        frame = (origin, t, normal)
        edge = 1450 if upper else 1350
        c = m["end_profile"](board.Shape, frame, edge, False)
        f = m["end_profile"](rail.Shape, frame, edge, True)
        for profile, field in ((c, "current"), (f, "mating")):
            require([m["vec"](p) for p in profile] == row[field], "Native profile")
        trim = m["change"](frame, c, stop, z)
        fill = m["change"](frame, f, stop - 0.012, z)
        stock = board.Shape.common(crop)
        short = stock.cut(trim).removeSplitter()
        # Preserve the split edge between the old shoulder and the addition.
        # Refining this union would also alter distant short edges.
        full = rail.Shape.fuse(fill)
        require(len(full.Solids) == 1, "Shoulder join " + module)
        require(
            abs(stock.Volume - short.Volume - row["trim_mm3"]) < EPS,
            "Stock removal " + module,
        )
        require(
            abs(full.Volume - rail.Shape.Volume - row["add_mm3"]) < EPS,
            "Stock addition " + module,
        )
        feature(
            doc,
            meta,
            rail,
            full,
            "Former",
            module,
            row["layer"] + " former · " + BOARDS[module][upper],
        )
        feature(
            doc,
            meta,
            board,
            short,
            "Cheek",
            module,
            row["part"] + " · square tongues · " + str(stop) + " mm",
        )
        changes.append((frame, row, fill))
    # Use real central sections of the corresponding assembly. Translate
    # only in Z, leaving a 1 mm display gap below the active 12 mm layer.
    level = 1416 if upper else 1378
    context = band(level, 6)
    for obj in master.Objects:
        if obj.TypeId != "Part::Feature" or not obj.Name.startswith("Module_" + key):
            continue
        role = {
            "Half-lapped grid": "Web",
            "Wall panel": "Wall",
            "Straight front wall": "Wall",
            "Seam panel": "Wall",
        }.get(obj.Role)
        if role is None:
            continue
        section = obj.Shape.common(context)
        section.translate(V(0, 0, z - 7 - level))
        module = obj.Name[7:10]
        suffix = obj.Name[10:].split("_")[0]
        feature(doc, meta, obj, section, role, module, suffix + " · context")
    doc.recompute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    # Reopen and check actual section faces and both sides of the seam.
    doc = App.openDocument(str(path))
    try:
        doc.recompute()
        require({o.Name for o in doc.Objects} == set(meta), "Plan contents")
        for obj in doc.Objects:
            info = meta[obj.Name]
            require(
                obj.Visibility
                and "Invalid" not in obj.State
                and obj.Shape.isValid()
                and len(obj.Shape.Solids) == info["solids"]
                and abs(obj.Shape.Volume - info["volume"]) < EPS,
                "Reopen " + obj.Name,
            )
        for frame, row, fill in changes:
            o, axis, normal = frame

            # Find the two perpendicular physical end faces from the reopened
            # model, independently of the old profile point sampling.
            def end_at(name, expected, normal=normal, axis=axis, o=o):
                positions = []
                for face in doc.getObject(name).Shape.Faces:
                    if (
                        not isinstance(face.Surface, Part.Plane)
                        or abs(face.Area - 144) > 0.2
                    ):
                        continue
                    p = face.CenterOfMass
                    if (
                        abs(normal.dot(p - o) - 6) > 0.02
                        or abs(axis.dot(o - p) - expected) > 0.01
                    ):
                        continue
                    if abs(abs(face.normalAt(0, 0).dot(axis)) - 1) < 1e-8:
                        positions.append(axis.dot(o - p))
                require(
                    len(positions) == 1, "Square end " + name + " " + str(positions)
                )
                return positions[0]

            a = end_at(row["cheek"], stop)
            b = end_at(row["former"], stop - 0.012)
            require(abs(a - stop) < EPS and abs(a - b - 0.012) < EPS, "End gap")
            for _, other, _ in changes:
                cheek = doc.getObject(other["cheek"]).Shape
                require(abs(fill.common(cheek).Volume) < EPS, "Paired trim")
        require(abs(changes[0][2].common(changes[1][2]).Volume) < EPS, "Shoulder pair")
    finally:
        App.closeDocument(doc.Name)
    with meta_path.open("x") as stream:
        json.dump(meta, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("PASS", fname, len(meta), "objects", flush=True)


def main(src, sections, out, *keys):
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    mod = Path(__file__).resolve().with_name("measure.py")
    verify(mod, CODE_SHA)
    m = runpy.run_path(str(mod))
    verify(src, MODEL_SHA)
    verify(sections, SURVEY_SHA)
    reference = json.loads(sections.read_bytes())
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        path = shutil.copyfile(src, Path(tmp) / "Reference.FCStd")
        verify(path, MODEL_SHA)
        master = App.openDocument(str(path))
        try:
            master.recompute()
            for k in keys or STOPS.keys():
                for layer in ("Upper", "Lower"):
                    sheet(master, out, m, reference, k, layer)
        finally:
            App.closeDocument(master.Name)
    verify(src, MODEL_SHA)


if __name__ == "__main__":
    main(*[Path(a).resolve() for a in sys.argv[1:4]], *sys.argv[4:])
