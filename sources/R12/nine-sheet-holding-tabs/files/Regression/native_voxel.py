"""Replay saved FreeCAD CAM Paths through FreeCAD's headless voxel stock simulator."""

import hashlib
import json
import math
import os
from pathlib import Path

import FreeCAD as App
import Part
import Path as CAM
import PathSimulator
from PathScripts import PathUtils
from approved_features import feature_inventory, native_source_fingerprints, verify_complete_features
from geometry import polygon
from opening_plan import group_openings


def require(condition, message):
    if not condition:
        raise ValueError(message)


def move_parameters(cmd, position):
    return App.Vector(*(cmd.Parameters.get(axis, value) for axis, value in zip("XYZ", position)))


def arc_segments(cmd, start, endpoint):
    """Linearise XY I/J arcs to 0.02 mm chord error for the native voxel engine."""
    require(abs(cmd.Parameters.get("K", 0.0)) < 1e-8, "Only XY arcs are supported")
    i = cmd.Parameters.get("I", 0.0)
    j = cmd.Parameters.get("J", 0.0)
    require("R" not in cmd.Parameters and math.hypot(i, j) > 0, "Missing I/J arc centre")
    cx, cy = start.x + i, start.y + j
    radius = math.hypot(i, j)
    require(abs(radius - math.hypot(endpoint.x - cx, endpoint.y - cy)) < 0.04,
            "Arc endpoints diverge from its radius")
    a = math.atan2(start.y - cy, start.x - cx)
    b = math.atan2(endpoint.y - cy, endpoint.x - cx)
    direction = 1 if cmd.Name in {"G3", "G03"} else -1
    angle = ((b - a) * direction) % math.tau
    if math.hypot(endpoint.x - start.x, endpoint.y - start.y) < 1e-8:
        angle = math.tau
    max_angle = 2.0 * math.acos(max(0.0, 1.0 - 0.02 / radius))
    subdivisions = max(1, math.ceil(angle / max_angle))
    for step in range(1, subdivisions):
        fraction = step / subdivisions
        t = a + direction * angle * fraction
        yield App.Vector(cx + radius * math.cos(t), cy + radius * math.sin(t),
                         start.z + (endpoint.z - start.z) * fraction)
    yield endpoint


def stock_measure(simulator):
    outside, inside = simulator.GetResultMesh()
    outer_count, inner_count = outside.CountFacets, inside.CountFacets
    # The inner surface has inward orientation. Add the meshes before calculating
    # volume so the engine subtracts internal cut surfaces, as its GUI does.
    outside.addMesh(inside)
    volume = outside.Volume
    require(math.isfinite(volume) and volume > 0, "Native stock mesh has no positive volume")
    return {
        "remaining_stock_mm3": round(volume, 3),
        "external_mesh_facets": outer_count,
        "internal_mesh_facets": inner_count,
        "mesh_reports_closed": outside.isSolid(),
    }


def configure_tool(simulator, controller, resolution):
    tool = controller.Tool
    diameter = float(tool.Diameter.Value)
    cutting_length = float(tool.CuttingEdgeHeight.Value)
    require(diameter > 0.0 and cutting_length > 0.0, "Invalid flat-end tool parameters")
    stored_shape = tool.Shape
    model_bounds = stored_shape.BoundBox
    stored_widths = [round(model_bounds.XLength, 5), round(model_bounds.YLength, 5)]
    test_box = Part.makeBox(2 * diameter, 2 * diameter, 0.1, App.Vector(-diameter, -diameter, 0.5))
    edge_bounds = stored_shape.common(test_box).BoundBox
    stored_diameters = [round(edge_bounds.XLength, 5), round(edge_bounds.YLength, 5)]
    # Always use a flat-end cutting cylinder sized to the CAM controller. Some saved
    # designs still have the earlier default tool-solid diameter in the viewport.
    simulator.SetToolShape(Part.makeCylinder(diameter / 2.0, cutting_length), resolution * 0.1)
    return {"diameter_mm": diameter, "cutting_length_mm": cutting_length,
            "stored_shape_xy_mm": stored_widths, "stored_cutting_section_xy_mm": stored_diameters,
            "stored_shape_matches_diameter": all(abs(value - diameter) <= 0.001 for value in stored_diameters)}


