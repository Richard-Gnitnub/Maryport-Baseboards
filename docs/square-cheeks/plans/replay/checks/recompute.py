"""Reopen and check every shape in the presentation copy, without saving."""

import FreeCAD as App
import Part
from pathlib import Path
import hashlib
import tempfile
import sys
import shutil
import json

src = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    file = Path(tmp) / "Study.FCStd"
    shutil.copyfile(src, file)
    doc = App.openDocument(str(file))
    shapes = [o for o in doc.Objects if o.TypeId == "Part::Feature"]
    assert len(shapes) == 372 and len(doc.Objects) == 647

    def inventory():
        return {
            o.Name: (
                o.Visibility,
                o.Shape.Volume,
                len(o.Shape.Solids),
                o.Shape.BoundBox.Center.x,
                o.Shape.BoundBox.Center.y,
                o.Shape.BoundBox.Center.z,
            )
            for o in shapes
        }

    initial = inventory()
    doc.recompute()
    final = inventory()
    broken = [
        o.Name
        for o in shapes
        if o.Shape.isNull() or not o.Shape.isValid() or "Invalid" in o.State
    ]
    assert initial == final and all(o.Visibility for o in shapes)
    print(
        json.dumps(
            dict(
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                FreeCAD=App.Version()[:3],
                OCCT=Part.OCC_VERSION,
                unchanged=len(final),
                invalid=broken,
            ),
            indent=2,
        )
    )
    App.closeDocument(doc.Name)
    assert not broken
