"""Tangent glue lands. Replace the outside chain only, retaining the native cutouts."""

import Part
from r14.plan import require
from s1.model import UP, V, biarc, clean

# Corner of each web closest to the former, with the direction of its original
# contact chord. Work from straight wall or support towards the shared seam.
LANDS = {
    "C1A": [
        (509.323723, 2221.5, 0.10369606, 0.99460903),
        (531.50, 2337.1, 0.264, 0.964),
        (543.900054, 2456, -0.04511382, 0.99898185),
        (538.026175, 2675.222345, 0, 1),
        (554.1, 2756, 0.384, 0.923),
    ],
    "C1B": [
        (692.065922, 2889, -0.94636798, -0.32309076),
        (673.5, 2881.559656, -0.91360999, -0.40659166),
    ],
    "C2A": [
        (509.313106, 1118.5, 0.10493333, -0.99447926),
        (537.238876, 896, 0.15493371, -0.98792487),
        (622.500038, 673.5, 0.55447773, -0.83219856),
    ],
    "C2B": [
        (925.995896, 451, -0.97322862, 0.22983918),
        (896, 459.290367, -0.94994841, 0.31240683),
        (786, 514.8, -0.826, 0.564),
        (673.5, 608.944398, -0.67932368, 0.73383877),
    ],
    "C3A": [
        (1994, 447.868712, 0.97690355, 0.21368071),
        (2130.245736, 506, 0.82804784, 0.56065745),
    ],
    "C3B": [
        (2302.130128, 756, -0.22302120, -0.97481360),
        (2244, 619.770852, -0.54871226, -0.83601127),
    ],
}
SEAM = {
    "C1": (602.269664, 2833.268523, 0, 1),
    "C2": (649.247009, 634.623312, 0, -1),
    "C3": (2203.859177, 566.773723, 0.99987252, -0.015966955),
}
# Inside face, outside face and tangent of the four retained walls at the trim.
WALL = {
    "C1B": (769, 2902, 769, 2890, -1, 0),
    "C2B": (1065, 438.0062, 1065, 450.0063, -1, 0.00002333),
    "C3A": (1905, 437.988, 1905, 450, 1, 0),
    "C3B": (2311.997461, 844, 2299.997461, 844, -0.00001624, -1),
}
# The old polygon at each shared seam finishes ~2 mm beyond the cheek.
END = {"C1": (604.26, 2833.27), "C2": (651.24, 634.62), "C3": (2203.89, 568.76)}
START = {
    "C1A": (495.03, 2062.01),
    "C2A": (495.04, 1277.99),
    "C1B": (768.26, 2902),
    "C2B": (1064.52, 438.01),
    "C3A": (1905.1, 437.99),
    "C3B": (2312, 843.46),
}
LINE = Part.makeLine


def run(module, z, inset):
    x, y, tx, ty = SEAM[module[:2]]
    seam, tangent = V(x, y, z), V(tx, ty, 0).normalize()
    end = seam - tangent * 12 if module.endswith("A") else seam
    last = tangent if module.endswith("A") else -tangent
    if module in WALL:
        a, b, c, d, dx, dy = WALL[module]
        start = V(c, d, z)
        edges = [LINE(V(a, b, z), start)]
    else:
        # The two local supports keep their full thickness and wing pilots.
        x, y, dx, dy = (
            (509.86730318, 2098, 0.07879565, 1)
            if module == "C1A"
            else (509.87819956, 1242, 0.07954419, -1)
        )
        start, edges = V(x, y, z), []
    points = [(start, V(dx, dy, 0).normalize())]
    sign = 1 if module in ("C1B", "C2A", "C3A") else -1
    for x, y, u, v in LANDS[module]:
        t = V(u, v, 0).normalize()
        points.append((V(x, y, z) + UP.cross(t) * (sign * inset), t))
    points.append((end, last))
    for (p, t), (q, u) in zip(points, points[1:]):
        edges.extend(biarc(p, q, t, u))
    if module.endswith("A"):
        edges.append(LINE(end, seam))
    return edges, start, seam


