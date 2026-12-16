"""Measure Maryport item 6 in a reopened native assembly against the approved plan.

Use the project's FreeCAD Python and Shapely runtime.
python -B check_edges.py ASSEMBLY.FCStd curve.json REPORT.json
"""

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
from shapely.geometry import LineString, Point, Polygon

V = App.Vector
REVIEW = "08dc8c6be39cebf55c7eb03144ff43896795ea1e050f91ef3132aa45799d2071"
ORIGINAL = "5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d"
SITES = {
    "C1B": {"03": "south", "09": "east"},
    "C1A": {"06": "east", "07": "east", "08": "east"},
    "S1": {"02": "east", "03": "east"},
    "C2A": {"08": "east", "09": "east", "10": "east"},
    "C2B": {"03": "north", "04": "north", "07": "east"},
}
# The boundaries come from the retained cheeks, independently of the new formers.
STATIONS = (2890.0, 2833.268523, 2005.0, 1335.0, 634.623312, 450.0063)
LAYERS = {"Lower": (1350, 1362), "Upper": (1450, 1438)}
FIT = 0.005  # mm, chord comparisons only
EPS = 1e-5  # mm, native edge continuity


def need(condition, why):
    if not condition:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def xy(point):
    return (point.x, point.y)


def object_name(module, part):
    if module == "S1":
        return "Frame_S1" + part
    return "Module_" + module + part + ("_1" if part.startswith("Web") else "")


def rejected(check, expected):
    try:
        check()
    except ValueError as error:
        need(str(error).startswith(expected), "Unexpected failure " + str(error))
    else:
        raise ValueError("Failed negative control " + expected)


def collect(shapes):
    keys = {object_name(m, side + "Former") for m in SITES for side in LAYERS}
    keys.update(
        object_name(m, "Web" + n) for m, numbers in SITES.items() for n in numbers
    )
    need(
        len(keys) == 23 and keys <= set(shapes),
        "Missing component " + str(keys - set(shapes)),
    )
    return {k: shapes[k] for k in keys}


def profile(part, z, reference, module):
    """Recover the actual open rim, in arc length order, on the chosen stock surface."""
    pieces = []
    for e in part.Edges:
        b = e.BoundBox
        if abs(b.ZMin - z) > EPS or abs(b.ZMax - z) > EPS:
            continue
        t, u = e.ParameterRange
        # Endpoints and midpoint must all lie on the reviewed sweep. Check the
        # complete chain below, so omitted edges cannot disappear silently.
        if any(
            reference.distance(Point(xy(e.valueAt(h)))) > FIT
            for h in (t, u, (t + u) / 2)
        ):
            continue
        i, j = [reference.project(Point(xy(e.valueAt(h)))) for h in (t, u)]
        pieces.append((min(i, j), e, t if i < j else u, u if i < j else t))
    pieces.sort(key=lambda item: item[0])
    need(pieces, f"Missing rim {module} Z{z}")
    i = list(SITES).index(module)
    first, last = pieces[0], pieces[-1]
    for point, y in [
        (first[1].valueAt(first[2]), STATIONS[i]),
        (last[1].valueAt(last[3]), STATIONS[i + 1]),
    ]:
        need(abs(point.y - y) <= EPS, f"Wrong seam {module} Z{z}")
    return pieces


def jet(piece, start):
    """Native position, oriented tangent and curvature at a chain endpoint."""
    _, e, a, b = piece
    t = a if start else b
    tangent = e.tangentAt(t)
    if tangent.dot(e.valueAt(b) - e.valueAt(a)) < 0:
        tangent = -tangent
    k = e.curvatureAt(t)
    # A straight endpoint has no defined normal. Else retain curvature sign.
    if k > 1e-9:
        k = math.copysign(k, tangent.cross(e.normalAt(t)).z)
    return e.valueAt(t), tangent, k


def check_wall(shapes, runs, z):
    """Compare the actual retained straight ends separately from the plan tangents."""
    residual = {}
    for module, wall, heading in [
        ("C1B", "Module_C1BPerimeter04_1", V(-1, 0, 0)),
        ("C2B", "Module_C2BPerimeter01_1", V(270, -0.00629987207685, 0).normalize()),
    ]:
        first = module == "C1B"
        endpoint, direction, _ = jet(runs[module][0 if first else -1], first)
        need(wall in shapes, "Missing straight " + wall)
        ends = [
            (edge, t)
            for edge in shapes[wall].Edges
            if isinstance(edge.Curve, Part.Line) and edge.BoundBox.XLength > 100
            for t in edge.ParameterRange
            if (edge.valueAt(t) - endpoint).Length < EPS
        ]
        need(len(ends) == 1, "Straight registration " + wall)
        edge, t = ends[0]
        tangent = edge.tangentAt(t)
        if tangent.dot(heading) < 0:
            tangent = -tangent
        need((tangent - heading).Length < 1e-9, "Straight heading " + wall)
        residual[module] = {
            "endpoint_mm": (edge.valueAt(t) - endpoint).Length,
            "angle_deg": math.degrees(
                math.atan2(direction.cross(tangent).Length, direction.dot(tangent))
            ),
        }
    return residual


