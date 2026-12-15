"""FreeCAD 1.0 isolated worker. Read only pinned solids and fresh, verified sheet copies."""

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
from Path.Tool import Bit, Controller

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r14.plan import digest, require, stock
from r15 import design
from r15 import web_native as web
from run_s1 import MODELS, SOURCE
from s1 import finishing as spec
from s1 import seat_axes, seat_stock

V = App.Vector
PARK = ["G0 Z18", "G0 X0 Y-25", "M5", "M0"]
RATES = ("VertFeed", "HorizFeed", "VertRapid", "HorizRapid", "SpindleSpeed")
NEXT = {
    "Seats": "unload and inspect before the next registration",
    "Face": "change T1 to T2 and register the upper edge",
    "Upper": "turn over and register the lower edge with T2",
    "Lower": "unload and inspect both pilots before changing tools",
}


def controller(doc, job, number):
    shape, params = spec.TOOLS[number]
    template = shape + ".fcstd"
    bit = Bit.Factory.Create("S1Bit", template)
    for key, val in params.items():
        setattr(bit, key, val)
    if number == 4:
        # Same correction as R15 plate tooling for a real flat tip.
        (sketch,) = [o for o in bit.BitBody.Group if o.TypeId == "Sketcher::SketchObject"]
        key, expr = next((k, s) for k, s in sketch.ExpressionEngine if ".TipDiameter" in s)
        require(expr.endswith(" / 2 + 1 um"), "Unexpected T4 template")
        sketch.setExpression(key, expr.removesuffix(" + 1 um"))
    bit.Proxy._updateBitShape(bit)
    proxy = bit.Proxy
    bit.Proxy = None
    bit.BitShape = template
    bit.Proxy = proxy
    tc = Controller.Create("S1Tool", tool=bit, toolNumber=number)
    tc.Label = f"T{number} · Ø{params['Diameter']} mm · {shape}"
    job.Proxy.addToolController(tc)
    for key in RATES:
        tc.setExpression(key, None)
        setattr(tc, key, 0)
    for default in list(job.Tools.Group):
        if default != tc:
            old = default.Tool
            job.Tools.removeObject(default)
            doc.removeObject(default.Name)
            doc.removeObject(old.Name)
    return tc


FLAGS = ("PeckEnabled", "DwellEnabled", "KeepToolDown", "feedRetractEnabled", "AddTipLength")


def drill_spec(mark, stage, flush=False):
    seat = stage == "Seats"
    points = seat_axes.points(mark, flush) if seat else [spec.pilot(mark, stage)["local_xy"]]
    settings = {
        "StartDepth": 0 if seat else -12,
        "FinalDepth": -2.1 if seat else -26,
        "SafeHeight": 12,
        "ClearanceHeight": 12,
        "RetractHeight": 12,
    }
    return [V(x, y, settings["StartDepth"]) for x, y in points], settings


