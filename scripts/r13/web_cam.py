"""Build and replay separate R13 web relief previews under FreeCAD 1.0.0."""
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy

import FreeCAD as App
import Part
from Path.Main import Job, Stock
from Path.Op import Custom, Drilling
from Path.Tool import Bit, Controller
from PathScripts import PathUtils

if __package__:
    from . import web
else:
    import web


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _tool(doc, job):
    bit = Bit.Factory.Create("WebEndMill", "endmill.fcstd")
    bit.Diameter = 3.175
    bit.ShankDiameter = 3.175
    bit.Label = "Ø3.175 mm flat end mill · centre cutting required"
    bit.Proxy._updateBitShape(bit)
    # Preserve the configured body across FreeCAD 1.0.0 template reloads.
    proxy = bit.Proxy
    bit.Proxy = None
    bit.BitShape = "endmill.fcstd"
    bit.Proxy = proxy
    controller = Controller.Create("TC_WebEndMill", tool=bit, toolNumber=1)
    controller.Label = "T1 · web relief preview only"
    job.Proxy.addToolController(controller)
    for field in ("VertFeed", "HorizFeed", "VertRapid", "HorizRapid", "SpindleSpeed"):
        controller.setExpression(field, None)
        setattr(controller, field, 0)
    for default in list(job.Tools.Group):
        if default.Name != controller.Name:
            old = default.Tool
            job.Tools.removeObject(default)
            doc.removeObject(default.Name)
            doc.removeObject(old.Name)
    return controller


def _build(path, fixture, rows, breps):
    blank = fixture["blank_id"]
    doc = App.newDocument("R13Web" + blank)
    try:
        parts = []
        for pid in sorted({row["part"] for row in rows.values()}):
            part = doc.addObject("Part::Feature", web.WEBS[pid]["native_model"])
            part.Label = f"{pid} · R13 relieved web"
            part.Shape = Part.read(str(breps / (pid + ".brep")))
            parts.append(part)
        job = Job.Create("JobWeb", parts)
        job.Label = f"R13 {blank} · web reliefs before profiles"
        job.Description = (
            "Review only. Retain the original secured blank and G54 after the fixture "
            "stage and any collar pilots. Re-establish T1 and Z before this separate job. "
            "Verify park and datum again before profiling. Tool plunge capability, feeds, "
            "spindle, workholding, controller and through depth await physical acceptance."
        )
        job.Fixtures = ["G54"]
        job.PostProcessor = [""]
        job.PostProcessor = ""
        job.PostProcessorArgs = ""
        job.PostProcessorOutputFile = ""
        default = job.Stock
        job.Stock = Stock.CreateBox(job, App.Vector(*fixture["stock_xy_mm"], 12),
                                    App.Placement(App.Vector(0, 0, -12), App.Rotation()))
        doc.removeObject(default.Name)
        tool = _tool(doc, job)
        op = doc.addObject("Path::FeaturePython", "WebReliefs")
        op.Proxy = Drilling.ObjectDrilling(op, op.Name, job)
        op.Label = "Ø3.175 mm · through reliefs in half-lap roots"
        op.Base = []
        op.Locations = [App.Vector(*row["xy"], 0) for row in rows.values()]
        op.ToolController = tool
        x, y, z = fixture["fixture_stage"]["park_xyz_mm"]
        for field, value in (("StartDepth", 0), ("FinalDepth", -12), ("SafeHeight", z),
                             ("ClearanceHeight", z), ("RetractHeight", z)):
            op.setExpression(field, None)
            setattr(op, field, value)
        for field in ("PeckEnabled", "DwellEnabled", "KeepToolDown", "feedRetractEnabled",
                      "AddTipLength"):
            setattr(op, field, False)
        op.ExtraOffset = "None"
        job.Proxy.addOperation(op)
        park = Custom.Create("WebPark", parentJob=job)
        park.Source = "Text"
        park.Gcode = [f"G0 Z{z}", f"G0 X{x} Y{y}"]
        park.ToolController = tool
        job.Proxy.addOperation(park)
        doc.recompute()
        _require(not any("Invalid" in obj.State for obj in doc.Objects), f"{blank} invalid preview")
        doc.saveAs(str(path))
    finally:
        App.closeDocument(doc.Name)


