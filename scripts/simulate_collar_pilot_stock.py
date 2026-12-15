"""Replay the saved collar drill's material removal in FreeCAD's solid kernel."""

import hashlib
import json
import math
import os
import runpy
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part

from collar_native_controls import check_negative_controls
from verify_collar_cam import JOBS, ROOT, SOURCE, load_setup, require


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stock_bounds(stock):
    box = stock.BoundBox
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def load_material_check():
    # Reuse the qualified missing/excess material test without loading any
    # bytecode or accepting a replacement supplied by the candidate package.
    module = ROOT / SOURCE / 'Regression/approved_features.py'
    require(sha256(module) == '3c73e13e58c347a7c058f7e5d8707bbfbbcc8d52da37de66b8fe6cbfcc5c0ed1',
            'Unexpected R12 material comparison module')
    return runpy.run_path(str(module))['compare_material']


def motions(operation):
    return [(cmd.Name, dict(cmd.Parameters)) for cmd in operation.Path.Commands if not cmd.Name.startswith('(')]


def recompute(preview):
    """A valid cached path must also survive a fresh editable FreeCAD solve."""
    operations = (preview.CollarPilotDrill, preview.CollarPilotPark)
    saved = [motions(op) for op in operations]
    for obj in (*preview.JobCollarPilots.Model.Group, *operations):
        obj.touch()
    preview.recompute()
    invalid = [obj.Name for obj in preview.Objects if 'Invalid' in obj.State]
    require(not invalid, f'Invalid FreeCAD objects after recompute: {invalid}')
    for op, before in zip(operations, saved, strict=True):
        require(op.Active and 'Up-to-date' in op.State and before and motions(op) == before,
                f'{op.Name}: recomputed motions differ from the saved path')


def check_parts(preview, source, pilots, compare):
    expected = {pilot.part_id for pilot in pilots}
    parts = [obj for obj in preview.Objects if obj.TypeId == 'Part::Feature']
    require(len(parts) == len(expected) and {p.PartID for p in parts} == expected,
            'Missing, extra or duplicated collar model part')
    clones = preview.JobCollarPilots.Model.Group
    require(len(clones) == len(parts), 'Incorrect collar model clone count')
    evidence = []
    for part in parts:
        identity = part.PartID
        reference = source.getObject('Part' + identity.replace('-', '_'))
        require(reference and part.Name == reference.Name and
                part.ApprovedSolidSHA256 == reference.ApprovedSolidSHA256,
                f'{identity}: collar preview source changed')
        linked = [clone for clone in clones if clone.Objects == [part]]
        require(len(linked) == 1, f'{identity}: expected exactly one linked collar CAM clone')
        evidence.append({'part_id': identity, 'model': compare(part.Shape, reference.Shape, identity),
                         'clone': compare(linked[0].Shape, reference.Shape, f'{identity} CAM clone')})
    return evidence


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


def replay_blank(entry, rows, preview_path, compare):
    blank = entry['blank_id']
    source_path = ROOT / SOURCE / entry['source_fcstd']
    source_doc = App.openDocument(str(source_path))
    preview = App.openDocument(str(preview_path))
    try:
        # Check both sides of the solve. A recompute can silently repair a stale clone.
        saved_parts = check_parts(preview, source_doc, rows, compare)
        recompute(preview)
        solved_parts = check_parts(preview, source_doc, rows, compare)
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
            x, y, entry_z = row.entry_xyz_mm
            context = f"{blank} {row.joint_id}"
            matches = [cut for cut in cuts if math.hypot(cut['X'] - x, cut['Y'] - y) <= 0.002]
            require(len(matches) == 1, f'{context}: expected one saved drill cycle')
            cut = matches[0]
            require(abs(cut['Z'] - (entry_z - row.depth_mm)) < 1e-6, f'{context}: tip depth changed')
            part = source_doc.getObject('Part' + row.part_id.replace('-', '_'))
            proof = sweep(stock, part.Shape, cut['X'], cut['Y'], cut['Z'], radius, angle, entry_z, context)
            results.append({'joint_id': row.joint_id, 'part_id': row.part_id, **proof})
        return {'blank_id': blank, 'sha256': sha256(preview_path), 'source_sha256': sha256(source_path),
                'saved_parts': saved_parts, 'recomputed_parts': solved_parts, 'results': results}
    finally:
        App.closeDocument(preview.Name)
        App.closeDocument(source_doc.Name)


def main():
    setup = load_setup(ROOT)
    compare = load_material_check()
    results = []
    with TemporaryDirectory(prefix='maryport-native-collar-') as directory:
        for entry in setup.entries:
            blank = entry['blank_id']
            preview_path = Path(directory) / entry['collar_fcstd']
            shutil.copyfile(ROOT / JOBS / entry['collar_fcstd'], preview_path)
            results.append(replay_blank(entry, setup.eligible[blank], preview_path, compare))
            print(f'PASS: {blank} recomputed drill and park, models, clones and stock replay', flush=True)
        controls = check_negative_controls(setup, Path(directory), recompute, check_parts, compare)

    count = sum(len(job['results']) for job in results)
    report = Path(os.environ['MARYPORT_COLLAR_STOCK_REPORT'])
    report.write_text(json.dumps({'run_id': report.parent.name,
                                  'engine': 'FreeCAD Part/OpenCascade local solid stock subtraction',
                                  'freecad_version': '.'.join(App.Version()[:3]),
                                  'scope': 'Saved and recomputed collar jobs and approved local voids',
                                  'sequence_sha256': setup.sequence_sha256, 'pilot_count': count,
                                  'negative_controls': controls, 'jobs': results}, indent=2) + '\n', encoding='utf-8')
    print(f'PASS: replayed {count} collar pilot voids in {len(results)} blanks', flush=True)


if __name__ == '__main__':
    main()
