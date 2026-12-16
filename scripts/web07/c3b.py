"""MP-GEO-002. Lateral C3B Web 02 with one rear finger per layer.

The caller supplies an isolated copy of the retained assembly. All positions
are assembly millimetres. No save, GUI action or CAM operation occurs here.
"""

from math import isclose

PARTS = ("Web02_1", "Web04_1", "Web05_1", "Perimeter03_1", "UpperFormer", "LowerFormer")
PREFIX = "Module_C3B"
X, TIP, SHIFT = 2285.0, 684.960978, 35.0
LAYERS = (("UpperFormer", 1438, -1, 46, 28), ("LowerFormer", 1350, 1, 56, 33))
TOL = 1e-6


def require(ok, label):
    if not ok:
        raise ValueError("C3B Web 02 " + label)


def validate(row):
    """Check measured results against independent assembly datums, not generated solids."""
    for name, expected, limit in (
        ("web_bounds", [2279, 0, 1350, 2291, 684.960978, 1450], 0.0001),
        ("finger_y", [638.960978, 628.960978], 0.0001),
        ("seat_y", [656.960978, 651.960978], 0.0001),
        ("pilot_y", [656.960978, 651.960978], 0.0001),
        ("nose_socket_volume", [1728, 1728], 0.001),
        ("socket_volume", [0, 0], 0.001),
        ("riser_bearing", [803.515606, 781.914978], 0.08),
        ("crossings", [250, 500], 0.0001),
        ("wiring", [170, 280], 0.0001),
    ):
        data = row.get(name, [])
        require(
            len(data) == len(expected)
            and all(
                isclose(a, b, rel_tol=0, abs_tol=limit) for a, b in zip(data, expected)
            ),
            name,
        )
    for name, value in (("rear_clearance_x", 2285), ("tab_y", 380.9351)):
        require(name in row and abs(row[name] - value) < 0.0001, name)
    gaps = row.get("setback", [])
    require(len(gaps) == 2 and all(1.95 <= g <= 2.05 for g in gaps), "setback")


def _box(x, y, z, x1, y1, z1):
    import FreeCAD as App
    import Part

    return Part.makeBox(x1 - x, y1 - y, z1 - z, App.Vector(x, y, z))


def _move(shape, dx, dy=0):
    import FreeCAD as App

    result = shape.copy()
    result.translate(App.Vector(dx, dy, 0))
    return result


def _solid(s, name):
    result = s.removeSplitter()
    require(len(result.Solids) == 1 and result.isValid(), name)
    return result.Solids[0]


def _lap(original, y):
    """Transfer only the transverse web's bottom lap and its R1.5875 reliefs."""
    # The old lap was above the B side rail. The relocated lap extends down
    # through the extra 12 mm of stock below the original base of that lap.
    fill = _box(2243, y - 6, 1362, 2257, y + 6, 1402)
    tool = fill.cut(original, TOL)
    require(5400 < tool.Volume < 5600, "parent half-lap")
    through = _box(2244, y - 6, 1349, 2256, y + 6, 1363)
    return _solid(
        original.fuse(fill, TOL).cut(_move(tool.fuse(through, TOL), SHIFT), TOL),
        "crossing",
    )


def _rear(original):
    """Retain the rear former tongues and their vertical fasteners."""
    result = original
    for zone in (
        _box(2243, 0, 1380, 2257, 12, 1419),
        _box(2246, 0, 1423, 2254, 12, 1431),
    ):
        tool = zone.cut(original, TOL)
        require(len(tool.Solids) == 1 and tool.Volume > 90, "rear interface")
        result = result.fuse(zone, TOL).cut(_move(tool, SHIFT), TOL)
    return _solid(result, "rear wall")


def _web(original):
    import FreeCAD as App
    import Part
    from s1.model import bore

    # Keep both Ø30 passages and both top half-laps. Rebuild only the front.
    w = _move(original, SHIFT).cut(_box(2278, 550, 1349, 2292, 710, 1451), TOL)
    w = w.fuse(_box(2279, 550, 1362, 2291, TIP, 1438), TOL)
    w = w.fuse(_box(2279, 550, 1438, 2291, TIP - 62.15, 1450), TOL)
    # Retain the original intermediate B tab. Restore full depth in the two
    # spans now over the aperture. The untouched B curve limits the front span.
    for low, high in ((60.15, 351.85), (410.15, 585.75)):
        w = w.fuse(_box(2279, low, 1350, 2291, high, 1362), TOL)
    for _, z, sign, finger, pilot in LAYERS:
        y = TIP - finger
        w = w.fuse(_box(2279, y - 6, z, 2291, y + 6, z + 12), TOL)
        w = w.cut(bore(X, TIP - pilot, z, sign)[1], TOL)
        # Half-round root clearances as on the Web 07 reference.
        roots = [y - 6 - 1.5875, y + 6 + 1.5875]
        if sign < 0:
            roots.append(TIP - 62.15 + 1.5875)
        for station in roots:
            pt = App.Vector(2278, station, 1438 if sign < 0 else 1362)
            w = w.cut(Part.makeCylinder(1.5875, 14, pt, App.Vector(1, 0, 0)), TOL)
    return _solid(w, "shifted web")