def check_chain(runs, z, ref):
    pieces = [p for seq in runs.values() for p in seq]
    # All four returns are native quintic sections. The intervening
    # three sections must be true circles following the siding.
    need(len(pieces) == 7, "Rim section count")
    for i, (_, edge, t, u) in enumerate(pieces):
        curve = edge.Curve
        if 2 <= i <= 4:
            need(
                isinstance(curve, Part.Circle)
                and abs(curve.Radius - 5280) < EPS
                and (curve.Center - V(5777.5, 1670, z)).Length < EPS,
                "Siding arc",
            )
        else:
            need(
                isinstance(curve, Part.BezierCurve) and curve.Degree == 5,
                "Quintic return",
            )
    for piece, y in [(pieces[2], 2440), (pieces[4], 900)]:
        need(abs(jet(piece, y == 2440)[0].y - y) < EPS, "Return station")
    # The reviewed line terminates at X1323. Measure the physical wall,
    # which instead continues to X1335, separately in check_wall.
    wall = V(258, -0.0063, 0).normalize()
    before = (V(769, 2890, z), V(-1, 0, 0), 0.0)
    after = (V(1065, 450.0063, z), wall, 0.0)
    joints = list(
        zip(
            [before] + [jet(p, False) for p in pieces],
            [jet(p, True) for p in pieces] + [after],
        )
    )
    error = [max((p[i] - q[i]).Length for p, q in joints) for i in (0, 1)]
    error.append(max(abs(p[2] - q[2]) for p, q in joints))
    need(
        error[0] <= EPS and error[1] < 1e-6 and error[2] < 1e-7,
        f"Continuity Z{z} {error}",
    )
    seq = []
    for _, edge, first, last in pieces:
        points = [xy(p) for p in edge.discretize(Deflection=0.0005)]
        if math.dist(points[0], xy(edge.valueAt(first))) > math.dist(
            points[0], xy(edge.valueAt(last))
        ):
            points.reverse()
        seq.extend(points if not seq else points[1:])
    native = LineString(seq)
    delta = native.hausdorff_distance(ref)
    need(
        native.is_simple and delta < FIT and abs(native.length - ref.length) < 0.01,
        f"Outline Z{z} {delta}",
    )
    return {
        "edge_counts": {m: len(p) for m, p in runs.items()},
        "length_mm": sum(p[1].Length for p in pieces),
        "hausdorff_mm": delta,
        "max_join_gap_mm": error[0],
        "max_tangent_delta": error[1],
        "max_curvature_delta_per_mm": error[2],
    }


def web_tip(web, direction):
    """Find the complete native 12 by 76 mm butt face, not its centre or a tab."""
    b = web.BoundBox
    axis, extreme = {
        "east": ("x", b.XMax),
        "north": ("y", b.YMax),
        "south": ("y", b.YMin),
    }[direction]
    faces = [
        f
        for f in web.Faces
        if isinstance(f.Surface, Part.Plane)
        and abs(f.Area - 912) < EPS
        and abs(getattr(f.CenterOfMass, axis) - extreme) < EPS
    ]
    need(len(faces) == 1, "Web end face")
    corners = faces[0].Vertexes
    pts = sorted({xy(v.Point) for v in corners})
    need(
        len(pts) == 2
        and abs(math.dist(*pts) - 12) < EPS
        and {round(v.Point.z, 5) for v in corners} == {1362, 1438},
        "Web end rectangle",
    )
    return faces[0], LineString(pts)


def clearance(tip, pieces, ref, stock, site):
    face, foot = tip
    need(stock.contains(foot), "Proud web " + site)
    # Each native inner-surface edge and the real web face share an end Z.
    # A second, independently sampled reference catches non-minimal OCC solutions.
    dist = min(p[1].distToShape(face)[0] for p in pieces)
    need(
        1.95 <= dist <= 2.05 and abs(ref.distance(foot) - dist) < FIT,
        f"Web setback {site} {dist}",
    )
    return dist


