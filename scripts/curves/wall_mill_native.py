"""Independent section comparison of actual saved and recomputed T1 sweeps."""

import FreeCAD as App
import Part
import shapely as sh
from curves import wall_drill as drill
from curves import wall_mill as plan
from curves import wall_tools
from curves.wall_data import BLANKS, SUPPORTS, WALLS
from r14.plan import digest, require
from r15.web_native import motions
from s1 import finish_native as native
from s1.finishing import signature
from s1.rough_native import compare

V = App.Vector


def profile(shape, axis, station):
    """All drill holes have already been removed. These sections are polygonal."""
    result = sh.Polygon()
    for wire in shape.slice(V(*axis), station):
        points = [(v.X, v.Y if axis[2] else v.Z) for v in wire.OrderedVertexes]
        region = sh.Polygon(points)
        require(region.is_valid and region.area > 0, "Broken native wall section")
        result = result.symmetric_difference(region)
    require(not result.is_empty, "Missing native wall section")
    return result


def wall_replay(part, target, traces):
    length = BLANKS[part][2] - 2
    material = sh.box(-1, 0, length + 1, 100)
    # Compare each layer with native material and check the thin back lands.
    paths = {}
    for d, points in traces:
        paths.setdefault(d, []).append(sh.LineString(points))
    floor = sh.Polygon()
    residual = overcut = skin = 0
    passes = {}
    for d in sorted(paths, reverse=True):
        key = tuple(line.wkb for line in paths[d])
        if key not in passes:
            passes[key] = sh.MultiLineString(paths[d]).buffer(plan.R, quad_segs=64)
        floor = floor.union(passes[key])
        # On inclined walls only the straight end trims run through 12 mm.
        # Witness the middle of the last 0.02 mm skin away from its grazing
        # intersection with the back. Check the full-height end trim too.
        back = d == 12 and part in ("09C-01", "07D-04")
        plane = profile(target, (0, 0, 1), -d + (0.01 if back else 0.001))
        loss = plane.intersection(floor).area
        left = material.difference(floor).difference(plane).area
        overcut = max(overcut, loss)
        if back:
            # 2 shoulders 12 × 37.5, 2 bridge openings 26 × 12 and two
            # 0.005 × 100 finishing margins remain at this section.
            skin = left
            b = target.BoundBox
            require(
                loss < 0.0001
                and abs(left - 1525) < 0.001
                and b.XMin >= -0.005
                and b.XMax <= length + 0.005,
                f"{part} wall depth {d}, overcut {loss}, skin {left}",
            )
            continue
        require(
            loss < 0.0001 and left < 11,
            f"{part} wall depth {d}, overcut {loss}, remaining {left} mm²",
        )
        residual = max(residual, left)
    return {
        "back_skin_mm2": skin,
        "max_residual_mm2": residual,
        "max_overcut_mm2": overcut,
        "depths": len(paths),
    }


def support_replay(stage, target, traces):
    # The 51 long passes are parallel to the support height. Compare their
    # full cutter width with the actual centre section of the packing land.
    lanes = [
        sh.box(p[0][0] - plan.R, -d, p[0][0] + plan.R, 0)
        for d, p in traces
        if len(p) == 2
    ]
    swept = sh.union_all(lanes).intersection(sh.box(0, -16, 50, 0))
    plane = profile(target, (0, 1, 0), 50)
    loss = plane.intersection(swept).area
    opening = sh.box(0, -8, 50, 0).difference(plane)
    # Only the upper half belongs to this setup. The reverse face is
    # addressed by the other registration.
    left = opening.difference(swept).area
    require(loss < 1e-4 and left < 3, f"Support face loss {loss}, stock {left}")
    report = {"face_residual_mm2": left, "max_overcut_mm2": loss}
    if stage == "Inner":
        depth = max(d for d, _ in traces)
        cuts = sh.MultiLineString([p for d, p in traces if d == depth]).buffer(
            plan.R, quad_segs=64
        )
        plane = profile(target, (0, 0, 1), -depth + 0.001)
        loss = plane.intersection(cuts).area
        left = sh.box(0, 0, 50, 100).difference(plane).difference(cuts).area
        require(
            loss < 1e-4 and left < 2.3, f"Support shoulder loss {loss}, stock {left}"
        )
        report.update(shoulder_residual_mm2=left, shoulder_loss_mm2=loss)
    return report