def _commands(op):
    return [(c.Name, {k: round(v, 6) for k, v in c.Parameters.items()})
            for c in PathUtils.getPathWithPlacement(op).Commands if not c.Name.startswith("(")]


def _motions(doc, fixture, rows):
    """Match every saved or solved cycle, retract and park to the original datum."""
    blank = fixture["blank_id"]
    job, op, park = doc.JobWeb, doc.WebReliefs, doc.WebPark
    tool = op.ToolController
    diameter = tool.Tool.Diameter.Value
    box = job.Stock.Shape.BoundBox
    _require((box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax)
             == (0, 0, -12, *fixture["stock_xy_mm"], 0) and job.Fixtures == ["G54"]
             and fixture["thickness_mm"] == 12 and job.Operations.Group == [op, park]
             and op.Active and park.Active and job.Tools.Group == [tool]
             and park.ToolController == tool and tool.ToolNumber == 1
             and not any((tool.VertFeed.Value, tool.HorizFeed.Value, tool.SpindleSpeed))
             and not op.AddTipLength and op.ExtraOffset == "None"
             and tool.Tool.BitShape == "endmill.fcstd" and diameter == 3.175
             and abs(tool.Tool.Shape.BoundBox.XLength - diameter) < 1e-6
             and not job.PostProcessor and not job.PostProcessorOutputFile,
             f"{blank} incorrect relief setup")
    x, y, z = fixture["fixture_stage"]["park_xyz_mm"]
    _require(_commands(park) == [("G0", {"Z": z}), ("G0", {"X": x, "Y": y})],
             f"{blank} incorrect park")
    sequence = _commands(op)
    retract = ("G0", {"F": 0., "Z": z})
    _require(sequence[:3] == [retract, ("G90", {}), ("G98", {})]
             and sequence[-3:] == [("G80", {}), retract, ("G0", {"Z": z})]
             and len(sequence) == 6 + 2 * len(rows), f"{blank} incomplete plunge sequence")
    cuts = {}
    for i in range(3, len(sequence) - 3, 2):
        rapid, (cycle, words) = sequence[i:i+2]
        xy = (words["X"], words["Y"])
        travel = {"F": 0., "X": xy[0], "Y": xy[1]}
        _require(rapid == ("G0", travel) and cycle == "G81"
                 and words == dict(travel, R=z, Z=-12), f"{blank} incorrect plunge cycle")
        keys = [key for key, row in rows.items() if math.dist(xy, row["xy"]) < web.PATH_EPS]
        _require(len(keys) == 1 and keys[0] not in cuts, f"{blank} misplaced plunge at {xy}")
        for screw in fixture["fixture_stage"]["screws"]:
            _require(2 * math.dist(xy, (screw["x"], screw["y"]))
                     > diameter + screw["seat_diameter_mm"], f"{blank} fixture intersection")
        cuts[keys[0]] = xy, words["Z"], diameter
    return cuts


def _models(doc, rows, breps, compare):
    """Compare every model and linked CAM clone with its R13 assembly projection."""
    clones = doc.JobWeb.Model.Group
    pids = sorted({row["part"] for row in rows.values()})
    _require(len(clones) == len(pids), "Web clone count differs")
    for pid in pids:
        ref = Part.read(str(breps / (pid + ".brep")))
        part = doc.getObject(web.WEBS[pid]["native_model"])
        linked = [clone for clone in clones if clone.Objects == [part]]
        _require(len(linked) == 1, f"{pid} missing web model link")
        compare(part.Shape, ref, pid)
        compare(linked[0].Shape, ref, pid + " CAM clone")


