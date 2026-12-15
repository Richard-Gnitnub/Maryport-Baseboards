"""Headless FreeCAD workers. Reopen and recompute every substituted sheet or setup."""

import json
import os
import shutil
import sys
from pathlib import Path

import FreeCAD as App
import Part

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), os.environ["S1_WHEEL"]]
from curves import wall_data as w
from curves.source import MODEL, SHA
from curves.wall_model import CHEEKS, WALLS
from flush.cheek_native import models
from r14.plan import digest, require, stock
from s1 import rough, sheet
from s1.rough_native import OUT, compare, paths

V = App.Vector
RESULTS = Path(os.environ["WALL_RESULTS"])


def assembly():
    require(digest(MODEL) == SHA, "Unregistered corner model")
    doc = App.openDocument(str(MODEL))
    try:
        doc.recompute()
        return {
            data[0]: doc.getObject(name).Shape.copy()
            for name, data in {**WALLS, **CHEEKS}.items()
        }
    finally:
        App.closeDocument(doc.Name)


def replace_cheek(doc, part, actual, expected):
    x, root, y, low, high = w.TIPS[part]
    suffix = part.replace("-", "_")
    panel = doc.getObject("Part" + suffix)
    tag = doc.getObject("Tabs" + suffix)
    ((ref, refs),) = tag.Base.Base
    require(
        ref.Name == "R13Outline" + suffix and refs == ("Face1",),
        "Unknown cheek reference",
    )
    matrix = stock()[part]["rigid_transform"]
    place = App.Placement(App.Matrix(*(a for row in matrix for a in row)))
    prior = Part.read(str(RESULTS / "R14/breps" / (part + ".brep")))
    compare(panel.Shape, prior)
    require(panel.Placement.isSame(place, 1e-7), "Wrong panel transform")
    # Both retained lands are square in assembly, unlike the S1 mating pair.
    end = Part.makeBox(matrix[0][3] - x - 469, high - low, 100, V(469, low, 1350))
    end.Placement = place.multiply(end.Placement)
    actual.Placement = place.multiply(actual.Placement)
    compare(actual, prior.fuse(end, 1e-6).removeSplitter())
    panel.Shape = actual
    panel.R14CandidateSHA256 = ""
    panel.GeometryStatus = "Restored full front edge. Review only."
    panel.addProperty("App::PropertyString", "CornerSourceSHA256", "Review")
    panel.CornerSourceSHA256 = SHA
    expected[panel.Name] = (expected[panel.Name][0], actual)
    face = ref.Shape.Faces[0]
    corners = [V(a, b, 0) for a in (x, root) for b in (y + 37.5, y + 62.5)]
    points = [v.Point for v in face.OuterWire.OrderedVertexes]
    keep = [v for v in points if all((v - c).Length > w.EPS for c in corners)]
    result = Part.Face(Part.makePolygon(keep + [keep[0]]))
    require(
        len(points) == 36
        and len(keep) == 32
        and result.isValid()
        and abs(result.Area - face.Area - 25 * (root - x)) < 1e-4,
        "Unknown prior notch",
    )
    ref.Shape = result
    ref.Label = part + " · full front edge"
    tag.Base.touch()
    tag.touch()


def substitute(doc, part, shapes):
    expected = models(doc)
    key = part.replace("-", "_")
    panel = doc.getObject("Part" + key)
    tag = doc.getObject(rough.tab(part))
    op = tag.Base
    clone = doc.getObject(expected[panel.Name][0])
    require(panel.PartID == part and op.Base[0][0] == clone, "Wrong wall allowance")
    if part in w.SUPPORTS:
        del expected[panel.Name]
        doc.Job.Operations.Group = [o for o in doc.Job.Operations.Group if o != tag]
        doc.Job.Model.Group = [o for o in doc.Job.Model.Group if o != clone]
        for obj in [tag, op, clone, panel]:
            doc.removeObject(obj.Name)
    else:
        x, y, length, _ = w.BLANKS[part]
        blank = Part.makeBox(100, length, 12, V(x, y, -12))
        require(blank.cut(panel.Shape).Volume < 1e-5, "Stock outside original nest")
        panel.Shape = blank
        panel.Label = part + " · straight wall stock, 1 mm end allowances"
        expected[panel.Name] = (clone.Name, blank)
        (face,) = [i for i, f in enumerate(blank.Faces, 1) if f.BoundBox.ZMin > -1e-6]
        op.Base = [(clone, ["Face" + str(face)])]
        tag.Positions = [V(*pt) for pt in w.positions(part)]
        op.touch()
        tag.touch()
    if part == "06D-05":
        for key in w.TIPS:
            replace_cheek(doc, key, shapes[key], expected)
    return expected


