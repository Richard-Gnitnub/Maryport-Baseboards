"""Create the square end western plan review from plan.py's native survey."""

import html
import json
import sys
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

j = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
if j["sha256"] != sha256(Path(sys.argv[3]).read_bytes()).hexdigest():
    raise ValueError("Assembly mismatch")
if len(j["webs"]) != 13 or len(j["panels"]) != 8:
    raise ValueError("Inventory")
ink = "#183a48"
muted = "#476472"
green = "#00715c"
amber = "#ab6d27"
blue = "#305db2"
line = "#bccfcd"
paper = "#fffefa"
board = "#f4dfb3"
teal = "#30877e"
panel = "#9cafc6"
parts = []
add = parts.append


def n(x):
    return str(round(x, 3)).removesuffix(".0")


def text(x, y, s, size=24, weight=400, col=ink, anchor="start"):
    add(
        f'<text x="{n(x)}" y="{n(y)}" font-size="{size}" font-weight="{weight}" fill="{col}" text-anchor="{anchor}">{html.escape(s)}</text>'
    )


def rect(x, y, w, h, fill="none", stroke="none", radius=0):
    add(
        f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}" stroke="{stroke}" stroke-width="1.8" rx="{radius}"/>'
    )


def dot(x, y, r, fill=green, stroke=paper):
    add(
        f'<circle cx="{n(x)}" cy="{n(y)}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    )


def path(d, stroke, w, fill="none", attrs=""):
    add(
        f'<path d="{d}" fill="{fill}" fill-rule="evenodd" stroke="{stroke}" stroke-width="{w}" {attrs}/>'
    )


def run(points):
    return "M" + "L".join(n(x) + " " + n(y) for x, y in points)


def view(tag, x, y, width, height, scale, mid_x, mid_y, layer, detail=False):
    def p(pt):
        return x + width / 2 + (pt[0] - mid_x) * scale, y + height / 2 + (
            mid_y - pt[1]
        ) * scale

    def d(seq):
        return run(map(p, seq))

    def area(rings):
        return "".join(d(r) + "Z" for r in rings)

    rect(x, y, width, height, "#f6f8f6")
    add(f'<clipPath id="clip-{tag}">')
    rect(x, y, width, height, "white")
    add(f'</clipPath><g id="{tag}" clip-path="url(#clip-{tag})">')
    for name, site in j[layer].items():
        for i, loops in enumerate(site["faces"]):
            path(
                area(loops),
                amber,
                1.5 if detail else 0.8,
                board,
                f'data-part="{name}-{i}"',
            )
    for name, rings in j["panels"].items():
        path(
            area(rings),
            "#526c89",
            1.9 if detail else 0.75,
            panel,
            f'fill-opacity="1" data-panel="{name}"',
        )
    for k, ((a, b), (c, e)) in j["webs"].items():
        path(
            area([[(a, b), (c, b), (c, e), (a, e)]]),
            teal,
            1.5 if detail else 0.8,
            "#60b8ac",
            f'fill-opacity="0.72" data-web="{k}"',
        )
    if not detail:
        path(d(j["siding"]), blue, 3.4, attrs='stroke-dasharray="10 5"')
        dot(*p(j["siding"][-1]), 5.5, blue)
    for name, site in j[layer].items():
        path(d(site["rim"]), green, 5.2 if detail else 5, attrs=f'data-rim="{name}"')
    add("</g>")
    rect(x, y, width, height, "none", line)
    return p


add(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2000 1480" width="2000" height="1480" font-family="DejaVu Sans,sans-serif" stroke-linejoin="round" stroke-linecap="round">'
)
add(
    "<title>Maryport · Western perimeter · Proposed assembly</title><desc>Both former layers viewed from above. Three details dimension the distance from each panel end to the revised edge. Source SHA-256 "
    + j["sha256"]
    + "</desc>"
)
rect(0, 0, 2000, 1480, paper)
text(56, 54, "MARYPORT  ·  SQUARE ENDS  ·  DESIGN REVIEW", 22, 700, green)
text(56, 119, "Western perimeter", 55, 700)
text(1944, 64, "Plan view   ·   North up   ·   Dimensions in mm", 25, 600, ink, "end")
text(
    1944,
    112,
    "R 5,280 through S1   ·   100 mm inside the siding arc",
    26,
    500,
    muted,
    "end",
)
path("M56 151H1944", line, 2)
for i, (x, layer, z) in enumerate([(56, "Upper", 1450), (572, "Lower", 1350)]):
    text(x, 205, layer + " formers", 30, 700)
    text(x + 478, 204, f"Z {z}", 23, 600, muted, "end")
    p = view(layer, x, 231, 478, 1118, 0.326, 667.5, 1670, layer)
    for site, y in [
        ("C1B", 3160),
        ("C1A", 2540),
        ("S1", 1620),
        ("C2A", 925),
        ("C2B", 170),
    ]:
        a, b = p((1070, y))
        text(a, b, site, 24, 700, ink, "middle")
    for letter, site in [("A", "C1B"), ("B", "C1A"), ("C", "C2A")]:
        a, b = p(j[layer][site]["rim"][-1])
        path(run([(a + 3, b), (a + 72, b)]), green, 2)
        dot(a + 80, b, 17)
        text(a + 80, b + 7, letter, 20, 700, paper, "middle")
for idx, (name, caption, site, part, mag, shift) in enumerate(
    [
        ("A", "C1B / C1A", "C1B", "Module_C1AMatingCheek", 3.1, 13),
        ("B", "C1A / S1", "C1A", "Module_C1AJoinC1_S1_1", 9.4, 3),
        ("C", "C2A / C2B", "C2A", "Module_C2AMatingCheek", 4.6, 8),
    ]
):
    x = 1100
    y = 231 + idx * 377
    w = 844
    h = 268
    tip = max(q[0] for r in j["panels"][part] for q in r)
    end, cy = j["Upper"][site]["rim"][-1]
    dot(x + 19, y - 36, 18)
    text(x + 19, y - 29, name, 21, 700, paper, "middle")
    text(x + 55, y - 27, caption, 29, 700)
    text(
        x + w,
        y - 27,
        f"{end - tip:.2f} mm past " + ("panel" if idx == 1 else "cheek"),
        25,
        600,
        green,
        "end",
    )
    p = view("detail-" + name, x, y, w, h, mag, end - shift, cy, "Upper", True)
    a, b = p((tip, cy))
    c, _ = p((end, cy))
    path(run([(a, b), (c, b)]), ink, 2.6)
    for q in (a, c):
        path(run([(q, b - 11), (q, b + 11)]), ink, 2.7)
        dot(q, b, 4.7, ink)
    text(
        x,
        y + h + 36,
        [
            "Square cheek ends remain fixed beneath the upper former.",
            "S1 has square ends. Minimum return width is 4.25 mm.",
            "C2B Web 03 stays on centre. All 13 tips clear the edge by 2 mm.",
        ][idx],
        22,
        400,
        muted,
    )
path("M56 1375H1944", line, 2)
for x, label, c in [
    (56, "Former", board),
    (249, "Web envelope", "#60b8ac"),
    (518, "Panel at Z 1425", panel),
    (817, "Western edge", green),
    (1090, "Siding", blue),
]:
    rect(x, 1409, 26, 20, c, "none", 3)
    text(x + 38, 1428, label, 23, 500)
text(1944, 1428, "Upper details   ·   CAD " + j["sha256"][:10], 22, 500, muted, "end")
add("</svg>")
svg = "".join(parts)
root = ET.fromstring(svg)
if len(root.findall(".//*[@data-rim]")) != 25:
    raise ValueError("Incomplete sweep")
out.write_text(svg)
