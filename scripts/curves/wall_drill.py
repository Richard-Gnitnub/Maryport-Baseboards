"""Separate registered wall setups. Replay real cycles into the preceding stage stock."""

from math import dist, hypot, radians, tan

import FreeCAD as App
import Part
from curves import wall_tools as spec
from curves.wall_data import BLANKS, SUPPORTS, WALLS
from Path.Main import Job
from Path.Op import Custom, Drilling
from Path.Tool import Bit, Controller
from r14.plan import digest, require
from r15.web_native import drill as drill_tool
from r15.web_native import motions
from s1 import finish_native as native
from s1.finishing import signature
from s1.rough_native import compare

V = App.Vector


def blank(solid, groups):
    """Remove the registered cylinders and cones, retaining every slot and land."""
    faces = []
    for stage, rows in groups.items():
        if stage == "Seats":
            continue
        for r in rows:
            origin, axis = V(*r["source_entry_xyz_mm"]), V(*r["source_inward_axis"])
            matching = [
                f
                for f in solid.Faces
                if isinstance(f.Surface, (Part.Cylinder, Part.Cone))
                and f.Surface.Center.distanceToLine(origin, axis) < 1e-5
                and f.Surface.Axis.dot(axis) > 0.99999
                and -0.1 < (f.Surface.Center - origin).dot(axis) < 16
            ]
            require(
                len(matching) == 2
                and sum(isinstance(f.Surface, Part.Cone) for f in matching) == 1,
                "Missing registered cut " + r["joint_id"],
            )
            faces.extend(matching)
    raw = solid.defeaturing(faces)
    require(
        raw.isValid() and len(raw.Solids) == 1 and raw.Volume > solid.Volume,
        "Missing wall stock",
    )
    return raw


def placement(setup):
    origin = V(*setup["origin"])
    rows = [[*axis, -V(*axis).dot(origin)] for axis in setup["axes"]]
    return App.Placement(App.Matrix(*(x for row in [*rows, [0, 0, 0, 1]] for x in row)))


def local(shape, place):
    answer = shape.copy()
    answer.Placement = place.multiply(answer.Placement)
    return answer


def cut(stock, number, cycles):
    if number == 4:
        tool = Part.makeCompound(
            [Part.makeCone(1, 4, 3, V(c["X"], c["Y"], c["Z"])) for c in cycles]
        )
    else:
        tool = drill_tool(cycles, 1.75 if number == 3 else 1, 118)
    result = stock.cut(tool, 1e-6).removeSplitter()
    require(
        result.isValid() and len(result.Solids) == 1 and stock.Volume > result.Volume,
        "Empty wall drill",
    )
    return result


def through_controller(doc, job):
    bit = Bit.Factory.Create("WallBit", "drill.fcstd")
    bit.Diameter = 3.5
    bit.TipAngle = 118
    bit.Proxy._updateBitShape(bit)
    proxy = bit.Proxy
    bit.Proxy = None
    bit.BitShape = "drill.fcstd"
    bit.Proxy = proxy
    tc = Controller.Create("S1Tool", tool=bit, toolNumber=3)
    tc.Label = "T3 · Ø3.5 mm through drill"
    job.Proxy.addToolController(tc)
    for key in native.RATES:
        tc.setExpression(key, None)
        setattr(tc, key, 0)
    for old in list(job.Tools.Group):
        if old != tc:
            tool = old.Tool
            job.Tools.removeObject(old)
            doc.removeObject(old.Name)
            doc.removeObject(tool.Name)
    return tc


