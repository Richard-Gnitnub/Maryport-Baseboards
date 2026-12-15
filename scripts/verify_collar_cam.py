"""Verify the saved collar drill stage against the R12 fixing schedule."""

import argparse
import hashlib
import io
import json
import math
import re
import struct
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
PLAN = Path('baselines/R12/collar_pilot_sequence.json')
MANIFEST = Path('baselines/R12/holding_tabs_manifest.json')
SOURCE = Path('sources/R12/nine-sheet-holding-tabs/files')
JOBS = Path('sources/R12/collar-pilot-jobs')
FIXING_SCHEDULE = 'Approved_Features/FixingScheduleCoverage.json'
FIXTURE_PLAN = 'FixturePlan.json'
UPPER = 'Smaller drill on upper face'
REVERSE = 'Smaller drill on reverse face'
FORMED = 'Separate stock allowance or formed-part setup'
STOCK_BLOCK = 'BLOCKED: CAD stock thickness and entry datum differ from the nominal blank'
REVERSE_BLOCK = 'BLOCKED: reverse-face datum and fixture have not been verified'
FORMED_BLOCK = 'BLOCKED: formed part has no verified stock setup or blank coordinates'
POSITION_TOLERANCE = 0.002
DEPTH_TOLERANCE = 0.000001
TOKEN = re.compile(r'([A-Z])([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)')


@dataclass(frozen=True)
class Pilot:
    joint_id: str
    part_id: str
    blank_id: str
    entry_xyz_mm: tuple[float, float, float] | None
    diameter_mm: float
    depth_mm: float
    status: str


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected, tolerance=DEPTH_TOLERANCE):
    return math.isclose(actual, expected, rel_tol=0, abs_tol=tolerance)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_source(root):
    manifest = json.loads((root / MANIFEST).read_bytes())
    report = {}
    documents = []
    for name in (FIXING_SCHEDULE, FIXTURE_PLAN):
        archived = next((entry for entry in manifest['files'] if entry['path'] == name), None)
        content = (root / SOURCE / name).read_bytes()
        signature = digest(content)
        require(archived and len(content) == archived['bytes'] and signature == archived['sha256'],
                f'{name} differs from the imported R12 manifest.')
        documents.append(json.loads(content))
        report[name] = signature
    fixing, fixtures = documents
    return fixing, fixtures, report


def collar_inventory(fixing):
    eligible = defaultdict(list)
    blocked = []
    joint_ids = set()
    counts = Counter()
    for row in fixing['fixing_cuts']:
        joint_id = row['joint_id']
        if not joint_id.startswith('Collar '):
            continue
        require(joint_id not in joint_ids, f'Duplicate collar pilot: {joint_id}.')
        joint_ids.add(joint_id)
        point = row.get('blank_entry_xyz_mm')
        diameter, depth = row['diameter_mm'], row['depth_mm']
        require(row['purpose'] == 'pilot' and diameter == 2 and depth == 9,
                f'{joint_id}: source pilot definition changed.')
        source_status = row['status']
        counts[source_status] += 1
        axial = row.get('blank_inward_axis')
        if source_status == UPPER:
            require(point and axial == [0, 0, -1], f'{joint_id}: invalid top-face source datum.')
            require(point[2] in (0, -0.04), f'{joint_id}: unclassified top-face stock entry.')
            status = 'PASS: matched saved top-face CAM' if point[2] == 0 else STOCK_BLOCK
        elif source_status == REVERSE:
            require(point and axial == [0, 0, 1], f'{joint_id}: invalid reverse-face source datum.')
            status = REVERSE_BLOCK
        else:
            require(source_status == FORMED and point is None,
                    f'{joint_id}: unclassified collar pilot setup.')
            status = FORMED_BLOCK
        pilot = Pilot(joint_id, row['part_id'], row['blank_id'], tuple(point) if point else None,
                      diameter, depth, status)
        if source_status == UPPER and point[2] == 0:
            eligible[pilot.blank_id].append(pilot)
        else:
            blocked.append(pilot)
    require(counts == {UPPER: 48, REVERSE: 60, FORMED: 18}, 'R12 collar source inventory changed.')
    require(len(eligible) == 9 and sum(map(len, eligible.values())) == 42,
            'Expected 42 top-face pilots across nine verified blank datums.')
    require(Counter(pilot.status for pilot in blocked) == {STOCK_BLOCK: 6, REVERSE_BLOCK: 60, FORMED_BLOCK: 18},
            'Unexpected blocked collar setup inventory.')
    return eligible, blocked


