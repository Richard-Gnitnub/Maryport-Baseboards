"""FreeCAD 1.0 worker for the S1 flush 06B sheet and A/B T4 re-fixtures."""

import json
import os
import shutil
import sys
from pathlib import Path

import FreeCAD as App
import Part

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), os.environ["S1_WHEEL"]]
import shapely as sh
from flush import former
from flush.source import MODELS, SOURCE
from r13.profile_checks import read_segments
from r14.plan import require, stock
from run_s1_cam import JOBS
from s1 import cam_native as cam
from s1 import finish_native as finish
from s1 import inner, seat_axes, seat_stock, sheet, sockets

FRAME = "S1_Perimeter.FCStd"
OUT = Path(os.environ["S1_OUT"])


def seats(mark):
    target = seat_stock.local(mark, finish.solids(SOURCE / FRAME, MODELS[FRAME], mark)[mark])
    raw = seat_stock.blank(mark, target, flush=True)
    name, report = finish.trial(OUT, mark, "Seats", raw, target, flush=True)
    return {
        "part": seat_axes.PARTS[mark],
        "register": former.register(mark),
        "jobs": {name: report},
    }


def project():
    solids = finish.solids(SOURCE / FRAME, MODELS[FRAME], "AB")
    models = {}
    for mark, key in seat_axes.PARTS.items():
        matrix = App.Matrix(*(v for line in stock()[key]["rigid_transform"] for v in line))
        shape = solids[mark]
        require(abs(matrix.determinant() - 1) < 1e-9, "Scale in 06B nest")
        shape.transformShape(matrix)
        require(
            shape.isValid()
            and len(shape.Solids) == 1
            and abs(shape.BoundBox.ZMax) < 1e-6
            and abs(shape.BoundBox.ZMin + 12) < 1e-6,
            "Invalid flush former",
        )
        shape.exportBrep(str(Path.cwd() / (key + ".brep")))
        models[key] = shape
    return models


def top(shape):
    (face,) = [f for f in shape.Faces if f.Area > 10000 and abs(f.CenterOfMass.z) < 1e-5]
    wire = face.OuterWire
    require(
        wire.isClosed()
        and wire.isValid()
        and sum(isinstance(e.Curve, Part.Circle) for e in wire.Edges) == 5,
        "Missing curved rim",
    )
    result = Part.Face(wire)
    if result.normalAt(0, 0).z < 0:
        result.reverse()
    return result


def build(models, records):
    src = JOBS / sheet.FILES[True]
    local = Path.cwd() / src.name
    shutil.copyfile(src, local)
    doc = App.openDocument(str(local))
    try:
        original = cam.paths(doc)
        doc.Label = former.NAME.removesuffix(".FCStd")
        doc.Job.Label = "Stage 2 · 06B · S1 flush curved formers"
        doc.Job.Description = (
            "Review only. Complete fixture job, check park and secure stock first. "
            "T1 split exterior with 0.017 mm allowance. Release, finish, inspect and re-register "
            "before separate T4 seats. Manufacturing blocked."
        )
        for rec in records:
            key = rec.part_id
            part = doc.getObject(rec.model)
            part.Shape = models[key]
            part.S1ModelSHA256 = MODELS[FRAME]
            part.GeometryStatus = "S1 flush trial, manufacturing blocked"
            tab = doc.getObject("Tabs" + key.replace("-", "_"))
            op = tab.Base
            ((ref, _),) = op.Base
            ref.Shape = top(models[key])
            op.SplitArcs = True
            op.OffsetExtra = former.ALLOWANCE
            op.touch()
            tab.Positions = [App.Vector(*p) for p in former.tabs()[tab.Name]]
            tab.touch()
        bore = doc.ApprovedBores001
        ((ref, _),) = bore.Base
        bore.Base = []
        faces = [
            f
            for f, xy in zip(ref.Shape.Faces, sheet.holes(True), strict=True)
            if tuple(xy) not in former.RETIRED
        ]
        require(len(faces) == 24, "Flush clearance count")
        ref.Shape = Part.makeCompound(faces)
        ref.Label = "S1 · 24 through bores"
        bore.Base = [(ref, ["Face" + str(i + 1) for i in range(24)])]
        bore.Label = "S1 · 24 retained clearances · Ø3.5"
        bore.touch()
        doc.recompute()
        require(not any("Invalid" in o.State for o in doc.Objects), "Invalid flush CAM")
        doc.saveAs(str(OUT / former.NAME))
        return original
    finally:
        App.closeDocument(doc.Name)


