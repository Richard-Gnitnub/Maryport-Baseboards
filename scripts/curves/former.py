"""Build and replay the ten complete corner blanks and twelve independent T4 setups."""

import json
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from curves import former_profile as profile
from curves import former_seats as seats
from curves import former_slots as slots
from curves.source import MODEL, SHA
from r13.profile import CONSOLE, WHEEL_SHA256
from r14 import cam
from r14.plan import ROOT, digest, require
from run_s1_cam import inputs
from s1 import sheet, sockets
from verify_profile_controls import (
    check_tabs,
    compare_fields,
    operations,
    prop,
    reference_archive,
    tab_schedules,
)

# Group by measured replay time. Keep each seat setup with its source blank.
GROUPS = {
    "Formers-a": ("03A", "09A", "01B"),
    "Formers-b": ("05A", "04A", "02A"),
    "Formers-c": ("08A", "01A", "06A", "02B"),
}
ORDER = sorted(slots.SHEETS, key=lambda k: -len(slots.parts(k)))


def read(path):
    return json.loads(path.read_bytes())


def name(blank):
    return f"Maryport_Curves_{blank}.FCStd"


def sources(results):
    """Resolve each active R13/R14 setup by its verified hash and sequence."""

    def prior(key, filename):
        root = results / key
        hashes = read(root / "verified.json")["reports"]
        require(hashes[filename] == digest(root / filename), "Prior CAM register changed")
        return read(root / filename)

    original = prior("R13", "profiles/profile.json")
    wiring = prior("R14", "cam/cam.json")
    rows = {}
    for blank in slots.SHEETS:
        (stage,) = [r for r in wiring["sequence"] if r["blank"] == blank]
        changed = blank in ("01A", "02A")
        folder = results / ("R14/cam" if changed else "R13/profiles")
        (job,) = [
            r for r in (wiring if changed else original)["jobs"] if r["path"] == stage["sheet"]
        ]
        path = folder / job["path"]
        require(
            digest(path) == job["sha256"]
            and not stage["collar_job"]
            and stage["stages"]
            == [
                "fixture_T1",
                "pause_secure_stock",
                *(["relief_T1", "pause_after_park"] if changed else []),
                "profile_T1",
            ],
            "Changed parent setup " + blank,
        )
        rows[blank] = (path, job, stage)
    return rows


