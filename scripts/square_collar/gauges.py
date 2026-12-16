"""Independent gauges on actual solids. No imports from the assembly builder."""

import json
import math
from itertools import product

import FreeCAD as App
import Part
from curves.accept_native import face
from r15.native import EPS, volume
from square_collar import criteria as spec
from web07.limits import ROOT, need

V = App.Vector
Z = V(0, 0, 1)


def gap(a, b):
    return a.distToShape(b)[0]


def fitted(shape, z):
    return [
        f
        for f in shape.Faces
        if f.BoundBox.ZLength < 1e-6
        and abs(f.BoundBox.ZMin - z) < 1e-6
        and isinstance(f.Surface, Part.Plane)
    ]


def contact(a, b, z):
    return sum(x.common(y).Area for x in fitted(a, z) for y in fitted(b, z))


def fit(actual, expected, label):
    need(abs(actual - expected) < EPS, f"{label} {actual} expected {expected}")


def square(shape, z, d, p):
    for w in face(shape, z).Wires:
        bb = w.BoundBox
        if (
            (bb.Center - p).Length < EPS
            and len(w.Edges) == 4
            and all(
                isinstance(e.Curve, Part.Line) and abs(e.Length - d) < EPS
                for e in w.Edges
            )
            and abs(bb.XLength - d) < EPS
            and abs(bb.YLength - d) < EPS
        ):
            return bb.XLength
    raise ValueError("Missing square " + str((p, d)))


def cylinder(shape, p, axis, r, h, label):
    hits = []
    for f in shape.Faces:
        c = f.Surface
        if (
            not isinstance(c, Part.Cylinder)
            or abs(c.Radius - r) > EPS
            or c.Axis.cross(axis).Length > 1e-7
        ):
            continue
        start, end, b, t = f.ParameterRange
        if (
            abs(end - start - math.tau) < 1e-6
            and (f.CenterOfMass - p - axis * (h / 2)).Length < EPS
            and abs(t - b - h) < EPS
        ):
            hits.append(f)
    need(len(hits) == 1, label + " " + str(p))
    hit = hits[0]
    # Also reject a complete cylinder with a membrane over one end.
    gauge = Part.makeCylinder(r - 0.001, h, p, axis)
    need(volume(gauge, shape) < EPS, label + " blocked")
    return hit.CenterOfMass - axis * h / 2, hit.ParameterRange[3] - hit.ParameterRange[
        2
    ]


def rim(body, datum, layer):
    # Require the measured cubic, both mating circular tangents and the full
    # thickness on both sides of the replacement. Existing arcs remain checked
    # separately by the inherited corner regression.
    x, y, sign = datum
    poles = layer["bridge_poles"]
    found = []
    for edge in body.Edges:
        if not isinstance(edge.Curve, Part.BezierCurve):
            continue
        pts = edge.Curve.getPoles()
        if len(pts) != 4 or abs(pts[0].z - pts[-1].z) > EPS:
            continue
        taken = [(p.x - x, (p.y - y) * sign) for p in pts]
        if taken[0][1] > taken[-1][1]:
            taken.reverse()
        need(
            all(math.dist(u, v) < EPS for u, v in zip(taken, poles, strict=True)),
            "Rim changed",
        )
        for t in edge.ParameterRange:
            p = edge.valueAt(t)
            adjacent = [
                e.tangentAt(s)
                for e in body.Edges
                if isinstance(e.Curve, Part.Circle)
                for s in e.ParameterRange
                if (e.valueAt(s) - p).Length < EPS
            ]
            need(
                len(adjacent) == 1
                and adjacent[0].cross(edge.tangentAt(t)).Length < 1e-6,
                "Rim kink",
            )
        found.append(pts[0].z)
    need(len(found) == 2 and abs(max(found) - min(found) - 12) < EPS, "Rim depth")