def check_sequence(plan):
    stages = plan['stages']
    require(plan['schema_version'] == 1 and plan['revision'] == 'R12' and plan['status'] == 'PREVIEW', 'Wrong sequence revision or status')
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
        require(all(step.get(key) is True for key in ('park_at_saved_xyz', 'tool_change', 'preserve_xy_datum',
                                                  'reset_tool_z_at_stock_top', 'wait_for_operator_start')),
                f"Incomplete manual handoff before {step['before']}")


@dataclass(frozen=True)
class CollarSetup:
    entries: list[dict]
    eligible: dict[str, list[Pilot]]
    blocked: list[Pilot]
    fixtures: dict[str, dict]
    sources: dict[str, str]
    sequence_sha256: str


def load_setup(root):
    """Match both manual handoffs and every blank to the independent source records."""
    fixing, fixtures, sources = load_source(root)
    eligible, blocked = collar_inventory(fixing)
    fixtures = {item['blank_id']: item for item in fixtures['jobs']}
    plan_data = (root / PLAN).read_bytes()
    plan = json.loads(plan_data)
    check_sequence(plan)
    require(plan['fixing_schedule_sha256'] == sources[FIXING_SCHEDULE] and
            plan['fixture_plan_sha256'] == sources[FIXTURE_PLAN], 'Plan source hashes changed')
    entries = plan['blanks']
    require(len(entries) == len(eligible) and {entry['blank_id'] for entry in entries} == set(eligible),
            'Sequence omits or duplicates a collar blank')
    for entry in entries:
        blank = entry['blank_id']
        fixture = fixtures[blank]
        require(entry['collar_fcstd'] == f'Maryport_R12_{blank}_Collar_Pilots.FCStd',
                f'{blank}: sequence points at a different collar job than the coverage check')
        source = f'Sheet_{blank[:2]}/Maryport_R12_{blank}_Tabs.FCStd'
        require(entry['source_fcstd'] == fixture['path'] == source and
                digest((root / SOURCE / source).read_bytes()) == entry['source_sha256'] == fixture['file_sha256'],
                f'{blank}: source identity changed')
        require(fixture['fixture_stage']['manual_job_boundary'] is True and
                entry['park_xyz_mm'] == fixture['fixture_stage']['park_xyz_mm'], f'{blank}: original park changed')
        require(entry['programmed_pilots'] == len(eligible[blank]), f'{blank}: plan omits a scheduled pilot')
    return CollarSetup(entries, eligible, blocked, fixtures, sources, digest(plan_data))


def prop(obj, name):
    node = obj.find(f"./Properties/Property[@name='{name}']/*")
    require(node is not None, f'{obj.get("name")}: missing {name}.')
    return node


def value(obj, name):
    return prop(obj, name).attrib['value']


def verify_placement(obj, *, z=0):
    actual = prop(obj, 'Placement').attrib
    expected = {'Px': 0, 'Py': 0, 'Pz': z, 'Q0': 0, 'Q1': 0, 'Q2': 0, 'Q3': 1}
    require(all(close(float(actual[field]), amount, 1e-5) for field, amount in expected.items()),
            f'{obj.get("name")}: placement differs from the original stock datum.')


def path_commands(archive, obj):
    raw = archive.read(prop(obj, 'Path').attrib['file']).decode('utf-8')
    yield from parse_commands(raw.splitlines())


def parse_commands(lines):
    for line in lines:
        command, _, args = line.partition('(')[0].partition(';')[0].strip().partition(' ')
        if not command:
            continue
        params = {}
        for part in args.split():
            match = TOKEN.fullmatch(part)
            require(match is not None, f'Malformed saved CAM parameter: {part}.')
            axis, number = match.groups()
            require(axis not in params, f'Duplicate CAM parameter: {axis}.')
            params[axis] = float(number)
            require(math.isfinite(params[axis]), f'Non-finite CAM parameter: {part}.')
        feed = params.pop('F', 0)
        require(feed == 0, 'Unqualified preview contains a programmed feed rate.')
        yield command, params


