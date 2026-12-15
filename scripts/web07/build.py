"""Rebuild the integrated Web 07 assembly from the retained six-run source."""

import sys
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part
from curves.source import MODEL, SHA
from r14.plan import require
from web07 import c3b, cross, ends


def build(destination):
    target = Path(destination).resolve()
    require(
        target.suffix == ".FCStd" and not target.exists(), "Use a new assembly file"
    )
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Wrong CAD runtime",
    )
    require(
        sha256(MODEL.read_bytes()).hexdigest()
        == SHA
        == "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287",
        "Unrecognised native parent",
    )
    with TemporaryDirectory() as temp:
        source = Path(temp) / "Parent.FCStd"
        copyfile(MODEL, source)
        require(sha256(source.read_bytes()).hexdigest() == SHA, "Staged source")
        doc = App.openDocument(str(source))
        try:
            require(len(doc.Objects) == 651, "Wrong assembly inventory")
            for operation in [ends.apply, c3b.apply, cross.apply]:
                operation(doc)
                print("Applied", operation.__module__, flush=True)
            doc.Label = "Maryport · Web 07 curved perimeter review"
            doc.Comment = "C1–C3 integrated web joints. Design review only. Machining remains blocked."
            doc.recompute()
            require(
                len(doc.Objects) == 651
                and all("Invalid" not in o.State for o in doc.Objects),
                "Assembly recompute",
            )
            doc.saveAs(str(target))
        finally:
            App.closeDocument(doc.Name)
    require(sha256(MODEL.read_bytes()).hexdigest() == SHA, "Changed parent")
    print("Saved", target, sha256(target.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    build(sys.argv[1])