def collar(module, z, keep, first, anchor):
    """Keep the leg opening and the bridge fixing inside both local clips."""
    sign = 1 if module == "C1A" else -1
    x, y, sx, ix, ox, ex = (
        (503.128073, 2017, 0.07274166, 494.02469919, 506.0564054, 497.83010814)
        if sign == 1
        else (503.128045, 1323, 0.07315325, 494.02440337, 506.05646901, 497.84029593)
    )
    p, q = V(x, y, z), V(ox, y + 31 * sign, z)
    edges = [LINE(anchor, p), *biarc(p, q, V(0, sign, 0), V(sx, sign, 0))]
    # The leg cutout on the lower former meets the back of the block.
    back = V(ix - 0.012, q.y, z)
    edges.extend([LINE(q, back), LINE(back, keep[0])])
    edges.extend(LINE(a, b) for a, b in zip(keep, keep[1:]))
    r = V(ex - 0.012, first.y, z)
    edges.extend([LINE(keep[-1], r), LINE(r, first)])
    return edges


def blank(s, module, z, inset):
    # Both layers use the same outside curve. The original side chains and
    # the lower corner leg cutouts differ, so read each layer independently.
    top = max(
        (
            f
            for f in s.Faces
            if f.BoundBox.ZLength < 1.0e-6 and abs(f.BoundBox.ZMin - z) < 1.0e-6
        ),
        key=lambda f: f.Area,
    )
    wire = top.OuterWire
    require(
        all(isinstance(e.Curve, Part.Line) for e in wire.Edges),
        "Former outline changed",
    )
    pts = [v.Point for v in wire.OrderedVertexes]

    def find(xy):
        a = V(*xy, z)
        i = min(range(len(pts)), key=lambda j: (pts[j] - a).Length)
        require((pts[i] - a).Length < 0.04, "Missing registration " + module)
        return i

    i, j = find(START[module]), find(END[module[:2]])
    step = min((1, -1), key=lambda k: (pts[(i + k) % len(pts)] - pts[j]).Length)
    # Follow the external path towards the seam, even over a fixing notch.
    if module not in WALL:
        step = 1 if (pts[(i + 1) % len(pts)].x > 500) else -1
    chain = [pts[(i + n * step) % len(pts)] for n in range(len(pts))]
    index = next(k for k, p in enumerate(chain) if (p - pts[j]).Length < 0.001)
    rest = chain[index + 1 :]
    edges, start, seam = run(module, z, inset)
    if module not in WALL:
        # Four inherited notch vertices. On the near side skip just the
        # old back land. Retain all four leg-opening boundaries below.
        keep = chain[:4]
        require(keep[2].x > 503 and keep[3].x < 498, "Collar registration")
        if z == 1350:
            keep.insert(0, rest.pop())
            near = rest[-1]
            require(abs(near.x - 449.928) < 0.003, "Lower corner")
            # Preserve the rectangular leg envelope out to X491.13.
            rest.extend(
                [
                    V(491.1281, near.y, z),
                    V(491.1281, 2017 if module == "C1A" else 1323, z),
                ]
            )
        else:
            rest = rest[:-2]
        edges = collar(module, z, keep, start, rest[-1]) + edges
    if module == "C2B":
        # Parent chord end rounded across the true wall by 0.0000034 mm. Register this chord on the free side of the land.
        require(abs(rest[-1].x - 1252) < 0.01, "Straight wall shoulder")
        rest[-1] = V(rest[-1].x, 438.0019, z)
    path = [seam, *rest]
    edges.extend(LINE(a, b) for a, b in zip(path, path[1:]))
    end = edges[0].valueAt(edges[0].FirstParameter)
    if (rest[-1] - end).Length > 1.0e-6:
        edges.append(LINE(rest[-1], end))
    outline = Part.Wire(edges)
    require(outline.isClosed() and outline.isValid(), "Open outline " + module)
    return Part.Face(wire).extrude(UP * 12), clean(
        Part.Face(outline).extrude(UP * 12), module
    )
