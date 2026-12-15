"""Rebuild the corner review assembly in a fresh directory, without touching source CAD."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from engineering_integrity import git
from r14.plan import ROOT, require
from run_assembly_regression import verified_runtime
from run_s1 import worker


def build(folder, runtime):
    require(
        not folder.is_relative_to(ROOT),
        "Choose a new output folder outside the checkout",
    )
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix="corner-build-") as tmp:
        work = Path(tmp)
        launcher = verified_runtime(runtime, work)
        stage, env = worker(
            work, "gui", folder, git("rev-parse", "HEAD").decode().strip()
        )
        macro = stage / "Design.FCMacro"
        shutil.copyfile(ROOT / "scripts/curves/gui.py", macro)
        env.update(
            QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", S1_PROCESS="isolated"
        )
        with (folder / "Build.log").open("xb") as log:
            subprocess.run(
                [
                    "xvfb-run",
                    "--auto-servernum",
                    "--server-args=-screen 0 1680x1180x24 -nolisten tcp +extension GLX",
                    launcher,
                    macro,
                ],
                cwd=stage,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=480,
            )
    print((folder / "Saved.json").read_text())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--runtime", type=Path, required=True)
    args = p.parse_args()
    build(args.folder.resolve(), args.runtime.resolve())
