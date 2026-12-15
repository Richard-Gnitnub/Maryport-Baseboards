"""Only run as a macro in the isolated S1 build process."""

import json
import os
import shutil
import sys
import traceback
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["S1_SCRIPTS"])
from flush.model import AXES, CHEEKS, FORMERS, assemble
from r14.plan import digest, require
from r15.native import solids, solve
from run_s1 import MODELS, SOURCE

stage = Path(os.environ["S1_STAGE"])
out = Path(os.environ["S1_OUT"])
if (
    os.environ.get("S1_PROCESS") != "isolated"
    or not (stage / "Design.FCMacro").is_file()
):
    raise RuntimeError("Use the isolated S1 generation command")


def build():
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "FreeCAD"
    )
    for name, count in [("S1_Perimeter.FCStd", 10), ("S1_Assembly.FCStd", 652)]:
        src = stage / ("Prior" + name)
        shutil.copyfile(SOURCE / name, src)
        require(digest(src) == MODELS[name], "Parent S1 hash")
        doc = solve(src, count)
        assemble(doc)
        physical = solids(doc)
        if count == 652:
            physical.pop(
                "DoorSweep"
            )  # The clearance envelope remains in the file, hidden.
        require(len(physical) == (9 if count == 10 else 340), "Component inventory")
        for o in doc.Objects:
            if hasattr(o, "Group"):
                o.Visibility = True
        for o in doc.Objects:
            if hasattr(o, "Group"):
                continue
            o.Visibility = o.Name in physical
            if o.Name in [*AXES, *FORMERS, *CHEEKS]:
                v = o.ViewObject
                v.ShapeColor = (
                    (0.95, 0.78, 0.51)
                    if o.Name in FORMERS
                    else (0.53, 0.80, 0.75)
                    if o.Name in AXES
                    else (0.72, 0.80, 0.87)
                )
                v.DisplayMode = "Flat Lines" if count == 10 else "Shaded"
                v.LineColor = (0.27, 0.29, 0.27)
                v.LineWidth = 1.0
                v.Deviation = 0.045
                v.AngularDeflection = 3.0
        doc.recompute()
        view = Gui.activeDocument().activeView()
        view.setCameraType("Orthographic")
        if count == 10:
            view.setCameraOrientation(
                App.Rotation(
                    App.Vector(),
                    App.Vector(-1, 0, 0),
                    App.Vector(0.76, -0.28, 0.91),
                    "ZYX",
                )
            )
        else:
            view.viewAxonometric()
        for _ in range(4):
            Gui.updateGui()
            view.fitAll()
        view.saveImage(str(out / (Path(name).stem + ".png")), 1720, 1140, "White")
        doc.saveAs(str(out / name))
        App.closeDocument(doc.Name)
    (out / "Saved.json").write_text(
        json.dumps({k: digest(out / k) for k in MODELS}, indent=2) + "\n"
    )


try:
    build()
except BaseException:  # noqa: BLE001 - report macro errors before closing the isolated GUI.
    (out / "BuildError.txt").write_text(traceback.format_exc())
    os._exit(1)
os._exit(0)
