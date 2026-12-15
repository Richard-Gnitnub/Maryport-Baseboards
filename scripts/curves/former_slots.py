"""Independent corner finger stations and T1 clearing checks. Assembly and sheet mm."""

import math
from functools import lru_cache
from hashlib import sha256
from zipfile import ZipFile

from r13.profile_checks import RADIUS, point_clearance, read_segments
from r14.plan import ROOT, digest, require, stock
from r15.plate_stock import geometry
from s1 import sockets, sweep

# Centres of the 62 relieved openings in the locked R12 approved former BReps,
# transformed back to layout XY. Values after XY are the two nominal tongue
# widths. Check the three original DXF layers independently before using them.
PRIOR = {
    "01A-01": [
        (2234.97653164, 250.0, 10, 12),
        (2238.96878028, 500.0, 10, 12),
        (2249.99999999, 607.77085102, 12, 12),
        (2250.0, 380.93506899, 12, 10),
        (2312.13012924, 750.0, 12, 12),
    ],
    "01B-01": [
        (222.5, 2869.34402109, 12, 10),
        (445.0, 2869.34402109, 12, 10),
        (650.06592076, 2895.0, 12, 12),
        (667.5, 2911.05965844, 12, 12),
    ],
    "02A-01": [
        (2222.97500164, 250.0, 10, 12),
        (2226.96725049, 500.0, 10, 12),
        (2250.0, 607.770851, 12, 12),
        (2312.13012924, 750.0, 12, 12),
    ],
    "02B-01": [
        (222.5, 2857.34402109, 12, 10),
        (445.0, 2857.34402109, 12, 10),
        (650.06592076, 2895.0, 12, 12),
        (667.5, 2911.05965844, 12, 12),
    ],
    "03A-01": [
        (222.5, 2797.19302109, 12, 10),
        (445.0, 2096.25, 12, 12),
        (445.0, 2797.19302109, 12, 10),
        (499.32372108, 2227.5, 12, 12),
        (528.0261782, 2672.5, 12, 12),
        (533.90005153, 2450.0, 12, 12),
    ],
    "03A-02": [
        (2000.0, 437.86871108, 12, 12),
        (2142.24573848, 500.00000001, 12, 12),
        (2162.62470836, 250.0, 10, 12),
    ],
    "04A-01": [
        (222.5, 2809.19302109, 12, 10),
        (445.0, 2096.25, 12, 12),
        (445.0, 2809.19302109, 12, 10),
        (499.32372108, 2227.5, 12, 12),
        (528.0261782, 2672.5, 12, 12),
        (533.90005153, 2450.0, 12, 12),
    ],
    "04A-02": [
        (2000.0, 437.86871108, 12, 12),
        (2142.24573847, 500.0, 12, 12),
        (2174.62623842, 250.0, 10, 12),
        (2181.44579077, 500.0, 10, 12),
    ],
    "05A-01": [
        (222.5, 670.69881101, 12, 10),
        (240.61764819, 667.5, 10, 12),
        (397.08529025, 667.5, 10, 12),
        (445.0, 670.69881101, 12, 10),
        (445.0, 1243.75, 12, 12),
        (499.31310822, 1112.5, 12, 12),
        (527.23887822, 890.0, 12, 12),
        (612.500039, 667.5, 12, 12),
    ],
    "06A-01": [
        (222.5, 654.13665844, 12, 10),
        (445.0, 655.63665844, 12, 10),
        (445.0, 1243.75, 12, 12),
        (499.31310822, 1112.5, 12, 12),
        (527.23887822, 890.0, 12, 12),
        (612.500039, 667.5, 12, 12),
    ],
    "08A-01": [
        (222.5, 598.54781101, 12, 10),
        (445.0, 598.54781101, 12, 10),
        (667.5, 597.944399, 12, 12),
        (890.0, 429.29036838, 12, 12),
        (906.49589842, 445.0, 10, 12),
        (1112.5, 428.00505076, 12, 12),
    ],
    "09A-01": [
        (222.5, 610.54781101, 12, 10),
        (445.0, 610.54781101, 12, 10),
        (667.5, 597.944399, 12, 12),
        (890.0, 429.29036838, 12, 12),
        (906.49589842, 445.0, 10, 12),
        (1112.5, 428.00505076, 12, 12),
    ],
}
PARTS = {
    "C1A": ("03A-01", "04A-01"),
    "C1B": ("01B-01", "02B-01"),
    "C2A": ("05A-01", "06A-01"),
    "C2B": ("08A-01", "09A-01"),
    "C3A": ("03A-02", "04A-02"),
    "C3B": ("01A-01", "02A-01"),
}
SHEETS = sorted({k[:3] for k in PRIOR})


