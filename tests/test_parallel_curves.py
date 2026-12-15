"""Parallel former groups must reconstruct the same ten sheets and twelve seat jobs."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from curves import former

COMMIT = "1" * 40
ORDER = ["03A", "04A", "01A", "01B", "02A", "02B", "05A", "06A", "08A", "09A"]


class FormerGroups(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.out = Path(scratch.name)
        self.parents = {}
        self.rows = {}
        # Synthetic transport fixture. Split known totals across the ten sheets.
        for i, blank in enumerate(ORDER):
            self.parents[blank] = (None, {"sha256": str(i) * 64}, None)
            seats = [f"Curves_{blank}-01_Seats.FCStd"]
            if blank in ("03A", "04A"):
                seats.append(f"Curves_{blank}-02_Seats.FCStd")
            sheet = f"Maryport_Curves_{blank}.FCStd"
            for name in [sheet, *seats, blank + ".json", blank + "_stock.json"]:
                (self.out / name).write_text(name)
            self.rows[blank] = {
                "blank": blank,
                "sheet": sheet,
                "seat_setups": seats,
                "prior_sha256": str(i) * 64,
                "prior_missing": 6 + (i < 2),
                "slots": 7 + (i < 4),
                "seats": 14 + (i < 2),
                "through": 17 + (i < 7),
                "moved_tabs": i % 2,
            }
        self.reports = {
            group: former.group_report(self.out, group, [self.rows[k] for k in blanks], COMMIT)
            for group, blanks in reversed(former.GROUPS.items())
        }

    def join(self):
        return former.assemble(self.out, self.reports, self.parents, COMMIT)

    def test_present(self):
        self.assertEqual(set(self.reports), {"Formers-a", "Formers-b", "Formers-c"})
        self.assertEqual(sorted(map(len, former.GROUPS.values())), [3, 3, 4])
        files = [key for report in self.reports.values() for key in report["hashes"]]
        self.assertCountEqual(files, (p.name for p in self.out.iterdir()))
        combined = self.join()
        self.assertEqual(combined, former.summarize(self.out, list(self.rows.values())))
        self.assertEqual([row["blank"] for row in combined["sequence"]], ORDER)
        self.assertEqual(len(combined["jobs"]), 22)

    def test_missing(self):
        for group in list(self.reports):
            report = self.reports.pop(group)
            with self.assertRaisesRegex(ValueError, "Missing.*group"):
                self.join()
            self.reports[group] = report
        (self.out / "Curves_04A-02_Seats.FCStd").unlink()
        with self.assertRaisesRegex(ValueError, "Missing former output"):
            self.join()

    def test_corrupt(self):
        first = self.reports["Formers-a"]
        for patch in ({"commit": "2" * 40}, {"sequence": self.reports["Formers-b"]["sequence"]}):
            self.reports["Formers-a"] = {**first, **patch}
            with self.assertRaisesRegex(ValueError, "former group"):
                self.join()
        self.reports["Formers-a"] = first
        (self.out / "Maryport_Curves_03A.FCStd").write_text("wrong sheet")
        with self.assertRaisesRegex(ValueError, "Stale former group"):
            self.join()

    def test_changed_parent(self):
        self.parents["01A"][1]["sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "Changed parent sheet"):
            self.join()

    def test_wrong_seats(self):
        self.rows["03A"]["seat_setups"] = self.rows["04A"]["seat_setups"]
        with self.assertRaisesRegex(ValueError, "Wrong former setups"):
            self.join()

    def test_bad_inventory(self):
        self.rows["04A"]["slots"] -= 1
        with self.assertRaisesRegex(ValueError, "Corner former inventory"):
            self.join()
