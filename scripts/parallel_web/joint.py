"""Independent native inspection of the relocated C2A Web 08 and both half-laps."""

from math import pi, radians, tan

import FreeCAD as App
import Part
from parallel_web.criteria import EXPECTED, accept
from web07.limits import need

V = App.Vector
WEB = "Module_C2AWeb08_1"
WALL = "Module_C2APerimeter03_1"
FIXED = "Module_C2BWeb03_1"
Y = EXPECTED["tip"][1]
SHIFT = V(0, Y - 667.5, 0)
EPS = 1e-5


def _box(x, y, z, length, width, height):
    return Part.makeBox(length, width, height, V(x, y, z))


def _translated_match(before, now, window, label):
    # Restrict comparison to the joint, clear of the revised former shoulders.
    # A volume-only comparison would miss a displaced pilot or relief.
    reference = before.copy()
    reference.translate(SHIFT)
    a = reference.common(window)
    b = now.common(window)
    need(
        a.Volume > EPS and abs(a.cut(b).Volume) + abs(b.cut(a).Volume) < EPS,
        label,
    )


def _cylinders(shape, radius, axis):
    return [
        f
        for f in shape.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and abs(f.Surface.Radius - radius) < 1e-6
        and abs(abs(f.Surface.Axis[axis]) - 1) < 1e-7
        and abs(f.ParameterRange[1] - f.ParameterRange[0] - 2 * pi) < 1e-6
    ]


def _wiring(shape):
    walls = _cylinders(shape, 15, 1)
    need(len(walls) == 3, "Wiring count")
    b = shape.BoundBox
    for f in walls:
        box = f.BoundBox
        need(
            abs(box.YMin - b.YMin) < EPS
            and abs(box.YMax - b.YMax) < EPS
            and abs(box.Center.z - 1400) < EPS
            and abs(f.Area - 360 * pi) < EPS,
            "Wiring passage",
        )
        probe = Part.makeCylinder(14.999, 12, V(box.Center.x, b.YMin, 1400), V(0, 1, 0))
        need(abs(shape.common(probe).Volume) < EPS, "Wiring obstruction")
    return sorted(f.BoundBox.Center.x for f in walls)


def _ends(shape, z, width):
    result = []
    for face in shape.Faces:
        b = face.BoundBox
        if (
            b.ZLength < EPS
            and abs(b.Center.z - z) < EPS
            and abs(b.XLength - width) < EPS
            and abs(b.YLength - 12) < EPS
            and abs(face.Area - width * 12) < EPS
        ):
            # The whole tab must remain beneath the flush face.
            stock = _box(b.XMin, b.YMin, min(z, 1438), width, 12, 12)
            need(abs(stock.cut(shape).Volume) < EPS, "Missing tab stock")
            result.append(b.Center.x)
    need(len(result) == 2, "Missing tab" if width == 10 else "Missing tip finger")
    return sorted(result, reverse=True)


def _stations(shape, upper):
    front, back = _ends(shape, 1450 if upper else 1350, 12)
    pilots = [
        f.BoundBox.Center
        for f in _cylinders(shape, 1, 2)
        if (f.BoundBox.Center.z > 1400) == upper
    ]
    need(
        len(pilots) == 1 and abs(pilots[0].y - shape.BoundBox.Center.y) < EPS,
        "End pilot",
    )
    return [front, pilots[0].x, back]


def _rear(before, now):
    pilot = _cylinders(now[WEB], 1, 0)
    seat = [
        f for f in _cylinders(now[WALL], 1.75, 0) if abs(f.BoundBox.Center.y - Y) < 1
    ]
    need(len(pilot) == len(seat) == 1, "Rear axes")
    p, q = pilot[0].BoundBox.Center, seat[0].BoundBox.Center
    need(abs(p.y - q.y) < EPS and abs(p.z - q.z) < EPS, "Rear pilot registration")
    window = _box(-1, Y - 7, 1362, 29, 14, 76)
    for name in (WEB, WALL):
        _translated_match(
            before[name], now[name], window, "Rear tongue or mortise " + name
        )
    closed = _box(0, 667.5 - 7, 1362, 12, 14, 76)
    need(abs(closed.cut(now[WALL]).Volume) < EPS, "Old rear joint")
    return [p.y, p.z]


