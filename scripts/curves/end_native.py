"""FreeCAD 1.0.0 secondary cuts and simulated stock, one original part per process."""

import json
import math
import os
import shutil
import sys
from pathlib import Path

import FreeCAD as App
import Part
from Path.Main import Job
from Path.Op import Custom, Drilling

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from curves import ends, source
from curves.plan import PAIRS, STATIONS
from flush.source import MODELS, SOURCE
from r14.plan import digest, require
from r15 import web_native as tooling
from s1 import finish_native as finish
from s1.finishing import signature

V = App.Vector
CHEEKS = {
    "C1A": ((602.269664, 2827.268523), (-1, 0)),
    "C2A": ((649.247009, 640.623312), (-1, 0)),
    "C3A": ((2197.859942, 566.869525), (-0.015966955, -0.99987252)),
}


def stock(path, sha, key):
    copy = Path.cwd() / path.name
    shutil.copyfile(path, copy)
    require(digest(copy) == sha, "Source bytes " + path.name)
    doc = App.openDocument(str(copy))
    try:
        doc.recompute()
        if key in PAIRS:
            obj = doc.getObject(PAIRS[key]["web"])
            _, pos, t, (dx, dy), _, _ = STATIONS[key]
            origin = (pos, t) if dx else (t, pos)
            direction = (-dx, -dy)
        else:
            obj = doc.getObject("Module_" + key + "MatingCheek")
            origin, direction = CHEEKS[key]
        shape = obj.Shape.copy()
        shape.translate(-V(*origin, 1350))
        shape.rotate(
            V(), V(0, 0, 1), -math.degrees(math.atan2(direction[1], direction[0]))
        )
        shape.rotate(V(), V(1, 0, 0), -90)
        shape.translate(V(0, 0, -6))
        b = shape.BoundBox
        require(
            abs(b.XMin) < 0.001
            and abs(b.YMin) < 1.0e-6
            and abs(b.YMax - 100) < 1.0e-6
            and abs(b.ZMin + 12) < 0.001
            and abs(b.ZMax) < 0.001,
            "Local axes " + str(b),
        )
        return shape
    finally:
        App.closeDocument(doc.Name)


def mill(part, raw, moves):
    # Every stroke, depth and end return is checked before combining the
    # overlapping sweeps into four pocket cuts or two open cheek rebates.
    sweeps = ends.face(part, moves)
    tools = []
    for a, b, y in sweeps:
        r = ends.R
        bay = Part.makeBox(
            b - a + 2 * r, 13, 14, V(a - r, y - 13 if y == 12 else y, -13)
        )
        if ends.ENDS[part][1]:
            for x in (a, b):
                bay = bay.fuse(Part.makeCylinder(r, 14, V(x, y, -13)))
        tools.append(bay.removeSplitter())
    result = raw.cut(Part.makeCompound(tools), 1.0e-6).removeSplitter()
    require(result.isValid() and len(result.Solids) == 1, "Milled solid " + part)
    return result.Solids[0]


def simulate(part, stage, raw, moves, stop):
    require(stop == ends.PARK, "Manual park")
    if stage == "Face":
        return mill(part, raw, moves)
    cut = ends.pilot(part, stage, moves, stop)
    return raw.cut(tooling.drill([cut], 1, 118), 1.0e-6).removeSplitter()


def build(path, part, stage, raw, target):
    face = stage == "Face"
    doc = App.newDocument("CornerFinish")
    try:
        doc.Label = f"Corner · {part} · {stage}"
        panel = doc.addObject("Part::Feature", "Target")
        panel.Shape = target
        job = Job.Create("JobS1", [panel])
        job.Label = f"{part} · {stage} · re-fixture"
        job.Description = (
            "Review only. Reset G54 after transferring the finished parent blank. "
            "X positive towards interior. Inspect before every change of tool or datum."
        )
        job.PostProcessor = [""]
        job.PostProcessor = ""
        job.PostProcessorArgs = ""
        job.PostProcessorOutputFile = ""
        job.Fixtures = ["G54"]
        old = job.Stock
        obj = doc.addObject("Part::Feature", "InputStock")
        obj.Shape = raw
        job.Stock = obj
        doc.removeObject(old.Name)
        obj.Visibility = False
        tc = finish.controller(doc, job, 1 if face else 2)
        if face:
            op = Custom.Create("Cut", parentJob=job)
            op.Source = "Text"
            op.Gcode = ends.commands(part)
            op.Label = (
                "Paired finger rebates and root reliefs"
                if part in WEBS
                else "Trim obsolete cheek tips"
            )
        else:
            op = doc.addObject("Path::FeaturePython", "Cut")
            op.Proxy = Drilling.ObjectDrilling(op, op.Name, job)
            op.Base = []
            op.Locations = [V(ends.schedule(part, stage == "Upper")[0], 0, -12)]
            for k, val in SETTINGS.items():
                op.setExpression(k, None)
                setattr(op, k, val)
            for k in finish.FLAGS:
                setattr(op, k, False)
            op.ExtraOffset = "None"
            op.Label = f"{stage} · Ø2 × 14 including point"
        op.ToolController = tc
        job.Proxy.addOperation(op)
        stop = Custom.Create("Stop", parentJob=job)
        stop.Source = "Text"
        stop.Gcode = finish.PARK
        stop.ToolController = tc
        stop.Label = (
            "Park · inspect before unloading"
            if stage == ends.stages(part)[-1]
            else "Park · " + finish.NEXT[stage]
        )
        job.Proxy.addOperation(stop)
        doc.recompute()
        doc.saveAs(str(path))
    finally:
        App.closeDocument(doc.Name)


