"""Isolated GUI worker. Run only through run_s1.py --generate."""

import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["S1_SCRIPTS"])
from r14.plan import digest, require
from r15 import design, native
from s1.model import AXES, FACING, FORMERS, V, assemble

out = Path(os.environ["S1_OUT"])
staged = Path(os.environ["S1_STAGE"])
if os.environ.get("S1_PROCESS") != "isolated" or not (staged / "Design.FCMacro").is_file():
    raise RuntimeError("Use run_s1.py --generate, the temporary process closes on completion")


def colour(code):
    return tuple(int(code[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def style(obj):
    c = "E6C79F"
    if obj.Name in AXES:
        c = "D2A372"
    if obj.Name in FORMERS:
        c = "F9DEAA"
    if obj.Name == FACING:
        c = "CBA880"
    if obj.Name == "GussetS1":
        c = "A3B5A0"
    v = obj.ViewObject
    v.ShapeColor = colour(c)
    v.DisplayMode = "Flat Lines" if obj.Name in AXES else "Shaded"
    v.LineColor = colour("826044")
    v.LineWidth = 1.0
    v.Deviation = 0.06
    v.AngularDeflection = 4.0


def view(target, direction, h, file=None, size=(1840, 950), up=(-1, 0, 0)):
    v = Gui.activeDocument().activeView()
    v.setCameraType("Orthographic")
    rotation = App.Rotation(V(), V(*up), V(*direction), "ZYX")
    for _ in range(10):
        Gui.updateGui()
        time.sleep(0.01)
    eye = V(*target) + rotation.multVec(V(0, 0, 1500))
    import re

    s = v.getCamera()
    for key, value in {
        "orientation": " ".join(str(a) for a in [*rotation.Axis, rotation.Angle]),
        "position": " ".join(str(a) for a in eye),
        "height": str(h),
        "focalDistance": "1500",
        "nearDistance": "10",
        "farDistance": "3100",
    }.items():
        s = re.sub(r"(\b" + key + r" )[\d. +eE-]+", lambda m, value=value: m.group(1) + value, s)
    v.setCamera(s)
    with (out / "Camera.log").open("a") as log:
        print(file, v.getCamera(), file=log)
    for _ in range(8):
        Gui.updateGui()
        time.sleep(0.02)
    if file:
        v.saveImage(str(out / (file + ".png")), *size, "White")


def build():
    require(App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "FreeCAD")
    src = staged / "Source.FCStd"
    shutil.copyfile(design.CANDIDATE, src)
    require(digest(src) == design.R15_SHA, "Source hash")
    doc = native.solve(src, 652)
    parts = [
        o.Name
        for o in doc.Objects
        if o.TypeId == "Part::Feature"
        and o.Role != "Reference"
        and (o.Name.startswith("Frame_S1") or o.Name == "GussetS1")
    ]
    require(len(parts) == 10, "S1 parts")
    for obj in doc.Objects:
        if hasattr(obj, "Group"):
            obj.Visibility = True
    for obj in doc.Objects:
        if not hasattr(obj, "Group"):
            obj.Visibility = obj.Name in parts
            if obj.Visibility:
                style(obj)
    doc.recompute()
    view((438, 1670, 1433), (0.82, -0.16, 1), 222, "Before")
    assemble(doc)
    for name in parts:
        style(doc.getObject(name))
    doc.recompute()
    view((438, 1670, 1433), (0.82, -0.16, 1), 222, "Both")
    view((441, 1670, 1450), (0, 0, 1), 145, "Plan", (1992, 600))
    view((441, 1670, 1350), (0, 0, -1), 145, "Underside", (1992, 600), (1, 0, 0))
    for y, stem in [(1558 + 1 / 3, "Rounded"), (1781 + 2 / 3, "Angled")]:
        view((443, y, 1442), (0.73, -0.31, 1), 153, stem, (1440, 1030))
    view((250, 1670, 1400), (0.68, -0.15, 1), 635, "Module", (1600, 1240))
    view((432, 1670, 1430), (0.74, -0.11, 1), 330)
    doc.saveAs(str(out / "S1_Assembly.FCStd"))
    mini = App.newDocument("S1")
    mini.Label = "S1 · Comparing two perimeter joints"
    mini.Comment = (
        "09B-03 rounded, 01C-02 angled. Both shoulders are part of each continuous former. Review only."
    )
    for name in [
        "Frame_S1UpperFormer",
        "Frame_S1LowerFormer",
        "Frame_S1Web02",
        "Frame_S1Web03",
        FACING,
    ] + [n for n in parts if n not in FORMERS and n not in AXES and n != FACING]:
        old = doc.getObject(name)
        obj = mini.addObject("Part::Feature", name)
        require(obj.Name == name, "Part identity")
        obj.Shape = old.Shape.copy()
        obj.Label = {
            "Frame_S1UpperFormer": "06B-02 · Upper former",
            "Frame_S1LowerFormer": "06B-01 · Lower former",
            FACING: "Curved facing · S1",
            "Frame_S1Web02": "09B-03 · Rounded joint",
            "Frame_S1Web03": "01C-02 · Angled joint",
        }.get(name, old.Label)
        obj.addProperty("App::PropertyString", "Role", "Component")
        obj.Role = old.Role
        style(obj)
    mini.recompute()
    view((438, 1670, 1414), (0.82, -0.16, 1), 355)
    mini.saveAs(str(out / "S1_Perimeter.FCStd"))
    mini.Frame_S1UpperFormer.Visibility = False
    view((438, 1670, 1433), (0.82, -0.16, 1), 222, "Open")
    App.closeDocument(mini.Name)
    App.closeDocument(doc.Name)
    (out / "Saved.json").write_text(
        json.dumps({k.name: digest(k) for k in out.glob("*.FCStd")}, indent=2)
    )


try:
    build()
except BaseException:  # noqa: BLE001 - report macro errors before the isolated GUI process exits.
    (out / "BuildError.txt").write_text(traceback.format_exc())
    os._exit(1)
else:
    os._exit(0)
