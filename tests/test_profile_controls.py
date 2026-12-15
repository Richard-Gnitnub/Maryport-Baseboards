"""Negative controls for R12 profiles. Mutate disposable in-memory documents only."""

import io
import re
import struct
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_profile_controls import check_job, prop, reference_archive, tab_schedules


SHEET = "Sheet_01/Maryport_R12_01A_Tabs.FCStd"
TRIAL = "Trials/Maryport_R12_08D-03_Fascia_Opening_Tabs.FCStd"


def shift_path(data):
    return re.sub(rb"\bX(-?\d+\.\d+)", lambda m: f"X{float(m[1]) + 1:.6f}".encode(), data)


def shift_centres(raw):
    points = bytearray(raw)
    for offset in range(4, len(points), 24):
        x, = struct.unpack_from("<d", points, offset)
        struct.pack_into("<d", points, offset, x + 1)
    return bytes(points)


class ProfileControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with reference_archive() as archive:
            cls.schedules = tab_schedules(archive)
            cls.jobs = {name: archive.read(name) for name in (SHEET, TRIAL)}

    def check(self, project, *, shift=(), tab=None, field=None, delete=None):
        output = io.BytesIO()
        with ZipFile(io.BytesIO(self.jobs[project])) as source:
            document = ET.fromstring(source.read("Document.xml"))
            objects = {obj.get("name"): obj for obj in document.findall("./ObjectData/Object")}
            edits = {name + ".nc": shift_path(source.read(name + ".nc")) for name in shift}
            if tab and field:
                prop(objects[tab], field).set("value", "18")
                edits["Document.xml"] = ET.tostring(document)
            elif tab:
                positions = prop(objects[tab], "Positions").get("file")
                edits[positions] = shift_centres(source.read(positions))
            if delete:
                group = prop(objects["Operations"], "Group")
                group.remove(group.find(f"./*[@value='{delete}']"))
                edits["Document.xml"] = ET.tostring(document)
            with ZipFile(output, "w") as copy:
                for key in source.namelist():
                    copy.writestr(key, edits[key] if key in edits else source.read(key))
            with ZipFile(output) as candidate:
                return check_job(source, candidate, self.schedules[project])

    def test_intact_sheet_and_trial(self):
        self.assertEqual(self.check(SHEET), {"outer_tabs": 36, "inner_tabs": 8, "kerf_operations": 0})
        self.assertEqual(self.check(TRIAL), {"outer_tabs": 12, "inner_tabs": 0, "kerf_operations": 3})

    def test_coordinated_profile_and_tab_shift(self):
        with self.assertRaisesRegex(ValueError, "Tabs01A_02: tab 1 differs from scheduled position"):
            self.check(SHEET, tab="Tabs01A_02", shift=("Tabs01A_02", "Profile01A_02"))

    def test_changed_outside_path(self):
        for name in ("Profile01A_02", "Tabs01A_02"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name + ": saved cutter path"):
                self.check(SHEET, shift=(name,))

    def test_changed_tab_parameters(self):
        for key in ("Width", "Height", "Angle"):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "changed tab " + key):
                self.check(SHEET, tab="Tabs01A_02", field=key)

    def test_displaced_inner_tabs(self):
        with self.assertRaisesRegex(ValueError, "InnerTabs01A_01: tab 1 differs from scheduled position"):
            self.check(SHEET, tab="InnerTabs01A_01")

    def test_shifted_trial_kerfs(self):
        with self.assertRaisesRegex(ValueError, "KerfsA: saved cutter path"):
            self.check(TRIAL, shift=("KerfsA",))

    def test_missing_kerf_operation(self):
        with self.assertRaisesRegex(ValueError, "Changed tab or kerf operation inventory"):
            self.check(TRIAL, delete="KerfsA")
