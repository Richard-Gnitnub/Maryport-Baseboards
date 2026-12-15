"""S1 blank handoff. Keep the full lower edge until each web is refixtured."""

import json
import sys
from zipfile import ZipFile

from r13.profile_checks import RADIUS, read_segments
from r14 import cam
from r14.plan import digest, require, stock
from s1 import sheet
from verify_profile_controls import (
    check_tabs,
    compare_fields,
    operations,
    prop,
    reference_archive,
    tab_schedules,
)

# R15 native square lower rebates, assembly X extents before the S1 change.
LIMITS = {
    "09B-03": (433.4369455858234, 465.59659550805765),
    "01C-02": (433.4371120606375, 465.5965283922572),
}
FILES = {k: f"Maryport_S1_{k[:3]}_Tabs.FCStd" for k in LIMITS}


def inputs(r14):
    """Accept only the two source jobs and models covered by the R14 replay."""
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
    for part in LIMITS:
        key = part[:3]
        name = f"Sheet_{part[:2]}/Maryport_R14_{key}_Tabs.FCStd"
        (job,) = [row for row in report["jobs"] if row["path"] == name]
        (seq,) = [row for row in report["sequence"] if row["blank"] == key]
        original = verified("cam/" + name)
        model = verified("breps/" + part + ".brep")
        stages = ["fixture_T1", "pause_secure_stock"]
        if key == "01C":
            stages.extend(("pause_change_to_T2", "collar", "pause_change_to_T1"))
        stages.extend(("relief_T1", "pause_after_park", "profile_T1"))
        require(
            digest(original) == job["sha256"]
            and job["stock"]["passed"]
            and job["bores"]["passed"]
            and seq["sheet"] == name
            and seq["stages"] == stages
            and job["operation"] == seq["through_operation"]
            and seq["park"] == ([304.5, 5, 10] if key == "01C" else [270.5, 5, 10])
            and seq["collar_job"]
            == (
                "sources/R12/collar-pilot-jobs/Maryport_R12_01C_Collar_Pilots.FCStd"
                if key == "01C"
                else None
            ),
            "R14 web setup sequence",
        )
        result[part] = (original, model, dict(seq, sheet=FILES[part], supersedes=name))
    return result


def region(part):
    """New stock rectangle in the registered sheet frame, including the whole rebate."""
    a, b = LIMITS[part]
    matrix = stock()[part]["rigid_transform"]
    points = [[r[0] * x + r[2] * z + r[3] for r in matrix[:2]] for x, z in ((a, 1350), (b, 1362))]
    return [min(u, v) for u, v in zip(*points)] + [max(u, v) for u, v in zip(*points)]


def tab(part):
    return "Tabs" + part.replace("-", "_")


def coverage(part, raw):
    """An uninterrupted cutter tangent must span the rebate at every layer.

    The web masks use the locked sheet rotations. C runs up the sheet. D runs
    left. Test the whole retained region, not just one witness in each finger.
    """
    segments = read_segments(raw)
    require(segments, "Missing S1 rough profile")
    # In this rotated frame u runs along the bottom edge and v points inwards.
    u, v = (1, 0) if part == "09B-03" else (0, 1)
    bounds = region(part)
    lo, hi, bottom = bounds[u], bounds[u + 2], bounds[v]
    levels = [-1.5 * i for i in range(1, 9)]
    full = set()
    error = 0.0
    for a, b in segments:
        # Include the tool radius around the retained rectangle.
        if max(a[u], b[u]) < lo - RADIUS or min(a[u], b[u]) > hi + RADIUS:
            continue
        if min(a[v], b[v]) > bottom + 12 + RADIUS:
            continue
        require(max(a[v], b[v]) <= bottom - RADIUS + 0.000002, "S1 rough profile cuts lower stock")
        if abs(a[2] - b[2]) < 0.000002 and min(a[u], b[u]) <= lo and max(a[u], b[u]) >= hi:
            z = min(levels, key=lambda d: abs(a[2] - d))
            delta = max(abs(a[v] + RADIUS - bottom), abs(b[v] + RADIUS - bottom), abs(a[2] - z))
            require(delta <= 0.000002, "S1 rough tangent changed")
            error = max(error, delta)
            full.add(z)
    require(full == set(levels), "Incomplete S1 lower profile")
    return {"levels_mm": levels, "max_error_mm": error, "bounds_mm": bounds}


