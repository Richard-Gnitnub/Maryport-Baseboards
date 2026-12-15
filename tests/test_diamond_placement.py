"""Deliberately independent ideal joint and one-fault placement controls."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r15 import placement
from run_diamond_coverage import check_witnesses, schedule, summary


def fixture():
    # Synthetic isolated web pair. Nominal dimensions from R15_INTERNAL_GUSSETS.md,
    # independent C2A trial gap from the pre-placement FreeCAD record.
    def web():
        return dict(removed=3731.46302, bearing=404.357745, interference=0., central_loss=0.,
                    missing_land=0., prior_min=15.628,
                    bores=[dict(centre=[170., 890., 1400.], gap=16.180924)])
    arms = {k: dict(point=[x, y, 1350.], aligned=True, tongue=True, driver_hits=[], screw_hits=[])
            for k, x, y in [('E', 266.5, 890), ('N', 222.5, 934), ('W', 178.5, 890), ('S', 222.5, 846)]}
    first = dict(web(), prior_min=None, bores=[])
    return dict(id='A/B', module='C2A', x=222.5, y=890., a='A', b='B', installed=False,
                webs={'A': first, 'B': web()}, arms=arms, cheek_mm=169.57, edge_mm=88.65,
                obstacles=dict(insertion=[], routing=[], installed_screw=[], existing_access=[]))


class PlacementTests(unittest.TestCase):
    def test_present(self):
        row = fixture()
        self.assertEqual(placement.classify(row), dict(status='candidate', reasons=[], notes=[],
                                                      reduced_gap=False, wiring_mm=16.180924))
        row['installed'] = True
        self.assertEqual(placement.classify(row)['status'], 'installed')
        row.update(placement.classify(row))
        self.assertEqual(summary([row])['S6'], dict(installed=0, candidate=0, excluded=0, reduced_candidates=0))
        self.assertEqual(summary([row])['total']['installed'], 1)
        self.assertIn(b'A/B,C2A,A,B,222.5,890.0,True,installed', schedule([row]))

    def test_missing(self):
        for field, key in [('arms', 'E'), ('webs', 'A'), ('obstacles', 'insertion')]:
            row = fixture()
            del row[field][key]
            with self.assertRaisesRegex(ValueError, 'Missing'):
                placement.classify(row)
        row = fixture()
        row['webs']['B']['bores'] = []
        with self.assertRaisesRegex(ValueError, 'Missing wiring comparison'):
            placement.classify(row)

    def test_corrupt(self):
        for field, bad in [('aligned', False), ('tongue', False), ('driver_hits', ['brace']),
                           ('screw_hits', ['collar'])]:
            for arm in 'ENSW':
                row = fixture()
                row['arms'][arm][field] = bad
                self.assertEqual(placement.classify(row)['status'], 'excluded')
        row = fixture()
        row['arms']['N']['point'][1] += .2
        with self.assertRaisesRegex(ValueError, 'Incorrect fixing station'):
            placement.classify(row)

    def test_seating(self):
        for key, value in [('removed', 3700), ('central_loss', .1), ('missing_land', 1),
                           ('bearing', 404.3), ('interference', .001)]:
            for web in 'AB':
                row = fixture()
                row['webs'][web][key] = value
                self.assertEqual(placement.classify(row)['status'], 'excluded')
                row['installed'] = True
                with self.assertRaisesRegex(ValueError, 'Installed R15 joint failed'):
                    placement.classify(row)

    def test_boundaries_and_access(self):
        for edge in ('cheek_mm', 'edge_mm'):
            row = fixture()
            row[edge] = 0.
            self.assertEqual(placement.classify(row)['status'], 'excluded')
            row[edge] = float('nan')
            with self.assertRaisesRegex(ValueError, 'Invalid boundary distance'):
                placement.classify(row)
        for label in ('insertion', 'routing', 'installed_screw', 'existing_access'):
            row = fixture()
            row['obstacles'][label] = ['occupied']
            self.assertEqual(placement.classify(row)['status'], 'excluded')

    def test_wiring_limits(self):
        # New cuts retain the floor. Reductions must be visible to the reviewer.
        for prior, after, status in [(14., 14.36, 'candidate'), (14., 14.35999, 'excluded'),
                                     (30., 29., 'candidate'), (30., 30., 'candidate')]:
            row = fixture()
            row['webs']['B']['prior_min'] = prior
            row['webs']['B']['bores'][0]['gap'] = after
            self.assertEqual(placement.classify(row)['status'], status)

    def test_reduced_gap_candidate(self):
        row = fixture()
        row['webs']['B']['prior_min'] = 30.923
        result = placement.classify(row)
        self.assertEqual(result['status'], 'candidate')
        self.assertEqual(result['notes'], ['B · reduced minimum wiring clearance'])
        self.assertTrue(result['reduced_gap'])
        row.update(result)
        self.assertEqual(summary([row])['total']['reduced_candidates'], 1)
        self.assertIn('reduced minimum wiring clearance', schedule([row]).decode())
        row['installed'] = True
        with self.assertRaisesRegex(ValueError, 'Installed R15 joint failed'):
            placement.classify(row)
        row['installed'] = False
        row['edge_mm'] = 0
        self.assertEqual(placement.classify(row)['status'], 'excluded')
        row['edge_mm'] = 50.
        row['webs']['B']['bores'][0]['gap'] = 14.3599
        self.assertEqual(placement.classify(row)['status'], 'excluded')

    def test_witnesses(self):
        reduced = dict(id='04D-02/02C-01', status='candidate', reduced_gap=True, wiring_mm=16.953)
        twin = dict(id='03D-04/01C-02', y=1781.666666667, status='candidate')
        joint = dict(id='03D-02/01A-05', status='excluded', cheek_mm=0.,
                     obstacles=dict(insertion=['Module_C2AMatingCheek']))
        check_witnesses([twin, joint, reduced])
        with self.assertRaisesRegex(ValueError, 'Lost reduced-gap S4'):
            check_witnesses([twin, joint, dict(reduced, reduced_gap=False)])
        with self.assertRaisesRegex(ValueError, 'Lost free S1'):
            check_witnesses([dict(twin, status='excluded'), joint, reduced])
        with self.assertRaisesRegex(ValueError, 'Missed C2A mating'):
            check_witnesses([twin, dict(joint, status='candidate'), reduced])
        with self.assertRaisesRegex(ValueError, 'Missed C2A mating'):
            check_witnesses([twin, dict(joint, obstacles=dict(insertion=[])), reduced])
