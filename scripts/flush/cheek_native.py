"""FreeCAD worker for the three S1 sheet substitutions. No postprocessor."""

import json
import os
import shutil
import sys
from pathlib import Path

import FreeCAD as App
import Part

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), os.environ["S1_WHEEL"]]
from flush import cheeks
from flush.accept import CORNERS, REMOVED
from flush.source import MODELS, SOURCE
from r14.plan import digest, require, stock
from s1 import rough, sheet
from s1.rough_native import OUT, R14, compare, paths

V = App.Vector


def assembly():
    source = SOURCE / "S1_Perimeter.FCStd"
    require(digest(source) == MODELS[source.name], "Wrong S1 trial")
    doc = App.openDocument(str(source))
    try:
        doc.recompute()
        require(not doc.getObject(REMOVED), "E still fitted")
        return {
            part: doc.getObject(name).Shape.copy()
            for part, name in cheeks.NAMES.items()
        }
    finally:
        App.closeDocument(doc.Name)


def restore(part, panel, model, shape):
    """Check the saved S1 shape against the original solid plus one solid end."""
    prior = Part.read(str(model))
    compare(panel.Shape, prior)
    matrix = stock()[part]["rigid_transform"]
    place = App.Placement(App.Matrix(*(entry for row in matrix for entry in row)))
    require(
        panel.Placement.isSame(place, 1e-7)
        and panel.R14CandidateSHA256 == digest(model),
        "Wrong R14 cheek frame",
    )
    # A full-width trapezoidal prism must fill the old notch AND its inclined
    # pilot. A flat rough cut leaves the slight end bevel for later finishing.
    (x, y), (u, v) = CORNERS[cheeks.NAMES[part]]
    points = [V(a, b, 1350) for a, b in [(469, y), (x, y), (u, v), (469, v), (469, y)]]
    end = Part.Face(Part.makePolygon(points)).extrude(V(0, 0, 100))
    end.Placement = place
    expected = prior.fuse(end, 1e-6).removeSplitter()
    shape.Placement = place.multiply(shape.Placement)
    compare(shape, expected)
    require(3500 < shape.Volume - prior.Volume < 3800, "Unexpected S1 cheek volume")
    panel.Shape = shape
    panel.addProperty("App::PropertyString", "R14ParentSHA256", "Review")
    panel.R14ParentSHA256 = digest(model)
    panel.R14CandidateSHA256 = ""
    panel.addProperty("App::PropertyString", "S1SourceSHA256", "Review")
    panel.S1SourceSHA256 = MODELS["S1_Perimeter.FCStd"]
    panel.GeometryStatus = "S1 full cheek end. Retain the bevel allowance. Review only."


def outline(part, face):
    x, root, y = cheeks.TIPS[part]
    points = [v.Point for v in face.OuterWire.OrderedVertexes]
    corners = [V(a, b, 0) for a in (x, root) for b in (y + 37.5, y + 62.5)]
    require(
        face.isValid()
        and len(face.Wires) == 1
        and len(points) == 36
        and all(sum((v - c).Length < cheeks.EPS for v in points) == 1 for c in corners),
        "Unknown R14 cheek edge",
    )
    keep = [v for v in points if all((v - c).Length > cheeks.EPS for c in corners)]
    result = Part.Face(Part.makePolygon(keep + [keep[0]]))
    require(
        result.isValid()
        and len(keep) == 32
        and abs(result.Area - face.Area - 25 * (root - x)) < 0.0001,
        "S1 rough outline",
    )
    return result


def models(doc):
    result = {}
    for clone in doc.Job.Model.Group:
        (parent,) = clone.Objects
        require(
            parent.Name.startswith("Part") and parent.Name not in result,
            "Clone inventory",
        )
        result[parent.Name] = (clone.Name, parent.Shape.copy())
    return result


