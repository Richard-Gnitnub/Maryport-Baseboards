"""R15 blended gusset seats, pilot registration and manual handoffs."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from r15 import web


STOP = [("G0", {"Z": 18}), ("G0", {"X": 0, "Y": -25}), ("M5", {}), ("M0", {})]


def pilots():
    """Two independent cycle witnesses at the edge fixture datum."""
    seq = [("G0", {"F": 0, "Z": 12}), ("G90", {}), ("G98", {})]
    for station in (-44, 44):
        seq.extend([("G0", dict(F=0, X=station, Y=0)),
                    ("G81", dict(F=0, X=station, Y=0, R=12, Z=-20))])
    return seq + [("G80", {}), ("G0", {"F": 0, "Z": 12}), ("G0", {"Z": 12})]


class WebCamTests(unittest.TestCase):
    def test_present(self):
        strokes = web.check_path("Face", list(web.reference_commands("Face")), STOP)
        self.assertEqual(web.guide_paths(), strokes)
        self.assertEqual(8, len(strokes))
        self.assertEqual([(-54.4125, 6), (-33.5875, 6), (33.5875, 6), (54.4125, 6)],
                         [s[-1] for s in strokes if len(s) == 2])
        for wire in strokes:
            stations = [x for x, _ in wire]
            self.assertTrue(min(stations) > 33.58 or max(stations) < -33.58)
        cuts = web.check_path("Edge", pilots(), STOP)
        self.assertEqual([(-44, -20), (44, -20)], [(c["X"], c["Z"]) for c in cuts])

    def test_missing(self):
        for stage, seq in (("Face", list(web.reference_commands("Face"))), ("Edge", pilots())):
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "web motion"):
                web.check_path(stage, seq[:4] + seq[5:], STOP)

    def test_corrupt(self):
        for word, value in (("X", 33), ("X", 44.2), ("Z", -14), ("Y", .2)):
            seq = pilots()
            seq[6][1][word] = value
            with self.subTest(word=word), self.assertRaisesRegex(ValueError, "web motion"):
                web.check_path("Edge", seq, STOP)
        seq = list(web.reference_commands("Face"))
        seq[-2][1]["Y"] = 4.4125
        with self.assertRaisesRegex(ValueError, "web motion"):
            web.check_path("Face", seq, STOP)

    def test_tool_change(self):
        for stop in (STOP[:-1], STOP[:1]+STOP[-2:], STOP[:2]+STOP[-1:],
                     [("G0", {"Z": 17})]+STOP[1:]):
            with self.subTest(stop=stop), self.assertRaisesRegex(ValueError, "web park"):
                web.check_path("Edge", pilots(), stop)

    def test_stock(self):
        self.assertAlmostEqual(3646.015304662, web.removed("Face"), places=6)
        self.assertAlmostEqual(85.447715225, web.removed("Edge"), places=6)

    def test_registration(self):
        expected = {"S1": ("03D-04", "09B-03"), "C2A": ("03D-02", "03D-07"),
                    "C3B": ("01D-02", "04D-06")}
        self.assertEqual(set(web.WEBS), {p for pair in expected.values() for p in pair})
        for joint, pair in expected.items():
            for part, arms in zip(pair, ("SN", "WE")):
                setup = web.datum(part, "Edge")
                self.assertEqual(joint, setup["site"])
                self.assertEqual(part+"-Edge", web.datum(part, "Face")["next_setup"])
                self.assertEqual(list(arms), [p["arm"] for p in setup["pilots"]])
        east = web.datum("04D-06", "Edge")["pilots"][1]
        self.assertEqual((2544, 500, 1356, 1370), (east["x_mm"], east["y_mm"],
                                                   east["entry_z_mm"], east["tip_z_mm"]))
