"""Native two-setup trials. Run from web.py in isolated FreeCAD 1.0.0."""
import json
import math
import os
import sys
from pathlib import Path

import FreeCAD as App
import Part
from Path.Main import Job
from Path.Op import Custom, Drilling, Engrave
from Path.Tool import Bit, Controller
from PathScripts import PathUtils

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r15 import web

V = App.Vector
check = web.check
PARK = ["G0 Z18", "G0 X0 Y-25", "M5", "M0"]


def local(part, path):
    # X along web, Y up in assembly, Z normal to broad face.
    _, axis, x, y = web.WEBS[part]
    s = Part.read(str(path))
    s.translate(V(-x, -y, -1350))
    if axis == "Y":
        s.rotate(V(), V(0, 0, 1), -90)
    s.rotate(V(), V(1, 0, 0), -90)
    s.translate(V(0, 0, -6))
    return s


def turn(face):
    # Edge up. Reset the tool to the original lower edge.
    s = face.copy()
    s.translate(V(0, 0, 6))
    s.rotate(V(), V(1, 0, 0), -90)
    return s


def before_pilots(target):
    """Reconstruct the intermediate from final CAD independently of the milling paths."""
    cone = 1 / math.tan(math.radians(59))
    axis = V(0, 1, 0)
    shape = target.copy()
    for x in (-44, 44):
        shank = Part.makeCylinder(1, 14-cone, V(x, 6, -6), axis)
        tip = Part.makeCone(1, 0, cone, V(x, 20-cone, -6), axis)
        shape = shape.fuse(shank.fuse(tip))
    return shape.removeSplitter()


def mill(paths, r, depth):
    """Exact union of the verified end-mill sweeps within the original web."""
    windows = []
    for i in (0, 4):
        low, high, left, right = paths[i:i+4]
        a, y = high[1]
        b = high[2][0]
        check(low[1][1] <= r and y-low[1][1] < 2*r, "Gap between milling lanes")
        # The horizontal passes cover the rectangle between the tool axes.
        # The two side passes fill the corners and continue to the T-bones.
        floor = y+r
        tool = Part.makeBox(b-a+2*r, floor+2, depth, V(a-r, -2, -depth))
        for relief, x in ((left, a), (right, b)):
            check(relief[-1] == (x, floor), "Relief position")
            tool = tool.fuse(Part.makeCylinder(r, depth, V(x, floor, -depth)))
        windows.append(tool.removeSplitter())
    return Part.makeCompound(windows)


def controller(doc, job, face):
    template = "endmill.fcstd" if face else "drill.fcstd"
    bit = Bit.Factory.Create("WebBit", template)
    bit.Diameter = 3.175 if face else 2
    if face:
        bit.ShankDiameter = 3.175
        bit.CuttingEdgeHeight = 12
    else:
        bit.TipAngle = 118
    bit.Proxy._updateBitShape(bit)
    proxy = bit.Proxy
    bit.Proxy = None
    bit.BitShape = template
    bit.Proxy = proxy
    tc = Controller.Create("WebTool", tool=bit, toolNumber=1 if face else 2)
    job.Proxy.addToolController(tc)
    for field in ("VertFeed", "HorizFeed", "VertRapid", "HorizRapid", "SpindleSpeed"):
        tc.setExpression(field, None)
        setattr(tc, field, 0)
    for default in list(job.Tools.Group):
        if default != tc:
            old = default.Tool
            job.Tools.removeObject(default)
            doc.removeObject(default.Name)
            doc.removeObject(old.Name)
    return tc


def guide(paths):
    return Part.makeCompound([Part.makePolygon([V(x, y, 0) for x, y in stroke])
                              for stroke in paths])