def build(part, source, model, path, shapes):
    scratch = Path.cwd() / source.name
    shutil.copyfile(source, scratch)
    doc = App.openDocument(str(scratch))
    try:
        tag = doc.getObject(rough.tab(part))
        op = tag.Base
        panel = doc.getObject("Part" + part.replace("-", "_"))
        expected = models(doc)
        clone = doc.getObject(expected[panel.Name][0])
        face = None
        if part == cheeks.E:
            require(
                clone.Name == "Clone003"
                and op.Base[0][0] == clone
                and panel.PartID == part,
                "Unknown facing stock",
            )
            del expected[panel.Name]
            doc.Job.Operations.Group = [o for o in doc.Job.Operations.Group if o != tag]
            doc.Job.Model.Group = [o for o in doc.Job.Model.Group if o != clone]
            for obj in [tag, op, clone, panel]:
                doc.removeObject(obj.Name)
        else:
            ((ref, refs),) = op.Base
            require(
                ref.Name == "R13Outline" + part.replace("-", "_")
                and refs == ("Face1",),
                "Unknown cheek profile",
            )
            face = outline(part, ref.Shape.Faces[0])
            restore(part, panel, model, shapes[part])
            expected[panel.Name] = (clone.Name, shapes[part])
            ref.Shape = face
            ref.Label = part + " · S1 straight rough edge"
            op.touch()
            tag.touch()
        doc.Label = path.stem + " · review only"
        doc.Job.Description = (
            "S1. Replaces this R14 blank only. Retain fixture, manual stops and applicable "
            "collar and relief stages. Manufacturing blocked. "
            + (
                "E allowance removed."
                if part == cheeks.E
                else "Separate cheek bevel finishing required."
            )
        )
        doc.recompute()
        doc.saveAs(str(path))
        return expected, face
    finally:
        App.closeDocument(doc.Name)


def inspect(doc, part, expected, face):
    require(
        doc.Job.Fixtures == doc.JobFixture.Fixtures == ["G54"]
        and all(
            not j.PostProcessor and not j.PostProcessorOutputFile
            for j in (doc.Job, doc.JobFixture)
        ),
        "Wrong work frame or postprocessor",
    )
    current = models(doc)
    require(
        set(current) == set(expected) and len(current) == cheeks.COUNTS[part],
        "Model inventory",
    )
    errors = []
    for name, (clone, shape) in expected.items():
        linked, actual = current[name]
        require(linked == clone, "Changed clone")
        errors.extend(
            [compare(actual, shape), compare(doc.getObject(clone).Shape, shape)]
        )
    if part != cheeks.E:
        tag = doc.getObject(rough.tab(part))
        op = tag.Base
        ((ref, refs),) = op.Base
        require(
            tag in doc.Job.Operations.Group
            and not tag.Disabled
            and op.Active
            and op.ToolController == tag.ToolController
            and tag.ToolController.ToolNumber == 1
            and tag.ToolController.Tool.Diameter.Value == 3.175
            and (op.StartDepth.Value, op.FinalDepth.Value, op.StepDown.Value)
            == (0, -12, 1.5)
            and op.UseComp
            and op.Side == "Outside"
            and op.OffsetExtra.Value == cheeks.OFFSET
            and refs == ("Face1",)
            and len(ref.Shape.Faces) == 1
            and ref.Shape.cut(face).Area + face.cut(ref.Shape).Area < 0.00001,
            "S1 cheek profile setup",
        )
    return max(errors)


def job(part, data, shapes):
    source, model, sequence, _ = data
    before = rough.motions(source)
    path = OUT / cheeks.FILES[part]
    print("Building", part, flush=True)
    expected, face = build(part, source, model, path, shapes)
    saved = rough.motions(path)
    checks = {"saved": cheeks.retained(part, before, saved)}
    doc = App.openDocument(str(path))
    try:
        sheet.compare(saved, paths(doc))
        error = inspect(doc, part, expected, face)
        for obj in doc.Objects:
            if (
                "Path" in obj.PropertiesList and obj.Path.Commands
            ) or "Objects" in obj.PropertiesList:
                obj.touch()
        doc.recompute()
        require(
            all(list(obj.State) == ["Up-to-date"] for obj in doc.Objects),
            "Stale sheet objects",
        )
        error = max(error, inspect(doc, part, expected, face))
        solved = paths(doc)
        sheet.compare(saved, solved)
        checks["recomputed"] = cheeks.retained(part, before, solved)
        return dict(
            checks,
            sequence=sequence,
            models_and_clones=len(expected),
            max_difference_mm3=error,
            source_sha256=digest(source),
            sheet_sha256=digest(path),
        )
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    require(
        App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2",
        "Incorrect S1 runtime",
    )
    shapes = assembly()
    results = {
        part: job(part, data, shapes) for part, data in cheeks.inputs(R14).items()
    }
    (OUT / "cheeks.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
