"""Cross-check the reviewed sheet drawing against the active setup inventory."""

import copy
import hashlib
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from eight_sheet.plan import verify

SVG = ROOT / "docs/eight-sheet/approved.svg"


class SheetDrawing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.art = ET.parse(SVG).getroot()
        cls.jobs = verify()["jobs"]

    def check_drawing(self, art):
        sheets = art.findall("{*}g")
        self.assertEqual(len(sheets), 8)
        for index, sheet in enumerate(sheets, start=1):
            wanted = sorted(k for k in self.jobs if k.startswith(f"{index:02}"))
            slots = sheet.findall("{*}g[@data-slot]")
            self.assertEqual(sorted(g.get("data-slot") for g in slots), wanted)
            for slot in slots:
                row = self.jobs[slot.get("data-slot")]
                x, y, w, h = row["stock_xywh_mm"]
                self.assertEqual(
                    slot.get("transform"), f"translate({x} {2440 - y - h})"
                )
                box = slot.find("{*}rect")
                self.assertEqual(
                    [int(box.get(k)) for k in ("x", "y", "width", "height")],
                    [0, 0, w, h],
                )
                groups = slot.findall("{*}g[@data-id]")
                self.assertEqual(
                    sorted(p.get("data-id") for p in groups), sorted(row["part_ids"])
                )
                for group in groups:
                    paths = group.findall("{*}path")
                    self.assertEqual(len(paths), 1)
                    self.assertEqual(
                        paths[0].get("transform"), f"translate(0 {h}) scale(1 -1)"
                    )
                    self.assertTrue(paths[0].get("d"))
        self.assertEqual(len(art.findall(".//{*}g[@data-id]")), 155)

    def test_present(self):
        self.check_drawing(self.art)
        # Exact outline and interior rings from the independently reviewed images.
        for suffix, expected in [
            (
                ".svg",
                "59c9332a45d5b989bcad953e8ba632183af5967efe7407255c48dfdf6f560678",
            ),
            (
                ".png",
                "0d1ee56a17e74b200fe90c4a4db0b0c306544ecfbff8f71df354b673de66444c",
            ),
        ]:
            self.assertEqual(
                hashlib.sha256(SVG.with_suffix(suffix).read_bytes()).hexdigest(),
                expected,
            )

    def test_missing(self):
        art = copy.deepcopy(self.art)
        group = art.find(".//{*}g[@data-id='01A-05']")
        group.remove(group.find("{*}path"))
        with self.assertRaises(AssertionError):
            self.check_drawing(art)

    def test_corrupt(self):
        art = copy.deepcopy(self.art)
        a, b = art.findall(".//{*}g[@data-slot]")[:2]
        one, two = (slot.find("{*}g[@data-id]") for slot in (a, b))
        a.remove(one)
        b.remove(two)
        a.append(two)
        b.append(one)
        with self.assertRaises(AssertionError):
            self.check_drawing(art)
