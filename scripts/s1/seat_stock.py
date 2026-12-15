"""S1 nominal part re-fixtures. Use in isolated FreeCAD 1.0.0 only."""

import math

import FreeCAD as App
import Part
from r14.plan import require
from s1 import seat_axes

V = App.Vector


def local(mark, shape):
    """A and B each have a fresh outer-face datum in a 670 × 500 frame."""
    require(mark in seat_axes.PARTS, "Unexpected former")
    work = shape.copy()
    work.translate(V(-500, -1335, -1450) if mark == "A" else V(0, -1335, -1350))
    work.rotate(V(), V(0, 0, 1), -90)
    if mark == "B":
        work.rotate(V(), V(1, 0, 0), 180)
    bounds = work.BoundBox
    require(abs(bounds.ZMax) < 1e-6 and abs(bounds.ZMin + 12) < 1e-6, "Wrong former height")
    return work


def _inspect(mark, solid, seated, flush=False):
    """Verify the cylindrical wall and both cone rims at every registered centre."""
    require(solid.isValid() and len(solid.Solids) == 1, "Invalid former geometry")
    walls = []
    cones = []
    for face in solid.Faces:
        surf = face.Surface
        if isinstance(surf, Part.Cylinder) and abs(surf.Radius - 1.75) < 1e-6:
            walls.append(face)
        if isinstance(surf, Part.Cone):
            cones.append(face)
    count = 12 if flush else 14
    require(len(walls) == count and len(cones) == (count if seated else 0), "Former bore count")
    for x, y in seat_axes.points(mark, flush):

        def centred(faces, x=x, y=y):
            matches = [
                f
                for f in faces
                if math.hypot(f.Surface.Center.x - x, f.Surface.Center.y - y) < 1e-6
            ]
            require(len(matches) == 1, f"{mark} bore registration at ({x}, {y})")
            return matches[0]

        wall = centred(walls)
        require(
            abs(wall.BoundBox.ZMin + 12) < 1e-6
            and abs(wall.BoundBox.ZMax + (1.35 if seated else 0)) < 1e-6
            and abs(wall.ParameterRange[1] - wall.ParameterRange[0] - math.tau) < 1e-6,
            "Incorrect through clearance",
        )
        if seated:
            cone = centred(cones)
            # OCCT can split the lower circular intersection into B-splines.
            # Measure both limiting circles on the underlying conical surface.
            u, v, a, b = cone.ParameterRange
            rims = []
            centre = cone.Surface.Center
            for height in (a, b):
                p = cone.valueAt(u, height)
                rims.append((math.hypot(p.x - centre.x, p.y - centre.y), p.z))
            rims.sort()
            require(
                abs(v - u - math.tau) < 1e-6
                and math.dist(rims[0], (1.75, -1.35)) < 1e-6
                and math.dist(rims[1], (3.1, 0)) < 1e-6
                and abs(abs(cone.Surface.SemiAngle) - math.pi / 4) < 1e-6,
                "Incorrect former countersink",
            )


def blank(mark, target, flush=False):
    """Fill only the seats. Retain all Ø3.5 through holes and the S1 profiles."""
    _inspect(mark, target, True, flush)
    plugs, bores = [], []
    for x, y in seat_axes.points(mark, flush):
        plugs.append(Part.makeCylinder(3.2, 2, V(x, y, -2)))
        bores.append(Part.makeCylinder(1.75, 14, V(x, y, -13)))
    raw = target.fuse(Part.makeCompound(plugs)).cut(Part.makeCompound(bores)).removeSplitter()
    _inspect(mark, raw, False, flush)
    require(abs(raw.Volume - target.Volume - seat_axes.removed(flush)) < 1e-4, "Former blank volume")
    return raw.Solids[0]


def simulate(mark, stock, commands, flush=False):
    """Subtract the T4 tip sweep ending at the actual G81 depth, flat Ø2 to Ø8."""
    cuts = seat_axes.validate(mark, commands, flush)
    cutters = [Part.makeCone(1, 4, 3, V(row["X"], row["Y"], row["Z"])) for row in cuts]
    result = stock.cut(Part.makeCompound(cutters)).removeSplitter()
    _inspect(mark, result, True, flush)
    require(abs(stock.Volume - result.Volume - seat_axes.removed(flush)) < 1e-4, "Former seat volume")
    return result.Solids[0]


def difference(actual, target, mark, commands, flush=False):
    """Guard against near-coincident OCCT surfaces in six-decimal saved paths."""
    for s in (actual, target):
        require(s.isValid() and len(s.Solids) == 1 and s.Volume > 0, "Invalid former")
    signed = actual.Volume - target.Volume
    require(abs(signed) < 1e-4, "Former volume mismatch")
    require(
        (actual.Solids[0].CenterOfMass - target.Solids[0].CenterOfMass).Length < 1e-5,
        "Former centre mismatch",
    )
    # At sub-micrometre offsets a direct Boolean can return the entire solid.
    # Bound the displacement analytically in addition to the geometric comparison.
    bound = seat_axes.displacement_bound(mark, commands, flush)
    tolerance = 1e-6
    residual = abs(actual.cut(target, tolerance).Volume) + abs(target.cut(actual, tolerance).Volume)
    require(residual + bound < 1e-4, "Former symmetric difference")
    return {
        "signed_delta_mm3": signed,
        "boolean_tolerance_mm": tolerance,
        "boolean_residual_mm3": residual,
        "displacement_bound_mm3": bound,
        "max_difference_mm3": residual + bound,
    }
