"""Independent regression cases for the R14 wiring proposal."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r14 import acceptance, plan


class WiringTests(unittest.TestCase):
    def setUp(self):
        self.paths = plan.routes()
        self.rows = sum(plan.schedule().values(), [])

    def check(self):
        acceptance.connectivity(self.paths)
        acceptance.check_changes(self.rows, self.paths)

    def test_routes_present(self):
        self.check()
        self.assertEqual(len(acceptance.expected()), 149)
        self.assertEqual(len(self.paths), 23)
        self.assertEqual(plan.digest(plan.SOURCE / plan.MODEL), plan.R14_SHA)

    def test_routes_missing(self):
        del self.paths['S6 transverse']
        with self.assertRaisesRegex(ValueError, 'Route inventory'):
            self.check()

    def test_routes_corrupt(self):
        # Straight through C4 would break out through the end of 05B-03.
        self.paths['C3 inner'][-2] = (2470, 2810)
        with self.assertRaisesRegex(ValueError, 'Lost doorway offset'):
            self.check()

    def test_corners_present(self):
        self.check()
        for part, axis in [('06D-03', 333.128073), ('06D-04', 333.128073),
                           ('05D-05', 333.128045), ('06D-01', 333.128045)]:
            points = sorted(row['centre'][0] for row in self.rows if row['part'] == part)
            self.assertEqual([round(v, 6) for v in points], [170., 287.5, axis])

    def test_corners_missing(self):
        self.rows = [r for r in self.rows if r['part'] != '06D-04']
        with self.assertRaisesRegex(ValueError, 'Changed port inventory'):
            self.check()

    def test_corners_corrupt(self):
        # Moving both sides together passes a mate-only test. The web line must reject it.
        for corner, old in [('C1 inner', 432.269664), ('C2 inner', 479.247009)]:
            with self.subTest(corner=corner):
                rows = sum(plan.schedule().values(), [])
                for r in rows:
                    if r['path'] == corner:
                        r['centre'][0] = old
                with self.assertRaisesRegex(ValueError, 'Off route'):
                    acceptance.check_changes(rows, self.paths)

    def test_skew_present(self):
        self.check()
        cases = [r for r in self.rows if r['part'] in ('02D-10', '02D-11')]
        self.assertEqual(len(cases), 4)
        for r in cases:
            self.assertEqual(r['diameter'], 30.4)
            self.assertGreater(r['diameter'], 30.195453)

    def test_skew_missing(self):
        self.rows = [r for r in self.rows if r['part'] != '02D-11']
        with self.assertRaisesRegex(ValueError, 'Changed port inventory'):
            self.check()

    def test_skew_corrupt(self):
        next(r for r in self.rows if r['part'] == '02D-10')['diameter'] = 30.19
        with self.assertRaisesRegex(ValueError, 'C3 normal bore'):
            self.check()

    def test_webs_present(self):
        self.check()
        self.assertEqual(len(self.rows), 53)
        aux = [r for r in self.rows if r['path'].endswith('auxiliary')]
        self.assertEqual(len(aux), 27)
        panels = plan.stock()
        self.assertEqual(sum(panels[r['part']]['role'] == 'Half-lapped grid' for r in aux), 19)

    def test_webs_missing(self):
        self.rows = [r for r in self.rows if r['part'] != '01A-05']
        with self.assertRaisesRegex(ValueError, 'Changed port inventory'):
            self.check()

    def test_webs_corrupt(self):
        next(r for r in self.rows if r['part'] == '01A-05')['centre'][0] += 3
        with self.assertRaisesRegex(ValueError, 'Y web line mismatch'):
            self.check()

    def test_west_unconnected_ends(self):
        self.paths['West auxiliary'] = [(287.5, 280), (287.5, 3060)]
        with self.assertRaisesRegex(ValueError, 'Disconnected west'):
            self.check()

    def test_detached_cross_link(self):
        self.paths['S4 transverse'][0] = (2490, 1335)
        with self.assertRaisesRegex(ValueError, 'Disconnected cross-passage'):
            self.check()


class SectionTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for part, features in plan.schedule().items():
            if part not in {'06D-03', '06D-04', '05D-05', '06D-01', '02D-10', '02D-11',
                            '06D-09', '06D-10', '06D-11', '07D-01'}:
                # Synthetic sections with symmetric upper and lower steps, for
                # which the centroid stays fixed at Z 1400.
                area, old = {'01A-05': (946.51, 503762), '03D-01': (1148.77, 895772)}.get(
                    part, (1200, 1000000))
                for row in features:
                    self.rows.append(dict(part=part, path=row['path'], original_area=area, area=area-360,
                                          original_I=old, I=old-27000, original_centroid_z=1400,
                                          centroid_z=1400))

    def test_present(self):
        acceptance.sections(self.rows)
        self.assertEqual(len(self.rows), 33)
        # Unstepped 100 mm web minus the mid-depth 30 mm passage at the centre section.
        self.assertEqual(12*(100**3-30**3)/12, next(r['I'] for r in self.rows if r['part'] == '01D-04'))

    def test_missing(self):
        rows = [r for r in self.rows if r['part'] != '01A-05']
        with self.assertRaisesRegex(ValueError, 'Web section inventory'):
            acceptance.sections(rows)

    def test_corrupt(self):
        # A section with the same removed area can have a different moment.
        next(r for r in self.rows if r['part'] == '01A-05')['I'] -= 3000
        with self.assertRaisesRegex(ValueError, 'Web second moment'):
            acceptance.sections(self.rows)