def build(part, stage, stock, model, path):
    face = stage == "Face"
    doc = App.newDocument("WebTrial")
    doc.Label = f"R15 {part} {stage} · local rework · release blocked"
    panel = doc.addObject("Part::Feature", "WebTarget")
    panel.Shape = model
    panel.Label = f"{part} · {stage} result"
    job = Job.Create("JobWeb", [panel])
    job.Label = f"{part} · {stage}"
    job.Description = ("Clean all tabs. Register broad face. T1 mill seat, stop and refixture."
                       if face else "After seat, register underside. T2 drill, stop and unload.")
    job.PostProcessor = [""]
    job.PostProcessor = ""
    job.PostProcessorArgs = ""
    job.PostProcessorOutputFile = ""
    job.Fixtures = ["G54"]
    original = job.Stock
    raw = doc.addObject("Part::Feature", "WebStock")
    raw.Shape = stock
    raw.Label = f"{part} · {stage} input"
    job.Stock = raw
    doc.removeObject(original.Name)
    raw.Visibility = False
    tc = controller(doc, job, face)
    if face:
        guides = doc.addObject("Part::Feature", "Guides")
        guides.Shape = guide(web.guide_paths())
        guides.Visibility = False
        op = Engrave.Create("Seat", parentJob=job)
        op.BaseShapes = [guides]
        settings = dict(StartDepth=0., FinalDepth=-12., StepDown=1.5, SafeHeight=8., ClearanceHeight=12.)
    else:
        op = doc.addObject("Path::FeaturePython", "Pilots")
        op.Proxy = Drilling.ObjectDrilling(op, op.Name, job)
        op.Base = []
        op.Locations = [V(x, 0, -6) for x in (-44, 44)]
        settings = dict(StartDepth=-6., FinalDepth=-20., SafeHeight=12.,
                        ClearanceHeight=12., RetractHeight=12.)
        for flag in ("PeckEnabled", "DwellEnabled", "KeepToolDown", "feedRetractEnabled", "AddTipLength"):
            setattr(op, flag, False)
        op.ExtraOffset = "None"
    op.ToolController = tc
    for key, value in settings.items():
        op.setExpression(key, None)
        setattr(op, key, value)
    job.Proxy.addOperation(op)
    stop = Custom.Create("Stop", parentJob=job)
    stop.Source = "Text"
    stop.Gcode = PARK
    stop.Label = ("Manual stop · refixture edge up · change T1 to T2 · reset XYZ"
                  if face else "Manual stop · unload · restore T1 before next face")
    stop.ToolController = tc
    job.Proxy.addOperation(stop)
    doc.recompute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)


def motions(op):
    return [(c.Name, dict(c.Parameters)) for c in PathUtils.getPathWithPlacement(op).Commands
            if not c.Name.startswith("(")]


def drill(cycles, radius, angle):
    """Vertical G81 at the original edge datum. Z denotes the drill point."""
    tip = radius / math.tan(math.radians(angle/2))
    cutters = []
    for row in cycles:
        base = V(row["X"], row["Y"], row["Z"])
        cone = Part.makeCone(0, radius, tip, base)
        shaft = Part.makeCylinder(radius, row["R"]-row["Z"]-tip, base+V(0, 0, tip))
        cutters.append(cone.fuse(shaft))
    return Part.makeCompound(cutters)


def difference(a, b, context):
    for s in (a, b):
        check(s.isValid() and len(s.Solids) == 1 and s.Volume > 0., "Invalid solid "+context)
    check(abs(a.Volume-b.Volume) < 1e-4, "Volume mismatch "+context)
    check((a.Solids[0].CenterOfMass-b.Solids[0].CenterOfMass).Length < 1e-5, "Shifted "+context)
    residual = abs(a.cut(b).Volume) + abs(b.cut(a).Volume)
    check(residual < 1e-4, f"Shape residual {context} {residual} mm3")
    return residual


