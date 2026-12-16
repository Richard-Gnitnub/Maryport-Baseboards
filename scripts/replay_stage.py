"""Run one group of digital checks. The separate verifier reconciles every result."""

import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from engineering_integrity import ROOT

PYTHON = (sys.executable, "-B")


def run(*cmd, stdout=None):
    print("Running", *cmd, flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True, stdout=stdout)


def together(*commands):
    # Each command runs in its own interpreter, with a separate FreeCAD workspace.
    with ThreadPoolExecutor(len(commands)) as pool:
        tasks = [pool.submit(run, *cmd) for cmd in commands]
        for task in tasks:
            task.result()


def execute(stage, base, results, runtime):
    def replay(name, target=results, *args):
        return (*PYTHON, f"scripts/run_{name}.py", target, "--runtime", runtime, *args)

    if stage == "inputs":
        run(
            *PYTHON,
            "scripts/engineering_integrity.py",
            "--base",
            base,
            "--report",
            results / "integrity.json",
        )
        run(*PYTHON, "scripts/project_checks.py", "cam")
        run(*PYTHON, "scripts/project_checks.py", "test", "--report", results / "unit.json")
        run(
            *PYTHON,
            "scripts/verify_profile_controls.py",
            "--report",
            results / "R12_Profile_Controls.json",
        )
    elif stage == "reference":
        with tempfile.TemporaryDirectory() as workspace:
            original = Path(workspace) / "files"
            shutil.copytree(ROOT / "sources/R12/nine-sheet-holding-tabs/files", original)
            together(
                replay("assembly_regression"),
                ("bash", original / "Regression/run_maryport_cam_regression.sh", results),
            )
        run("bash", "scripts/run_collar_pilot_regression.sh", results)
    elif stage == "parents":
        together(replay("r13"), replay("r14", results, "--stage", "assembly"))
        run(*replay("r14", results, "--stage", "jobs"))
    elif stage == "parts":
        together(replay("r15", results, "--stage", "build"), replay("s1", results / "S1"))
        run(*replay("s1_cam", results / "Sheet06B"))
    elif stage == "diamonds":
        run(*replay("diamond_coverage", results / "Diamonds"))
        # Keep the curved assembly revisions in the evidence package.
        run(*replay("web07", results / "Web07"))
        run(*replay("parallel_web", results / "ParallelWeb"))
        run(*replay("square_collar", results / "SquareCollar"))
    elif stage == "corners":
        from run_curves import run_component

        with ProcessPoolExecutor(2, mp_context=get_context("spawn")) as pool:
            jobs = [
                pool.submit(run_component, results, runtime, name) for name in ("Assembly", "Ends")
            ]
            for job in jobs:
                job.result()
    elif stage.startswith("formers-"):
        from run_curves import run_component

        run_component(results, runtime, stage.capitalize())
    elif stage == "finishing":
        from run_curves import run_component

        run(*replay("r15", results, "--stage", "finish"))
        with (results / "S1/Historical06B.json").open("xb") as historical:
            run(
                *PYTHON,
                "scripts/s1/sockets.py",
                "--r13",
                results / "R13/profiles/Sheet_06/Maryport_R13_06B_Tabs.FCStd",
                stdout=historical,
            )
        run(*replay("s1_finishing"))
        run(*replay("flush"))
        run_component(results, runtime, "Walls")
    elif stage == "verify":
        from run_curves import finish_parallel

        finish_parallel(results, runtime)
        run(*PYTHON, "scripts/verify_regression_evidence.py", results)
    else:
        raise ValueError(f"Unknown stage {stage}")


if __name__ == "__main__":
    execute(sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
