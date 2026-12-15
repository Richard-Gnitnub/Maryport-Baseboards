"""MP-GEO-003. Check the two collar plans independently of the SVG generator."""

import json
import math
import re
import sys
import unittest
from copy import deepcopy
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from flush.proof import standard

DOC = ROOT / "docs/square-collar"
MODEL = ROOT / "sources/ParallelWeb/Curves_Assembly.FCStd"
CAD = "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17"
COMPARISON = DOC / "01-Collar-types.svg"
EXPLODED = DOC / "02-Square-collar-exploded.svg"
PARTS = {
    COMPARISON: {"Q": "C1-03", "P": "C1-02"},
    EXPLODED: {"A": "04A-01", "B": "03A-01", "L": "C1-02", "P": "C1-02"},
}
SURVEYS = {
    "reference_sha256": (
        DOC / "supported.json",
        "6e16be895327afe07b25522e6a49035b422dddbc9820c56fc4513c888fc271e2",
    ),
    "sections_sha256": (
        ROOT / "docs/collar-review/sections.json",
        "a111c620c5ec3ec9719cf4a752bb35414deb35a8b77069fc865509bf790d111f",
    ),
    "native_probe_sha256": (
        DOC / "probes.json",
        "a6cd23c3576b48d361805d54865162d68f4ddfb861ff63488836dd30ee953e30",
    ),
}
CENTRES = ((19, 7), (75, 7), (75, 63), (19, 63))
HOLES = [f"plate-hole-{i}" for i in range(len(CENTRES))]
# Drawing standard rounds each projected coordinate to 0.1 px at 3 px/mm.
EPS = 0.05001 / 3
XY = r"[0-9]+(?:\.[0-9]+)?"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def register(sheet, info):
    need(info["source"] == CAD[:8] and info["cad_sha256"] == CAD, "Stale source")
    need(info["parts"] == PARTS[sheet], "Part identity")
    need(
        info["location"]
        == {"C1-02": "Module_C1ACollar02", "C2-04": "Module_C2ACollar04"},
        "Assembly location",
    )
    need(info["manufacturing"] == "BLOCKED", "Release status")
    need(info["commit"] == "24f86166169e90814558cefb0cfa879839ed8d20", "Stale assembly")
    need(
        info["remove"] == ["09D-02", "C1-02 packing", "02D-02", "C2-04 packing"],
        "Support scope",
    )
    for field, (path, identity) in SURVEYS.items():
        need(
            info[field] == identity == sha256(path.read_bytes()).hexdigest(),
            "Survey identity",
        )
    trial = info["proposal_mm"]
    need(
        trial["centre"] == [47, 35]
        and trial["shift"] == [-2.9, 14.9]
        and trial["clearance_web"] == 2.25
        and trial["clearance_cheek"] == 2
        and trial["B_opening"] == 41.2,
        "Trial geometry",
    )


def clearance(probes):
    need(probes["cad"] == CAD and probes["manufacturing"] == "BLOCKED", "Probe source")
    for site, sign in (("C1A", 1), ("C2A", -1)):
        d = probes[site]
        need(d["screened"] == 370 and d["y_sign"] == sign, "Inventory or hand")
        need(d["shift"] == [-2.9, sign * 14.9], "Leg shift")
        need(d["flange_to_web"] == 2.25 and d["flange_to_cheek"] == 2, "Clearance")
        need(
            d["old_B_interference_mm3"] > 5000
            and d["leg_to_B"] == 0.6
            and d["leg_to_sleeve"] == 0.2,
            "Leg fit",
        )
        axes = d["pilot_stations"]
        need(
            len(axes) == 4 and {tuple(a["uv"]) for a in axes} == set(CENTRES),
            "Pilot stations",
        )
        need(
            all(
                a["B_blocks_axis"] is True
                and a["pilot_inside_A"] is True
                and min(a["driver_to_web"], a["driver_to_cheek"], a["driver_to_sleeve"])
                > 1.37
                for a in axes
            ),
            "Access or sequence",
        )
        need(
            sorted(tuple(b["uvz"]) for b in d["leg_bolt_stations"])
            == sorted(
                (x, y, z) for x, y in [(22.8, 35), (47, 59.2)] for z in (1382, 1412)
            ),
            "Leg bolts",
        )


