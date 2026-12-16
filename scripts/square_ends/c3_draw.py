"""Compare C3 rear tongue and former profiles from two c3_plan.py surveys.

python -B c3_draw.py current.json candidate.json C3.svg
Requires draw.py in the same directory for shared SVG typography.
"""

import itertools
import json
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from draw import (
    AMBER,
    BOARD,
    EDGE,
    GREEN,
    INK,
    LINE,
    MATE,
    MUTED,
    PAPER,
    PARENT,
    RED,
    S1,
    Page,
    n,
    need,
    polyline,
)

SCALE = 33
LAYERS = (("Upper", 1450, 36, 23), ("Lower", 1350, 60, 47))
EPS = 1e-5
AXIS = [0.01596695514965235, 0.9998725200460552]
ORIGIN = [2195.0319339102994, 13.999745040091938]


def end(vertices, width):
    need(vertices[0] == vertices[-1], "Open section")
    candidates = [
        sorted((a, b))
        for a, b in itertools.pairwise(vertices)
        if abs(abs(b[0] - a[0]) - width) < EPS
    ]
    # The outer edge at the clipping boundary also spans the tongue.
    return min(candidates, key=lambda e: e[0][1])


def profile(data, layer, z, old_y, stop, proposed):
    group = data["layers"][layer]
    need(group["z"] == z and set(group["parts"]) == {"A", "B"}, "Layer inventory")
    output = []
    for i, side in enumerate("AB"):
        outlines = group["parts"][side]
        tongue = end(outlines["cheek"], 12)
        seat = end(outlines["former"], 12.012)
        for u, (x, y), (a, b) in zip((-12 + i * 12, i * 12), tongue, seat, strict=True):
            need(abs(x - u) < EPS and abs(a - 1.001 * u) < EPS, "Width or register")
            if proposed:
                need(
                    abs(y - stop) < EPS and abs(b - (stop - 0.012)) < EPS,
                    "Proposed right angle or shoulder",
                )
            else:
                for X, Y, datum in [(x, y, old_y), (a, b, old_y - 0.012)]:
                    need(
                        abs(ORIGIN[1] - AXIS[0] * X + AXIS[1] * Y - datum) < EPS,
                        "Existing seat",
                    )
        output.append(tongue)
    need(math.dist(output[0][1], output[1][0]) < EPS, "Shared edge")
    return [*output[0], output[1][-1]]


def detail(p, data, level, left, top, proposed):
    layer, z, world_y, stop = level
    endpoints = profile(data, layer, z, world_y, stop, proposed)
    angle = math.degrees(math.atan2(endpoints[-1][1] - endpoints[0][1], 24))
    accent = GREEN if proposed else RED
    tag = ("proposed-" if proposed else "current-") + layer
    p.text(left, top - 24, f"{layer}  ·  Z {z}", 27, True)
    msg = "90° to both cheeks" if proposed else f"{angle:.3f}° off square"
    p.text(left + 916, top - 24, msg, 27, True, accent, "end")

    def pos(point):
        x, y = point
        return (left + 458 + SCALE * x, top + 192 - SCALE * (y - stop))

    def outline(ring):
        # Do not stroke a retraced segment when two edges of coplanar
        # faces coincide at SVG output precision. Measurements above
        # always use the unrounded native vertices.
        pts = []
        for x, y in map(pos, ring):
            xy = round(x, 3), round(y, 3)
            if len(pts) > 1 and xy == pts[-2]:
                pts.pop()
            else:
                pts.append(xy)
        return polyline(pts) + "Z"

    p.parts.append(f'<g id="{tag}"><clipPath id="clip-{tag}">')
    p.rect(left, top, 916, 420, PAPER)
    p.parts.append(f'</clipPath><g clip-path="url(#clip-{tag})">')
    for side, color in (("A", S1), ("B", MATE)):
        for role, fill, stroke in [("former", BOARD, AMBER), ("cheek", color, EDGE)]:
            ring = data["layers"][layer]["parts"][side][role]
            p.path(
                outline(ring),
                stroke,
                1.6,
                fill,
                f'data-section="C3{side}-{role}"',
            )
    p.parts.append("</g>")
    p.rect(left, top, 916, 420, stroke=LINE)
    for i, (site, number) in enumerate((("C3A", "02D-10"), ("C3B", "02D-11"))):
        x = left + 458 + SCALE * (-6 + 12 * i)
        p.text(x, top + 76, site, 33, True, INK, "middle")
        p.text(x, top + 115, number, 24, False, MUTED, "middle")
    spots = list(map(pos, endpoints))
    if proposed:
        for (x, y), sign in ((spots[0], 1), (spots[2], -1)):
            p.line([(x, y - 29), (x + sign * 29, y - 29), (x + sign * 29, y)], GREEN, 3)
    else:
        p.line(
            [(spots[0][0], spots[1][1]), (spots[2][0], spots[1][1])],
            INK,
            2,
            attrs='stroke-dasharray="10 8"',
        )
    p.line(spots, accent, 4, attrs='data-profile="' + tag + '"')
    for (x, y), (u, v), shift in zip(spots, endpoints, (82, 0, -82), strict=True):
        tx = x + shift
        p.line([(x, y), (tx, top + 292), (tx, top + 313)], INK, 2)
        p.parts.append(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="5.6" fill="{accent}" stroke="{PAPER}" stroke-width="2"/>'
        )
        p.rect(tx - 75, top + 313, 150, 60, PAPER, "none", 5)
        p.text(tx, top + 353, f"{v:.3f}", 27, True, accent, "middle")
    p.parts.append("</g>")


