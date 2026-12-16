"""Independent native probes of the four curved ends at the two crossings."""

from math import radians, tan

import FreeCAD as App
import Part
from r14.plan import require

V = App.Vector
# From the approved C1B R2 and C2B registration, independent of the builder.
# Tip XY, inward direction, first tongue, A and B pitches, first tongue width.
SITES = {
    "C1B03": (667.5, 2881.559656, 0, 1, 29.5, 26, 46, 12),
    "C1B09": (692.065922, 2895, -1, 0, 42, 36, 46, 12),
    "C2B04": (890, 459.290367, 0, -1, 30, 26, 46, 12),
    "C2B07": (925.995896, 445, -1, 0, 19.5, 36, 62, 10),
}


def _openings(shape, z):
    face = max(
        (
            f
            for f in shape.Faces
            if abs(f.BoundBox.ZMin - z) < 1e-6 and f.BoundBox.ZLength < 1e-6
        ),
        key=lambda f: f.Area,
    )
    return [w for w in face.Wires if w.Length < 90]


def _profile(wire):
    c = wire.BoundBox.Center
    return tuple(
        sorted(
            (round(p.Point.x - c.x, 4), round(p.Point.y - c.y, 4))
            for p in wire.Vertexes
        )
    )


def _at(wires, p):
    match = [w for w in wires if (w.BoundBox.Center - p).Length < 1e-4]
    require(len(match) == 1, "Missing or duplicate opening " + str(p))
    return match[0]


def _finger(member, p, width):
    z = 1350 if p.z == 1350 else 1438
    require(
        any(
            f.BoundBox.ZLength < 1e-6
            and (f.BoundBox.Center - p).Length < 1e-5
            and abs(f.Area - 12 * width) < 1e-4
            for f in member.Faces
        ),
        "Missing flush finger " + str(p),
    )
    core = Part.makeBox(
        width - 0.02, 11.98, 11.98, V(p.x - width / 2 + 0.01, p.y - 5.99, z + 0.01)
    )
    require(abs(core.cut(member).Volume) < 1e-5, "Finger stock " + str(p))


def _fixing(rail, member, p):
    """Measure cylindrical and conical surfaces, including the drill point."""

    def bore(s, r, a, b, angle=0):
        for f in s.Faces:
            t = f.Surface
            box = f.BoundBox
            if abs(box.ZMin - min(a, b)) > 1e-5 or abs(box.ZMax - max(a, b)) > 1e-5:
                continue
            if (
                abs(box.Center.x - p.x) > 1e-5
                or abs(box.Center.y - p.y) > 1e-5
                or f.ParameterRange[1] - f.ParameterRange[0] < 6.28
            ):
                continue
            if angle:
                if (
                    isinstance(t, Part.Cone)
                    and abs(abs(t.SemiAngle) - radians(angle)) < 1e-6
                    and abs(box.XLength - 2 * r) < 1e-5
                ):
                    return True
            elif isinstance(t, Part.Cylinder) and abs(t.Radius - r) < 1e-6:
                return True
        return False

    z = p.z
    direction = 1 if z == 1350 else -1
    sink = z + direction * 1.35
    joint = z + direction * 12
    end = z + direction * 26
    shoulder = end - direction / tan(radians(59))
    require(
        bore(rail, 3.1, z, sink, 45) and bore(rail, 1.75, sink, joint), "Seat " + str(p)
    )
    require(
        bore(member, 1, joint, shoulder) and bore(member, 1, shoulder, end, 59),
        "Pilot " + str(p),
    )


def _half_lap(old, new, site):
    module = site[:3]
    x, y = (667.5, 2895) if module == "C1B" else (890, 445)
    gauge = Part.makeBox(14, 14, 76, V(x - 7, y - 7, 1362))
    a, b = old.common(gauge, 1e-6), new.common(gauge, 1e-6)
    if site == "C2B07":
        # The upper pilot enters the solid half above the lower lap. Compare
        # the entire block to the original minus this one prescribed drill.
        # Its point ends at Z1424, above all lap surfaces around Z1400.
        p = V(888.495896, 445, 1438)
        axis = V(0, 0, -1)
        point = 1 / tan(radians(59))
        hole = Part.makeCylinder(1, 14 - point, p, axis)
        tip = Part.makeCone(1, 0, point, p + axis * (14 - point), axis)
        a = a.cut(hole.fuse(tip), 1e-6)
    require(
        a.Volume > 5000
        and abs(a.cut(b, 1e-6).Volume) + abs(b.cut(a, 1e-6).Volume) < 1e-5,
        "Changed half-lap " + module,
    )


def _return(rail):
    # C1B A must carry full stock to the unchanged straight edge, then R4.
    x, y = 598.065922, 2869.269523
    gauge = Part.makeBox(17, 12, 11.98, V(x + 0.01, y + 0.01, 1438.01))
    require(abs(gauge.cut(rail).Volume) < 1e-5, "Recess beside A")
    require(
        any(
            isinstance(f.Surface, Part.Cylinder)
            and abs(f.Surface.Radius - 4) < 1e-6
            and abs(f.Surface.Center.x - (x - 4)) < 1e-5
            and abs(f.Surface.Center.y - (y + 4)) < 1e-5
            and abs(f.ParameterRange[1] - f.ParameterRange[0] - radians(90)) < 1e-5
            for f in rail.Faces
        ),
        "C1B R4 return",
    )


def check(before, after):
    """Both parameters are FreeCAD documents. Return the eight measured joint records."""
    report = {}
    for module in ("C1B", "C2B"):
        prefix = "Module_" + module
        for layer, z in (("Upper", 1450), ("Lower", 1350)):
            name = prefix + layer + "Former"
            original = before.getObject(name).Shape
            rail = after.getObject(name).Shape
            require(rail.isValid() and len(rail.Solids) == 1, "Invalid " + name)
            if name == "Module_C1BUpperFormer":
                _return(rail)
            old = _openings(original, z)
            new = _openings(rail, z)
            opposite = _openings(rail, 1438 if z == 1450 else 1362)
            require(len(new) == len(old) + 4 == len(opposite), "Opening count " + name)
            for w in old:
                require(
                    _profile(w) == _profile(_at(new, w.BoundBox.Center)),
                    "Changed original opening " + name,
                )
            template = next(
                w
                for w in old
                if abs(w.BoundBox.Center.x - (667.5 if module == "C1B" else 890)) < 1e-4
            )
            for site, (x, y, dx, dy, first, a, b, width) in SITES.items():
                if not site.startswith(module):
                    continue
                member = prefix + "Web" + site[3:] + "_1"
                web = after.getObject(member).Shape
                if z == 1450:
                    require(web.isValid() and len(web.Solids) == 1, "Invalid " + member)
                    _half_lap(before.getObject(member).Shape, web, site)
                pitch = a if z == 1450 else b
                front, seat, far = [
                    V(x + dx * d, y + dy * d, z)
                    for d in (first, first + pitch / 2, first + pitch)
                ]
                _finger(web, front, width)
                _finger(web, far, 12)
                slot = _at(new, far)
                other = _at(opposite, far + V(0, 0, -12 if z == 1450 else 12))
                require(
                    _profile(template) == _profile(slot) == _profile(other),
                    "Socket relief " + site + layer,
                )
                _fixing(rail, web, seat)
                report[site + layer] = {
                    "front_mm": list(_at(new, front).BoundBox.Center),
                    "seat_mm": list(_at(new, seat).BoundBox.Center),
                    "finger_mm": list(slot.BoundBox.Center),
                    "former": name,
                    "web": member,
                }
    require(len(report) == 8, "Crossing register")
    return report