def check_drill_path(commands, pilots, fixture):
    """Replay each saved G81 cycle as an XY-centred vertical cut and retract."""
    park_height = fixture['fixture_stage']['park_xyz_mm'][2]
    require(commands[:3] == [('G0', {'Z': park_height}), ('G90', {}), ('G98', {})],
            'Drill path must start at clearance in absolute mode with full retraction.')
    require(commands[-3:] == [('G80', {}), ('G0', {'Z': park_height}), ('G0', {'Z': park_height})],
            'Drill path must cancel the cycle and retract before parking.')
    travel = commands[3:-3]
    require(len(travel) == 2 * len(pilots), 'Missing, extra or incomplete collar drill cycles.')
    stock_x, stock_y = fixture['stock_xy_mm']
    remaining = list(pilots)
    checked = []
    for approach, cycle in zip(travel[::2], travel[1::2], strict=True):
        require(approach[0] == 'G0' and set(approach[1]) == {'X', 'Y'},
                'Each collar pilot requires an XY approach at clearance height.')
        command, params = cycle
        require(command == 'G81' and set(params) == {'X', 'Y', 'Z', 'R'},
                'Each collar pilot must have one explicit vertical G81 cycle.')
        point = params['X'], params['Y']
        require(math.dist(point, [approach[1]['X'], approach[1]['Y']]) <= DEPTH_TOLERANCE,
                'Collar drill cycle moved away from its clearance approach.')
        matching = [p for p in remaining if math.dist(point, p.entry_xyz_mm[:2]) <= POSITION_TOLERANCE]
        require(len(matching) == 1, f'Unexpected or duplicate collar bore at {point}.')
        pilot, = matching
        remaining.remove(pilot)
        bottom = pilot.entry_xyz_mm[2] - pilot.depth_mm
        require(close(params['Z'], bottom), f'{pilot.joint_id}: changed drill tip depth.')
        require(close(params['R'], park_height), f'{pilot.joint_id}: changed retraction height.')
        radius = pilot.diameter_mm / 2
        require(radius <= point[0] <= stock_x - radius and radius <= point[1] <= stock_y - radius,
                f'{pilot.joint_id}: drill cuts outside the blank.')
        require(params['Z'] > -fixture['thickness_mm'], f'{pilot.joint_id}: drill pierces the blank.')
        clearances = [math.dist(point, [screw['x'], screw['y']]) - radius
                      - max(screw['head_diameter_mm'], screw['shank_diameter_mm']) / 2
                      for screw in fixture['fixture_stage']['screws']]
        clearance = min(clearances)
        require(clearance > POSITION_TOLERANCE, f'{pilot.joint_id}: drill intersects fixture screw envelope.')
        checked.append({**asdict(pilot), 'saved_cycle_xyz_mm': [*point, params['Z']],
                        'modelled_screw_clearance_mm': round(clearance, 4)})
    return checked


