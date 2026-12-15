"""Run S1 overlay checks on fresh results. Keep all earlier regression stages intact."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import run_s1_finishing as prior
from engineering_integrity import git
from flush import handoff, proof
from flush.source import MODELS
from r14.plan import ROOT, digest, require


def read(path):
    require(path.is_file() and not path.is_symlink(), "Missing evidence " + str(path))
    return json.loads(path.read_bytes())


def components(results, r14, commit):
    import run_flush_assembly as frame
    import run_flush_cheeks as cheeks
    import run_flush_formers as formers

    files = {}
    for name, validate, args in [
        ("FlushAssembly", frame.validate, ()),
        ("FlushFormers", formers.validate, ()),
        ("FlushCheeks", cheeks.validate, (r14,)),
    ]:
        report = validate(results / name, *args, commit)
        require("verified.json" in report, "Missing S1 verification " + name)
        for key, h in report.items():
            path = results / name / key
            require(
                path.is_file() and not path.is_symlink() and digest(path) == h,
                "S1 evidence changed " + key,
            )
            files[name + "/" + key] = h
    return files


def index(results, r14, commit, files):
    saved = prior.validate(results / "S1Finishing", r14, commit)
    active = handoff.select(
        {**files, **{"S1Finishing/" + k: v for k, v in saved.items()}}
    )
    frame = read(results / "FlushAssembly/Assembly.json")
    joints = read(results / "S1/Joints.json")["joints"]
    modes = {"saved": {}, "recomputed": {}}
    for key, (mark, stage) in handoff.JOBS.items():
        report = read(results / handoff.FOLDERS[mark] / (mark + ".json"))
        row = report["jobs"][Path(key).name]
        require(active[key] == row["sha256"], "Stale S1 job " + key)
        if stage != "Face":
            for mode, cuts in modes.items():
                cuts[mark, stage] = row[mode]["cuts"]
    pairs = {
        mode: handoff.reconcile(joints, frame["access"]["axes"], cuts)
        for mode, cuts in modes.items()
    }
    return {
        "commit": commit,
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "models": MODELS,
        "files": files,
        "sheets": handoff.SHEETS,
        "active_jobs": active,
        "previous_finishing": saved["verified.json"],
        "pairs": pairs,
        "drawing": proof.reproject(results / "FlushAssembly/surfaces.json"),
    }


def validate(results, r14, commit):
    files = components(results, r14, commit)
    path = results / "Flush.json"
    require(
        read(path) == index(results, r14, commit, files), "Stale S1 fascia evidence"
    )
    return {**files, path.name: digest(path)}


def run(results, r14, runtime):
    import run_flush_assembly as frame
    import run_flush_cheeks as cheeks
    import run_flush_formers as formers

    commit = git("rev-parse", "HEAD").decode().strip()
    require(
        not git("status", "--porcelain") and not results.is_relative_to(ROOT),
        "Use a clean checkout and separate results",
    )
    prior.validate(results / "S1Finishing", r14, commit)
    # Each launcher isolates its own runtime, temporary working directory and FreeCAD preferences.
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [
            pool.submit(frame.run, results / "FlushAssembly", runtime),
            pool.submit(formers.run, results / "FlushFormers", runtime),
            pool.submit(cheeks.run, results / "FlushCheeks", r14, runtime),
        ]
        for job in tasks:
            job.result()
    files = components(results, r14, commit)
    record = index(results, r14, commit, files)
    require(
        git("rev-parse", "HEAD").decode().strip() == commit
        and not git("status", "--porcelain"),
        "Changed checkout",
    )
    with (results / "Flush.json").open("x") as out:
        json.dump(record, out, indent=2, allow_nan=False)
        out.write("\n")
    validate(results, r14, commit)
    print(
        "PASS: S1 perimeter, 16 active CAM jobs, four paired axes and CAD drawing replay"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--r14", type=Path)
    opt = p.parse_args()
    run(
        opt.results.resolve(),
        (opt.r14 or opt.results / "R14").resolve(),
        opt.runtime.resolve(),
    )
