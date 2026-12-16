"""Draw the six item 5 review plans with world axes held fixed throughout."""

import json
import sys
import html
import hashlib
from pathlib import Path
from xml.etree import ElementTree as ET

folder = Path(sys.argv[1])
data = json.loads((folder / "outline/plans.json").read_text())
survey = json.loads((folder / "corners/sections.json").read_text())
assert data["cad"] == "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
assert (
    data["survey"]
    == hashlib.sha256((folder / "corners/sections.json").read_bytes()).hexdigest()
    == "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075"
)
out = folder / "ready" / "Drawings"
out.mkdir(exist_ok=True, parents=True)
ink = "#193b49"
muted = "#506a78"
green = "#007862"
rust = "#c45020"
line = "#c7d7d5"
paper = "#fffefa"
cheek = "Module mating cheek"
former = "Perimeter former"
style = {
    cheek: ("#acc9e7", "#385e84"),
    former: ("#f2cd91", "#ac6926"),
    "Half-lapped grid": ("#a1d4ce", "#477d79"),
    "4040 leg": ("#dfe6eb", "#8799a6"),
    "Open collar": ("#80baa7", "#428271"),
    "Square collar": ("#80baa7", "#428271"),
    "Internal gusset": ("#b9ccd6", "#688394"),
}
areas = {"C1": (0, 2005, 1335), "C2": (0, 0, 1335), "C3": (1750, 0, 1000)}
labels = {
    "C1": [(333, 2343), (1000, 3008)],
    "C2": [(333, 1001), (1002, 335)],
    "C3": [(1875, 125), (2625, 875)],
}
stops = {"C1": (40, 69), "C2": (38, 67), "C3": (45, 77)}
parts = {
    "C1": ("06D-03", "06D-04"),
    "C2": ("05D-05", "06D-01"),
    "C3": ("02D-10", "02D-11"),
}


def n(x):
    return str(round(x, 3)).removesuffix(".0")


def xy(p):
    return " ".join(map(n, p))


def t(x, y, s, h=24, w=400, c=ink, a="start", attrs=""):
    return f'<text x="{n(x)}" y="{n(y)}" font-size="{h}" font-weight="{w}" fill="{c}" text-anchor="{a}" {attrs}>{html.escape(s)}</text>'


def linepath(points, stroke, width=2, extra=""):
    d = "L".join(map(xy, points))
    return (
        f'<path d="M{d}" stroke="{stroke}" stroke-width="{width}" fill="none" {extra}/>'
    )


def box(x, y, w, h, c, stroke="none", width=1, extra=""):
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{c}" stroke="{stroke}" stroke-width="{width}" {extra}/>'


def circle(x, y, r, c, stroke, width):
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{c}" stroke="{stroke}" stroke-width="{width}"/>'


def rings(R, proj, fc, sc, sw, extra=""):
    d = "".join("M" + "L".join(xy(proj(u)) for u in r) + "Z" for r in R if r)
    return (
        f'<path fill-rule="evenodd" d="{d}" fill="{fc}" stroke="{sc}" stroke-width="{sw}" {extra}/>'
        if d
        else ""
    )