def verify(doc, part, stage, stock, model):
    job = doc.JobWeb
    face = stage == "Face"
    op = doc.Seat if face else doc.Pilots
    controller = op.ToolController
    bit = controller.Tool
    check(not any("Invalid" in o.State for o in doc.Objects), "Invalid FreeCAD object")
    check(job.Label == f"{part} · {stage}" and job.Stock == doc.WebStock
          and job.Fixtures == ["G54"] and job.Operations.Group == [op, doc.Stop]
          and op.Active and doc.Stop.Active and job.Tools.Group == [controller]
          and doc.Stop.ToolController == controller and not job.PostProcessor
          and not job.PostProcessorOutputFile and not job.PostProcessorArgs
          and doc.Stop.Source == "Text" and doc.Stop.Gcode == PARK, "Web setup")
    check(not any((controller.VertFeed.Value, controller.HorizFeed.Value, controller.VertRapid.Value,
                   controller.HorizRapid.Value, controller.SpindleSpeed)), "Operating values enabled")
    check(controller.ToolNumber == (1 if face else 2)
          and bit.BitShape == ("endmill.fcstd" if face else "drill.fcstd")
          and bit.Shape.isValid() and len(bit.Shape.Solids) == 1
          and bit.Diameter.Value == (3.175 if face else 2)
          and abs(bit.Shape.BoundBox.XLength-bit.Diameter.Value) < 1e-6
          and abs(bit.Shape.BoundBox.YLength-bit.Diameter.Value) < 1e-6, "Wrong web cutter")
    check(len(job.Model.Group) == 1 and job.Model.Group[0].Objects == [doc.WebTarget],
          "Web CAM clone link")
    check(op.ClearanceHeight.Value == 12 and op.SafeHeight.Value == (8 if face else 12)
          and op.StartDepth.Value == (0 if face else -6)
          and op.FinalDepth.Value == (-12 if face else -20), "Web cutting depths")
    commands = motions(op)
    stop = motions(doc.Stop)
    cuts = web.check_path(stage, commands, stop)
    r = bit.Diameter.Value/2
    if face:
        check(type(op.Proxy) is Engrave.ObjectEngrave and op.BaseShapes == [doc.Guides]
              and op.StepDown.Value == 1.5 and bit.ShankDiameter.Value == 3.175
              and bit.CuttingEdgeHeight.Value == 12,
              "Web seat guide or step")
        tool = mill(cuts, r, -op.FinalDepth.Value)
    else:
        check(type(op.Proxy) is Drilling.ObjectDrilling and bit.TipAngle.Value == 118
              and not op.AddTipLength and op.ExtraOffset == "None" and op.RetractHeight.Value == 12
              and not op.PeckEnabled and not op.DwellEnabled
              and not op.KeepToolDown and not op.feedRetractEnabled, "Web pilot cycle")
        tool = drill(cuts, r, bit.TipAngle.Value)
    # Replay the complete cutter union on the exact saved starting part.
    actual = job.Stock.Shape.cut(tool).removeSplitter()
    removed = job.Stock.Shape.Volume - actual.Volume
    check(abs(removed-web.removed(stage)) < 1e-4, f"Web swept volume {part} {removed}")
    residual = max(difference(job.Stock.Shape, stock, "input"),
                   difference(doc.WebTarget.Shape, model, "model"),
                   difference(job.Model.Group[0].Shape, model, "clone"),
                   difference(actual, model, "swept stock"))
    # The half-lap can leave no material at the virtual origin. Check two
    # untouched lands flank the seats in the stock and the simulated result.
    missing = 0.
    for x in (-72, 60):
        land = Part.makeBox(12, 8, 12, V(x, 0, -12))
        if not face:
            land = turn(land)
        for s in (job.Stock.Shape, actual):
            missing += abs(land.cut(s).Volume)
    check(missing < 1e-4, "Lost lower-edge reference")
    return dict(commands=len(commands), stop=[cmd for cmd, _ in stop],
                missing_land_mm3=missing, removed_mm3=removed, max_difference_mm3=residual), actual


def solve(doc, op):
    for obj in (*doc.JobWeb.Model.Group, op, doc.Stop):
        obj.touch()
    doc.recompute()
    check("Up-to-date" in op.State and "Up-to-date" in doc.Stop.State, "Stale web operation")


