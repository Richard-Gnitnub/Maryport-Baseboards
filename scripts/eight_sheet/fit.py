"""Recompute the eight-sheet placement and trial fixture clearances in FreeCAD."""

import hashlib
import json
import math
import subprocess
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from eight_sheet import geometry as geo
from eight_sheet.geometry import TOL, require

# Full-depth trials extend beyond both faces, including the non-nominal profiles.
Z0, DEPTH = -13, 14
RADIUS = 4.5
DEPTH_FLAGS = ["01D-03", "05B-02", "06D-02", "07A-09", "07D-14", "08C-09", "08C-13"]


def windows(shape):
    """Find the principal through opening independently on the top and bottom."""
    import Part

    result = []
    for z in (0, -12):
        face = max(
            (
                f
                for f in shape.Faces
                if f.BoundBox.ZLength < 0.001 and abs(f.CenterOfGravity.z - z) < 0.001
            ),
            key=lambda f: f.Area,
        )
        opening = max(
            (Part.Face(w) for w in face.Wires if not w.isSame(face.OuterWire)),
            key=lambda f: f.Area,
        )
        require(opening.Area > 30000 and opening.isValid(), "Missing former opening")
        result.append((opening, z))
    return result


def probe(host, bounds):
    """Measure the rectangular envelope, then test an 11.99 mm radial expansion."""
    import FreeCAD as App
    import Part

    x, y, u, v = bounds[:4]
    w, l = u - x, v - y
    box = Part.makeBox(w, l, DEPTH, App.Vector(x, y, Z0))
    gap = host.distToShape(box)[0]
    g = 11.99
    wide = Part.makeBox(w + 2 * g, l + 2 * g, DEPTH, App.Vector(x - g, y - g, Z0))
    edges = [e for e in wide.Edges if e.BoundBox.ZLength > DEPTH - 0.01]
    require(len(edges) == 4, "Missing probe edge")
    gauge = wide.makeFillet(g, edges)
    volume = DEPTH * (w * l + 2 * g * (w + l) + math.pi * g * g)
    require(gauge.isValid() and abs(gauge.Volume - volume) < TOL, "Invalid probe")
    common = host.common(gauge)
    return gap, 0.0 if common.isNull() else abs(common.Volume)


def seats(bounds, size):
    """Yield the six trial seats and a box-based lower bound on radial clearance."""
    w, h = size
    x, y, r, t = bounds[:4]
    for a in (10, w - 10):
        for b in (10, h / 2, h - 10):
            yield a, b, math.hypot(max(0, x - a, a - r), max(0, y - b, b - t)) - RADIUS


def measure_seats(shape, bounds, size):
    import FreeCAD as App
    import Part

    result = []
    for x, y, lower in seats(bounds, size):
        row = [x, y, lower]
        if lower < 6 + TOL:
            axis = Part.makeLine(App.Vector(x, y, Z0), App.Vector(x, y, Z0 + DEPTH))
            disk = Part.makeCylinder(RADIUS, DEPTH, App.Vector(x, y, Z0))
            row.extend([shape.distToShape(axis)[0], shape.distToShape(disk)[0]])
        result.append(row)
    return result


def pairs(plan, measured):
    """Use exact solid distances where exterior envelopes overlap."""
    groups = defaultdict(list)
    for k in sorted(plan):
        groups[plan[k]["blank"]].append(k)
    for ids in groups.values():
        for i, j in combinations(ids, 2):
            a, b = plan[i]["host"], plan[j]["host"]
            if i == b or j == a:
                continue
            p, q = measured[i]["bounds"], measured[j]["bounds"]
            lower = math.hypot(
                max(0, p[0] - q[2], q[0] - p[2]), max(0, p[1] - q[3], q[1] - p[3])
            )
            yield i, j, lower, 12 if a or b else 6


def commit():
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=geo.ROOT, text=True
    ).strip()


def measure():
    import FreeCAD as App
    import Part

    pins = geo.inputs()
    head = commit()
    _, plan, _, hosts, risers = geo.sources()
    stock = json.loads(geo.STOCK.read_bytes())["proposed"]
    solids = geo.placed()
    faces = {k: windows(solids[k]) for k in hosts}
    measured = {}
    for k, t in plan.items():
        sh = solids[k]
        b = geo.dims(sh)
        x, y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        host_ids = [
            h
            for h, f in faces.items()
            if h != k
            and plan[h]["blank"] == t["blank"]
            and all(w.isInside(App.Vector(x, y, z), 1e-5, True) for w, z in f)
        ]
        host = t["host"]
        require(host_ids == ([host] if host else []), f"Wrong opening {k}")
        record = {
            "blank": t["blank"],
            "host": host,
            "bounds": b,
            "volume": sh.Volume,
            "seats": measure_seats(sh, b, stock[t["blank"]][2:]),
        }
        if host:
            record["wall_gap"], record["overlap_mm3"] = probe(solids[host], b)
        measured[k] = record
    close = {
        f"{i}/{j}": solids[i].distToShape(solids[j])[0]
        for i, j, d, limit in pairs(plan, measured)
        if d < limit - TOL
    }
    return {
        "commit": head,
        "inputs": pins,
        "stock_sha256": pins["stock.json"],
        "placements_sha256": pins["placements.json"],
        "measurements": measured,
        "close_pairs": close,
        "risers": sorted(risers),
        "depth_flags": depth_flags(measured),
        "FreeCAD": App.Version()[:3],
        "OCCT": Part.OCC_VERSION,
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "toolpaths": "NOT RUN",
        "workholding": "NOT RUN",
        "physical": "NOT RUN",
    }


