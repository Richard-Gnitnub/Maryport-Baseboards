"""Verify the selected diamond landings and wiring on the reopened frame."""

import hashlib
import math
from collections import defaultdict

from r14.plan import require, stock
from r15.acceptance import STATIONS, clearance

TOL = 1e-6
GAP_20 = 31.490995586512803
PAIR_20 = "01D-02/05D-10"
PROTECTED = {p for row in STATIONS.values() for p in row[2:]}
# Sorted pairs from the 301c0f1 Sites.csv register, excluding only station 16.
PAIR_DIGEST = "95a711d3b4159604486492480de1a58438844840aaceadfc0a305dcbcea74c45"


def check_clearance(host, pair, point, previous, final):
    """The only reduced original web minimum is at the south pilot of station 20."""
    require(
        len(point) == 3
        and all(math.isfinite(v) for v in (*point, previous, final))
        and min(previous, final) > 0,
        "Invalid clearance",
    )
    if host not in PROTECTED or final >= previous - TOL:
        return False
    require(
        host == "01D-02"
        and pair == PAIR_20
        and math.dist(point, (2500, 170, 1400)) < TOL
        and abs(previous - 35) < TOL
        and abs(final - GAP_20) < TOL,
        "Unapproved reduction on " + host,
    )
    return True


def check_pairs(refs):
    signature = hashlib.sha256(",".join(sorted(refs)).encode()).hexdigest()
    require(
        len(refs) == 29 and signature == PAIR_DIGEST,
        "Expected 29 pairs excluding station 16",
    )


def _gap(shape, wall):
    import Part

    # Exclude the two broad faces sharing an edge with the cylindrical bore.
    adjacent = wall.Edges
    faces = [
        f
        for f in shape.Faces
        if not f.isSame(wall)
        and not any(a.isSame(b) for a in f.Edges for b in adjacent)
    ]
    require(len(faces) == len(shape.Faces) - 3, "Unexpected bore boundary")
    return wall.distToShape(Part.makeCompound(faces))[0]


def _bores(host, before, after, pairs):
    from r14.geometry import openings

    old, new = list(openings(before)), list(openings(after))
    require(len(old) == len(new) > 0, "Missing wiring bore " + host)
    rows = []
    for point, axis, radius, length, wall in old:
        match = [
            f
            for q, n, r, h, f in new
            if (point - q).Length < TOL
            and axis.cross(n).Length < TOL
            and abs(r - radius) < TOL
            and abs(h - length) < TOL
        ]
        require(
            len(match) == 1
            and abs(radius - 15) < TOL
            and abs(length - 12) < TOL
            and abs(point.z - 1400) < TOL,
            "Shifted or resized bore " + host,
        )
        initial, measured = _gap(before, wall), _gap(after, match[0])
        # Analytic minimum to reliefs, seat floor and pilot from the R15 section.
        gaps = {key: clearance(abs(point[i] - centre[i])) for key, centre, i in pairs}
        nearest = min(gaps, key=gaps.get)
        require(
            gaps[nearest] >= 14.36
            and abs(min(initial, gaps[nearest]) - measured) < TOL,
            "Unexpected wiring wall clearance " + host,
        )
        rows.append(
            {
                "xyz": list(point),
                "original_mm": initial,
                "final_mm": measured,
                "nearest_pair": nearest,
            }
        )
    low = min(rows, key=lambda row: row["final_mm"])
    previous = min(row["original_mm"] for row in rows)
    exception = check_clearance(
        host, low["nearest_pair"], low["xyz"], previous, low["final_mm"]
    )
    return rows, exception


def _check_excluded(host, before, after):
    """Any residual pilot, seat or lap change at station 16 must fail."""
    import FreeCAD as App
    import Part

    width, height = (14, 144) if host == "02A-03" else (144, 14)
    origin = App.Vector(667.5 - width / 2, 445 - height / 2, 1349.5)
    window = Part.makeBox(width, height, 21, origin)
    old, new = before.common(window), after.common(window)
    require(
        old.Volume > 10000
        and abs(old.cut(new, TOL).Volume) + abs(new.cut(old, TOL).Volume) < 1e-5,
        "Unexpected work at station 16 on " + host,
    )


def check(doc, base, refs):
    import FreeCAD as App
    import Part

    check_pairs(refs)
    installed = {
        obj.Name
        for obj in doc.Objects
        if getattr(obj, "Role", None) == "Internal gusset"
    }
    require(
        len(installed) == 29
        and installed == {row["name"] for row in refs.values()}
        and "Trial_C2B_02A_03_08D_02" not in installed,
        "Plate inventory",
    )
    register = stock()
    hosts = defaultdict(list)
    for pair, row in refs.items():
        for i, key in enumerate(pair.split("/")):
            hosts[key].append((pair, row["assembly"], 1 - i))
    require(
        len(hosts) == 39 and len([v for v in hosts.values() if len(v) > 1]) == 11,
        "Diamond hosts",
    )
    lands = 0
    wires = {}
    exceptions = []
    cleared = []
    for key, pairs in sorted(hosts.items()):
        name = register[key]["cad_object"]
        old, new = base.getObject(name), doc.getObject(name)
        require(
            old and new and old.Role == new.Role == "Half-lapped grid",
            "Host web " + key,
        )
        if key in ("02A-03", "08D-02"):
            _check_excluded(key, old.Shape, new.Shape)
            cleared.append(key)
        for pair, centre, i in pairs:
            for sign in (-1, 1):
                xyz = list(centre)
                xyz[i] += 66 * sign
                origin = App.Vector(*xyz) - App.Vector(6, 6, 0)
                land = Part.makeBox(12, 12, 8, origin)
                require(
                    abs(land.cut(new.Shape).Volume) < 1e-4,
                    "Missing registration land " + pair,
                )
                lands += 1
        wires[key], exception = _bores(key, old.Shape, new.Shape, pairs)
        if exception:
            exceptions.append(key)
    count = sum(map(len, wires.values()))
    require(
        lands == 116 and count == 83 and exceptions == ["01D-02"],
        "Missing landing, bore or station 20",
    )
    return {
        "lands": lands,
        "bores": count,
        "webs": len(hosts),
        "excluded_16": cleared,
        "clearance_20_mm": min(b["final_mm"] for b in wires["01D-02"]),
        "wiring": wires,
    }