def controller_for(operation):
    linked = operation
    visited = set()
    while hasattr(linked, "Path") and linked.Name not in visited:
        visited.add(linked.Name)
        controller = getattr(linked, "ToolController", None)
        if controller is not None:
            return controller
        linked = getattr(linked, "Base", None)
    raise ValueError(f"No tool for {operation.Name}")


def replay_job(simulator, job, position, stock_bounds, resolution):
    stage = {"name": job.Name, "operations": [], "source_rapid_moves": 0,
             "source_feed_moves": 0, "native_feed_segments": 0, "tools": {}}
    lowest = stock_bounds.ZMax
    active_tool = None
    clearance = stock_bounds.ZMax - 0.01
    for operation in job.Operations.Group:
        if getattr(operation, "Active", True) is False:
            continue
        commands = PathUtils.getPathWithPlacement(operation).Commands
        stage["operations"].append({"name": operation.Name, "commands": len(commands)})
        controller = None
        for cmd in commands:
            name = cmd.Name
            if name.startswith("(") or name in {"", "message", "M0", "M00", "M3", "M03", "M5", "M05",
                                                  "M2", "M02", "M30", "G17", "G21", "G54", "G90", "G94"}:
                continue
            require(name in {"G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03"},
                    f"Unsupported path command {name} in {operation.Name}")
            start = position.Base
            end = move_parameters(cmd, start)
            if name in {"G0", "G00"}:
                xy_travel = math.hypot(end.x - start.x, end.y - start.y)
                require(xy_travel <= 0.001 or min(start.z, end.z) >= clearance,
                        f"XY rapid moves below stock top in {operation.Name}: {start} to {end}")
                stage["source_rapid_moves"] += 1
                position = App.Placement(end, App.Rotation())
                continue
            if controller is None:
                controller = controller_for(operation)
            if active_tool != controller.Name:
                stage["tools"][controller.Name] = configure_tool(simulator, controller, resolution)
                active_tool = controller.Name
            tool = stage["tools"][controller.Name]
            stage["source_feed_moves"] += 1
            lowest = min(lowest, end.z)
            require(end.z >= stock_bounds.ZMin - 0.02,
                    f"Feed move exceeds preview stock depth in {operation.Name}")
            require(stock_bounds.ZMax - end.z < tool["cutting_length_mm"] + 0.001,
                    f"Feed depth exceeds cutting length in {operation.Name}")
            points = [end] if name in {"G1", "G01"} else arc_segments(cmd, start, end)
            for target in points:
                feed = CAM.Command("G1", dict(zip("XYZ", target)))
                position = simulator.ApplyCommand(position, feed)
                require((position.Base - target).Length < 0.0001,
                        f"Native simulator's final position diverged in {operation.Name}")
                stage["native_feed_segments"] += 1
    require(stage["source_feed_moves"] > 0, f"No active feed moves in {job.Name}")
    require(position.Base.z > stock_bounds.ZMax, f"{job.Name} ended within stock")
    stage["lowest_tool_tip_z_mm"] = round(lowest, 6)
    stage["end_position_mm"] = [round(value, 6) for value in position.Base]
    return stage, position


def stock_key(shape):
    bounds = shape.BoundBox
    return tuple(round(value, 6) for value in (bounds.XMin, bounds.YMin, bounds.ZMin,
                 bounds.XMax, bounds.YMax, bounds.ZMax, shape.Volume))


