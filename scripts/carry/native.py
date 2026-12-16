"""Reopen the delivery, rebuild the frame and compare the panel and wiring."""

import json
import sys
from pathlib import Path

import FreeCAD as App
import Part
from carry import frame_native, panel_native, wiring_native
from carry.register import BASE, require, sites
from r14.plan import stock
from r15 import native


def inspect_copy(path, count):
    doc = App.openDocument(str(path))

    def snapshot():
        return {
            o.Name: o.Shape.copy() for o in doc.Objects if o.TypeId == "Part::Feature"
        }

    before = snapshot()
    for key in before:
        doc.getObject(key).touch()
    doc.recompute()
    require(
        len(doc.Objects) == count
        and all("Invalid" not in o.State for o in doc.Objects)
        and before.keys() == snapshot().keys(),
        "Native inventory or recompute drift",
    )
    for name, shape in before.items():
        solved = doc.getObject(name).Shape
        require(
            shape.Placement.isSame(solved.Placement, 1e-8),
            "Recomputed placement " + name,
        )
        frame_native._same(shape, solved, name)
    return doc


def reject(fn, reason):
    try:
        fn()
    except ValueError as exc:
        require(reason in str(exc), f"Unexpected failure {exc}")
        return
    raise ValueError("Escaped control " + reason)


def run(frame, panel, out):
    refs = sites()
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Native runtime",
    )
    base_path = out.parent / "Parent.FCStd"
    with base_path.open("xb") as stream:
        stream.write(BASE.read_bytes())
    base = native.solve(base_path, 647)
    doc = inspect_copy(frame, 674)
    board = inspect_copy(panel, 30)
    require(
        len(
            {
                o.Name
                for o in doc.Objects
                if o.TypeId == "Part::Feature" and o.Visibility
            }
        )
        == 398,
        "Hidden assembly geometry",
    )
    require(
        all(o.Visibility for o in board.Objects if hasattr(o, "WebPair")),
        "Hidden panel plate",
    )
    controls = []
    # Challenge the same validators using scratch geometry. Never save these changes.
    for host in ("02A-03", "08D-02"):
        web = stock()[host]["cad_object"]
        start = doc.getObject(web).Shape
        centre = (
            App.Vector(667.5, 489, 1350)
            if host == "02A-03"
            else App.Vector(711.5, 445, 1350)
        )
        damaged = start.cut(Part.makeCylinder(1, 20, centre))
        reject(
            lambda host=host, web=web, damaged=damaged: wiring_native._check_excluded(
                host, base.getObject(web).Shape, damaged
            ),
            "Unexpected work at station 16",
        )
        controls.append("orphan pilot " + host)
    partial = refs.copy()
    del partial["01D-02/05D-10"]
    reject(lambda: frame_native._register(doc, partial), "Diamond station selection")
    controls.append("missing 20")
    result = {
        "FreeCAD": App.Version()[:3],
        "OCCT": Part.OCC_VERSION,
        "rejected": controls,
        "frame": frame_native.check(doc, base, refs),
        "wiring": wiring_native.check(doc, base, refs),
        "panel": panel_native.check(board, doc, refs),
    }
    for obj in (base, board, doc):
        App.closeDocument(obj.Name)
    with out.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
