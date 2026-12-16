"""Open a private full assembly and render the C3 supports and former edges."""

import shutil
import subprocess
import sys
from pathlib import Path

from run_s1 import worker

source, app, work = [Path(p).resolve() for p in sys.argv[1:]]
work.mkdir()
stage, env = worker(
    work,
    "view",
    work,
    subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
)
env.update(QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1")
env.pop("DBUS_SESSION_BUS_ADDRESS", None)
dest = work / "Review.FCStd"
shutil.copyfile(source, dest)
macro = Path(__file__).resolve().with_name("detail.FCMacro")
with (work / "log").open("xb") as log:
    subprocess.run(
        [
            "xvfb-run",
            "--auto-servernum",
            "--server-args=-screen 0 1680x1180x24 -nolisten tcp +extension GLX",
            app,
            macro,
        ],
        cwd=stage,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        timeout=240,
        check=True,
    )
if dest.read_bytes() != source.read_bytes():
    raise ValueError("Source changed")
print((work / "detail.json").read_text())
