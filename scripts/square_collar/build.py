"""Apply the square collars from review 3c43df9 to a staged item 3a assembly.

All geometry is in millimetres. Local depth increases away from the cheek.
Only the caller owns the document and may save it.
"""

import itertools

import FreeCAD as App
import Part

V = App.Vector
TOL = 1e-6
SITES = (
    ("C1A", "02", "JoinC1_S1_1", "Perimeter04_1", 2017, 1),
    ("C2A", "04", "JoinS1_C2_1", "Perimeter01_1", 1323, -1),
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def clean(stock, label):
    stock = stock.removeSplitter()
    need(len(stock.Solids) == 1 and stock.isValid(), "Invalid " + label)
    return stock.Solids[0]


class Site:
    def __init__(self, leg, y, hand):
        # Use the exact extrusion station. The six-place drawing coordinates
        # round the two X origins in opposite directions.
        self.x = leg.BoundBox.XMin - 29.9
        self.y = y
        self.hand = hand
        need(
            abs(self.x - 421.128) < 0.001
            and abs(leg.BoundBox.Center.y - y - hand * 20.1) < TOL,
            "Leg datum",
        )

    def at(self, u, v, z):
        return V(self.x + u, self.y + self.hand * v, z)

    def depth(self, p):
        return (p.y - self.y) * self.hand

    def square(self, width, bottom, height):
        centre = self.at(47, 35, bottom)
        return Part.makeBox(width, width, height, centre - V(width / 2, width / 2, 0))

    def collar(self):
        outside = self.square(48.4, 1362, 72).fuse(self.square(66, 1434, 4))
        bore = self.square(40.4, 1361, 78)
        tools = [bore]
        for u, v in itertools.product((19, 75), (7, 63)):
            tools.append(Part.makeCylinder(1.6, 6, self.at(u, v, 1433)))
        # Start each bolt path outside its own wall. Stop in the through bore.
        for z in (1382, 1412):
            tools.append(Part.makeCylinder(3.1, 6, self.at(21.8, 35, z), V(1, 0, 0)))
            tools.append(
                Part.makeCylinder(3.1, 6, self.at(47, 60.2, z), V(0, -self.hand, 0))
            )
        return clean(outside.cut(tools, TOL), "square collar")

    def cheek(self, shape):
        # Three obsolete 9 mm pilots, including their pointed bottoms.
        # The larger plugs overlap sound stock and end flush with the face.
        plugs = [
            Part.makeCylinder(1.25, 9.5, self.at(9, 0, z), V(0, -self.hand, 0))
            for z in (1376, 1394, 1412)
        ]
        result = clean(shape.fuse(plugs, TOL), "cheek")
        need(80 < result.Volume - shape.Volume < 82, "Cheek pilot closure")
        return result

    def bridge(self, original, bottom):
        # Recover each actual notch boundary at mid-thickness. Neither the
        # handed curves nor the upper and lower stock outlines are identical.
        crop = Part.makePlane(
            108,
            110,
            V(408, min(self.y - 20 * self.hand, self.y + 90 * self.hand), bottom + 6),
        )
        faces = original.common(crop).Faces
        need(len(faces) == 1, "Local former section")
        rim = faces[0].OuterWire
        vertices = [
            v.Point
            for v in rim.OrderedVertexes
            if v.Point.x - self.x > 72 and 31 - TOL <= self.depth(v.Point) <= 81 + TOL
        ]
        if self.depth(vertices[0]) > self.depth(vertices[-1]):
            vertices.reverse()
        start, end = vertices[0], vertices[-1]
        need(
            len(vertices) in (8, 9)
            and abs(self.depth(start) - 31) < TOL
            and abs(self.depth(end) - 81) < TOL,
            "Support interruption",
        )

        # Match dx/d(depth) on the two retained circular arcs. Parameterising
        # the Bezier by linear depth gives the unique cubic Hermite bridge.
        def slope_offset(p):
            edges = [
                e
                for e in rim.Edges
                if isinstance(e.Curve, Part.Circle)
                and any((v.Point - p).Length < TOL for v in e.Vertexes)
            ]
            need(len(edges) == 1, "End tangent")
            normal = p - edges[0].Curve.Center
            return V(-normal.y / normal.x, 1, 0) * (self.hand * 50 / 3)

        cubic = Part.BezierCurve()
        cubic.setPoles(
            [start, start + slope_offset(start), end - slope_offset(end), end]
        )
        boundary = [cubic.toShape()]
        boundary.extend(
            Part.makeLine(b, a) for a, b in reversed(list(itertools.pairwise(vertices)))
        )
        patch = Part.Face(Part.Wire(boundary))
        if patch.normalAt(0, 0).z < 0:
            patch.reverse()
        need(patch.isValid() and 418 < patch.Area < 419, "Rim patch")
        patch.translate(V(0, 0, -6))
        return patch.extrude(V(0, 0, 12))

    def former(self, original, upper):
        bottom = 1438 if upper else 1350
        restored = original.fuse(self.bridge(original, bottom), TOL)
        if upper:
            # Four flat-ended 9 mm blind pilots leave 3 mm of stock.
            tools = [
                Part.makeCylinder(1, 10, self.at(u, v, 1437))
                for u, v in itertools.product((19, 75), (7, 63))
            ]
            result = restored.cut(tools, TOL)
        else:
            # Return only the old open leg notch to stock. The overlap stays
            # clear of the adjacent cheek tongue and the curved edge.
            corner = self.at(28, 0 if self.hand == 1 else 42, 1350)
            fill = Part.makeBox(43, 42, 12, corner)
            result = restored.fuse(fill, TOL).cut(self.square(41.2, 1349, 14), TOL)
        return clean(result, "upper former" if upper else "lower former")


def apply(doc):
    """Modify ten retained objects and remove four obsolete parts in place."""
    for module, number, joint, support, y, hand in SITES:
        prefix = "Module_" + module

        def member(suffix, prefix=prefix):
            obj = doc.getObject(prefix + suffix)
            need(obj is not None and obj.TypeId == "Part::Feature", prefix + suffix)
            return obj

        leg = member("Leg" + number)
        collar = member("Collar" + number)
        cheek = member(joint)
        upper = member("UpperFormer")
        lower = member("LowerFormer")
        block = member(support)
        packing = member("Collar" + number + "Packing")
        need(
            collar.Role == "Open collar" and block.Role == "Local collar support",
            "Collar source",
        )
        site = Site(leg.Shape, y, hand)
        upper.Shape = site.former(upper.Shape, True)
        lower.Shape = site.former(lower.Shape, False)
        cheek.Shape = site.cheek(cheek.Shape)
        collar.Shape = site.collar()
        collar.Role = "Square collar"
        collar.Label = "Square collar " + module[:2] + "-" + number
        placement = leg.Placement
        placement.Base = placement.Base + V(-2.9, hand * 14.9, 0)
        leg.Placement = placement
        doc.removeObject(packing.Name)
        doc.removeObject(block.Name)
    doc.recompute()
