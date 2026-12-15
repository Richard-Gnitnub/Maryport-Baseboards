"""Build and verify the twelve released-part, outward-facing T4 jobs in FreeCAD."""

import math

import FreeCAD as App
import Part
from curves import former_seats as seats
from curves import former_slots as slots
from Path.Main import Job
from Path.Op import Custom, Drilling
from r13.profile_checks import same_brep
from r14.plan import digest, require
from r15.web_native import motions
from s1 import finish_native as finish
from s1 import finishing
from s1.rough_native import compare

V = App.Vector


def locations(part):
    return [V(*axis["local"], 0) for axis in seats.axes(part).values()]


def register(part, solid, finished):
    """Check actual cylinder walls and both cone rims on the outside of each former."""
    points = locations(part)
    walls = [
        f
        for f in solid.Faces
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.75) < 1e-6
    ]
    cones = [f for f in solid.Faces if isinstance(f.Surface, Part.Cone)]
    require(
        len(walls) == len(points)
        and len(cones) == (len(points) if finished else 0)
        and solid.isValid()
        and len(solid.Solids) == 1,
        "Wrong T4 stock or seat count " + part,
    )
    for point in points:

        def face(group, point=point):
            (f,) = [f for f in group if math.dist(f.Surface.Center[:2], point[:2]) < 1e-6]
            # The UV bounding rectangle can overlap the seam on a rounded
            # G81 axis. Measure the full circular rim on the broad face.
            z, r = (-12, 1.75) if group is walls else (0, 3.1)
            arcs = [
                e
                for e in f.Edges
                if isinstance(e.Curve, Part.Circle)
                and abs(e.Curve.Radius - r) < 1.0e-6
                and abs(e.BoundBox.ZMax - z) < 1.0e-6
                and abs(e.BoundBox.ZMin - z) < 1.0e-6
            ]
            require(
                abs(sum(e.Length for e in arcs) / r - math.tau) < 1.0e-6,
                "Interrupted former clearance",
            )
            return f

        wall = face(walls)
        require(
            abs(wall.BoundBox.ZMin + 12) < 1e-6
            and abs(wall.BoundBox.ZMax + (1.35 if finished else 0)) < 1e-6,
            "T4 through-bore depth",
        )
        if finished:
            f = face(cones)
            u, _, a, b = f.ParameterRange
            rims = sorted(
                (math.dist(p[:2], f.Surface.Center[:2]), p.z)
                for p in (f.valueAt(u, a), f.valueAt(u, b))
            )
            require(
                math.dist(rims[0], (1.75, -1.35)) < 1.0e-6
                and math.dist(rims[1], (3.1, 0)) < 1.0e-6
                and abs(abs(f.Surface.SemiAngle) - math.pi / 4) < 1.0e-6,
                "Incorrect T4 mouth",
            )


def build(part, path, raw, target):
    doc = App.newDocument("CornerSeats")
    try:
        doc.Label = path.stem
        panel = doc.addObject("Part::Feature", "Target")
        panel.Shape = target
        panel.Label = part + " · finished seats"
        job = Job.Create("Job", [panel])
        job.Label = part + " · T4 · review only"
        datum = (
            "flip about X and mirror Y in sheet height" if seats.lower(part) else "retain sheet XY"
        )
        job.Description = f"Release, clean and inspect first. T4 only. Fresh G54, {datum}. Verify clamps before manual start. Manufacturing blocked."
        job.PostProcessor = [""]
        job.PostProcessor = job.PostProcessorOutputFile = job.PostProcessorArgs = ""
        job.Fixtures = ["G54"]
        old = job.Stock
        stock = doc.addObject("Part::Feature", "InputStock")
        stock.Shape = raw
        stock.Label = part + " · nominal released stock"
        job.Stock = stock
        doc.removeObject(old.Name)
        stock.Visibility = False
        tc = finish.controller(doc, job, 4)
        op = doc.addObject("Path::FeaturePython", "Cut")
        op.Proxy = Drilling.ObjectDrilling(op, op.Name, job)
        op.Base = []
        op.Locations = locations(part)
        for name, v in seats.SETTINGS.items():
            op.setExpression(name, None)
            setattr(op, name, v)
        for name in finish.FLAGS:
            setattr(op, name, False)
        op.ExtraOffset = "None"
        op.Label = f"{part} · {len(op.Locations)} countersinks · Ø6.2 × 90°"
        op.ToolController = tc
        job.Proxy.addOperation(op)
        stop = Custom.Create("Stop", parentJob=job)
        stop.Source = "Text"
        stop.Gcode = finish.PARK
        stop.Label = "Park and stop · inspect before changing tools"
        stop.ToolController = tc
        job.Proxy.addOperation(stop)
        doc.recompute()
        doc.saveAs(str(path))
    finally:
        App.closeDocument(doc.Name)


