"""MP-GEO-002. Paired C1B and C2B joints on an isolated assembly copy."""

# XY tip, inward unit vector, original finger centre / axial width,
# upper and lower (second centre, rear rebate limit). Assembly millimetres.
# Web 07 keeps the 10 mm front tongue. Its new lower pilot clears the
# 29.996–41.996 half-lap. Shorten the upper land on 04 ahead of riser 22.
ENDS = {
    "C1B03": (667.5, 2881.559656200673, 0, 1, 29.5, 12, (55.5, 71.65), (75.5, 91.65)),
    "C1B09": (692.0659217076624, 2895, -1, 0, 42, 12, (78, 94.15), (88, 108.15)),
    "C2B04": (890, 459.290366867059, 0, -1, 30, 12, (56, 66.15), (76, 92.15)),
    "C2B07": (925.995896, 445, -1, 0, 19.5, 10, (55.5, 76.184434), (81.5, 129.070089)),
}


def axes():
    result = {}
    for site, (x, y, dx, dy, first, width, upper, lower) in ENDS.items():
        module = "Module_" + site[:3]
        for layer, z, (back, limit) in (("Upper", 1450, upper), ("Lower", 1350, lower)):
            front, seat, finger = [
                [x + dx * d, y + dy * d, z] for d in (first, (first + back) / 2, back)
            ]
            result[site + layer] = {
                "web": module + "Web" + site[3:] + "_1",
                "former": module + layer + "Former",
                "front_mm": front,
                "seat_mm": seat,
                "finger_mm": finger,
                "return_mm": limit,
            }
    return result


def _chain(module, upper, edge):
    """R4 shoulder stations in the common frame. Ends meet the original opening."""
    if module == "C1B":
        x, y = ENDS["C1B09"][:2]
        if upper:
            # The A return continues at 94 all the way to the retained edge.
            return [
                (709.37672, 2919.07772),
                (x + 4.6, y + 20.66),
                (679.5, 2953.059656),
                (655.5, 2953.059656),
                (x - 50.33, y + 28.09),
                (x - 94, y + 12),
                (x - 94, edge),
                (560, edge),
            ]
        return [
            (710.48280, 2943.92665),
            (x - 4.4, y + 43.01),
            (679.5, 2973.059656),
            (655.5, 2973.059656),
            (x - 48.88, y + 25.27),
            (x - 54.42, y + 22.4),
            (x - 104, y + 12),
            (x - 104, edge),
            (560, edge),
        ]
    if upper:
        x = ENDS["C2B07"][0] - 71.5
        return [
            (940.44652, 423.36354),
            (918, 428.2),
            (902, 393.290367),
            (878, 393.290367),
            (868, 419),
            (x, 433),
            (x, 449.15),
            (836.34685, 457.37415),
        ]
    # The existing broad lower rail already encloses both Web 07 fingers.
    return [
        (936.00087, 399.77626),
        (914, 404.4),
        (902, 367.290367),
        (878, 367.290367),
        (839.5, 429.45),
        (825.87577, 435.77749),
    ]


def _former(old, module, upper):
    """Add shoulder stock only inside the old window. Preserve all smaller contours."""
    import Part
    from s1.model import UP, V, clean, fillet

    z = 1438 if upper else 1350
    face = max(
        (
            f
            for f in old.Faces
            if abs(f.BoundBox.ZMin - z) < 1e-6 and f.BoundBox.ZLength < 1e-6
        ),
        key=lambda f: f.Area,
    )
    hole = max(
        (w for w in face.Wires if not w.isSame(face.OuterWire)), key=lambda w: w.Length
    )
    void = Part.Face(hole).extrude(UP * 12)
    pts = [V(a, b, z) for a, b in _chain(module, upper, hole.BoundBox.YMin)]
    # Clip an R4 patch to the window. Closing edges lie outside the window.
    y = 2800 if module == "C1B" else 550
    last = pts[0]
    edges = []
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, arc, last_point = fillet(a, b, c, 4)
        if (u - last).dot(b - a) <= 0:
            raise ValueError("Overlapping R4 at " + str(b))
        edges.extend([Part.makeLine(last, u), arc])
        last = last_point
    for p in [pts[-1], V(pts[-1].x, y, z), V(pts[0].x, y, z), pts[0]]:
        edges.append(Part.makeLine(last, p))
        last = p
    patch = Part.Face(Part.Wire(edges)).extrude(UP * 12)
    added = void.common(patch, 1e-6).removeSplitter()
    if not added.isValid() or len(added.Solids) != (
        2 if module == "C1B" and not upper else 1
    ):
        raise ValueError("Shoulder lands " + module)
    return clean(old.fuse(added, 1e-6), "Former " + module)