def head(w, h, name, descr):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Liberation Sans, Arial, sans-serif" stroke-linejoin="round" role="img">
<title>{html.escape(name)}</title><desc>{html.escape(descr)}</desc>
<defs><pattern id="gain" patternUnits="userSpaceOnUse" width="11" height="11"><path d="M-1 1L1 -1M0 11L11 0M10 12L12 10" stroke="#bb531a" stroke-width="2.2"/></pattern></defs>
{box(0, 0, w, h, paper)}{box(0, 0, w, 10, green)}'''


def render(pair, layer, mode, proj, zoom=False):
    values = [data["plans"][pair + side + layer] for side in "AB"]
    result = []
    order = ["context", "current"] if not zoom else ["current"]
    for field in order:
        for v in values:
            for p in v["parts"]:
                role = p["role"]
                if zoom and role not in (former, cheek):
                    continue
                if field == "context" and role in (former, cheek):
                    continue
                contours = (
                    p[field]
                    if mode == "current" or field == "context"
                    else p.get("proposed", p[field])
                )
                fc, sc = style.get(role, ("#c9d7df", "#6b8490"))
                w = 1.95 if zoom else 1.15
                if field == "context" and role in (
                    "Half-lapped grid",
                    "Seam panel",
                    "Wall panel",
                    "Straight front wall",
                ):
                    fc, sc = (
                        ("#bce0db", "#78a8a3")
                        if role == "Half-lapped grid"
                        else ("#d7e1e7", "#879da9")
                    )
                if contours:
                    result.append(
                        rings(
                            contours,
                            proj,
                            fc,
                            sc,
                            w,
                            'data-source="'
                            + p["name"]
                            + '" data-plane="'
                            + field
                            + '"',
                        )
                    )
    if zoom:
        for v in values:
            if mode != "current":
                result.append(
                    rings(
                        [v["fill"]],
                        proj,
                        "url(#gain)",
                        "none",
                        0,
                        'data-change="extension"',
                    )
                )
            result.append(
                linepath(
                    [proj(u) for u in v["old"]],
                    rust if mode == "current" else "#9c4b21",
                    5 if mode == "current" else 2.8,
                    'data-edge="existing"'
                    + (' stroke-dasharray="7 5"' if mode != "current" else ""),
                )
            )
            if mode != "current":
                result.append(
                    linepath(
                        [proj(u) for u in v["new"]], green, 5, 'data-edge="square"'
                    )
                )
        if mode != "current":
            start = values[0]["new"][0]
            along = survey["frames"][pair]["along"]
            for v in values:
                end = v["new"][1]
                corner = [
                    [
                        start[i] + (end[i] - start[i]) * j / 12 - along[i] * k
                        for i in [0, 1]
                    ]
                    for j, k in [(0, 2.6), (2.6, 2.6), (2.6, 0)]
                ]
                result.append(linepath(list(map(proj, corner)), green, 3))
    return "".join(result)


def overview(pair, layer, x, y, size, small=False):
    x0, y0, length = areas[pair]
    s = size / length

    def proj(p):
        return (x + (p[0] - x0) * s, y + size - (p[1] - y0) * s)

    a = [
        f'<g id="plan-{pair}-{layer}" data-view="proposed">',
        render(pair, layer, "proposed", proj),
    ]
    for side, l in zip("AB", labels[pair]):
        lx, ly = proj(l)
        a.append(
            t(
                lx,
                ly + (8 if small else 12),
                pair + side,
                26 if small else 36,
                700,
                ink,
                "middle",
            )
        )
    joint = data["plans"][pair + "A" + layer]["new"][0]
    cx, cy = proj(joint)
    r = 25 if small else 38
    dx = -1 if pair == "C3" else 1
    dy = 1 if pair == "C1" else -1
    lx, ly = cx + dx * size * 0.185, cy + dy * size * 0.185
    endx = lx + dx * (35 if small else 53)
    a.extend(
        [
            circle(cx, cy, r, "none", paper, 8),
            circle(cx, cy, r, "none", green, 4),
            linepath(
                [(cx + dx * r / 2**0.5, cy + dy * r / 2**0.5), (lx, ly), (endx, ly)],
                green,
                2.5,
            ),
            t(
                endx + dx * 10,
                ly + 8,
                "Joint",
                22 if small else 27,
                700,
                green,
                "start" if dx == 1 else "end",
            ),
        ]
    )
    if not small:
        bx = x + size - 164 if pair != "C3" else x + 5
        by = y + size - 16 if pair == "C1" else y + 12
        if pair != "C1":
            by += 20
        a.append(
            box(bx, by, 200 * s, 6, ink) + box(bx + 100 * s, by, 100 * s, 6, "#9fb5b8")
        )
        a.append(t(bx + 100 * s, by - 11, "200 mm", 20, 400, muted, "middle"))
    a.append("</g>")
    return "".join(a)


def detail(pair, layer, mode, x, y, w, h, scale, small=False):
    id_ = pair + "-" + layer + "-" + mode
    center = data["plans"][pair + "A" + layer]["new"][0]
    along = survey["frames"][pair]["along"]
    vert = pair == "C3"

    def proj(p):
        return (
            x + w / 2 + (p[0] - center[0] - along[0] * 7) * scale,
            y + h / 2 - (p[1] - center[1] - along[1] * 7) * scale,
        )

    a = [
        f'<g id="{id_}" data-view="{mode}"><clipPath id="clip-{id_}">{box(x, y, w, h, "white")}</clipPath>',
        box(x, y, w, h, "#f6f8f6"),
        f'<g clip-path="url(#clip-{id_})">',
        render(pair, layer, mode, proj, True),
        "</g>",
        box(x, y, w, h, "none", line, 2),
    ]
    for i, side in enumerate("AB"):
        direction = survey["frames"][pair]["towards_A"][:2]
        sign = 1 if side == "A" else -1
        point = [
            center[k] - along[k] * (14 if not small else 7) + sign * 6 * direction[k]
            for k in (0, 1)
        ]
        px, py = proj(point)
        if small:
            a.append(t(px, py + 7, pair + side, 18, 700, ink, "middle"))
        elif vert:
            a.append(t(px, py - 7, pair + side, 25, 700, ink, "middle"))
            a.append(t(px, py + 23, parts[pair][i], 20, 400, ink, "middle"))
        else:
            a.append(
                t(
                    x + 31,
                    py + 8,
                    pair + side + "   ·   " + parts[pair][i],
                    26,
                    700,
                    ink,
                )
            )
    a.append("</g>")
    return "".join(a)


def legend(x, y):
    result = []
    for dx, label, fill, stroke in [
        (0, "Mating cheek", "#acc9e7", "#385e84"),
        (251, "Former", "#f2cd91", "#ac6926"),
        (456, "Web", "#a1d4ce", "#477d79"),
        (610, "Frame and supports", "#c9d7df", "#6b8490"),
        (964, "Existing end", rust, rust),
        (1206, "Square end", green, green),
        (1436, "Extra former stock", "url(#gain)", "#ba682a"),
    ]:
        if dx in (964, 1206):
            result.append(linepath([(x + dx, y - 8), (x + dx + 44, y - 8)], stroke, 5))
        else:
            if dx == 1436:
                result.append(box(x + dx, y - 22, 44, 26, "#f2cd91"))
            result.append(box(x + dx, y - 22, 44, 26, fill, stroke))
        result.append(t(x + dx + 58, y, label, 23, 600))
    return "".join(result)


def make(pair, layer):
    stop = stops[pair][layer == "Lower"]
    z = data["z"][layer]
    title = f"{pair}A and {pair}B  /  {layer.lower()} plan"
    desc = f"Both mating cheeks end square {stop} mm back from the centre face. The former fills the hatched area. Item 5 proposal, viewed from above."
    a = [
        head(1920, 1220, title, desc),
        t(
            56,
            57,
            "MARYPORT   /   CURVED PERIMETERS                                      ",
            19,
            700,
            green,
            attrs='letter-spacing="2"',
        ),
        t(56, 117, "Square cheek ends", 52, 700),
        t(
            1860,
            58,
            "ITEM 5    /    DESIGN REVIEW",
            19,
            700,
            green,
            "end",
            'letter-spacing="2"',
        ),
        t(1860, 112, title, 34, 700, ink, "end"),
        linepath([(56, 145), (1864, 145)], line),
        linepath([(943, 170), (943, 1034)], line),
        t(56, 193, "Proposed module pair", 30, 700),
        t(900, 193, f"Plan at Z {z} mm", 23, 400, muted, "end"),
        overview(pair, layer, 80, 227, 786),
    ]
    if pair != "C3":
        for j, mode in enumerate(("current", "proposed")):
            y = 193 + j * 431
            a.extend(
                [
                    t(
                        990,
                        y,
                        "Current" if j == 0 else "Proposed",
                        30,
                        700,
                        ink if j == 0 else green,
                    ),
                    t(
                        1864,
                        y,
                        "Angled tongue ends"
                        if j == 0
                        else f"Square ends  ·  {stop} mm setback",
                        24,
                        600,
                        muted if j == 0 else green,
                        "end",
                    ),
                    detail(pair, layer, mode, 990, y + 28, 874, 352, 9.8),
                ]
            )
    else:
        for j, mode in enumerate(("current", "proposed")):
            x = 990 + j * 452
            a.extend(
                [
                    t(
                        x,
                        193,
                        "Current" if j == 0 else "Proposed",
                        30,
                        700,
                        ink if j == 0 else green,
                    ),
                    t(
                        x + 422,
                        193,
                        "Angled ends" if j == 0 else f"{stop} mm back",
                        23,
                        500,
                        muted if j == 0 else green,
                        "end",
                    ),
                    detail(pair, layer, mode, x, 221, 422, 783, 9.8),
                ]
            )
    a.extend(
        [
            linepath([(56, 1044), (1864, 1044)], line),
            legend(56, 1095),
            linepath([(56, 1126), (1864, 1126)], line),
            t(
                56,
                1167,
                f"Measure {stop} mm in from the 76 mm centre face along both cheeks. Keep the outside curve.",
                25,
                700,
            ),
            t(
                56,
                1200,
                "All views look down. The frame is shown for context. The 0.012 mm nominal gap is below line weight.",
                22,
                400,
                muted,
            ),
            t(
                1864,
                1199,
                "CAD  5882f45d   /   REVIEW ONLY",
                17,
                700,
                muted,
                "end",
                'letter-spacing="1.3"',
            ),
            "</svg>",
        ]
    )
    return "\n".join(a)


for pair in areas:
    for layer in ("Upper", "Lower"):
        svg = make(pair, layer)
        ET.fromstring(svg)
        (out / (pair + "-" + layer + ".svg")).write_text(svg)


def all_pairs(layer):
    z = data["z"][layer]
    a = [
        head(
            1920,
            1240,
            "Mating cheeks · " + layer.lower() + " plans",
            "All affected module pairs seen from above at the same scale, with the active joint circled. Enlarged comparisons retain the orientation of each plan.",
        ),
        t(
            56,
            56,
            "MARYPORT   /   CURVED PERIMETERS",
            19,
            700,
            green,
            attrs='letter-spacing="2"',
        ),
        t(56, 116, "Square cheek ends", 52, 700),
        t(
            1864,
            57,
            "ITEM 5    /    DESIGN REVIEW",
            19,
            700,
            green,
            "end",
            'letter-spacing="2"',
        ),
        t(1864, 112, f"{layer} plans   /   Z {z} mm", 34, 700, ink, "end"),
        linepath([(56, 145), (1864, 145)], line),
    ]
    for i, pair in enumerate(areas):
        l = 56 + i * 616
        setback = stops[pair][layer == "Lower"]
        scale = areas[pair][2] * 514 / 1335
        delta = (514 - scale) / 2
        if i:
            a.append(linepath([(l - 20, 169), (l - 20, 1080)], line))
        a.extend(
            [
                t(l + 6, 197, pair + "A + " + pair + "B", 33, 700),
                t(l + 567, 196, "  /  ".join(parts[pair]), 25, 500, muted, "end"),
                overview(pair, layer, l + 31 + delta, 224 + delta, scale, True),
                t(l + 6, 795, "Current", 26, 700),
                t(l + 304, 795, "Proposed", 26, 700, green),
                t(l + 568, 795, f"{setback} mm", 24, 700, green, "end"),
                detail(pair, layer, "current", l + 6, 818, 265, 247, 6.2, True),
                detail(pair, layer, "proposed", l + 303, 818, 265, 247, 6.2, True),
            ]
        )
    a.extend(
        [
            linepath([(56, 1094), (1864, 1094)], line),
            legend(56, 1144),
            linepath([(56, 1171), (1864, 1171)], line),
            t(
                56,
                1214,
                "Setbacks run inwards along both cheeks from the 76 mm centre face. The outer curves stay fixed.",
                24,
                600,
            ),
            t(
                1864,
                1212,
                "CAD  5882f45d   /   REVIEW ONLY",
                17,
                700,
                muted,
                "end",
                'letter-spacing="1.3"',
            ),
            "</svg>",
        ]
    )
    return "\n".join(a)


for layer in ("Upper", "Lower"):
    (out / ("All-" + layer + ".svg")).write_text(all_pairs(layer))
