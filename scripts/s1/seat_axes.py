"""S1 upper and lower former head seats. Dimensions in mm, outside face up."""

import math
from functools import lru_cache

from r14.plan import require, stock
from s1 import sheet, sockets

PARTS = {"A": "06B-02", "B": "06B-01"}


@lru_cache(maxsize=4)
def _axes(mark, flush):
    """Link the original fixing schedule and the new web pairs to the 06B nest."""
    require(mark in PARTS, "Unexpected S1 former")
    part = PARTS[mark]
    matrix = stock()[part]["rigid_transform"]
    z, sign, face = (1450, -1, 0) if mark == "A" else (1350, 1, -12)
    schedule = sockets.register()[3]["fixing_cuts"]
    bores = sheet.holes(True)
    rows = []

    def add(joint, centre):
        x, y, h = centre
        placed = tuple(a * x + b * y + c * h + d for a, b, c, d in matrix[:3])
        require(h == z and abs(placed[2] - face) < 1e-6, "Incorrect countersink face")
        # Legacy bores are registered to five decimals on the sheet.
        matches = [p for p in bores if math.dist(p, placed[:2]) < 1e-5]
        require(len(matches) == 1, "Unmatched 06B clearance")
        bores.remove(matches[0])
        local = (y - 1335, 500 - x if mark == "A" else x)
        rows.append((joint, local, tuple(centre), placed))
        return placed

    for cut in schedule:
        if cut["part_id"] != part or cut["purpose"] != "head_seat":
            continue
        entry = add(cut["joint_id"], cut["source_entry_xyz_mm"])
        require(
            cut["diameter_mm"] == 6.2
            and cut["depth_mm"] == 1.35
            and cut["source_inward_axis"] == cut["blank_inward_axis"] == [0, 0, sign]
            and math.dist(entry, cut["blank_entry_xyz_mm"]) < 1e-6,
            "Incorrect legacy countersink",
        )
    require(len(rows) == 12, "Original 06B seats")
    # Preserve the slight X difference between C and D. Their additional axes
    # are midway between the original finger and the one 40 mm further in.
    for web, (x, y) in zip(
        "CD", ((471.59659550805765, 1558 + 1 / 3), (471.5965283922572, 1781 + 2 / 3))
    ):
        add(mark + "-" + web, (x - 20, y, z))
    require(len({row[0] for row in rows}) == 14, "Duplicate seat identifiers")
    if flush:
        # E was the only curved wall. Keep the cheek joints, rear fixings
        # and both double-finger stations in the flush-fascia trial.
        end = "Upper" if mark == "A" else "Lower"
        obsolete = {f"S1Perimeter01-G0{i}-{end}" for i in (1, 2)}
        rows = [row for row in rows if row[0] not in obsolete]
        require(len(rows) == 12, "Missing S1 curved wall register")
    # FreeCAD 1.0 Drilling chooses the nearest point with a positive X penalty.
    ordered = []
    x = y = 0
    while rows:

        def weight(row, x=x, y=y):
            u, v = row[1]
            return (u - x) ** 2 + (v - y) ** 2 + abs(u)

        row = min(rows, key=weight)
        rows.remove(row)
        ordered.append(row)
        x, y = row[1]
    return tuple(ordered)


def register(mark, flush=False):
    return [
        {
            "joint": joint,
            "local_xy": list(xy),
            "assembly_xyz": list(point),
            "sheet_xyz": list(placed),
        }
        for joint, xy, point, placed in _axes(mark, flush)
    ]


def points(mark, flush=False):
    return [row[1] for row in _axes(mark, flush)]


def removed(flush=False):
    """Conical frusta, each excluding the existing Ø3.5 clearance."""
    return (12 if flush else 14) * math.pi * 1.35 / 3 * (3.1**2 + 3.1 * 1.75 - 2 * 1.75**2)


def validate(mark, commands, flush=False):
    """Check every clearance, absolute cycle, motion pair, cancellation and retract."""
    clear = ("G0", {"Z": 12, "F": 0})
    require(
        len(commands) == (30 if flush else 34)
        and commands[:3] == [clear, ("G90", {}), ("G98", {})]
        and commands[-3:] == [("G80", {}), clear, ("G0", {"Z": 12})],
        "Incomplete countersink cycles or wrong clearance",
    )
    cuts = []
    for i, (x, y) in enumerate(points(mark, flush)):
        rapid, (code, words) = commands[3 + 2 * i : 5 + 2 * i]
        require(
            code == "G81"
            and set(words) == {"X", "Y", "Z", "F", "R"}
            and words["F"] == 0
            and words["R"] == 12
            and words["Z"] == -2.1,
            "Incorrect T4 countersink cycle",
        )
        require(
            math.dist((words["X"], words["Y"]), (x, y)) <= 1e-6
            and rapid == ("G0", {"X": words["X"], "Y": words["Y"], "F": 0}),
            "Incorrect countersink registration",
        )
        cuts.append(words)
    return cuts


def displacement_bound(mark, commands, flush=False):
    """Conservative symmetric volume from serialising the G81 cycle positions.

    Two discs of radius r translated by d have symmetric area at most 4rd
    (integrate strips parallel to d). Clipping both to stock cannot increase
    that area. Neither cutter reaches material below r = 1.75 - d because of
    the through bore. Integrate up to r = 3.1 at unit slope for the 90° tool.
    """
    total = 0
    for point, cut in zip(points(mark, flush), validate(mark, commands, flush), strict=True):
        d = math.dist(point, (cut["X"], cut["Y"]))
        total += 2 * d * (3.1**2 - (1.75 - d) ** 2)
    require(total < 1e-4, "Excess countersink sweep displacement")
    return total
