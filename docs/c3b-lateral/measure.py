"""Read two native C3B sections. Evaluate a separate drawing overlay in assembly XY."""

import json
import sys
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part
from shapely import geos_version_string
from shapely.affinity import translate
from shapely.geometry import Point, Polygon, box

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/Curves/Curves_Assembly.FCStd"
CAD = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
OLD_X, OLD_Y = 2250, 619.770852
TRIAL_X = 2285
WINDOW = box(2160, 515, 2375, 710)
V = App.Vector


def require(ok, why):
    if not ok:
        raise ValueError(why)


def ring(wire):
    return [(round(p.x, 6), round(p.y, 6)) for p in wire.discretize(Deflection=0.003)]


def crop(doc, name, z):
    solid = doc.getObject("Module_C3B" + name).Shape
    require(solid.isValid() and len(solid.Solids) == 1, "Invalid " + name)
    faces = solid.common(Part.makePlane(360, 400, V(2110, 453, z))).Faces
    require(len(faces) == 1, "Section " + name)
    face = faces[0]
    outline = Polygon(
        ring(face.OuterWire),
        [ring(w) for w in face.Wires if not w.isSame(face.OuterWire)],
    )
    result = outline.intersection(WINDOW).simplify(0.002)
    require(result.is_valid and result.geom_type == "Polygon", "Crop " + name)
    return result, face.OuterWire


def gap(rim, x, y, z):
    edge = Part.makeLine(V(x - 6, y, z), V(x + 6, y, z))
    return edge.distToShape(rim)[:2]


def tip(rim, z):
    # Bracket the outer contact above the inner edge, which also crosses this axis.
    lo, hi = 665.0, 688.0
    require(
        gap(rim, TRIAL_X, lo, z)[0] > 2 > gap(rim, TRIAL_X, hi, z)[0], "Tip bracket"
    )
    for _ in range(36):
        mid = (lo + hi) / 2
        if gap(rim, TRIAL_X, mid, z)[0] > 2:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 6)


def points(wire):
    return [[round(x, 6), round(y, 6)] for x, y in list(wire.coords)[:-1]]


def upper_land(outer, y):
    # Intersect the retained inside chain with the new vertical and horizontal.
    # Only replace the intervening span. Three R4 corners, including the two
    # transitions, preserve the glue edge and the existing material.
    from math import acos, atan2, cos, dist, pi, sin, tan

    p = list(outer.exterior.coords)[:-1]
    x = TRIAL_X + 14

    def at(k, v):
        (i,) = [
            i
            for i, (a, b) in enumerate(pairwise(p))
            if a[k] >= v > b[k] and a[0] > 2260 and b[0] > 2260
        ]
        a, b = p[i : i + 2]
        f = (v - a[k]) / (b[k] - a[k])
        return i, [u + f * (w - u) for u, w in zip(a, b)]

    i, high = at(0, x)
    j, low = at(1, y)
    chain = [p[i], high, [x, y], low, p[j + 1]]
    result = p[: i + 1]
    for a, b, c in zip(chain, chain[1:], chain[2:]):
        u, v = ([(t - s) / dist(n, b) for t, s in zip(n, b)] for n in (a, c))
        h = acos(sum(q * r for q, r in zip(u, v))) / 2
        length = 4 / tan(h)
        require(length < min(dist(a, b), dist(b, c)), "R4 tangent")
        centre = [
            n + 4 * (q + r) / (sin(h) * dist([0, 0], [u[0] + v[0], u[1] + v[1]]))
            for n, q, r in zip(b, u, v)
        ]

        def theta(d, b=b, length=length, centre=centre):
            return atan2(
                b[1] + d[1] * length - centre[1], b[0] + d[0] * length - centre[0]
            )

        t = theta(u)
        delta = (theta(v) - t + pi) % (2 * pi) - pi
        for k in range(25):
            phi = t + delta * k / 24
            result.append([centre[0] + 4 * cos(phi), centre[1] + 4 * sin(phi)])
    new = Polygon(result + p[j + 1 :])
    require(
        new.is_valid and outer.difference(new).area < 1e-6, "Retained upper profile"
    )
    return new