def profile(root, name, origin):
    """Recover visible, untransformed geometry in local mm, including every loop."""
    found = root.findall(f".//*[@id='{name}']")
    need(len(found) == 1, "Missing or duplicate " + name)
    path = found[0]
    need(path.tag == standard.SVG + "path", "Not a path " + name)
    parents = {child: parent for parent in root.iter() for child in parent}
    item = path
    while item is not None:
        need(
            not {"transform", "clip-path", "mask", "style"} & item.attrib.keys()
            and item.tag in {standard.SVG + t for t in ("svg", "g", "path")},
            "Displaced or masked " + name,
        )
        item = parents.get(item)
    d = path.get("d", "").strip()
    need(
        re.fullmatch(rf"(?:M{XY},{XY}(?:L{XY},{XY}){{2,}}Z\s*)+", d),
        "Open path " + name,
    )
    loops = []
    x0, y0 = origin
    for ring in re.findall("M([^Z]+)Z", d):
        vertices = [
            ((float(u) - x0) / 3, (y0 - float(v)) / 3)
            for u, v in re.findall(rf"({XY}),({XY})", ring)
        ]
        if vertices[0] == vertices[-1]:
            vertices.pop()
        loops.append(vertices)
    return loops


def near(a, b):
    return all(abs(u - v) <= EPS for u, v in zip(a, b, strict=True))


def align(vertices, first, second):
    """Allow either winding and any starting vertex. Do not sort edges away."""
    for i, point in enumerate(vertices):
        if near(point, first):
            ring = vertices[i:] + vertices[:i]
            if near(ring[1], second):
                return ring
            if near(ring[-1], second):
                return [ring[0], *reversed(ring[1:])]
    return []


def polygon(name, points, expected):
    ring = align(points, *expected[:2])
    need(
        len(ring) == len(expected)
        and all(near(a, b) for a, b in zip(ring, expected, strict=True)),
        "Shape " + name,
    )


def square(side):
    half = side / 2
    return [
        (47 + i * half, 35 + j * half) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]


def leg():
    # Native C1-02 and C2-04 4040 outer sections away from the ends. A slot on
    # each face has an 8 mm neck, 14 mm recess and 10 mm total depth.
    side = [
        (-20, -20),
        (-4, -20),
        (-4, -16),
        (-7, -16),
        (-7, -10),
        (7, -10),
        (7, -16),
        (4, -16),
        (4, -20),
    ]
    points = []
    for _ in range(4):
        points.extend((47 + x, 35 + y) for x, y in side)
        side = [(-y, x) for x, y in side]
    return points


def bore(points, centre):
    # Radius alone would accept a partial arc, a crossed path or a doubled loop.
    x0, y0 = centre
    angles = []
    for point in points:
        need(
            abs(math.dist(point, centre) - 1.6) <= math.sqrt(2) * EPS,
            "Plate bore radius or centre",
        )
        angles.append(math.atan2(point[1] - y0, point[0] - x0))
    steps = [
        math.remainder(b - a, math.tau)
        for a, b in zip(angles, angles[1:] + angles[:1], strict=True)
    ]
    need(
        len(steps) >= 16
        and all(0 < d * steps[0] and abs(d) < 0.43 for d in steps)
        and abs(abs(sum(steps)) - math.tau) < 1e-6,
        "Plate bore perimeter",
    )


def open_collar(points):
    # Module_C1ACollar03, retained mid-body section. Two open faces and
    # two wings meet through a quarter-circle about (36.1,36.1), radius 14.
    start = [
        (40.1, 0),
        (40.1, 40.1),
        (0, 40.1),
        (0, 70),
        (5, 70),
        (5, 51.1),
        (6, 50.1),
        (36.1, 50.1),
    ]
    finish = [(50.1, 36.1), (50.1, 6), (51.1, 5), (70, 5), (70, 0)]
    ring = align(points, *start[:2])
    need(len(ring) >= len(start) + len(finish), "Open L seat")
    for actual, expected in (
        (ring[: len(start)], start),
        (ring[-len(finish) :], finish),
    ):
        need(
            all(near(a, b) for a, b in zip(actual, expected, strict=True)),
            "Open L wings",
        )
    arc = ring[len(start) - 1 : 1 - len(finish)]
    for x, y in arc:
        need(
            abs(math.hypot(x - 36.1, y - 36.1) - 14) <= math.sqrt(2) * EPS,
            "R14 profile",
        )
    need(
        len(arc) > 2
        and all(x1 < x2 and y1 > y2 for (x1, y1), (x2, y2) in pairwise(arc)),
        "R14 sweep",
    )


