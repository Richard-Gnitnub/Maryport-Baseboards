"""FreeCAD 1.0 CAM worker. Each check uses the registered, underside-up plate frame."""
import json
import math
import os
from pathlib import Path
import sys

import FreeCAD as App
import Part
from Path.Main import Job, Stock
from Path.Op import Custom, Drilling
from Path.Tool import Bit, Controller
from PathScripts import PathUtils

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r15 import plate as p
from r15.plate import check

V = App.Vector
BREPS = Path(os.environ["PLATE_BREPS"])
OUTPUT = Path(os.environ["PLATE_OUT"]) / p.FILE
LABELS = {
    "Fixture": "01 · T3 drill six fixture holes",
    "SecureBlank": "02 · STOP · secure blank and verify registration",
    "Through": "03 · T3 drill twelve clearances",
    "ChangeToSeat": "04 · STOP · change T3 to T4 and re-establish Z",
    "Seats": "05 · T4 countersink twelve seats · 90°",
    "ChangeToMill": "06 · STOP · change T4 to T1 and re-establish Z",
    "Slots": "07 · T1 three centre crosses and twelve open tips",
    "Profiles": "08 · T1 three outlines · four bridges each",
    "FinishPark": "09 · park · inspect before release"
}
RATES = ("VertFeed", "HorizFeed", "VertRapid", "HorizRapid", "SpindleSpeed")


def reference(cx):
    """Construct solid from the independent cutting specification in sheet coordinates."""
    outline = [V(cx+x, 120+y, -6) for x, y in ((80, 0), (0, 80), (-80, 0), (0, -80), (80, 0))]
    solid = Part.Face(Part.makePolygon(outline)).extrude(V(0, 0, 6))
    for u, v in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        xy = V(cx+44*u, 120+44*v, 0)
        solid = solid.cut(Part.makeCylinder(1.75, 8, xy-V(0, 0, 7)))
        solid = solid.cut(Part.makeCone(1.75, 3.1, 1.35, xy-V(0, 0, 1.35)))
        # Central arms span 64.30 overall. Outer notches run through the tips.
        for offset, length in ((16.075, 32.15), (70.85, 30)):
            centre = V(cx+offset*u, 120+offset*v, -7)
            w, h = (length, 12.3) if u else (12.3, length)
            solid = solid.cut(Part.makeBox(w, h, 8, centre-V(w/2, h/2, 0)))
        for x in (30.5625, 57.4375):
            for y in (-6.15, 6.15):
                point = V(cx+x*u-y*v, 120+x*v+y*u, -7)
                solid = solid.cut(Part.makeCylinder(1.5875, 8, point))
    solid = solid.removeSplitter()
    cross = 2*64.3*12.3-12.3**2 + 4*math.pi*1.5875**2
    end = 18*12.3 + 6.15**2 + math.pi*1.5875**2
    hole = math.pi*(1.75**2*4.65 + 1.35/3*(3.1**2+3.1*1.75+1.75**2))
    expected = 6*(12800-cross-4*end)-4*hole
    check(solid.isValid() and len(solid.Solids) == 1 and abs(solid.Volume-expected) < 1e-6,
          "Independent plate volume")
    return solid


def compare(solid, expected):
    check(solid.isValid() and len(solid.Solids) == 1, "Invalid plate solid")
    check((solid.Solids[0].CenterOfMass-expected.Solids[0].CenterOfMass).Length < .00001, "Shifted plate")
    delta = abs(solid.cut(expected).Volume) + abs(expected.cut(solid).Volume)
    check(delta < .0001 and abs(solid.Volume-expected.Volume) < .0001, "Plate material changed")
    return delta


def controller(job, number):
    shape, params = p.TOOLS[number]
    template = shape + ".fcstd"
    bit = Bit.Factory.Create("PlateBit"+shape, template)
    for key, val in params.items():
        setattr(bit, key, val)
    if shape == "chamfer":
        # FreeCAD's generic template adds 1 µm at the radius to support pointed bits.
        # Our tip is a real 2 mm flat. Remove that offset in this job's local copy.
        sketch, = [o for o in bit.BitBody.Group if o.TypeId == "Sketcher::SketchObject"]
        key, expr = next((k, s) for k, s in sketch.ExpressionEngine if ".TipDiameter" in s)
        check(expr.endswith(" / 2 + 1 um"), "Unexpected chamfer template")
        sketch.setExpression(key, expr.removesuffix(" + 1 um"))
    bit.Proxy._updateBitShape(bit)
    proxy = bit.Proxy
    bit.Proxy = None
    bit.BitShape = template
    bit.Proxy = proxy
    tc = Controller.Create("PlateTC"+shape, tool=bit, toolNumber=number)
    tc.Label = f"T{number} · {shape} · Ø{params['Diameter']} mm · unqualified"
    job.Proxy.addToolController(tc)
    for key in RATES:
        tc.setExpression(key, None)
        setattr(tc, key, 0)
    return tc


