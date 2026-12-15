"""Build editable corner wall sheet replacements and re-fixtured drills."""

import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from curves import wall_data as spec
from curves import wall_mill, wall_tools
from curves.source import MODEL, SHA
from r13.profile import CONSOLE, WHEEL_SHA256
from r14 import cam
from r14.plan import ROOT, digest, require
from s1 import rough
from s1.finishing import signature
from verify_collar_cam import parse_commands
from verify_profile_controls import reference_archive, tab_schedules


def replay(results, out):
    manifest = ROOT / "baselines/R12/holding_tabs_manifest.json"
    require(
        digest(manifest)
        == "72df1093cff1158f1715f35773154cf3bb3a17bcbfa8ad5c8e0811b47d2f189a",
        "Wrong CAM manifest",
    )
    files = spec.read(manifest)["files"]
    require(
        len(files) == 324
        and all(digest(cam.SOURCE / f["path"]) == f["sha256"] for f in files),
        "Changed R12 inputs",
    )
    fixtures = spec.fixtures()
    plans = {
        j["blank_id"]: j
        for j in spec.read(cam.SOURCE / "Approved_Features/Feature_Cut_Plan.json")[
            "jobs"
        ]
    }
    plans.update(cam.plan())
    with reference_archive() as z:
        schedule = tab_schedules(z)
    directory = str(cam.SOURCE / "Regression")
    sys.path.insert(0, directory)
    try:
        from stock_regression import group_openings

        openings, _ = group_openings(cam.SOURCE / "Approved_Openings.json")
        reports = {}
        for part, (src, sequence) in spec.jobs(results).items():
            k = part[:3]
            fixture = fixtures[k]
            path = out / sequence["sheet"]
            native = spec.read(out / (part + ".json"))
            require(
                native["sha256"] == digest(path)
                and native["source_sha256"] == digest(src)
                and native["sequence"] == sequence
                and native["saved"] == native["recomputed"] == "PASS"
                and native["models_and_clones"] == spec.COUNTS[k],
                "Stale wall report",
            )
            spec.tabs(part, path, src, schedule[fixture["path"]])
            before, saved = rough.motions(src), rough.motions(path)
            spec.retained(part, before, saved)
            controls(part, before, saved)
            for drop in (["02D-04"] if k == "02D" else []) + (
                [part] if part in spec.SUPPORTS else []
            ):
                fixture["fixture_stage"]["after"].remove(rough.tab(drop))
            job = dict(plans[k], path=path.name)
            report = cam._sheet((out, job, fixture, openings.get(fixture["path"], [])))
            stock = report["stock"]
            require(
                len(stock["fixture_stage"]["screws"]) == 6
                and len(stock["cut_layers"]) == 7
                and len(stock["perimeters"]) == spec.COUNTS[k],
                "Sheet retention",
            )
            reports[part] = {**native, **report}
    finally:
        sys.path.remove(directory)
    return reports


def controls(part, before, saved):
    """Reject the real parent, and separate damaged copies of each new sheet."""
    damaged = saved.copy()
    del damaged["FixturePark"]
    tests = [before, damaged]
    if part == "06D-05":
        for pid in spec.TIPS:
            key = rough.tab(pid)
            tests.append({**saved, key: before[key]})
    for trial in tests:
        try:
            spec.retained(part, before, trial)
        except ValueError:
            continue
        raise ValueError("Undetected wall stock fault")


def launch(work, out, results, batch):
    home = work / batch.split()[0]
    home.mkdir()
    env = dict(
        os.environ,
        HOME=str(home),
        QT_QPA_PLATFORM="offscreen",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        NATIVE=str(Path(__file__).with_name("wall_native.py").resolve()),
        S1_WHEEL=str(work / "wheel"),
        S1_ROUGH_R14=str(results / "R14"),
        S1_ROUGH_OUT=str(out),
        WALL_RESULTS=str(results),
        WALL_BATCH=batch,
    )
    for key in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
        env.pop(key, None)
    log = out / (home.name + ".log")
    with log.open("xb") as stream:
        proc = subprocess.run(
            [env["FREECAD_CMD"], "-c"],
            cwd=home,
            env=env,
            input=CONSOLE.encode(),
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=1200,
            check=False,
        )
    require(proc.returncode == 0, f"Wall CAM failed. See {log}")


