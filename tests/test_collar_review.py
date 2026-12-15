"""Independent geometry checks for the flanged collar trial, not a CAD release."""

import hashlib
import json
import math
import re
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/collar-review"
SHEET = DOCS / "C1A-collar.svg"
SOURCE = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
SURVEY = "a111c620c5ec3ec9719cf4a752bb35414deb35a8b77069fc865509bf790d111f"


def item(root, key):
    found = root.findall(f".//*[@id='{key}']")
    if len(found) != 1:
        raise ValueError("Missing or duplicate " + key)
    return found[0]


def points(p):
    d = p.get("d", "")
    if not re.fullmatch(r"M[\d.]+,[\d.]+(?:L[\d.]+,[\d.]+)+Z", d):
        raise ValueError("Invalid outline")
    return [(float(x), float(y)) for x, y in re.findall(r"([\d.]+),([\d.]+)", d)]


def check(root):
    """Project independent trial dimensions into the plan and the cut surface."""
    parents = {child: parent for parent in root.iter() for child in parent}

    def verify_path(key, vertices, *, plan=False):
        target = item(root, key)
        node = target
        while node is not None:
            if node.get("transform"):
                raise ValueError("Unexpected displacement " + key)
            node = parents.get(node)
        scale, x0, y0 = (2.55, 1315, 574) if plan else (2.67, 1322, 1088)
        for (u, v), (x, y) in zip(points(target), vertices, strict=True):
            if max(abs(u - (x0 + scale * x)), abs(v - (y0 - scale * y))) > 0.05001:
                raise ValueError("Position " + key)

    # C1-02 lower leg corner is (29.9, 0.1) in collar coordinates.
    # Keep a 0.5 mm gap between the flange and each contacted leg face.
    verify_path(
        "plate-outline",
        [(0, 0), (29.4, 0), (29.4, 40.6), (70, 40.6), (70, 68), (0, 68)],
        plan=True,
    )
    for i, centre in enumerate((9, 61)):
        verify_path(
            f"flange-hole-{i}",
            [
                (
                    centre + 1.6 * math.cos(t * math.pi / 16),
                    59 + 1.6 * math.sin(t * math.pi / 16),
                )
                for t in range(33)
            ],
            plan=True,
        )

    def block(key, left, right, low, high):
        verify_path(key, [(left, low), (right, low), (right, high), (left, high)])

    # Section X-X at x = 61. Reference heights are relative to Z = 1362.
    block("leg-section", 0.1, 40.1, -18, 1438 - 1362)
    block("collar-section", 40.1, 50.1, 0, 1434 - 1362)
    block("flange-in", 40.6, 59 - 1.6, 72, 76)
    block("flange-out", 59 + 1.6, 68, 72, 76)
    block("B-section", 41.2, 90, -12, 0)
    verify_path(
        "A-section",
        [(0, 76), (58, 76), (58, 85), (60, 85), (60, 76), (90, 76), (90, 88), (0, 88)],
    )
    item(root, "trial-screw")

    # Validate actual projected centres on both perpendicular jaws and the
    # retained cheek wing. Checking the metadata alone misses a moved bore.
    holes = item(root, "P").findall(".//*[@data-bore-mm]")
    expected = [(9, 5, z, 3.2) for z in (14, 32, 50)]
    for z in (20, 50):
        expected.extend([(19.9, 20.1, z, 6.2), (49.9, 50.1, z, 6.2)])
    for hole, (x, y, z, d) in zip(holes, expected, strict=True):
        x -= 98
        a, b = math.cos(0.56), math.sin(0.56)
        centre = (
            801 - 4.3 * (a * x + b * y),
            744 + 4.3 * (0.296 * (-b * x + a * y) - math.sqrt(1 - 0.296**2) * z),
        )
        vertices = points(hole)
        for j in range(16):
            for k in (0, 1):
                mid = (vertices[j][k] + vertices[j + 16][k]) / 2
                if (
                    abs(mid - centre[k]) > 0.05001
                    or float(hole.get("data-bore-mm")) != d
                ):
                    raise ValueError("Collar bore")
    labels = " ".join(t.text for t in root.findall(".//{*}text"))
    for label in (
        "Manufacturing blocked",
        "Trial only",
        "before closing the frame",
        "Ø2 × 9 mm pilot",
        "30 mm pitch",
        "Ø3.2 mm clearance",
        "52 mm apart",
    ):
        if label not in labels:
            raise ValueError("Missing trial note " + label)


class CollarReviewTests(unittest.TestCase):
    def test_present(self):
        check(ET.parse(SHEET).getroot())
        for folder, digest in (
            ("Web07", SOURCE),
            (
                "ParallelWeb",
                "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17",
            ),
        ):
            model = ROOT / "sources" / folder / "Curves_Assembly.FCStd"
            self.assertEqual(hashlib.sha256(model.read_bytes()).hexdigest(), digest)
        reg = json.loads(SHEET.with_suffix(".json").read_bytes())
        for ext in ("svg", "png"):
            self.assertEqual(
                reg[ext + "_sha256"],
                hashlib.sha256(SHEET.with_suffix("." + ext).read_bytes()).hexdigest(),
            )
        raw = (DOCS / "sections.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), SURVEY)
        self.assertEqual(reg["survey_sha256"], SURVEY)
        survey = json.loads(raw)
        self.assertEqual(reg["cad_sha256"], SOURCE)
        self.assertEqual(survey["cad"], SOURCE)
        self.assertEqual(reg["manufacturing"], "BLOCKED")
        self.assertEqual(
            reg["remove"], ["09D-02", "C1-02 packing", "02D-02", "C2-04 packing"]
        )
        for key, y in (("C1A", 2076), ("C2A", 1264)):
            local = survey[key]
            self.assertEqual(local["gap_above"], 4)
            self.assertEqual(local["web_02_start"] - 68, 2.25)
            self.assertEqual(local["leg"][5], 1438)
            self.assertEqual(local["collar"][5], 1434)
            self.assertEqual(len(local["leg_bores"]), 4)
            self.assertEqual(len(local["wing_bores"]), 6)
            for rec, x in zip(local["trials"], (430.128, 482.128), strict=True):
                self.assertAlmostEqual(rec["xy"][0], x, places=3)
                self.assertEqual(rec["xy"][1], y)
                self.assertTrue(rec["pilot_inside_A"] and rec["B_blocks_axis"])
                self.assertGreater(rec["driver_to_retained_body"], 3.8)

    def test_missing(self):
        for key in (
            "flange-in",
            "flange-out",
            "flange-hole-1",
            "trial-screw",
            "leg-section",
        ):
            root = ET.parse(SHEET).getroot()
            del item(root, key).attrib["id"]
            with (
                self.subTest(missing=key),
                self.assertRaisesRegex(ValueError, "Missing"),
            ):
                check(root)

    def test_corrupt(self):
        # Close the relief, move one screw, reduce the remaining plywood over a
        # pilot, and lower the leg out of contact. Change visible geometry only.
        for key, index, delta in (
            ("plate-outline", 1, 1.275),
            ("flange-hole-0", 0, 2.55),
            ("A-section", 2, -2.67),
            ("leg-section", 2, 2.67),
        ):
            root = ET.parse(SHEET).getroot()
            p = item(root, key)
            old = points(p)
            v = list(old[index])
            v[int(key.endswith("-section"))] += delta
            old[index] = v
            p.set("d", "M" + "L".join(f"{x},{y}" for x, y in old) + "Z")
            with (
                self.subTest(damaged=key),
                self.assertRaisesRegex(ValueError, "Position"),
            ):
                check(root)


if __name__ == "__main__":
    unittest.main()
