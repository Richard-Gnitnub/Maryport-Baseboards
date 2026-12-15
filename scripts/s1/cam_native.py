"""FreeCAD 1.0 worker for the original and widened 06B sheet variants."""

import json
import math
import os
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import FreeCAD as App
import Part
from Path.Op import Custom
from PathScripts import PathUtils

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), os.environ["S1_WHEEL"]]
from r13.profile_checks import same_brep
from r14.plan import digest, require, stock
from run_s1 import MODELS, SOURCE
from s1 import inner, sheet, slot_motion, sockets

sys.path.insert(0, str(sockets.BASE / "Regression"))
from approved_features import (
    feature_inventory,
    native_source_fingerprints,
    verify_complete_features,
)

OUT = Path(os.environ["S1_OUT"])
V = App.Vector


def project():
    """Import the pinned S1 frame directly. Keep the same two nest transforms."""
    frame = SOURCE / "S1_Perimeter.FCStd"
    require(digest(frame) == MODELS[frame.name], "Changed trial")
    staged = Path.cwd() / frame.name
    shutil.copyfile(frame, staged)
    doc = App.openDocument(str(staged))
    models = {}
    try:
        doc.recompute()
        require(len(doc.Objects) == 10, "S1 document")
        for key in sockets.PARTS:
            row = stock()[key]
            matrix = App.Matrix(*(v for line in row["rigid_transform"] for v in line))
            require(abs(matrix.determinant() - 1) < 1e-9, "Scale in nest")
            s = doc.getObject(row["cad_object"]).Shape.copy()
            s.transformShape(matrix)
            require(
                s.isValid()
                and len(s.Solids) == 1
                and abs(s.BoundBox.ZMax) < 1e-6
                and abs(s.BoundBox.ZMin + 12) < 1e-6,
                "S1 former",
            )
            models[key] = s
            s.exportBrep(str(Path.cwd() / (key + ".brep")))
    finally:
        App.closeDocument(doc.Name)
    return models


def references(trial):
    inv, _ = feature_inventory(
        sockets.BASE / "Approved_Features/Feature_Source_Alignment.json", 255
    )
    records = inv[sheet.SHEET]
    require(sorted(rec.part_id for rec in records) == list(sockets.PARTS), "06B inventory")
    if trial:
        for i, rec in enumerate(records):
            path = Path.cwd() / (rec.part_id + ".brep")
            records[i] = replace(rec, reference=path, reference_sha256=digest(path))
    return records


def bores(op):
    """Retain the 24 original circles and add the four trial clearance holes."""
    ((ref, _),) = op.Base
    require(len(ref.Shape.Faces) == 24, "Unexpected through bore count")
    op.Base = []
    faces = list(ref.Shape.Faces)
    for x, y in sheet.additions():
        faces.append(Part.Face(Part.Wire([Part.makeCircle(1.75, V(x, y, -12))])))
    ref.Shape = Part.makeCompound(faces)
    ref.Label = "S1 · 28 through bores"
    op.Base = [(ref, ["Face" + str(i + 1) for i in range(28)])]
    op.Label = "S1 · 24 retained and four new clearance bores · Ø3.5"
    op.touch()


def paths(doc):
    return {
        op.Name: PathUtils.getPathWithPlacement(op).toGCode()
        for j in (doc.JobFixture, doc.Job)
        for op in j.Operations.Group
    }


def generate(doc, trial, models, records):
    job = doc.Job
    doc.Label = sheet.FILES[trial][:-6]
    job.Label = "Stage 2 · 06B · " + ("S1 double fingers" if trial else "original single fingers")
    job.Description = (
        "Review only. Separate fixture job must finish first. Check the parked handoff and secure blank. "
        "T1 needs plunge qualification. Countersinks held. Manufacturing blocked."
    )
    if trial:
        for rec in records:
            part = doc.getObject(rec.model)
            part.Shape = models[rec.part_id]
            part.ApprovedSolidSHA256 = ""
            part.addProperty("App::PropertyString", "S1ModelSHA256", "Review")
            part.S1ModelSHA256 = MODELS["S1_Perimeter.FCStd"]
            part.GeometryStatus = "S1 design trial, manufacturing blocked"
        inner.update(doc, models)
        bores(doc.ApprovedBores001)
    original = job.Operations.Group
    extra = []
    for key, xy in slot_motion.centres(trial).items():
        name = sheet.operation(key)
        op = Custom.Create(name, parentJob=job)
        op.Source = "Text"
        op.Gcode = slot_motion.commands(*xy)
        op.ToolController = doc.ApprovedBores001.ToolController
        op.Label = "Finger slot · " + key
        job.Proxy.addOperation(op)
        extra.append(op)
    job.Operations.Group = [original[0], *extra, *original[1:]]
    doc.recompute()
    require(not any("Invalid" in o.State for o in doc.Objects), "Failed native creation")
    doc.saveAs(str(OUT / sheet.FILES[trial]))


