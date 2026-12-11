"""A saved CAM job must cut every eligible collar pilot in the right place."""

import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from verify_collar_cam import FIXING_SCHEDULE, JOBS, ROOT, collar_inventory, load_source, verify_job


class CollarCamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schedule, fixtures, sources = load_source(ROOT)
        eligible, _ = collar_inventory(schedule)
        cls.pilots = eligible['01C']
        cls.fixture = next(item for item in fixtures['jobs'] if item['blank_id'] == '01C')
        cls.original = ROOT / JOBS / 'Maryport_R12_01C_Collar_Pilots.FCStd'
        cls.source_sha = sources[FIXING_SCHEDULE]

    def reject_changed_job(self, member, modify, diagnostic):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / self.original.name
            with ZipFile(self.original) as original, ZipFile(candidate, 'w') as changed:
                for name in original.namelist():
                    data = original.read(name)
                    if name == member:
                        lines = data.decode().splitlines()
                        modify(lines)
                        data = ('\n'.join(lines) + '\n').encode()
                    changed.writestr(name, data)
            with self.assertRaisesRegex(ValueError, diagnostic):
                verify_job(candidate, self.pilots, self.fixture, self.source_sha)

    def mutate_drill_path(self, modify, diagnostic):
        def mutate(lines):
            first_drill = next(i for i, line in enumerate(lines) if line.startswith('G81 '))
            modify(lines, first_drill)

        self.reject_changed_job('CollarPilotDrill.nc', mutate, diagnostic)

    def test_saved_path_is_accepted(self):
        checked = verify_job(self.original, self.pilots, self.fixture, self.source_sha)['pilots']
        self.assertEqual({item['joint_id'] for item in checked}, {pilot.joint_id for pilot in self.pilots})

    def test_missing_pilot_is_rejected(self):
        def omit(lines, index):
            del lines[index - 1:index + 1]

        self.mutate_drill_path(omit, 'Missing, extra or incomplete collar drill cycles')

    def test_shifted_pilot_is_rejected(self):
        def shift(lines, index):
            for i in (index - 1, index):
                words = lines[i].split()
                lines[i] = ' '.join(f'X{float(word[1:]) + 1:.6f}' if word.startswith('X') else word for word in words)

        self.mutate_drill_path(shift, 'Unexpected or duplicate collar bore')

    def test_shallow_pilot_is_rejected(self):
        def make_shallow(lines, index):
            words = lines[index].split()
            lines[index] = ' '.join('Z-8.000000' if word.startswith('Z') else word for word in words)

        self.mutate_drill_path(make_shallow, 'changed drill tip depth')

    def test_missing_park_is_rejected(self):
        self.reject_changed_job('CollarPilotPark.nc', list.clear, 'return to the archived tool-change park')