def check_drill(out):
    groups = wall_tools.schedule()
    report = spec.read(out / "drill.json")
    require(set(report) == set(spec.WALLS), "Missing drilled wall")
    files = []
    for part, row in report.items():
        require(
            0 <= row["final_error_mm3"] < 1e-4,
            "Drilled wall does not match native model",
        )
        order = [
            s
            for s in ("Through", "Seats", "Wing", "Upper", "Lower")
            if (part, s) in groups
        ]
        require(
            [step["stage"] for step in row["sequence"]] == order,
            "Changed drilling order",
        )
        for step in row["sequence"]:
            stage = step["stage"]
            name = f"{part}_{stage}.FCStd"
            path = out / name
            require(
                step["file"] == name
                and path.is_file()
                and not path.is_symlink()
                and digest(path) == step["sha256"]
                and step["register"]
                == wall_tools.frame(part, stage, groups.pop((part, stage)))
                and 0 <= step["saved_error_mm3"] < 1e-4
                and 0 <= step["solved_error_mm3"] < 1e-4,
                "Stale drilling evidence " + name,
            )
            commands, stop = wall_tools.archive(path, step["register"]["tool"])
            wall_tools.check(step["register"], commands, stop)
            require(signature(commands) == step["signature"], "Stale drill signature")
            files.append(name)
    require(not groups, "Omitted wall drill setup")
    return report, files


def check_mill(out):
    reports = spec.read(out / "mill.json")
    require(set(reports) == set(spec.WALLS), "Missing milled wall")
    files = []
    for part, steps in reports.items():
        order = ["Outer", "Inner"] if part in spec.SUPPORTS else ["Profile"]
        require([row["stage"] for row in steps] == order, "Wrong milling order")
        for row in steps:
            stage = row["stage"]
            name = f"{part}_{stage}.FCStd"
            path = out / name
            saved, solved = row["saved"], row["recomputed"]
            require(
                row["file"] == name
                and path.is_file()
                and not path.is_symlink()
                and digest(path) == row["sha256"]
                and row["register"] == wall_mill.frame(part, stage)
                and row["signature"]
                == signature(parse_commands(wall_mill.commands(part, stage)))
                and 0 <= saved["max_overcut_mm2"] < 1e-4
                and saved.keys() == solved.keys()
                and all(abs(saved[k] - solved[k]) < 1e-6 for k in saved),
                "Stale wall T1 evidence " + name,
            )
            commands, stop = wall_tools.archive(path, 1)
            wall_mill.traces(part, stage, commands, stop)
            require(signature(commands) == row["signature"], "Stale T1 signature")
            files.append(name)
    return reports, files


def run(results, out, runtime):
    """Use checked R13/R14 reports and the active S1 alternatives only."""
    results = results.resolve()
    out = out.resolve()
    wheel = runtime / "shapely.whl"
    require(
        digest(wheel) == WHEEL_SHA256
        and digest(MODEL) == SHA
        and not out.is_relative_to(ROOT),
        "Wall inputs or output",
    )
    spec.jobs(results)
    wall_tools.schedule()
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="maryport-walls-") as temp:
        work = Path(temp)
        with ZipFile(wheel) as z:
            z.extractall(work / "wheel")
        with ThreadPoolExecutor(max_workers=3) as pool:
            batches = ["06D-05 09D-02 mill", "07D-04 01D-05 09C-01", "drill 02D-02"]
            tasks = [
                pool.submit(launch, work, out, results, batch) for batch in batches
            ]
            for task in tasks:
                task.result()
    reports = replay(results, out)
    mills, machining = check_mill(out)
    drills, secondary = check_drill(out)
    files = [r["sequence"]["sheet"] for r in reports.values()] + machining + secondary
    require(
        {p.relative_to(out).as_posix() for p in out.rglob("*.FCStd")} == set(files)
        and not any(p.is_symlink() for p in out.rglob("*"))
        and len(files) == 40
        and digest(MODEL) == SHA,
        "Wall inventory",
    )
    return {
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "model_sha256": SHA,
        "freecad": "1.0.0",
        "occt": "7.7.2",
        "jobs": files,
        "sequence": [r["sequence"] for r in reports.values()],
        "wheel_sha256": WHEEL_SHA256,
        "files": {
            p.name: digest(p) for p in out.iterdir() if p.suffix in (".json", ".FCStd")
        },
        "sheets": reports,
        "milling": mills,
        "drilling": drills,
        "retired": sorted(wall_tools.RETIRED),
        "pilot_counts": {"wing": 18, "edge": 14},
        "clearances": 6,
        "seats": 6,
        "rejected": [
            "prior allowance",
            "missing park",
            "prior notches",
            "shifted drill",
            "missing stop",
            "missing T1 pass",
            "shifted T1 depth",
        ],
        "holds": [
            "Stock registration, workholding and physical validation",
            "Dress the 16 mm support faces, remove thin lands and square internal corners before drilling",
            "Re-register G54 and confirm tool and clamping before each manual start",
        ],
    }
