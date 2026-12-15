"""Independent assembly and recording requirements for MP-GEO-002."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import run_web07 as replay
from web07.limits import check_stations


def stations():
    # First centre, then pitches on A and B. Obtain every midpoint separately
    # from the schedule used to locate the bores in the production verifier.
    dimensions = {
        "C1A06": (10, 26, 26),
        "C1A07": (10, 36, 46),
        "C1A08": (10, 46, 46),
        "C1B03": (29.5, 26, 46),
        "C1B09": (42, 36, 46),
        "C2A08": (10, 30, 46),
        "C2A09": (10, 26, 46),
        "C2A10": (10, 26, 26),
        "C2B03": (11, 43, 65),
        "C2B04": (30, 26, 46),
        "C2B07": (19.5, 36, 62),
        "C3A01": (10, 46, 46),
        "C3A05": (12, 39.200054, 36),
        "C3B02": (10, 36, 46),
        "C3B06": (10, 46, 46),
    }
    result = {}
    for site, (a, upper, lower) in dimensions.items():
        for layer, span in [("Upper", upper), ("Lower", lower)]:
            fingers = [a + span] if site == "C3B02" else [a, a + span]
            result[site + layer] = {
                "fingers": fingers,
                "sockets": list(fingers),
                "screw": a + span / 2,
                "access": "PASS",
                "setback": 2,
            }
    return result


class EndStations(unittest.TestCase):
    def test_present(self):
        rows = stations()
        self.assertEqual(len(rows), 30)
        self.assertEqual(sum(len(r["fingers"]) for r in rows.values()), 58)
        for value in (1.95, 2.05):
            rows["C3B02Lower"]["setback"] = value
            check_stations(rows)

    def test_missing(self):
        for k in stations():
            rows = stations()
            del rows[k]
            with self.assertRaisesRegex(ValueError, "Missing web layer"):
                check_stations(rows)
            for feature in ("fingers", "sockets"):
                rows = stations()
                rows[k][feature].pop()
                with self.assertRaisesRegex(ValueError, feature):
                    check_stations(rows)

    def test_corrupt(self):
        for k in stations():
            for feature, value in [
                ("setback", 1.94999),
                ("setback", 2.05001),
                ("access", "BLOCKED"),
                ("screw", stations()[k]["screw"] + 0.01),
            ]:
                rows = stations()
                rows[k][feature] = value
                with self.assertRaises(ValueError):
                    check_stations(rows)
        for layer in ("Upper", "Lower"):
            rows = stations()
            for feature in ("fingers", "sockets"):
                rows["C3B02" + layer][feature].insert(0, 10)
            with self.assertRaisesRegex(ValueError, "fingers"):
                check_stations(rows)


class AssemblyProof(unittest.TestCase):
    def test_present(self):
        self.assertEqual(
            replay.PARENT,
            "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287",
        )
        self.assertEqual(
            replay.CANDIDATE,
            "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6",
        )
        replay.inputs()

    def staging(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for name in replay.INPUTS:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, root / name)
        return root

    def test_missing(self):
        root = self.staging()
        (root / "sources/Web07/Curves_Assembly.FCStd").unlink()
        with self.assertRaises(FileNotFoundError):
            replay.inputs(root)

    def test_corrupt(self):
        root = self.staging()
        prior = root / "sources/Curves/Curves_Assembly.FCStd"
        proposed = root / "sources/Web07/Curves_Assembly.FCStd"
        shutil.copyfile(proposed, prior)
        with self.assertRaisesRegex(ValueError, "Changed input sources/Curves"):
            replay.inputs(root)
        shutil.copyfile(ROOT / prior.relative_to(root), prior)
        shutil.copyfile(prior, proposed)
        with self.assertRaisesRegex(ValueError, "Changed input sources/Web07"):
            replay.inputs(root)
        shutil.copyfile(ROOT / proposed.relative_to(root), proposed)
        decision = root / "docs/c3b-single/C3B-02-single.json"
        decision.write_bytes(decision.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Changed input docs/c3b-single"):
            replay.inputs(root)


class ReplayEvidence(unittest.TestCase):
    commit = "a" * 40
    nonce = "f" * 32

    def reports(self):
        return {
            task: {
                "task": task,
                "run": self.nonce,
                "commit": self.commit,
                "parent": replay.PARENT,
                "model": replay.CANDIDATE,
                "freecad": "1.1.4",
                "occt": "7.8.1",
                "status": "PASS",
                "recomputation": "PASS",
                "manufacturing": "BLOCKED",
                "result": {"task": task},
            }
            for task in (
                "inventory",
                "joints",
                "rebuild",
                "interfaces",
                "access",
                "clearance",
            )
        }

    def test_present(self):
        reports = self.reports()
        self.assertEqual(
            replay.verify_records(reports, self.commit, self.nonce),
            {name: {"task": name} for name in reports},
        )

    def test_missing(self):
        for k in self.reports():
            records = self.reports()
            del records[k]
            with self.assertRaisesRegex(ValueError, "Missing native check"):
                replay.verify_records(records, self.commit, self.nonce)

    def test_corrupt(self):
        for key, value in [
            ("model", replay.PARENT),
            ("parent", replay.CANDIDATE),
            ("commit", "b" * 40),
            ("run", "e" * 32),
            ("freecad", "1.0.0"),
            ("occt", "7.8.0"),
            ("status", "FAIL"),
            ("recomputation", "NOT RUN"),
            ("task", "access"),
            ("manufacturing", "PASS"),
        ]:
            records = self.reports()
            records["clearance"][key] = value
            with self.assertRaisesRegex(ValueError, "Stale or failed clearance"):
                replay.verify_records(records, self.commit, self.nonce)
