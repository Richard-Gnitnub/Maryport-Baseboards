"""Editable T1 clearing passes for one original or doubled 06B socket pattern."""

import math

from r14.plan import require, stock
from s1 import sockets


def centres(trial=True):
    """Match original axes to all three DXF sections, then shift in layout coordinates."""
    _, _, _, _, archive = sockets.register()
    frames = stock()
    result = {}
    for key, point in sockets.centres(archive).items():
        result[key + " outer"] = point
        if trial:
            rotation = frames[key.split()[0]]["rigid_transform"]
            result[key + " inner"] = [point[i] - 40 * rotation[i][0] for i in (0, 1)]
    return result


def commands(x, y):
    """One socket. Clear the centre before finishing the two remaining walls.

    The drawing has 12.2 mm between flats. Each R1.5875 dogbone reaches
    (±6.15, ±6.15) on its diagonal. A lateral move to the relief centre
    would nick the two junctions, so enter each relief vertically instead.
    """
    frames = stock()
    lower, upper = (frames[part]["rigid_transform"] for part in sockets.PARTS)
    require(
        lower[0][:2] == upper[0][:2] and lower[1][:2] == upper[1][:2],
        "06B formers need matching sheet rotations",
    )

    def xy(u, v):
        a = x + lower[0][0] * u + lower[0][1] * v
        b = y + lower[1][0] * u + lower[1][1] * v
        return f"X{a:.6f} Y{b:.6f}"

    radius = 3.175 / 2
    h = 6.1 - radius
    corner = 6.15 - radius / math.sqrt(2)
    # Seven open lanes, under 50% stepover. Leave no centre slug.
    raster = []
    for i in range(7):
        v = h * (i - 3) / 3
        u = -h if i % 2 == 0 else h
        raster.extend((xy(u, v), xy(-u, v)))
    raster.extend((xy(h, -h), xy(-h, -h), xy(-h, h)))
    points = [
        xy(i * corner, j * corner) for i, j in ((-1, 1), (1, 1), (1, -1), (-1, -1))
    ]
    lines = ["G0 Z10"]
    for level in range(1, 9):
        z = f"Z{-1.5 * level:g}"
        lines.extend((f"G0 {raster[0]}", f"G1 {z}"))
        lines.extend(f"G1 {position} {z}" for position in raster[1:])
        lines.append("G0 Z10")
        for relief in points:
            lines.extend((f"G0 {relief}", f"G1 {z}", "G0 Z10"))
    return lines
