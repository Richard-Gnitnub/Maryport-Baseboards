"""Compare both S1 end panels from two native plan.py surveys.

Usage: python3 -B draw.py CURRENT.json CANDIDATE.json OUTPUT.svg
All four windows use one uniform XY scale, looking down from above.
"""

import html
import json
import math
import re
import sys
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

PARENT = "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"
SURVEY = "a133c0e681c050c58f88adeeea92c4a6e658b6b5eab96fe060e8bb0371f1952a"
# Module, mate ID, S1 ID, mate object, S1 object, seam Y, sign into S1.
JOINTS = [
    ("C1A", "06D-09", "06D-11", "Module_C1AJoinC1_S1_1", "Frame_S1JoinC1_S1", 2005, -1),
    ("C2A", "06D-10", "07D-01", "Module_C2AJoinS1_C2_1", "Frame_S1JoinS1_C2", 1335, 1),
]
EPS = 1e-5
INK = "#183a48"
MUTED = "#476472"
GREEN = "#00715c"
AMBER = "#a87331"
RED = "#a33e20"
LINE = "#b9cecb"
PAPER = "#fffefa"
BOARD = "#f4dfb3"
S1 = "#a7bfd3"
MATE = "#dce7ef"
RIM = "#00715c"
EDGE = "#4e6980"
SCALE = 26.0


def need(ok, why):
    if not ok:
        raise ValueError(why)


def panel_end(data, name, seam, side):
    loops = data["panels"][name]
    vertices = [p for r in loops for p in r]
    edge = []
    for y in (seam, seam + 12 * side):
        xs = [p[0] for p in vertices if abs(p[1] - y) < EPS]
        need(xs, "Missing panel face " + name)
        edge.append((max(xs), y))
    x, u = edge[0][0], edge[1][0]
    # Check all intermediate samples too. A slanted end can be split into
    # more than one segment in the native section.
    for a, b in vertices:
        if a >= min(x, u) - EPS:
            expected = x + (u - x) * (b - seam) / (12 * side)
            need(abs(a - expected) < EPS, "End profile " + name)
    return edge


def measure(reference, data, joint, proposed):
    _, _, mark, mate, panel, y, side = joint
    target, opposite = panel_end(reference, mate, y, -side)
    need(abs(target[0] - opposite[0]) < EPS, "Mate off square")
    need(data["panels"][mate] == reference["panels"][mate], "Moved mate " + mate)
    a, b = panel_end(data, panel, y, side)
    need(math.dist(a, target) < EPS, "Panel registration " + mark)
    dx = abs(b[0] - a[0])
    if proposed:
        need(dx < EPS, "Residual taper " + mark)
    else:
        need(0.71 < dx < 0.72 and a[0] > b[0], "Current taper " + mark)
    for layer in ("Upper", "Lower"):
        rim = data[layer]["S1"]["rim"][0 if side < 0 else -1]
        before = reference[layer]["S1"]["rim"][0 if side < 0 else -1]
        need(math.dist(rim, before) < EPS and abs(rim[1] - y) < EPS, "Rim")
        points = [p for face in data[layer]["S1"]["faces"] for p in face[0]]
        for p in (a, b):
            need(min(math.dist(q, p) for q in points) < EPS, layer + " seat " + mark)
    return a, b, rim, dx


def n(x):
    return str(round(x, 3)).removesuffix(".0")


def polyline(points):
    return "M" + "L".join(n(x) + " " + n(y) for x, y in points)


