"""Inspect the approved C3 sweep on a fresh copy of a saved FreeCAD assembly.

Run from repository root with the pinned FreeCAD Python runtime:
python -B scripts/southeast/check_rim.py ASSEMBLY.FCStd NEW_REPORT.json
"""

import itertools
import json
import math
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part
import shapely

V = App.Vector
EPS = 1e-5
BASE = Path("sources/ApprovedEnds/Curves_Assembly.FCStd")
PLAN = Path("docs/southeast/c3_curve.json")
PARENT = "4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b"
REVIEW = "e513a3874ca9e42df625f24aad3de4b813f80d01238809e95e143ae2cf0a046f"
LAYERS = {"Lower": (1350, 1362), "Upper": (1450, 1438)}
MODULES = ("C3A", "C3B")
# Other C3 webs terminate on straight walls or cheeks.
SITES = {"C3A01", "C3A05", "C3B02", "C3B06"}
STRAIGHT = {"C3A04", "C3B03", "C3B04", "C3B05"}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def part(key):
    return "Module_" + key[:3] + "Web" + key[3:] + "_1"


def inventory(shapes):
    expected = {part(k) for k in SITES | STRAIGHT}
    expected.update("Module_" + m + l + "Former" for m in MODULES for l in LAYERS)
    actual = {
        k
        for k in shapes
        if k.startswith(("Module_C3A", "Module_C3B"))
        and ("web" in k.lower() or "former" in k.lower())
    }
    need(expected <= actual, "Missing component " + str(sorted(expected - actual)))
    need(expected == actual, "Unclassified component " + str(sorted(actual - expected)))
    expected.update(
        "Module_" + m + k for m in MODULES for k in ("MatingCheek", "Perimeter01_1")
    )
    need(expected | {"FixedInner"} <= shapes.keys(), "Missing datum")
    return expected


def roles(module, actual):
    """Classify by group and physical role independently of object names."""
    expected = {
        part(k): "Half-lapped grid" for k in SITES | STRAIGHT if k.startswith(module)
    }
    expected.update(
        {"Module_" + module + l + "Former": "Perimeter former" for l in LAYERS}
    )
    expected["Module_" + module + "MatingCheek"] = "Module mating cheek"
    expected["Module_" + module + "Perimeter01_1"] = "Straight front wall"
    need(
        expected == {k: v for k, v in actual.items() if v in expected.values()},
        "Unclassified role " + module,
    )


def track(shape, p):
    """The retained circular section spans 603 consecutive vertices of the Up main."""
    need(len(shape.Wires) == 1 and len(shape.Edges) == 3866, "Track inventory")
    vertices = shape.Wires[0].OrderedVertexes
    centre = V(*p["center"], 1503.9)
    errors = [
        abs((v.Point - centre).Length - p["track_radius"]) for v in vertices[333:936]
    ]
    need(
        len(errors) == 603
        and max(errors) <= EPS
        and all(abs(v.Z - 1503.9) <= EPS for v in vertices[333:936]),
        "Track fit",
    )
    return {
        "vertices": len(errors),
        "max_radial_error_mm": max(errors),
        "offset_mm": p["track_radius"] - p["radius"],
    }


def wall(shape, module, z):
    """Recover the straight face direction and its terminal vertical edge."""
    south = module == "C3A"
    axis = V(0, 1, 0) if south else V(-1, 0, 0)
    faces = [
        f
        for f in shape.Faces
        if isinstance(f.Surface, Part.Plane)
        and f.normalAt(0, 0).dot(axis) > 0.999
        and f.Area > 10000
    ]
    need(len(faces) == 1, "Straight face " + module)
    n = faces[0].normalAt(0, 0)
    tangent = V(n.y, -n.x, 0)
    end = (max if south else min)(faces[0].Vertexes, key=lambda v: v.Point.dot(tangent))
    tip = V(end.X, end.Y, z)
    need(
        Part.Vertex(tip).distToShape(faces[0].OuterWire)[0] <= EPS,
        "Wall station " + module,
    )
    return tip, tangent, 0.0


