"""Independent witnesses from the two S1 joint sections and original end faces."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r13.profile_checks import point_clearance, read_segments
from s1 import end_face
from verify_collar_cam import parse_commands


def parsed(mark):
    return list(parse_commands(end_face.commands(mark)))


class EndTests(unittest.TestCase):
    def test_present(self):
        for mark, inner, volume in (
            ("C", 431.596595508058, 13196.7529762),
            ("D", 431.596528392257, 13196.7504706),
        ):
            with self.subTest(mark=mark):
                motion = parsed(mark)
                self.assertEqual(len(end_face.validate(mark, motion)), 5)
                archive = [
                    (c, {k: round(v, 6) for k, v in p.items()}) for c, p in motion
                ]
                self.assertEqual(len(end_face.validate(mark, archive)), 5)
                self.assertAlmostEqual(end_face.removed(mark), volume, delta=1e-6)
                cuts = read_segments("\n".join(end_face.commands(mark)))
                self.assertEqual(
                    {b[2] for _, b in cuts}, {-1.5 * n for n in range(1, 9)}
                )
                for n in range(1, 9):
                    z = -1.5 * n
                    level = [(a, b) for a, b in cuts if b[2] == z]

                    def gap(x, y, level=level, z=z):
                        return point_clearance(level, x, y, z)

                    self.assertAlmostEqual(gap(inner + 48, 50), 0, delta=1e-7)
                    for y, sign in ((0, 1), (100, -1)):
                        for finger in (inner, inner + 40):
                            self.assertAlmostEqual(
                                gap(finger, y + sign * 6), 6, delta=1e-7
                            )
                        for a, b in ((411.35, inner - 6), (inner + 6, inner + 34)):
                            for x in (a + 1.5875, b - 1.5875):
                                self.assertAlmostEqual(
                                    gap(x, y + sign * 13.5875), 0, delta=1e-7
                                )
                            self.assertAlmostEqual(
                                gap((a + b) / 2, y + sign * 12), 0, delta=1e-7
                            )
                            self.assertLess(gap((a + b) / 2, y + sign * 6), 0)

    def test_missing(self):
        # Omit only the last full-depth end trim. All four pockets remain.
        with self.assertRaisesRegex(ValueError, "Missing or extra web face motion"):
            end_face.validate("C", parsed("C")[:-4])

    def test_corrupt(self):
        # Move one relief into a finger without changing the pass count or depth.
        moves = parsed("D")
        relief = next(p for code, p in moves if code == "G1" and p.get("Y") == 12)
        relief["X"] += 0.2
        with self.assertRaisesRegex(ValueError, "Web face X station"):
            end_face.validate("D", moves)

    def test_shallow(self):
        moves = parsed("C")
        moves[-3][1]["Z"] = -10.5
        with self.assertRaisesRegex(ValueError, "Web face Z station"):
            end_face.validate("C", moves)

    def test_crossed_or_mixed_registration(self):
        with self.assertRaisesRegex(ValueError, "Web face X station"):
            end_face.validate("C", parsed("D"))
        moves = parsed("D")
        moves[-2][1]["X"] = round(moves[-2][1]["X"], 6)
        with self.assertRaisesRegex(ValueError, "Web face X station"):
            end_face.validate("D", moves)
        with self.assertRaisesRegex(ValueError, "Unexpected web face quantisation"):
            end_face.rounding_bound(5.01e-7)
