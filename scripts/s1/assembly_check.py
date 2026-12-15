"""Reopen the 652-object layout, installed joints and S1-only design study."""

import json
import os
import shutil
from pathlib import Path

import FreeCAD as App
from r14.plan import digest, require
from r15 import design, native
from s1.verify_s1 import check

dest = Path(os.environ["S1_OUT"])
base = Path.cwd()


def load(p, n):
    copy = base / p.name
    shutil.copyfile(p, copy)
    require(digest(copy) == digest(p), "File changed " + p.name)
    return native.solve(copy, n)


saved = json.loads((dest / "Saved.json").read_text())
for name in ("S1_Perimeter.FCStd", "S1_Assembly.FCStd"):
    require(saved[name] == digest(dest / name), "Changed model")
master = load(design.CANDIDATE, 652)
trial = load(dest / "S1_Assembly.FCStd", 652)
focus = load(dest / "S1_Perimeter.FCStd", 10)
allparts = native.solids(trial)
selected = native.solids(focus)
require(
    len(selected) == 10
    and selected.keys() == {n for n in allparts if n.startswith("Frame_S1") or n == "GussetS1"},
    "S1 frame",
)
for name, s in selected.items():
    native.compare(allparts[name], s, name)
print("Matched S1", flush=True)
report = check(master, trial)
report.update(
    saved=saved,
    comparison="S1 against R15",
    runtime_sha256=os.environ["S1_RUNTIME"],
    commit=os.environ["S1_COMMIT"],
)
for d in (focus, trial, master):
    App.closeDocument(d.Name)
with (dest / "Assembly.json").open("x") as log:
    json.dump(report, log, indent=2, allow_nan=False)
