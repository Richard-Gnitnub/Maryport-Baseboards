"""Independent R13 lift-out acceptance limits. Native BRep controls run in FreeCAD."""
from pathlib import Path
import sys
import unittest
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "r13"))
import mount


class MountTests(unittest.TestCase):
    def test_intact_mounts(self):
        axes = mount.sites()
        self.assertEqual(len(axes), 8)
        self.assertEqual([s["centre"][2] for s in axes], [1398, 1419] * 4)
        self.assertEqual([s["bearing"] for s in axes], ["BearingWest"] * 4 + ["BearingEast"] * 4)
        self.assertTrue(all(s["diameter_mm"] == 5.5 for s in axes))
        self.assertEqual(len({tuple(s["centre"]) for s in axes}), 8)
        envelopes = mount.envelopes()
        self.assertEqual(len(envelopes), 24)
        mount.check_envelopes(envelopes)
        for index in range(1, 9):
            for kind, dimensions in (("Stud", (-11, 13, 5, 0)),
                                     ("Bond", (-11, 0, 5.5, 5)),
                                     ("Nut", (6, 11.5, 11, 5))):
                item = envelopes[f"R13{kind}{index:02d}"]
                self.assertEqual((item.start, item.end, item.od, item.id), dimensions)

    def test_missing_retention(self):
        for name in ("R13Stud01", "R13Bond05", "R13Nut08"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                items = mount.envelopes()
                del items[name]
                mount.check_envelopes(items)

    def test_proud_stud(self):
        items = mount.envelopes()
        items["R13Stud07"] = replace(items["R13Stud07"], start=-12.5)
        with self.assertRaisesRegex(ValueError, "R13Stud07"):
            mount.check_envelopes(items)

    def test_incomplete_bond_and_bad_nut(self):
        for name, change in (("R13Bond02", {"od": 5.4}), ("R13Nut03", {"start": 6.1}),
                             ("R13Nut04", {"id": 5.2}), ("R13Stud08", {"end": 10})):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                items = mount.envelopes()
                items[name] = replace(items[name], **change)
                mount.check_envelopes(items)