def intermediate(part, target):
    """Nominal stock after dressing the outside face of each 16 mm support."""
    y0 = 2048 if part == "09D-02" else 1242
    lands = sorted(
        (v.Y - y0, v.X) for v in target.Vertexes if v.X > 505 and abs(v.Z - 1350) < 1e-5
    )
    require(
        len(lands) == 3
        and all(
            abs(a - x) < 1e-6 and abs(b - y) < 1e-6
            for (a, b), (x, y) in zip(lands, plan.LANDS[part]["Outer"], strict=True)
        ),
        "Wrong support taper",
    )
    points = [V(x, y0 + t, 1350) for t, x in [(0, 494), *lands, (50, 494), (0, 494)]]
    return Part.Face(Part.makePolygon(points)).extrude(V(0, 0, 100))


def shapes(part, stage, target, setup):
    place = drill.placement(setup)
    if part in SUPPORTS:
        start = Part.makeBox(
            16, 50, 100, V(494, 2048 if part == "09D-02" else 1242, 1350)
        )
        outer = intermediate(part, target)
        if stage == "Outer":
            return drill.local(start, place), drill.local(outer, place)
        return drill.local(outer, place), drill.local(target, place)
    return Part.makeBox(BLANKS[part][2], 100, 12, V(-1, 0, -12)), drill.local(
        target, place
    )


def verify(doc, source, target, part, stage, expected):
    native.tool_check(doc, "Face")
    native.active(doc)
    job = doc.JobS1
    (clone,) = job.Model.Group
    require(
        job.Fixtures == ["G54"]
        and not job.PostProcessor
        and not job.PostProcessorOutputFile
        and clone.Objects == [doc.Target]
        and job.Stock == doc.InputStock
        and doc.Cut.ToolController == doc.Stop.ToolController == doc.S1Tool,
        "Wrong wall mill setup",
    )
    for a, b in (
        (doc.Target.Shape, target),
        (clone.Shape, target),
        (job.Stock.Shape, source),
    ):
        compare(a, b)
    cmds = motions(doc.Cut)
    require(signature(cmds) == expected, "Changed T1 path")
    traces = plan.traces(part, stage, cmds, motions(doc.Stop))
    if part in SUPPORTS:
        return support_replay(stage, clone.Shape, traces)
    return wall_replay(part, clone.Shape, traces)


def trial(part, stage, unbored, out):
    path = out / f"{part}_{stage}.FCStd"
    setup = plan.frame(part, stage)
    source, target = shapes(part, stage, unbored, setup)
    require(
        target.cut(source).Volume < 1e-4 and source.Volume > target.Volume,
        "T1 target outside stock",
    )
    drill.build(path, part, stage, setup, source, target, plan.commands(part, stage))
    cmds, stop = wall_tools.archive(path, 1)
    plan.traces(part, stage, cmds, stop)
    expected = signature(cmds)
    damaged = [(k, dict(p)) for k, p in cmds]
    damaged[2][1]["Z"] -= 0.5
    for bad in (cmds[4:], damaged):
        try:
            plan.traces(part, stage, bad, stop)
        except ValueError:
            continue
        raise ValueError("Missed malformed T1 pass")
    doc = App.openDocument(str(path))
    try:
        saved = verify(doc, source, target, part, stage, expected)
        native.solve(doc)
        solved = verify(doc, source, target, part, stage, expected)
    finally:
        App.closeDocument(doc.Name)
    return {
        "file": path.name,
        "stage": stage,
        "sha256": digest(path),
        "register": setup,
        "saved": saved,
        "recomputed": solved,
        "signature": expected,
    }


def mill(parts, out):
    groups = wall_tools.schedule()
    records = {}
    for part in WALLS:
        print("INFO wall milling", part, flush=True)
        rows = {stage: r for (p, stage), r in groups.items() if part == p}
        unbored = drill.blank(parts[part], rows)
        stages = ["Outer", "Inner"] if part in SUPPORTS else ["Profile"]
        records[part] = [trial(part, k, unbored, out) for k in stages]
    return records
