"""Validate fresh native replay evidence before publishing either collar report."""

from collections import Counter
import json
import math
from pathlib import Path
import sys

from verify_collar_cam import require, verify


def validate_stock(coverage, stock):
    require(stock['freecad_version'] == '1.0.0', 'Unqualified collar replay version')
    require(stock['sequence_sha256'] == coverage['sequence_sha256'], 'Replay sequence changed')
    require(stock['pilot_count'] == coverage['verified_pilot_count'] == 42, 'Incomplete pilot inventory')
    controls = stock['negative_controls']
    require(set(controls) == {'editable_pilot', 'editable_park', 'moved_model', 'moved_clone'}
            and all(controls.values()), 'Missing native collar negative controls')

    jobs = {job['blank_id']: job for job in stock['jobs']}
    require(len(jobs) == len(stock['jobs']) == coverage['job_count'] == 9
            and set(jobs) == {job['blank_id'] for job in coverage['jobs']}, 'Replay blank inventory changed')
    for job in coverage['jobs']:
        blank = job['blank_id']
        replay = jobs[blank]
        require(replay['source_sha256'] == job['expected_archived_job_sha256']
                and replay['sha256'] == job['sha256'], f'{blank}: replay source or preview changed')
        expected = Counter((row['joint_id'], row['part_id']) for row in job['pilots'])
        actual = Counter((row['joint_id'], row['part_id']) for row in replay['results'])
        require(expected == actual, f'{blank}: missing, duplicate or unexpected replayed pilot')
        for row in replay['results']:
            removed, void = row['removed_mm3'], row['approved_void_mm3']
            require(removed > 0 and void > 0 and row['inset_void_samples'] == 40
                    and 0 <= row['volume_delta_mm3'] <= 0.002
                    and math.isclose(abs(removed - void), row['volume_delta_mm3'], abs_tol=0.000002),
                    f"{row['joint_id']}: invalid collar void evidence")
        parts = {part_id for _, part_id in expected}
        for stage in ('saved_parts', 'recomputed_parts'):
            records = replay[stage]
            require(len(records) == len(parts) and {r['part_id'] for r in records} == parts,
                    f'{blank}: incomplete {stage} evidence')
            for record in records:
                for field in ('model', 'clone'):
                    proof = record[field]
                    require(0 <= proof['max_xyz_bound_delta_mm'] <= 0.0001
                            and proof['missing_plywood_mm3'] >= 0 and proof['excess_plywood_mm3'] >= 0
                            and proof['missing_plywood_mm3'] + proof['excess_plywood_mm3'] <= 0.002,
                            f"{record['part_id']}: invalid {stage} {field} evidence")


def verify_evidence(directory):
    coverage_path = directory / 'Collar_Pilot_Coverage.json'
    stock_path = directory / 'Collar_Pilot_Stock.json'
    require(stock_path.is_file() and not stock_path.is_symlink(), 'Missing fresh collar stock report')
    coverage = json.loads(coverage_path.read_bytes())
    # Re-read inputs after simulation. JSON converts coordinate tuples to lists.
    require(coverage == json.loads(json.dumps(verify())), 'Coverage differs from current saved collar jobs')
    stock = json.loads(stock_path.read_bytes())
    require(stock.pop('run_id', None) == directory.name, 'Stale collar stock report')
    validate_stock(coverage, stock)
    # Discard the transient run identifier so equal inputs produce reproducible evidence.
    stock_path.write_text(json.dumps(stock, indent=2, allow_nan=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    try:
        verify_evidence(Path(sys.argv[1]))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f'FAIL: collar replay evidence: {exc}') from exc
    print('PASS: matched fresh collar evidence to the sequence, saved jobs, parts and pilots')
