"""Build the six corner runs on an untouched copy of the S1 layout."""

import Part
from curves import rim, wall_model
from curves.plan import PAIRS, STATIONS, UPPER, pairs
from r14.plan import require
from s1.model import UP, R, V, bore, clean

LAYERS = (("Upper", 1438, -1), ("Lower", 1350, 1))


def frame(key, z):
    _, end, centre, (dx, dy), a, b = STATIONS[key]
    if z > 1400:
        b = UPPER.get(key, b)
    u = V(-dx, -dy, 0)
    v = V(abs(dy), abs(dx), 0)
    origin = V(end, centre, z) if dx else V(centre, end, z)
    return lambda d, t: origin + u * d + v * t, v, a, b


def prism(points, height):
    return Part.Face(Part.makePolygon([*points, points[0]])).extrude(UP * height)


def shoulders(void, key, z):
    """Widen only the inside opening boundary, with R4 rounded transitions."""
    pt, v, _, b = frame(key, z - 1)
    d = b + 16
    span = 54 if z == 1438 else 38
    if key == "C2B03":
        span = 36
    pts = [pt(x, y) for x, y in ((-20, -span), (d, -12), (d, 12), (-20, span))]
    wedge = prism(pts, 14)
    inner = clean(void.cut(wedge, 1.0e-6), "opening")
    corners = []
    for e in inner.Edges:
        if abs(e.BoundBox.ZLength - 12) > 1.0e-5:
            continue
        point = e.BoundBox.Center
        if (
            min(
                Part.makeLine(a, c).distToShape(Part.Vertex(point - UP * 7))[0]
                for a, c in zip(pts, pts[1:])
            )
            < 1.0e-5
        ):
            corners.append(e)
    require(len(corners) == 4, f"{key} shoulder corners {len(corners)}")
    return clean(inner.makeFillet(4, corners), "R4 " + key)


def shifted_socket(parent, key, z):
    p, q = (V(*pairs(z > 1400)[key][k], z) for k in ("front", "finger"))
    window = Part.makeBox(16, 16, 10, p + V(-8, -8, 1))
    slot = clean(window.cut(parent, 1.0e-6), "master slot")
    (face,) = [
        f
        for f in slot.Faces
        if f.BoundBox.ZLength < 1.0e-6 and abs(f.BoundBox.ZMin - z - 1) < 1.0e-6
    ]
    cut = face.extrude(UP * 14)
    cut.translate(q - p - UP * 2)
    return cut


def former(parent, module, z, sign, inset):
    old, blank = rim.blank(parent, module, z, inset)
    holes = sorted(old.cut(parent, 1.0e-6).Solids, key=lambda x: -x.Volume)
    centre = holes.pop(0)
    require(centre.Volume > 100000, "Missing opening")
    for key, row in pairs(z > 1400).items():
        if key[:3] != module:
            continue
        centre = shoulders(centre, key, z)
        holes.extend((shifted_socket(parent, key, z), bore(*row["seat"], z, sign)[0]))
    return clean(
        blank.cut(Part.makeCompound([centre, *holes]), 1.0e-6), "former " + module
    )


def web(parent, key):
    _, _, _, _, front, back = STATIONS[key]
    out = parent
    for _, z, sign in LAYERS:
        entry = z - int(sign > 0)
        pt, axis, _, back = frame(key, entry)
        # The retained stock already covers the full second finger. Cut two
        # open rebates, leaving the original front finger exactly in place.
        for lo, hi in ((front + 6, back - 6), (back + 6, back + 16.15)):
            block = prism([pt(lo, -8), pt(hi, -8), pt(hi, 8), pt(lo, 8)], 13)
            out = out.cut(block, 1.0e-6)
            for d in (lo + R, hi - R):
                p = pt(d, -8)
                p.z = 1362 if sign > 0 else 1438
                out = out.cut(Part.makeCylinder(R, 16, p, axis), 1.0e-6)
        out = out.cut(bore(*pairs(z > 1400)[key]["seat"], z, sign)[1], 1.0e-6)
    require(abs(out.common(parent).Volume - out.Volume) < 0.001, "Stock missing " + key)
    return clean(out, "paired web " + key)


def flat(s, module):
    """Remove only the two obsolete triangular ends, outside the joint."""
    x, y, dx, dy = rim.SEAM[module[:2]]
    along = V(dx, dy, 0)
    inward = UP.cross(along) * (1 if module == "C1A" else -1)
    for z in (1349, 1438):
        p = V(x, y, z)
        tool = prism(
            [
                p + along * t + inward * r
                for t, r in ((-13, -1), (1, -1), (1, 14), (-13, 14))
            ],
            13,
        )
        delta = s.common(tool).Volume
        require(200 < delta < 1100, "Unexpected tip " + module + " " + str(delta))
        s = s.cut(tool, 1.0e-6)
    return clean(s, "cheek " + module)


def assemble(doc, inset=2.0):
    require(len(doc.Objects) == 651 and 1.9 <= inset <= 2.1, "S1 parent or inset")
    wall_model.assemble(doc)
    for module in rim.LANDS:
        prefix = "Module_" + module
        if module.endswith("A"):
            cheek = doc.getObject(prefix + "MatingCheek")
            cheek.Shape = flat(cheek.Shape.copy(), module)
        for layer, z, sign in LAYERS:
            obj = doc.getObject(prefix + layer + "Former")
            obj.Shape = former(obj.Shape.copy(), module, z, sign, inset)
        for key, row in PAIRS.items():
            if key[:3] == module:
                obj = doc.getObject(row["web"])
                obj.Shape = web(obj.Shape.copy(), key)
    doc.recompute()
    doc.Label = "Maryport · curved perimeter review"
    doc.Comment = "S1 and six corner runs. Separate scenic fascia. Digital review only."
