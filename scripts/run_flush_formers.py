"""Rebuild the S1 flush former sheet and the two manual T4 setups."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

import run_s1_cam as parent
from engineering_integrity import ROOT, git
from flush import former
from flush.source import MODELS
from r13.profile import CONSOLE, WHEEL_SHA256
from r14.plan import digest, require
from run_flush_assembly import inputs as frame_inputs
from run_s1_finishing import read, verify_motion
from s1 import blank, bridges, finishing, seat_axes, sheet, sockets


def through(path):
    """Retain the R12 floor and overcut tests for the surviving through-bores."""
    sys.path.insert(0, str(sockets.BASE / "Regression"))
    try:
        from bore_regression import verify_project
    finally:
        sys.path.pop(0)
    job = sockets.register()[0]
    job["path"] = path.name
    job["approved_bore_operations"][0]["bores"] = [
        {"x_mm": x, "y_mm": y, "diameter_mm": 3.5, "bottom_z_mm": -12} for x, y in former.holes()
    ]
    report = verify_project(path.parent, job)
    require(report["passed"], f"Flush 06B clearances {report.get('failure')}")
    return report


def replay(folder):
    path = folder / former.NAME
    native = read(folder / "06B.json")
    row = native["saved"]
    report = {
        "stock": blank.replay(
            path, True, sheet.order(True), row["inner"], native["boundaries"], former.tabs()
        ),
        "through": through(path),
        "sockets": parent.slot_report(parent.archive(path, True), True),
    }
    (folder / "stock.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


def verify_sheet(folder):
    native = read(folder / "06B.json")
    replayed = read(folder / "stock.json")
    path = folder / former.NAME
    saved = parent.archive(path, True)
    original = parent.archive(parent.JOBS / sheet.FILES[True], True)
    unchanged = [k for k in original if k not in {"ApprovedBores001", *former.TAB_X}]
    require(
        native["rejected"] == former.CONTROLS and set(native["boundaries"]) == set(sockets.PARTS),
        "Missing S1 controls or openings",
    )
    sheet.compare({k: original[k] for k in unchanged}, {k: saved[k] for k in unchanged})
    sheet.compare(saved, native["saved"]["paths"])
    sheet.compare(saved, native["recomputed"]["paths"])
    slots = replayed["sockets"]
    require(
        slots["slot_count"] == 8 and parent.slot_report(saved, True) == slots,
        "Wrong S1 socket coverage",
    )
    for mode in ("saved", "recomputed"):
        row = native[mode]
        sheet.check_sequence(row["paths"], True)
        former.clearance(row["paths"]["ApprovedBores001"])
        require(
            row["outer"].keys() == former.TAB_X.keys()
            and parent.slot_report(row["paths"], True) == slots,
            "Flush 06B path evidence",
        )
        for name, profile in row["outer"].items():
            former.verify_outer(profile, name)
        bridges.verify(row["inner"])
    stock = replayed["stock"]
    bores = replayed["through"]
    (op,) = bores["operations"]
    require(
        stock["sha256"] == bores["sha256"] == digest(path)
        and stock["passed"]
        and bores["passed"]
        and stock["active_operation_names"] == sheet.order(True)
        and len(stock["cut_layers"]) == 7
        and len(stock["fixture_stage"]["screws"]) == 6
        and len(stock["perimeters"]) == len(stock["approved_openings"]) == 2
        and [r["openings"] for r in stock["features"]] == [24] + 8 * [1]
        and op["bores_checked"] == 24
        and op["minimum_floor_coverage"] >= 0.983
        and op["outside_area_mm2"] < 0.15
        and op["depth_mm"] == -12,
        "Invalid flush stock replay",
    )


def check(folder, commit):
    parent.inputs()
    frame_inputs()
    verify_sheet(folder)
    files = [former.NAME, "06B.json", "stock.json"]
    for mark, part in seat_axes.PARTS.items():
        report = read(folder / (mark + ".json"))
        (name,) = [n for n, pair in finishing.JOBS.items() if pair == (mark, "Seats")]
        require(
            report["part"] == part
            and report["register"] == former.register(mark)
            and list(report["jobs"]) == [name],
            "Flush seat register",
        )
        row = report["jobs"][name]
        path = folder / name
        require(
            row["sha256"] == digest(path)
            and row["tool"] == 4
            and row["rejected"] == finishing.CONTROLS + ["shallow cut"],
            "Flush T4 evidence",
        )
        signature = finishing.archived(path, mark, "Seats", flush=True)
        for mode in ("saved", "recomputed"):
            verify_motion(mark, "Seats", row[mode], signature, flush=True)
        files.extend([name, mark + ".json"])
    require(
        {p.relative_to(folder).as_posix() for p in folder.rglob("*.FCStd")}
        == {n for n in files if n.endswith(".FCStd")}
        and all(not (folder / name).is_symlink() for name in files),
        "Unexpected or linked flush former output",
    )
    return {
        "commit": commit,
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "freecad": "1.0.0",
        "occt": "7.7.2",
        "wheel": WHEEL_SHA256,
        "models": MODELS,
        "source": parent.FILES[sheet.FILES[True]],
        "files": {n: digest(folder / n) for n in files},
    }


def validate(folder, commit):
    record = check(folder, commit)
    path = folder / "verified.json"
    require(read(path) == record, "Stale flush former evidence")
    return {**record["files"], path.name: digest(path)}


def launch(stage, work, folder):
    scratch = work / stage
    scratch.mkdir()
    env = dict(
        os.environ,
        HOME=str(scratch),
        QT_QPA_PLATFORM="offscreen",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        S1_WHEEL=str(work / "wheel"),
        S1_OUT=str(folder.resolve()),
        S1_MARK=stage,
        NATIVE=str(ROOT / "scripts/flush/former_native.py"),
    )
    for key in ("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
        env.pop(key, None)
    log = folder / (stage + ".log")
    with log.open("xb") as stream:
        proc = subprocess.run(
            [env["FREECAD_CMD"], "-c"],
            cwd=scratch,
            env=env,
            input=CONSOLE.encode(),
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=1200,
            check=False,
        )
    require(proc.returncode == 0, f"Flush {stage} failed, see {log}")


def run(folder, runtime):
    parent.inputs()
    frame_inputs()
    commit = git("rev-parse", "HEAD").decode().strip()
    wheel = runtime / "shapely.whl"
    require(
        not folder.resolve().is_relative_to(ROOT) and digest(wheel) == WHEEL_SHA256,
        "Use fresh external output and pinned CAM runtime",
    )
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="maryport-flush-06B-") as temp:
        work = Path(temp)
        with ZipFile(wheel) as z:
            z.extractall(work / "wheel")
        with ThreadPoolExecutor(max_workers=3) as pool:
            nest, a, b = [pool.submit(launch, k, work, folder) for k in ("06B", "A", "B")]
            nest.result()
            replay(folder)
            a.result()
            b.result()
    require(git("rev-parse", "HEAD").decode().strip() == commit, "Commit changed during flush CAM")
    record = check(folder, commit)
    (folder / "verified.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    result = validate(folder, commit)
    print("PASS: S1 flush 06B sheet, 8 slots, 26 tabs, 24 through-bores and 24 T4 seats")
    print("BLOCKED: manufacturing release")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", required=True, type=Path)
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve())