def _crossings(before, now):
    positions = []
    for name in ("Module_C2AWeb01_1", "Module_C2AWeb02_1"):
        x = before[name].BoundBox.Center.x
        # Capture the R1.5875 reliefs, both halves and the complete seat at Z1400.
        window = _box(x - 7, Y - 7, 1362, 14, 14, 76)
        for key in (WEB, name):
            _translated_match(before[key], now[key], window, "Half-lap " + key)
            seats = [
                f.BoundBox.Center
                for f in now[key].Faces
                if f.BoundBox.ZLength < EPS
                and (f.BoundBox.Center - V(x, Y, 1400)).Length < EPS
            ]
            need(len(seats) == 1, "Lap seating " + key)
            if key == WEB:
                positions.append(seats[0].x)
        filled = _box(x - 6, 667.5 - 7, 1362, 12, 14, 76)
        need(abs(filled.cut(now[name]).Volume) < EPS, "Old half-lap " + name)
    return positions


def _clear_crossings(web):
    # The old lap carried four cusps into the lower former after a simple
    # translation. No stock below either crossing may remain on Web 08.
    for x in (222.5, 445):
        zone = _box(x - 7, Y - 7, 1350, 14, 14, 12)
        need(abs(web.common(zone).Volume) < EPS, "Lower crossing remnant")


def _controls(before, now, row):
    rejected = []

    def reject(label, reason, function, *args):
        try:
            function(*args)
        except ValueError as error:
            need(str(error).startswith(reason), "Unexpected failure " + str(error))
            rejected.append(label)
        else:
            raise ValueError("Accepted " + label)

    web = now[WEB]
    missing = web.cut(_box(row["tab_x"][0] - 5.5, Y - 7, 1349, 11, 14, 13))
    reject("missing tab", "Missing tab", _ends, missing, 1350, 10)
    # Restore the pilot locally and drill the same profile 1 mm to one side.
    axis = V(1, 0, 0)
    start = V(12, Y + 1, 1426.75)
    point = 1 / tan(radians(59))
    cylinder = Part.makeCylinder(1, 14 - point, start, axis)
    tip = Part.makeCone(1, 0, point, start + axis * (14 - point), axis)
    shifted = web.fuse(_box(12, Y - 2, 1424.75, 15, 5, 4)).cut(cylinder.fuse(tip))
    reject(
        "shifted rear pilot",
        "Rear pilot registration",
        _rear,
        before,
        {**now, WEB: shifted},
    )
    shallow = web.fuse(_box(row["crossings"][0] - 2, Y - 4, 1399, 4, 8, 2))
    reject("shallow half-lap", "Half-lap", _crossings, before, {**now, WEB: shallow})
    plug = Part.makeCylinder(15.1, 2, V(row["wire_x"][0], Y - 1, 1400), V(0, 1, 0))
    reject("blocked wiring", "Wiring count", _wiring, web.fuse(plug))
    old = before[WEB].copy()
    old.translate(SHIFT)
    _clear_crossings(web)
    reject("lower rebate remnants", "Lower crossing remnant", _clear_crossings, old)
    return rejected


def check(before, now):
    web = now[WEB]
    b, corner = web.BoundBox, now[FIXED].BoundBox
    tabs = sorted(_ends(web, 1350, 10))
    wires = _wiring(web)
    for actual, original in (
        (tabs, sorted(_ends(before[WEB], 1350, 10))),
        (wires, _wiring(before[WEB])),
    ):
        need(
            all(abs(a - b) < EPS for a, b in zip(actual, original, strict=True)),
            "Moved retained tab or wiring",
        )
    row = {
        "tip": [b.XMax, b.Center.y],
        "cheek_gap": [web.distToShape(now["Module_C2AMatingCheek"])[0]],
        "corner_web_tip": [corner.Center.x, corner.YMax],
        "rear": _rear(before, now),
        "crossings": _crossings(before, now),
        "tab_x": tabs,
        "wire_x": wires,
        "upper_x": _stations(web, True),
        "lower_x": _stations(web, False),
    }
    accept(row)
    return {"row": row, "controls": _controls(before, now, row)}