def build(path, mark, stage, raw, target, flush=False):
    number = spec.STAGES[stage]
    doc = App.newDocument("S1Secondary")
    try:
        doc.Label = f"S1 · {mark} · {spec.PARTS[mark]} · {stage} · review only"
        panel = doc.addObject("Part::Feature", "Target")
        panel.Shape = target
        panel.Label = f"{mark} · {stage} result"
        job = Job.Create("JobS1", [panel])
        job.Label = f"{mark} · {stage} · T{number}"
        job.Description = (
            f"S1 nominal re-fixture only. Check T{number}, stock and fresh G54 XYZ before manual start. "
            f"After stop, {NEXT[stage]}. Manufacturing blocked."
        )
        job.PostProcessor = [""]
        job.PostProcessor = ""
        job.PostProcessorArgs = ""
        job.PostProcessorOutputFile = ""
        job.Fixtures = ["G54"]
        original = job.Stock
        obj = doc.addObject("Part::Feature", "InputStock")
        obj.Shape = raw
        obj.Label = f"{mark} · {stage} input"
        job.Stock = obj
        doc.removeObject(original.Name)
        obj.Visibility = False
        tc = controller(doc, job, number)
        if stage == "Face":
            from s1 import end_face

            op = Custom.Create("Cut", parentJob=job)
            op.Source = "Text"
            op.Gcode = end_face.commands(mark)
            op.Label = f"{mark} · paired fingers, root reliefs and tip trim"
        else:
            op = doc.addObject("Path::FeaturePython", "Cut")
            op.Proxy = Drilling.ObjectDrilling(op, op.Name, job)
            op.Base = []
            locations, settings = drill_spec(mark, stage, flush)
            op.Locations = locations
            for key, val in settings.items():
                op.setExpression(key, None)
                setattr(op, key, val)
            for flag in FLAGS:
                setattr(op, flag, False)
            op.ExtraOffset = "None"
            op.Label = (
                f"{mark} · {len(locations)} outward head seats · Ø6.2 × 90°"
                if stage == "Seats"
                else spec.pilot(mark, stage)["joint"] + " · Ø2 edge pilot · 14 mm including point"
            )
        op.ToolController = tc
        job.Proxy.addOperation(op)
        stop = Custom.Create("Stop", parentJob=job)
        stop.Source = "Text"
        stop.Gcode = PARK
        stop.ToolController = tc
        stop.Label = "Manual stop · " + NEXT[stage]
        job.Proxy.addOperation(stop)
        doc.recompute()
        doc.saveAs(str(path))
    finally:
        App.closeDocument(doc.Name)


def tool_check(doc, stage):
    number = spec.STAGES[stage]
    tc = doc.S1Tool
    bit = tc.Tool
    shape, params = spec.TOOLS[number]
    require(
        tc.ToolNumber == number
        and web.motions(tc) == [("M6", {"T": number})]
        and bit.BitShape == shape + ".fcstd"
        and bit.Shape.isValid()
        and len(bit.Shape.Solids) == 1
        and all(getattr(bit, k).Value == v for k, v in params.items())
        and all(not getattr(tc, k) for k in RATES),
        "S1 cutter or operating values",
    )
    for radius, z in {
        1: [(1.5875, 0), (1.5875, bit.Length.Value)],
        2: [(0, 0), (1, 1 / math.tan(math.radians(59)))],
        4: [(1, 0), (4, 3)],
    }[number]:
        require(
            any(
                math.dist((math.hypot(v.X, v.Y), v.Z), (radius, z)) < 1e-7
                for v in bit.Shape.Vertexes
            ),
            "S1 tool geometry",
        )


def solve(doc):
    for obj in (*doc.JobS1.Model.Group, doc.S1Tool, doc.Cut, doc.Stop):
        obj.touch()
    doc.recompute()
    require(all("Up-to-date" in obj.State for obj in (doc.Cut, doc.Stop)), "Stale S1 operation")


def active(doc):
    require(
        [o for o in doc.JobS1.Operations.Group if o.Active] == [doc.Cut, doc.Stop],
        "Missing S1 operation",
    )