def plan(root, sheet):
    origin = (1320, 1087 if sheet == COMPARISON else 595)

    def one(key, at=origin):
        paths = profile(root, key, at)
        need(len(paths) == 1, "Unexpected loop " + key)
        return paths[0]

    shell = profile(root, "square-section", origin)
    need(len(shell) == 2, "Square cavity")
    item = root.find(".//*[@id='square-section']")
    need(item.get("fill-rule") == "evenodd", "Square cavity fill")
    shell.sort(key=lambda ring: max(x for x, _ in ring), reverse=True)
    polygon("outside", shell[0], square(48.4))
    polygon("inside", shell[1], square(40.4))
    polygon("flange", one("square-flange"), square(66))
    polygon("4040", one("leg-section"), leg())
    for name, centre in zip(HOLES, CENTRES, strict=True):
        bore(one(name), centre)
    need(
        {
            node.get("id")
            for node in root.findall(".//*[@id]")
            if node.get("id").startswith("plate-hole-")
        }
        == set(HOLES),
        "Plate hole inventory",
    )
    # The flange occupies v = 2..68. Check the measured limits on both sides.
    polygon("cheek", one("cheek-section"), [(0, -12), (82, -12), (82, 0), (0, 0)])
    polygon(
        "web",
        one("web-section"),
        [(17.871927, 70.25), (29.871927, 70.25), (29.871927, 81), (17.871927, 81)],
    )
    if sheet == COMPARISON:
        open_collar(one("l-section", (1345, 571)))


def joint(root):
    """The cut uses 2.73 px/mm. Invert the section, independently of plan."""

    def block(key, x0, x1, z0, z1):
        loops = profile(root, key, (1315, 1086))
        need(len(loops) == 1, "Section outline")
        polygon(
            key,
            loops[0],
            [
                (x * 2.73 / 3, y * 2.73 / 3)
                for x, y in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))
            ],
        )

    block("A-section", 0, 84, 76, 88)
    block("B-front", 0, 14.4, -12, 0)
    block("B-back", 55.6, 84, -12, 0)
    block("section-leg", 15, 55, -17, 76)
    block("sleeve-0", 10.8, 14.8, 0, 72)
    block("sleeve-1", 55.2, 59.2, 0, 72)
    block("flange-0", 2, 14.8, 72, 76)
    block("flange-1", 55.2, 68, 72, 76)
    for z in (20, 50):
        block(f"clearance-{z}", 55.2, 59.2, z - 3.1, z + 3.1)
    # B must also display the same real through opening in the exploded view.
    need(len(profile(root, "stock-A", (0, 0))) == 2, "Upper stock")
    stock = profile(root, "stock-B", (0, 0))
    need(
        len(stock) == 3
        and root.find(".//*[@id='stock-B']").get("fill-rule") == "evenodd",
        "Lower stock",
    )
    rim = profile(root, "leg-opening", (0, 0))
    need(rim == [stock[-1]], "Through opening")
    corners = []
    for u, v in ((-20.6, -20.6), (20.6, -20.6), (20.6, 20.6), (-20.6, 20.6)):
        x = u * math.cos(0.605) + v * math.sin(0.605)
        y = v * math.cos(0.605) - u * math.sin(0.605)
        corners.append(((591 - 3.54 * x) / 3, -(795 + 3.54 * 0.335 * y) / 3))
    polygon("B opening", rim[0], corners)


def move_x(root, name, offset_mm, *, face=None):
    """Damage path coordinates only. Leave labels, metadata and other parts alone."""
    damaged = deepcopy(root)
    item = damaged.find(f".//*[@id='{name}']")

    def shift(match):
        x = float(match[0])
        return (
            str(x + 3 * offset_mm)
            if face is None or abs(x - face) < 0.0001
            else match[0]
        )

    item.set("d", re.sub(rf"{XY}(?=,)", shift, item.get("d")))
    return damaged