def _pad(section, z, bounds):
    """Add material only inside the large opening. Preserve the complete outside chain."""
    import FreeCAD as App
    import Part

    face = max(
        (
            f
            for f in section.Faces
            if f.BoundBox.ZLength < TOL and abs(f.BoundBox.ZMin - z) < TOL
        ),
        key=lambda f: f.Area,
    )
    hole = max(
        (w for w in face.Wires if not w.isSame(face.OuterWire)), key=lambda w: w.Length
    )
    void = Part.Face(hole).extrude(App.Vector(0, 0, 12))
    x1, y1, x2, y2, expected = bounds
    pad = _box(x1, y1, z - 1, x2, y2, z + 13)
    inner = _solid(void.cut(pad, TOL), "opening")
    edges = []
    for e in inner.Edges:
        b = e.BoundBox
        p = b.Center
        if abs(b.ZLength - 12) > TOL or b.XLength > TOL or b.YLength > TOL:
            continue
        if (
            x1 - TOL <= p.x <= x2 + TOL
            and y1 - TOL <= p.y <= y2 + TOL
            and min(abs(p.x - x2), abs(p.y - y1), abs(p.y - y2)) < TOL
        ):
            edges.append(e)
    require(len(edges) == expected, "shoulder corner count " + str(len(edges)))
    patch = void.cut(inner.makeFillet(4, edges), TOL)
    return _solid(section.fuse(patch, TOL), "R4 land")


def _former(original, z, sign, finger, pilot):
    from s1.model import bore

    # Transfer the original, relieved through socket. There is no socket at 10.
    window = _box(2242, 600, z, 2258, 616, z + 12)
    socket = window.cut(original, TOL)
    require(1865 < socket.Volume < 1866, "reference socket")
    result = _solid(original.fuse(socket, TOL), "original socket recovery")
    if sign < 0:
        # Only the three intersections in the approved shoulder at 7b9cd98.
        result = _pad(result, z, (2265, TIP - 62, 2299, 680, 3))
        # Give unmoved risers 09 and 11 full contact after the grid change.
        result = _pad(result, z, (2220, 280, 2259, 434, 4))
    else:
        # Carry the original relieved 10 mm tab into its own widened land.
        key = _box(2242, 373, z, 2258, 389, z + 12).cut(original, TOL)
        require(1500 < key.Volume < 1650, "reference lower tab")
        result = _solid(result.fuse(key, TOL), "old tab recovery")
        result = _pad(result, z, (2245, 352, 2298, 410, 4))
        result = result.cut(_move(key, SHIFT), TOL)
    result = result.cut(_move(socket, SHIFT, TIP - finger - 607.77085), TOL)
    return _solid(
        result.cut(bore(X, TIP - pilot, z, sign)[0], TOL), "rear socket and seat"
    )


def apply(doc):
    """Update six solids in the caller's temporary document. Preserve all object names."""
    objects = {name: doc.getObject(PREFIX + name) for name in PARTS}
    old = {name: obj.Shape.copy() for name, obj in objects.items()}
    require(abs(old["Web02_1"].BoundBox.XMin - 2244) < TOL, "wrong parent")
    revised = {
        "Web02_1": _web(old["Web02_1"]),
        "Perimeter03_1": _rear(old["Perimeter03_1"]),
    }
    for name, y in (("Web04_1", 250), ("Web05_1", 500)):
        revised[name] = _lap(old[name], y)
    for name, *args in LAYERS:
        revised[name] = _former(old[name], *args)
    for name, shape in revised.items():
        objects[name].Shape = shape
    doc.recompute()


def _cylinders(shape, radius, axis):
    import Part

    return [
        f
        for f in shape.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and abs(f.Surface.Radius - radius) < 1e-5
        and abs(f.Surface.Axis[axis]) > 0.999999
    ]


def _single(values, name):
    require(len(values) == 1, name)
    return values[0]


def _stock(shape, gauge, full, name):
    target = gauge.Volume if full else 0
    actual = abs(shape.common(gauge).Volume)
    require(abs(actual - target) < 1e-5, name)
    return actual


