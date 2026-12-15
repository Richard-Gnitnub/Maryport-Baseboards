"""Independent cheek stations from the accepted S1 drawing grid and old native cheek ends."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from flush.accept import interfaces, interference


def edges():
    return {
        "Frame_S1" + layer + "Former": {
            "arcs": 5,
            "tangent_error": 0.0,
            "mid_x_mm": 480.5,
            "tips_mm": {
                "Frame_S1JoinS1_C2": [502.4138144, 1347],
                "Frame_S1JoinC1_S1": [502.4132794, 1993],
            },
            "setback_mm": {"09B-03": 2, "01C-02": 2},
        }
        for layer in ("Upper", "Lower")
    }


class FlushAssemblyTests(unittest.TestCase):
    def test_present(self):
        interfaces(edges())

    def test_missing(self):
        for name in edges():
            rows = edges()
            del rows[name]
            with (
                self.subTest(former=name),
                self.assertRaisesRegex(ValueError, "Missing S1 glue edge"),
            ):
                interfaces(rows)

    def test_corrupt(self):
        # Inward step at one cheek only, as if part of E's seat was left behind.
        for name, row in edges().items():
            for end in row["tips_mm"]:
                rows = edges()
                rows[name]["tips_mm"][end][0] -= 0.25
                with (
                    self.subTest(former=name, cheek=end),
                    self.assertRaisesRegex(ValueError, "S1 cheek step"),
                ):
                    interfaces(rows)

    def test_web_setback_limits(self):
        for name, row in edges().items():
            for web in row["setback_mm"]:
                rows = edges()
                for gap in (1.999, 2.001):
                    rows[name]["setback_mm"][web] = gap
                    interfaces(rows)
                for gap in (0, 1.99899, 2.00101):
                    rows[name]["setback_mm"][web] = gap
                    with (
                        self.subTest(former=name, web=web, gap=gap),
                        self.assertRaisesRegex(ValueError, "S1 web setback"),
                    ):
                        interfaces(rows)

    def test_missing_web(self):
        rows = edges()
        del rows["Frame_S1LowerFormer"]["setback_mm"]["01C-02"]
        with self.assertRaisesRegex(ValueError, "Missing S1 web"):
            interfaces(rows)

    def test_sharp_change_or_wrong_crown(self):
        for prop, damaged in (("arcs", 4), ("tangent_error", 0.01), ("mid_x_mm", 481)):
            rows = edges()
            rows["Frame_S1UpperFormer"][prop] = damaged
            with self.subTest(prop=prop), self.assertRaisesRegex(ValueError, "S1 curved profile"):
                interfaces(rows)

    def test_door_contacts(self):
        # Six combinations of the four edited parts plus 4 x 337 retained objects.
        # The only existing contacts are the two derailment lips, outside S1.
        pairs = {
            "total": 6 + 4 * 337,
            "compared": 50,
            "bounding_box_rejections": 1304,
            "new": 0,
            "s1_door_contacts": 0,
            "retained_door_overlaps": {
                "LipWell": {
                    "prior_mm3": 414.514,
                    "current_mm3": 414.514,
                    "centre_mm": [1997, 3029, 1500.3],
                },
                "LipWall": {
                    "prior_mm3": 453.560,
                    "current_mm3": 453.560,
                    "centre_mm": [2030, 3144, 1500.3],
                },
            },
        }
        interference(pairs)
        for name in ("s1_door_contacts", "new", "total", "compared"):
            with self.subTest(field=name), self.assertRaisesRegex(ValueError, "S1 pair coverage"):
                interference({**pairs, name: pairs[name] + 1})
        with self.assertRaisesRegex(ValueError, "Unreported or changed lip"):
            interference({**pairs, "retained_door_overlaps": {}})
        pairs["retained_door_overlaps"]["LipWall"]["current_mm3"] += 1
        with self.assertRaisesRegex(ValueError, "Unreported or changed lip"):
            interference(pairs)