def verify_model_openings(doc, stock, openings, full_solids_checked=False):
    """Compare the native part solid against an aperture prism from the approved CAD."""
    bounds = stock.BoundBox
    low = bounds.ZMin + .03
    height = bounds.ZLength - .06
    proof = []
    for opening in openings:
        identifier = opening["opening_id"]
        part_id = opening["part_id"]
        part = doc.getObject("Part" + part_id.replace("-", "_"))
        require(part is not None and hasattr(part, "Shape") and part.Shape.isValid()
                and len(part.Shape.Solids) == 1, f"{identifier}: missing or invalid native plywood part solid.")
        wire = Part.makePolygon([App.Vector(x, y, low) for x, y in opening["native_boundary"]])
        face = Part.Face(wire)
        require(face.isValid() and abs(face.Area - opening["area_mm2"]) < .10,
                f"{identifier}: invalid approved aperture reference.")
        if full_solids_checked:
            # The approved BRep above independently checks the exact boundary.
            # Inset this DXF witness for chords crossing the true curved wall.
            inset = polygon(opening["native_boundary"]).buffer(-.02)
            require(not inset.empty and inset.type_id == 3,
                    f"{identifier}: invalid inset approved aperture")
            face = Part.Face(Part.makePolygon([App.Vector(x, y, low) for x, y in inset.exterior.coords]))
        prism = face.extrude(App.Vector(0, 0, height))
        material = part.Shape.common(prism).Volume
        require(material < .75,
                f"{identifier}: native plywood solid fills {material:.3f} mm³ of the approved opening.")
        proof.append({"opening_id": identifier, "part_id": part_id, "native_part": part.Name,
                      "witness_inset_from_dxf_mm": .02 if full_solids_checked else 0.,
                      "checked_void_mm3": round(prism.Volume, 5),
                      "native_solid_inside_approved_void_mm3": round(material, 6)})
    return proof


def replay_file(filename, resolution, mesh_output=None, require_stage_1=False, openings=(),
                features=(), feature_only=False, feature_fingerprints=None):
    input_hash = hashlib.sha256(filename.read_bytes()).hexdigest()
    doc = App.openDocument(str(filename))
    try:
        primary = doc.getObject("Job")
        fixture = doc.getObject("JobFixture")
        require(primary is not None, "Missing the primary CAM Job")
        require(fixture is not None or not require_stage_1, "Missing the first-stage fixture Job")
        jobs = [fixture, primary] if fixture is not None else [primary]
        stock = jobs[0].Stock.Shape
        require(not stock.isNull() and stock.isValid() and stock.Volume > 0, "Invalid stock")
        require(all(stock_key(job.Stock.Shape) == stock_key(stock) for job in jobs),
                "Stages disagree on stock or datum")
        feature_proof = verify_complete_features(doc, primary, features, feature_fingerprints)
        if feature_only:
            return {"result": "pass", "sha256": input_hash,
                    "approved_full_solids": feature_proof, "stages": []}
        opening_proof = verify_model_openings(doc, stock, openings, bool(feature_proof))
        simulator = PathSimulator.PathSim()
        simulator.BeginSimulation(stock, resolution)
        start = stock_measure(simulator)
        require(abs(start["remaining_stock_mm3"] - stock.Volume) < 0.05 * stock.Volume,
                "Initial voxel stock volume diverges from the FreeCAD stock shape")
        position = App.Placement(App.Vector(0, 0, stock.BoundBox.ZMax), App.Rotation())
        previous_volume = start["remaining_stock_mm3"]
        stages = []
        for job in jobs:
            stage, position = replay_job(simulator, job, position, stock.BoundBox, resolution)
            if require_stage_1:
                require(all(tool["stored_shape_matches_diameter"] for tool in stage["tools"].values()),
                        f"Saved cutter solid diameter differs from its CAM diameter in {job.Name}")
            stage.update(stock_measure(simulator))
            stage["removed_during_stage_mm3"] = round(previous_volume - stage["remaining_stock_mm3"], 3)
            require(stage["removed_during_stage_mm3"] > resolution ** 3,
                    f"Native stock did not change after {job.Name}")
            previous_volume = stage["remaining_stock_mm3"]
            stages.append(stage)
        if mesh_output:
            outside, inside = simulator.GetResultMesh()
            outside.addMesh(inside)
            mesh_output.parent.mkdir(parents=True, exist_ok=True)
            outside.write(str(mesh_output))
        return {"result": "pass", "sha256": input_hash, "stock_start": start,
                "approved_model_openings": opening_proof,
                "approved_full_solids": feature_proof,
                "stock_bounds_and_exact_volume_mm": list(stock_key(stock)), "stages": stages}
    finally:
        App.closeDocument(doc.Name)


