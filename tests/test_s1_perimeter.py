"""Check the four S1 stations independently of the solid generator and native worker."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_s1 import validate_joints


def stations():
    # S1 drawing grid, measured R15 outer finger axes, and nominal shoulder widths.
    # Construct an ideal report without importing the modeller or a saved result.
    parts = [
        ("09B-03", 1558.333333333, 471.596595508, "rounded", 0, 27.0),
        ("01C-02", 1781.666666667, 471.596528392, "angled", 2, 4.0),
    ]
    faces = [("Frame_S1UpperFormer", 1450, 24), ("Frame_S1LowerFormer", 1350, 48)]
    return [
        {
            "part": part,
            "former": former,
            "entry_z_mm": z,
            "web_centre_y_mm": y,
            "original_width_mm": width,
            "final_width_mm": 70.22,
            "fingers_x_mm": [outer - 40, outer],
            "fixing_x_mm": outer - 20,
            "profile": {
                "style": style,
                "radii_mm": [radius] * 4,
                "tangent_ends": 8,
                "straight_diagonals": diagonals,
            },
            "missing_joint": "REJECTED",
            "missing_pilot": "REJECTED",
            "pilot_shift_1mm": "REJECTED",
        }
        for part, y, outer, style, diagonals, radius in parts
        for former, z, width in faces
    ]


class PerimeterTests(unittest.TestCase):
    def test_present(self):
        axes = validate_joints(stations())
        self.assertEqual(len(axes), 4)
        self.assertAlmostEqual(axes["Frame_S1Web02_Frame_S1UpperFormer"][0], 451.596595508)
        self.assertEqual(axes["Frame_S1Web03_Frame_S1LowerFormer"][2], 1350)

    def test_missing(self):
        for index in range(4):
            with self.subTest(index=index):
                rows = stations()
                del rows[index]
                with self.assertRaisesRegex(ValueError, "Missing S1 station"):
                    validate_joints(rows)

    def test_corrupt(self):
        rows = stations()
        rows[2]["fixing_x_mm"] += 1
        with self.assertRaisesRegex(ValueError, "S1 fixing off axis"):
            validate_joints(rows)

    def test_wrong_finger_pitch(self):
        rows = stations()
        rows[1]["fingers_x_mm"][0] -= 0.25
        with self.assertRaisesRegex(ValueError, "S1 finger spacing"):
            validate_joints(rows)

    def test_wrong_fillet(self):
        rows = stations()
        rows[3]["profile"]["radii_mm"][0] = 1
        with self.assertRaisesRegex(ValueError, "S1 transition"):
            validate_joints(rows)

    def test_duplicated_face(self):
        rows = stations()
        rows[1] = rows[0].copy()
        with self.assertRaisesRegex(ValueError, "Duplicate or unexpected"):
            validate_joints(rows)

    def test_accepted_damage(self):
        rows = stations()
        rows[0]["pilot_shift_1mm"] = "PASS"
        with self.assertRaisesRegex(ValueError, "S1 joint damage controls"):
            validate_joints(rows)
