"""T1 wall finishing on separate registrations. Dimensions in millimetres."""

from math import ceil, hypot

from curves.wall_data import BLANKS, SUPPORTS
from r14.plan import require
from s1.finishing import PARK

R = 3.175 / 2
# X along the wall away from its cheek. Register the inner face on each
# wall. Turn C2B and C3B over in height to keep a right-handed local frame.
STATIONS = {
    "01D-05": ([1335, 2902, 1350], [-1, 0, 0], 1),
    "09C-01": ([1335, 438, 1450], [-1, 0.000023333, 0], -1),
    "06D-05": ([1750, 438, 1350], [1, 0, 0], 1),
    "07D-04": ([2312, 1000, 1450], [-0.000016236, -1, 0], -1),
}
# At each outer / inner Y registration, the three X stations describe the
# retained planar contact faces measured on the pre-change assembly.
LANDS = {
    "09D-02": {
        "Outer": ((0, 506.056405), (21.289211, 507.605018), (50, 509.867303)),
        "Inner": ((0, 497.830108), (27.804168, 495.639260), (50, 494.024699)),
    },
    "02D-02": {
        "Outer": ((0, 509.878200), (25.671964, 507.836144), (50, 506.056469)),
        "Inner": ((0, 494.024403), (25.241557, 495.870906), (50, 497.840296)),
    },
}


def frame(part, stage):
    if part in SUPPORTS:
        low = 2048 if part == "09D-02" else 1242
        outer = stage == "Outer"
        origin = [510, low, 1350] if outer else [494, low + 50, 1350]
        u = [0, 1 if outer else -1, 0]
        sign = 1
    else:
        origin, d, sign = STATIONS[part]
        u = [a / hypot(*d) for a in d]
    return {
        "origin": origin,
        "axes": [u, [0, 0, sign], [sign * u[1], -sign * u[0], 0]],
        "tool": 1,
    }


def raster(x0, x1, y0, y1):
    """Parallel rows and a perimeter pass. Open ends overrun outside the blank."""
    n = ceil((y1 - y0) / 1.5)
    points = []
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        points.extend([(x, y) for x in ((x0, x1) if i % 2 == 0 else (x1, x0))])
    last = points[-1][0]
    other = x0 if last == x1 else x1
    points.extend([(last, y0), (other, y0), (other, y1)])
    return points


def edge(x0, x1):
    path = raster(x0, x1, -2, 12 - R)
    return [path, [(x, 100 - y) for x, y in path]]


def wall_paths(part):
    length = BLANKS[part][2] - 2
    # The two inclined walls have a thin partial-depth land. Leave it and
    # finish the last hundredths at the physical fitting stage.
    skew = part in ("09C-01", "07D-04")
    margin = 0.005 if skew else 0
    traces = edge(57 + R + margin, 83 - R - margin)
    shoulder = raster(-3, 12 - R - margin, -2, 37.5 - R)
    traces.extend([shoulder, [(x, 100 - y) for x, y in shoulder]])
    if part == "01D-05":
        traces.extend(edge(270.234995 + R, 296.434995 - R))
        for x in (222.5, 445):
            traces.append(raster(x - 6.1 + R, x + 6.1 - R, 30.75 + R, 68.25 - R))
    for i in range(1, 9):
        for path in traces:
            yield min(1.5 * i, 11.98 if skew else 12), path
        for x in (-R - margin, length + R + margin):
            yield 1.5 * i, [(x, -2), (x, 102)]


def support_paths(part, stage):
    """Face both sides of the 16 mm blank. Keep the full flat cutter above the slope."""
    lands = LANDS[part][stage]

    def depth(t):
        (a, x), (b, y) = lands[:2] if t <= lands[1][0] else lands[1:]
        level = x + (y - x) * (t - a) / (b - a)
        return (510 - level if stage == "Outer" else level - 494) - 0.02

    for i in range(51):
        bottom = min(depth(max(0, i - R)), depth(min(50, i + R)))
        require(0 < bottom < 4, "Support face height")
        for j in range(1, ceil(bottom / 1.5) + 1):
            yield min(1.5 * j, bottom), [(i, -2), (i, 102)]
    if stage == "Inner":
        a, limit = (10, 9.128073) if part == "09D-02" else (14, 9.128045)
        for j in range(1, 8):
            for path in edge(a + R, a + 26 - R):
                yield min(1.5 * j, limit - 0.000005), path


def moves(part, stage):
    paths = support_paths(part, stage) if part in SUPPORTS else wall_paths(part)
    yield "G0", {"Z": 18}
    for depth, points in paths:
        x, y = points[0]
        yield "G0", {"X": x, "Y": y}
        yield "G1", {"Z": -depth}
        for x, y in points[1:]:
            yield "G1", {"X": x, "Y": y}
        yield "G0", {"Z": 18}


def commands(part, stage):
    return [
        " ".join([k, *[f"{axis}{value:.6f}" for axis, value in p.items()]])
        for k, p in moves(part, stage)
    ]


def traces(part, stage, saved, stop):
    """Validate all machine moves before replaying actual swept centres."""
    require(stop == PARK, "Missing mill stop")
    require(len(saved) == len(commands(part, stage)), "Missing wall profile pass")
    result = []
    for (kind, words), (k, p) in zip(saved, moves(part, stage), strict=True):
        require(
            kind == k
            and words.keys() == p.keys()
            and all(abs(words[key] - val) < 0.000001 for key, val in p.items()),
            "Wall registration or depth",
        )
        if kind == "G0" and "X" in words:
            path = [(words["X"], words["Y"])]
        elif kind == "G1" and "Z" in words:
            result.append((-words["Z"], path))
        elif kind == "G1":
            path.append((words["X"], words["Y"]))
    return result
