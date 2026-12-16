"""Square both S1 joint ends and their upper and lower notch shoulders.

The centre of each notch stays at its pilot axis. The exposed end extends
to the fixed adjacent cheek. Each former exchanges the same stock within
its own layer, leaving the western perimeter unchanged.
"""

import FreeCAD as App
import Part

V = App.Vector
EPS = 1e-5
JOINTS = (
    ("Frame_S1JoinC1_S1", "Module_C1AJoinC1_S1_1", 2005, 1993),
    ("Frame_S1JoinS1_C2", "Module_C2AJoinS1_C2_1", 1335, 1347),
)
LAYERS = (("Frame_S1LowerFormer", 1350), ("Frame_S1UpperFormer", 1438))


def need(ok, why):
    if not ok:
        raise ValueError(why)


def prism(points, z, height):
    vertices = [V(x, y, z) for x, y in points]
    outline = Part.makePolygon(vertices + [vertices[0]])
    return Part.Face(outline).extrude(V(0, 0, height))


def end_stock(panel, neighbour, seam, inner):
    """Extend the end to the square tip of the unaltered neighbour."""

    def stop(shape, y):
        return max(v.Point.x for v in shape.Vertexes if abs(v.Point.y - y) < EPS)

    x = stop(neighbour, seam)
    back = stop(panel, inner)
    need(
        abs(stop(panel, seam) - x) < EPS and 0.71 < x - back < 0.72, "End registration"
    )
    return prism([(x, seam), (back, inner), (x, inner)], 1350, 100)


def notch_stock(panel, seam, inner, z):
    """Return the addition and subtraction triangles centred on a 26 mm notch."""
    centre_y = (seam + inner) / 2
    pilots = [
        f.Surface.Center.x
        for f in panel.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and abs(f.Surface.Axis.z) > 0.999999
        and abs(f.Surface.Radius - 1) < EPS
        and abs(f.Surface.Center.y - centre_y) < EPS
        and 432 < f.Surface.Center.x < 433
    ]
    need(len(pilots) == 2 and abs(pilots[0] - pilots[1]) < EPS, "Pilot pair")
    gain, loss = [], []
    for side in (-1, 1):
        x = pilots[0] + side * 13

        def shoulder(y, station=x):
            points = [
                v.Point.x
                for v in panel.Vertexes
                if abs(v.Point.x - station) < 1
                and abs(v.Point.y - y) < EPS
                and abs(v.Point.z - z) < EPS
            ]
            need(len(points) == 1, "Notch registration")
            return points[0]

        a, b = shoulder(seam), shoulder(inner)
        need(abs(a + b - 2 * x) < EPS and 0.71 < a - b < 0.72, "Notch centre")
        for old, y in ((a, seam), (b, inner)):
            tool = prism([(x, centre_y), (old, y), (x, y)], z, 12)
            (gain if side * (old - x) > 0 else loss).append(tool)
    return gain, loss


def exchange(shape, gain, loss, expected, label):
    result = shape.fuse(tuple(gain)).cut(tuple(loss)).removeSplitter()
    need(result.isValid() and len(result.Solids) == 1, label + " invalid solid")
    solid = result.Solids[0]
    need(abs(solid.Volume - shape.Volume - expected) < EPS, label + " stock delta")
    return solid


def changes(doc):
    revised = {}
    transfers = {name: ([], []) for name, _ in LAYERS}
    ends = []
    for key, mate, seam, inner in JOINTS:
        panel = doc.getObject(key).Shape.copy()
        extra = end_stock(panel, doc.getObject(mate).Shape, seam, inner)
        ends.append(extra)
        gain, loss = [extra], []
        for name, z in LAYERS:
            take, give = notch_stock(panel, seam, inner, z)
            gain.extend(take)
            loss.extend(give)
            transfers[name][0].extend(give)
            transfers[name][1].extend(take)
        revised[key] = exchange(panel, gain, loss, extra.Volume, key)
    for name, (gain, loss) in transfers.items():
        former = doc.getObject(name).Shape.copy()
        removed = sum(tool.Volume for tool in ends) * 12 / 100
        revised[name] = exchange(former, gain, loss + ends, -removed, name)
    return revised
