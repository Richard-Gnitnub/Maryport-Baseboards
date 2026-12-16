"""Run inside the pinned project runtime, producing an independent presentation folder."""

import json
import shutil
import sys
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256
from run_s1 import worker

root = Path.cwd()
work = Path(sys.argv[1]).resolve()
name = sys.argv[2]
out = work / name
out.mkdir()
runtime = work / "runtime"
stage, env = worker(
    runtime,
    name,
    out,
    subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
)
macro = stage / "Design.FCMacro"
shutil.copyfile(work / "tools" / macro.name, macro)
shutil.copyfile(work / "checks/review_check.py", stage / "review_check.py")
if name.startswith("full"):
    names = ["Maryport-All-visible"]
    original = root / "sources/SquareCollar/Curves_Assembly.FCStd"
    sys.path.insert(0, str(stage))
    import review_check

    assert sha256(original.read_bytes()).hexdigest() == review_check.ORIGINAL
    with (
        ZipFile(original) as src,
        ZipFile(stage / (names[0] + ".FCStd"), "x", compression=ZIP_DEFLATED) as dest,
    ):
        for member in src.namelist():
            raw = src.read(member)
            if member == "Document.xml":
                for key in sorted(review_check.GUIDES):
                    start = raw.index(b'<Object name="' + key.encode() + b'">')
                    end = raw.index(b"</Object>", start)
                    block, count = re.subn(
                        rb'(<Property name="Visibility"[^>]*>\s*<Bool value=")false(")',
                        rb"\g<1>true\2",
                        raw[start:end],
                    )
                    assert count == 1
                    raw = raw[:start] + block + raw[end:]
            dest.writestr(member, raw)
else:
    names = ["C%d-%s" % (p, layer) for p in [1, 2, 3] for layer in ["Upper", "Lower"]]
    for key in names:
        for ext in [".FCStd", ".json"]:
            shutil.copyfile(work / "corners" / (key + ext), stage / (key + ext))
env.update(
    QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", REVIEW_LIST=json.dumps(names)
)
env.pop("DBUS_SESSION_BUS_ADDRESS", None)
with (out / "Build.log").open("xb") as log:
    subprocess.run(
        [
            "xvfb-run",
            "--auto-servernum",
            "--server-args=-screen 0 1680x1180x24 -nolisten tcp +extension GLX",
            runtime / "squashfs-root/AppRun",
            macro,
        ],
        cwd=stage,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        timeout=480,
        check=True,
    )