def controls(doc, original, contours):
    """Use pre-change paths and a scratch copy of the actual FreeCAD operation."""

    def reject(check, reason):
        try:
            check()
        except ValueError as exc:
            require(str(exc) == reason, "Unexpected profile rejection " + str(exc))
        else:
            raise ValueError("Accepted invalid path " + reason)

    tag = doc.Tabs06B_02
    op = tag.Base

    def compare(raw):
        return former.outer(raw, tag.Name, contours["06B-02"], contours["06B-01"])

    reject(lambda: compare(original[tag.Name]), "Flush path departs from CAD")
    reject(lambda: former.clearance(original["ApprovedBores001"]), "Unwanted E clearance")
    op.SplitArcs = False
    op.OffsetExtra = 0
    doc.recompute()
    reject(lambda: read_segments(cam.paths(doc)[tag.Name]), "invalid XY arc")
    op.SplitArcs = True
    op.OffsetExtra = former.ALLOWANCE + 0.08
    doc.recompute()
    reject(lambda: compare(cam.paths(doc)[tag.Name]), "Flush path departs from CAD")
    return former.CONTROLS


def sheet_job():
    models = project()
    records = cam.references(True)
    hashes = cam.native_source_fingerprints(records)
    original = build(models, records)
    contours = {
        key: sh.Polygon([p[:2] for p in top(s).OuterWire.discretize(Deflection=0.0001)])
        for key, s in models.items()
    }
    require(all(poly.is_valid for poly in contours.values()), "Invalid perimeter target")
    doc = App.openDocument(str(OUT / former.NAME))
    try:
        checked = []
        results = {"boundaries": {key: inner.boundary(s) for key, s in models.items()}}
        for mode in ("saved", "recomputed"):
            if mode == "recomputed":
                for obj in doc.Objects:
                    if (
                        "Path" in obj.PropertiesList and obj.Path.Commands
                    ) or "Objects" in obj.PropertiesList:
                        obj.touch()
                doc.recompute()
                require(
                    all(list(o.State) == ["Up-to-date"] for o in doc.Objects), "Stale flush CAM"
                )
            interior = cam.inspect(
                doc,
                True,
                models,
                records,
                hashes,
                checked,
                centres=former.holes(),
                model_sha=MODELS[FRAME],
            )
            paths = cam.paths(doc)
            former.clearance(paths["ApprovedBores001"])
            outer = {}
            for key in sockets.PARTS:
                suffix = key.replace("-", "_")
                tag = doc.getObject("Tabs" + suffix)
                op = tag.Base
                ref = doc.getObject("OutsideReference" + suffix)
                require(
                    op.Base == [(ref, ("Face1",))]
                    and abs(ref.Shape.Area - top(models[key]).Area) < 1e-5
                    and op.Name == "Profile" + suffix
                    and op.Side == "Outside"
                    and op.UseComp
                    and op.SplitArcs
                    and op.OffsetExtra.Value == former.ALLOWANCE
                    and (op.StartDepth.Value, op.FinalDepth.Value, op.StepDown.Value)
                    == (0, -12, 1.5)
                    and op.ToolController == tag.ToolController
                    and tag.PartID == key,
                    "Outside reference or tool " + key,
                )
                (other,) = [k for k in sockets.PARTS if k != key]
                outer[tag.Name] = former.outer(
                    paths[tag.Name], tag.Name, contours[key], contours[other]
                )
            results[mode] = {"inner": interior, "outer": outer, "paths": paths}
            print("PASS flush profiles " + mode, flush=True)
        sheet.compare(results["saved"]["paths"], results["recomputed"]["paths"])
        results["rejected"] = controls(doc, original, contours)
        return results
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    require(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2", "CAM runtime")
    stage = os.environ["S1_MARK"]
    report = sheet_job() if stage == "06B" else seats(stage)
    (OUT / (stage + ".json")).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
