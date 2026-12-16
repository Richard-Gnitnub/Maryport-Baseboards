"""Reopen a private copy with the all-visible review checks and capture its saved camera."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from run_s1 import worker

work = Path(sys.argv[3]).resolve()
work.mkdir()
private = work / "gui"
private.mkdir()
stage, env = worker(
    work,
    "open",
    private,
    subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
)
names = ["Maryport-All-visible"]
src = Path(sys.argv[1])
shutil.copyfile(src, private / (names[0] + ".FCStd"))
tools = Path("docs/square-cheeks/plans/replay")
shutil.copyfile(tools / "checks/review_check.py", stage / "review_check.py")
macro = stage / "Reopen.FCMacro"
source = (tools / "tools/Design.FCMacro").read_text()
head = source[: source.index("    model = App.openDocument(str(src))")]
tail = source[source.index("    model = App.openDocument(str(dest))") :]
macro.write_text(
    head
    + """    with ZipFile(dest) as z:
        cam = ET.fromstring(z.read("GuiDocument.xml")).find("Camera").get("settings")
"""
    + tail
)
env.update(
    QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", REVIEW_LIST=json.dumps(names)
)
env.pop("DBUS_SESSION_BUS_ADDRESS", None)
with (private / "log").open("xb") as log:
    subprocess.run(
        [
            "xvfb-run",
            "--auto-servernum",
            "--server-args=-screen 0 1680x1180x24 -nolisten tcp +extension GLX",
            Path(sys.argv[2]).resolve(),
            macro,
        ],
        cwd=stage,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        timeout=240,
        check=True,
    )
print((private / (names[0] + ".json")).read_text())