def verify_job(path, pilots, fixture, fixing_sha256):
    data = path.read_bytes()
    with ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) and 'Document.xml' in names, 'Invalid native CAM document inventory.')
        root = ElementTree.fromstring(archive.read('Document.xml'))
        objects = {obj.attrib['name']: obj for obj in root.findall('./ObjectData/Object')}
        native_jobs = [name for name, obj in objects.items()
                       if obj.find("./Properties/Property[@name='Proxy']/Python[@module='Path.Main.Job']") is not None]
        require(native_jobs == ['JobCollarPilots'], 'Unexpected extra or missing native CAM job.')
        job = objects['JobCollarPilots']
        require(value(job, 'SourceCAMPath') == fixture['path']
                and value(job, 'SourceCAMSHA256') == fixture['file_sha256']
                and value(job, 'SourceFixingsSHA256') == fixing_sha256,
                'Collar CAM must identify its archived blank and fixing schedule.')
        post = job.find("./Properties/Property[@name='PostProcessor']/CustomEnumList")
        require(post is not None and [item.attrib['value'] for item in post] == ['']
                and value(job, 'PostProcessorArgs') == '' and value(job, 'PostProcessorOutputFile') == '',
                'Collar preview must have no configured postprocessor.')
        operations = objects[value(job, 'Operations')]
        ordered = [link.attrib['value'] for link in prop(operations, 'Group')]
        require(ordered == ['CollarPilotDrill', 'CollarPilotPark'], 'Unexpected collar CAM operation order.')
        drill, park = (objects[name] for name in ordered)
        require(all(value(operation, 'Active') == 'true' for operation in (drill, park)),
                'A collar drilling or parking operation is inactive.')

        stock = objects[value(job, 'Stock')]
        expected_size = (*fixture['stock_xy_mm'], fixture['thickness_mm'])
        actual_size = [float(value(stock, name)) for name in ('Length', 'Width', 'Height')]
        require(all(close(actual, expected) for actual, expected in zip(actual_size, expected_size, strict=True)),
                'Collar CAM stock dimensions differ from the archived blank.')
        verify_placement(stock, z=-expected_size[2])
        for obj in (job, drill, park):
            verify_placement(obj)

        controller_name = value(drill, 'ToolController')
        tools = objects[value(job, 'Tools')]
        require([link.attrib['value'] for link in prop(tools, 'Group')] == [controller_name]
                and value(park, 'ToolController') == controller_name,
                'Collar CAM must be a dedicated single-tool job.')
        require([entry.attrib['value'] for entry in prop(job, 'Fixtures')] == ['G54'],
                'Collar CAM must keep the original G54 work coordinate system.')
        tool_controller = objects[controller_name]
        require(all(float(value(tool_controller, field)) == 0 for field in
                    ('VertFeed', 'HorizFeed', 'VertRapid', 'HorizRapid', 'SpindleSpeed')),
                'Collar preview must have no production feeds or spindle speed.')
        tool = objects[value(tool_controller, 'Tool')]
        require(value(tool, 'ShapeName') == 'drill' and value(tool, 'BitShape') == 'drill.fcstd'
                and value(tool, 'BitBody') in objects
                and close(float(value(tool, 'Diameter')), 2, 0.0001)
                and close(float(value(tool, 'TipAngle')), 118, 0.0001),
                'Collar CAM must use the portable Ø2 mm, 118-degree tip drill.')
        require(close(float(value(drill, 'FinalDepth')), -9), 'Collar drilling operation depth changed.')
        require(prop(drill, 'Proxy').get('module') == 'Path.Op.Drilling'
                and prop(park, 'Proxy').get('module') == 'Path.Op.Custom',
                'Collar drill or park is no longer an editable native operation.')
        checked = check_drill_path(list(path_commands(archive, drill)), pilots, fixture)
        x, y, z = fixture['fixture_stage']['park_xyz_mm']
        expected_park = [('G0', {'Z': z}), ('G0', {'X': x, 'Y': y})]
        require(list(path_commands(archive, park)) == expected_park,
                'Collar CAM must retract and return to the archived tool-change park.')

        # FreeCAD saves the editable locations separately from the cached drill path.
        raw = archive.read(prop(drill, 'Locations').attrib['file'])
        require(len(raw) == 4 + 24 * len(pilots) and struct.unpack_from('<I', raw)[0] == len(pilots)
                and Counter(struct.iter_unpack('<ddd', raw[4:])) == Counter(p.entry_xyz_mm for p in pilots),
                'Editable drill locations differ from the fixing schedule.')
        require(value(park, 'Source') == '0' and
                list(parse_commands(line.attrib['value'] for line in prop(park, 'Gcode'))) == expected_park,
                'Editable park differs from the archived tool-change park.')
    return {'sha256': digest(data), 'pilots': checked}


def verify(root=ROOT):
    setup = load_setup(root)
    expected = {entry['collar_fcstd']: entry['blank_id'] for entry in setup.entries}
    actual = {path.name for path in (root / JOBS).glob('*.FCStd')}
    require(actual == set(expected),
            f'Collar job inventory differs: missing {sorted(set(expected) - actual)}, extra {sorted(actual - set(expected))}.')
    jobs = []
    for name, blank in sorted(expected.items()):
        path = root / JOBS / name
        require(not path.is_symlink() and path.resolve() == path.absolute(), f'{name}: redirected collar source.')
        try:
            native = verify_job(path, setup.eligible[blank], setup.fixtures[blank], setup.sources[FIXING_SCHEDULE])
        except (ValueError, KeyError, BadZipFile, ElementTree.ParseError) as exc:
            raise ValueError(f'{name}: {exc}') from exc
        jobs.append({'path': (JOBS / name).as_posix(), 'blank_id': blank,
                     'expected_archived_job_sha256': setup.fixtures[blank]['file_sha256'], **native})
    return {'sequence_sha256': setup.sequence_sha256, 'source_sha256': setup.sources,
            'job_count': len(jobs),
            'verified_pilot_count': sum(len(job['pilots']) for job in jobs),
            'blocked_pilot_count': len(setup.blocked), 'jobs': jobs,
            'blocked_pilots': [asdict(pilot) for pilot in setup.blocked]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    arguments = parser.parse_args()
    try:
        report = verify()
        if arguments.report:
            arguments.report.parent.mkdir(parents=True, exist_ok=True)
            arguments.report.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'FAIL: collar CAM coverage: {exc}', file=sys.stderr)
        return 1
    print(f"PASS: {report['verified_pilot_count']} top-face pilots in {report['job_count']} saved collar CAM jobs")
    print('BLOCKED: 6 unresolved stock datums, 60 reverse-face pilots and 18 formed-part pilots')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
