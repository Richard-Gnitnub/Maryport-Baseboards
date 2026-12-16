"""Preserve the approved assembly, all its views and the global square-end rule."""

import unittest
from xml.etree import ElementTree as ET

from test_square_cheek_assembly import archive
from test_square_ends import BASE_SHA, PANELS, ROOT, file, gate, inspect

APPROVED = "0beef08e914c533811a55bb93bf207b45e5da527510a2b34a302aaff64990915"
MODEL = ROOT / "sources/ApprovedEnds/Curves_Assembly.FCStd"
DOC = "Document.xml"


class IntegratedEnds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = archive(ROOT / gate.MODEL, APPROVED)
        cls.integrated = archive(MODEL)

    def check(self, data):
        self.assertEqual(data.keys(), self.review.keys(), "Member inventory")
        self.assertEqual(sum(n.endswith(".brp") for n in data), 372)
        for name in PANELS:
            inspect(name, data[file(name)])
        for key, original in self.review.items():
            if key != DOC:
                self.assertTrue(original == data[key], key)
        expected = ET.fromstring(self.review[DOC])
        for prop, value in (
            ("Label", "Maryport - Approved square ends"),
            (
                "Comment",
                "Integrated design. S1 panel ends and notches, C3 rear tabs "
                "and matching seats. Manufacturing blocked.",
            ),
        ):
            expected.find(f'Properties/Property[@name="{prop}"]/String').set("value", value)
        self.assertTrue(ET.tostring(expected) == ET.tostring(ET.fromstring(data[DOC])),
                        "Unexpected document changes")

    def test_present(self):
        self.assertIn(MODEL, gate.candidates(ROOT))
        self.check(self.integrated)

    def test_missing(self):
        for key in (file("Frame_S1JoinC1_S1"), file("Module_C3BLowerFormer"), "GuiDocument.xml"):
            with self.subTest(key=key), self.assertRaisesRegex(AssertionError, "Member inventory"):
                self.check({k: v for k, v in self.integrated.items() if k != key})

    def test_corrupt(self):
        bevels = archive(ROOT / gate.BASE, BASE_SHA)
        for part in ("Frame_S1JoinC1_S1", "Module_C3BMatingCheek"):
            key = file(part)
            with self.subTest(part=part), self.assertRaisesRegex(ValueError, "Sloped crosscut"):
                self.check({**self.integrated, key: bevels[key]})
        key = file("Module_C3BLowerFormer")
        with self.assertRaisesRegex(AssertionError, "C3BLowerFormer"):
            self.check({**self.integrated, key: bevels[key]})
        with self.assertRaisesRegex(AssertionError, "Unexpected document changes"):
            self.check({**self.integrated, DOC: self.review[DOC]})