def rim(shape, z, module, p):
    """Read both physical skins of each former. No straight chords may replace the arc."""
    pieces = []
    seam = []
    split = V(*p["split"], z)
    joint = V(*p["joint"], z)
    for edge in shape.Edges:
        c = edge.Curve
        if (
            isinstance(c, Part.Line)
            and abs(edge.Length - p["extension"]) <= EPS
            and all(
                any((v.Point - point).Length <= EPS for v in edge.Vertexes)
                for point in (joint, split)
            )
        ):
            seam.append(edge)
        if not (
            isinstance(c, Part.BezierCurve)
            or (isinstance(c, Part.Circle) and c.Radius > 20)
        ):
            continue
        a, b = edge.ParameterRange
        start, end = edge.valueAt(a), edge.valueAt(b)
        if max(abs(start.z - z), abs(end.z - z)) > EPS:
            continue
        if start.x + start.y > end.x + end.y:
            a, b = b, a
        pieces.append((edge, a, b))
    need(len(pieces) == 2, "Missing rim " + module + " Z" + str(z))
    need(len(seam) == 1, "Seam extension " + module)
    return sorted(pieces, key=lambda piece: piece[0].valueAt(piece[1]).x)


def jet(piece, first):
    edge, a, b = piece
    t = a if first else b
    u = edge.tangentAt(t)
    if u.dot(edge.valueAt(b) - edge.valueAt(a)) < 0:
        u = -u
    k = edge.curvatureAt(t)
    if k > 1e-10:
        k = math.copysign(k, u.cross(edge.normalAt(t)).z)
    return edge.valueAt(t), u, k


def quintic(piece, points, z):
    """Check the full polynomial, including a positive turn between stations."""
    e, a, b = piece
    c = e.Curve
    need(
        isinstance(c, Part.BezierCurve)
        and c.Degree == 5
        and not c.isRational()
        and abs(min(a, b)) < 1e-10
        and abs(max(a, b) - 1) < 1e-10,
        "Quintic type",
    )
    poles = c.getPoles()[:: 1 if a < b else -1]
    delta = max((v - V(*q, z)).Length for v, q in zip(poles, points, strict=True))
    need(delta <= EPS, "Quintic pole drift")
    # Nonnegative Bernstein coefficients of det(B',B'') prove no reverse turn.
    d = [(y - x) * 5 for x, y in itertools.pairwise(poles)]
    dd = [(y - x) * 4 for x, y in itertools.pairwise(d)]
    coefficients = [
        sum(
            math.comb(4, i) * math.comb(3, j) * d[i].cross(dd[j]).z
            for i in range(5)
            for j in range(4)
            if i + j == k
        )
        / math.comb(7, k)
        for k in range(8)
    ]
    need(
        min(v.x + v.y for v in d) > 0
        and min(coefficients) >= -1e-7
        and max(coefficients) > 0,
        "Reverse turn",
    )
    return delta


def chain(pieces, before, after, z, p):
    need(len(pieces) == 4, "Missing rim segment")
    joints = list(
        zip(
            [before] + [jet(e, False) for e in pieces],
            [jet(e, True) for e in pieces] + [after],
            strict=True,
        )
    )
    dp, dt = [max((u[i] - v[i]).Length for u, v in joints) for i in (0, 1)]
    dk = max(abs(u[2] - v[2]) for u, v in joints)
    need(dp <= EPS and dt < 1e-8 and dk < 1e-9, "Continuity Z" + str(z))
    poles = [quintic(pieces[i], p[key], z) for i, key in [(0, "south"), (3, "east")]]
    centre = V(*p["center"], z)
    angles = list(map(math.radians, p["angle_deg"]))
    for (edge, a, b), t, u in zip(pieces[1:3], angles[:-1], angles[1:], strict=True):
        c = edge.Curve
        need(
            isinstance(c, Part.Circle)
            and (c.Center - centre).Length <= EPS
            and abs(c.Radius - p["radius"]) <= EPS
            and abs(edge.Length - c.Radius * (u - t)) <= EPS,
            "Track arc",
        )
        for station, angle in [(a, t), (b, u)]:
            point = centre + V(math.sin(angle), -math.cos(angle), 0) * p["radius"]
            need((edge.valueAt(station) - point).Length <= EPS, "Arc station")
    split = V(*p["split"], z)
    need(all((v[0] - split).Length <= EPS for v in joints[2]), "Joint split")
    return {
        "edge_counts": dict.fromkeys(MODULES, 2),
        "max_join_gap_mm": dp,
        "max_tangent_delta": dt,
        "max_curvature_delta_per_mm": dk,
        "max_pole_error_mm": max(poles),
        "length_mm": sum(e.Length for e, _, _ in pieces),
        "split_mm": [split.x, split.y],
    }


