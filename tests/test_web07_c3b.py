"""Independent measurement contract for the revised C3B web, in assembly mm."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from web07.c3b import validate


def observed():
    # Coordinates from 7b9cd98, lateral witness schedule, and the native parent.
    return {
        "web_bounds": [2279, 0, 1350, 2291, 684.960978, 1450],
        "finger_y": [638.960978, 628.960978],
        "seat_y": [656.960978, 651.960978],
        "pilot_y": [656.960978, 651.960978],
        "nose_socket_volume": [1728, 1728],
        "socket_volume": [0, 0],
        "setback": [2, 2],
        "riser_bearing": [803.515606, 781.914978],
        "rear_clearance_x": 2285,
        "crossings": [250, 500],
        "wiring": [170, 280],
        "tab_y": 380.9351,
    }


class C3BShift(unittest.TestCase):
    def test_present(self):
        validate(observed())

    def test_missing(self):
        row = observed()
        row["finger_y"] = [638.960978]
        with self.assertRaisesRegex(ValueError, "finger_y"):
            validate(row)
        row = observed()
        row["web_bounds"] = [2244, 0, 1350, 2256, 619.770852, 1450]
        with self.assertRaisesRegex(ValueError, "web_bounds"):
            validate(row)
        row = observed()
        del row["wiring"]
        with self.assertRaisesRegex(ValueError, "wiring"):
            validate(row)

    def test_corrupt(self):
        for key, wrong in [
            ("nose_socket_volume", [0, 1728]),
            ("finger_y", [638.960978, 674.960978]),
            ("seat_y", [656.960978, 652.960978]),
            ("pilot_y", [656.960978, 650.960978]),
            ("socket_volume", [0, 12]),
            ("riser_bearing", [803.4, 781.914978]),
            ("rear_clearance_x", 2250),
            ("crossings", [250, 499]),
            ("wiring", [170, 281]),
            ("tab_y", 381.935),
            ("setback", [1.949, 2]),
            ("setback", [2, 2.051]),
            ("setback", [2, float("nan")]),
        ]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                validate(dict(observed(), **{key: wrong}))
        validate(dict(observed(), setback=[1.95, 2.05]))