class Page:
    def __init__(self, before, after):
        self.parts = [
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2000 1480" width="2000" height="1480" font-family="DejaVu Sans,sans-serif" stroke-linejoin="round" stroke-linecap="round">',
            "<title>Maryport · S1 mating ends · Current and proposed</title>",
            "<desc>Plan sections of the two S1 seam panels and their mating cheeks. The right column shows the proposed square ends. All windows share one scale. Assembly SHA-256 values are "
            + before["sha256"]
            + " and "
            + after["sha256"]
            + ".</desc>",
        ]

    def text(self, x, y, msg, size=25, bold=False, color=INK, anchor="start"):
        weight = 700 if bold else 400
        self.parts.append(
            f'<text x="{n(x)}" y="{n(y)}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{html.escape(msg)}</text>'
        )

    def rect(self, x, y, w, h, fill="none", stroke="none", radius=0):
        self.parts.append(
            f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}" stroke="{stroke}" stroke-width="2" rx="{radius}"/>'
        )

    def path(self, d, stroke, width=2, fill="none", attrs=""):
        self.parts.append(
            f'<path d="{d}" fill="{fill}" fill-rule="evenodd" stroke="{stroke}" stroke-width="{width}" {attrs}/>'
        )

    def line(self, points, *args, **kwargs):
        self.path(polyline(points), *args, **kwargs)

    def detail(self, current, data, joint, proposed, top, left):
        module, mate_id, mark, mate, panel, y, side = joint
        a, b, rim, dx = measure(current, data, joint, proposed)
        angle = math.degrees(math.atan2(dx, 12))
        sign = -side
        target = left + 494
        seam = top + (104 if sign > 0 else 376)
        center = seam + 156 * sign
        tag = ("proposal-" if proposed else "current-") + mark
        accent = GREEN if proposed else RED

        def pos(point):
            return target + (point[0] - a[0]) * SCALE, seam + (y - point[1]) * SCALE

        def area(loops):
            return "".join(polyline(map(pos, ring)) + "Z" for ring in loops)

        self.rect(left, top, 916, 480, "#f6f8f6")
        self.parts.append(f'<clipPath id="clip-{tag}">')
        self.rect(left, top, 916, 480, "white")
        self.parts.append(f'</clipPath><g id="{tag}" clip-path="url(#clip-{tag})">')
        for site in (module, "S1"):
            for loops in data["Upper"][site]["faces"]:
                self.path(area(loops), AMBER, 1.8, BOARD, f'data-former="{site}"')
            self.line(
                map(pos, data["Upper"][site]["rim"]), RIM, 5, attrs=f'data-rim="{site}"'
            )
        for key, color in ((mate, MATE), (panel, S1)):
            self.path(
                area(data["panels"][key]), EDGE, 2.5, color, f'data-panel="{key}"'
            )

        # Actual profile. The dashed vertical on the left is perpendicular
        # to the retained joint and marks the proposed end position.
        u, v = pos(b)
        if proposed:
            for stop, direction in ((seam, sign), (v, -sign)):
                self.line(
                    [
                        (target - 36, stop),
                        (target - 36, stop + 36 * direction),
                        (target, stop + 36 * direction),
                    ],
                    GREEN,
                    3,
                )
        else:
            self.line(
                [(target, seam), (target, v)], RED, 2.5, attrs='stroke-dasharray="9 8"'
            )
        self.line([pos(a), pos(b)], accent, 6, attrs=f'data-end="{mark}"')
        self.parts.append("</g>")
        self.rect(left, top, 916, 480, stroke=LINE)

        # Actual 12 mm section on the S1 side.
        dim = left + 337
        for sy, step in ((seam, sign), (v, -sign)):
            self.line([(dim, sy), (dim, center - step * 25)], INK, 2)
            self.line(
                [
                    (dim - 7, sy + 19 * step),
                    (dim, sy + 2 * step),
                    (dim + 7, sy + 19 * step),
                ],
                INK,
                1.5,
                INK,
            )
        self.text(dim, center + 9, "12 mm", 24, True, INK, "middle")

        # Former projection at the common joint plane.
        tip = pos(rim)[0]
        self.line([(target, seam), (tip, seam)], INK, 2)
        for q in (target, tip):
            self.line([(q - 7, seam + 8), (q + 7, seam - 8)], INK, 2.8)
        self.text(
            (target + tip) / 2,
            seam + (-17 if sign > 0 else 35),
            f"{rim[0] - a[0]:.2f}",
            24,
            True,
            INK,
            "middle",
        )

        self.text(left + 33, center - 8, "S1", 41, True)
        self.text(left + 34, center + 36, mark, 29, True)
        mate_y = seam - 50 * sign
        self.text(left + 34, mate_y + 10, module, 29, True)
        self.text(left + 144, mate_y + 10, mate_id, 26, False, MUTED)

        # Callout references the measured end, half way across the thickness.
        q = (target + u) / 2
        self.line([(q, center), (left + 651, center)], PAPER, 7)
        self.line([(q, center), (left + 651, center)], accent, 2.5)
        self.parts.append(
            f'<circle cx="{n(q)}" cy="{n(center)}" r="6" stroke="{PAPER}" stroke-width="2" fill="{accent}"/>'
        )
        ax = left + 776
        self.text(
            ax,
            center - 23,
            "90°" if proposed else f"{angle:.3f}°",
            40,
            True,
            accent,
            "middle",
        )
        self.text(
            ax,
            center + 17,
            "Square end" if proposed else "Off square",
            25,
            True,
            accent,
            "middle",
        )
        self.text(
            ax,
            center + 63,
            "No taper" if proposed else f"{dx:.3f} mm taper",
            24,
            False,
            MUTED,
            "middle",
        )