SETTINGS = dict(
    StartDepth=-12, FinalDepth=-26, SafeHeight=12, ClearanceHeight=12, RetractHeight=12
)
WEBS = {part for part, (_, axis, _) in ends.ENDS.items() if axis}


def verify(doc, part, stage, raw, target):
    finish.active(doc)
    finish.tool_check(doc, stage)
    j, op, stop = doc.JobS1, doc.Cut, doc.Stop
    require(
        not any("Invalid" in o.State for o in doc.Objects)
        and j.Stock == doc.InputStock
        and j.Fixtures == ["G54"]
        and j.Operations.Group == [op, stop]
        and j.Tools.Group == [doc.S1Tool]
        and j.Model.Group == [doc.Clone]
        and doc.Clone.Objects == [doc.Target]
        and op.ToolController == stop.ToolController == doc.S1Tool
        and not j.PostProcessor
        and not j.PostProcessorArgs
        and not j.PostProcessorOutputFile
        and stop.Source == "Text"
        and stop.Gcode == finish.PARK,
        "Setup links",
    )
    if stage == "Face":
        require(
            op.Source == "Text" and op.Gcode == ends.commands(part),
            "Changed face program",
        )
    else:
        require(
            type(op.Proxy) is Drilling.ObjectDrilling
            and not op.Base
            and all(not getattr(op, k) for k in finish.FLAGS)
            and op.ExtraOffset == "None"
            and all(getattr(op, k).Value == v for k, v in SETTINGS.items())
            and len(op.Locations) == 1
            and (
                op.Locations[0] - V(ends.schedule(part, stage == "Upper")[0], 0, -12)
            ).Length
            < 1.0e-6,
            "Edge drilling settings",
        )
    moves = tooling.motions(op)
    swept = simulate(part, stage, j.Stock.Shape, moves, tooling.motions(stop))
    residual = max(
        tooling.difference(a, b, label)
        for a, b, label in (
            (j.Stock.Shape, raw, "input"),
            (doc.Target.Shape, target, "model"),
            (doc.Clone.Shape, target, "clone"),
            (swept, target, "swept stock"),
        )
    )
    return dict(
        signature=signature(moves),
        residual_mm3=residual,
        removed_mm3=round(raw.Volume - target.Volume, 6),
    )


def controls(doc, part, stage):
    moves = tooling.motions(doc.Cut)
    stop = tooling.motions(doc.Stop)
    index = 1 if stage == "Face" else 4
    shifted = moves.copy()
    code, words = moves[index]
    shifted[index] = (code, dict(words, X=words["X"] + 0.5))
    for rows, halt in ((moves[:-1], stop), (shifted, stop), (moves, stop[:-1])):
        try:
            require(halt == ends.PARK, "Stop removed")
            if stage == "Face":
                ends.face(part, rows)
            else:
                ends.pilot(part, stage, rows, halt)
        except ValueError:
            continue
        raise ValueError("Damaged operation accepted")
    return ["omitted", "shifted", "park"]


def trial(folder, part, stage, raw, target):
    path = folder / f"{part}-{stage}.FCStd"
    build(path, part, stage, raw, target)
    doc = App.openDocument(str(path))
    try:
        before = verify(doc, part, stage, raw, target)
        finish.solve(doc)
        after = verify(doc, part, stage, raw, target)
        require(before == after, "Saved motion changed on solve")
        return dict(
            sha256=digest(path),
            saved=before,
            recomputed=after,
            rejected=controls(doc, part, stage),
            passes=8 if stage == "Face" else 1,
        )
    finally:
        App.closeDocument(doc.Name)


def run(folder, part):
    require(
        App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2",
        "CAM runtime",
    )
    key, x, _ = ends.ENDS[part]
    name = "S1_Assembly.FCStd"
    raw = stock(SOURCE / name, MODELS[name], key)
    target = stock(source.MODEL, source.SHA, key)
    stages = {}
    if x:
        from verify_collar_cam import parse_commands

        profiled = mill(part, raw, list(parse_commands(ends.commands(part))))
        stages["Face"] = trial(folder, part, "Face", raw, profiled)
        for stage in ("Upper", "Lower"):
            x = ends.schedule(part, stage == "Upper")[0]
            edge = finish.edge(profiled, stage)
            drilled = edge.cut(
                tooling.drill([dict(X=x, Y=0, R=12, Z=-26)], 1, 118), 1.0e-6
            ).removeSplitter()
            stages[stage] = trial(folder, part, stage, edge, drilled)
            profiled = drilled.copy()
            if stage == "Upper":
                profiled.rotate(V(), V(1, 0, 0), -90)
                profiled.translate(V(0, 100, -6))
            else:
                tooling.difference(
                    drilled, finish.edge(target, stage), part + " final CAD"
                )
    else:
        stages["Face"] = trial(folder, part, "Face", raw, target)
    (folder / (part + ".json")).write_text(
        json.dumps(stages, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(Path(os.environ["END_OUT"]), os.environ["END_PART"])
