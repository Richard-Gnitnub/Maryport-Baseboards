"""S1 former inner profiles. Operate only on the new 06B trial copy in FreeCAD CAM."""

from r13.profile_checks import RADIUS, point_clearance, read_segments
from r14.plan import require
from s1 import bridges
from s1.sockets import PARTS


def _wire(shape):
    """Single full-height central opening, independent of any saved profile."""
    import Part

    (top,) = [f for f in shape.Faces if f.Area > 10000 and abs(f.CenterOfMass.z) < 1e-5]
    (wire,) = [
        w
        for w in top.Wires
        if not w.isSame(top.OuterWire) and Part.Face(w).Area > 10000
    ]
    require(wire.isClosed() and wire.isValid(), "Invalid S1 centre wire")
    return wire


def boundary(shape):
    return [[p.x, p.y] for p in _wire(shape).discretize(Deflection=0.0005)]


def update(doc, models):
    import FreeCAD as App
    import Part

    for key in PARTS:
        suffix = key.replace("-", "_")
        tag = doc.getObject("InnerTabs" + suffix)
        op = tag.Base
        reference = doc.addObject("Part::Feature", "S1Opening" + suffix)
        reference.Label = key + " · S1 centre opening"
        reference.Shape = Part.Face(_wire(models[key]))
        reference.Visibility = False
        op.Base = [
            (
                reference,
                ["Edge" + str(i + 1) for i in range(len(reference.Shape.Edges))],
            )
        ]
        op.OffsetExtra = bridges.ALLOWANCE
        op.touch()
        tag.Positions = [App.Vector(*p) for p in bridges.positions(key)]
        tag.touch()


def verify(doc, models):
    """Check saved or solved centre paths against each registered stock-space solid."""
    import Part
    import shapely as sh
    from PathScripts import PathUtils

    results = {}
    order = [op.Name for op in doc.Job.Operations.Group]
    for key in PARTS:
        suffix = key.replace("-", "_")
        tag = doc.getObject("InnerTabs" + suffix)
        op = tag.Base
        require(
            op.Name == "InnerProfile" + suffix
            and op.Name not in order
            and order.index(tag.Name) < order.index("Tabs" + suffix)
            and op.Active
            and op.Side == "Inside"
            and op.UseComp
            and abs(op.OffsetExtra.Value - bridges.ALLOWANCE) < 1e-6
            and not tag.Disabled
            and tag.ToolController == op.ToolController
            and tag.ToolController.Tool.Diameter.Value == 2 * RADIUS
            and (tag.Width.Value, tag.Height.Value, tag.Angle.Value) == (8, 2, 45),
            "Inactive or changed S1 centre profile " + key,
        )
        ((ref, edges),) = op.Base
        wire = _wire(models[key])
        area = Part.Face(wire).Area
        require(
            ref.Name == "S1Opening" + suffix
            and abs(area - ref.Shape.Area) < 1e-5
            and list(edges) == ["Edge" + str(i + 1) for i in range(len(wire.Edges))],
            "Invalid S1 opening reference " + key,
        )
        points = [list(p) for p in tag.Positions]
        bridges.check_tabs(key, points)
        segments = read_segments(PathUtils.getPathWithPlacement(tag).toGCode())
        require(
            segments and abs(min(min(a[2], b[2]) for a, b in segments) + 12) < 0.00001,
            "Missing S1 full-depth cut " + key,
        )
        target = sh.Polygon(boundary(models[key]))
        require(
            target.is_valid and abs(target.area - area) < 0.1,
            "Invalid S1 CAD boundary " + key,
        )
        centreline = target.buffer(-RADIUS, quad_segs=32).exterior
        lines = sh.MultiLineString(
            sorted({(a[:2], b[:2]) for a, b in segments if a[:2] != b[:2]})
        )
        gap = lines.distance(target.exterior) - RADIUS
        error = centreline.hausdorff_distance(lines)
        require(
            target.contains(lines) and gap > 0.001 and error < 0.065,
            "S1 centre path departs from CAD " + key,
        )
        for x, y, z in points:
            require(
                centreline.distance(sh.Point(x, y)) < 0.065
                and point_clearance(segments, x, y, -9.94) < 0
                and point_clearance(segments, x, y, -10.06) > 1.50,
                "Missing S1 inner bridge " + key,
            )
        results[key] = {
            "area_mm2": area,
            "tabs_xyz_mm": points,
            "edge_clearance_mm": gap,
            "centreline_error_mm": error,
            "offset_extra_mm": bridges.ALLOWANCE,
        }
    bridges.verify(results)
    return results
