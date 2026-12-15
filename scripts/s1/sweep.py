"""Independent 06B check of saved slot motion, section coverage and stock continuity.

Only the CPython replay needs GEOS. All depths are relative to the upper sheet
surface. Each pass must clear its section by itself, including the four reliefs.
"""

import math
from hashlib import sha256
from zipfile import ZipFile

from engineering_integrity import ROOT, require
from r13.profile_checks import RADIUS, point_clearance
from r14.plan import stock
from r15.plate_stock import geometry
from s1 import sockets
from verify_collar_cam import parse_commands

PLANES = tuple(-1.5 * n for n in range(1, 9))
QUADRANTS = 256  # 1.5875 mm buffer chord error below 0.000008 mm
# Each R12 relief uses 64 segments per full turn. Chord error is 0.001913
# mm. Bound the whole polygon including the trimmed joins and registration.
DXF_LIMIT = 0.003
# Nominal analytic sweep area bound follows the R15 plate section test.
AREA_LIMIT = 0.0001


def references(trial):
    """Register the original closed section, including all 140 points per slot."""
    *_, archive_sha = sockets.register()
    centres = sockets.centres(archive_sha)
    records = stock()
    targets = {}
    archive = ROOT / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
    with ZipFile(archive) as z:
        for part in sockets.PARTS:
            rec = records[part]
            t = rec["rigid_transform"]
            x0, y0 = rec["envelope_mm"][:2]
            data = z.read(rec["source_dxf"])
            require(sha256(data).hexdigest() == rec["source_dxf_sha256"], "06B DXF changed")
            for item in data.decode().split("\n0\nLWPOLYLINE\n")[1:]:
                fields = item.splitlines()
                if fields[3] != "REF_SECTION_MID" or int(fields[7]) != 140:
                    continue
                loop = [
                    (x0 + float(fields[i + 1]), y0 + float(fields[i + 3]))
                    for i in range(10, 10 + 4 * 140, 4)
                ]
                mid = [(min(axis) + max(axis)) / 2 for axis in zip(*loop)]
                (key,) = [
                    k
                    for k, p in centres.items()
                    if k.startswith(part) and math.dist(mid, p) < 0.001
                ]
                for station, delta in [("outer", 0), ("inner", -40)] if trial else [("outer", 0)]:
                    dx, dy = (delta * row[0] for row in t[:2])
                    xy = centres[key][0] + dx, centres[key][1] + dy
                    points = [(x + dx, y + dy) for x, y in loop + [loop[0]]]
                    targets[key + " " + station] = (xy, t, points)
    require(len(targets) == (8 if trial else 4), "Missing 06B drawing loop")
    return targets


def tracks(raw):
    """Keep passes separate, so a missed shallow layer cannot hide behind a deeper cut."""
    commands = list(parse_commands(raw.splitlines()))
    levels = {z: [] for z in PLANES}
    i = 0
    previous = 0
    while i < len(commands):
        require(commands[i] == ("G0", {"Z": 10}), "06B slot clearance")
        while i < len(commands) and commands[i] == ("G0", {"Z": 10}):
            i += 1
        if i == len(commands):
            break
        move, approach = commands[i]
        require(
            move == "G0" and set(approach) == {"X", "Y"} and i + 1 < len(commands),
            "06B slot approach",
        )
        plunge, params = commands[i + 1]
        require(plunge == "G1" and set(params) == {"Z"} and params["Z"] in PLANES, "06B slot depth")
        z = params["Z"]
        require(0 <= previous - z <= 1.5, "06B slot pass order")
        previous = z
        chain = [(approach["X"], approach["Y"])]
        i += 2
        while i < len(commands) and commands[i][0] == "G1":
            row = commands[i][1]
            require(set(row) == set("XYZ") and row["Z"] == z, "06B slot stroke")
            chain.append((row["X"], row["Y"]))
            i += 1
        require(i < len(commands), "06B slot retract")
        levels[z].append(chain)
    require(all(levels.values()), "06B missing slot layer")
    for passes in levels.values():
        require(
            len(passes) == 5 and len(passes[0]) > 1 and all(len(c) == 1 for c in passes[1:]),
            "06B missing raster or corner plunge",
        )
    return levels


def shift(xy, t, u, v):
    return tuple(p + row[0] * u + row[1] * v for p, row in zip(xy, t[:2], strict=True))