def check_site(before, now, key, expected, mutations=False):
    n, joint, _, x, y, sign = spec.SITES[key]
    prefix = "Module_" + key
    collar, leg, top, base, panel, web = [
        prefix + i
        for i in (
            "Collar" + n,
            "Leg" + n,
            "UpperFormer",
            "LowerFormer",
            joint,
            "Web02_1",
        )
    ]
    c, l, a, b, j, w = [now[k] for k in (collar, leg, top, base, panel, web)]

    def at(u, v, z):
        return V(x + u, y + sign * v, z)

    def centre(body):
        return body.optimalBoundingBox(False).Center

    def alignment(body):
        need(
            body is not None and body.isValid() and len(body.Solids) == 1,
            "Missing sleeve",
        )
        need((centre(body) - at(47, 35, 1400)).Length < EPS, "Sleeve position")

    def moved(body):
        d = centre(body) - centre(before[leg])
        need((d - V(-2.9, sign * 14.9, 0)).Length < EPS, "Leg position")
        return list(d)

    def lower(body):
        return square(body, 1350, 41.2, at(47, 35, 1350))

    def pilot(body, u, v):
        return cylinder(body, at(u, v, 1438), Z, 1, 9, "Pilot")

    def bolt(body, u, v, z):
        return cylinder(
            body,
            at(u, v, z),
            V(1, 0, 0) if u < 30 else V(0, -sign, 0),
            3.1,
            4,
            "Leg fixing",
        )

    def closed(body):
        for z in (1376, 1394, 1412):
            gauge = Part.makeCylinder(0.999, 8.39, at(9, 0, z), V(0, -sign, 0))
            fit(volume(gauge, body), gauge.Volume, "Cheek pilot")

    alignment(c)
    shift = moved(l)
    opening = lower(b)
    closed(j)
    mouth = square(c, 1438, 40.4, at(47, 35, 1438))
    for shape, z, d in [
        (c, 1438, 66),
        (c, 1362, 48.4),
        (c, 1362, 40.4),
        (b, 1362, 41.2),
    ]:
        square(shape, z, d, at(47, 35, z))
    fit(
        c.Volume,
        72 * (48.4**2 - 40.4**2)
        + 4 * (66**2 - 40.4**2)
        - 16 * math.pi * (3.1**2 + 1.6**2),
        "Collar volume",
    )
    need(
        sum(isinstance(f.Surface, Part.Cylinder) for f in c.Faces) == 8,
        "Collar bore count",
    )
    # A cone at each old pilot tip belongs to the obsolete mounting path.
    h = 1 / math.tan(math.radians(59))
    fit(j.Volume - before[panel].Volume, 3 * math.pi * (9 - h + h / 3), "Cheek closure")
    fit(before[panel].cut(j).Volume, 0, "Lost cheek stock")
    holes = []
    for u, v in product((19, 75), (7, 63)):
        p, depth = pilot(a, u, v)
        q, _ = cylinder(c, at(u, v, 1434), Z, 1.6, 4, "Flange")
        need((q + Z * 4 - p).Length < EPS, "Flange alignment")
        holes.append([p.x - x, sign * (p.y - y)])
    bolts = []
    for u, v in ((22.8, 35), (47, 59.2)):
        for z in (1382, 1412):
            p, _ = bolt(c, u, v, z)
            bolts.append([p.x - x, sign * (p.y - y), p.z])
    for layer, part in (("upper", top), ("lower", base)):
        rail = now[part]
        rim(rail, (x, y, sign), expected[layer])
        # Preserve every face outside the local stock changes. A volume
        # balance also catches unrelated bores within this cropped region.
        # Compare the local cut solids directly. Subtracting whole volumes
        # cancels significant digits on the long curved stock.
        gain, loss = rail.cut(before[part]), before[part].cut(rail)
        added = gain.Volume - loss.Volume
        if layer == "upper":
            fit(
                added,
                12 * expected[layer]["restored_mm2"] - 4 * math.pi * 9,
                "A volume",
            )
        else:
            prior = expected[layer]["old_notch"]
            width = max(p[0] for p in prior) - min(p[0] for p in prior)
            # The old notch is recorded to six decimals. Evaluate its exact
            # width from the original straight sides on the saved reference.
            ends = [
                v.Point.x
                for v in face(before[part], 1350).OuterWire.Vertexes
                if abs((v.Point.y - y) * sign - 41.2) < EPS and 28 < v.Point.x - x < 71
            ]
            need(
                len(ends) == 2 and abs(max(ends) - min(ends) - width) < EPS,
                "Parent notch",
            )
            fit(
                added,
                12
                * (
                    expected[layer]["restored_mm2"]
                    + 41.2 * (max(ends) - min(ends) - 41.2)
                ),
                "B volume",
            )
        zone = Part.makeBox(
            80,
            82,
            14,
            at(11, 0 if sign > 0 else 82, 1437 if layer == "upper" else 1349),
        )
        for diff in (gain, loss):
            fit(diff.cut(zone).Volume, 0, "Unrelated stock change")
    edge = [
        e
        for e in face(a, 1438).OuterWire.Edges
        if isinstance(e.Curve, (Part.Circle, Part.BezierCurve))
    ]
    report = {
        "centre": list(centre(l))[:2],
        "shift": shift,
        "cheek_gap": gap(c, j),
        "web_gap": gap(c, w),
        "glue_gap": min(gap(c, e) for e in edge),
        "leg_to_sleeve": gap(l, c),
        "leg_to_B": gap(l, b),
        "sleeve_to_B_mm2": contact(c, b, 1362),
        "leg_to_A_mm2": contact(l, a, 1438),
        "flange_to_A_mm2": contact(c, a, 1438),
        "holes": holes,
        "bolts": bolts,
        "pilot_depth": depth,
        "leg_height": l.optimalBoundingBox(False).ZLength,
        "opening": opening,
        "mouth": mouth,
    }
    spec.dimensions(key, report)
    defects = []
    if mutations:
        twin = c.copy()
        twin.translate(V(0, 1, 0))
        bad = l.copy()
        bad.translate(V(0, -2 * 14.9 * sign, 0))
        plugged = c.fuse(
            Part.makeCylinder(3.1, 4, at(22.8, 35, 1412), V(1, 0, 0))
        ).removeSplitter()
        for defect, prefix, fn in zip(
            spec.CONTROLS,
            [
                "Missing sleeve",
                "Leg position",
                "Missing square",
                "Pilot",
                "Leg fixing",
                "Cheek pilot",
                "Sleeve position",
            ],
            [
                lambda: alignment(None),
                lambda: moved(bad),
                lambda: lower(before[base]),
                lambda: pilot(before[top], 19, 7),
                lambda: bolt(plugged, 22.8, 35, 1412),
                lambda: closed(before[panel]),
                lambda: alignment(twin),
            ],
            strict=True,
        ):
            try:
                fn()
            except ValueError as error:
                need(
                    str(error).startswith(prefix),
                    "Unrelated control failure " + str(error),
                )
                defects.append(defect)
            else:
                raise ValueError("Missed defect " + defect)
    return {"measurements": report, "rejected": defects}


def check(before, now):
    spec.locked()
    data = json.loads((ROOT / "docs/square-collar/probes.json").read_bytes())
    return {k: check_site(before, now, k, data[k], True) for k in spec.SITES}
