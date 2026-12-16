"""Carry one approved plan curve across both layers of all five western modules."""

from math import sqrt

import FreeCAD as App
import Part

V = App.Vector
COUNT = {"C1B": 6, "C1A": 15, "S1": 5, "C2A": 11, "C2B": 10}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sides(site, layer):
    return ("Frame_" if site == "S1" else "Module_") + site + layer + "Former"


def point_at_y(curve, y):
    # Split the native quintic without approximating its poles.
    lo, hi = 0.0, 1.0
    sign = 1 if curve.value(1).y > curve.value(0).y else -1
    for _ in range(64):
        m = (lo + hi) / 2
        if (curve.value(m).y - y) * sign < 0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def perimeter(plan, site, z, north_y, south_y):
    out = []
    for side, d in [("north", 1), ("south", -1)]:
        if site not in (("C1A", "C1B") if d > 0 else ("C2A", "C2B")):
            continue
        crv = Part.BezierCurve()
        crv.setPoles([V(x, y, z) for x, y in plan[side]])
        seam = north_y if site == "C1A" or site == "C2B" else south_y
        t = point_at_y(crv, seam)
        need(abs(crv.value(t).y - seam) < 1e-8, "Return split")
        if site.endswith("A"):
            crv.segment(0, t)
        else:
            crv.segment(t, 1)
        out.append(crv.toShape())
    if not site.endswith("B"):
        cx, cy = plan["centre"]

        def arc(y):
            return V(cx - sqrt(plan["radius"] ** 2 - (y - cy) ** 2), y, z)

        a = min(north_y, plan["north"][0][1])
        b = max(south_y, plan["south"][0][1])
        out.append(Part.Arc(arc(a), arc((a + b) / 2), arc(b)).toShape())
    return out


def original(face, site):
    old = face.OuterWire.OrderedEdges
    curved = [
        i
        for i, e in enumerate(old)
        if e.Length > 3.3 and isinstance(e.Curve, (Part.Circle, Part.BezierCurve))
    ]
    need(len(curved) == COUNT[site], site + " old outside count " + str(curved))
    drop = set(curved)
    if site.endswith("A"):
        # The former 12 mm straight land on the A side is part of the old rim.
        x = 602.269664 if site == "C1A" else 649.247009
        tabs = [
            i
            for i, e in enumerate(old)
            if abs(e.Length - 12) < 1e-5
            and all(abs(v.Point.x - x) < 1e-5 for v in e.Vertexes)
        ]
        need(len(tabs) == 1, "old land")
        drop.update(tabs)
    loose = [
        v.Point
        for i, e in enumerate(old)
        if i in drop
        for v in e.Vertexes
        if any(
            v.isSame(w) for j, f in enumerate(old) if j not in drop for w in f.Vertexes
        )
    ]
    need(len(loose) == 2, site + " registration " + str(loose))
    return (
        [e for i, e in enumerate(old) if i in drop],
        [e for i, e in enumerate(old) if i not in drop],
        sorted(loose, key=lambda v: -v.y),
    )


def rim(plan, site, ends, joints):
    top, btm = ends
    z = top.z
    out = []
    if site == "C1A" or site == "S1":
        idx = 0 if site == "C1A" else 1
        next_point = V(*joints[idx], z)
        out.append(Part.makeLine(btm, next_point))
        btm = next_point
    if site == "C2A" or site == "S1":
        idx = 1 if site == "C2A" else 0
        next_point = V(*joints[idx], z)
        out.append(Part.makeLine(top, next_point))
        top = next_point
    edges = perimeter(plan, site, z, top.y, btm.y)
    points = [v.Point for e in edges for v in e.Vertexes]
    for bound in (top, btm):
        end = min(points, key=lambda q: abs(q.y - bound.y))
        need(abs(end.y - bound.y) < 1e-6, site + " match")
        if (end - bound).Length > 1e-7:
            need(end.x > bound.x + 4, site + " facing extension")
            out.append(Part.makeLine(bound, end))
    return out + edges


def panel_joints(doc):
    points = []
    for name, y in [("Frame_S1JoinC1_S1", 2005.0), ("Frame_S1JoinS1_C2", 1335.0)]:
        obj = doc.getObject(name)
        x = max(v.Point.x for v in obj.Shape.Vertexes if abs(v.Point.y - y) < 1e-6)
        need(abs(x - 503.128) < 0.001, "Panel registration")
        points.append((x, y))
    return points


def makeformer(shape, site, z, plan, joints):
    faces = shape.Faces
    remove = set()
    fresh = []
    for level in (z, z + 12):
        i = max(
            (
                i
                for i, f in enumerate(faces)
                if abs(f.BoundBox.ZMin - level) < 1e-5
                and abs(f.BoundBox.ZMax - level) < 1e-5
            ),
            key=lambda i: faces[i].Area,
        )
        face = faces[i]
        prev, edges, ends = original(face, site)
        extra = rim(plan, site, ends, joints)
        ordered = Part.sortEdges(edges + extra)
        need(len(ordered) == 1, "outer chain")
        wire = Part.Wire(ordered[0])
        need(wire.isValid() and wire.isClosed(), "outer wire")
        new = Part.makeFace(
            [wire] + [w for w in face.Wires if not w.isSame(face.OuterWire)],
            "Part::FaceMakerBullseye",
        )
        need(
            len(new.Faces) == 1
            and new.isValid()
            and new.Area > face.Area
            and len(new.Wires) == len(face.Wires),
            "skin",
        )
        new = new.Faces[0]
        if face.normalAt(0, 0).dot(new.normalAt(0, 0)) < 0:
            new.reverse()
        fresh.append(new)
        remove.add(i)
        if level == z:
            for e in prev:
                matched = [
                    j
                    for j, f in enumerate(faces)
                    if j != i and any(w.isSame(e) for w in f.Edges)
                ]
                need(
                    len(matched) == 1
                    and abs(faces[matched[0]].BoundBox.ZLength - 12) < 1e-5,
                    "side",
                )
                remove.update(matched)
            fresh.extend(e.extrude(V(0, 0, 12)) for e in extra)
    shell = Part.makeShell([f for j, f in enumerate(faces) if j not in remove] + fresh)
    need(shell.isClosed(), "shell")
    result = Part.makeSolid(shell)
    if result.Volume < 0:
        result.reverse()
    need(
        result.isValid() and result.Volume > shape.Volume and len(result.Solids) == 1,
        "invalid new solid",
    )
    return result


def apply(doc, plan):
    joints = panel_joints(doc)
    shapes = {}
    for site in COUNT:
        for layer, z in [("Upper", 1438), ("Lower", 1350)]:
            key = sides(site, layer)
            shapes[key] = makeformer(doc.getObject(key).Shape, site, z, plan, joints)
    return shapes
