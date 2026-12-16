"""Preview square S1 panel ends and C3 rear tabs on a separate, complete Maryport assembly.

Run using FreeCAD Python from the repository root, with scripts/ on PYTHONPATH:
python -B integrate.py FRESH_OUTPUT_FOLDER
"""

import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import amendment
import FreeCAD as App
import Part
import rear
from parallel_web.preserve import equivalent

ROOT = Path.cwd()
PARENT = ROOT / "sources/Western/Curves_Assembly.FCStd"
SOURCES = {PARENT: "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"}
CHANGED = {
    "Frame_S1JoinC1_S1",
    "Frame_S1JoinS1_C2",
    "Frame_S1LowerFormer",
    "Frame_S1UpperFormer",
} | {
    f"Module_C3{side}{role}"
    for side in "AB"
    for role in ("MatingCheek", "UpperFormer", "LowerFormer")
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
    replacements = {**amendment.changes(doc), **rear.changes(doc)}
    need(len(replacements) == 10, "affected scope")
    need(set(replacements) == CHANGED, "changed scope")
    for key, shape in replacements.items():
        need(shape.isValid() and len(shape.Solids) == 1, key)
        doc.getObject(key).Shape = shape
    doc.Label = "Maryport · Square ends · Review"
    doc.Comment = "Review only. S1 panel ends and notches, C3 rear tabs and matching seats. Manufacturing blocked."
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
