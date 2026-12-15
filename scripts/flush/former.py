"""Flush S1 A/B tooling schedule and independent path acceptance. Units in mm."""

import math
from functools import lru_cache

from r13.profile_checks import RADIUS, point_clearance, read_segments
from r14.plan import require
from s1 import seat_axes, sheet
from verify_profile_controls import reference_archive, tab_schedules

NAME = "Maryport_06B_S1_Flush.FCStd"
# FreeCAD 1.0 refits the tagged arc into an invalid G3. Split arcs instead.
# Allow for 0.01 mm linearisation and offset joins on the waste side. This
# is nominal roughing stock for cleanup, not a change to either CAD face.
ALLOWANCE = 0.017
# Retain all fourteen outer tabs. Project the two curved tab centres per
# former onto the offset profile, keeping their R12 sheet Y coordinates.
TAB_X = {
    "Tabs06B_01": (37.580168, 16.328027),
    "Tabs06B_02": (18.332889, 37.645177),
}
# Four XY bore stations for the retired wall from FixingScheduleCoverage.
RETIRED = (
    (26.67618, 620.17398),
    (26.67565, 89.85032),
    (26.67618, 1296.19598),
    (26.67565, 765.87232),
)
CONTROLS = ["prior outline", "shifted outline", "invalid tab arc", "E clearance"]


def register(mark):
    return seat_axes.register(mark, flush=True)


def holes():
    """Reconcile the original sheet order with twelve outward seats per part."""
    prior = sheet.holes(True)
    centres = [p for p in prior if tuple(p) not in RETIRED]
    require(len(prior) == 28 and len(centres) == 24, "S1 through-bore inventory")
    remaining = centres.copy()
    for mark in "AB":
        for row in register(mark):
            (match,) = [p for p in remaining if math.dist(p, row["sheet_xyz"][:2]) < 1e-5]
            remaining.remove(match)
    require(not remaining, "Unpaired S1 clearance")
    return centres


@lru_cache(maxsize=1)
def tabs():
    with reference_archive() as archive:
        schedule = tab_schedules(archive)[sheet.SHEET]
    expected = {}
    for name, moved in TAB_X.items():
        points = list(schedule[name])
        require(len(points) == 7, "S1 outer tab schedule")
        for index, x in enumerate(moved, 2):
            points[index] = (x, *points[index][1:])
        expected[name] = points
    return expected


def clearance(raw):
    """Test every actual bore path. Old E paths must not remain at any depth."""
    segments = read_segments(raw)
    require(
        segments and all(point_clearance(segments, x, y, -11.95) < 0 for x, y in holes()),
        "Missing through-bore",
    )
    require(
        all(point_clearance(segments, x, y, 0) > 1.75 for x, y in RETIRED), "Unwanted E clearance"
    )


def verify_outer(row, name):
    require(
        row["tabs"] == [list(p) for p in tabs()[name]]
        and row["allowance_mm"] == ALLOWANCE
        and row["depths_mm"] == [-1.5 * i for i in range(1, 9)]
        and 0.001 < row["minimum_clearance_mm"] < 0.065
        and 0 <= row["maximum_path_error_mm"] < 0.065
        and row["stock_edge_mm"] > 14
        and row["adjacent_clearance_mm"] > 0.001,
        "Flush former profile or tab error " + name,
    )


def outer(raw, name, outline, adjacent):
    """Compare each pass to the registered solid, including ramps on both tab passes."""
    import shapely as sh

    segments = read_segments(raw)
    require(
        segments and abs(min(min(a[2], b[2]) for a, b in segments) + 12) < 2e-6,
        "Incomplete flush contour",
    )
    paths = {}
    level = None
    for a, b in segments:
        if a[:2] == b[:2]:
            if b[2] < 0:
                level = round(b[2] / 1.5)
                require(
                    abs(b[2] - level * 1.5) < 2e-6 and level not in paths, "Wrong flush plunge"
                )
                paths[level] = []
        else:
            paths[level].append((a[:2], b[:2]))
    require(list(paths) == list(range(-1, -9, -1)), "Missing flush layer")
    line = outline.buffer(RADIUS, quad_segs=64).exterior
    cuts = [sh.MultiLineString(p) for p in paths.values()]
    gap = min(p.distance(outline) for p in cuts) - RADIUS
    error = max(p.hausdorff_distance(line) for p in cuts)
    require(gap > 0.001 and error < 0.065, "Flush path departs from CAD")
    for x, y, _ in tabs()[name]:
        require(
            line.distance(sh.Point(x, y)) < 0.065
            and point_clearance(segments, x, y, -9.94) < 0
            and point_clearance(segments, x, y, -10.06) > 1.50,
            "Missing or displaced flush tab",
        )
    row = {
        "tabs": [list(p) for p in tabs()[name]],
        "depths_mm": [1.5 * z for z in paths],
        "allowance_mm": ALLOWANCE,
        "minimum_clearance_mm": gap,
        "maximum_path_error_mm": error,
        "stock_edge_mm": min(p.distance(sh.box(0, 0, 551, 1390).exterior) for p in cuts) - RADIUS,
        "adjacent_clearance_mm": min(p.distance(adjacent) for p in cuts) - RADIUS,
    }
    verify_outer(row, name)
    return row
