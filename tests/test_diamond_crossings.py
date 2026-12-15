"""MP-GEO-002. The coverage denominator must retain every full R13 web lap."""
from collections import Counter
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r13 import web
from r15 import crossings


class CrossingTests(unittest.TestCase):
    def test_present(self):
        rows = crossings.inventory()
        crossings.validate(rows)
        self.assertEqual(45, len(rows))
        self.assertEqual(45, len({r['id'] for r in rows}))
        self.assertEqual(rows, sorted(rows, key=lambda r: (r['module'], r['x'], r['y'], r['id'])))
        # R13 obtains laps by inverting the sheet projection of each envelope.
        # Compare both web identities and the centre at every historical root.
        expected = {(r['part'], r['mate']): r['crossing'][:2] for r in web.plan().values()
                    if web.GRID[r['part']]['stock_normal'][0] == 1}
        self.assertEqual(set(expected), {(r['a'], r['b']) for r in rows})
        for row in rows:
            a, b = row['a'], row['b']
            self.assertEqual(row['id'], a+'/'+b)
            self.assertLess(math.dist((row['x'], row['y']), expected[a, b]), 1e-6)
            for part in (a, b):
                self.assertIn('_'+row['module']+'Web', web.GRID[part]['cad_object'])
        used = {r[k] for r in rows for k in ('a', 'b')}
        self.assertEqual({'01D-07', '05B-04'}, web.GRID.keys()-used)
        self.assertEqual({'01D-07': 'S6', '05B-04': 'C3A'}, crossings.END_WEBS)
        counts = Counter(r['module'] for r in rows)
        self.assertEqual({'C1A': 6, 'C1B': 8, 'C2A': 6, 'C2B': 9, 'C3A': 1, 'C3B': 5,
                          'C4': 3, 'S1': 2, 'S3': 1, 'S4': 2, 'S5': 2, 'S6': 0},
                         {m: counts[m] for m in crossings.MODULES})
        self.assertEqual({'03D-04/09B-03', '03D-02/03D-07', '01D-02/04D-06'},
                         {r['id'] for r in rows if r['installed']})

    def test_missing(self):
        rows = crossings.inventory()
        for subset in ([], rows[1:], [r for r in rows if not r['installed']]):
            with self.assertRaisesRegex(ValueError, 'Missing crossing'):
                crossings.validate(subset)
        # Deleting an unmatched end web leaves the apparent 45-site count intact.
        stock = crossings.stock()
        del stock['01D-07']
        with patch.object(crossings, 'stock', return_value=stock):
            with self.assertRaisesRegex(ValueError, 'Incomplete grid inventory'):
                crossings.inventory()

    def test_corrupt(self):
        rows = crossings.inventory()
        s1 = next(r for r in rows if r['module'] == 'S1' and r['installed'])
        others = [r for r in rows if r is not s1]
        for change in ({'installed': False}, {'installed': 1}, {'module': 'C2A'},
                       {'a': s1['b'], 'b': s1['a']}, {'b': '01C-02'}, {'a': '06D-01'}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'Wrong crossing identity'):
                crossings.validate(others+[dict(s1, **change)])
        for x in (s1['x']+.1, math.nan, math.inf):
            with self.assertRaisesRegex(ValueError, 'Moved crossing'):
                crossings.validate(others+[dict(s1, x=x)])
        # A duplicate, a mating cheek or a non-crossing end web cannot fill a vacancy.
        for row in (others[0], dict(s1, a='06D-01', id='06D-01/09B-03'),
                    dict(s1, b='01D-07', id='03D-04/01D-07')):
            with self.assertRaisesRegex(ValueError, 'Duplicate or unknown crossing'):
                crossings.validate(others+[row])
        with self.assertRaisesRegex(ValueError, 'R13 half-lap register'):
            crossings._check_roots(others+[dict(s1, y=s1['y']+1)])