def _socket(old, source, target):
    """Copy an original 12.2 mm relieved socket, including all four root cuts."""
    import Part
    from s1.model import UP, V

    (match,) = [
        w
        for f in old.Faces
        if f.BoundBox.ZLength < 1e-6 and abs(f.BoundBox.ZMin - source[2]) < 1e-6
        for w in f.Wires
        if (w.BoundBox.Center - V(*source)).Length < 1e-4
    ]
    cut = Part.Face(match).extrude(UP * 14)
    cut.translate(V(*target) - V(*source) - UP * (13 if target[2] == 1450 else 1))
    return cut


def _web(old, site, upper, pilot):
    """Rebate and restore the second tongue with fresh stock where required."""
    import Part
    from s1.model import R, V, clean

    x, y, dx, dy, first, width, a, b = ENDS[site]
    back, limit = a if upper else b
    root = 1438 if upper else 1362
    normal = V(abs(dy), abs(dx), 0)

    def point(d, t=-6):
        return V(x + dx * d, y + dy * d, root) + normal * t

    def span(start, end, margin=0):
        p, q = point(start, -6 - margin), point(end, 6 + margin)
        return Part.makeBox(
            abs(p.x - q.x),
            abs(p.y - q.y),
            12 + margin,
            V(min(p.x, q.x), min(p.y, q.y), root if upper else root - 12 - margin),
        )

    start = first + width / 2
    # Web 07 already has a deep rebate. Retain its exact rear wall.
    if site == "C2B07":
        limit = next(
            f.BoundBox.Center.x
            for f in old.Faces
            if f.BoundBox.XLength < 1e-6
            and abs(f.BoundBox.Center.x - (x - limit)) < 1e-4
            and abs(f.BoundBox.ZLength - 12) < 1e-6
        )
        limit = x - limit
    base = old.cut(span(start, limit, 1), 1e-6)
    body = base.fuse(span(back - 6, back + 6), 1e-6)
    for d in (start + R, back - 6 - R, back + 6 + R, limit - R):
        body = body.cut(Part.makeCylinder(R, 16, point(d, -8), normal), 1e-6)
    return clean(body.cut(pilot, 1e-6), "Web " + site)


def apply(doc):
    """Change eight solids in memory. Caller owns the private candidate document."""
    from s1.model import bore, clean

    rows = axes()
    for module, sites in (("C1B", ("C1B03", "C1B09")), ("C2B", ("C2B04", "C2B07"))):
        for layer in ("Upper", "Lower"):
            upper = layer == "Upper"
            first = rows[sites[0] + layer]
            former = doc.getObject(first["former"])
            old = former.Shape.copy()
            body = _former(old, module, upper)
            for site in sites:
                row = rows[site + layer]
                web = doc.getObject(row["web"])
                seat, pilot = bore(
                    *row["seat_mm"][:2], 1438 if upper else 1350, -1 if upper else 1
                )
                slot = _socket(old, first["front_mm"], row["finger_mm"])
                body = clean(body.cut(slot, 1e-6).cut(seat, 1e-6), site + layer)
                web.Shape = _web(web.Shape.copy(), site, upper, pilot)
            former.Shape = body
    doc.recompute()
    return rows
