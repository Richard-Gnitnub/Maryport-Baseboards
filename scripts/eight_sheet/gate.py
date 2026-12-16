"""Run both native inspections against one clean checkout and bind the saved jobs."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eight_sheet.fit import check
from eight_sheet.geometry import ALIGNMENT, ASSEMBLY, DATA, PLAN, STOCK, digest
from eight_sheet.job_checks import validate
from eight_sheet.plan import load, verify
from engineering_integrity import ROOT, git, require
from run_assembly_regression import IMAGE_SHA256, WHEEL_SHA256, verified_runtime

SCRIPTS = ROOT / "scripts/eight_sheet"


def snapshot():
    commit = git("rev-parse", "HEAD").decode().strip()
    require(
        commit == os.environ.get("GITHUB_SHA", commit)
        and not git("status", "--porcelain"),
        "Wrong or dirty checkout",
    )
    paths = [
        ASSEMBLY,
        ALIGNMENT,
        *DATA.iterdir(),
        *SCRIPTS.glob("*.py"),
        ROOT / "scripts/engineering_integrity.py",
        ROOT / "scripts/r13/profile_checks.py",
        ROOT / "scripts/run_assembly_regression.py",
        ROOT / "scripts/verify_cam_import.py",
        ROOT / ".github/workflows/regression.yml",
    ]
    require(
        all(p.is_file() and not p.is_symlink() for p in paths), "Invalid CAM inputs"
    )
    return commit, {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def bind(out, commit, plan, fit, setups):
    """Cross-check the two validated native reports against the selected layout."""
    blanks = set(plan["jobs"])
    parts = {
        key: blank for blank, row in plan["jobs"].items() for key in row["part_ids"]
    }
    require(
        len(parts) == plan["parts"] == 155
        and len(blanks) == plan["blanks"] == 28
        and plan["sheets"] == 8
        and plan["manufacturing"] == "BLOCKED"
        and plan["toolpaths"] == "NOT RUN"
        and plan["placements_sha256"] == digest(PLAN)
        and plan["stock_sha256"] == digest(STOCK),
        "Wrong CAM selection",
    )
    identity = {
        "commit": commit,
        "placements_sha256": plan["placements_sha256"],
        "stock_sha256": plan["stock_sha256"],
        "FreeCAD": ["1", "1", "4"],
        "OCCT": "7.8.1",
        "status": "PASS",
        "toolpaths": "NOT RUN",
        "workholding": "NOT RUN",
        "manufacturing": "BLOCKED",
    }
    for name, report in [("fit", fit), ("jobs", setups)]:
        for key, value in identity.items():
            require(report.get(key) == value, f"Wrong {name} {key}")
    measured = {key: row["blank"] for key, row in fit["measurements"].items()}
    require(measured == parts, "Incomplete or misplaced fit measurements")
    require(fit["depth_flags"] == plan["check_depth"], "Wrong depth flags")
    require(set(setups["jobs"]) == blanks, "Wrong job inventory")
    files = {"fit.json", "jobs/report.json"} | {f"jobs/{b}.FCStd" for b in blanks}
    paths = list(out.rglob("*"))
    require(
        all(not p.is_symlink() for p in paths)
        and {str(p.relative_to(out)) for p in paths} == files | {"jobs"}
        and all((out / name).is_file() for name in files),
        "Incomplete or unexpected evidence",
    )
    hashes = {name: digest(out / name) for name in sorted(files)}
    for blank, row in setups["jobs"].items():
        expected = plan["jobs"][blank]
        require(
            hashes[f"jobs/{blank}.FCStd"] == row["sha256"]
            and row["parts"] == row["clones"] == sorted(expected["part_ids"])
            and row["stock"] == [*expected["stock_xywh_mm"][2:], 12],
            f"Changed job {blank}",
        )
    return {
        **plan,
        **identity,
        "simulation": "NOT RUN",
        "physical": "NOT RUN",
        "generated_sha256": hashes,
    }


def run(runtime, out):
    require(not out.resolve().is_relative_to(ROOT), "Use a fresh external directory")
    out.mkdir()
    out = out.resolve()
    commit, sources = snapshot()
    plan = verify()
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        usr = verified_runtime(runtime.resolve(), work).parent / "usr"
        for stage, target in [("fit", out / "fit.json"), ("jobs", out / "jobs")]:
            home = work / stage
            home.mkdir()
            env = {
                "HOME": str(home),
                "PATH": os.environ["PATH"],
                "QT_QPA_PLATFORM": "offscreen",
                "PYTHONNOUSERSITE": "1",
                "LD_LIBRARY_PATH": str(usr / "lib"),
                "PYTHONPATH": os.pathsep.join(
                    map(str, [ROOT / "scripts", usr / "lib", work / "wheel"])
                ),
            }
            require(not target.exists() and not target.is_symlink(), f"Stale {stage}")
            subprocess.run(
                [usr / "bin/python", "-B", SCRIPTS / f"{stage}.py", target],
                env=env,
                cwd=ROOT,
                check=True,
            )
    fit = load(out / "fit.json")
    check(fit)
    setups = validate(out / "jobs")
    report = bind(out, commit, plan, fit, setups)
    require(snapshot() == (commit, sources), "Checkout changed during native checks")
    report.update(
        sources_sha256=sources,
        runtime_sha256={"freecad.AppImage": IMAGE_SHA256, "shapely.whl": WHEEL_SHA256},
        run=os.environ.get("GITHUB_RUN_ID"),
        attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),
    )
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"PASS {commit} · 155 parts · 28 jobs · 8 sheets · manufacturing BLOCKED")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