def motions(path):
    result = {}
    with ZipFile(path) as z:
        objects, _ = operations(z)
        for name in ("JobFixture", "Job"):
            group = objects[prop(objects[name], "Operations").get("value")]
            for item in prop(group, "Group"):
                key = item.get("value")
                obj = objects[key]
                active = obj.find("Properties/Property[@name='Active']/*")
                require(
                    key not in result and (active is None or active.get("value") == "true"),
                    "Unexpected or inactive web path",
                )
                result[key] = z.read(prop(obj, "Path").get("file")).decode()
    return result


def omit_rebate(part, raw):
    """Drop only R14's eight local detours. Everything else must survive."""
    x, y, xx, yy = region(part)
    keep = []
    count = 0
    for line in raw.splitlines():
        words = line.split()
        if words and words[0] in ("G1", "G2", "G3"):
            values = {w[0]: float(w[1:]) for w in words[1:]}
            if (
                "X" in values
                and "Y" in values
                and x - RADIUS - 0.000002 <= values["X"] <= xx + 0.000002
                and y - RADIUS - 0.000002 <= values["Y"] <= yy + 0.000002
            ):
                count += 1
                continue
        keep.append(line)
    # R14 uses two arcs on 09B. 01C breaks each arc into seven chords.
    require(count == (6 if part == "09B-03" else 18) * 8, "Unrecognised lower rebate")
    return "\n".join(keep) + "\n"


def retained(part, before, after):
    name = tab(part)
    require(list(before) == list(after) and name in after, "S1 rough operation order")
    check = coverage(part, after[name])
    sheet.compare({**before, name: omit_rebate(part, before[name])}, after)
    return check


def _tabs(path, source, schedule):
    with ZipFile(path) as job, ZipFile(source) as old:
        objects, order = operations(job)
        original, expected = operations(old)
        require(order == expected and set(schedule) == set(order), "S1 rough tab inventory")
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


def replay(folder, r14):
    """Host-side saved-path replay after the native worker, on both complete blanks."""
    # Verify every retained input before importing the original stock routines.
    manifest = cam.ROOT / "baselines/R12/holding_tabs_manifest.json"
    require(
        digest(manifest) == "72df1093cff1158f1715f35773154cf3bb3a17bcbfa8ad5c8e0811b47d2f189a",
        "Unexpected R12 manifest",
    )
    files = json.loads(manifest.read_bytes())["files"]
    require(
        len(files) == 324 and all(digest(cam.SOURCE / f["path"]) == f["sha256"] for f in files),
        "Changed R12 inputs",
    )
    out = folder / "rough.json"
    records = json.loads(out.read_bytes())
    fixtures = {
        j["blank_id"]: j for j in json.loads((cam.SOURCE / "FixturePlan.json").read_bytes())["jobs"]
    }
    plans = cam.plan()
    with reference_archive() as package:
        schedules = tab_schedules(package)
    directory = str(cam.SOURCE / "Regression")
    sys.path.insert(0, directory)
    try:
        from stock_regression import group_openings

        openings, _ = group_openings(cam.SOURCE / "Approved_Openings.json")
        for part, (source, _, _) in inputs(r14).items():
            key = part[:3]
            fixture = fixtures[key]
            name = fixture["path"]
            job = dict(plans[key], path=FILES[part])
            path = folder / FILES[part]
            _tabs(path, source, schedules[name])
            records[part].update(cam._sheet((folder, job, fixture, openings.get(name, []))))
            records[part]["wiring"] = cam.stored_gauges(folder, job)
    finally:
        sys.path.remove(directory)
    out.write_text(json.dumps(records, indent=2, allow_nan=False) + "\n")