def _sweeps(rows, saved, breps, compare):
    """Apply measured through-plunges to each aligned pre-relief solid."""
    tools = defaultdict(list)
    for key, ((x, y), z, diameter) in saved.items():
        pid = rows[key]["part"]
        # Extend clear of both coincident stock faces for the kernel. The
        # through depth and the 12 mm stock are checked before this step.
        tools[pid].append(Part.makeCylinder(diameter / 2, 2 - z, App.Vector(x, y, z - 1)))
    results = {}
    for pid, cylinders in tools.items():
        before = Part.read(str(breps / "pre_relief" / (pid + ".brep")))
        target = Part.read(str(breps / (pid + ".brep")))
        results[pid] = compare(before.cut(Part.makeCompound(cylinders)), target, pid)
    return results


def _replay(path, fixture, rows, breps, compare):
    doc = App.openDocument(str(path))
    try:
        saved = _motions(doc, fixture, rows)
        _models(doc, rows, breps, compare)
        for obj in (*doc.JobWeb.Model.Group, doc.WebReliefs, doc.WebPark):
            obj.touch()
        doc.recompute()
        _require(not any("Invalid" in obj.State for obj in doc.Objects)
                 and all("Up-to-date" in op.State for op in (doc.WebReliefs, doc.WebPark))
                 and list(saved.items()) == list(_motions(doc, fixture, rows).items()),
                 f"{path.name} recomputed motions differ")
        _models(doc, rows, breps, compare)
        if fixture["blank_id"] == "01A":
            locations = doc.WebReliefs.Locations
            locations[0] += App.Vector(1, 0, 0)
            doc.WebReliefs.Locations = locations
            doc.recompute()
            try:
                _motions(doc, fixture, rows)
            except ValueError as exc:
                if "misplaced plunge" not in str(exc):
                    raise
            else:
                raise ValueError("Shifted editable half-lap relief escaped detection")
        return saved
    finally:
        App.closeDocument(doc.Name)


def run(output_dir, brep_dir, profile_dir):
    """Write sixteen separate, non-postprocessed jobs and return measured evidence."""
    _require(tuple(App.Version()[:3]) == ("1", "0", "0"), "Expected FreeCAD 1.0.0")
    output = Path(output_dir).resolve()
    breps = Path(brep_dir).resolve(strict=True)
    _require(not output.is_relative_to(web.SOURCE.parents[1])
             and not (output.exists() and any(output.iterdir())), "Use a fresh R13 preview directory")
    output.mkdir(parents=True, exist_ok=True)
    module = web.SOURCE / "Regression/approved_features.py"
    _require(sha256(module.read_bytes()).hexdigest()
             == "3c73e13e58c347a7c058f7e5d8707bbfbbcc8d52da37de66b8fe6cbfcc5c0ed1",
             "Unexpected R12 material comparison source")
    compare = runpy.run_path(str(module))["compare_material"]
    raw = (web.SOURCE / "FixturePlan.json").read_bytes()
    _require(sha256(raw).hexdigest()
             == "137e47334de0949c9f17a871b86e7d0bab7f07acc7d3cb8f9beea4680e364664",
             "Unexpected R12 fixture plan")
    fixtures = {row["blank_id"]: row for row in json.loads(raw)["jobs"]}
    _require(Path(profile_dir).resolve() != web.SOURCE, "Expected corrected R13 sheet jobs")
    profiles = web.read_profiles(profile_dir)
    groups = defaultdict(dict)
    for key, row in web.plan().items():
        groups[row["blank"]][key] = row
    _require(len(groups) == 16 and "01A" in groups, "Incomplete relief blanks")
    jobs, cuts = [], {}
    for blank, rows in sorted(groups.items()):
        path = output / f"Maryport_R13_{blank}_Web_Reliefs.FCStd"
        _build(path, fixtures[blank], rows, breps)
        saved = _replay(path, fixtures[blank], rows, breps, compare)
        jobs.append(dict(blank=blank, path=path.name, sha256=sha256(path.read_bytes()).hexdigest(),
                         park_xyz_mm=fixtures[blank]["fixture_stage"]["park_xyz_mm"],
                         cycles=saved, material=_sweeps(rows, saved, breps, compare)))
        cuts.update(saved)
    return dict(status="PASS", manufacturing="BLOCKED", jobs=jobs,
                fit=web.check_fit(profiles, cuts), shifted_plunge_rejected=True)