def _joint_check(report, web, plate, original, upper):
    """Measure actual outer wire, single finger, corner relief, seat and pilot in each layer."""
    import FreeCAD as App
    import Part

    v = App.Vector
    z = 1438 if upper else 1350
    face_z = 1450 if upper else 1350
    f = _single(
        [
            f
            for f in web.Faces
            if f.BoundBox.ZLength < 1e-5
            and abs(f.CenterOfMass.z - face_z) < 1e-5
            and f.CenterOfMass.y > 600
        ],
        "finger inventory",
    )
    require(abs(f.Area - 144) < 1e-5, "finger area")
    yc = f.CenterOfMass.y
    report["finger_y"].append(yc)
    finger = _box(2279, yc - 6, z, 2291, yc + 6, z + 12)
    _stock(web, finger, True, "full 12 mm finger")
    report["socket_volume"].append(_stock(plate, finger, False, "socket overlap"))
    nose = _box(2279, 668.960978, z, 2291, 680.960978, z + 12)
    _stock(web, nose, False, "unwanted nose finger")
    report["nose_socket_volume"].append(
        _stock(plate, nose, True, "unwanted nose socket")
    )
    parent_zone = _box(2242, 600, z, 2258, 616, z + 12)
    _stock(plate, parent_zone, True, "unfilled original socket")
    old = parent_zone.cut(original)
    new_zone = _box(2277, yc - 8, z, 2293, yc + 8, z + 12)
    new = new_zone.cut(plate)
    # Use the parent cavity alone as the gauge. Ensure relief shape as well as nominal size.
    old.translate(v(35, yc - old.BoundBox.Center.y, 0))
    require(
        abs(old.cut(new).Volume) + abs(new.cut(old).Volume) < 0.0001, "socket relief"
    )
    seat = _single(
        [
            f
            for f in _cylinders(plate, 1.75, 2)
            if 600 < f.Surface.Center.y < 690 and abs(f.Surface.Center.x - 2285) < 1e-5
        ],
        "clearance centre",
    )
    pilot = _single(
        [
            f
            for f in _cylinders(web, 1, 2)
            if f.Surface.Center.y > 600
            and abs(f.Surface.Center.x - 2285) < 1e-5
            and (f.CenterOfMass.z > 1400) == upper
        ],
        "blind pilot centre",
    )
    require(
        abs(seat.BoundBox.ZLength - 10.65) < 1e-5
        and abs(pilot.BoundBox.ZLength - 13.399139) < 1e-5,
        "seat or pilot depth",
    )
    report["seat_y"].append(seat.Surface.Center.y)
    report["pilot_y"].append(pilot.Surface.Center.y)
    section = max(
        (
            face
            for face in plate.Faces
            if face.BoundBox.ZLength < 1e-5 and abs(face.CenterOfMass.z - face_z) < 1e-5
        ),
        key=lambda face: face.Area,
    )
    line = Part.makeLine(
        v(2279, web.BoundBox.YMax, face_z), v(2291, web.BoundBox.YMax, face_z)
    )
    gap, pairs, _ = line.distToShape(section.OuterWire)
    require(
        (pairs[0][1] - v(2277.161498, 685.748323, face_z)).Length < 1e-4, "rim witness"
    )
    report["setback"].append(gap)
    if upper:
        centres = sorted(
            (f.Surface.Center.x, f.Surface.Center.y)
            for f in _cylinders(plate, 4, 2)
            if 610 < f.Surface.Center.y < 690 and 2265 < f.Surface.Center.x < 2310
        )
        design = [(2276.63388, 618.960978), (2295, 626.960978), (2303, 669.451993)]
        require(
            len(centres) == 3
            and all(
                abs(x - a) + abs(y - b) < 0.001
                for (x, y), (a, b) in zip(centres, design)
            ),
            "R4 shoulder",
        )
        _stock(
            plate, _box(2279, 622.960978, 1438, 2291, 631, 1450), True, "shoulder face"
        )
        _stock(web, _box(2279, 622.810978, 1438, 2291, 631, 1450), False, "return gap")


