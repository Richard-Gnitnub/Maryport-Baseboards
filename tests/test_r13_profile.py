"""Reproduce real R12 gouges from stored native paths, independent of FreeCAD."""
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r13.profile_checks import RESIDUALS, WITNESSES, check_material, point_clearance, read_segments, same_brep

ROOT = Path(__file__).resolve().parents[1] / "sources/R12/nine-sheet-holding-tabs/files"


class R13ProfileTests(unittest.TestCase):
    def test_present(self):
        # Ø3.175 end mill passes 0.01 mm clear of each protected point.
        self.assertEqual(len(WITNESSES), 25)
        self.assertEqual(sum(map(len, WITNESSES.values())), 50)
        for key, points in WITNESSES.items():
            for x, y, z in points:
                with self.subTest(part=key, z=z):
                    path = f"G0 X{x - 1} Y{y + 1.5975} Z5\nG1 Z-12\nG1 X{x + 1}"
                    check_material(key, read_segments(path), [(x, y, z)])

    def test_missing(self):
        for key in WITNESSES:
            with self.subTest(part=key), self.assertRaisesRegex(ValueError, "missing"):
                check_material(key, [])

    def test_corrupt(self):
        # The independently reviewed R12 package must fail all 50 cases individually.
        for key, points in WITNESSES.items():
            project = ROOT / f"Sheet_{key[:2]}/Maryport_R12_{key[:3]}_Tabs.FCStd"
            with ZipFile(project) as archive:
                raw = archive.read(f"Tabs{key.replace('-', '_')}.nc").decode()
            segments = read_segments(raw)
            for point in points:
                with self.subTest(part=key, point=point), self.assertRaisesRegex(ValueError, "gouge"):
                    check_material(key, segments, [point])

    def test_mid_arc_gouge(self):
        path = "G0 X0 Y2 Z5\nG1 Z-12\nG2 X0 Y-2 I0 J-2"
        with self.assertRaisesRegex(ValueError, "gouge"):
            check_material("test", read_segments(path), [(2, 0, -11)])

    def test_rapid_at_depth_fails(self):
        with self.assertRaisesRegex(ValueError, "rapid"):
            read_segments("G0 X0 Y0 Z5\nG1 Z-12\nG0 X5")

    def test_missing_last_pass(self):
        shallow = read_segments("G0 X8 Y0 Z5\nG1 Z-10.5\nG1 X9")
        with self.assertRaisesRegex(ValueError, "missing full-depth"):
            check_material("01A-05", shallow)

    def test_exterior_residuals_retained(self):
        self.assertEqual(len(RESIDUALS), 6)
        for key, (x, y) in RESIDUALS.items():
            project = ROOT / f"Sheet_{key[:2]}/Maryport_R12_{key[:3]}_Tabs.FCStd"
            with ZipFile(project) as archive:
                raw = archive.read(f"Tabs{key.replace('-', '_')}.nc").decode()
            with self.subTest(part=key):
                self.assertGreater(point_clearance(read_segments(raw), x, y, -6), 0.25)

    def test_clone_roundtrip_drift(self):
        original = "Face 2 31\n0.1 45 19"
        self.assertTrue(same_brep(original, original + ".0000000001"))
        for corrupted in (original + ".00001", original + " 0", "Body 2 31\n0.1 45 19"):
            self.assertFalse(same_brep(original, corrupted))
