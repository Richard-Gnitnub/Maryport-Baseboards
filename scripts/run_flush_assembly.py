"""Verify the S1-only fascia assembly using an isolated FreeCAD 1.1.4 console."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import run_s1 as parent
from engineering_integrity import git
from flush import accept
from flush.source import MODELS, SOURCE
from r13.profile import CONSOLE
from r14.plan import ROOT, require
from run_assembly_regression import IMAGE_SHA256, verified_runtime
from run_s1 import file_hash, worker


def inputs():
    require(set(MODELS) == set(parent.MODELS), "Missing S1 model")
    for root, locked in ((parent.SOURCE, parent.MODELS), (SOURCE, MODELS)):
        require({n: file_hash(root / n) for n in locked} == locked, "Changed S1 model")


def check(folder, commit):
    inputs()
    path = folder / "Assembly.json"
    sha = file_hash(path)
    report = json.loads(path.read_bytes())
    require(
        report["commit"] == commit
        and report["runtime_sha256"] == IMAGE_SHA256
        and report["parent"] == parent.MODELS
        and report["saved"] == MODELS
        and report["freecad"] == ["1", "1", "4"]
        and report["occt"] == "7.8.1"
        and report["manufacturing"] == "BLOCKED"
        and report["status"] == report["regeneration"] == report["recomputation"] == "PASS",
        "Stale or incomplete S1 assembly evidence",
    )
    accept.assembly(report)
    contours = folder / "surfaces.json"
    contour_sha = file_hash(contours)
    panels = json.loads(contours.read_bytes())
    require(
        contour_sha == report["surfaces_sha256"]
        and panels.pop("sha256") == MODELS["S1_Perimeter.FCStd"]
        and set(panels) == accept.CHANGED | {web for web, *_ in parent.WEBS.values()}
        and all(row["outer"] and row["holes"] for row in panels.values()),
        "Missing or stale S1 drawing contours",
    )
    return {
        "commit": commit,
        "files": {path.name: sha, contours.name: contour_sha},
        "status": "PASS",
        "manufacturing": "BLOCKED",
        "models": MODELS,
        "parent": parent.MODELS,
        "runtime_sha256": IMAGE_SHA256,
    }


def validate(folder, commit):
    record = check(folder, commit)
    path = folder / "verified.json"
    sha = file_hash(path)
    require(json.loads(path.read_bytes()) == record, "Stale S1 verification")
    return {**record["files"], path.name: sha}


def run(folder, runtime, *, development=False):
    folder = folder.resolve()
    require(not folder.is_relative_to(ROOT), "Keep S1 output outside checkout")
    inputs()
    head = git("rev-parse", "HEAD").decode().strip()
    require(development or not git("status", "--porcelain"), "Use a clean committed checkout")
    commit = ("development-" if development else "") + head
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix="maryport-flush-") as tmp:
        work = Path(tmp)
        launcher = verified_runtime(runtime, work)
        stage, env = worker(work, "assembly", folder, commit)
        env["NATIVE"] = str(ROOT / "scripts/flush/check.py")
        console = "import os,sys\nsys.path.insert(0,os.environ['S1_SCRIPTS'])\n" + CONSOLE
        log = folder / "Assembly.log"
        with log.open("xb") as output:
            proc = subprocess.run(
                [launcher, "freecadcmd", "-c"],
                cwd=stage,
                env=env,
                input=console.encode(),
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=1200,
                check=False,
            )
        require(proc.returncode == 0, f"S1 assembly failed, see {log}")
    require(
        git("rev-parse", "HEAD").decode().strip() == head
        and (development or not git("status", "--porcelain")),
        "Checkout changed during S1 replay",
    )
    record = check(folder, commit)
    with (folder / "verified.json").open("x") as out:
        json.dump(record, out, indent=2, allow_nan=False)
    result = validate(folder, commit)
    print("PASS: S1 fascia, 340 physical parts, 1,354 affected pairs, 149 openings, 23 routes")
    print("BLOCKED: manufacturing release")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument(
        "--development", action="store_true", help="Label exploratory evidence separately"
    )
    args = parser.parse_args()
    run(args.output, args.runtime.resolve(), development=args.development)
