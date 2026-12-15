"""Headless FreeCAD 1.0 worker. Replace only the lower C/D outlines in copies of R14."""

import json
import os
import shutil
import sys
from pathlib import Path

import FreeCAD as App
import Part
from PathScripts import PathUtils

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), os.environ["S1_WHEEL"]]
from r13.profile_checks import same_brep
from r14.plan import digest, require
from s1 import rough, sheet

R14 = Path(os.environ["S1_ROUGH_R14"])
OUT = Path(os.environ["S1_ROUGH_OUT"])
V = App.Vector


def patch(part):
    x, y, xx, yy = rough.region(part)
    return Part.makeBox(xx - x, yy - y, 12, V(x, y, -12))


def outline(part, face):
    """Omit only the four corners which previously defined the lower rebate."""
    points = [v.Point for v in face.OuterWire.OrderedVertexes]
    x, y, xx, yy = rough.region(part)
    corners = [V(a, b, 0) for a in (x, xx) for b in (y, yy)]
    require(
        face.isValid()
        and len(face.Wires) == 1
        and len(points) == 28
        and all(sum((v - c).Length < 0.000002 for v in points) == 1 for c in corners),
        "Unknown R14 edge",
    )
    keep = [v for v in points if all((v - c).Length > 0.000002 for c in corners)]
    result = Part.Face(Part.makePolygon(keep + [keep[0]]))
    require(
        len(keep) == 24
        and result.isValid()
        and abs(result.Area - face.Area - (xx - x) * (yy - y)) < 0.0001,
        "S1 rough outline",
    )
    return result


def other_parts(doc, part):
    """Copy the unrelated stock-space models and confirm all original clone links."""
    objects = {}
    for clone in doc.Job.Model.Group:
        (parent,) = clone.Objects
        require(
            parent.Name.startswith("Part" + part[:3] + "_") and parent.Name not in objects,
            "Unexpected rough sheet model",
        )
        if parent.Name != "Part" + part.replace("-", "_"):
            objects[parent.Name] = (parent.Shape.copy(), clone.Name)
    require(len(objects) == (2 if part == "09B-03" else 12), "Unexpected rough sheet inventory")
    return objects


def build(part, original, model, destination):
    scratch = Path.cwd() / original.name
    shutil.copyfile(original, scratch)
    doc = App.openDocument(str(scratch))
    try:
        suffix = part.replace("-", "_")
        tag = doc.getObject(rough.tab(part))
        op = tag.Base
        ((obj, refs),) = op.Base
        face = outline(part, obj.Shape.getElement(refs[0]))
        panel = doc.getObject("Part" + suffix)
        require(panel.R14CandidateSHA256 == digest(model), "Wrong R14 web")
        # Draft clones retain the source placement. Preserve the original
        # assembly-to-stock transform on both the master and the linked clone.
        others = other_parts(doc, part)
        assembly = Part.read(str(model))
        compare(panel.Shape, assembly)
        allowance = patch(part)
        allowance.Placement = panel.Placement.inverse().multiply(allowance.Placement)
        assembly.Placement = App.Placement()
        blank = assembly.fuse(allowance, 0.000001).removeSplitter()
        blank.Placement = panel.Placement
        require(
            blank.isValid()
            and len(blank.Solids) == 1
            and abs(blank.Volume - panel.Shape.Volume - patch(part).Volume) < 0.0001,
            "S1 lower web allowance",
        )
        panel.Shape = blank
        panel.Label = part + " · S1 web before end finishing"
        panel.addProperty("App::PropertyString", "R14ParentSHA256", "Review")
        panel.R14ParentSHA256 = digest(model)
        panel.R14CandidateSHA256 = ""
        panel.GeometryStatus = "S1 extended lower edge. Separate end and edge operations required."
        ref = doc.addObject("Part::Feature", "S1Contour" + suffix)
        ref.Shape = face
        ref.Label = part + " · S1 lower edge retained"
        ref.Visibility = False
        op.Base = [(ref, ["Face1"])]
        op.touch()
        tag.touch()
        doc.Label = destination.stem + " · review only"
        doc.Job.Description = (
            "S1 · replaces R14 on this blank. Retain the fixture, manual stops, "
            "any collar and web relief stages. Finish the web end separately. Manufacturing blocked."
        )
        doc.recompute()
        doc.saveAs(str(destination))
        return blank, face, others
    finally:
        App.closeDocument(doc.Name)


