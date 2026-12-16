"""Require scheme-wide coverage, authenticated evidence and the C3 native CI step."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from southeast import gate


class SoutheastCoverage(unittest.TestCase):
    def test_present(self):
        self.assertIn(ROOT / gate.MODEL, gate.candidates(ROOT))
        workflow = (ROOT / ".github/workflows/regression.yml").read_text()
        inputs = workflow.split("  parents:", 1)[0]
        for checker in ("square_ends", "southeast"):
            self.assertIn(f"run: python3 -B scripts/{checker}/gate.py ", inputs)
        # Every newly named assembly discovered by the native end audit stays in scope.
        successor = ROOT / "sources/Next/Frame.FCStd"
        paths = gate.ends.candidates(ROOT) + [successor]
        with patch.object(gate.ends, "candidates", return_value=paths):
            self.assertIn(successor, gate.candidates(ROOT))

    def test_missing(self):
        paths = gate.ends.candidates(ROOT)
        for missing in (*gate.BEFORE, gate.MODEL):
            partial = [p for p in paths if p != ROOT / missing]
            with (
                patch.object(gate.ends, "candidates", return_value=partial),
                self.assertRaisesRegex(ValueError, "Old assembly|Missing southeast"),
            ):
                gate.candidates(ROOT)
        with self.assertRaisesRegex(ValueError, "Missing surface"):
            gate.coverage(
                {
                    "status": "PASS",
                    "rejected_controls": list(gate.DEFECTS),
                    "surfaces": {z: {} for z in ("1350", "1362", "1450")},
                }
            )

    def test_corrupt(self):
        # Neither rolling the exemption forward nor reusing a parent's report is valid.
        original = gate.digest
        for altered in (*gate.BEFORE, gate.REVIEW):

            def substitute(path, altered=altered):
                return original(ROOT / gate.MODEL if path == ROOT / altered else path)

            with (
                patch.object(gate, "digest", side_effect=substitute),
                self.assertRaisesRegex(ValueError, "Old assembly|Approval changed"),
            ):
                gate.candidates(ROOT)
        with self.assertRaisesRegex(ValueError, "Evidence mismatch"):
            gate.identity({"assembly": original(ROOT / gate.PARENT)}, ROOT / gate.MODEL)
        with self.assertRaisesRegex(ValueError, "Missing negative controls"):
            gate.coverage({"status": "PASS", "rejected_controls": ["overlong web"] * 8})