def controls(doc, stage, op):
    """Damage editable inputs in memory and require a recomputed path rejection."""
    def reject(reason):
        solve(doc, op)
        try:
            web.check_path(stage, motions(op), motions(doc.Stop))
        except ValueError as exc:
            if str(exc) != reason:
                raise
        else:
            raise ValueError(f"Accepted damaged web CAM {stage} {reason}")

    if stage == "Face":
        paths = web.guide_paths()
        doc.Guides.Shape = guide(paths[:-1])
        reject("Invalid web motion")
        paths[-1] = [(x+.2, y) for x, y in paths[-1]]
        doc.Guides.Shape = guide(paths)
        reject("Invalid web motion")
        doc.Guides.Shape = guide(web.guide_paths())
    else:
        op.Locations = [V(-44, 0, -6)]
        reject("Invalid web motion")
        op.Locations = [V(-44, 0, -6), V(44.2, 0, -6)]
        reject("Invalid web motion")
        op.Locations = [V(x, 0, -6) for x in (-44, 44)]
    solve(doc, op)
    web.check_path(stage, motions(op), motions(doc.Stop))
    doc.Stop.Gcode = PARK[:-1]
    reject("Invalid web park or manual stop")
    doc.Stop.Gcode = ["G0 Z18", "G0 X0 Y-24", "M5", "M0"]
    reject("Invalid web park or manual stop")
    doc.Stop.Gcode = PARK
    clone = doc.JobWeb.Model.Group[0]
    clone.Placement = App.Placement(V(.2, 0, 0), App.Rotation()).multiply(clone.Placement)
    solve(doc, op)
    try:
        difference(clone.Shape, doc.WebTarget.Shape, "clone")
    except ValueError as exc:
        if str(exc) != "Shifted clone":
            raise
    else:
        raise ValueError("Accepted shifted web clone")
    return web.CONTROLS


def trial(part, stage, stock, model, out, refs):
    path = out / f"{part}-{stage}.FCStd"
    check(not path.exists(), "Stale web file")
    build(part, stage, stock, model, path)
    checksum = web.digest(path)
    web.archived(path, part, stage)
    doc = App.openDocument(str(path))
    try:
        op = doc.Seat if stage == "Face" else doc.Pilots
        saved, _ = verify(doc, part, stage, stock, model)
        solve(doc, op)
        recomputed, actual = verify(doc, part, stage, stock, model)
        rejected = controls(doc, stage, op)
    finally:
        App.closeDocument(doc.Name)
    check(web.digest(path) == checksum, "Web study changed")
    report = dict(sha256=checksum, setup=web.datum(part, stage), inputs=refs,
                  saved=saved, recomputed=recomputed, rejected=rejected)
    return actual, report


def main():
    breps = Path(os.environ["WEB_BREPS"])
    out = Path(os.environ["WEB_OUT"])
    check(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2", "CAM version")
    jobs = {}
    for part in web.WEBS:
        refs = web.stock_files(part, breps)
        prior = local(part, breps/(part+"-R14.brep"))
        check(abs(prior.BoundBox.ZMin+12) < 1e-6 and abs(prior.BoundBox.ZMax) < 1e-6
              and abs(prior.BoundBox.YMin) < 1e-6, "Unexpected R14 face stock")
        target = local(part, breps/(part+".brep"))
        after_mill = before_pilots(target)
        final = turn(target)
        stock, jobs[part+"-Face.FCStd"] = trial(part, "Face", prior, after_mill, out, refs)
        _, jobs[part+"-Edge.FCStd"] = trial(part, "Edge", turn(stock), final, out, refs)
        check(refs == web.stock_files(part, breps), "Web reference changed during replay")
    report = dict(status="PASS", manufacturing="BLOCKED", FreeCAD=".".join(App.Version()[:3]),
                  OCCT=Part.OCC_VERSION, jobs=jobs)
    (out/"web.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