def verify(doc, mark, stage, raw, target, signature, flush=False):
    active(doc)
    job = doc.JobS1
    op = doc.Cut
    require(
        not any("Invalid" in obj.State for obj in doc.Objects)
        and job.Stock == doc.InputStock
        and job.Fixtures == ["G54"]
        and job.Operations.Group == [op, doc.Stop]
        and job.Tools.Group == [doc.S1Tool]
        and op.ToolController == doc.Stop.ToolController == doc.S1Tool
        and job.Model.Group == [doc.Clone]
        and doc.Clone.Objects == [doc.Target]
        and not job.PostProcessor
        and not job.PostProcessorArgs
        and not job.PostProcessorOutputFile
        and op.Active
        and doc.Stop.Active
        and doc.Stop.Gcode == PARK
        and doc.Stop.Source == "Text",
        "S1 setup or model chain",
    )
    tool_check(doc, stage)
    commands = web.motions(op)
    cuts = spec.check_path(mark, stage, commands, web.motions(doc.Stop), flush)
    require(spec.signature(commands) == signature, "Saved and solved S1 motion mismatch")
    stock_in = job.Stock.Shape
    errors = [
        web.difference(stock_in, raw, "stock"),
        web.difference(doc.Target.Shape, target, "model"),
        web.difference(doc.Clone.Shape, target, "clone"),
    ]
    evidence = {}
    if stage == "Face":
        from s1 import end_face, end_stock

        require(
            op.Source == "Text" and op.Gcode == end_face.commands(mark), "S1 custom profile changed"
        )
        evidence["profile"] = end_stock.compare(mark, stock_in, target, commands)
    else:
        locations, settings = drill_spec(mark, stage, flush)
        require(
            type(op.Proxy) is Drilling.ObjectDrilling
            and not op.Base
            and all(not getattr(op, k) for k in FLAGS)
            and op.ExtraOffset == "None"
            and all(getattr(op, k).Value == v for k, v in settings.items())
            and len(op.Locations) == len(locations)
            and all((a - b).Length < 1e-6 for a, b in zip(op.Locations, locations)),
            "S1 drill setup",
        )
        if stage == "Seats":
            actual = seat_stock.simulate(mark, stock_in, commands, flush)
        else:
            actual = stock_in.cut(web.drill(cuts, 1, 118)).removeSplitter()
            require(
                abs(stock_in.Volume - actual.Volume - spec.pilot_volume()) < 1e-4, "S1 pilot volume"
            )
            # The symmetric difference of a translated circular cross-section
            # is at most twice its diameter times the XY shift. Integrate over
            # the entire depth, including the smaller drill point.
            (row,) = cuts
            x, y = spec.pilot(mark, stage)["local_xy"]
            bound = 4 * 14 * math.dist((row["X"], row["Y"]), (x, y))
            ideal = stock_in.cut(web.drill([dict(row, X=x, Y=y)], 1, 118)).removeSplitter()
            residual = web.difference(ideal, target, "nominal drill sweep")
            require(
                actual.isValid()
                and len(actual.Solids) == 1
                and residual + bound < 1e-4
                and abs(actual.Volume - target.Volume) < 1e-4
                and (actual.Solids[0].CenterOfMass - target.Solids[0].CenterOfMass).Length < 1e-5,
                "Pilot sweep envelope",
            )
            evidence["pilot_bound_mm3"] = bound
            errors.append(residual + bound)
        if stage == "Seats":
            evidence["seats"] = seat_stock.difference(actual, target, mark, commands, flush)
            errors.append(evidence["seats"]["max_difference_mm3"])
        evidence["cuts"] = cuts
    return dict(
        commands=len(commands),
        signature=signature,
        removed_mm3=stock_in.Volume - target.Volume,
        max_difference_mm3=max(errors),
        **evidence,
    )


def controls(doc, mark, stage, flush=False):
    # Change the actual editable operation, then check the new FreeCAD path.
    op = doc.Cut

    def reject(obj, key, damaged, reason):
        original = getattr(obj, key)
        setattr(obj, key, damaged)
        solve(doc)
        try:
            spec.check_path(mark, stage, web.motions(op), web.motions(doc.Stop), flush)
        except ValueError as exc:
            require(str(exc) == reason, "Unexpected failure for " + key)
        else:
            raise ValueError("Accepted invalid " + key)
        setattr(obj, key, original)
        solve(doc)
        spec.check_path(mark, stage, web.motions(op), web.motions(doc.Stop), flush)

    if stage == "Face":
        lines = list(op.Gcode)
        i = next(i for i, line in enumerate(lines) if line.startswith("G1 ") and "X" in line)
        reject(op, "Gcode", lines[:i] + lines[i + 1 :], "Missing or extra web face motion")
        words = lines[i].split()
        lines[i] = " ".join(
            "X" + str(float(w[1:]) + 0.2) if w.startswith("X") else w for w in words
        )
        reject(op, "Gcode", lines, "Web face X station")
    else:
        points = list(op.Locations)
        if len(points) > 1:
            reject(op, "Locations", points[:-1], "Incomplete countersink cycles or wrong clearance")
        else:
            op.Active = False
            solve(doc)
            try:
                active(doc)
            except ValueError as exc:
                require(str(exc) == "Missing S1 operation", "Unexpected pilot fault")
            else:
                raise ValueError("Accepted missing pilot")
            op.Active = True
            solve(doc)
        reject(
            op,
            "Locations",
            [points[0] + V(0.2, 0, 0), *points[1:]],
            "Incorrect countersink registration" if stage == "Seats" else "Pilot registration",
        )
        depth = op.FinalDepth.Value
        op.FinalDepth = depth + 0.2
        solve(doc)
        try:
            spec.check_path(mark, stage, web.motions(op), web.motions(doc.Stop), flush)
        except ValueError as exc:
            reason = (
                "Incorrect T4 countersink cycle"
                if stage == "Seats"
                else "Pilot depth or retraction"
            )
            require(str(exc) == reason, "Unexpected depth rejection")
        else:
            raise ValueError("Accepted shallow drill")
        op.FinalDepth = depth
    reject(doc.Stop, "Gcode", PARK[:-1], "Changed stop or park")
    reject(doc.Stop, "Gcode", [PARK[0], "G0 X0 Y-24", *PARK[2:]], "Changed stop or park")
    clone = doc.Clone
    clone.Placement = App.Placement(V(0.2, 0, 0), App.Rotation()).multiply(clone.Placement)
    solve(doc)
    try:
        web.difference(clone.Shape, doc.Target.Shape, "clone")
    except ValueError as exc:
        require(str(exc) == "Shifted clone", "Unexpected clone failure")
    else:
        raise ValueError("Accepted shifted S1 clone")
    return spec.CONTROLS + ([] if stage == "Face" else ["shallow cut"])