def depth_flags(measured):
    return sorted(
        k
        for k, r in measured.items()
        if abs(r["bounds"][4] + 12) > TOL or abs(r["bounds"][5]) > TOL
    )


def check_seats(row, size):
    """Insist on the full cylinder and axis wherever a bounding box is inconclusive."""
    result = []
    require(len(row["seats"]) == 6, "Fixture inventory")
    for seat, (x, y, lower) in zip(row["seats"], seats(row["bounds"], size)):
        require(seat[:2] == [x, y] and abs(seat[2] - lower) < TOL, "Fixture position")
        if lower < 6 + TOL:
            require(len(seat) == 5, "Missing native fixture check")
            axis, gap = seat[3:]
            require(
                gap >= 6 - TOL
                and axis >= 10.5 - TOL
                and abs(axis - RADIUS - gap) < TOL
                and gap >= lower - TOL,
                "Fixture clearance",
            )
            result.append(round(gap, 3))
        else:
            require(len(seat) == 3, "Unexpected fixture distance")
    return result


def check_opening(row):
    if row["host"]:
        require(row.get("wall_gap", -1) >= 12 - TOL, "Opening gap")
        require(0 <= row.get("overlap_mm3", -1) <= 1e-5, "Opening interference")
    else:
        require(
            "wall_gap" not in row and "overlap_mm3" not in row, "Unexpected opening"
        )


def check_pairs(plan, measured, close):
    # Only the two adjacent former pairs require a contour-based exception.
    expected = {
        "03A-01/03A-02": 13.118036856505354,
        "04A-01/04A-02": 16.445685659168607,
    }
    require(set(close) == set(expected), "Missing or unexpected contour checks")
    total = nested = 0
    for i, j, d, limit in pairs(plan, measured):
        total += 1
        nested += limit == 12
        if d < limit - TOL:
            key = f"{i}/{j}"
            require(
                key in expected and abs(close[key] - expected[key]) < TOL,
                f"Contour gap {key}",
            )
            d = close[key]
        require(d >= limit - TOL, f"Close pair {i} {j}")
    require((total, nested) == (361, 155), "Pair inventory")


def check(report):
    """Validate measured evidence independently of a worker's pass indicator."""
    pins = geo.inputs()
    _, plan, _, hosts, risers = geo.sources()
    stock = json.loads(geo.STOCK.read_bytes())["proposed"]
    expected = json.loads(geo.BOUNDS.read_bytes())
    measured = report["measurements"]
    require(
        report["commit"] == commit()
        and report["inputs"] == pins
        and report["stock_sha256"] == pins["stock.json"]
        and report["placements_sha256"] == pins["placements.json"],
        "Stale fit evidence",
    )
    require(
        report["status"] == "PASS"
        and report["manufacturing"] == "BLOCKED"
        and all(
            report[k] == "NOT RUN" for k in ("toolpaths", "workholding", "physical")
        ),
        "Fit scope",
    )
    require(
        report["FreeCAD"] == ["1", "1", "4"] and report["OCCT"] == "7.8.1",
        "Fit runtime",
    )
    require(
        set(measured) == set(plan) and report["risers"] == sorted(risers),
        "Measured inventory",
    )
    require(
        report["depth_flags"] == depth_flags(measured) == DEPTH_FLAGS,
        "Nominal depth discrepancies",
    )
    facts = {}
    for key, row in measured.items():
        require(
            row["blank"] == plan[key]["blank"] and row["host"] == plan[key]["host"],
            f"Placement {key}",
        )
        size = stock[row["blank"]][2:]
        geo.check_bounds(key, row["bounds"], expected[key])
        x, y, u, v = row["bounds"][:4]
        require(min(x, y, size[0] - u, size[1] - v) >= 20 - TOL, f"Stock margin {key}")
        check_opening(row)
        facts[key] = [
            round(row["volume"], 3),
            round(row.get("wall_gap", 0), 3),
            check_seats(row, size),
        ]
    require(
        {r["host"] for r in measured.values() if r["host"]} == hosts
        and sum(bool(r["host"]) for r in measured.values()) == 60,
        "Nested inventory",
    )
    check_pairs(plan, measured, report["close_pairs"])
    # From the independent review native.json (06a043f4). Keys cover all volumes,
    # wall distances and exact seat gaps at 0.001 mm³ / 0.001 mm respectively.
    fingerprint = json.dumps(
        facts, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    require(
        hashlib.sha256(fingerprint.encode()).hexdigest()
        == "44c737c9539eaae59071d91d22d1960a1da6718a9797b8540eb49e90a2597962",
        "Reviewed volumes or clearances drifted",
    )


def main(output):
    require(not output.exists() and not output.is_symlink(), "Fresh output required")
    report = measure()
    check(report)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, allow_nan=False, indent=2, sort_keys=True)
    check(json.loads(output.read_bytes()))
    print(
        "PASS 155 solids, 24 occupied openings, 60 nested parts, 361 pairs, 930 trial seats"
    )
    print("BLOCKED manufacturing. Seven source profiles span 12.04 mm.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
