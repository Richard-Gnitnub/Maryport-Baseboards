"""The S1 removal of E affects exactly one allowance and two profile detours."""

import json
from zipfile import ZipFile

from r13.profile_checks import RADIUS, check_material, read_segments
from r14.plan import digest, require
from s1 import rough, sheet
from verify_profile_controls import check_tabs, compare_fields, operations

E = "02D-04"
# R13 rough outlines in each approved sheet frame. X at leading edge, X at
# notch root and bottom Y. The E recess spanned Z 1387.5 to 1412.5 in S1.
TIPS = {
    "06D-11": (19.9920931, 32.013363, 873.317),
    "07D-01": (19.99212138, 32.0133578, 20.010),
}
NAMES = {"06D-11": "Frame_S1JoinC1_S1", "07D-01": "Frame_S1JoinS1_C2"}
COUNTS = {E: 10, "06D-11": 12, "07D-01": 15}
FILES = {p: f"Maryport_S1_{p[:3]}_Tabs.FCStd" for p in COUNTS}
OFFSET = 0.035
EPS = 0.000002


def inputs(r14):
    hashes = json.loads((r14 / "verified.json").read_bytes())["reports"]

    def verified(name):
        path = r14 / name
        require(
            path.is_file() and not path.is_symlink() and digest(path) == hashes[name],
            "Invalid R14 input " + name,
        )
        return path

    report = json.loads(verified("cam/cam.json").read_bytes())
    require(
        report["status"] == "PASS"
        and report["manufacturing"] == "BLOCKED"
        and report["freecad"] == "1.0.0"
        and report["occt"] == "7.7.2",
        "R14 CAM evidence",
    )
    result = {}
    for part, filename in FILES.items():
        key = part[:3]
        name = f"Sheet_{part[:2]}/Maryport_R14_{key}_Tabs.FCStd"
        (job,) = [row for row in report["jobs"] if row["path"] == name]
        (seq,) = [row for row in report["sequence"] if row["blank"] == key]
        source = verified("cam/" + name)
        model = None if part == E else verified(f"breps/{part}.brep")
        stages = ["fixture_T1", "pause_secure_stock"]
        collar = None
        if key in ("02D", "06D"):
            stages += ["pause_change_to_T2", "collar", "pause_change_to_T1"]
            collar = (
                f"sources/R12/collar-pilot-jobs/Maryport_R12_{key}_Collar_Pilots.FCStd"
            )
        if key in ("02D", "07D"):
            stages += ["relief_T1", "pause_after_park"]
        require(
            job["sha256"] == digest(source)
            and job["stock"]["passed"]
            and job["bores"]["passed"]
            and seq["sheet"] == name
            and seq["stages"] == stages + ["profile_T1"]
            and seq["collar_job"] == collar
            and seq["park"] == [303.5, 5, 10]
            and job["operation"] == seq["through_operation"] == "ApprovedBores002",
            "Unrecognised R14 cheek handoff",
        )
        result[part] = (source, model, dict(seq, sheet=filename, supersedes=name), job)
    return result


def coverage(part, raw):
    """Require an uninterrupted tangent across the filled recess at all eight depths."""
    x, root, y = TIPS[part]
    tangent = x - RADIUS - OFFSET
    levels = [-1.5 * i for i in range(1, 9)]
    spans = []
    segments = read_segments(raw)
    for a, b in segments:
        if max(a[1], b[1]) < y + 37.5 - RADIUS or min(a[1], b[1]) > y + 62.5 + RADIUS:
            continue
        if min(a[0], b[0]) > root + RADIUS:
            continue
        require(max(a[0], b[0]) <= tangent + EPS, "Profile cuts restored cheek")
        if a[1] <= y + 37.5 - RADIUS and b[1] >= y + 62.5 + RADIUS:
            require(
                max(abs(a[0] - tangent), abs(b[0] - tangent), abs(a[2] - b[2])) <= EPS,
                "Cheek tangent or depth changed",
            )
            spans.append(a[2])
    require(
        len(spans) == len(levels)
        and all(abs(a - b) <= EPS for a, b in zip(spans, levels)),
        "Missing cheek profile pass",
    )
    check_material(part, segments)
    return {"levels_mm": levels, "tangent_x_mm": tangent, "offset_mm": OFFSET}


def without_recess(part, raw):
    """Remove just the R14 notch moves from the comparison path. K uses chordal arcs."""
    x, root, y = TIPS[part]
    keep = []
    omitted = 0
    for line in raw.splitlines():
        words = line.split()
        if words and words[0] in ("G1", "G2", "G3"):
            values = {w[0]: float(w[1:]) for w in words[1:]}
            if (
                "X" in values
                and "Y" in values
                and x - RADIUS - OFFSET - EPS <= values["X"] <= root
                and y + 37.5 - EPS <= values["Y"] <= y + 62.5 + EPS
            ):
                omitted += 1
                continue
        keep.append(line)
    require(
        omitted == 8 * (6 if part == "06D-11" else 18), "Unexpected R14 front recess"
    )
    return "\n".join(keep) + "\n"


def retained(part, before, after):
    expected = before.copy()
    name = rough.tab(part)
    require(name in before and len(before) > 1, "Missing R14 profile")
    if part == E:
        del expected[name]
        result = {"removed": name}
    else:
        require(name in after, "Missing cheek operation")
        result = coverage(part, after[name])
        expected[name] = without_recess(part, before[name])
    require(list(after) == list(expected), "Changed S1 operations")
    sheet.compare(expected, after)
    return result


def tabs(part, path, source, schedule):
    if part != E:
        return rough._tabs(path, source, schedule)
    with ZipFile(path) as job, ZipFile(source) as old:
        objects, order = operations(job)
        original, expected = operations(old)
        require(
            len(schedule[rough.tab(E)]) == 6
            and set(expected) == set(schedule)
            and order == [k for k in expected if k != rough.tab(E)]
            and set(original) - set(objects)
            == {"Part02D_04", "Clone003", "Profile02D_04", "Tabs02D_04"}
            and not (set(objects) - set(original)),
            "E allowance removal",
        )
        for name in order:
            check_tabs(job, objects[name], schedule[name])
            compare_fields(
                original[name],
                objects[name],
                "Placement",
                "Base",
                "PartID",
                "ToolController",
                "Radius",
                "SegmentationFactor",
            )
