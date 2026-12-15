"""R12 collar sequence, editable data and replay evidence must agree."""

from copy import deepcopy
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_collar_cam as collar
from verify_collar_evidence import validate_stock, verify_evidence


class CollarIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((collar.ROOT / collar.PLAN).read_bytes())
        cls.coverage = collar.verify()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def test_sequence(self):
        self.assertEqual(self.coverage['job_count'], 9)
        self.assertEqual(self.coverage['verified_pilot_count'], 42)
        self.assertEqual(self.coverage['blocked_pilot_count'], 84)
        self.assertEqual({j['blank_id'] for j in self.coverage['jobs']},
                         {b['blank_id'] for b in self.plan['blanks']})

    def test_handoffs(self):
        for index in range(2):
            plan = deepcopy(self.plan)
            plan['manual_handoffs'].pop(index)
            self.reject_plan(plan, 'Missing manual handoff')
            for field in ('park_at_saved_xyz', 'tool_change', 'preserve_xy_datum',
                          'reset_tool_z_at_stock_top', 'wait_for_operator_start'):
                with self.subTest(index=index, field=field):
                    plan = deepcopy(self.plan)
                    plan['manual_handoffs'][index][field] = False
                    self.reject_plan(plan, 'Incomplete manual handoff')

    def reject_plan(self, plan, diagnostic):
        path = self.directory / 'sequence.json'
        path.write_text(json.dumps(plan))
        with patch.object(collar, 'PLAN', path), self.assertRaisesRegex(ValueError, diagnostic):
            collar.verify()

    def test_stage_order_and_tools(self):
        plan = deepcopy(self.plan)
        plan['stages'].reverse()
        self.reject_plan(plan, 'Expected separate fixture')
        for i in range(3):
            plan = deepcopy(self.plan)
            plan['stages'][i]['tool_diameter_mm'] += 1
            self.reject_plan(plan, 'Expected separate fixture')

    def test_blank_binding(self):
        for field, value, reason in (
            ('park_xyz_mm', [1, 2, 3], 'original park changed'),
            ('source_sha256', '0' * 64, 'source identity changed'),
            ('collar_fcstd', 'other.FCStd', 'different collar job'),
            ('programmed_pilots', 0, 'plan omits a scheduled pilot'),
            ('blank_id', self.plan['blanks'][1]['blank_id'], 'omits or duplicates'),
        ):
            with self.subTest(field=field):
                plan = deepcopy(self.plan)
                plan['blanks'][0][field] = value
                self.reject_plan(plan, reason)

    def test_missing_preview(self):
        with patch.object(collar, 'JOBS', self.directory), self.assertRaisesRegex(ValueError, 'inventory differs'):
            collar.verify()

    def test_editable_only_drift(self):
        setup = collar.load_setup(collar.ROOT)
        fixture = setup.fixtures['01C']
        name = 'Maryport_R12_01C_Collar_Pilots.FCStd'
        path = self.directory / name
        for target, reason in [('Locations', 'Editable drill locations'), ('Document.xml', 'Editable park')]:
            with self.subTest(member=target):
                with ZipFile(collar.ROOT / collar.JOBS / name) as src, ZipFile(path, 'w') as dst:
                    for member in src.namelist():
                        data = src.read(member)
                        if member == target == 'Locations':
                            x, = struct.unpack_from('<d', data, 4)
                            data = data[:4] + struct.pack('<d', x + 1) + data[12:]
                        if member == target == 'Document.xml':
                            data = data.replace(b'G0 X304.5 Y5.0', b'G0 X404.5 Y5.0')
                        dst.writestr(member, data)
                with self.assertRaisesRegex(ValueError, reason):
                    collar.verify_job(path, setup.eligible['01C'], fixture, setup.sources[collar.FIXING_SCHEDULE])

    def test_noop_replay(self):
        runner = ['bash', collar.ROOT / 'scripts/run_collar_pilot_regression.sh', self.directory]
        result = subprocess.run(runner, env={**os.environ, 'FREECAD_CMD': '/bin/true'},
                                capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing fresh collar stock report', result.stderr)
        self.assertFalse(list(self.directory.iterdir()))
        (self.directory / 'Collar_Pilot_Coverage.json').write_text(json.dumps(self.coverage))
        (self.directory / 'Collar_Pilot_Stock.json').write_text('{"run_id": "earlier"}')
        with self.assertRaisesRegex(ValueError, 'Stale collar stock report'):
            verify_evidence(self.directory)

    def test_evidence_integrity(self):
        proof = dict(max_xyz_bound_delta_mm=0, missing_plywood_mm3=0, excess_plywood_mm3=0)
        controls = dict(editable_pilot=True, editable_park=True, moved_model=True, moved_clone=True)
        stock = dict(sequence_sha256=self.coverage['sequence_sha256'], pilot_count=42,
                     freecad_version='1.0.0', negative_controls=controls, jobs=[])
        for job in self.coverage['jobs']:
            results = [dict(joint_id=p['joint_id'], part_id=p['part_id'], removed_mm3=27,
                            approved_void_mm3=27, volume_delta_mm3=0, inset_void_samples=40)
                       for p in job['pilots']]
            parts = [dict(part_id=part, model=proof, clone=proof) for part in {p['part_id'] for p in results}]
            stock['jobs'].append(dict(blank_id=job['blank_id'], sha256=job['sha256'], results=results,
                                      source_sha256=job['expected_archived_job_sha256'],
                                      saved_parts=parts, recomputed_parts=parts))
        validate_stock(self.coverage, stock)
        for mutate, diagnostic in (
            (lambda s: s.update(sequence_sha256='stale'), 'sequence changed'),
            (lambda s: s['negative_controls'].clear(), 'negative controls'),
            (lambda s: s['jobs'].pop(), 'blank inventory'),
            (lambda s: s['jobs'][0].update(sha256='changed'), 'source or preview'),
            (lambda s: s['jobs'][0].update(source_sha256='changed'), 'source or preview'),
            (lambda s: s['jobs'][0]['results'].pop(), 'unexpected replayed pilot'),
            (lambda s: s['jobs'][0]['results'][0].update(s['jobs'][0]['results'][1]), 'unexpected replayed pilot'),
            (lambda s: s['jobs'][0]['results'][0].update(volume_delta_mm3=1), 'void evidence'),
            (lambda s: s['jobs'][0]['saved_parts'].clear(), 'saved_parts evidence'),
        ):
            with self.subTest(case=diagnostic):
                changed = deepcopy(stock)
                mutate(changed)
                with self.assertRaisesRegex(ValueError, diagnostic):
                    validate_stock(self.coverage, changed)