def controls(doc, part):
    op = doc.Cut
    points = list(op.Locations)
    failures = []
    for obj, key, value, reason in (
        (op, "Locations", points[:-1], "Missing T4 cycle"),
        (op, "Locations", [points[0] + V(0.2, 0, 0), *points[1:]], "Misplaced T4 seat"),
        (op, "FinalDepth", -1.35, "Wrong T4 cycle"),
        (doc.Stop, "Gcode", finish.PARK[:-1], "T4 missing manual stop or park"),
    ):
        original = getattr(obj, key)
        setattr(obj, key, value)
        doc.recompute()
        try:
            seats.check(part, motions(op), motions(doc.Stop))
        except ValueError as exc:
            require(str(exc) == reason, "Unexpected T4 rejection")
            failures.append(reason)
        else:
            raise ValueError("T4 control accepted " + reason)
        setattr(obj, key, original)
        doc.recompute()
        seats.check(part, motions(op), motions(doc.Stop))
    return failures


def trial(out, part, shape):
    target = shape.copy()
    if seats.lower(part):
        target.rotate(V(), V(1, 0, 0), 180)
        target.translate(V(0, slots.frames()[part]["blank_size_mm"][1], -12))
    register(part, target, True)
    # Fill only the countersinks, leaving even the original B-spline walls intact.
    # Extruding the opposite face loses small differences in lower former trims.
    points = locations(part)
    plugs = Part.makeCompound([Part.makeCylinder(3.2, 2, V(*p[:2], -2)) for p in points])
    walls = Part.makeCompound([Part.makeCylinder(1.75, 14, V(*p[:2], -13)) for p in points])
    (raw,) = target.fuse(plugs, 1.0e-6).cut(walls, 1.0e-6).removeSplitter().Solids
    require(
        abs(raw.Volume - target.Volume - len(points) * seats.REMOVED) < 1.0e-4, "Former raw volume"
    )
    register(part, raw, False)
    path = out / seats.filename(part)
    build(part, path, raw, target)
    signature = seats.archived(path, part)
    job_report = {"sha256": digest(path), "signature": signature}
    doc = App.openDocument(str(path))
    try:
        job, op, stop = doc.Job, doc.Cut, doc.Stop
        cache = {}
        swept = {}
        for mode in ("saved", "recomputed"):
            if mode == "recomputed":
                for obj in (doc.Clone, doc.S1Tool, op, stop):
                    obj.touch()
                doc.recompute()
            require(
                not any("Invalid" in obj.State for obj in doc.Objects)
                and job.Stock == doc.InputStock
                and job.Fixtures == ["G54"]
                and job.Operations.Group == [op, stop]
                and job.Tools.Group == [doc.S1Tool]
                and op.ToolController == stop.ToolController == doc.S1Tool
                and job.Model.Group == [doc.Clone]
                and doc.Clone.Objects == [doc.Target]
                and not job.PostProcessor
                and not job.PostProcessorArgs
                and not job.PostProcessorOutputFile
                and op.Active
                and stop.Active
                and list(stop.Gcode) == finish.PARK
                and stop.Source == "Text"
                and type(op.Proxy) is Drilling.ObjectDrilling
                and not op.Base
                and op.ExtraOffset == "None"
                and not any(getattr(op, k) for k in finish.FLAGS)
                and all(getattr(op, k).Value == v for k, v in seats.SETTINGS.items())
                and all(
                    (u - v).Length < 1e-6
                    for u, v in zip(op.Locations, locations(part), strict=True)
                ),
                "T4 tool or reference changed",
            )
            finish.tool_check(doc, "Seats")
            commands = motions(op)
            require(finishing.signature(commands) == signature, "Changed saved T4 path")
            row = seats.check(part, commands, motions(stop))
            for s, t in (
                (job.Stock.Shape, raw),
                (doc.Target.Shape, target),
                (doc.Clone.Shape, target),
            ):
                (solid,) = s.Solids
                require(len(s.Faces) == len(solid.Faces), "Loose T4 geometry")
                proof = solid.cleaned().exportBrepToString()
                if not any(same_brep(a, proof) for a in cache.get(id(t), ())):
                    compare(s, t)
                    cache.setdefault(id(t), []).append(proof)
            # Sweep the actual flat-tipped cone. Its nominal radius at each z
            # is 1 + z - tip_z. Compare the analytic rims and volume with CAD
            # and include the saved XY quantisation envelope in the residual.
            cuts = [r["cut"] for r in row["cycles"].values()]
            tools = Part.makeCompound(
                [Part.makeCone(1, 4, 3, V(r["X"], r["Y"], r["Z"])) for r in cuts]
            )
            actual = job.Stock.Shape.cut(tools).removeSplitter()
            register(part, actual, True)
            # Identical saved and solved sweeps share the expensive OCCT comparison.
            key = actual.Solids[0].cleaned().exportBrepToString()
            if key not in swept:
                swept[key] = abs(actual.cut(target, 1.0e-6).Volume) + abs(
                    target.cut(actual, 1.0e-6).Volume
                )
            residual = (
                max(abs(actual.Volume - target.Volume), swept[key]) + row["displacement_mm3"]
            )
            require(
                residual < 1.0e-4
                and abs(raw.Volume - actual.Volume - row["removed_mm3"]) < 1.0e-4
                and (actual.Solids[0].CenterOfMass - target.Solids[0].CenterOfMass).Length
                < 1.0e-5,
                "T4 stock replay " + part,
            )
            job_report[mode] = dict(row, residual_mm3=residual)
        job_report["rejected"] = controls(doc, part)
    finally:
        App.closeDocument(doc.Name)
    require(digest(path) == job_report["sha256"], "T4 archive changed")
    return job_report