def launch(results, out, work, blank, source):
    scratch = work / blank
    scratch.mkdir()
    path, job, _ = source
    env = dict(
        os.environ,
        HOME=str(scratch),
        QT_QPA_PLATFORM="offscreen",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        S1_WHEEL=str(work / "wheel"),
        S1_ROUGH_OUT=str(out.resolve()),
        S1_ROUGH_R14=str((results / "R14").resolve()),
        NATIVE=str(ROOT / "scripts/curves/former_native.py"),
        BLANK=blank,
        PRIOR_CAM=str(path.resolve()),
        PRIOR_HASH=job["sha256"],
        NEW_CAM=name(blank),
    )
    for key in ("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
        env.pop(key, None)
    log = out / (blank + ".log")
    with log.open("xb") as stream:
        proc = subprocess.run(
            [env["FREECAD_CMD"], "-c"],
            input=CONSOLE.encode(),
            cwd=scratch,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=1800,
            check=False,
        )
    require(proc.returncode == 0, f"Corner former {blank} failed, see {log}")


def archive(path, expected):
    """Read only operations reached from the active fixture and cutting job links."""
    paths = {}
    with ZipFile(path) as z:
        objects, _ = operations(z)
        for job, plan in (("JobFixture", list(sockets.PLAN[:3])), ("Job", expected)):
            group = objects[prop(objects[job], "Operations").get("value")]
            order = [e.get("value") for e in prop(group, "Group").iter("Link")]
            require(order == plan, "Unexpected corner setup order")
            for key in order:
                obj = objects[key]
                active = obj.find("Properties/Property[@name='Active']/*")
                require(
                    key not in paths and (active is None or active.get("value") == "true"),
                    "Inactive or duplicate operation " + key,
                )
                paths[key] = z.read(prop(obj, "Path").attrib["file"]).decode()
    return paths


def holding(path, original, profiles):
    with reference_archive() as z:
        schedule = tab_schedules(z)[original]
    moves = []
    with ZipFile(cam.SOURCE / original) as source, ZipFile(path) as candidate:
        ref, order = operations(source)
        objects, after = operations(candidate)
        require(order == after and set(order) == set(schedule), "Changed corner profile inventory")
        for key in order:
            before = schedule[key]
            points = before
            if key in profiles:
                points = list(map(tuple, profiles[key]["tabs"]))
                profile.check_tabs(before, points)
                moves.extend(
                    {"operation": key, "old_mm": a, "new_mm": b, "distance_mm": math.dist(a, b)}
                    for a, b in zip(before, points, strict=True)
                    if a != b
                )
            check_tabs(candidate, objects[key], points)
            compare_fields(
                ref[key],
                objects[key],
                "Base",
                "PartID",
                "ToolController",
                "Radius",
                "SegmentationFactor",
            )
    return moves


def drilling(blank):
    """The new register must neither remove prior clearances nor disturb R14 wiring."""
    if blank in ("01A", "02A"):
        job = cam.plan()[blank]
    else:
        (job,) = [
            j
            for j in read(cam.FEATURES / "Feature_Cut_Plan.json")["jobs"]
            if j["blank_id"] == blank
        ]
    job["path"] = name(blank)
    (spec,) = job["approved_bore_operations"]
    require(spec["operation"] == "ApprovedBores001" and spec["depth_mm"] == -12, "Former bores")
    for part in slots.parts(blank):
        for row in slots.pairs(part).values():
            x, y = slots.project(part, row["seat"])
            spec["bores"].append(
                {"part_id": part, "x_mm": x, "y_mm": y, "diameter_mm": 3.5, "bottom_z_mm": -12}
            )
        points = [
            (b["x_mm"], b["y_mm"])
            for b in spec["bores"]
            if b["part_id"] == part and b["diameter_mm"] == 3.5 and b["bottom_z_mm"] == -12
        ]
        for ref in seats.axes(part).values():
            (point,) = [p for p in points if math.dist(ref["sheet"], p) < 1.0e-5]
            points.remove(point)
        require(not points, "Unmatched clearance on " + part)
    return job


def stock(out, blank, fixture, openings, profiles, path, stage, slots_added, base):
    job = drilling(blank)
    for row in openings:
        if row["part_id"] in slots.parts(blank):
            revised = profiles[row["operation"]]
            row.update(
                native_boundary=revised["native_boundary"],
                area_mm2=revised["area_mm2"],
                native_tabs_xyz=revised["tabs"],
            )
    report = cam._sheet((out, job, fixture, openings))
    replay = report["stock"]
    (op,) = report["bores"]["operations"]
    n = len(job["approved_bore_operations"][0]["bores"])
    require(
        replay["active_operation_names"] == stage["after"]
        and replay["sha256"] == digest(path)
        and len(replay["fixture_stage"]["screws"]) == 6
        and len(replay["cut_layers"]) == 7
        and len(replay["approved_openings"]) == len(openings)
        and len(replay["perimeters"]) == sum(k.startswith("Tabs") for k in stage["after"])
        and [r["operation"] for r in replay["features"]] == ["ApprovedBores001", *slots_added]
        and [r["openings"] for r in replay["features"]] == [n] + [1] * len(slots_added)
        and all(r["floor_mm"] == -12 for r in replay["features"])
        and op["bores_checked"] == n
        and op["minimum_floor_coverage"] >= 0.983
        and op["outside_area_mm2"] < 0.15
        and op["depth_mm"] == -12,
        "Corner stock replay failed " + blank,
    )
    if blank in ("01A", "02A"):
        report["gauges"] = cam.stored_gauges(out, job)
        require(report["gauges"] == base["gauges"], "Changed R14 wire routes")
    return report


def verify_seats(out, blank, evidence):
    require(set(evidence) == set(slots.parts(blank)), "Corner T4 scope")
    for part, row in evidence.items():
        path = out / seats.filename(part)
        require(
            digest(path) == row["sha256"]
            and seats.archived(path, part) == row["signature"]
            and row["rejected"]
            == [
                "Missing T4 cycle",
                "Misplaced T4 seat",
                "Wrong T4 cycle",
                "T4 missing manual stop or park",
            ],
            "Invalid T4 evidence",
        )
        for mode in ("saved", "recomputed"):
            proof = row[mode]
            require(
                set(proof["cycles"]) == set(seats.axes(part))
                and proof["displacement_mm3"] <= proof["residual_mm3"] < 0.0001,
                "Missing T4 stock replay " + part,
            )
            for k, expected in seats.axes(part).items():
                c = proof["cycles"][k]["cut"]
                require(
                    math.dist((c["X"], c["Y"]), expected["local"]) < 1.0e-6 and c["Z"] == -2.1,
                    "Unregistered T4 seat " + k,
                )


def replay(out, blank, source):
    from stock_regression import group_openings

    parent, job, setup = source
    path = out / name(blank)
    native = read(out / (blank + ".json"))
    require(digest(path) == native["sha256"], "Changed corner sheet")
    (fixture,) = [
        r for r in read(cam.SOURCE / "FixturePlan.json")["jobs"] if r["blank_id"] == blank
    ]
    original = fixture["path"]
    stage = fixture["fixture_stage"]
    old = archive(parent, stage["after"])
    gaps = slots.prior_gaps(blank, old)
    parts = slots.parts(blank)
    extra = [k for p in parts for k in slots.stations(p)]
    stage["after"][1:1] = extra
    saved = archive(path, stage["after"])
    profiles = native["saved"]["profiles"]
    require(
        set(profiles) == {profile.name(p, b) for p in parts for b in (True, False)},
        "Missing contour",
    )
    stable = [
        k
        for k in old
        if k not in profiles
        and (k != "ApprovedBores001" or not any(slots.pairs(p) for p in parts))
    ]
    sheet.compare({k: old[k] for k in stable}, {k: saved[k] for k in stable})
    moves = holding(path, original, profiles)
    coverage = slots.replay(blank, saved)
    for mode in ("saved", "recomputed"):
        row = native[mode]
        sheet.compare(saved, row["paths"])
        require(
            slots.replay(blank, row["paths"]) == coverage
            and row["profiles"].keys() == profiles.keys(),
            "Corner paths changed",
        )
        for key, profile_row in row["profiles"].items():
            require(
                profile_row["tabs"] == profiles[key]["tabs"]
                and profile_row["min_gap_mm"] > 0.001
                and profile_row["max_error_mm"] < 0.065
                and len(profile_row["depth_mm"]) == 8,
                "Incomplete profile evidence " + key,
            )
    verify_seats(out, blank, native["seats"])
    openings, _ = group_openings(cam.SOURCE / "Approved_Openings.json")
    report = stock(out, blank, fixture, openings[original], profiles, path, stage, extra, job)
    report.update(previous_uncut_mm=gaps, sockets=coverage, tab_changes=moves)
    (out / (blank + "_stock.json")).write_text(json.dumps(report, allow_nan=False) + "\n")
    return {
        "blank": blank,
        "sheet": path.name,
        "supersedes": setup["sheet"],
        "prior_sha256": job["sha256"],
        "stages": setup["stages"],
        "park": setup["park"],
        "through": report["bores"]["operations"][0]["bores_checked"],
        "prior_missing": len(gaps),
        "slots": len(coverage),
        "moved_tabs": len(moves),
        "seats": sum(len(seats.axes(p)) for p in parts),
        "seat_setups": [seats.filename(p) for p in parts],
        "min_gap_mm": min(r["min_gap_mm"] for r in profiles.values()),
        "max_error_mm": max(r["max_error_mm"] for r in profiles.values()),
    }


def build(results, out, runtime, blanks):
    inputs()
    wheel = runtime / "shapely.whl"
    require(
        not out.resolve().is_relative_to(ROOT)
        and digest(wheel) == WHEEL_SHA256
        and digest(MODEL) == SHA,
        "Corner former inputs or output",
    )
    parents = sources(results)
    out.mkdir(parents=True)
    directory = str(cam.SOURCE / "Regression")
    sys.path.insert(0, directory)
    try:
        with tempfile.TemporaryDirectory(prefix="maryport-corner-") as temp:
            work = Path(temp)
            with ZipFile(wheel) as z:
                z.extractall(work / "wheel")
            with ThreadPoolExecutor(max_workers=3) as pool:
                tasks = {k: pool.submit(launch, results, out, work, k, parents[k]) for k in blanks}
                rows = []
                for k, task in tasks.items():
                    task.result()
                    rows.append(replay(out, k, parents[k]))
    finally:
        sys.path.remove(directory)
    return rows


def summarize(out, rows):
    """Apply the same complete inventory checks regardless of worker order."""
    require(sorted(r["blank"] for r in rows) == slots.SHEETS, "Missing or duplicate former")
    rows = sorted(rows, key=lambda r: ORDER.index(r["blank"]))
    jobs = sorted([name(k) for k in ORDER] + [seats.filename(k) for k in slots.PRIOR])
    metrics = {
        k: sum(row[k] for row in rows)
        for k in ("through", "prior_missing", "slots", "moved_tabs", "seats")
    }
    require(
        len(jobs) == 22
        and sorted(p.name for p in out.rglob("*.FCStd")) == jobs
        and not any(p.is_symlink() for p in out.rglob("*"))
        and metrics["prior_missing"] == 62
        and metrics["slots"] == 74
        and metrics["seats"] == 142
        and metrics["through"] == 177,
        "Corner former inventory",
    )
    return dict(
        status="PASS",
        manufacturing="BLOCKED",
        jobs=jobs,
        sequence=rows,
        model_sha256=SHA,
        wheel_sha256=WHEEL_SHA256,
        files={p.name: digest(p) for p in out.iterdir() if p.suffix in (".json", ".FCStd")},
        **metrics,
    )


def run(results, out, runtime):
    return summarize(out, build(results, out, runtime, ORDER))


def group_report(out, group, rows, commit):
    blanks = GROUPS[group]
    require([r["blank"] for r in rows] == list(blanks), "Wrong former group")
    files = []
    for row in rows:
        k = row["blank"]
        setups = [seats.filename(p) for p in slots.parts(k)]
        require(row["sheet"] == name(k) and row["seat_setups"] == setups, "Wrong former setups")
        files.extend((name(k), k + ".json", k + "_stock.json", *setups))
    require(
        all((out / f).is_file() and not (out / f).is_symlink() for f in files),
        "Missing former output",
    )
    return {
        "group": group,
        "commit": commit,
        "model": SHA,
        "wheel": WHEEL_SHA256,
        "sequence": rows,
        "hashes": {f: digest(out / f) for f in files},
    }


def assemble(out, reports, parents, commit):
    require(reports.keys() == GROUPS.keys(), "Missing or unexpected former group")
    rows = []
    for group, report in reports.items():
        batch = report["sequence"]
        require(report == group_report(out, group, batch, commit), "Stale former group " + group)
        for row in batch:
            require(
                row["prior_sha256"] == parents[row["blank"]][1]["sha256"], "Changed parent sheet"
            )
        rows.extend(batch)
    return summarize(out, rows)
