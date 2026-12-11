"""Replay the saved collar drill's material removal in FreeCAD's solid kernel."""

import hashlib
import json
import math
import os
from collections import defaultdict
from pathlib import Path

import FreeCAD as App
import Part


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'sources/R12/nine-sheet-holding-tabs/files'
JOBS = ROOT / 'sources/R12/collar-pilot-jobs'
PLAN = ROOT / 'baselines/R12/collar_pilot_sequence.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_bytes())


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stock_bounds(stock):
    box = stock.BoundBox
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def check_sequence(plan):
    stages = plan['stages']
    require(plan['revision'] == 'R12' and plan['status'] == 'PREVIEW', 'Wrong sequence revision or status')
    require([(stage['id'], stage['document'], stage['freecad_job'], stage['tool_diameter_mm']) for stage in stages] == [
        ('fixture', 'source_fcstd', 'JobFixture', 3.175),
        ('collar_drill', 'collar_fcstd', 'JobCollarPilots', 2.0),
        ('profile', 'source_fcstd', 'Job', 3.175),
    ], 'Expected separate fixture, drill and profile jobs in that order')
    handoffs = plan['manual_handoffs']
    require([(step['after'], step['before'], step['workholding_change']) for step in handoffs] == [
        ('fixture', 'collar_drill', 'stage_1_screw_down'),
        ('collar_drill', 'profile', None),
    ], 'Missing manual handoff or original screw-down step')
    for step in handoffs:
        require(all(step[key] is True for key in ('park_at_saved_xyz', 'tool_change', 'preserve_xy_datum',
                                                  'reset_tool_z_at_stock_top', 'wait_for_operator_start')),
                f"Incomplete manual handoff before {step['before']}")


def sweep(stock, source_shape, x, y, tip_z, radius, angle, entry_z, context):
    """Cut a witness column from the blank and compare it with the original part void."""
    point = App.Vector(x, y, tip_z)
    tip_height = radius / math.tan(math.radians(angle / 2))
    cone = Part.makeCone(0, radius, tip_height, point)
    shoulder = point + App.Vector(0, 0, tip_height)
    cylinder = Part.makeCylinder(radius, entry_z - shoulder.z, shoulder)
    drill = cone.fuse(cylinder)
    # This narrow column bounds an individual pilot and excludes neighboring holes.
    witness = Part.makeCylinder(radius + 0.25, entry_z - tip_z + 0.25,
                                point - App.Vector(0, 0, 0.25))
    local_stock = witness.common(stock)
    remaining = local_stock.cut(drill)
    required_void = local_stock.cut(source_shape)
    removed = local_stock.Volume - remaining.Volume
    # Compare full volumes and sample the saved bore from the drill tip, through
    # the shoulder, to the surface. Direct intersections of coincident faces
    # produce slivers in OpenCascade even for identical cone and wall geometry.
    sample_z = (tip_z + tip_height / 4, tip_z + 3 * tip_height / 4,
                shoulder.z + 0.01, (shoulder.z + entry_z) / 2, entry_z - 0.01)
    material_samples = 0
    for z in sample_z:
        outer = min(radius, radius * (z - tip_z) / tip_height) - 0.002
        for direction in range(8):
            bearing = direction * math.tau / 8
            sample = App.Vector(x + outer * math.cos(bearing), y + outer * math.sin(bearing), z)
            material_samples += source_shape.isInside(sample, 1e-6, False)
    volume_delta = abs(required_void.Volume - removed)
    require(abs(removed - drill.Volume) < 0.002 and not material_samples and volume_delta < 0.002,
            f'{context}: expected void {required_void.Volume:.6f}, removed {removed:.6f}, '
            f'{material_samples} inset samples intersect approved material')
    return {'removed_mm3': round(removed, 6), 'approved_void_mm3': round(required_void.Volume, 6),
            'volume_delta_mm3': round(volume_delta, 6), 'inset_void_samples': len(sample_z) * 8}


