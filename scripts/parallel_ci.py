"""Bind isolated digital checks to one exact checkout, event base, toolchain and run."""

import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
from hashlib import file_digest
from pathlib import Path
from time import monotonic

from engineering_integrity import ROOT, git, require
from parallel_evidence import check_inherited, collect, package
from run_assembly_regression import IMAGE_SHA256, WHEEL_SHA256

# Only files consumed by the stage are transferred. GitHub also gates every worker on inputs.
UPSTREAM = {
    "inputs": (),
    "reference": (),
    "parents": (),
    "parts": (),
    "diamonds": (),
    "corners": (),
    "formers-a": ("parents",),
    "formers-b": ("parents",),
    "formers-c": ("parents",),
    "finishing": ("parents", "parts"),
}
UPSTREAM["verify"] = tuple(UPSTREAM)
CAM_SHA256 = "4b1c53e7f444a7897875064e059be84c0ebb8848dd58bc034dcdd1ccc407dbc7"


def identify(base, runtime):
    commit = git("rev-parse", "HEAD").decode().strip()
    require(
        commit == os.environ["GITHUB_SHA"] and not git("status", "--porcelain"),
        "Wrong or dirty checkout",
    )
    require(git("rev-parse", "--verify", base + "^{commit}").decode().strip() == base, "Wrong base")
    run = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    require(run and attempt, "Missing run identity")
    geos = ctypes.CDLL("libgeos_c.so")
    geos.GEOSversion.restype = ctypes.c_char_p
    version = geos.GEOSversion().decode()
    require(version.startswith("3.14."), "Unexpected GEOS version")
    cam = Path(os.environ["FREECAD_CMD"]).resolve().parent / "freecad.AppImage"
    for path, expected in [
        (cam, CAM_SHA256),
        (runtime / "freecad.AppImage", IMAGE_SHA256),
        (runtime / "shapely.whl", WHEEL_SHA256),
    ]:
        with path.open("rb") as f:
            require(file_digest(f, "sha256").hexdigest() == expected, f"Wrong runtime {path.name}")
    return {
        "commit": commit,
        "base": base,
        "run": run,
        "attempt": attempt,
        "python": platform.python_version(),
        "geos": version,
        "assembly": IMAGE_SHA256,
        "cam": CAM_SHA256,
        "wheel": WHEEL_SHA256,
    }


def record(stage, base, results, runtime):
    # Preserve raw output even when the live CI display filters workshop notices.
    command = [
        sys.executable,
        "-B",
        ROOT / "scripts/replay_stage.py",
        stage,
        base,
        results,
        runtime,
    ]
    logs = results / "parallel"
    logs.mkdir(exist_ok=True)
    started = monotonic()
    with (
        (logs / (stage + ".log")).open("xb") as log,
        subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child,
    ):
        for line in child.stdout:
            log.write(line)
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
        code = child.wait()
        if code:
            raise subprocess.CalledProcessError(code, command)
    seconds = round(monotonic() - started, 2)
    with (logs / (stage + ".seconds")).open("x") as f:
        f.write(f"{seconds}\n")
    print(f"PASS {stage} in {seconds} s")


def finish(inbox, results, identity):
    report = json.loads((results / "verification.json").read_bytes())
    require(
        all(report[k] == identity[k] for k in ("commit", "base", "python", "geos"))
        and report["digital_regression"] == "PASS"
        and report["manufacturing_release"] == "BLOCKED"
        and report["reports_sha256"]
        and report["unit_tests"] > 0,
        "Wrong final verification",
    )
    logs = results / "parallel"
    times = {}
    with (results / "digital-replay.log").open("xb") as out:
        for stage in UPSTREAM:
            if stage != "verify":
                shutil.copyfile(inbox / stage / "manifest.json", logs / (stage + ".manifest.json"))
            times[stage] = float((logs / (stage + ".seconds")).read_text())
            with (logs / (stage + ".log")).open("rb") as stream:
                shutil.copyfileobj(stream, out)
    (logs / "summary.json").write_text(
        json.dumps({"identity": identity, "seconds": times}, indent=2) + "\n"
    )
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print("## Worker replay times\n\nStage | Seconds\n---|---:", file=out)
            for name, value in times.items():
                print(f"{name} | {value:.1f}", file=out)
            print(file=out)


def run(stage, base, work, runtime):
    require(not work.is_relative_to(ROOT), "Use a fresh external workspace")
    inbox, results = work / "inbox", work / "results"
    identity = identify(base, runtime)
    inherited = collect(inbox, results, UPSTREAM[stage], identity)
    record(stage, base, results, runtime)
    require(
        git("rev-parse", "HEAD").decode().strip() == identity["commit"]
        and not git("status", "--porcelain"),
        "Candidate changed during replay",
    )
    if stage == "verify":
        finish(inbox, results, identity)
        check_inherited(results, inherited)
    else:
        package(results, work / "outbox", stage, identity, inherited)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=UPSTREAM)
    p.add_argument("base")
    p.add_argument("work", type=Path)
    p.add_argument("runtime", type=Path)
    args = p.parse_args()
    run(args.stage, args.base, args.work.resolve(), args.runtime.resolve())