class SquareCollars(unittest.TestCase):
    def test_present(self):
        self.assertEqual(sha256(MODEL.read_bytes()).hexdigest(), CAD)
        clearance(json.loads((DOC / "probes.json").read_bytes()))
        joint(ET.parse(EXPLODED).getroot())
        for sheet in PARTS:
            with self.subTest(sheet=sheet.name):
                standard.verify(sheet)
                info = json.loads(sheet.with_suffix(".json").read_bytes())
                register(sheet, info)
                raw = sheet.read_bytes()
                standard.drawing(raw, info)
                plan(ET.fromstring(raw), sheet)

    def test_missing(self):
        probes = json.loads((DOC / "probes.json").read_bytes())
        probes["C2A"]["pilot_stations"].pop()
        with self.assertRaisesRegex(ValueError, "Pilot stations"):
            clearance(probes)
        for key in ("B-front", "leg-opening", "sleeve-0", "flange-1", "clearance-20"):
            root = ET.parse(EXPLODED).getroot()
            root.find(f".//*[@id='{key}']").set("id", "missing")
            with self.assertRaisesRegex(ValueError, "Missing or duplicate"):
                joint(root)
        for sheet in PARTS:
            names = [
                "square-section",
                "square-flange",
                "leg-section",
                "web-section",
                "cheek-section",
                *HOLES,
            ]
            if sheet == COMPARISON:
                names.append("l-section")
            for name in names:
                with self.subTest(sheet=sheet.name, missing=name):
                    root = ET.parse(sheet).getroot()
                    child = root.find(f".//*[@id='{name}']")
                    parent = next(node for node in root.iter() if child in node)
                    parent.remove(child)
                    with self.assertRaisesRegex(
                        ValueError, "Missing or duplicate " + name
                    ):
                        plan(root, sheet)
            root = ET.parse(sheet).getroot()
            shell = root.find(".//*[@id='square-section']")
            shell.set("d", shell.get("d").split("Z")[0] + "Z")
            with self.assertRaisesRegex(ValueError, "Square cavity"):
                plan(root, sheet)

    def test_corrupt(self):
        for key in ("B-front", "flange-0", "section-leg", "sleeve-0", "leg-opening"):
            with self.assertRaisesRegex(ValueError, "Shape|Through opening"):
                joint(move_x(ET.parse(EXPLODED).getroot(), key, 0.5))
        for site in ("C1A", "C2A"):
            probes = json.loads((DOC / "probes.json").read_bytes())
            probes[site]["flange_to_cheek"] = 1
            with self.assertRaisesRegex(ValueError, "Clearance"):
                clearance(probes)
            probes[site]["flange_to_cheek"] = 2
            probes[site]["pilot_stations"][0]["B_blocks_axis"] = False
            with self.assertRaisesRegex(ValueError, "Access or sequence"):
                clearance(probes)
        for sheet in PARTS:
            info = json.loads(sheet.with_suffix(".json").read_bytes())
            for field in ("source", "cad_sha256"):
                with (
                    self.subTest(sheet=sheet.name, stale=field),
                    self.assertRaisesRegex(ValueError, "Stale"),
                ):
                    register(sheet, {**info, field: "9e528e5b"})
            with self.assertRaisesRegex(ValueError, "Part identity"):
                wrong = deepcopy(info)
                wrong["parts"]["P"] = "C1-03"
                register(sheet, wrong)
            with self.assertRaisesRegex(ValueError, "Assembly location"):
                extra = {**info["location"], "C1-03": "Module_C1ACollar03"}
                register(sheet, {**info, "location": extra})
            root = ET.parse(sheet).getroot()
            for name, error in (
                ("square-section", "Shape"),
                ("square-flange", "Shape"),
                ("leg-section", "Shape"),
                ("plate-hole-3", "Plate bore"),
            ):
                with (
                    self.subTest(sheet=sheet.name, drift=name),
                    self.assertRaisesRegex(ValueError, error),
                ):
                    plan(move_x(root, name, 1), sheet)
            # Move one inner face in by 0.2 mm. This closes the leg clearance.
            face = 1320 + 3 * (47 - 40.4 / 2)
            with self.assertRaisesRegex(ValueError, "Shape inside"):
                plan(move_x(root, "square-section", 0.2, face=face), sheet)
            bad = deepcopy(root)
            bad.find(".//*[@id='square-section']").set("fill-rule", "nonzero")
            with self.assertRaisesRegex(ValueError, "Square cavity fill"):
                plan(bad, sheet)
            bad = deepcopy(root)
            bad.find(".//*[@id='square-flange']").set("transform", "translate(3 0)")
            with self.assertRaisesRegex(ValueError, "Displaced"):
                plan(bad, sheet)

        root = ET.parse(COMPARISON).getroot()
        with self.assertRaisesRegex(ValueError, "Open L"):
            plan(move_x(root, "l-section", 1, face=1345 + 3 * 40.1), COMPARISON)


if __name__ == "__main__":
    unittest.main()
