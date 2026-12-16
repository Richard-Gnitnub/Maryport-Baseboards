"""Build item 4 from the approved parent. Save unmodified geometry byte for byte."""

import sys
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App
import Part
from parallel_web.preserve import equivalent
from square_collar.criteria import PARENT, PARTS, SOURCE, archive, locked, transition
from web07.limits import need


def build(target):
    from square_collar.build import apply

    target = Path(target).resolve()
    need(not target.exists() and target.suffix == ".FCStd", "Choose a fresh output")
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "FreeCAD runtime",
    )
    locked()
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "Parent.FCStd"
        raw = Path(tmp) / "Square.FCStd"
        copyfile(SOURCE, src)
        need(sha256(src.read_bytes()).hexdigest() == PARENT, "Staging failed")
        doc = App.openDocument(str(src))
        try:
            doc.recompute()
            apply(doc)
            doc.Label = "Maryport · Square leg collars"
            doc.Comment = "C1-02 and C2-04. Square sleeves under the upper formers. Design only. Machining blocked."
            doc.recompute()
            need(
                len(doc.Objects) == 647
                and all("Invalid" not in o.State for o in doc.Objects),
                "Square solve",
            )
            doc.saveAs(str(raw))
        finally:
            App.closeDocument(doc.Name)
        with ZipFile(SOURCE) as old, ZipFile(raw) as new:
            shapes = transition(old, new)
            keep = {v for k, v in shapes.items() if k not in PARTS}
            for file in keep:
                a, b = old.read(file), new.read(file)
                need(a == b or equivalent(a, b), "Changed unrelated stock " + file)
            with ZipFile(target, "x", compression=ZIP_DEFLATED) as dest:
                for file in new.namelist():
                    dest.writestr(file, (old if file in keep else new).read(file))
            with ZipFile(target) as saved:
                need(
                    all(
                        saved.read(f) == (old if f in keep else new).read(f)
                        for f in new.namelist()
                    ),
                    "Saved stream",
                )
    locked()
    print("Changed BReps", archive(target), flush=True)
    print("Saved", target, sha256(target.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    build(sys.argv[1])