def butt(shape, point, normal):
    faces = [
        f
        for f in shape.Faces
        if isinstance(f.Surface, Part.Plane)
        and (f.normalAt(0, 0) - normal).Length <= EPS
        and abs(f.Area - 912) <= EPS
        and any((v.Point - point).Length <= EPS for v in f.Vertexes)
    ]
    need(len(faces) == 1, "End face")
    face = faces[0]
    need(
        len(face.Edges) == 4
        and all(isinstance(e.Curve, Part.Line) for e in face.Edges)
        and all(
            abs(e - n) <= EPS
            for e, n in zip(
                sorted(e.Length for e in face.Edges), (12, 12, 76, 76), strict=True
            )
        ),
        "End rectangle",
    )
    return face


def web_face(shape, data):
    n = V(0, 1, 0) if data["axis"] == "Y" else V(-1, 0, 0)
    face = butt(shape, V(*data["limiting_corner"], 1362), n)
    extent = shape.BoundBox.YMax if n.y else shape.BoundBox.XMin
    need(
        abs(extent - data["new"]) <= EPS and abs(face.BoundBox.ZMax - 1438) <= EPS,
        "Web extent",
    )
    return face


def clearance(face, pieces):
    value = min(edge.distToShape(face)[0] for edge, _, _ in pieces)
    need(abs(value - 2) <= EPS, "Web setback " + str(value))
    return value


