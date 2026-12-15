"""Native replay of the S1 end pockets and end trim in the broad-face fixture."""

import itertools

import FreeCAD as App
import Part
from r14.plan import require
from s1 import end_face

V = App.Vector

# Existing lower rebates intersect the new inner fingers. These coordinates
# describe new profile blanks only. No R15 cut component can regain material.
LOWER = {"C": 433.4369455858234, "D": 433.4371120606375}


def solid(shape):
    require(shape.isValid() and len(shape.Solids) == 1, "Invalid S1 web solid")
    return shape.Solids[0]


def blank(mark, local_r15):
    """Retain the full lower rebate stock. All other operations stay intact."""
    source = solid(local_r15)
    end = end_face.END[mark]
    x = LOWER[mark]
    require(abs(source.BoundBox.XMax - end) < 1e-7, "S1 web stock identity")
    rebate = Part.makeBox(end - 16 - x, 12, 12, V(x, 0, -12))
    new = solid(source.fuse(rebate).removeSplitter())
    require(
        abs(new.Volume - source.Volume - rebate.Volume) < 1e-4
        and abs(source.cut(new).Volume) < 1e-4
        and abs(rebate.cut(new).Volume) < 1e-4,
        "Lower stock or retained features changed",
    )
    return new


def simulate(mark, stock, commands):
    """Subtract the union of the five full-depth end-mill sweeps.

    The verifier proves all eight passes coincident in XY. Seven overlapping
    horizontal strokes clear each bay. The two end strokes cover the sidewalls
    and terminate in the semicircular reliefs. All approaches lie in free air.
    """
    *bays, trim = end_face.validate(mark, commands)
    r = 1.5875
    tools = []
    for path in bays:
        left, right = path[-2][0], path[-5][0]
        outside, root = path[0][1], path[-5][1]
        lanes = [y for _, y in path[1:15:2]]
        require(
            abs(lanes[0] - outside) < 2 + r
            and max(abs(a - b) for a, b in itertools.pairwise(lanes)) < 2 * r
            and abs(abs(lanes[-1] - root) - r) < 1e-10,
            "Web pocket coverage",
        )
        bay = Part.makeBox(
            right - left + 2 * r,
            abs(root - outside),
            12,
            V(left - r, min(root, outside), -12),
        )
        for x in (left, right):
            bay = bay.fuse(Part.makeCylinder(r, 12, V(x, root, -12)))
        tools.append(bay.removeSplitter())
    (x, start), (_, stop) = trim
    tools.append(Part.makeBox(2 * r, stop - start, 12, V(x - r, start, -12)))
    return solid(stock.cut(Part.makeCompound(tools)).removeSplitter())


def compare(mark, stock, model, commands):
    """Replay Custom text and actual Path. Report any archive rounding separately.

    OCCT cannot reliably return slivers between nearly coincident surfaces
    less than a nanometre apart. Compare the nominal solid in both directions
    at the original threshold. Bound the archived shape difference directly
    from the verified station changes and check the actual cut volume too.
    """
    from verify_collar_cam import parse_commands

    programmed = list(parse_commands(end_face.commands(mark)))
    nominal = simulate(mark, stock, programmed)
    target = solid(model)
    removed = stock.Volume - nominal.Volume
    residual = abs(nominal.cut(target).Volume) + abs(target.cut(nominal).Volume)
    require(
        abs(removed - end_face.removed(mark)) < 1e-4
        and abs(nominal.Volume - target.Volume) < 1e-4
        and (nominal.CenterOfMass - target.CenterOfMass).Length < 1e-5
        and residual < 1e-4,
        "Web face stock or result",
    )

    actual = simulate(mark, stock, commands)
    delta = max(
        abs(actual_row["X"] - reference["X"])
        for (_, actual_row), (_, reference) in zip(commands, programmed, strict=True)
        if "X" in reference
    )
    bound = end_face.rounding_bound(delta)
    measured = actual.Volume - nominal.Volume
    require(
        abs(measured) <= bound + 1e-7
        and (actual.CenterOfMass - target.CenterOfMass).Length < 1e-5,
        "Web face archive volume",
    )
    return {
        "nominal_residual_mm3": residual,
        "removed_mm3": removed,
        "quantisation_mm": delta,
        "bound_mm3": bound,
        "replay_delta_mm3": measured,
    }