def build(path, part, stage, setup, raw, target, program=None):
    doc = App.newDocument("CornerWall")
    try:
        number = setup["tool"]
        doc.Label = f"{part} · {stage} · review only"
        panel = doc.addObject("Part::Feature", "Target")
        panel.Shape = target
        job = Job.Create("JobS1", [panel])
        job.Label = f"{part} · {stage} · T{number}"
        job.Description = (
            "Separate setup. Register G54 on the first axis per wall report. "
            "Verify stock and tool before start. Stop before any change. Manufacturing blocked."
        )
        job.PostProcessor = [""]
        job.PostProcessor = ""
        job.PostProcessorArgs = ""
        job.PostProcessorOutputFile = ""
        job.Fixtures = ["G54"]
        old = job.Stock
        stock = doc.addObject("Part::Feature", "InputStock")
        stock.Shape = raw
        job.Stock = stock
        doc.removeObject(old.Name)
        stock.Visibility = False
        tc = (
            through_controller(doc, job)
            if number == 3
            else native.controller(doc, job, number)
        )
        if program is not None:
            op = Custom.Create("Cut", parentJob=job)
            op.Source = "Text"
            op.Gcode = program
            job.Description = (
                "T1 roughing. Verify clamping and G54 before manual start. Finish cutter radii "
                "and remaining face stock before proceeding. Manufacturing blocked."
            )
        else:
            op = doc.addObject("Path::FeaturePython", "Cut")
            op.Proxy = Drilling.ObjectDrilling(op, op.Name, job)
            op.Base = []
            op.Locations = [V(x, y, setup["start"]) for x, y in setup["xy"]]
            for key, val in (
                ("StartDepth", setup["start"]),
                ("FinalDepth", setup["tip"]),
                ("SafeHeight", 12),
                ("ClearanceHeight", 12),
                ("RetractHeight", 12),
            ):
                op.setExpression(key, None)
                setattr(op, key, val)
            for key in native.FLAGS:
                setattr(op, key, False)
            op.ExtraOffset = "None"
        op.Label = part + " · " + stage
        op.ToolController = tc
        job.Proxy.addOperation(op)
        stop = Custom.Create("Stop", parentJob=job)
        stop.Source = "Text"
        stop.Gcode = native.PARK
        stop.ToolController = tc
        stop.Label = "Stop · change tool or refixture and register G54"
        job.Proxy.addOperation(stop)
        doc.recompute()
        doc.saveAs(str(path))
    finally:
        App.closeDocument(doc.Name)


def archived(path, setup):
    commands, stop = spec.archive(path, setup["tool"])
    spec.check(setup, commands, stop)
    return signature(commands)


def verify(doc, setup, raw, target, expected):
    job = doc.JobS1
    tc = doc.S1Tool
    number = setup["tool"]
    native.active(doc)
    if number == 3:
        bit = tc.Tool
        require(
            bit.BitShape == "drill.fcstd"
            and bit.Diameter.Value == 3.5
            and bit.TipAngle.Value == 118
            and bit.Shape.isValid()
            and not any(getattr(tc, k) for k in native.RATES)
            and any(
                dist((hypot(v.X, v.Y), v.Z), (1.75, 1.75 / tan(radians(59)))) < 1e-7
                for v in bit.Shape.Vertexes
            ),
            "Wall through drill",
        )
    else:
        native.tool_check(doc, "Upper" if number == 2 else "Seats")
    (clone,) = job.Model.Group
    require(
        job.Fixtures == ["G54"]
        and not job.PostProcessor
        and not job.PostProcessorOutputFile
        and clone.Objects == [doc.Target]
        and job.Stock == doc.InputStock
        and tc.ToolNumber == number
        and motions(tc) == [("M6", {"T": number})]
        and doc.Cut.ToolController == doc.Stop.ToolController == tc,
        "Wrong wall drilling setup",
    )
    compare(doc.Target.Shape, target)
    compare(clone.Shape, target)
    compare(job.Stock.Shape, raw)
    commands = motions(doc.Cut)
    spec.check(setup, commands, motions(doc.Stop))
    require(signature(commands) == expected, "Wall drill path changed")
    cycles = [p for k, p in commands if k == "G81"]
    replay = cut(job.Stock.Shape, number, cycles)
    return compare(replay, target)


