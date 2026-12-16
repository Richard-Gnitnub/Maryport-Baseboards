"""Apply the approved western sweep to a separate, complete Maryport assembly.

Run using FreeCAD Python from the repository root, with scripts/ on PYTHONPATH:
python -B integrate.py FRESH_OUTPUT_FOLDER
"""

import json
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import formers
import FreeCAD as App
import Part
import webs
from parallel_web.preserve import equivalent

ROOT = Path.cwd()
PARENT = ROOT / "sources/SquareCheeks/Curves_Assembly.FCStd"
CURVE = ROOT / "docs/western/curve.json"
SOURCES = {
    PARENT: "5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d",
    CURVE: "08dc8c6be39cebf55c7eb03144ff43896795ea1e050f91ef3132aa45799d2071",
}
CHANGED = {
    formers.sides(site, layer) for site in formers.COUNT for layer in ("Upper", "Lower")
} | set(webs.DIRECTIONS)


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
    plan = json.loads(CURVE.read_bytes())
    replacements = {**formers.apply(doc, plan), **webs.apply(doc, plan)}
    need(len(replacements) == 23, "affected parts")
    need(set(replacements) == CHANGED, "changed scope")
    for key, shape in replacements.items():
        need(shape.isValid() and len(shape.Solids) == 1, key)
        doc.getObject(key).Shape = shape
    doc.Label = "Maryport · Western perimeter"
    doc.Comment = "Item 6. Continuous western rim across both layers, with 13 web ends set back 2 mm. Manufacturing blocked."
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
        source = Path(shutil.copyfile(PARENT, work / "Source.FCStd"))
        need(digest(source) == SOURCES[PARENT], "staging")
        raw = work / "Raw.FCStd"
        doc = App.openDocument(str(source))
        try:
            doc.recompute()
            apply(doc)
            doc.saveAs(str(raw))
        finally:
            App.closeDocument(doc.Name)
        with ZipFile(PARENT) as base, ZipFile(raw) as new:
            shapes, vis = inventory(base)
            need(
                inventory(new) == (shapes, vis),
                "native inventory or visibility",
            )
            unchanged = {file for key, file in shapes.items() if key not in CHANGED}
            for file in unchanged:
                a, b = base.read(file), new.read(file)
                need(a == b or equivalent(a, b), "unexpected edit " + file)
            with ZipFile(target, "x", compression=ZIP_DEFLATED) as z:
                revised = (set(shapes.values()) - unchanged) | {"Document.xml"}
                for file in base.namelist():
                    z.writestr(file, (new if file in revised else base).read(file))
            with ZipFile(target) as final:
                need(inventory(final) == (shapes, vis), "final archive")
                need(
                    final.read("GuiDocument.xml") == base.read("GuiDocument.xml"),
                    "view",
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
