"""Independent limits for the native R13 interface measurements (mm, mm², mm³)."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r13 import interfaces as check


class InterfaceTests(unittest.TestCase):
    def test_wire_present(self):
        check.accept_wire({'A': 0., 'B': 0.})

    def test_wire_missing(self):
        with self.assertRaises(ValueError):
            check.accept_wire({'A': 0.})

    def test_wire_corrupt(self):
        with self.assertRaises(ValueError):
            check.accept_wire({'A': 0., 'B': 0.01})

    def test_pilot_present(self):
        check.accept_pilots([0.] * 126)

    def test_pilot_missing(self):
        with self.assertRaises(ValueError):
            check.accept_pilots([0.] * 125)

    def test_pilot_corrupt(self):
        with self.assertRaises(ValueError):
            check.accept_pilots([0.] * 125 + [0.001])

    @staticmethod
    def bearings():
        return {f'riser{n}': [(1200., 1200., 1200.), (1200., 1200., 1200.)]
                for n in range(107)}

    def test_feet_present(self):
        check.accept_feet(self.bearings())

    def test_feet_missing(self):
        feet = self.bearings()
        feet.pop('riser3')
        with self.assertRaises(ValueError):
            check.accept_feet(feet)

    def test_feet_corrupt(self):
        for defect in [(1200., 1199.919, 1200.), (1000., 1000., 1200.)]:
            feet = self.bearings()
            feet['riser3'][0] = defect
            with self.assertRaises(ValueError):
                check.accept_feet(feet)

    def test_access_present(self):
        check.accept_access({i: [] for i in range(386)})

    def test_access_missing(self):
        with self.assertRaises(ValueError):
            check.accept_access({i: [] for i in range(385)})

    def test_access_corrupt(self):
        rows = {i: [] for i in range(386)}
        rows[37] = ['C3RaisedTrackBed01']
        with self.assertRaises(ValueError):
            check.accept_access(rows)