def stock_size(part, raw):
    """Compare the undrilled profile envelope with the nominated rectangular stock."""
    if part in SUPPORTS:
        b = raw.BoundBox
        size = [100, 50, 16]
        measured = [b.ZLength, b.YLength, b.XLength]
        require(b.XMin >= 494 and b.XMax <= 510, "Support thickness at packing face")
    else:
        # C2B and C3B have slightly skewed faces. Align on the straight land.
        major = max(
            (f for f in raw.Faces if isinstance(f.Surface, Part.Plane)),
            key=lambda f: f.Area,
        )
        n = major.normalAt(0, 0)
        require(abs(n.z) < 1e-7, "Wrong straight wall reference")
        axis = n.cross(V(0, 0, 1))

        def span(direction):
            points = [v.Point.dot(direction) for v in raw.Vertexes]
            return max(points) - min(points)

        measured = [raw.BoundBox.ZLength, span(axis), span(n)]
        size = [100, BLANKS[part][2], 12]
    require(
        all(a <= b + 1e-6 for a, b in zip(measured, size, strict=True)),
        "Wall exceeds assigned stock",
    )
    return {"blank_mm": size, "measured_mm": measured}


def result_error(part, raw, final):
    if part != "09D-02":
        return compare(raw, final)
    # OCCT 7.7 cannot reliably subtract the coincident, split entrance ellipses
    # on this packing face. Partition across all three cylinders just behind
    # their entrances. Compare BOTH regions and reconcile both volume sums.
    tool = Part.makeBox(26.75, 70, 120, V(470, 2040, 1340))

    def split(shape):
        a, b = shape.common(tool), shape.cut(tool)
        require(
            abs(a.Volume + b.Volume - shape.Volume) < 1e-4, "Incomplete wing partition"
        )
        return a, b

    return sum(compare(a, b) for a, b in zip(split(raw), split(final), strict=True))


def controls(setup, commands, stop):
    bad = [(k, dict(p)) for k, p in commands]
    bad[4][1]["X"] += 0.5
    for arg, park in ((bad, stop), (commands, stop[:-1])):
        try:
            spec.check(setup, arg, park)
        except ValueError:
            continue
        raise ValueError("Drilling damage not detected")


def drill(shapes, out):
    groups = spec.schedule()
    reports = {}
    for part in WALLS:
        print("INFO drill", part, flush=True)
        final = shapes[part]
        selected = {
            stage: groups[part, stage]
            for stage in ("Through", "Seats", "Wing", "Upper", "Lower")
            if (part, stage) in groups
        }
        raw = blank(final, selected)
        material = stock_size(part, raw)
        order = []
        for stage, rows in selected.items():
            setup = spec.frame(part, stage, rows)
            place = placement(setup)
            stock = local(raw, place)
            require(stock.BoundBox.ZMax < 12, "Registration plane intersects stock")
            nominal = [
                {"X": x, "Y": y, "Z": setup["tip"], "R": 12} for x, y in setup["xy"]
            ]
            target = cut(stock, setup["tool"], nominal)
            path = out / f"{part}_{stage}.FCStd"
            build(path, part, stage, setup, stock, target)
            expected = archived(path, setup)
            doc = App.openDocument(str(path))
            try:
                saved = verify(doc, setup, stock, target, expected)
                controls(setup, motions(doc.Cut), motions(doc.Stop))
                native.solve(doc)
                solved = verify(doc, setup, stock, target, expected)
            finally:
                App.closeDocument(doc.Name)
            order.append(
                {
                    "stage": stage,
                    "file": path.name,
                    "sha256": digest(path),
                    "register": setup,
                    "saved_error_mm3": saved,
                    "solved_error_mm3": solved,
                    "signature": expected,
                }
            )
            raw = local(target, place.inverse())
        reports[part] = {
            "sequence": order,
            "stock": material,
            "final_error_mm3": result_error(part, raw, final),
        }
    return reports
