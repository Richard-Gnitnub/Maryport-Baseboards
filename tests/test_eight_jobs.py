"""Eight-sheet setup acceptance, including the GUI defaults lost by a headless save."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import ClassVar
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from eight_sheet import job_checks


class NativeSetups(unittest.TestCase):
    # Independent witnesses from the eight-sheet register. 01A includes three
    # transferred parts. 08B-02 now sits inside a former on 07A.
    ids: ClassVar = [
        "01A-01",
        "01A-02",
        "01A-05",
        "01A-06",
        "01A-07",
        "01C-02",
        "02C-09",
        "03D-06",
    ]
    stock: ClassVar = [665, 1390, 12]

    def setUp(self):
        self.row = {
            "parts": self.ids,
            "clones": self.ids,
            "stock": self.stock,
            "trial_seats": 6,
            "tools": 0,
            "operations": 0,
            "commands": 0,
            "saved": True,
            "recomputed": True,
        }

    def test_desktop_visibility(self):
        # Single part on 08B. A valid headless job can still open with a blank view.
        root = ET.fromstring(
            '<Document><Camera settings="OrthographicCamera { orientation 0 0 1 0 }"/><ViewProviderData/></Document>'
        )
        props = {}
        for name in (
            "Part08B_01",
            "Clone",
            "Job",
            "Stock001",
            "TrialSeats",
            "Model",
            "Tools",
            "SetupSheet",
            "Operations",
        ):
            view = ET.SubElement(
                root.find("ViewProviderData"), "ViewProvider", name=name
            )
            props[name] = ET.SubElement(view, "Properties")
            visibility = ET.SubElement(props[name], "Property", name="Visibility")
            ET.SubElement(
                visibility, "Bool", value="false" if name == "Clone" else "true"
            )
        display = ET.SubElement(props["Stock001"], "Property", name="DisplayMode")
        ET.SubElement(display, "Integer", value="2")
        proxy = ET.SubElement(props["Job"], "Property", name="Proxy")
        ET.SubElement(
            proxy, "Python", {"class": "ViewProvider", "module": "Path.Main.Gui.Job"}
        )
        job_checks.check_view(root, ["08B-01"])
        for name in ("Part08B_01", "Clone", "Stock001", "TrialSeats"):
            flag = props[name].find("Property/Bool")
            value = flag.get("value")
            flag.set("value", "false" if value == "true" else "true")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "desktop"):
                job_checks.check_view(root, ["08B-01"])
            flag.set("value", value)
        props["Job"].remove(proxy)
        with self.assertRaisesRegex(ValueError, "desktop"):
            job_checks.check_view(root, ["08B-01"])

    def test_present(self):
        rosters = job_checks.rosters()
        self.assertEqual(len(rosters), 28)
        self.assertEqual(sum(len(parts) for _, parts in rosters.values()), 155)
        self.assertEqual(rosters["01A"], (self.stock, self.ids))
        self.assertEqual(rosters["08B"], ([541, 1410, 12], ["08B-01"]))
        job_checks.check_record("01A", self.row, self.stock, self.ids)

    def test_missing(self):
        for field in self.row:
            with self.subTest(field=field), self.assertRaises(ValueError):
                record = self.row.copy()
                del record[field]
                job_checks.check_record("01A", record, self.stock, self.ids)
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Wrong setup files"):
                job_checks.validate(tmp)
            path = Path(tmp) / "01A.FCStd"
            with ZipFile(path, "w") as output:
                output.writestr("Document.xml", "<Document/>")
                output.writestr("Job.nc", b"")
            with self.assertRaisesRegex(ValueError, "Damaged setup"):
                job_checks.saved_job(path, self.ids)

    def test_corrupt(self):
        for field, damage in {
            "parts": self.ids + ["08B-02"],
            "clones": self.ids[:-1] + ["01A-05"],
            "stock": [1390, 665, 12],
            "trial_seats": 5,
            "tools": 1,
            "operations": 1,
            "commands": 2,
            "saved": False,
            "recomputed": False,
        }.items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                job_checks.check_record(
                    "01A", {**self.row, field: damage}, self.stock, self.ids
                )
        # Job.onDocumentRestored clears this payload before a native API read.
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "01A.FCStd"
            with ZipFile(path, "w") as output:
                output.writestr("Job.nc", b"stale path")
            with self.assertRaisesRegex(ValueError, "Saved motion"):
                job_checks.saved_job(path, self.ids)
