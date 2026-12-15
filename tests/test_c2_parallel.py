"""Check the C2A-only clearance study against measured Web 07 stock in plan."""

import math
import re
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "docs/c2-parallel/C2A-Web08-parallel.svg"
CAD = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"

# Independent dimensions from the native 1d5e5c1 cheeks, web tips and glue arc.
END, SEAM = 649.247008640316, 634.623311910405
A_FACE, B_FACE = SEAM + 12, SEAM - 12
OLD_X, OLD_Y = 622.50003816691, 667.5
B_X, B_Y = 667.5, 608.944398234135
NEW_Y = A_FACE + 50 + 6
# The upper corner of the 12 mm tip lies on the 2 mm offset of the outer arc.
NEW_X = 1061.785667467033 - math.sqrt(
    (525.86155825767 + 2) ** 2 - (966.18747911376 - NEW_Y - 6) ** 2
)


def element(root, key):
    found = root.findall(f".//*[@id='{key}']")
    if len(found) != 1:
        raise ValueError("Missing or duplicate " + key)
    return found[0]


def box(left, right, low, high):
    return [(left, high), (right, high), (right, low), (left, low)]


def verify(root):
    parents = {child: node for node in root.iter() for child in node}
    if any(node.get("id") in ("old-03", "move-03") for node in root.iter()):
        raise ValueError("Web 03 motion")

    def compare(side, key, points, *, arrow=False):
        mark = element(root, key)
        # Check both the outline and the visible dimension stroke.
        strokes = mark.findall("{*}path")[:2] if arrow else [mark]
        if arrow and len(strokes) != 2:
            raise ValueError("Missing dimension " + key)
        for stroke in strokes:
            node = stroke
            while node is not None:
                if node.get("transform"):
                    raise ValueError("Transform " + key)
                node = parents.get(node)
            path = stroke.get("d", "")
            pattern = r"M[\d.]+,[\d.]+" + r"L[\d.]+,[\d.]+" * (len(points) - 1)
            if not re.fullmatch(pattern + ("Z" if len(points) == 4 else ""), path):
                raise ValueError("Profile " + key)
            origin = 60 if side == "current" else 1040
            drawn = re.findall(r"([\d.]+),([\d.]+)", path)
            for (u, v), (x, y) in zip(drawn, points, strict=True):
                # The sheet rounds each projected coordinate to 0.1 pixel.
                dx = float(u) - (origin + 3.6 * (x - 495))
                dy = float(v) - (270 + 3.6 * (735 - y))
                if max(abs(dx), abs(dy)) > 0.05001:
                    raise ValueError("Position " + key)

    for side, x, y in (("current", OLD_X, OLD_Y), ("proposed", NEW_X, NEW_Y)):
        compare(side, "web-08-" + side, box(495, x, y - 6, y + 6))
        compare(side, "web-03-" + side, box(B_X - 6, B_X + 6, 510, B_Y))
        compare(side, "cheek-A-" + side, box(495, END, SEAM, A_FACE))
        compare(side, "cheek-B-" + side, box(495, END, B_FACE, SEAM))
        compare(side, "band-" + side, box(495, END, A_FACE, A_FACE + 40))
        compare(side, "limit-" + side, [(495, A_FACE + 40), (END, A_FACE + 40)])
        compare(side, "gap-08-" + side, [(575, A_FACE), (575, y - 6)], arrow=True)
        compare(side, "gap-03-" + side, [(END, B_FACE), (B_X - 6, B_Y)], arrow=True)
    compare("proposed", "old-08", box(495, OLD_X, OLD_Y - 6, OLD_Y + 6))
    compare("proposed", "move-08", [(517, OLD_Y), (517, NEW_Y)], arrow=True)

    labels = [t.text for t in root.findall(".//{*}text")]
    for text, count in (
        ("Parallel webs only   ·   40 mm minimum / 50 mm target", 1),
        (f"{OLD_Y - 6 - A_FACE:.2f} mm", 1),
        (f"{NEW_Y - 6 - A_FACE:.2f} mm", 1),
        (f"{NEW_Y - OLD_Y:.2f} mm up", 1),
        (f"{math.hypot(B_X - 6 - END, B_FACE - B_Y):.2f} mm", 2),
    ):
        if labels.count(text) != count:
            raise ValueError("Caption " + text)


class ParallelClearance(unittest.TestCase):
    def setUp(self):
        self.sheet = ET.parse(SHEET).getroot()

    def test_present(self):
        source = ROOT / "sources/Web07/Curves_Assembly.FCStd"
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), CAD)
        verify(self.sheet)

    def test_missing(self):
        for key in (
            "old-08",
            "move-08",
            "web-08-proposed",
            "web-03-current",
            "band-proposed",
            "limit-current",
            "limit-proposed",
            "gap-03-proposed",
        ):
            with self.subTest(key=key):
                mark = element(self.sheet, key)
                mark.attrib.pop("id")
                with self.assertRaisesRegex(ValueError, "Missing or duplicate " + key):
                    verify(self.sheet)
                mark.set("id", key)

    def test_corrupt(self):
        # A one-millimetre shift leaves the part size and printed values intact.
        for key, axis in (
            ("web-08-proposed", "y"),
            ("web-03-proposed", "x"),
            ("cheek-A-current", "y"),
            ("limit-proposed", "y"),
            ("gap-03-proposed", "x"),
        ):
            with self.subTest(key=key):
                mark = element(self.sheet, key)
                if key.startswith("gap-"):
                    mark = mark.findall("{*}path")[1]
                original = mark.get("d")
                pattern = r"(?<=,)[\d.]+" if axis == "y" else r"(?<=[ML])[\d.]+"
                mark.set(
                    "d", re.sub(pattern, lambda m: str(float(m[0]) + 3.6), original)
                )
                with self.assertRaisesRegex(ValueError, "Position " + key):
                    verify(self.sheet)
                mark.set("d", original)
        limit = element(self.sheet, "limit-current")
        original = limit.get("d")
        limit.set("d", original + "A144,144 0 0 1 759.3,588.2")
        with self.assertRaisesRegex(ValueError, "Profile limit-current"):
            verify(self.sheet)
        limit.set("d", original)
        for key in ("move-03", "old-03"):
            extra = ET.SubElement(self.sheet, "g", id=key)
            with self.assertRaisesRegex(ValueError, "Web 03 motion"):
                verify(self.sheet)
            self.sheet.remove(extra)
