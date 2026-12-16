"""Guard review visibility, parent geometry, section identity and the offline viewer."""

from hashlib import sha256
from pathlib import Path
import json
import runpy
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/square-cheeks/plans"
MODEL = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
CAD = DOC / "FreeCAD"
V = runpy.run_path(str(DOC / "replay/checks/review_check.py"))
need, prop, members = V["need"], V["prop"], V["members"]
OBJECTS = "ObjectData/Object"
VIEWS = "ViewProviderData/ViewProvider"
PAIRS = ("C1", "C2", "C3")
LAYERS = ("Upper", "Lower")


class VisibleAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        need(sha256(MODEL.read_bytes()).hexdigest() == V["ORIGINAL"], "Item 4 source")
        cls.base = V["load"](MODEL)
        cls.review = V["load"](CAD / "Maryport-All-visible.FCStd")

    def test_present(self):
        data = V["check"](self.base, self.review)
        self.assertEqual(data["unchanged_breps"], 372)
        self.assertEqual(data["visible_containers"], 33)

    def test_missing(self):
        src = self.review.copy()
        del src["GuiDocument.xml"]
        with self.assertRaisesRegex(ValueError, "Missing GUI"):
            V["check"](self.base, src)

    def test_corrupt(self):
        # Includes the original failure of a hidden parent above visible children.
        V["negative"](self.base, self.review)


def section(files, pair, layer, source, survey):
    gui = ET.fromstring(files["GuiDocument.xml"])
    cam = gui.find("Camera")
    need(
        cam is not None
        and "OrthographicCamera" in cam.get("settings", "")
        and ["orientation", "0", "0", "1", "0"]
        in [line.split() for line in cam.get("settings", "").splitlines()],
        "Plan camera",
    )
    nodes = members(ET.fromstring(files["Document.xml"]), OBJECTS)
    views = members(gui, VIEWS)
    expected = set()
    for side in "AB":
        row = survey[pair + side + layer]
        expected.update((row["cheek"], row["former"]))
        for key, obj in source.items():
            role = prop(obj, "Role")
            if (
                key.startswith("Module_" + pair + side)
                and role is not None
                and role.get("value")
                in {
                    "Wall panel",
                    "Seam panel",
                    "Straight front wall",
                    "Half-lapped grid",
                }
            ):
                expected.add(key)
    need(set(nodes) == set(views) == expected, "Section inventory")
    shapes = set()
    for name, obj in nodes.items():
        need(prop(obj, "Source").get("value") == name, "Wrong source")
        for node in (obj, views[name]):
            need(prop(node, "Visibility").get("value") == "true", "Hidden " + name)
        need(
            float(prop(views[name], "Transparency").get("value")) < 100,
            "Invisible " + name,
        )
        key = prop(obj, "Shape").get("file")
        need(key not in shapes and bool(files.get(key)), "Missing or shared BRep")
        shapes.add(key)
    for side in "AB":
        row = survey[pair + side + layer]
        label = prop(nodes[row["cheek"]], "Label").get("value")
        need(
            row["part"] in label and label.endswith(f"{row['setback']} mm"),
            "Wrong cheek",
        )


class ModulePlans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = members(ET.fromstring(V["load"](MODEL)["Document.xml"]), OBJECTS)
        cls.survey = json.loads((DOC.parent / "sections.json").read_text())["ends"]

    def test_present(self):
        gallery = (DOC / "Plans.html").read_text()
        for layer in LAYERS:
            for pair in (*PAIRS, "All"):
                key = pair + "-" + layer
                sheet = (DOC / "Drawings" / (key + ".svg")).read_text()
                self.assertEqual(
                    gallery.count(
                        '<template id="sheet-' + key + '">' + sheet + "</template>"
                    ),
                    1,
                    key,
                )
                drawing = ET.fromstring(sheet)
                self.assertEqual(
                    len(drawing.findall('.//*[@data-edge="square"]')),
                    6 if pair == "All" else 2,
                )
                if pair in PAIRS:
                    section(
                        V["load"](CAD / (key + ".FCStd")),
                        pair,
                        layer,
                        self.source,
                        self.survey,
                    )

    def test_missing(self):
        files = V["load"](CAD / "C2-Upper.FCStd")
        xml = ET.fromstring(files["Document.xml"])
        xml.find("ObjectData").remove(members(xml, OBJECTS)["Module_C2BMatingCheek"])
        files["Document.xml"] = ET.tostring(xml)
        with self.assertRaisesRegex(ValueError, "Section inventory"):
            section(files, "C2", "Upper", self.source, self.survey)

    def test_corrupt(self):
        files = V["load"](CAD / "C3-Lower.FCStd")
        gui = ET.fromstring(files["GuiDocument.xml"])
        prop(members(gui, VIEWS)["Module_C3ALowerFormer"], "Visibility").set(
            "value", "false"
        )
        files["GuiDocument.xml"] = ET.tostring(gui)
        with self.assertRaisesRegex(ValueError, "Hidden Module_C3ALowerFormer"):
            section(files, "C3", "Lower", self.source, self.survey)