def inspect(doc, part, expected):
    require(
        doc.Job.Fixtures == doc.JobFixture.Fixtures == ["G54"]
        and all(
            not j.PostProcessor and not j.PostProcessorOutputFile
            for j in (doc.Job, doc.JobFixture)
        ),
        "Wall datum or postprocessor",
    )
    now = models(doc)
    require(
        now.keys() == expected.keys() and len(now) == w.COUNTS[part[:3]],
        "Wall model inventory",
    )
    for name, (clone, wanted) in expected.items():
        linked, actual = now[name]
        require(linked == clone, "Wall clone link")
        compare(actual, wanted)
        compare(doc.getObject(clone).Shape, wanted)
    for pid in [part, *(w.TIPS if part == "06D-05" else {})]:
        tag = doc.getObject(rough.tab(pid))
        if pid in w.SUPPORTS:
            require(tag is None, "Stale support cut")
            continue
        op = tag.Base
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
            and op.OffsetExtra.Value == (0.035 if pid in w.TIPS else 0),
            "Wall profile parameters",
        )


def replace(part, data, shapes):
    src, sequence = data
    path = OUT / sequence["sheet"]
    before = rough.motions(src)
    print("INFO sheet", part, flush=True)
    temp = Path.cwd() / src.name
    shutil.copyfile(src, temp)
    doc = App.openDocument(str(temp))
    try:
        expected = substitute(doc, part, shapes)
        doc.Label = path.stem + " · review only"
        doc.Job.Description = (
            "Replaces "
            + sequence["supersedes"]
            + ". Preserve all fixture and auxiliary stages. "
            + (
                "Support moved to separate 16 mm stock."
                if part in w.SUPPORTS
                else "Straight wall rough stock only. Refixture for finishing."
            )
            + " Manufacturing blocked."
        )
        doc.recompute()
        doc.saveAs(str(path))
    finally:
        App.closeDocument(doc.Name)
    saved = rough.motions(path)
    w.retained(part, before, saved)
    doc = App.openDocument(str(path))
    try:
        sheet.compare(saved, paths(doc))
        inspect(doc, part, expected)
        for obj in doc.Objects:
            if (
                "Path" in obj.PropertiesList and obj.Path.Commands
            ) or "Objects" in obj.PropertiesList:
                obj.touch()
        doc.recompute()
        require(
            all(list(obj.State) == ["Up-to-date"] for obj in doc.Objects), "Stale sheet"
        )
        inspect(doc, part, expected)
        solved = paths(doc)
        sheet.compare(saved, solved)
        w.retained(part, before, solved)
        return {
            "source_sha256": digest(src),
            "sha256": digest(path),
            "sequence": sequence,
            "models_and_clones": len(expected),
            "saved": "PASS",
            "recomputed": "PASS",
        }
    finally:
        App.closeDocument(doc.Name)


def main():
    require(
        App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2",
        "Wall runtime",
    )
    data = w.jobs(RESULTS)
    marks = os.environ["WALL_BATCH"].split()
    shapes = (
        assembly() if "06D-05" in marks or "drill" in marks or "mill" in marks else {}
    )
    for part in marks:
        if part == "mill":
            from curves.wall_mill_native import mill

            row = mill(shapes, OUT)
        elif part == "drill":
            from curves.wall_drill import drill

            row = drill(shapes, OUT)
        else:
            row = replace(part, data[part], shapes)
        with (OUT / (part + ".json")).open("x") as f:
            json.dump(row, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
