"""R15 requirements, retained bores and station-to-CAM handoffs."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r15 import acceptance as check, design as d, plate, web
from run_r15 import match


class GussetTests(unittest.TestCase):
    def setUp(self):
        self.sites = d.SITES.copy()
        self.geometry = (d.Z, d.THICK, d.HALF_SPAN, d.SEAT, d.SLOT_ALLOWANCE, d.CUTTER)
        self.fixings = list(d.positions())
        self.plates = plate.register()
        self.jobs = {part+'-Edge.FCStd': {'setup': web.datum(part, 'Edge')} for part in web.WEBS}

    def test_layout_present(self):
        check.layout(self.sites, self.geometry)
        self.assertEqual(set(d.webs()), {'03D-04', '09B-03', '03D-02', '03D-07', '01D-02', '04D-06'})
        self.assertEqual(d.digest(d.CANDIDATE), d.R15_SHA)
        self.assertEqual(d.digest(d.BASE), d.R14_SHA)
        self.assertTrue(all(d.stock()[k]['role'] == 'Half-lapped grid' for k in d.webs()))
        self.assertEqual(self.geometry, (1350, 6, 80, (32, 56), .15, 3.175))
        self.assertAlmostEqual(check.web_volume(), web.removed('Face')+web.removed('Edge'), places=6)
        self.assertAlmostEqual(check.seat_area(), 24*(24-2*3.175)-math.pi*3.5**2/2)
        self.assertAlmostEqual(check.plate_volume(), 61334.397468, places=5)

    def test_layout_missing(self):
        del self.sites['C2A']
        with self.assertRaisesRegex(ValueError, 'inventory'):
            check.layout(self.sites, self.geometry)

    def test_layout_corrupt(self):
        # Moving along the same member to Web006 would return to the split.
        self.sites['C2A'] = (222.5, 667.5, '03D-02', '01A-05')
        with self.assertRaisesRegex(ValueError, 'Wrong crossing'):
            check.layout(self.sites, self.geometry)
        with self.assertRaisesRegex(ValueError, 'dimensions'):
            check.layout(d.SITES, (1350, 6, 50, (14, 22), .15, 3.175))

    def test_fixings_present(self):
        check.fixings(self.fixings)
        match(self.fixings, self.plates, self.jobs)
        self.assertEqual(12, len(self.fixings))
        self.assertEqual({r['arm']: (r['x'], r['y']) for r in self.fixings if r['site'] == 'C3B'},
                         {'E': (2544, 500), 'N': (2500, 544), 'W': (2456, 500), 'S': (2500, 456)})

    def test_fixings_missing(self):
        with self.assertRaisesRegex(ValueError, 'Missing fixing'):
            check.fixings(self.fixings[:-1])
        with self.assertRaisesRegex(ValueError, 'plate registration'):
            match(self.fixings, self.plates[1:], self.jobs)

    def test_fixings_corrupt(self):
        for name, value in [('head', 6), ('seat', 1355), ('tip', 1364), ('x', 252), ('point', 90)]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Fixing'):
                check.fixings([dict(self.fixings[0], **{name: value})]+self.fixings[1:])
        self.jobs['09B-03-Edge.FCStd']['setup']['pilots'][1]['x_mm'] += .25
        with self.assertRaisesRegex(ValueError, 'Unmatched'):
            match(self.fixings, self.plates, self.jobs)

    def test_s1_pair(self):
        # The lower S1 west passage is closest to the pilot tip. The original
        # 14.3646 mm gap to the half-lap and 15.6281 mm between bores still govern.
        west = check.clearance(287.5-251.5640365546422)
        self.assertAlmostEqual(west, math.hypot(251.5640365546422+44-287.5, 30)-15, places=6)
        self.assertGreater(west, 333.12807310928457-287.5-30)

    def test_clearance_geometry(self):
        # Independent section targets for the tip and the rounded relief respectively.
        self.assertAlmostEqual(check.clearance(52.5), math.hypot(8.5, 30)-15)
        self.assertAlmostEqual(check.clearance(330), math.hypot(330-54.4125, 44)-1.5875-15)