def inspect(doc, trial, models, records, hashes, validated, centres=None, model_sha=None):
    require(
        all(
            j.Fixtures == ["G54"] and not j.PostProcessor and not j.PostProcessorOutputFile
            for j in (doc.JobFixture, doc.Job)
        ),
        "Unexpected setup",
    )
    require(
        [o.Name for o in doc.JobFixture.Operations.Group] == list(sockets.PLAN[:3])
        and [o.Name for o in doc.Job.Operations.Group] == sheet.order(trial),
        "06B operation sequence",
    )
    # Only reuse a completed material comparison on the same BRep and links.
    material = []
    require(len(doc.Job.Model.Group) == 2, "Unexpected CAM clone count")
    for rec in records:
        obj = doc.getObject(rec.model)
        (clone,) = [c for c in doc.Job.Model.Group if c.Objects == [obj]]
        require(obj.SourceCADObject == rec.source, "Source link changed")
        if trial:
            require(
                not obj.ApprovedSolidSHA256 and obj.S1ModelSHA256 == (model_sha or MODELS["S1_Perimeter.FCStd"]),
                "Trial provenance",
            )
        for part in (obj, clone):
            (solid,) = part.Shape.Solids
            require(
                part.Shape.isValid() and len(solid.Faces) == len(part.Shape.Faces),
                "Invalid model or clone",
            )
            material.append(solid.cleaned().exportBrepToString())
    if not validated or not all(same_brep(x, y) for x, y in zip(material, validated, strict=True)):
        verify_complete_features(doc, doc.Job, records, hashes)
        validated[:] = material
    tc = doc.ApprovedBores001.ToolController
    require(
        tc.Tool.Diameter.Value == 3.175
        and tc.ToolNumber == 1
        and tc.Tool.CuttingEdgeHeight.Value >= 12,
        "T1 cutter",
    )
    op = doc.ApprovedBores001
    ((ref, links),) = op.Base
    if centres is None:
        centres = sheet.holes(trial)
    require(
        op.FinalDepth.Value == -12
        and op.StartDepth.Value == 0
        and op.StepDown.Value == 1.5
        and list(links) == ["Face" + str(i + 1) for i in range(len(centres))],
        "Clearance references",
    )
    for face, xy in zip(ref.Shape.Faces, centres, strict=True):
        require(
            math.dist(list(face.CenterOfMass), (*xy, -12)) < 0.00001
            and abs(face.Area - math.pi * 1.75**2) < 1e-6,
            "Clearance position",
        )
    for o in doc.Job.Operations.Group:
        require(
            o.ToolController == tc
            and (
                o.Base.Active and not o.Disabled
                if o.Name.startswith(("Tabs", "InnerTabs"))
                else o.Active
            )
            and o.Path.Commands,
            "Inactive path or unexpected tool " + o.Name,
        )
    for key, xy in slot_motion.centres(trial).items():
        op = doc.getObject(sheet.operation(key))
        require(
            op.Source == "Text"
            and list(op.Gcode) == slot_motion.commands(*xy)
            and op.Label == "Finger slot · " + key,
            "Changed active socket source",
        )
    return inner.verify(doc, models) if trial else {}


def check(doc, trial, models, records, original, hashes, validated):
    saved = paths(doc)
    first = inspect(doc, trial, models, records, hashes, validated)
    for obj in doc.Objects:
        if ("Path" in obj.PropertiesList and obj.Path.Commands) or "Objects" in obj.PropertiesList:
            obj.touch()
    doc.recompute()
    require(all(list(o.State) == ["Up-to-date"] for o in doc.Objects), "Stale CAM objects")
    second = inspect(doc, trial, models, records, hashes, validated)
    require(first == second, "Recomputed aperture drift")
    solved = paths(doc)
    sheet.compare(saved, solved)
    sheet.unchanged(original, saved, trial)
    return {"inner": first, "models": [r.part_id for r in records], "solved": solved}


def main():
    require(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2", "CAM runtime")
    models = project()
    inputs = sockets.BASE / sheet.SHEET
    require(digest(inputs) == sockets.R12, "Input document")
    for trial, filename in reversed(sheet.FILES.items()):
        records = references(trial)
        hashes = native_source_fingerprints(records)
        src = Path.cwd() / filename
        shutil.copyfile(inputs, src)
        doc = App.openDocument(str(src))
        try:
            original = paths(doc)
            generate(doc, trial, models, records)
        finally:
            App.closeDocument(doc.Name)
        validated = []
        for mode in ["built", "retained"]:
            path = (OUT if mode == "built" else SOURCE / "CAM") / filename
            shutil.copyfile(path, src)
            doc = App.openDocument(str(src))
            try:
                result = check(doc, trial, models, records, original, hashes, validated)
            finally:
                App.closeDocument(doc.Name)
            if trial:
                result["boundaries"] = {key: inner.boundary(s) for key, s in models.items()}
            with (OUT / (filename + "." + mode + ".json")).open("x") as f:
                json.dump(result, f, allow_nan=False)
            print("Verified", mode, filename, flush=True)


if __name__ == "__main__":
    main()
