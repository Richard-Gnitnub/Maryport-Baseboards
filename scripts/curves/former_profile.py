"""Registration and retained-stock checks for both contours on each curved former."""

import math

from curves import former_slots as slots
from r13.profile_checks import (
    RADIUS,
    WITNESSES,
    check_material,
    point_clearance,
    read_segments,
)
from r14.plan import require


def name(part, inner):
    return ("InnerTabs" if inner else "Tabs") + part.replace("-", "_")


def allowance(part, inner):
    # Split arcs to avoid FreeCAD's refitted
    # tagged-arc error. Leave cutter discretisation and tab cleanup on waste.
    if inner:
        return 0.027
    if part in slots.PARTS["C1A"]:
        return 0.026
    if part in (*slots.PARTS["C2B"], *slots.PARTS["C3B"]):
        return 0.019
    return 0.022


def tabs(part, inner, prior, area):
    """Retain a centre unless it falls outside the normal profile band."""
    import shapely as sh
    from shapely.ops import nearest_points

    centre = area.buffer(
        (-1 if inner else 1) * (RADIUS + allowance(part, inner)), quad_segs=64
    ).exterior
    points = []
    for x, y, z in prior:
        p = sh.Point(x, y)
        if centre.distance(p) > 0.045:
            q = nearest_points(p, centre)[1]
            x, y = round(q.x, 6), round(q.y, 6)
        points.append((x, y, z))
    check_tabs(prior, points)
    return points


def check_tabs(prior, points):
    require(
        len(points) == len(prior) >= 5
        and all(p[2] == -12 and math.dist(p, q) < 80 for p, q in zip(points, prior))
        and all(math.dist(p, q) > 12 for i, p in enumerate(points) for q in points[:i]),
        "Corner tab inventory or registration",
    )


def layers(raw):
    """Keep bottom and upper bridge ramps in their originating depth passes."""
    passes = {}
    z = None
    segments = read_segments(raw)
    for a, b in segments:
        if a[:2] == b[:2]:
            if b[2] < 0 and abs(a[2] - b[2]) > 1e-5:
                z = round(-b[2] / 1.5)
                require(abs(b[2] + 1.5 * z) < 2e-6 and z not in passes, "Corner profile plunge")
                passes[z] = []
        else:
            require(z in passes, "Missing contour approach")
            require(min(a[2], b[2]) >= -1.5 * z - 2.0e-6, "Overcut corner profile")
            passes[z].append((a[:2], b[:2]))
    require(
        list(passes) == list(range(1, 9)) and all(passes.values()), "Missing corner profile pass"
    )
    require(
        all(math.dist(v[0][0], v[-1][-1]) < 2.0e-6 for v in passes.values()), "Open corner profile"
    )
    return segments, passes


def verify(part, inner, raw, outline, other, points):
    """Check waste side, all eight levels, the stock boundary and every bridge."""
    import shapely as sh

    segments, passes = layers(raw)
    line = outline.buffer(-RADIUS if inner else RADIUS, quad_segs=64).exterior
    cuts = [
        sh.MultiLineString(p) for p in dict.fromkeys(tuple(sample) for sample in passes.values())
    ]
    error = max(p.hausdorff_distance(line) for p in cuts)
    gap = min(p.distance(outline.exterior) for p in cuts) - RADIUS
    require(
        error < 0.065 and gap > 0.001 and all(outline.contains(p) == inner for p in cuts),
        f"Corner profile drift {part} inside={inner} gap={gap:.6f} error={error:.6f}",
    )
    for x, y, _ in points:
        require(
            line.distance(sh.Point(x, y)) < 0.065
            and point_clearance(segments, x, y, -9.94) < 0
            and point_clearance(segments, x, y, -10.06) > 1.5,
            f"Lost bridge {part} at {x},{y}",
        )
    result = {
        "allowance_mm": allowance(part, inner),
        "max_error_mm": error,
        "min_gap_mm": gap,
        "depth_mm": [-1.5 * i for i in passes],
        "tabs": points,
    }
    if not inner:
        if part in WITNESSES:
            check_material(part, segments)
        width, height = slots.frames()[part]["blank_size_mm"]
        stock = sh.box(0, 0, width, height)
        edge = min(p.distance(stock.exterior) for p in cuts) - RADIUS
        neighbor = min((p.distance(box) - RADIUS for p in cuts for box in other), default=edge)
        require(
            all(stock.contains(p) for p in cuts) and edge > 0.001 and neighbor > 0.001,
            "Former sweep crosses an adjacent part or blank " + part,
        )
        result.update(stock_edge_mm=edge, nearest_envelope_mm=neighbor)
    return result
