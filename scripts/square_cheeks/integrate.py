"""Apply the approved square ends to a separate, complete Maryport assembly.

Run using FreeCAD Python from the repository root, with scripts/ on PYTHONPATH:
python -B integrate.py FRESH_OUTPUT_FOLDER
"""

import json
import runpy
import shutil
import sys
import tempfile
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
import FreeCAD as App
import Part
from parallel_web.preserve import equivalent

ROOT = Path.cwd()
DOC = ROOT / "docs/square-cheeks"
PARENT = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
VISIBLE = DOC / "plans/FreeCAD/Maryport-All-visible.FCStd"
SOURCES = {
    PARENT: "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3",
    VISIBLE: "e1049e7ae408658f5fc3fcc04298526c53d6a11a7daba9f2b8e2b9a82c9518e6",
    DOC
    / "measure.py": "ddf4706ec025d9d36836dddf56e0f1c44c3211923dbb65d9907adc7e332d3462",
    DOC
    / "sections.json": "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075",
}
STOPS = {"C1": (40, 69), "C2": (38, 67), "C3": (45, 77)}
CHANGED = {
    f"Module_{pair}{half}{tail}"
    for pair in STOPS
    for half in "AB"
    for tail in ("MatingCheek", "UpperFormer", "LowerFormer")
}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def lock():
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "runtime"
    )
    for path, h in SOURCES.items():
        need(digest(path) == h, path.name)


def inventory(z):
    nodes = ET.fromstring(z.read("Document.xml")).find("ObjectData")
    need(
        len(nodes) == 647
        and len(set(z.namelist())) == len(z.namelist())
        and z.testzip() is None,
        "corrupt archive",
    )
    objects = {o.get("name"): o for o in nodes}
    shapes = {
        k: item.get("file")
        for k, o in objects.items()
        if (item := o.find('Properties/Property[@name="Shape"]/Part')) is not None
    }
    need(
        len(objects) == 647
        and len(set(shapes.values())) == len(shapes) == 372
        and set(shapes.values()) == {n for n in z.namelist() if n.endswith(".brp")},
        "shape assignment",
    )
    return shapes, {
        k: o.find('Properties/Property[@name="Visibility"]/Bool').get("value")
        for k, o in objects.items()
        if o.find('Properties/Property[@name="Visibility"]/Bool') is not None
    }


def apply(doc):
    m = runpy.run_path(str(DOC / "measure.py"))
    survey = json.loads((DOC / "sections.json").read_bytes())["ends"]
    replacements = {}
    for pair, (upper, lower) in STOPS.items():
        cheeks = [doc.getObject("Module_" + pair + h + "MatingCheek") for h in "AB"]
        origin, axis, n = m["basis"](*[o.Shape for o in cheeks], pair)
        for side, cheek, normal in zip("AB", cheeks, (n, -n), strict=True):
            frame = origin, axis, normal
            body = cheek.Shape
            for layer, z, top, stop in [
                ("Upper", 1438, 1450, upper),
                ("Lower", 1350, 1350, lower),
            ]:
                row = survey[pair + side + layer]
                rail = doc.getObject(row["former"])
                need(
                    row["setback"] == stop
                    and row["cheek"] == cheek.Name
                    and row["former"] == f"Module_{pair}{side}{layer}Former",
                    "pair identity",
                )
                c = m["end_profile"](cheek.Shape, frame, top, False)
                f = m["end_profile"](rail.Shape, frame, top, True)
                for points, key in [(c, "current"), (f, "mating")]:
                    need([m["vec"](p) for p in points] == row[key], "source profile")
                trim = m["change"](frame, c, stop, z)
                fill = m["change"](frame, f, stop - 0.012, z)
                shortened = body.cut(trim)
                extended = rail.Shape.fuse(fill)
                need(
                    abs(body.Volume - shortened.Volume - row["trim_mm3"]) < 1e-5,
                    "trim " + cheek.Name,
                )
                need(
                    abs(extended.Volume - rail.Shape.Volume - row["add_mm3"]) < 1e-5,
                    "fill " + rail.Name,
                )
                replacements[rail.Name] = extended
                body = shortened
            replacements[cheek.Name] = body
            print("Rebuilt", cheek.Name, flush=True)
    need(set(replacements) == CHANGED, "changed scope")
    for key, shape in replacements.items():
        need(shape.isValid() and len(shape.Solids) == 1, key)
        doc.getObject(key).Shape = shape
    doc.Label = "Maryport · Square cheek ends"
    doc.Comment = "Item 5. Six square-ended mating cheeks and twelve matching former shoulders. Manufacturing blocked."
    doc.recompute()
    need(
        len(doc.Objects) == 647 and not any("Invalid" in o.State for o in doc.Objects),
        "solve",
    )


def build(out):
    lock()
    out.mkdir()
    target = out / "Curves_Assembly.FCStd"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        source = Path(shutil.copyfile(VISIBLE, work / "Source.FCStd"))
        need(digest(source) == SOURCES[VISIBLE], "staging")
        raw = work / "Raw.FCStd"
        doc = App.openDocument(str(source))
        try:
            doc.recompute()
            apply(doc)
            doc.saveAs(str(raw))
        finally:
            App.closeDocument(doc.Name)
        with ZipFile(PARENT) as base, ZipFile(VISIBLE) as gui, ZipFile(raw) as new:
            shapes, vis = inventory(gui)
            need(
                inventory(base)[0] == shapes and inventory(new) == (shapes, vis),
                "native inventory or visibility",
            )
            unchanged = {file for key, file in shapes.items() if key not in CHANGED}
            for file in unchanged:
                a, b = base.read(file), new.read(file)
                need(a == b or equivalent(a, b), "unexpected edit " + file)
            with ZipFile(target, "x", compression=ZIP_DEFLATED) as z:
                for file in new.namelist():
                    z.writestr(file, (base if file in unchanged else new).read(file))
                for file in gui.namelist():
                    if file not in base.namelist() and file not in new.namelist():
                        z.writestr(file, gui.read(file))
            with ZipFile(target) as final:
                need(inventory(final) == (shapes, vis), "final archive")
                need(
                    final.read("GuiDocument.xml") == gui.read("GuiDocument.xml"), "view"
                )
                need(
                    {k for k, f in shapes.items() if base.read(f) != final.read(f)}
                    == CHANGED,
                    "unexpected changes",
                )
    lock()
    print("Saved", target.name, digest(target), flush=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