def probes(chains, xy, t):
    """Measure centre and wall contact plus the cutter-centre extremes in each quadrant."""
    segments = []
    for chain in chains:
        pts = [(*pt, 0) for pt in chain]
        segments.extend(zip([pts[0], *pts[:-1]], pts, strict=True))
    require(point_clearance(segments, *xy, 0) < 0, "06B uncleared centre")
    edges = [
        abs(point_clearance(segments, *shift(xy, t, dx, dy), 0))
        for dx, dy in ((6.1, 0), (-6.1, 0), (0, 6.1), (0, -6.1))
    ]
    require(max(edges) <= 0.000002, "06B displaced slot wall")
    # R12 relief reaches the 12.3 mm square diagonal at the tool circumference.
    offset = 6.15 - RADIUS / math.sqrt(2)
    reliefs = [shift(xy, t, u, v) for u in (-offset, offset) for v in (-offset, offset)]
    require(
        all(abs(point_clearance(segments, *p, 0) + RADIUS) < 0.000002 for p in reliefs),
        "06B displaced corner relief",
    )
    return max(edges), reliefs


def section(g, key, target, chains):
    xy, t, loop = target
    wall, reliefs = probes(chains, xy, t)
    box = g.polygon([shift(xy, t, u, v) for u, v in g.rectangle(-6.1, -6.1, 12.2, 12.2)])
    intended = g.Geometry.union([box] + [g.point(c).buffer(RADIUS, QUADRANTS) for c in reliefs])
    cuts = [g.line(chain) if len(chain) > 1 else g.point(chain[0]) for chain in chains]
    swept = g.Geometry.union([cut.buffer(RADIUS, QUADRANTS) for cut in cuts])
    require(swept.valid and len(list(swept.parts())) == 1, "Disconnected 06B pocket " + key)
    missed = intended.difference(swept).area
    excess = swept.difference(intended).area
    require(max(missed, excess) < AREA_LIMIT, "06B relief or raster mismatch " + key)
    drawing = g.polygon(loop)
    require(
        drawing.valid
        and drawing.buffer(DXF_LIMIT, 32).contains(swept)
        and swept.contains(drawing.buffer(-DXF_LIMIT, 32)),
        "06B drawing envelope " + key,
    )
    return {
        "cut_mm2": swept.area,
        "wall_error_mm": wall,
        "nominal_missing_mm2": missed,
        "nominal_excess_mm2": excess,
        "dxf_missing_mm2": drawing.difference(swept).area,
        "dxf_excess_mm2": swept.difference(drawing).area,
    }


def continuity(g, xy, chains):
    """Verify each through stroke leaves one connected local frame around the opening."""
    frame = g.polygon(g.rectangle(xy[0] - 9, xy[1] - 9, 18, 18))
    strokes = 0
    for chain in chains:
        for start, end in zip([chain[0], *chain[:-1]], chain, strict=True):
            track = g.point(end) if start == end else g.line([start, end])
            frame = frame.difference(track.buffer(RADIUS, QUADRANTS))
            require(frame.valid and len(list(frame.parts())) == 1, "Loose 06B slot scrap")
            strokes += 1
    return strokes


def verify(paths, trial=True):
    """Replay raw operations from one saved or recomputed 06B job."""
    targets = references(trial)
    require(paths.keys() == targets.keys(), "06B slot inventory")
    g = geometry()
    rows = {}
    rejected = []
    for key, target in targets.items():
        levels = tracks(paths[key])
        measured = []
        for z, chains in levels.items():
            measured.append(dict(depth_mm=z, **section(g, key, target, chains)))
        xy = target[0]
        if not rejected:
            # These controls still reach all four wall midpoints, all relief
            # centres and the centre. Only a full sweep detects the defects.
            ring = [
                shift(xy, target[1], a, b) for a, b in g.rectangle(-4.5125, -4.5125, 9.025, 9.025)
            ]
            bad_paths = {
                "island": [ring + [xy], *levels[-12][1:]],
                "gouge": [*levels[-12], [shift(xy, target[1], 3, 5)]],
            }
            for fault, damaged in bad_paths.items():
                try:
                    section(g, key, target, damaged)
                except ValueError as exc:
                    if str(exc) != "06B relief or raster mismatch " + key:
                        raise
                    rejected.append(fault)
                else:
                    raise ValueError("06B accepted " + fault)
        rows[key] = {
            "centre_mm": list(xy),
            "levels": measured,
            "through_strokes": continuity(g, xy, levels[-12]),
        }
    return {
        "status": "PASS",
        "slot_count": len(rows),
        "planes_mm": list(PLANES),
        "rejected": rejected,
        "dxf_envelope_mm": DXF_LIMIT,
        "nominal_area_limit_mm2": AREA_LIMIT,
        "slots": rows,
    }
