"""R13 must preserve the approved order of manual tool changes and every hold."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from r13 import sequence


class SequenceTests(unittest.TestCase):
    def test_present(self):
        schedule = sequence.schedule()
        sequence.validate(schedule)
        self.assertEqual(884, sum(r['evidence'] == 'BLOCKED' for r in schedule['fixings']))
        self.assertEqual(9, sum('collar' in r['stages'] for r in schedule['blanks']))

    def test_missing(self):
        schedule = sequence.schedule()
        del schedule['fixings'][0]
        with self.assertRaises(ValueError):
            sequence.validate(schedule)

    def test_corrupt(self):
        schedule = sequence.schedule()
        row = next(b for b in schedule['blanks'] if 'collar' in b['stages'])
        row['stages'].remove('pause_change_to_T1')
        with self.assertRaises(ValueError):
            sequence.validate(schedule)

    def test_unearned_formed_cycle(self):
        schedule = sequence.schedule()
        row = next(r for r in schedule['fixings'] if r['part_id'] == '09D-02'
                   and r['joint_id'].startswith('Collar '))
        row['evidence'] = 'collar'
        with self.assertRaises(ValueError):
            sequence.validate(schedule)