def draw(first, second):
    need(
        first["sha256"] == PARENT
        and re.fullmatch("[a-f0-9]{64}", second["sha256"])
        and first["sha256"] != second["sha256"],
        "Assembly identity",
    )
    for data in (first, second):
        need(data["origin"] == ORIGIN and data["axis"] == AXIS, "C3 local frame")
    p = Page(first, second)
    p.parts[1] = "<title>Maryport · C3 rear tongues · Local plan comparison</title>"
    p.parts[2] = (
        "<desc>Rear corners of the upper and lower C3 joints. Both drawings are rotated with the cheek axis vertical. Assembly SHA-256 values are "
        + first["sha256"]
        + " and "
        + second["sha256"]
        + ".</desc>"
    )
    p.rect(0, 0, 2000, 1480, PAPER)
    p.text(56, 54, "MARYPORT  ·  MATING CHEEKS  ·  DESIGN REVIEW", 22, True, GREEN)
    p.text(56, 120, "Square rear tongues at C3", 51, True)
    p.text(
        1944,
        62,
        "Plan view   ·   Cheek axis vertical   ·   Dimensions in mm",
        25,
        True,
        INK,
        "end",
    )
    p.text(
        1944,
        112,
        "Setbacks measured along the cheeks from the rear body face",
        25,
        False,
        MUTED,
        "end",
    )
    p.path("M56 151H1944", LINE, 2)
    for proposed, data, left in ((False, first, 56), (True, second, 1028)):
        p.text(
            left,
            211,
            "Proposed assembly" if proposed else "Current assembly",
            34,
            True,
            GREEN if proposed else INK,
        )
        p.text(left + 916, 209, "CAD  " + data["sha256"][:10], 22, False, MUTED, "end")
        for level, top in zip(LAYERS, (294, 810), strict=True):
            detail(p, data, level, left, top, proposed)
    p.text(
        56,
        1297,
        "Both tongues now stop at 23 mm on the upper layer and 47 mm on the lower. Each former follows with a 0.012 mm gap.",
        26,
        True,
        INK,
    )
    p.path("M56 1350H1944", LINE, 2)
    for x, c, label in [(56, S1, "C3A"), (230, MATE, "C3B"), (410, BOARD, "Former")]:
        p.rect(x, 1396, 29, 23, c, "none", 3)
        p.text(x + 42, 1417, label, 23)
    p.line([(620, 1408), (677, 1408)], INK, 2, attrs='stroke-dasharray="10 8"')
    p.text(693, 1417, "Square reference", 23)
    p.text(
        1944,
        1417,
        "Same scale throughout   ·   Gap smaller than line weight",
        23,
        False,
        MUTED,
        "end",
    )
    p.parts.append("</svg>")
    svg = "".join(p.parts)
    root = ET.fromstring(svg)
    for key, count in (("profile", 4), ("section", 16)):
        need(len(root.findall(".//*[@data-" + key + "]")) == count, "Incomplete " + key)
    return svg


if __name__ == "__main__":
    first, second, out = map(Path, sys.argv[1:])
    svg = draw(json.loads(first.read_bytes()), json.loads(second.read_bytes()))
    out.write_text(svg)