def main():
    root = Path(os.environ["MARYPORT_SIM_ROOT"]).resolve()
    report_path = Path(os.environ["MARYPORT_SIM_OUT"]).resolve()
    resolution = float(os.environ.get("MARYPORT_SIM_RESOLUTION", "0.8"))
    selected = os.environ.get("MARYPORT_SIM_SELECT", "")
    mesh_name = os.environ.get("MARYPORT_SIM_MESH", "")
    require_stage_1 = os.environ.get("MARYPORT_SIM_REQUIRE_STAGE_1", "0") == "1"
    plan_path = os.environ.get("MARYPORT_SIM_OPENING_PLAN", "")
    opening_groups, plan_sha = group_openings(plan_path) if plan_path else ({}, None)
    feature_plan = os.environ.get("MARYPORT_SIM_FEATURE_PLAN", "")
    expected_solids = os.environ.get("MARYPORT_SIM_EXPECT_FEATURE_PARTS", "")
    feature_only = os.environ.get("MARYPORT_SIM_FEATURE_ONLY", "") == "1"
    require(feature_plan or not (expected_solids or feature_only), "Missing approved full-solid reference plan")
    feature_groups, feature_sha = feature_inventory(feature_plan, int(expected_solids) if expected_solids else None) if feature_plan else ({}, None)
    require(resolution > 0, "Resolution must be positive")
    filenames = sorted(f for f in root.rglob("*.FCStd") if selected in f.name)
    require(filenames, "No matching FCStd files")
    require(len(filenames) == int(os.environ.get("MARYPORT_SIM_EXPECTED", str(len(filenames)))),
            f"Unexpected number of FreeCAD files ({len(filenames)})")
    if opening_groups and not selected:
        require(set(opening_groups).issubset(f.relative_to(root).as_posix() for f in filenames),
                "CAM batch omits one or more native models with approved former openings.")
    if feature_groups and not selected:
        require(set(feature_groups).issubset(f.relative_to(root).as_posix() for f in filenames),
                "CAM batch omits one or more projects with approved full-solid models.")
    feature_fingerprints = native_source_fingerprints([
        reference for filename in filenames
        for reference in feature_groups.get(filename.relative_to(root).as_posix(), ())
    ])
    report = {
        "engine": "FreeCAD PathSimulator.PathSim (native voxel stock removal)",
        "freecad_version": ".".join(App.Version()[:3]),
        "nominal_resolution_mm": resolution,
        "approved_opening_plan_sha256": plan_sha,
        "approved_feature_plan_sha256": feature_sha,
        "approved_feature_count": sum(map(len, feature_groups.values())),
        "verified_full_solid_count": 0,
        "geometry_only": feature_only,
        "scope": "Saved CAM commands; I/J arcs linearised with 0.02 mm chord error. Flat-end cutting envelope "
                 "derived from CAM controller diameter and cutting length. Rapid motion checked separately. "
                 "Reported volumes are estimates from tessellated native voxel meshes. "
                 "Fixture, collet, router, spoilboard and machine/controller dynamics are outside this replay.",
        "files": {},
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    for filename in filenames:
        key = filename.relative_to(root).as_posix()
        try:
            mesh = report_path.with_name(filename.stem + '_stock.stl') if mesh_name and mesh_name in filename.name else None
            result = replay_file(filename, resolution, mesh, require_stage_1, opening_groups.get(key, ()),
                                 feature_groups.get(key, ()), feature_only, feature_fingerprints)
            print(f"NATIVE PASS {key}: {[stage['removed_during_stage_mm3'] for stage in result['stages']]}", flush=True)
        except Exception as error:
            result = {"result": "fail", "error": str(error),
                      "sha256": hashlib.sha256(filename.read_bytes()).hexdigest()}
            print(f"NATIVE FAIL {key}: {error}", flush=True)
        report["files"][key] = result
        report["passed"] = sum(row["result"] == "pass" for row in report["files"].values())
        report["failed"] = len(report["files"]) - report["passed"]
        report["expected_files"] = len(filenames)
        report["complete"] = len(report["files"]) == len(filenames)
        report["verified_full_solid_count"] = sum(len(row.get("approved_full_solids", []))
                                                  for row in report["files"].values())
        scratch = report_path.with_suffix(".json.tmp")
        scratch.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        scratch.replace(report_path)
    return report["failed"] == 0
