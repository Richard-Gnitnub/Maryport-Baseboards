"""Restore the retained assembly presentation without rewriting the integrated BReps.

Run as a script with INPUT SHA256 OUTPUT --runtime RUNTIME. The GUI macro only
opens disposable staged copies in its private Xvfb session.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

PARENT_SHA = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
NEW = ("C1A06", "C1B03", "C1B09", "C2A08", "C2A10", "C2B04", "C2B07", "C3A05", "C3B02")
TEAL = {"Module_" + k[:3] + "Web" + k[3:] + "_1" for k in NEW}
REFERENCE = "Module_C1AWeb07_1"
THUMB = "thumbnails/Thumbnail.png"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def present(model, presentation, target, preview):
    """Append only view records. All native object bytes come from the input."""
    with ZipFile(model) as src, ZipFile(presentation) as gui:
        original = src.namelist()
        require(
            len(set(original)) == len(original) and "GuiDocument.xml" not in original,
            "Expected an unstyled build",
        )
        names = set(original)
        views = ET.fromstring(gui.read("GuiDocument.xml")).find("ViewProviderData")
        objects = ET.fromstring(src.read("Document.xml")).find("ObjectData")
        require(
            len(views) == len(objects) == 651
            and {o.get("name") for o in objects} == {o.get("name") for o in views},
            "Presentation and assembly inventories differ",
        )
        with ZipFile(target, "x", compression=ZIP_DEFLATED) as out:
            for k in original:
                out.writestr(k, src.read(k))
            for k in gui.namelist():
                if k in names or k == THUMB:
                    continue
                require(
                    k == "GuiDocument.xml"
                    or k.startswith(
                        ("ShapeAppearance", "PointColorArray", "LineColorArray")
                    ),
                    "Unexpected GUI member " + k,
                )
                out.writestr(k, gui.read(k))
            if preview:
                out.writestr(THUMB, gui.read(THUMB))
        with ZipFile(target) as check:
            require(
                all(check.read(k) == src.read(k) for k in original),
                "Changed model payload",
            )
        return sum(k.endswith(".brp") for k in original)


def show():
    """Executed only in the isolated GUI process."""
    import FreeCAD as App
    import FreeCADGui as Gui
    import Part

    stage = Path(os.environ["S1_STAGE"])
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Wrong FreeCAD runtime",
    )
    require(
        not App.listDocuments()
        and (stage / "Design.FCMacro").is_file()
        and stage == Path.cwd(),
        "Expected an empty isolated GUI",
    )
    source = stage / "Headless.FCStd"
    doc = App.openDocument(str(stage / "Prepared.FCStd"))
    visibility = {obj.Name: bool(obj.Visibility) for obj in doc.Objects}
    require(
        len(visibility) == 651 and not visibility["DoorSweep"], "Visibility inventory"
    )
    reference = doc.getObject(REFERENCE).ViewObject
    for name in sorted(TEAL):
        view = doc.getObject(name).ViewObject
        view.ShapeColor = reference.ShapeColor
        view.DisplayMode = reference.DisplayMode
        view.Deviation = reference.Deviation
        view.AngularDeflection = reference.AngularDeflection
    doc.recompute()
    view = Gui.activeDocument().activeView()
    view.setCameraType("Orthographic")
    view.viewAxonometric()
    for _ in range(4):
        Gui.updateGui()
        view.fitAll()
    styled = stage / "Styled.FCStd"
    doc.saveAs(str(styled))
    App.closeDocument(doc.Name)
    target = stage / "Curves_Assembly.FCStd"
    count = present(source, styled, target, True)
    require(count == 376, "BRep inventory")
    doc = App.openDocument(str(target))
    doc.recompute()
    require(
        visibility == {obj.Name: bool(obj.Visibility) for obj in doc.Objects}
        and all("Invalid" not in obj.State for obj in doc.Objects),
        "GUI reopen",
    )
    reference = doc.getObject(REFERENCE).ViewObject
    for name in sorted(TEAL):
        item = doc.getObject(name)
        require(
            item.Visibility
            and item.ViewObject.ShapeColor == reference.ShapeColor
            and item.ViewObject.DisplayMode == "Shaded",
            "Failed appearance " + name,
        )
    view = Gui.activeDocument().activeView()
    for _ in range(3):
        Gui.updateGui()
        view.fitAll()
    view.saveImage(str(stage / "Curves_Assembly.png"), 2064, 1368, "White")
    App.closeDocument(doc.Name)
    (stage / "Saved.json").write_text(
        json.dumps(
            {
                "input": digest(source),
                "assembly": digest(target),
                "BReps_byte_identical": count,
                "objects": len(visibility),
                "new_teal": sorted(TEAL),
                "reopened": True,
            },
            indent=2,
        )
        + "\n"
    )


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts"))
    from run_assembly_regression import verified_runtime
    from run_s1 import worker

    parent = root / "sources/Curves/Curves_Assembly.FCStd"
    require(
        digest(parent) == PARENT_SHA and digest(args.source) == args.sha256,
        "Model identity",
    )
    folder = args.output.resolve()
    require(
        not folder.exists() and not folder.is_relative_to(root),
        "Choose fresh external output",
    )
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix="web07-view-") as tmp:
        work = Path(tmp)
        launcher = verified_runtime(args.runtime.resolve(), work)
        stage, env = worker(
            work,
            "studio",
            folder,
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip(),
        )
        source = stage / "Headless.FCStd"
        shutil.copyfile(args.source, source)
        require(digest(source) == args.sha256, "Staged input")
        present(source, parent, stage / "Prepared.FCStd", False)
        macro = stage / "Design.FCMacro"
        shutil.copyfile(__file__, macro)
        env.update(
            QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", WEB07_GUI="isolated"
        )
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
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
        for name in ("Saved.json", "Curves_Assembly.FCStd", "Curves_Assembly.png"):
            shutil.copyfile(stage / name, folder / name)
    print((folder / "Saved.json").read_text())


if os.environ.get("WEB07_GUI") == "isolated" and "FreeCADGui" in sys.modules:
    try:
        show()
    except BaseException:  # noqa: BLE001 - record failure before exiting the isolated GUI.
        (Path(os.environ["S1_OUT"]) / "Error.txt").write_text(traceback.format_exc())
        os._exit(1)
    os._exit(0)
elif __name__ == "__main__":
    launch()