@lru_cache(maxsize=1)
def frames():
    data = stock()
    for module, parts in PARTS.items():
        for key, side in zip(parts, ("Lower", "Upper"), strict=True):
            require(
                data[key]["cad_object"] == "Module_" + module + side + "Former",
                "Wrong corner former",
            )
    require(
        set(PRIOR) == {p for v in PARTS.values() for p in v}
        and sum(map(len, PRIOR.values())) == 62,
        "Original corner socket register",
    )
    return data


def project(part, xy):
    return tuple(a * xy[0] + b * xy[1] + d for a, b, _, d in frames()[part]["rigid_transform"][:2])


def parts(blank):
    return [k for k in PRIOR if k[:3] == blank]


def pairs(part):
    from curves import plan

    upper = "Upper" in frames()[part]["cad_object"]
    return {k: v for k, v in plan.pairs(upper).items() if part in PARTS[k[:3]]}


def stations(part):
    """Independent original station per part and new S1-style inboard fingers."""
    rows = {f"Slot_{part.replace('-', '_')}_{i:02d}": p for i, p in enumerate(PRIOR[part], 1)}
    for joint, spec in pairs(part).items():
        before, after = spec["front"], spec["finger"]
        require(
            sum(math.dist(before, p[:2]) < 1e-5 for p in PRIOR[part]) == 1,
            "Missing outer finger " + joint,
        )
        require(
            math.dist(spec["seat"], [(x + y) / 2 for x, y in zip(before, after)]) < 1e-6,
            "Seat off centre " + joint,
        )
        rows[f"Slot_{part.replace('-', '_')}_{joint}"] = (*after, 12, 12)
    return rows


def commands(part, station):
    """Clear the centre and flats. Plunge the four reliefs separately at each depth."""
    x, y, w, h = station

    def xy(u, v):
        a, b = project(part, (x + u, y + v))
        return f"X{a:.6f} Y{b:.6f}"

    dx, dy = (s / 2 + 0.1 - RADIUS for s in (w, h))
    rx, ry = (s / 2 + 0.15 - RADIUS / math.sqrt(2) for s in (w, h))
    lanes = []
    for i in range(7):
        u, v = (-dx if i % 2 == 0 else dx), dy * (i - 3) / 3
        lanes.extend([xy(u, v), xy(-u, v)])
    lanes.extend([xy(dx, -dy), xy(-dx, -dy), xy(-dx, dy)])
    result = ["G0 Z10"]
    for z in sweep.PLANES:
        result.extend([f"G0 {lanes[0]}", f"G1 Z{z:g}"])
        result.extend(f"G1 {p} Z{z:g}" for p in lanes[1:])
        result.append("G0 Z10")
        for u, v in ((-rx, ry), (rx, ry), (rx, -ry), (-rx, -ry)):
            result.extend(["G0 " + xy(u, v), f"G1 Z{z:g}", "G0 Z10"])
    return result


@lru_cache(maxsize=1)
def drawings():
    path = ROOT / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
    require(digest(path) == sockets.register()[-1], "Missing approved corner sections")
    sections = {}
    with ZipFile(path) as archive:
        for key, prior in PRIOR.items():
            data = frames()[key]
            raw = archive.read(data["source_dxf"])
            require(sha256(raw).hexdigest() == data["source_dxf_sha256"], "Changed former DXF")
            x0, y0, w, _ = data["envelope_mm"]
            angle = data["nest_rotation_deg"]
            require(angle in (0, 90), "Unexpected orientation")
            layers = {}
            for item in raw.decode().split("\n0\nLWPOLYLINE\n")[1:]:
                f = item.splitlines()
                n = int(f[7])
                if n not in (140, 141):
                    continue
                require(
                    f[9] == "1" and f[10 : 10 + 4 * n : 2] == ["10", "20"] * n, "Open relief loop"
                )
                points = [(float(f[i + 1]), float(f[i + 3])) for i in range(10, 10 + 4 * n, 4)]
                if angle:
                    points = [(w - y, x) for x, y in points]
                loop = [(x0 + x, y0 + y) for x, y in points]
                middle = [(min(v) + max(v)) / 2 for v in zip(*loop)]
                (index,) = [
                    i for i, p in enumerate(prior) if math.dist(project(key, p), middle) < 0.001
                ]
                layer = layers.setdefault(f[3], {})
                require(index not in layer, "Duplicate corner section")
                layer[index] = loop + [loop[0]]
            require(
                set(layers) == {"REF_SECTION_NEAR", "REF_SECTION_MID", "REF_SECTION_FAR"}
                and all(len(a) == len(prior) for a in layers.values()),
                "Incomplete DXF registration",
            )
            sections[key] = layers
    return sections