def check(before, after):
    """Independently probe the reopened assembly. Both inputs are FreeCAD documents."""
    old = {k: before.getObject(PREFIX + k).Shape for k in PARTS}
    now = {k: after.getObject(PREFIX + k).Shape for k in PARTS}
    for k, shape in now.items():
        require(shape.isValid() and len(shape.Solids) == 1, "invalid " + k)
    w = now["Web02_1"]
    bounds = w.BoundBox
    row = {
        "web_bounds": [
            bounds.XMin,
            bounds.YMin,
            bounds.ZMin,
            bounds.XMax,
            bounds.YMax,
            bounds.ZMax,
        ],
        "finger_y": [],
        "seat_y": [],
        "pilot_y": [],
        "nose_socket_volume": [],
        "socket_volume": [],
        "setback": [],
        "riser_bearing": [],
        "crossings": [],
    }
    for name in ("UpperFormer", "LowerFormer"):
        _joint_check(row, w, now[name], old[name], name == "UpperFormer")
    for number in (9, 11):
        name = f"C3TrackRiser{number:02d}"
        foot = before.getObject(name).Shape
        other = after.getObject(name).Shape
        require(
            abs(foot.cut(other).Volume) + abs(other.cut(foot).Volume) < 1e-5,
            "moved " + name,
        )
        lower = max(
            (f for f in foot.Faces if abs(f.CenterOfMass.z - 1450) < 1e-6),
            key=lambda f: f.Area,
        )
        area = lower.common(now["UpperFormer"]).Area
        require(abs(area - lower.Area) <= 0.08, "bearing " + name)
        row["riser_bearing"].append(area)
    wall = now["Perimeter03_1"]
    rear = _single(
        [f for f in _cylinders(wall, 1.75, 1) if 2220 < f.Surface.Center.x < 2300],
        "rear bore",
    )
    row["rear_clearance_x"] = rear.Surface.Center.x
    rear_pilot = _single(_cylinders(w, 1, 1), "rear pilot")
    require(
        abs(rear.Surface.Center.z - 1426.75) < 1e-5
        and abs(rear_pilot.Surface.Center.z - 1426.75) < 1e-5
        and abs(rear_pilot.Surface.Center.x - 2285) < 1e-5,
        "rear alignment",
    )
    for body, full in ((wall, False), (w, True)):
        _stock(body, _box(2279, 0, 1380.75, 2291, 12, 1418.25), full, "rear tongue")
    _stock(wall, _box(2244, 0, 1380.75, 2256, 12, 1418.25), True, "old mortise")
    for key in ("Web04_1", "Web05_1"):
        transverse = now[key]
        y = transverse.BoundBox.Center.y
        row["crossings"].append(y)
        for low, high in ((1350, 1397), (1403, 1450)):
            gauge = _box(2279, y - 6, low, 2291, y + 6, high)
            _stock(transverse, gauge, low > 1400, "transverse half-lap")
            _stock(w, gauge, low < 1400, "longitudinal half-lap")
        _stock(transverse, _box(2244, y - 6, 1362, 2256, y + 6, 1399), True, "old lap")
    bores = _cylinders(w, 15, 0)
    require(
        all(
            abs(f.Surface.Center.z - 1400) < 1e-5
            and abs(f.BoundBox.XLength - 12) < 1e-5
            for f in bores
        ),
        "wire opening",
    )
    row["wiring"] = sorted(f.Surface.Center.y for f in bores)
    tab = _single(
        [
            f
            for f in w.Faces
            if abs(f.CenterOfMass.z - 1350) < 1e-5 and abs(f.Area - 120) < 1e-5
        ],
        "tab",
    )
    row["tab_y"] = tab.CenterOfMass.y
    _stock(
        now["LowerFormer"],
        _box(2279, 375.93507, 1350, 2291, 385.93506, 1362),
        False,
        "lower tab socket",
    )
    _stock(now["LowerFormer"], _box(2244, 375, 1350, 2256, 387, 1362), True, "old tab")
    # Verify the original relieved tab aperture followed the web exactly, with
    # the whole tab socket enclosed inside the widened land.
    ref = _box(2242, 373, 1350, 2258, 389, 1362).cut(old["LowerFormer"])
    ref = _move(ref, 35)
    found = _box(2277, 373, 1350, 2293, 389, 1362).cut(now["LowerFormer"])
    require(
        abs(ref.cut(found).Volume) + abs(found.cut(ref).Volume) < 1e-5, "tab relief"
    )
    validate(row)
    row["controls"] = _negative_controls(w, old["UpperFormer"], now["UpperFormer"])
    return row


def _negative_controls(web, parent, upper):
    """The same stock checks must reject physical omissions and the obsolete nose slot."""
    # Only disposable shapes are altered. The two documents remain read-only.
    finger = _box(2279, 632.960978, 1438, 2291, 644.960978, 1450)
    absent = web.cut(finger)
    nose = _box(2279, 668.960978, 1438, 2291, 680.960978, 1450)
    old_slot = _box(2242, 600, 1438, 2258, 616, 1450).cut(parent)
    wrong = upper.cut(_move(old_slot, 35, 674.960978 - 607.77085))
    rejected = []
    for body, test, name in (
        (absent, finger, "full 12 mm finger"),
        (wrong, nose, "unwanted nose socket"),
    ):
        try:
            _stock(body, test, True, name)
        except ValueError as error:
            require(str(error) == "C3B Web 02 " + name, "wrong rejection reason")
            rejected.append(name)
        else:
            raise ValueError("Missed C3B defect " + name)
    return rejected
