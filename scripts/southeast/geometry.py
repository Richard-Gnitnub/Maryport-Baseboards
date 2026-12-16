"""Build the approved C3 perimeter at both levels without redrawing any joinery."""

from math import radians

import FreeCAD as App
import Part
from western.webs import tip

V = App.Vector
EPS = 1e-5


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def profile(data, module, z, face):
    """Replace the six arcs and the C3A land. Keep the wall and extend the seam."""
    a_side = module == "C3A"
    joint = V(*data["joint"], z)
    edges = face.OuterWire.OrderedEdges
    removed, retained = [], []
    for edge in edges:
        arc = isinstance(edge.Curve, Part.Circle) and edge.Curve.Radius > 20
        land = (
            a_side
            and isinstance(edge.Curve, Part.Line)
            and abs(edge.Length - 12) < EPS
            and any((v.Point - joint).Length < EPS for v in edge.Vertexes)
        )
        (removed if arc or land else retained).append(edge)
    need(len(removed) == (7 if a_side else 6), "Old rim inventory")
    endpoints = [
        v.Point
        for e in removed
        for v in e.Vertexes
        if any(v.isSame(w) for f in retained for w in f.Vertexes)
    ]
    need(len(endpoints) == 2, "Old connection points")
    start, wall = sorted(endpoints, key=lambda p: (p - joint).Length)
    curve = Part.BezierCurve()
    poles = data["south" if a_side else "east"]
    curve.setPoles([V(x, y, z) for x, y in poles])
    need((start - joint).Length < EPS, "Cheek datum")
    need((wall - curve.value(0 if a_side else 1)).Length < EPS, "Wall datum")
    circle = Part.Circle(V(*data["center"], z), V(0, 0, 1), data["radius"])
    a, split, b = [radians(angle - 90) for angle in data["angle_deg"]]
    lo, hi = (a, split) if a_side else (split, b)
    middle = Part.ArcOfCircle(circle, lo, hi).toShape()
    seam = Part.makeLine(start, V(*data["split"], z))
    new = [curve.toShape(), middle, seam]
    sorted_edges = Part.sortEdges(retained + new)
    need(len(sorted_edges) == 1, "Rim registration")
    outer = Part.Wire(sorted_edges[0])
    need(outer.isValid() and outer.isClosed(), "Open C3 perimeter")
    return outer, removed, new


def former(shape, module, base, data):
    """Resew just the two large faces and the vertical rim of the 12 mm board."""
    faces = shape.Faces
    remove, revised = set(), []
    for z in (base, base + 12):
        i = max(
            (
                j
                for j, f in enumerate(faces)
                if abs(f.BoundBox.ZMin - z) < EPS and abs(f.BoundBox.ZMax - z) < EPS
            ),
            key=lambda j: faces[j].Area,
        )
        original = faces[i]
        outer, old, new = profile(data, module, z, original)
        holes = [w for w in original.Wires if not w.isSame(original.OuterWire)]
        replacement = Part.makeFace([outer, *holes], "Part::FaceMakerBullseye")
        need(
            replacement.isValid()
            and len(replacement.Faces) == 1
            and replacement.Area > original.Area
            and len(replacement.Wires) == len(original.Wires),
            "Former surface",
        )
        skin = replacement.Faces[0]
        if skin.normalAt(0, 0).dot(original.normalAt(0, 0)) < 0:
            skin.reverse()
        revised.append(skin)
        remove.add(i)
        if z == base:
            for edge in old:
                sides = [
                    j
                    for j, f in enumerate(faces)
                    if j != i and any(e.isSame(edge) for e in f.Edges)
                ]
                need(
                    len(sides) == 1
                    and abs(faces[sides[0]].BoundBox.ZLength - 12) < EPS,
                    "Old side face",
                )
                remove.add(sides[0])
            revised.extend(e.extrude(V(0, 0, 12)) for e in new)
    shell = Part.makeShell(
        [f for j, f in enumerate(faces) if j not in remove] + revised
    )
    need(shell.isClosed(), "Open former shell")
    result = Part.makeSolid(shell)
    if result.Volume < 0:
        result.reverse()
    need(result.Volume > shape.Volume and result.isValid(), "Invalid former")
    return result


def web(shape, spec):
    """Only the existing 12 x 76 mm end moves. The fingers and pilots stay fixed."""
    axis, sign = (0, -1) if spec["axis"] == "X" else (1, 1)
    end = tip(shape, axis, sign)
    need(abs(end.CenterOfMass[axis] - spec["old"]) < EPS, "Unexpected web end")
    length = spec["extension"]
    need(length > 0 and spec["gap"] == 2, "Invalid extension")
    vec = V(-length, 0, 0) if axis == 0 else V(0, length, 0)
    result = shape.fuse(end.extrude(vec))
    need(len(result.Solids) == 1 and result.isValid(), "Web extension")
    need(abs(result.Volume - shape.Volume - 12 * 76 * length) < EPS, "Web volume")
    need(abs(tip(result, axis, sign).CenterOfMass[axis] - spec["new"]) < EPS, "Tip")
    return result.Solids[0]


def changes(doc, data):
    revisions = {}
    for module in ("C3A", "C3B"):
        for layer, z in (("Lower", 1350), ("Upper", 1438)):
            key = f"Module_{module}{layer}Former"
            obj = doc.getObject(key)
            need(obj.Role == "Perimeter former", "Former identity")
            revisions[key] = former(obj.Shape.copy(), module, z, data)
    for ident, spec in data["webs"].items():
        key = f"Module_{ident[:3]}Web{ident[3:]}_1"
        obj = doc.getObject(key)
        need(obj.Role == "Half-lapped grid", "Web identity")
        revisions[key] = web(obj.Shape.copy(), spec)
    return revisions