def trial(out, mark, stage, raw, target, flush=False):
    (name,) = [k for k, v in spec.JOBS.items() if v == (mark, stage)]
    path = out / name
    require(not path.exists(), "Stale S1 job")
    print("Checking " + name, flush=True)
    build(path, mark, stage, raw, target, flush)
    checksum = digest(path)
    signature = spec.archived(path, mark, stage, flush)
    doc = App.openDocument(str(path))
    try:
        saved = verify(doc, mark, stage, raw, target, signature, flush)
        solve(doc)
        solved = verify(doc, mark, stage, raw, target, signature, flush)
        faults = controls(doc, mark, stage, flush)
    finally:
        App.closeDocument(doc.Name)
    require(digest(path) == checksum, "CAM archive changed")
    print("PASS " + name, flush=True)
    return name, {
        "sha256": checksum,
        "tool": spec.STAGES[stage],
        "saved": saved,
        "recomputed": solved,
        "rejected": faults,
    }


def solids(src, expected, marks):
    path = Path.cwd() / src.name
    shutil.copyfile(src, path)
    require(digest(path) == expected, "Changed CAD source")
    doc = App.openDocument(str(path))
    try:
        doc.recompute()
        return {m: doc.getObject(spec.OBJECTS[m]).Shape.copy() for m in marks}
    finally:
        App.closeDocument(doc.Name)


def face(mark, solid):
    work = solid.copy()
    work.translate(V(0, -spec.STATIONS[mark][1], -1350))
    work.rotate(V(), V(1, 0, 0), -90)
    work.translate(V(0, 0, -6))
    return work


def edge(s, stage):
    if stage == "Lower":
        return web.turn(s)
    part = s.copy()
    part.translate(V(0, -100, 6))
    part.rotate(V(), V(1, 0, 0), 90)
    return part


def plug(mark, target, stages):
    # Return the intermediate CAD by filling only the still undrilled pilots.
    part = target.copy()
    for stage in stages:
        axis = V(0, -1 if stage == "Upper" else 1, 0)
        start = V(spec.pilot(mark, stage)["local_xy"][0], 88 if stage == "Upper" else 12, -6)
        tip = 1 / math.tan(math.radians(59))
        length = 14 - tip
        tool = Part.makeCylinder(1, length, start, axis).fuse(
            Part.makeCone(1, 0, tip, start + axis * length, axis)
        )
        part = part.fuse(tool).removeSplitter()
    require(
        part.isValid()
        and len(part.Solids) == 1
        and abs(part.Volume - target.Volume - len(stages) * spec.pilot_volume()) < 1e-4,
        "Missing CAD pilot",
    )
    return part.Solids[0]