def replay_blank(entry, rows, fixture):
    blank = entry['blank_id']
    require(entry['collar_fcstd'] == f'Maryport_R12_{blank}_Collar_Pilots.FCStd',
            f'{blank}: sequence points at a different collar job than the coverage check')
    source_path = SOURCE / entry['source_fcstd']
    preview_path = JOBS / entry['collar_fcstd']
    require(entry['source_fcstd'] == fixture['path'] and sha256(source_path) ==
            entry['source_sha256'] == fixture['file_sha256'], f'{blank}: source identity changed')
    require(fixture['fixture_stage']['manual_job_boundary'] and
            entry['park_xyz_mm'] == fixture['fixture_stage']['park_xyz_mm'], f'{blank}: original park changed')
    require(entry['programmed_pilots'] == len(rows), f'{blank}: plan omits a scheduled pilot')
    source_doc = App.openDocument(str(source_path))
    preview = App.openDocument(str(preview_path))
    try:
        job = preview.getObject('JobCollarPilots')
        operation = preview.getObject('CollarPilotDrill')
        original_stock = source_doc.getObject('JobFixture').Stock.Shape
        profile_stock = source_doc.getObject('Job').Stock.Shape
        stock = job.Stock.Shape
        require(all(abs(a - b) < 1e-6 for other in (original_stock, profile_stock)
                    for a, b in zip(stock_bounds(stock), stock_bounds(other))), f'{blank}: stock datum changed')
        tool = operation.ToolController.Tool
        radius = tool.Diameter.Value / 2
        angle = tool.TipAngle.Value
        require(abs(radius - 1.0) < 1e-6 and abs(angle - 118.0) < 1e-6,
                f'{blank}: saved drill geometry changed')
        cuts = [command.Parameters for command in operation.Path.Commands if command.Name == 'G81']
        require(len(cuts) == len(rows), f'{blank}: saved G81 count differs from fixing schedule')
        results = []
        for row in rows:
            x, y, entry_z = row['blank_entry_xyz_mm']
            context = f"{blank} {row['joint_id']}"
            matches = [cut for cut in cuts if math.hypot(cut['X'] - x, cut['Y'] - y) <= 0.002]
            require(len(matches) == 1, f'{context}: expected one saved drill cycle')
            cut = matches[0]
            require(abs(cut['Z'] - (entry_z - row['depth_mm'])) < 1e-6, f'{context}: tip depth changed')
            part = source_doc.getObject('Part' + row['part_id'].replace('-', '_'))
            proof = sweep(stock, part.Shape, cut['X'], cut['Y'], cut['Z'], radius, angle, entry_z, context)
            results.append({'joint_id': row['joint_id'], 'part_id': row['part_id'], **proof})
        return {'blank_id': blank, 'sha256': sha256(preview_path), 'source_sha256': sha256(source_path),
                'results': results}
    finally:
        App.closeDocument(preview.Name)
        App.closeDocument(source_doc.Name)


def main():
    plan = read_json(PLAN)
    check_sequence(plan)
    schedule = SOURCE / 'Approved_Features/FixingScheduleCoverage.json'
    fixture_path = SOURCE / 'FixturePlan.json'
    require(sha256(schedule) == plan['fixing_schedule_sha256'] and
            sha256(fixture_path) == plan['fixture_plan_sha256'], 'Plan source hashes changed')
    rows = defaultdict(list)
    for row in read_json(schedule)['fixing_cuts']:
        if (row['joint_id'].startswith('Collar ') and row['status'] == 'Smaller drill on upper face'
                and row['blank_entry_xyz_mm'][2] == 0):
            rows[row['blank_id']].append(row)
    fixtures = {item['blank_id']: item for item in read_json(fixture_path)['jobs']}
    entries = plan['blanks']
    require(len(entries) == len(rows) and {entry['blank_id'] for entry in entries} == set(rows),
            'Sequence omits or duplicates a collar blank')
    results = []
    for entry in entries:
        blank = entry['blank_id']
        results.append(replay_blank(entry, rows[blank], fixtures[blank]))
        print(f'PASS: {blank} collar stock replay ({len(rows[blank])} pilots)', flush=True)
    count = sum(len(job['results']) for job in results)
    report = Path(os.environ['MARYPORT_COLLAR_STOCK_REPORT'])
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({'engine': 'FreeCAD Part/OpenCascade local solid stock subtraction',
                                  'freecad_version': '.'.join(App.Version()[:3]),
                                  'scope': 'Saved drill cycles and approved local collar voids',
                                  'sequence_sha256': sha256(PLAN), 'pilot_count': count,
                                  'jobs': results}, indent=2) + '\n', encoding='utf-8')
    print(f'PASS: replayed {count} collar pilot voids in {len(results)} blanks', flush=True)


if __name__ == '__main__':
    main()