def paths(doc):
    return {
        op.Name: PathUtils.getPathWithPlacement(op).toGCode()
        for job in (doc.JobFixture, doc.Job)
        for op in job.Operations.Group
    }


def compare(s, expected):
    require(
        s.isValid() and len(s.Solids) == 1 and len(s.Solids[0].Faces) == len(s.Faces),
        "Invalid rough solid",
    )
    if same_brep(
        s.Solids[0].cleaned().exportBrepToString(),
        expected.Solids[0].cleaned().exportBrepToString(),
    ):
        return 0.0
    error = abs(s.cut(expected).Volume) + abs(expected.cut(s).Volume)
    require(
        error < 0.0001 and abs(s.Volume - expected.Volume) < 0.0001,
        f"Changed rough solid or clone, difference {error} mm³",
    )
    return error


def inspect(doc, part, model, blank, face, others):
    tag = doc.getObject(rough.tab(part))
    op = tag.Base
    panel = doc.getObject("Part" + part.replace("-", "_"))
    (clone,) = [o for o in doc.Job.Model.Group if o.Objects == [panel]]
    require(
        doc.Job.Fixtures == doc.JobFixture.Fixtures == ["G54"]
        and all(
            not j.PostProcessor and not j.PostProcessorOutputFile for j in (doc.Job, doc.JobFixture)
        )
        and tag in doc.Job.Operations.Group
        and not tag.Disabled
        and op.Active
        and op.ToolController == tag.ToolController
        and tag.ToolController.ToolNumber == 1
        and tag.ToolController.Tool.Diameter.Value == 3.175
        and panel.R14ParentSHA256 == digest(model)
        and not panel.R14CandidateSHA256
        and (op.StartDepth.Value, op.FinalDepth.Value, op.StepDown.Value) == (0, -12, 1.5)
        and op.UseComp
        and op.Side == "Outside"
        and op.OffsetExtra.Value == 0,
        "S1 web setup",
    )
    ((ref, refs),) = op.Base
    require(
        refs == ("Face1",)
        and ref.Name == "S1Contour" + part.replace("-", "_")
        and len(ref.Shape.Faces) == 1
        and abs(ref.Shape.Area - face.Area) < 0.00001
        and ref.Shape.cut(face).Area + face.cut(ref.Shape).Area < 0.00001,
        "S1 rough reference",
    )
    errors = [compare(obj.Shape, blank) for obj in [panel, clone]]
    current = other_parts(doc, part)
    require(set(others) == set(current), "Unrelated web stock changed")
    for key, (expected, clone_id) in others.items():
        actual, linked = current[key]
        require(linked == clone_id, "Unrelated CAM link changed")
        errors.extend([compare(actual, expected), compare(doc.getObject(linked).Shape, expected)])
    return max(errors)


def job(part, data):
    original, model, sequence = data
    path = OUT / rough.FILES[part]
    print("Starting", part, flush=True)
    before = rough.motions(original)
    blank, face, others = build(part, original, model, path)
    saved = rough.motions(path)
    try:
        rough.coverage(part, before[rough.tab(part)])
    except ValueError as exc:
        require(str(exc) == "S1 rough profile cuts lower stock", "Unexpected R14 failure mode")
    else:
        raise ValueError("R14 short web escaped S1 profile check")
    check = rough.retained(part, before, saved)
    doc = App.openDocument(str(path))
    try:
        sheet.compare(saved, paths(doc))
        error = inspect(doc, part, model, blank, face, others)
        for obj in doc.Objects:
            if (
                "Path" in obj.PropertiesList and obj.Path.Commands
            ) or "Objects" in obj.PropertiesList:
                obj.touch()
        doc.recompute()
        require(
            all(list(obj.State) == ["Up-to-date"] for obj in doc.Objects), "Stale rough objects"
        )
        error = max(error, inspect(doc, part, model, blank, face, others))
        solved = paths(doc)
        sheet.compare(saved, solved)
        solved_check = rough.retained(part, before, solved)
        print("Verified", part, flush=True)
        return {
            "sheet_sha256": digest(path),
            "source_sha256": digest(original),
            "model_sha256": digest(model),
            "saved": check,
            "recomputed": solved_check,
            "max_difference_mm3": error,
            "sequence": sequence,
            "models_and_clones": len(others) + 1,
            "original_profile": "REJECTED",
        }
    finally:
        App.closeDocument(doc.Name)


def main():
    require(
        App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2",
        "Incorrect S1 CAM runtime",
    )
    result = {part: job(part, data) for part, data in rough.inputs(R14).items()}
    (OUT / "rough.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
