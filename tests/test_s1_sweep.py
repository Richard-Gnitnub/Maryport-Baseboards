"""06B motion witnesses. The full GEOS area and connectivity checks run in the CAM replay."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from s1 import sweep


def specimen():
    # Synthetic axis-aligned 12.2 mm slot. Draw five lanes in a different
    # order and direction from the generator, then make four vertical plunges.
    path = ["G0 Z10"]
    for n in range(1, 9):
        depth = -1.5 * n
        path.extend(("G0 X-4.5125 Y4.5125", f"G1 Z{depth}"))
        for x, y in [
            (-4.5125, -4.5125),
            (-2.25, -4.5125),
            (-2.25, 4.5125),
            (0, 4.5125),
            (0, -4.5125),
            (2.25, -4.5125),
            (2.25, 4.5125),
            (4.5125, 4.5125),
            (4.5125, -4.5125),
            (-4.5125, -4.5125),
            (-4.5125, 4.5125),
            (4.5125, 4.5125),
        ]:
            path.append(f"G1 X{x} Y{y} Z{depth}")
        path.extend(("G0 Z10", "G0 X-5.027468 Y-5.027468", f"G1 Z{depth}", "G0 Z10"))
        for x, y in [(-5.027468, 5.027468), (5.027468, 5.027468), (5.027468, -5.027468)]:
            path.extend((f"G0 X{x} Y{y}", f"G1 Z{depth}", "G0 Z10"))
    return "\n".join(path)


class SweepTests(unittest.TestCase):
    def check_probes(self, path):
        levels = sweep.tracks(path)
        self.assertEqual(list(levels), [-1.5, -3, -4.5, -6, -7.5, -9, -10.5, -12])
        for chains in levels.values():
            error, corners = sweep.probes(chains, (0.0, 0.0), [[1, 0], [0, 1]])
            self.assertLess(error, 1e-6)
            self.assertEqual(len(corners), 4)

    def test_present(self):
        self.check_probes(specimen())

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "missing raster or corner plunge"):
            self.check_probes(
                specimen().replace("G0 X-5.027468 Y-5.027468\nG1 Z-6.0\nG0 Z10\n", "")
            )

    def test_corrupt(self):
        with self.assertRaisesRegex(ValueError, "displaced corner relief"):
            self.check_probes(specimen().replace("X-5.027468", "X-4.927468", 1))

    def test_plunge_out_of_sequence(self):
        with self.assertRaisesRegex(ValueError, "slot pass order"):
            self.check_probes(specimen().replace("G1 Z-1.5", "G1 Z-3", 1))

    def test_omitted_retraction(self):
        with self.assertRaisesRegex(ValueError, "slot clearance"):
            self.check_probes(specimen().replace("G0 Z10\nG0 X-5.", "G0 X-5.", 1))

    def test_slot_registration(self):
        for trial, count in ((False, 4), (True, 8)):
            targets = sweep.references(trial)
            self.assertEqual(len(targets), count)
            for xy, t, loop in targets.values():
                self.assertEqual(len(loop), 141)
                self.assertEqual(loop[0], loop[-1])
            p = targets["06B-02 09B-03 outer"][0]
            self.assertAlmostEqual(p[0], 48.153838, places=5)
            self.assertAlmostEqual(p[1], 1142.700707, places=5)
            if trial:
                q = targets["06B-02 09B-03 inner"][0]
                self.assertAlmostEqual(q[0], 88.153838, places=5)
                self.assertAlmostEqual(q[1], 1142.700518, places=5)