def inspect(shapes, approval):
    selected = collect(shapes)
    need(
        all(s.isValid() and len(s.Solids) == 1 for s in selected.values()),
        "Native solids",
    )
    ref = LineString(approval["proposal"][2:-2])
    stock = Polygon(approval["proposal"] + [[1335, 0], [0, 0], [0, 3340], [1335, 3340]])
    need(stock.is_valid and ref.is_simple, "Reviewed path")
    sections = {}
    gaps = {}
    tips = {
        m + n: web_tip(selected[object_name(m, "Web" + n)], d)
        for m, sites in SITES.items()
        for n, d in sites.items()
    }
    for layer, heights in LAYERS.items():
        for z in heights:
            runs = {
                m: profile(selected[object_name(m, layer + "Former")], z, ref, m)
                for m in SITES
            }
            sections[str(z)] = check_chain(runs, z, ref)
            if z == heights[0]:
                sections[str(z)]["retained_straight_residual"] = check_wall(
                    shapes, runs, z
                )
        gaps[layer] = {
            m + n: clearance(tips[m + n], runs[m], ref, stock, m + n)
            for m, sites in SITES.items()
            for n in sites
        }
        need(len(gaps[layer]) == 13, "Web count")
    need(
        all(abs(value - gaps["Upper"][k]) < EPS for k, value in gaps["Lower"].items()),
        "Web gap mismatch",
    )
    missing = object_name("C1B", "UpperFormer")
    rejected(
        lambda: collect({k: v for k, v in selected.items() if k != missing}),
        "Missing component",
    )
    web_id = object_name("C1A", "Web08")
    rejected(
        lambda: collect({k: v for k, v in selected.items() if k != web_id}),
        "Missing component",
    )
    e = selected[missing].copy()
    e.translate(V(0.1, 0, 0))
    rejected(lambda: profile(e, 1438, ref, "C1B"), "Missing rim")
    # Perturb the third pole from the horizontal return. The tangent and
    # endpoint remain identical and displacement stays below the chord gate.
    station, edge, a, b = runs["C1B"][0]
    curve = edge.Curve.copy()
    curve.segment(min(a, b), max(a, b))
    a, b = (0.0, 1.0) if a < b else (1.0, 0.0)
    index = 3 if a < b else 4
    curve.setPole(index, curve.getPole(index) + V(0, 0.001, 0))
    damaged = {**runs, "C1B": [(station, curve.toShape(), a, b)]}
    rejected(lambda: check_chain(damaged, 1438, ref), "Continuity")
    web = selected[web_id].copy()
    web.translate(V(-0.5, 0, 0))
    rejected(
        lambda: clearance(web_tip(web, "east"), runs["C1A"], ref, stock, "C1A08"),
        "Web setback",
    )
    return {
        "surfaces": sections,
        "web_inset_mm": gaps,
        "controls_rejected": [
            "missing former",
            "missing web",
            "rim shifted 0.1 mm",
            "web shifted inwards 0.5 mm",
            "return curvature changed at fixed tangent",
        ],
    }


def main(path, reference, out):
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "FreeCAD runtime",
    )
    need(digest(reference) == REVIEW, "Review identity")
    data = json.loads(reference.read_text())
    need(
        data["cad"] == ORIGINAL and data["radius"] == 5280 and data["offset"] == 100,
        "Reference geometry",
    )
    h = digest(path)
    with tempfile.TemporaryDirectory() as temp:
        copy = Path(shutil.copyfile(path, Path(temp) / "Western.FCStd"))
        need(digest(copy) == h, "Assembly identity")
        doc = App.openDocument(str(copy))
        try:
            doc.recompute()
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from carry.register import frame_counts

            object_count, _ = frame_counts(doc)
            need(
                len(doc.Objects) == object_count
                and all("Invalid" not in o.State for o in doc.Objects),
                "Recompute",
            )
            report = inspect(
                {o.Name: o.Shape for o in doc.Objects if o.TypeId == "Part::Feature"},
                data,
            )
        finally:
            App.closeDocument(doc.Name)
    need(digest(path) == h, "Source drift")
    report.update(
        assembly=h,
        review=REVIEW,
        FreeCAD=App.Version()[:3],
        OCCT=Part.OCC_VERSION,
        Shapely=shapely.__version__,
        Python=sys.version.split()[0],
        checker=digest(Path(__file__)),
        status="PASS",
    )
    with out.open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