def sheet_stock(mark, folder):
    """Take the nominal released part from the new sheet, registered in web coordinates."""
    part = spec.PARTS[mark]
    name = f"Maryport_S1_{part[:3]}_Tabs.FCStd"
    path = Path.cwd() / name
    shutil.copyfile(folder / name, path)
    doc = App.openDocument(str(path))
    try:
        doc.recompute()
        item = doc.getObject("Part" + part.replace("-", "_"))
        shape = item.Shape.copy()
        matrix = App.Matrix(*(v for row in stock()[part]["rigid_transform"] for v in row))
        require(abs(matrix.determinant() - 1) < 1e-9, "Scaled rough solid")
        shape.transformShape(matrix.inverse())
        return face(mark, shape)
    finally:
        App.closeDocument(doc.Name)


def diamond(out, raw, expected, source):
    """Rebuild the unchanged local R15 operations on the revised C blank only."""
    from r15 import web as register

    part = spec.PARTS["C"]
    x = register.WEBS[part][2]
    prior, after = raw.copy(), expected.copy()
    for s in (prior, after):
        s.translate(V(-x, 0, 0))
    folder = out / "Diamond"
    folder.mkdir()
    inputs = {"sheet": source, "assembly": design.R15_SHA}
    milled, first = web.trial(part, "Face", prior, web.before_pilots(after), folder, inputs)
    drilled, second = web.trial(part, "Edge", web.turn(milled), web.turn(after), folder, inputs)
    drilled.rotate(V(), V(1, 0, 0), 90)
    drilled.translate(V(x, 0, -6))
    web.difference(drilled, expected, "C diamond handoff")
    return {"Face": first, "Edge": second}


def run(mark, out):
    require(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2", "S1 CAM runtime")
    name = "S1_Perimeter.FCStd"
    shape = solids(SOURCE / name, MODELS[name], mark)[mark]
    report = {"part": spec.PARTS[mark], "jobs": {}}

    def job(stage, raw, target):
        filename, replay = trial(out, mark, stage, raw, target)
        report["jobs"][filename] = replay

    if mark in "AB":
        target = seat_stock.local(mark, shape)
        job("Seats", seat_stock.blank(mark, target), target)
        report["register"] = seat_axes.register(mark)
    else:
        from s1 import end_stock

        target = face(mark, shape)
        both = plug(mark, target, ["Upper", "Lower"])
        half = plug(mark, target, ["Lower"])
        old = face(mark, solids(design.CANDIDATE, design.R15_SHA, mark)[mark])
        blank = end_stock.blank(mark, old)
        # The narrowest registration land ends just before the first pocket.
        # Probe full-thickness material on both sides of the edge bore.
        land = Part.makeBox(63, 100, 12, V(348.25, 0, -12))
        witnesses = [land]
        x = spec.pilot(mark, "Upper")["local_xy"][0]
        for y in (12, 74):
            for start in (x - 10.825, x + 1):
                witnesses.append(Part.makeBox(9.825, 14, 12, V(start, y, -12)))
        require(
            all(abs(box.cut(part).Volume) < 1e-4 for box in witnesses for part in (blank, target)),
            "Pilot wall or register lost",
        )
        # Prove why machining a released original web would lose a finger.
        missing = both.cut(old).Volume
        require(598 < missing < 600, "Original blank unexpectedly fits the new lower finger")
        report["absent_from_old_mm3"] = missing
        initial = sheet_stock(mark, out / "Sheets")
        if mark == "C":
            report["diamond"] = diamond(
                out, initial, blank, digest(out / "Sheets/Maryport_S1_09B_Tabs.FCStd")
            )
        else:
            web.difference(initial, blank, "D rough handoff")
        job("Face", blank, both)
        for stage, raw, final in (("Upper", both, half), ("Lower", half, target)):
            job(stage, edge(raw, stage), edge(final, stage))
        report["register"] = [spec.pilot(mark, k) for k in ("Upper", "Lower")]
    (out / (mark + ".json")).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run(os.environ["S1_MARK"], Path(os.environ["S1_FINISH"]))