def prior_gaps(blank, paths):
    """Require the historical omission to remain detectable in the incoming jobs."""
    all_segments = [seg for raw in paths.values() for seg in read_segments(raw)]
    gaps = []
    for part in parts(blank):
        for xy in PRIOR[part]:
            gaps.append(point_clearance(all_segments, *project(part, xy), -11.95))
    require(gaps and min(gaps) > 9, "Unexpected historical corner cutting")
    return gaps


def registration(part, station, chains):
    """Separate analytic wall and stock tests from the three faceted DXF checks."""
    x, y, w, h = station
    u, v = w / 2 + 0.1, h / 2 + 0.1
    centre = project(part, (x, y))
    matrix = frames()[part]["rigid_transform"]

    def p(a, b):
        return sweep.shift(centre, matrix, a, b)

    box = [p(a, b) for a, b in ((-u, -v), (u, -v), (u, v), (-u, v), (-u, -v))]
    a, b = u + 0.05 - RADIUS / math.sqrt(2), v + 0.05 - RADIUS / math.sqrt(2)
    corners = [p(i, j) for i in (-a, a) for j in (-b, b)]
    spans = [((*a, 0), (*b, 0)) for c in chains for a, b in zip([c[0], *c[:-1]], c, strict=True)]
    error = max(
        abs(point_clearance(spans, *edge, 0)) for edge in (p(u, 0), p(-u, 0), p(0, v), p(0, -v))
    )
    require(
        error <= 2e-6
        and point_clearance(spans, *centre, 0) < 0
        and all(abs(point_clearance(spans, *pt, 0) + RADIUS) < 2e-6 for pt in corners),
        "Displaced corner slot or relief",
    )
    return box, corners, error


def section(g, part, station, chains, loops=()):
    boundary, corners, error = registration(part, station, chains)
    box = g.polygon(boundary)
    q = sweep.QUADRANTS
    target = g.Geometry.union([box] + [g.point(c).buffer(RADIUS, q) for c in corners])
    swept = g.Geometry.union(
        [(g.line(c) if len(c) > 1 else g.point(c[0])).buffer(RADIUS, q) for c in chains]
    )
    missed = target.difference(swept).area
    excess = swept.difference(target).area
    require(
        swept.valid and len(list(swept.parts())) == 1 and max(missed, excess) < sweep.AREA_LIMIT,
        "Corner socket raster mismatch",
    )
    for loop in loops:
        face = g.polygon(loop)
        require(
            face.valid
            and face.buffer(sweep.DXF_LIMIT, 32).contains(swept)
            and swept.contains(face.buffer(-sweep.DXF_LIMIT, 32)),
            "Corner drawing mismatch",
        )
    return {"missed_mm2": missed, "excess_mm2": excess, "wall_error_mm": error}


def replay(blank, paths):
    """Replay each distinct stroke set once, retaining every commanded layer."""
    g = geometry()
    rows = {}
    for part in parts(blank):
        for i, (name, station) in enumerate(stations(part).items()):
            loops = (
                [layer[i] for layer in drawings()[part].values()] if i < len(PRIOR[part]) else []
            )
            require(name in paths, "Missing corner slot " + name)
            passes = sweep.tracks(paths[name])
            sections = {}
            levels = []
            for depth, chains in passes.items():
                key = tuple(map(tuple, chains))
                if key not in sections:
                    sections[key] = section(g, part, station, chains, loops)
                levels.append(dict(depth_mm=depth, **sections[key]))
            rows[name] = {
                "assembly": station,
                "levels": levels,
                "dxf_planes": len(loops),
                "strokes": sweep.continuity(g, project(part, station), passes[-12]),
            }
    require(set(rows) == {k for k in paths if k.startswith("Slot_")}, "Slot inventory")
    return rows
