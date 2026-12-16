"""Owner decision on the eight sheets. Expected values come from the reviewed drawings."""

import hashlib
import json
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from eight_sheet import plan

DATA = ROOT / "sources/EightSheet"
PLACEMENTS = "41963f647c508aee4821fa23dd0dbf8f9b9997ef8aeba20c7ea468a5d2fb4ae9"
STOCK = "2cfb654b141812b00fd471a5c4450d0679d5289b9a2fd64c3316f66f830fb9f9"


class Approval(unittest.TestCase):
    def test_present(self):
        result = plan.verify()
        self.assertEqual(result["placements_sha256"], PLACEMENTS)
        self.assertEqual(result["stock_sha256"], STOCK)
        self.assertEqual(result["manufacturing"], "BLOCKED")
        self.assertEqual(result["toolpaths"], "NOT RUN")
        self.assertEqual(
            (result["manual"], result["parts"], result["nested"]), (107, 155, 60)
        )
        jobs = result["jobs"]
        self.assertEqual(len(jobs), 28)
        self.assertEqual({key[:2] for key in jobs}, {f"{i:02}" for i in range(1, 9)})
        self.assertEqual(jobs["08B"]["part_ids"], ["08B-01"])
        self.assertIn("09A-01", jobs["06A"]["part_ids"])
        self.assertEqual(
            set(jobs["01A"]["part_ids"]),
            {
                "01A-01",
                "01A-02",
                "01A-05",
                "01A-06",
                "01A-07",
                "01C-02",
                "02C-09",
                "03D-06",
            },
        )

    def test_missing(self):
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "copy"
            shutil.copytree(DATA, copy)
            (copy / "placements.json").unlink()
            with self.assertRaises(FileNotFoundError):
                plan.selection(copy)

    def test_corrupt(self):
        # Even a coordinated edit of both the candidate and its declared digest must fail.
        with TemporaryDirectory() as tmp:
            copy = Path(tmp) / "copy"
            shutil.copytree(DATA, copy)
            f = copy / "placements.json"
            rows = plan.load(f)
            rows["02A-02"]["x"] += 0.01
            f.write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, "Changed placements"):
                plan.selection(copy)
            source = copy / "selection.json"
            decision = plan.load(source)
            decision["inputs"][f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
            source.write_text(json.dumps(decision))
            with self.assertRaisesRegex(ValueError, "owner selection"):
                plan.selection(copy)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            json.loads('{"01A-01":1,"01A-01":2}', object_pairs_hook=plan.unique)


class SawPlan(unittest.TestCase):
    def setUp(self):
        self.stock = plan.load(DATA / "stock.json")
        self.blanks = self.stock["proposed"]

    def test_present(self):
        plan.sheets(self.stock, self.blanks)
        self.assertEqual(self.blanks["01C"], [0, 1394, 680, 870])
        self.assertEqual(self.blanks["02D"], [684, 1394, 536, 720])
        self.assertEqual(
            self.stock["unused_stock"],
            {
                "01E": [0, 2268, 1220, 172],
                "02E": [0, 2118, 1220, 322],
                "03CD": [0, 1394, 1220, 1046],
                "04CD": [0, 1394, 1220, 1046],
            },
        )
        self.assertEqual(len(self.stock["original"]), 32)
        self.assertEqual(self.stock["separate_lip_offcut"], [270, 900, 10])

    def test_missing(self):
        del self.stock["unused_stock"]["03CD"]
        with self.assertRaisesRegex(ValueError, "spare"):
            plan.sheets(self.stock, self.blanks)

    def test_corrupt(self):
        self.blanks["01D"][0] -= 1
        with self.assertRaisesRegex(ValueError, "Saw split"):
            plan.sheets(self.stock, self.blanks)
        self.blanks["01D"][0] += 1
        self.blanks["09B"] = self.blanks["06B"]
        with self.assertRaisesRegex(ValueError, "inventory"):
            plan.sheets(self.stock, self.blanks)


class HandFabrication(unittest.TestCase):
    def setUp(self):
        self.manual = plan.register(DATA / "manual.csv", "Original reference")
        self.cuts = plan.register(DATA / "source.csv", "part_id")
        self.parts = plan.load(DATA / "placements.json")
        self.risers = {
            k: r["cad_object"]
            for k, r in self.cuts.items()
            if r["role"] == "Raised track-bed riser"
        }

    def check(self):
        plan.manual_parts(self.manual, self.risers, self.cuts, self.parts)

    def test_present(self):
        self.check()
        self.assertEqual(len(self.manual), 107)
        self.assertEqual(self.manual["08D-04"]["CAD reference"], "C4TrackRiser02")
        self.assertIn(
            "pocket", self.manual["03B-04"]["Special geometry and fit for review"]
        )
        self.assertEqual(
            sum(self.cuts[k]["role"] == "Raised track bed" for k in self.parts), 14
        )
        self.assertTrue({"01A-03", "01A-04", "08D-04"} <= self.manual.keys())
        self.assertIn("01A-02", self.parts)

    def test_missing(self):
        del self.manual["08D-04"]
        with self.assertRaisesRegex(ValueError, "Manual scope"):
            self.check()

    def test_corrupt(self):
        field = "Special geometry and fit for review"
        for key, issue in (
            ("08B-09", "S1 advisory"),
            ("03D-08", "Foot relief"),
            ("01A-03", "Riser position"),
            ("03B-04", "Riser pocket"),
        ):
            with self.subTest(part=key):
                before = self.manual[key][field]
                self.manual[key][field] = (
                    before.split(".")[0] if key == "03B-04" else ""
                )
                with self.assertRaisesRegex(ValueError, issue):
                    self.check()
                self.manual[key][field] = before
        self.parts["08D-04"] = self.parts.pop("08B-01")
        with self.assertRaisesRegex(ValueError, "Manual scope"):
            self.check()
        del self.parts["08D-04"]
        with self.assertRaisesRegex(ValueError, "Track bed"):
            self.check()


class Sources(unittest.TestCase):
    def test_present(self):
        ids = plan.retained_shapes(DATA)
        self.assertEqual(len(ids), 108)
        self.assertIn("01A-06", ids)
        self.assertNotIn("02A-02", ids)
        self.assertNotIn("08D-04", ids)

    def test_missing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(DATA / "retained.json", root / "retained.json")
            with ZipFile(root / "retained.zip", "w"):
                pass
            with self.assertRaisesRegex(ValueError, "missing shape"):
                plan.retained_shapes(root)

    def test_corrupt(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(DATA / "retained.json", root / "retained.json")
            with (
                ZipFile(DATA / "retained.zip") as src,
                ZipFile(root / "retained.zip", "w") as dst,
            ):
                for name in src.namelist():
                    dst.writestr(
                        name, src.read("01A-07.brep" if name == "01A-06.brep" else name)
                    )
            with self.assertRaisesRegex(ValueError, "Wrong solid"):
                plan.retained_shapes(root)


class Placements(unittest.TestCase):
    def setUp(self):
        self.rows = plan.register(DATA / "parts.csv", "Reference ID")
        self.p = plan.load(DATA / "placements.json")
        self.stock = plan.load(DATA / "stock.json")["proposed"]
        self.cuts = plan.register(DATA / "source.csv", "part_id")
        self.hosts = {
            k for k, r in self.cuts.items() if r["role"] == "Perimeter former"
        }
        self.flags = plan.load(DATA / "selection.json")["check_depth"]

    def check(self):
        return plan.placements(
            self.p,
            plan.load(DATA / "reference.json"),
            self.cuts,
            self.rows,
            self.hosts,
            self.stock,
            self.flags,
        )

    def test_present(self):
        gaps = self.check()
        self.assertEqual(len(self.hosts), 24)
        self.assertEqual(len(gaps), 60)
        self.assertAlmostEqual(min(gaps.values()), 12.9691, 4)
        for guest, host in [
            ("08B-02", "07A-06"),
            ("07B-06", "03B-11"),
            ("06D-05", "06A-02"),
        ]:
            self.assertEqual(self.p[guest]["host"], host)
        self.assertEqual(len(self.flags), 7)

    def test_missing(self):
        self.flags.remove("08C-13")
        with self.assertRaisesRegex(ValueError, "Depth flag"):
            self.check()

    def test_corrupt(self):
        self.p["02A-02"]["x"] += 0.1
        with self.assertRaisesRegex(ValueError, "Placement bounds"):
            self.check()
        self.p["02A-02"]["x"] -= 0.1
        self.p["02A-02"]["host"] = "01A-01"
        self.rows["02A-02"]["Inside former"] = "01A-01"
        with self.assertRaisesRegex(ValueError, "Opening"):
            self.check()
