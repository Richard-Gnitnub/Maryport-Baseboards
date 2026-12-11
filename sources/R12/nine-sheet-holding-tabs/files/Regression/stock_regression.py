#!/usr/bin/env python3
"""Replay native FreeCAD CAM against sliced plywood stock and verify the result."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from math import acos, atan2, ceil, cos, hypot, isclose, pi, sin, tau
from pathlib import Path
import re
import struct
import sys
from xml.etree import ElementTree
from zipfile import ZipFile

sys.path.append(str(Path(__file__).resolve().parents[2]))
from geometry import Geometry, distance, line, point, polygon, rectangle
from opening_plan import group_openings
from opening_regression import internal_operations, verify_openings


POSITION_TOLERANCE = 0.025
ARC_SAGITTA_MM = 0.01
RAPID_MIN_MM = 5
DEPTH_TOLERANCE = 0.025
TOKEN = re.compile(r"([A-Z])([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def limits(stock):
    return [stock.width, stock.length, stock.thickness]


@dataclass(frozen=True)
class Stock:
    width: float
    length: float
    thickness: float


@dataclass(frozen=True)
class Move:
    rapid: bool
    points: tuple


@dataclass(frozen=True)
class Cutter:
    diameter: float
    edge_length: float


@dataclass
class Operation:
    name: str
    tool: Cutter | None
    final_depth: float | None
    base: str | None
    tab_height: float | None
    tab_width: float | None
    tabs: tuple
    moves: list
    stops: list

    @property
    def minimum_z(self):
        return min(p[2] for m in self.moves for p in m.points)

    @property
    def final_xyz(self):
        return self.moves[-1].points[-1]

    def swept(self, z):
        if self.tool is None:
            return Geometry.union([])
        return swept_cutter(self.moves, z, self.tool.diameter / 2)


def prop(obj, name):
    return obj.find(f"./Properties/Property[@name='{name}']/*")


def value(obj, name, default=None):
    node = prop(obj, name)
    return node.get("value", default) if node is not None else default


def length(obj, name, default=None):
    raw = value(obj, name)
    return float(raw) if raw is not None else default


def arc_points(start, end, i, j, clockwise):
    cx, cy = start[0] + i, start[1] + j
    radius = hypot(i, j)
    end_radius = hypot(end[0] - cx, end[1] - cy)
    require(radius > 0 and abs(radius - end_radius) < POSITION_TOLERANCE,
            f"Circular move radius mismatch {radius:.5f} vs {end_radius:.5f}")
    first = atan2(start[1] - cy, start[0] - cx)
    last = atan2(end[1] - cy, end[0] - cx)
    sense = -1 if clockwise else 1
    sweep = ((last - first) * sense) % tau
    if distance(start, end) < 1e-6:
        sweep = tau
    step = min(pi / 12, 2 * acos(max(-1, 1 - ARC_SAGITTA_MM / radius)))
    count = max(1, ceil(sweep / step))
    dz = (end[2] - start[2]) / count
    return (start, *((cx + radius * cos(first+sense*sweep*k/count),
                       cy + radius * sin(first+sense*sweep*k/count), start[2]+k*dz)
                      for k in range(1, count)), end)


def parse_moves(raw, state):
    moves, stops = [], []
    for number, row in enumerate(raw.decode().splitlines(), 1):
        row = row.partition("(")[0].partition(";")[0].strip()
        if not row:
            continue
        command, _, values = row.partition(" ")
        require(command in {"G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03",
                            "M0", "M00", "M1", "M01", "M5", "M05"},
                f"Unsupported command on line {number}: {command}")
        if command.startswith("M"):
            stops.append((command, state))
            continue
        params = {token: float(number) for token, number in TOKEN.findall(values)}
        require(not params.keys() - set("XYZFIJK"),
                f"Unsupported move parameters on line {number}: {values}")
        end = tuple(params.get(axis, old) for axis, old in zip("XYZ", state, strict=True))
        rapid = command in {"G0", "G00"}
        if command in {"G2", "G02", "G3", "G03"}:
            require(abs(params.get("K", 0)) < 1e-6, "Only XY plane arcs are supported.")
            points = arc_points(state, end, params.get("I", 0.), params.get("J", 0.),
                                command in {"G2", "G02"})
        else:
            points = (state, end)
        moves.append(Move(rapid, points))
        state = end
    return moves, stops, state


def swept_cutter(moves, z, radius):
    # Subtract the flat end mill's swept disc wherever the tip is at or below
    # this stock layer. Plunges remove circles even when X and Y stay fixed.
    chains, discs, current = set(), set(), []

    def flush():
        if len(current) >= 2:
            track = tuple(current)
            chains.add(min(track, track[::-1]))
        current.clear()

    for move in moves:
        if move.rapid:
            flush()
            continue
        for a, b in zip(move.points, move.points[1:]):
            if min(a[2], b[2]) > z:
                flush()
                continue
            if distance(a, b) <= 1e-8:
                discs.add(tuple(round(v, 7) for v in a[:2]))
                flush()
                continue
            if a[2] > z or b[2] > z:
                start, finish = a, b
                t = (z - a[2]) / (b[2] - a[2])
                cross = tuple(a[i] + t * (b[i] - a[i]) for i in range(2))
                a = (*cross, z) if start[2] > z else start
                b = (*cross, z) if finish[2] > z else finish
            p, q = tuple(round(v, 7) for v in a[:2]), tuple(round(v, 7) for v in b[:2])
            if current and current[-1] != p:
                flush()
            if not current:
                current.append(p)
            if q != current[-1]:
                current.append(q)
    flush()
    known = {v for chain in chains for v in chain}
    return Geometry.union([line(track).buffer(radius, quadrants=16) for track in sorted(chains)]
                          + [point(p).buffer(radius, quadrants=16) for p in sorted(discs - known)])


class FreeCADProject:
    """Read the ordered active operations and tool parameters in the saved FCStd."""

    def __init__(self, archive):
        self.archive = archive
        root = ElementTree.fromstring(archive.read("Document.xml"))
        self.objects = {o.get("name"): o for o in root.findall("./ObjectData/Object")}

    def ordered(self, job):
        obj = self.objects[job]
        operations = self.objects[value(obj, "Operations")]
        return [entry.get("value") for entry in prop(operations, "Group")
                if value(self.objects[entry.get("value")], "Active", "true") == "true"]

    def stock(self, job):
        obj = self.objects[value(self.objects[job], "Stock")]
        dims = tuple(length(obj, key) for key in ("Length", "Width", "Height"))
        require(all(d is not None and d > 0 for d in dims), f"{job}: invalid box stock.")
        placement = prop(obj, "Placement")
        expected = {"Px": 0, "Py": 0, "Pz": -dims[2], "Q0": 0, "Q1": 0, "Q2": 0, "Q3": 1}
        require(placement is not None
                and all(abs(float(placement.get(k)) - v) < 1e-5 for k, v in expected.items()),
                f"{job}: stock must use the lower-left top datum.")
        return Stock(*dims)

    def tool(self, obj):
        controller = value(obj, "ToolController")
        if controller:
            bit = self.objects[value(self.objects[controller], "Tool")]
            diameter = length(bit, "Diameter")
            edge_length = length(bit, "CuttingEdgeHeight")
            require(diameter and edge_length, "Invalid end mill specification.")
            return Cutter(diameter, edge_length)
        parent = value(obj, "Base")
        return self.tool(self.objects[parent]) if parent else None

    def read(self, name, state):
        obj = self.objects[name]
        path = prop(obj, "Path")
        require(path is not None and path.get("file"), f"{name}: missing stored tool path.")
        placement = prop(obj, "Placement")
        if placement is not None:
            require(all(abs(float(placement.get(k)) - v) < 1e-6
                        for k, v in {"Px": 0, "Py": 0, "Pz": 0, "Q0": 0,
                                     "Q1": 0, "Q2": 0, "Q3": 1}.items()),
                    f"{name}: operation placement needs transformation.")
        motions, stops, end = parse_moves(self.archive.read(path.get("file")), state)
        tabs = ()
        positions = prop(obj, "Positions")
        if positions is not None and positions.get("file"):
            raw = self.archive.read(positions.get("file"))
            count, = struct.unpack_from("<I", raw)
            require(len(raw) == 4 + 24 * count, f"{name}: invalid tag coordinates.")
            tabs = tuple(struct.iter_unpack("<ddd", raw[4:]))
        if tabs:
            require(not len(prop(obj, "Disabled")), f"{name}: disabled holding tag.")
        operation = Operation(name, self.tool(obj), length(obj, "FinalDepth"), value(obj, "Base"),
                              length(obj, "Height") if tabs else None,
                              length(obj, "Width") if tabs else None, tabs, motions, stops)
        return operation, end


def read_ops(project, order, start):
    operations = []
    for name in order:
        try:
            operation, start = project.read(name, start)
        except (KeyError, ValueError, struct.error) as exc:
            raise ValueError(f"{name}: {exc}") from exc
        operations.append(operation)
    return operations, start


def verify_motion(op, stock):
    require(op.moves or op.stops, f"{op.name}: no motion or stop.")
    if not op.moves:
        return
    for move in op.moves:
        begin, end = move.points[0], move.points[-1]
        minimum = min(p[2] for p in move.points)
        require(minimum >= -stock.thickness - DEPTH_TOLERANCE,
                f"{op.name}: tool below nominal stock by {(-stock.thickness-minimum):.3f} mm.")
        if move.rapid:
            xy_change = distance(begin, end) > 1e-6
            require(not xy_change or minimum >= RAPID_MIN_MM - DEPTH_TOLERANCE,
                    f"{op.name}: XY rapid below modelled clearance.")
            require(end[2] >= -DEPTH_TOLERANCE or (not xy_change and end[2] > begin[2]),
                    f"{op.name}: rapid descends into stock.")
            continue
        if minimum > 0:
            continue
        require(op.tool is not None, f"{op.name}: missing cutter for stock-removal move.")
        require(minimum >= -op.tool.edge_length - DEPTH_TOLERANCE,
                f"{op.name}: flute length below programmed depth.")
        radius = op.tool.diameter / 2
        for x, y, z in move.points:
            if z <= 0:
                require(radius-POSITION_TOLERANCE <= x <= stock.width-radius+POSITION_TOLERANCE
                        and radius-POSITION_TOLERANCE <= y <= stock.length-radius+POSITION_TOLERANCE,
                        f"{op.name}: cutter sweep leaves stock at ({x:.3f}, {y:.3f}).")
    if op.final_depth is not None and op.final_depth < 0:
        require(abs(op.minimum_z - op.final_depth) <= DEPTH_TOLERANCE,
                f"{op.name}: modelled and actual cut depths differ.")


def position_region(x, y, radius):
    return point((x, y)).buffer(radius, quadrants=32)


def fixture_checks(before, after, stock, stage, park):
    screws = stage["screws"]
    require(screws, "No screws in the fixture plan.")
    require(park[2] >= RAPID_MIN_MM - DEPTH_TOLERANCE, "Stage 1 does not end at clearance Z.")
    pauses = [(op.name, cmd, xyz) for op in before + after for cmd, xyz in op.stops
              if cmd in {"M0", "M00", "M1", "M01"}]
    if stage.get("stop"):
        require(pauses == [(stage["stop"], "M0", park)], "Expected one park-and-pause boundary.")
    else:
        require(not pauses, "Separate stage files must end at the handoff without an in-file pause.")
    if expected := stage.get("park_xyz_mm"):
        require(all(abs(a - b) < POSITION_TOLERANCE for a, b in zip(park, expected, strict=True)),
                f"Stage 1 parks at {park}, expected {expected}.")
    bore_floor = -stock.thickness + 0.06
    stage_cut = Geometry.union([op.swept(-0.05) for op in before])
    stage_floor = Geometry.union([op.swept(bore_floor) for op in before])
    phase_b = {}
    seats, bores, results = [], [], []
    for screw in screws:
        x, y = screw["x"], screw["y"]
        z_top, z_seat = screw["top_z_mm"], -screw["seat_depth_mm"]
        head = position_region(x, y, screw["head_diameter_mm"] / 2)
        shank = position_region(x, y, screw["shank_diameter_mm"] / 2)
        bore = position_region(x, y, screw["bore_diameter_mm"]/2)
        seat = position_region(x, y, screw["seat_diameter_mm"]/2)
        require(z_seat < z_top <= -0.05 and 0 < screw["shank_diameter_mm"] < screw["bore_diameter_mm"]
                and screw["bore_diameter_mm"] < screw["head_diameter_mm"] < screw["seat_diameter_mm"],
                f"Invalid modelled screw envelope at ({x}, {y}).")
        bore_coverage = stage_floor.intersection(bore).area / bore.area
        require(bore_coverage > .98 and shank.difference(stage_floor).area < .01,
                f"Incomplete clearance bore at ({x}, {y}): {bore_coverage:.2%}.")
        seat_upper = Geometry.union([op.swept(z_seat + .06) for op in before])
        seat_lower = Geometry.union([op.swept(z_seat - .06) for op in before])
        seat_coverage = seat_upper.intersection(seat).area / seat.area
        land = head.difference(bore)
        land_retained = land.difference(seat_lower).area / land.area
        require(seat_coverage > .985 and land_retained > .99 and head.difference(seat_upper).area < .01,
                f"Incomplete head seat or missing bearing ledge at ({x}, {y}).")
        for z in (z_top, z_seat):
            if z not in phase_b:
                phase_b[z] = Geometry.union([op.swept(z) for op in after])
        head_clearance = head.distance(phase_b[z_top])
        shank_clearance = shank.distance(phase_b[z_seat])
        require(head_clearance > .10 and shank_clearance > .10,
                f"Stage 2 cutter intersects or grazes screw at ({x}, {y}).")
        seats.append(seat)
        bores.append(bore)
        results.append({"xy_mm": [x, y], "bore_area_fraction_cleared": round(bore_coverage, 6),
                        "seat_area_fraction_cleared": round(seat_coverage, 6),
                        "head_ledge_fraction_retained": round(land_retained, 6),
                        "head_clearance_mm": round(head_clearance, 4),
                        "shank_clearance_mm": round(shank_clearance, 4)})
    upper_outside = stage_cut.difference(Geometry.union(seats).buffer(.05)).area
    lower_outside = stage_floor.difference(Geometry.union(bores).buffer(.05)).area
    require(upper_outside < .1 and lower_outside < .1,
            f"Unexpected stock removal before fixture stop ({upper_outside:.4f}/{lower_outside:.4f} mm²).")
    return {"screws": results, "park_xyz_mm": park,
            "stage1_top_removal_mm2": round(stage_cut.area, 5),
            "stage1_floor_removal_mm2": round(stage_floor.area, 5),
            "manual_boundary": stage.get("stop") or "end of Stage 1 / separate Stage 2"}


def s5_nominal_features(op):
    centres = {
        "Counterbore": [(140, 80, 12.5), (370, 80, 12.5)],
        "Fixing": [(x, y, 3) for x in (125, 155, 355, 385) for y in (65, 95)]
        + [(140, 80, 4), (370, 80, 4)],
        "Wiring": [(200, 80, 15), (310, 80, 15)],
    }
    if op.name in centres:
        return [position_region(*p) for p in centres[op.name]], None
    if op.name == "Mortise":
        r = op.tool.diameter / 2
        rect = polygon(rectangle(248.9, 60.75, 12.2, 37.5))
        reachable = rect.buffer(-r).buffer(r, quadrants=32)
        return [reachable], rect.area - reachable.area
    return [], None


def feature_checks(op, size, upper):
    nominal, corner_allowance = s5_nominal_features(op)
    floors = {
        "Counterbore": -3., "Fixing": -size.thickness, "Wiring": -size.thickness,
        "Mortise": -size.thickness, "KerfsA": -size.thickness + 3.,
        "KerfsB": -size.thickness + 2.5, "KerfsC": -size.thickness + 2.,
    }
    if op.name in floors:
        require(abs(op.minimum_z - floors[op.name]) <= DEPTH_TOLERANCE,
                f"{op.name}: simulated depth changed from the approved feature.")
    required_count = 19 if op.name in {"KerfsA", "KerfsB", "KerfsC"} else len(nominal)
    z = (op.final_depth if op.final_depth is not None else op.minimum_z) + .02
    lower = op.swept(z)
    areas = [p.area for p in lower.parts() if p.area > .05]
    require(areas and lower.area > .05, f"{op.name}: no removed material at feature floor.")
    if required_count:
        require(len(areas) == required_count,
                f"{op.name}: simulated {len(areas)} openings, expected {required_count}.")
    coverage = []
    if nominal:
        coverage = [lower.intersection(shape).area / shape.area for shape in nominal]
        expected = Geometry.union(nominal)
        require(min(coverage) > .983 and lower.difference(expected.buffer(.04)).area < .1,
                f"{op.name}: removed {lower.area:.3f} mm² at depth, expected {expected.area:.3f} mm² "
                f"at the approved positions. Smallest feature coverage {min(coverage):.2%}.")
    require(lower.area >= upper.area * .975,
            f"{op.name}: material remains across more than 2.5% of the opening at depth.")
    result = {"operation": op.name, "floor_mm": round(z - .02, 5), "openings": len(areas),
              "floor_area_mm2": round(lower.area, 5),
              "remaining_stock_thickness_mm": round(size.thickness + z - .02, 5)}
    if coverage:
        result["fraction_of_nominal_reachable_target"] = [round(v, 6) for v in coverage]
    if corner_allowance is not None:
        result["unreachable_square_corner_area_mm2"] = round(corner_allowance, 5)
    return result


def verify_perimeters(project, after, stock, retained, corner, cache, fixture_removal, internal):
    perimeter_ops = [op for op in after if op.tabs and op.name not in internal]
    all_profiles = [op for op in after if op.name.startswith("Tabs")]
    require(perimeter_ops and perimeter_ops == all_profiles, "A tabbed operation lost its tab placement.")
    first_profile = after.index(perimeter_ops[0])
    require(all(op.tabs for op in after[first_profile:]), "A face operation follows outside profiles.")
    known_profile_bases = {op.base for op in perimeter_ops}
    require(not known_profile_bases.intersection(op.name for op in after),
            "An untagged base profile is enabled alongside its holding-tab operation.")
    z_below = {-stock.thickness + p.tab_height - .06 for p in perimeter_ops}
    require(len(z_below) == 1, "Expected one approved holding-tab height.")
    z_tab = z_below.pop()
    z_above = z_tab + .12
    z_bottom = -stock.thickness + .02
    removed_under_tabs = Geometry.union([cache(op, z_tab) for op in after] + [fixture_removal(z_tab)])
    remainder = retained.difference(removed_under_tabs)
    safe_region = [part for part in remainder.parts() if part.contains(corner)]
    require(len(safe_region) == 1, "No stock margin remains connected below the tabs.")
    other_operations = [op for op in after if op not in perimeter_ops]
    feature_removal = Geometry.union([cache(op, z_tab) for op in other_operations] + [fixture_removal(z_tab)])
    report = []
    for op in perimeter_ops:
        require(op.tab_height > 0 and op.tab_width > 0, f"{op.name}: invalid tab size.")
        require(abs(op.minimum_z + stock.thickness) <= DEPTH_TOLERANCE,
                f"{op.name}: outside cut does not reach base of stock.")
        base, _ = project.read(op.base, (0., 0., 10.))
        full = cache(base, -.06)
        upper = cache(op, -.06)
        below = cache(op, z_tab)
        above = cache(op, z_above)
        bottom = cache(op, z_bottom)
        require(full.difference(upper.buffer(.04)).area < .30
                and upper.difference(full.buffer(.04)).area < .30,
                f"{op.name}: tabbed top outline differs from the base contour.")
        interior = [part for part in retained.difference(upper).parts() if not part.contains(corner)]
        require(interior, f"{op.name}: surface cut fails to surround the part.")
        core = max(interior, key=lambda p: p.area).difference(feature_removal)
        require(core.area > 0, f"{op.name}: simulator found no part material.")
        attachment = safe_region[0].intersection(core).area / core.area
        require(attachment > .995, f"{op.name}: part no longer connected to stock margin ({attachment:.3%}).")
        witnesses = [point(xyz[:2]) for xyz in op.tabs]
        require(all(above.contains(p) for p in witnesses), f"{op.name}: a tab blocks the upper perimeter pass.")
        own_clearance = min(below.distance(p) for p in witnesses)
        combined_clearance = min(removed_under_tabs.distance(p) for p in witnesses)
        require(own_clearance > 1.50 and combined_clearance > .03,
                f"{op.name}: one or more bridges have been cut by the machining sequence.")
        allowance = Geometry.union([p.buffer(op.tab_width / 2 + op.tool.diameter + .8) for p in witnesses])
        missed = upper.difference(bottom.buffer(.04)).difference(allowance).area
        require(missed < .30, f"{op.name}: {missed:.4f} mm² of non-tabbed contour remain at bottom.")
        report.append({"operation": op.name, "tabs": len(witnesses),
                       "combined_tab_clearance_min_mm": round(combined_clearance, 5),
                       "part_fraction_connected_below_tabs": round(attachment, 7),
                       "top_removed_mm2": round(upper.area, 5), "bottom_removed_mm2": round(bottom.area, 5)})
    return report, [z_above, z_tab, z_bottom]


def run_one(unit):
    filename, raw, fixture, openings = unit
    try:
        with ZipFile(BytesIO(raw)) as archive:
            project = FreeCADProject(archive)
            stock = project.stock("Job")
            retained = polygon(rectangle(0, 0, stock.width, stock.length))
            corner = point((1., 1.))
            default_start = (0., 0., 10.)
            before = []
            after_names = project.ordered("Job")
            if fixture:
                require(all(isclose(a, b, abs_tol=.00001)
                            for a,b in zip(limits(stock), [*fixture["stock_xy_mm"], fixture["thickness_mm"]], strict=True)),
                        "Fixture plan and native stock dimensions differ.")
                stage = fixture["fixture_stage"]
                require(stage["before"] == project.ordered("JobFixture")
                        and stage["after"] == after_names, "Fixture plan and native operation order differ.")
                require(project.stock("JobFixture") == stock, "Setup stock changes at the stage boundary.")
                before, default_start = read_ops(project, stage["before"], default_start)
            after, _ = read_ops(project, after_names, default_start)
            internal = internal_operations(openings, after)
            for op in before + after:
                verify_motion(op, stock)
            cut_cache = {}

            def cached(op, z):
                key = (op.name, round(z, 8))
                if key not in cut_cache:
                    cut_cache[key] = op.swept(z)
                return cut_cache[key]

            def before_union(z):
                return Geometry.union([cached(op, z) for op in before])

            setup = fixture_checks(before, after, stock, stage, default_start) if fixture else None
            design = verify_openings(openings, after, internal, stock, retained, corner, cached, before_union)
            report, z_checks = verify_perimeters(
                project, after, stock, retained, corner, cached, before_union, internal)
            stock_layers = []
            for z in [-.06, -3., -6., -9., *z_checks]:
                chips = Geometry.union([cached(op, z) for op in after] + [before_union(z)])
                residual = retained.difference(chips)
                require(abs(residual.area + chips.area - retained.area) < .15,
                        f"Stock layer {z:.2f}: lost or cut stock falls outside the sawn blank.")
                stock_layers.append({"z_mm": round(z, 6), "material_removed_mm2": round(chips.area, 5),
                                     "material_remaining_mm2": round(residual.area, 5)})
            features = [feature_checks(op, stock, cached(op, -.06)) for op in after if not op.tabs]
            return {"path": filename, "sha256": sha256(raw).hexdigest(), "passed": True,
                    "stock_mm": limits(stock), "active_operation_names": after_names,
                    "cut_layers": stock_layers, "perimeters": report, "features": features,
                    "approved_openings": design,
                    "fixture_stage": setup, "trajectory_moves": sum(len(op.moves) for op in before + after)}
    except BaseException as exc:
        return {"path": filename, "sha256": sha256(raw).hexdigest(), "passed": False,
                "failure": f"{type(exc).__name__}: {exc}"}


def projects(source, selection, fixtures, expected_openings):
    if source.is_dir():
        units = [(str(p.relative_to(source)), p.read_bytes()) for p in sorted(source.rglob("*.FCStd"))]
    elif source.suffix == ".FCStd":
        units = [(source.name, source.read_bytes())]
    else:
        with ZipFile(source) as pack:
            units = [(name, pack.read(name)) for name in sorted(pack.namelist()) if name.endswith(".FCStd")]
    lookup = {Path(item["path"]).name: item for item in fixtures}
    opening_lookup = {Path(name).name: rows for name, rows in expected_openings.items()}
    require(len(lookup) == len(fixtures), "Fixture plan has duplicate project names.")
    require(len(opening_lookup) == len(expected_openings), "Approved openings have duplicate project names.")
    if fixtures and not selection:
        require(set(lookup) == {Path(name).name for name, _ in units},
                "Staged archive does not contain exactly the fixture plan's jobs.")
    if expected_openings and not selection and source.suffix != ".FCStd":
        require(set(expected_openings).issubset({name for name, _ in units}),
                "CAM batch omits one or more projects with approved former openings.")
    for name, data in units:
        if not selection or any(term in name for term in selection):
            fixture = lookup.get(Path(name).name)
            require(fixture is not None or not fixtures, f"No staged fixture plan for {name}.")
            yield name, data, fixture, opening_lookup.get(Path(name).name, [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="ZIP archive or folder of saved FreeCAD CAM projects.")
    parser.add_argument("--fixture-plan", type=Path, help="JSON of expected fixtures and ordered stage names.")
    parser.add_argument("--opening-plan", type=Path, help="Independent approved CAD opening inventory.")
    parser.add_argument("--only", action="append", default=[], help="Select a filename substring. Repeat as needed.")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--expect-jobs", type=int, help="Require a known batch count.")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    fixtures = json.loads(args.fixture_plan.read_text()) if args.fixture_plan else []
    if isinstance(fixtures, dict):
        fixtures = fixtures["jobs"]
    expected_openings, opening_plan_sha = group_openings(args.opening_plan) if args.opening_plan else ({}, None)
    units = list(projects(args.source, args.only, fixtures, expected_openings))
    require(units, "No FreeCAD CAM projects selected.")
    if args.expect_jobs is not None:
        require(len(units) == args.expect_jobs,
                f"Expected {args.expect_jobs} CAM projects, found {len(units)}.")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(run_one, units))
    result = {"schema_version": 2, "passed": all(row["passed"] for row in results),
              "model": "layered flat-end cutter sweep and subtraction from each stock cross-section",
              "approved_opening_plan_sha256": opening_plan_sha,
              "approved_opening_count": sum(len(x[3]) for x in units),
              "verified_opening_count": sum(len(row.get("approved_openings", [])) for row in results),
              "arc_chord_sagitta_mm": ARC_SAGITTA_MM, "job_count": len(results),
              "scale": "nominal millimetres", "jobs": results}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n")
    for row in results:
        print("PASS" if row["passed"] else "FAIL", row["path"], row.get("failure", ""), flush=True)
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