def draw(before, after):
    digest = sha256(
        json.dumps(before, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    need(before["sha256"] == PARENT and digest == SURVEY, "Unrecognised item 6 plan")
    need(
        re.fullmatch("[a-f0-9]{64}", after["sha256"]) and after["sha256"] != PARENT,
        "New native assembly required",
    )
    p = Page(before, after)
    p.rect(0, 0, 2000, 1480, PAPER)
    p.text(56, 54, "MARYPORT  ·  WESTERN PERIMETER  ·  DESIGN REVIEW", 22, True, GREEN)
    p.text(56, 120, "Square ends at both S1 joints", 51, True)
    p.text(
        1944,
        62,
        "Plan view   ·   North up   ·   Dimensions in mm",
        25,
        True,
        INK,
        "end",
    )
    p.text(
        1944,
        112,
        "Panels at Z 1425   ·   Upper formers at Z 1450",
        25,
        False,
        MUTED,
        "end",
    )
    p.path("M56 151H1944", LINE, 2)
    for proposed, data, left in ((False, before, 56), (True, after, 1028)):
        p.text(
            left,
            211,
            "Proposed assembly" if proposed else "Current assembly",
            34,
            True,
            GREEN if proposed else INK,
        )
        p.text(left + 916, 209, "CAD  " + data["sha256"][:10], 22, False, MUTED, "end")
        for top, joint in zip((241, 765), JOINTS, strict=True):
            p.detail(before, data, joint, proposed, top, left)
    p.text(
        56,
        1309,
        "Both S1 panels meet the square ends of their neighbours. The western edge stays 5.01 mm beyond each joint.",
        27,
        True,
        INK,
    )
    p.path("M56 1350H1944", LINE, 2)
    for x, c, label in [
        (56, S1, "S1 panel"),
        (300, MATE, "Mating cheek"),
        (602, BOARD, "Former"),
        (827, RIM, "Western edge"),
    ]:
        p.rect(x, 1396, 29, 23, c, "none", 3)
        p.text(x + 42, 1417, label, 23)
    p.line([(1163, 1408), (1220, 1408)], RED, 3, attrs='stroke-dasharray="8 7"')
    p.text(1236, 1417, "Square reference", 23)
    p.text(1944, 1417, "Same scale in all views", 23, False, MUTED, "end")
    p.parts.append("</svg>")
    svg = "".join(p.parts)
    root = ET.fromstring(svg)
    for key, count in (("panel", 8), ("rim", 8), ("end", 4)):
        need(
            len(root.findall(".//*[@data-" + key + "]")) == count,
            "Incomplete view " + key,
        )
    return svg


if __name__ == "__main__":
    first, second, out = map(Path, sys.argv[1:])
    svg = draw(json.loads(first.read_bytes()), json.loads(second.read_bytes()))
    out.write_text(svg)
