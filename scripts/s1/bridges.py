"""S1 opening and holding-tab registration against the original 06B schedule."""

import math

from r13.profile_checks import RADIUS
from r14.plan import require, stock
from s1.sockets import PARTS, register

# Native tessellation of the R4 transitions can cut 0.0112 mm beyond the
# intended edge with zero extra offset. Stay on the waste side. The independent
# R12 opening check limits deviation to 0.065 mm on all stock replay layers.
ALLOWANCE = 0.015


def positions(key):
    """Retain all twelve bridges. Move the three displaced by the new shoulders."""
    (original,) = [a for a in register()[2]["openings"] if a["part_id"] == key]
    points = [list(p) for p in original["native_tabs_xyz"]]
    transform = stock()[key]["rigid_transform"]
    # The straight landing is at assembly X411.5. The lower tag moves
    # along the curve to the centre of the landing on web 09B-03.
    for index in (5,) if key == "06B-01" else (4, 5):
        y = points[index][1] if key == "06B-02" else 466.678707
        v = (y - transform[1][3] - 411.5 * transform[1][0]) / transform[1][1]
        x = 411.5 * transform[0][0] + v * transform[0][1] + transform[0][3]
        points[index] = [x + RADIUS + ALLOWANCE, y, -12.0]
    return points


def check_tabs(key, points):
    require(
        len(points) == 6
        and all(
            math.dist(p, q) < 1e-5 for p, q in zip(points, positions(key), strict=True)
        ),
        "Misplaced S1 inner tags " + key,
    )


def verify(report):
    """Recheck the stock-space evidence without loading FreeCAD in the parent."""
    require(set(report) == set(PARTS), "Incomplete S1 centre profile evidence")
    for original in register()[2]["openings"]:
        key = original["part_id"]
        row = report[key]
        check_tabs(key, row["tabs_xyz_mm"])
        # Both zones stay within the two 138 mm spans and 71 mm local widths.
        # The native worker checks the exact shape against both cutter trajectories.
        reduction = original["area_mm2"] - row["area_mm2"]
        require(
            0 < reduction < 2 * 138 * 71
            and row["offset_extra_mm"] == ALLOWANCE
            and 0.001 < row["edge_clearance_mm"] < 0.065
            and 0 <= row["centreline_error_mm"] < 0.065,
            "Invalid S1 centre profile measurements " + key,
        )