def inspect(doc):
    require(len(doc.Objects) == 651, "Assembly inventory")
    w = doc.getObject("Module_C3BWeb02_1").Shape.BoundBox
    require(
        abs(w.XMin - 2244) < 1e-6
        and abs(w.XMax - 2256) < 1e-6
        and abs(w.YMax - OLD_Y) < 1e-6,
        "Original web",
    )
    out = {}
    for layer, z, name, stations in [
        ("A", 1444, "UpperFormer", [10, 28, 46]),
        ("B", 1356, "LowerFormer", [10, 33, 56]),
    ]:
        base, rim = crop(doc, name, z)
        y = tip(rim, z)
        require(len(base.interiors) == 1, "Local socket count")
        hole = Polygon(base.interiors[0])
        require(
            hole.centroid.distance(Point(OLD_X, OLD_Y - 12)) < 0.001, "Socket identity"
        )
        outer = Polygon(base.exterior)
        proposed = upper_land(outer, y - 62) if layer == "A" else outer
        gaps = []
        for x, end in [(OLD_X, OLD_Y), (TRIAL_X, y)]:
            g, pairs = gap(rim, x, end, z)
            a, b = pairs[0]
            require(abs(g - 2) < 1e-6 and abs(a.x - (x - 6)) < 1e-6, "Minimum inset")
            gaps.append([round(g, 6), round(b.x, 6), round(b.y, 6)])
        margins = []
        for i, d in enumerate(stations):
            pad = (
                Point(TRIAL_X, y - d).buffer(3.1, quad_segs=64)
                if i == 1
                else translate(hole, TRIAL_X - OLD_X, y - d - OLD_Y + 12)
            )
            require(proposed.contains(pad), "Exposed joint " + layer)
            margins.append(round(proposed.exterior.distance(pad), 3))
        out[layer] = {
            "tip_y": y,
            "gap_and_witness": gaps,
            "stations": stations,
            "plan_margins": margins,
        }
        if layer == "A":
            p = points(base.exterior)
            start = next(
                i
                for i, (x, h) in enumerate(p)
                if abs(x - 2203.859177) < 0.001 and abs(h - 566.773723) < 0.001
            )
            stop = next(i for i in range(start, len(p)) if p[i][1] == 710)
            out.update(
                original=p,
                shoulder=points(proposed.exterior),
                socket=points(base.interiors[0]),
                glue=p[start : stop + 1],
                cheek=points(crop(doc, "MatingCheek", z)[0].exterior),
            )
    require(out["A"]["tip_y"] == out["B"]["tip_y"], "Layer mismatch")
    return out


def main():
    require(sha256(SOURCE.read_bytes()).hexdigest() == CAD, "Source hash")
    require(
        App.Version()[:3] == ["1", "1", "4"]
        and Part.OCC_VERSION == "7.8.1"
        and geos_version_string == "3.13.1",
        "Drawing runtime",
    )
    with TemporaryDirectory() as td:
        copy = Path(td) / SOURCE.name
        copyfile(SOURCE, copy)
        require(sha256(copy.read_bytes()).hexdigest() == CAD, "Staged hash")
        doc = App.openDocument(str(copy))
        try:
            saved = inspect(doc)
            doc.recompute()
            require(saved == inspect(doc), "Recomputed drawing inputs")
        finally:
            App.closeDocument(doc.Name)
    require(sha256(SOURCE.read_bytes()).hexdigest() == CAD, "Source changed")
    with Path(sys.argv[1]).open("x") as fp:
        json.dump(
            dict(cad=CAD, old_axis=OLD_X, old_tip=OLD_Y, trial_axis=TRIAL_X, **saved),
            fp,
            separators=(",", ":"),
            sort_keys=True,
        )
        fp.write("\n")


if __name__ == "__main__":
    main()