def inspect(shapes, p, groups):
    required = inventory(shapes)
    for module in MODULES:
        roles(module, groups[module])
    need(
        all(shapes[k].isValid() and len(shapes[k].Solids) == 1 for k in required),
        "Invalid native component",
    )
    fit = track(shapes["FixedInner"], p)
    walls = [shapes["Module_" + m + "Perimeter01_1"] for m in MODULES]
    corners = V(*p["joint"], 1362)
    axis = V(*p["joint_unit"], 0)
    need(
        (corners + axis * p["extension"] - V(*p["split"], 1362)).Length <= EPS,
        "Split datum",
    )
    cheeks = {
        m: butt(shapes["Module_" + m + "MatingCheek"], corners, axis) for m in MODULES
    }
    surfaces, webs, ends = {}, {}, {}
    for layer, heights in LAYERS.items():
        for z in heights:
            pieces = [
                e
                for m in MODULES
                for e in rim(shapes["Module_" + m + layer + "Former"], z, m, p)
            ]
            left, right = [wall(w, m, z) for w, m in zip(walls, MODULES, strict=True)]
            surfaces[str(z)] = chain(pieces, left, right, z, p)
        ends[layer] = {
            m: min(e.distToShape(f)[0] for e, _, _ in pieces) for m, f in cheeks.items()
        }
        need(min(ends[layer].values()) > EPS, "Cheek clash")
        webs[layer] = {
            k: clearance(web_face(shapes[part(k)], p["webs"][k]), pieces)
            for k in sorted(SITES)
        }
    controls = []

    def rejected(name, fn, reason):
        try:
            fn()
        except ValueError as exc:
            need(str(exc).startswith(reason), "Unexpected control failure " + str(exc))
            controls.append(name)
        else:
            raise ValueError("Escaped control " + name)

    for k in ["Module_C3AUpperFormer", part("C3B02")]:
        rejected(
            "missing " + k,
            lambda k=k: inventory({a: b for a, b in shapes.items() if a != k}),
            "Missing component",
        )
    rejected(
        "unknown web",
        lambda: inventory({**shapes, "Module_C3AExtraWeb": None}),
        "Unclassified component",
    )
    rejected(
        "new grid under alias",
        lambda: roles("C3A", {**groups["C3A"], "Rib17": "Half-lapped grid"}),
        "Unclassified role",
    )
    rejected(
        "missing rim arc",
        lambda: chain(pieces[:1] + pieces[2:], left, right, z, p),
        "Missing rim",
    )
    edge, a, b = pieces[0]
    curve = edge.Curve.copy()
    i = 3 if a < b else 4
    curve.setPole(i, curve.getPole(i) + V(0, 0.01, 0))
    rejected(
        "changed curvature",
        lambda: chain([(curve.toShape(), a, b)] + pieces[1:], left, right, z, p),
        "Continuity",
    )
    face = web_face(shapes[part("C3A01")], p["webs"]["C3A01"]).copy()
    face.translate(V(0, 0.25, 0))
    rejected("overlong web", lambda: clearance(face, pieces), "Web setback")
    rejected(
        "false track centre",
        lambda: track(shapes["FixedInner"], dict(p, center=[1771, 1033])),
        "Track fit",
    )
    return {
        "surfaces": surfaces,
        "track": fit,
        "web_inset_mm": webs,
        "cheek_gaps_mm": ends,
        "rejected_controls": controls,
    }


def main(path, out):
    need(
        App.Version()[:3] == ["1", "1", "4"]
        and Part.OCC_VERSION == "7.8.1"
        and shapely.__version__ == "2.1.2",
        "Toolchain",
    )
    raw = PLAN.read_bytes()
    need(
        sha256(raw).hexdigest() == REVIEW and digest(BASE) == PARENT,
        "Reference identity",
    )
    p = json.loads(raw)
    need(
        p["source_sha256"] == PARENT
        and set(p["webs"]) == SITES
        and abs(p["track_radius"] - p["radius"] - 180) < EPS,
        "Approval",
    )
    original = digest(path)
    report = {
        "status": "FAIL",
        "assembly": original,
        "parent": PARENT,
        "review": REVIEW,
        "limit_mm": EPS,
        "FreeCAD": App.Version()[:3],
        "OCCT": Part.OCC_VERSION,
        "Shapely": shapely.__version__,
        "Python": sys.version.split()[0],
        "checker": digest(Path(__file__)),
    }
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(shutil.copyfile(path, Path(tmp) / "Rim.FCStd"))
        need(digest(copy) == original, "Copy identity")
        doc = App.openDocument(str(copy))
        try:
            doc.recompute()
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from carry.register import frame_counts

            object_count, shape_count = frame_counts(doc)
            need(
                len(doc.Objects) == object_count
                and all("Invalid" not in o.State for o in doc.Objects),
                "Recompute",
            )
            shapes = {
                o.Name: o.Shape for o in doc.Objects if o.TypeId == "Part::Feature"
            }
            need(len(shapes) == shape_count, "Assembly inventory")
            groups = {
                m: {
                    o.Name: getattr(o, "Role", None)
                    for o in doc.getObject("Module_" + m).Group
                }
                for m in MODULES
            }
            report.update(inspect(shapes, p, groups), status="PASS")
        except ValueError as exc:
            report["fault"] = str(exc)
        finally:
            App.closeDocument(doc.Name)
    need(
        digest(path) == original and digest(BASE) == PARENT and digest(PLAN) == REVIEW,
        "Source drift",
    )
    with out.open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    if report["status"] != "PASS":
        raise SystemExit(report["fault"])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