def _check_retention(part, source, row):
    """No loss of tabs, other contours, fixture steps or wiring from the R14 replay."""
    old, new = source["stock"], row["stock"]
    name = tab(part)
    fields = (
        "stock_mm",
        "active_operation_names",
        "features",
        "approved_openings",
        "fixture_stage",
    )
    require(
        all(old[field] == new[field] for field in fields)
        and [x["z_mm"] for x in old["cut_layers"]] == [x["z_mm"] for x in new["cut_layers"]]
        and source["bores"]["operations"] == row["bores"]["operations"]
        and source["gauges"] == row["wiring"],
        "S1 rough fixture or bore drift",
    )

    def contour(job):
        return {item["operation"]: item for item in job["perimeters"]}

    prior, current = contour(old), contour(new)
    require(
        set(prior) == set(current)
        and len(current) == len(new["perimeters"])
        and all(prior[k] == current[k] for k in current if k != name)
        and current[name]["tabs"] == prior[name]["tabs"] == 4
        and current[name]["combined_tab_clearance_min_mm"] > 0.03
        and current[name]["part_fraction_connected_below_tabs"] > 0.995,
        "S1 rough tab or companion profile drift",
    )


def validate(folder, r14):
    """Reconcile both native replays, source handoffs and seven-layer blank evidence."""

    def read(path):
        require(path.is_file() and not path.is_symlink(), "Missing S1 rough evidence")
        return digest(path)

    out = folder / "rough.json"
    files = {out.name: read(out)}
    records = json.loads(out.read_bytes())
    require(set(records) == set(LIMITS), "Incomplete rough web records")
    plans = cam.plan()
    sources = inputs(r14)
    upstream = json.loads((r14 / "cam/cam.json").read_bytes())["jobs"]
    for part, (source, model, sequence) in sources.items():
        record = records[part]
        job = dict(plans[part[:3]], path=FILES[part])
        path = folder / FILES[part]
        files[path.name] = read(path)
        stock = record["stock"]
        bores = record["bores"]
        require(
            record["sequence"] == sequence
            and record["source_sha256"] == digest(source)
            and record["model_sha256"] == digest(model)
            and files[path.name] == record["sheet_sha256"] == stock["sha256"] == bores["sha256"]
            and record["models_and_clones"] == (3 if part == "09B-03" else 13)
            and record["original_profile"] == "REJECTED"
            and 0 <= record["max_difference_mm3"] < 0.0001,
            "S1 rough identity",
        )
        require(
            stock["passed"]
            and bores["passed"]
            and stock["path"] == bores["path"] == path.name
            and len(stock["cut_layers"]) == 7
            and len(stock["fixture_stage"]["screws"]) == 6
            and len(stock["perimeters"]) == (3 if part == "09B-03" else 13)
            and [(o["name"], o["depth_mm"], o["bores_checked"]) for o in bores["operations"]]
            == [
                (o["operation"], o["depth_mm"], len(o["bores"]))
                for o in job["approved_bore_operations"]
            ]
            and record["wiring"] == cam.stored_gauges(folder, job),
            "S1 rough retention or wiring",
        )
        (original,) = [job for job in upstream if job["path"] == sequence["supersedes"]]
        _check_retention(part, original, record)
        saved = retained(part, motions(source), motions(path))
        solved = record["recomputed"]
        require(
            record["saved"] == saved
            and saved["levels_mm"] == solved["levels_mm"]
            and saved["bounds_mm"] == solved["bounds_mm"]
            and 0 <= solved["max_error_mm"] <= 0.000002,
            "S1 rough replay",
        )
    return files