def drilling(doc, job, name):
    op = doc.addObject("Path::FeaturePython", name)
    op.Proxy = Drilling.ObjectDrilling(op, name, job)
    op.Base = []
    points = p.FIXTURE if name == "Fixture" else [r["bore"] for r in p.register()]
    op.Locations = [V(x, y, 0) for x, y in points]
    for key, val in (("StartDepth", 0), ("FinalDepth", p.DEPTHS[name]), ("SafeHeight", 10),
                     ("ClearanceHeight", 10), ("RetractHeight", 10)):
        op.setExpression(key, None)
        setattr(op, key, val)
    for key in ("PeckEnabled", "DwellEnabled", "KeepToolDown", "feedRetractEnabled", "AddTipLength"):
        setattr(op, key, False)
    op.ExtraOffset = "None"
    return op


def build(sources, refs):
    doc = App.newDocument("R15Plate")
    try:
        doc.Label = "R15 · three flush gussets · unqualified setup"
        parts = []
        for site, (x, y, cx) in p.SITES.items():
            shape = Part.read(str(BREPS / (site+".brep")))
            shape.translate(V(-x, -y, -1350))
            shape.rotate(V(), V(1, 0, 0), 180)
            shape.translate(V(cx, 120, 0))
            compare(shape, refs[site])
            obj = doc.addObject("Part::Feature", "Gusset"+site)
            obj.Shape = shape
            obj.Label = site + " · exposed face up"
            obj.addProperty("App::PropertyString", "SourceSHA256", "Registration")
            obj.SourceSHA256 = sources[site]
            obj.setEditorMode("SourceSHA256", 1)
            parts.append(obj)
        job = Job.Create("PlateJob", parts)
        job.Label = "R15 · 600 × 240 × 6 mm offcut · manufacturing BLOCKED"
        job.Description = ("Engineering review only. Verify stock and secure before fixture drilling. "
                           "Stop for six screws, then stop and re-zero at each manual tool change.")
        job.PostProcessor = [""]
        job.PostProcessor = ""
        job.PostProcessorArgs = ""
        job.PostProcessorOutputFile = ""
        job.Fixtures = ["G54"]
        old = job.Stock
        job.Stock = Stock.CreateBox(job, V(600, 240, 6), App.Placement(V(0, 0, -6), App.Rotation()))
        doc.removeObject(old.Name)
        defaults = list(job.Tools.Group)
        tc = {4: controller(job, 4)}
        for old in defaults:
            tool = old.Tool
            job.Tools.removeObject(old)
            doc.removeObject(old.Name)
            doc.removeObject(tool.Name)
        # Headless 1.0 cannot prompt for a tool. Add the other controllers after
        # creating the operations, then explicitly assign every controller.
        for name in p.STAGES:
            if name in p.DEPTHS:
                op = drilling(doc, job, name)
            else:
                op = Custom.Create(name, parentJob=job)
                op.Source = "Text"
                op.Gcode = p.custom(name)
            op.Label = LABELS[name]
            job.Proxy.addOperation(op)
        for number in (3, 1):
            tc[number] = controller(job, number)
        for name, number in p.STAGES.items():
            doc.getObject(name).ToolController = tc[number]
        doc.recompute()
        paths(doc)
        doc.saveAs(str(OUTPUT))
    finally:
        App.closeDocument(doc.Name)


def paths(doc):
    job = doc.PlateJob
    check(not any("Invalid" in obj.State for obj in doc.Objects), "Invalid CAM objects")
    check(job.Fixtures == ["G54"] and not job.PostProcessor and not job.PostProcessorOutputFile,
          "Work offset or postprocessor")
    stock = job.Stock.Shape
    bb = stock.BoundBox
    check([bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax] == [0, 0, -6, 600, 240, 0] and
          abs(stock.Volume-864000) < 1e-6, "Stock origin or thickness")
    tools = {tc.ToolNumber: tc for tc in job.Tools.Group}
    check(len(job.Tools.Group) == 3 and tools.keys() == p.TOOLS.keys(), "Unexpected tools")
    for number, tc in tools.items():
        p.tool_change(number, p.parse_commands(tc.Path.toGCode().splitlines()))
        template, params = p.TOOLS[number]
        bit = tc.Tool
        check(all(not getattr(tc, k) for k in RATES) and bit.BitShape == template+".fcstd" and
              all(getattr(bit, k).Value == v for k, v in params.items()), "Altered tool")
        # Inspect actual cutting geometry, including the tip and full-diameter shoulder.
        for radius, z in {1: [(1.5875, 0), (1.5875, bit.Length.Value)],
                          3: [(0, 0), (1.75, 1.75/math.tan(math.radians(59)))],
                          4: [(1, 0), (4, 3)]}[number]:
            check(any(math.dist((math.hypot(v.X, v.Y), v.Z), (radius, z)) < 1e-7
                      for v in bit.Shape.Vertexes), "Tool shape changed")
    result = {}
    for op in job.Operations.Group:
        name = op.Name
        check(op.Active and op.Label == LABELS[name] and op.ToolController == tools[p.STAGES[name]],
              "Unexpected operation or handoff")
        raw = PathUtils.getPathWithPlacement(op).toGCode()
        result[name] = list(p.parse_commands(raw.splitlines()))
    p.check_paths(result)
    return p.signature(result)


