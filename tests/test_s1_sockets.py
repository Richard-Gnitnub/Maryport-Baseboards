"""Independent edge probes and the retained 06B socket omission."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from s1 import sockets

# Historical S1 sheet coordinates from the three R12 reference sections, mm.
CENTRES = {
    "06B-01 09B-03": (48.153838, 466.678707),
    "06B-01 01C-02": (48.152849, 243.345374),
    "06B-02 09B-03": (48.153838, 1142.700707),
    "06B-02 01C-02": (48.152849, 919.367374),
}


def witnesses(x, y, depth=-12):
    # Idealised wall passes for a 12.2 mm socket and a 3.175 mm cutter.
    # An uncut centre does not make these four edge witnesses fail.
    half = 4.5125
    corners = [(x + i * half, y + j * half, depth) for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
    return list(zip(corners, corners[1:] + corners[:1], strict=True))


class SocketTests(unittest.TestCase):
    def setUp(self):
        self.paths = {key: witnesses(*point) for key, point in CENTRES.items()}

    def test_present(self):
        sockets.check_edges(self.paths, CENTRES)

    def test_missing(self):
        del self.paths["06B-02 09B-03"]
        with self.assertRaisesRegex(ValueError, "Missing or displaced socket wall 06B-02 09B-03"):
            sockets.check_edges(self.paths, CENTRES)

    def test_corrupt(self):
        key = "06B-01 01C-02"
        x, y = CENTRES[key]
        for bad in (witnesses(x + 0.5, y), witnesses(x, y, -10)):
            with self.subTest(paths=bad):
                self.paths[key] = bad
                with self.assertRaisesRegex(ValueError, "Missing or displaced socket wall " + key):
                    sockets.check_edges(self.paths, CENTRES)

    def test_retained_06b_omission(self):
        audit = sockets.audit()
        job = audit["programs"]["R12"]
        self.assertEqual(job["bore_centre_controls_reached"], 24)
        self.assertEqual(job["socket_centre_coverage"], "FAIL")
        self.assertEqual(job["sockets_reached"], 0)
        registered = audit["registered_sheet_xy_mm"]
        self.assertEqual(set(registered), set(CENTRES))
        for key, (x, y) in CENTRES.items():
            self.assertAlmostEqual(registered[key][0], x, places=5)
            self.assertAlmostEqual(registered[key][1], y, places=5)
            measured = job["measurements"][key]
            self.assertEqual(set(measured), {"0.0", "-0.1", "-6.0", "-11.95"})
            for row in measured.values():
                self.assertEqual(row["nearest"], "Tabs" + key[:6].replace("-", "_"))
                gap = 10.118097 if key.endswith("09B-03") else 10.116698
                self.assertAlmostEqual(row["centre_to_swept_edge_mm"], gap, places=5)
        retained = sockets.BASE / "Sheet_06/Maryport_R12_06B_Tabs.FCStd"
        paths, _ = sockets.saved_paths(retained, "R12")
        with self.assertRaisesRegex(ValueError, "Missing or displaced socket wall 06B-01 09B-03"):
            sockets.check_edges(paths, CENTRES)
        with self.assertRaisesRegex(ValueError, "Wrong 06B document"):
            sockets.saved_paths(retained, "R13")
