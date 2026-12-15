"""S1 T1 broad-face rework, from new profiled blanks with the lower rebate retained."""

from r14.plan import require

# Right-hand extremities of the R15 parts in assembly X. The stock lies at
# Y0..100, Z−12..0 after turning the front broad face upwards.
END = {"C": 481.59659550805765, "D": 481.5965283922572}
R = 3.175 / 2


def _traces(mark):
    end = END[mark]
    # Two bays per edge. Clear from the open side, then finish both sidewalls
    # all the way to the root. Only the tool endcaps continue past the floor.
    for low, high in ((411.5 - 0.15, end - 56), (end - 44, end - 16)):
        a, b = low + R, high - R
        path = [(a, -2)]
        for i, v in enumerate((1.5, 3, 4.5, 6, 7.5, 9, 12 - R)):
            path.extend(((b, v), (a, v)) if i % 2 else ((a, v), (b, v)))
        path.extend([(b, 12), (b, -2), (a, -2), (a, 12), (a, -2)])
        yield path
        yield [(x, 100 - y) for x, y in path]
    x = end - 2 + R
    yield [(x, -2), (x, 102)]


def commands(mark):
    """FreeCAD Custom operation. All depth entries start outside the material."""
    lines = ["G0 Z18"]
    for n in range(1, 9):
        for path in _traces(mark):
            x, y = path[0]
            lines.extend((f"G0 X{x:.12f} Y{y:g}", f"G1 Z{-1.5 * n:g}"))
            lines.extend(f"G1 X{x:.12f} Y{y:g}" for x, y in path[1:])
            lines.append("G0 Z18")
    return lines


# Independent stations from the two S1 trial joint sections. X is not
# identical on C and D. Do not use the average in either setup.
_STATIONS = {
    "C": (
        412.9375,
        424.009095508058,
        439.184095508058,
        464.009095508058,
        481.184095508058,
    ),
    "D": (
        412.9375,
        424.009028392257,
        439.184028392257,
        464.009028392257,
        481.184028392257,
    ),
}


def validate(mark, commands):
    """Validate every pass, including rapids. Return the actual floor traces.

    The saved Path archive stores six decimal places. Recalculation from
    Custom text restores the full coordinates. Require one convention
    throughout, with no offsets or additional moves.
    """
    require(mark in _STATIONS, "Unexpected S1 web")
    require(len(commands) == 1 + 8 * (4 * 22 + 4), "Missing or extra web face motion")
    rows = iter(commands)
    nominal = _STATIONS[mark]
    a, b, c, d, trim = nominal
    modes = {6, 12}

    def take(code, **expected):
        cmd, fields = next(rows)
        require(
            cmd == code and fields.keys() == expected.keys(), "Web face move or axis"
        )
        for k, value in expected.items():
            if k == "X":
                modes.intersection_update(
                    p for p in (6, 12) if round(value, p) == fields[k]
                )
                require(modes, "Web face X station")
            else:
                require(fields[k] == value, f"Web face {k} station")
        if "X" in fields:
            return fields["X"], fields["Y"]

    take("G0", Z=18)
    for depth in (-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12):
        traces = []
        for left, right in ((a, b), (c, d)):
            for bottom in (True, False):
                outside, root = (-2, 12) if bottom else (102, 88)
                path = [take("G0", X=left, Y=outside)]
                take("G1", Z=depth)
                lanes = (
                    (1.5, 3, 4.5, 6, 7.5, 9, 10.4125)
                    if bottom
                    else (98.5, 97, 95.5, 94, 92.5, 91, 89.5875)
                )
                x = left
                for y in lanes:
                    path.append(take("G1", X=x, Y=y))
                    x = right if x == left else left
                    path.append(take("G1", X=x, Y=y))
                for x, y in (
                    (right, root),
                    (right, outside),
                    (left, outside),
                    (left, root),
                    (left, outside),
                ):
                    path.append(take("G1", X=x, Y=y))
                take("G0", Z=18)
                traces.append(path)
        start = take("G0", X=trim, Y=-2)
        take("G1", Z=depth)
        traces.append([start, take("G1", X=trim, Y=102)])
        take("G0", Z=18)
    return traces


def removed(mark):
    """Independent area of four 12-deep bays, eight half-discs and the trim."""
    from math import pi

    # The upper profile already lacks part of the second bay on the R15 web.
    upper = {"C": 457.4417542620028, "D": 457.44180397795134}[mark]
    outer = END[mark] - 16
    width = outer - 12 - 411.35
    area = 2 * width * 12 - (outer - upper) * 12 + 4 * pi * 1.5875**2 + 76 * 2
    return area * 12


def rounding_bound(delta):
    """Conservative symmetric difference in mm³ from six-place serialisation.

    The first wall at 411.35 is exactly representable on both edges. Each
    of the other six vertical walls shifts at most delta across 12 mm of
    stock. Each attached semicircle gains and loses horizontal strips of
    width at most delta over height R. The trim crosses only 76 mm of stock.
    """
    require(0 <= delta <= 0.0000005, "Unexpected web face quantisation")
    return 12 * (6 * (12 + 2 * 1.5875) + 76) * delta