def models(doc, sources, refs):
    parts = [obj for obj in doc.Objects if obj.TypeId == "Part::Feature"]
    clones = doc.PlateJob.Model.Group
    check(len(parts) == len(clones) == 3, "Missing or duplicate model")
    evidence = {}
    for site, ref in refs.items():
        model = doc.getObject("Gusset"+site)
        clone, = [obj for obj in clones if obj.Objects == [model]]
        check(model in parts and model.SourceSHA256 == sources[site], "Plate link mismatch")
        evidence[site] = [compare(obj.Shape, ref) for obj in (model, clone)]
    return evidence


def controls(doc, sources, refs):
    rejected = []

    def reject(label, obj, key, bad, reason):
        old = getattr(obj, key)
        old = old.Value if hasattr(old, "Value") else old
        setattr(obj, key, bad)
        doc.recompute()
        try:
            if key == "Placement":
                models(doc, sources, refs)
            else:
                paths(doc)
        except ValueError as exc:
            check(str(exc) == reason, f"{label} failed for wrong reason: {exc}")
            rejected.append(label)
        else:
            raise ValueError(label + " escaped")
        setattr(obj, key, old)
        doc.recompute()

    reject("missing_bore", doc.Through, "Locations", doc.Through.Locations[:-1], "Through inventory")
    seats = list(doc.Seats.Locations)
    seats[0] += V(1, 0, 0)
    reject("shifted_seat", doc.Seats, "Locations", seats, "Seats station")
    reject("shallow_seat", doc.Seats, "FinalDepth", -2.06, "Seats depth")
    reject("missing_stop", doc.ChangeToMill, "Gcode", doc.ChangeToMill.Gcode[:-1], "ChangeToMill motion")
    reject("wrong_park", doc.ChangeToSeat, "Gcode", ["G0 Z10", "G0 X42 Y5", "M5", "M0"],
           "ChangeToSeat motion")
    reject("missing_slot", doc.Slots, "Gcode", doc.Slots.Gcode[len(p.raster())+3:], "Slots motion")
    lines = list(doc.Profiles.Gcode)
    first = next(i for i, line in enumerate(lines) if "Z-6" in line)
    reject("severed_tabs", doc.Profiles, "Gcode", lines[:first]+[
        line.replace("Z-4.5", "Z-6") for line in lines[first:]], "Profiles motion")
    clone = doc.PlateJob.Model.Group[0]
    moved = clone.Placement
    moved.Base = moved.Base + V(1, 0, 0)
    reject("shifted_clone", clone, "Placement", moved, "Shifted plate")
    return rejected


def run():
    check(App.Version()[:3] == ["1", "0", "0"] and Part.OCC_VERSION == "7.7.2", "Plate runtime")
    sources = p.inputs(BREPS)
    refs = {site: reference(cx) for site, (_, _, cx) in p.SITES.items()}
    build(sources, refs)
    doc = App.openDocument(str(OUTPUT))
    try:
        saved = paths(doc)
        original = models(doc, sources, refs)
        job = doc.PlateJob
        for obj in [*job.Model.Group, *job.Operations.Group, job.Stock, *[tc.Tool for tc in job.Tools.Group]]:
            obj.touch()
        doc.recompute()
        solved = paths(doc)
        check(solved == saved, "Solved paths changed")
        after = models(doc, sources, refs)
        rejected = controls(doc, sources, refs)
        check(solved == paths(doc), "Fault restoration failed")
        record = dict(saved=saved, solved=solved, rejected=rejected, original=original, recomputed=after,
                      source=sources, sha256=p.digest(OUTPUT), freecad="1.0.0", occt=Part.OCC_VERSION)
    finally:
        App.closeDocument(doc.Name)
    Path("native.json").write_text(json.dumps(record, allow_nan=False))


if __name__ == "__main__":
    run()
