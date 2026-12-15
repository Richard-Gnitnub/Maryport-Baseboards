"""Only run as a macro in the isolated corner build process."""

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
from curves.model import assemble
from curves.plan import PAIRS
from curves.rim import LANDS
from curves.wall_model import WALLS
from flush.source import MODELS, SOURCE
from r14.plan import digest, require
from r15.native import solids, solve

stage = Path(os.environ["S1_STAGE"])
out = Path(os.environ["S1_OUT"])
if (
    os.environ.get("S1_PROCESS") != "isolated"
    or not (stage / "Design.FCMacro").is_file()
):
    raise RuntimeError("Use the isolated corner generation command")


def build():
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "FreeCAD"
    )
    name = "S1_Assembly.FCStd"
    src = stage / ("Prior" + name)
    shutil.copyfile(SOURCE / name, src)
    require(digest(src) == MODELS[name], "Parent S1 hash")
    doc = solve(src, 651)
    assemble(doc)
    physical = solids(doc)
    physical.pop("DoorSweep")
    require(len(physical) == 340, "Component inventory")
    palette = {
        **{k: (0.68, 0.76, 0.86) for k in WALLS},
        **{r["web"]: (0.49, 0.77, 0.72) for r in PAIRS.values()},
        **{
            "Module_" + m + layer + "Former": (0.93, 0.72, 0.43)
            for m in LANDS
            for layer in ("Upper", "Lower")
        },
    }
    for obj in doc.Objects:
        obj.Visibility = hasattr(obj, "Group") or obj.Name in physical
        if obj.Name in palette:
            v = obj.ViewObject
            v.ShapeColor = palette[obj.Name]
            v.DisplayMode = "Shaded"
            v.Deviation = 0.04
            v.AngularDeflection = 3.0
    doc.recompute()
    view = Gui.activeDocument().activeView()
    view.setCameraType("Orthographic")
    view.viewAxonometric()
    for _ in range(4):
        Gui.updateGui()
        view.fitAll()
    view.saveImage(str(out / "Curves_Assembly.png"), 2064, 1368, "White")
    model = out / "Curves_Assembly.FCStd"
    doc.saveAs(str(model))
    App.closeDocument(doc.Name)
    (out / "Saved.json").write_text(
        json.dumps({model.name: digest(model)}, indent=2) + "\n"
    )


try:
    build()
except BaseException:  # noqa: BLE001 - report macro errors before closing the isolated GUI.
    (out / "BuildError.txt").write_text(traceback.format_exc())
    os._exit(1)
os._exit(0)
