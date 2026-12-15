"""Exercise the required check and the actual handoff between isolated replays."""

import json
import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import parallel_ci as ci
from replay_stage import together

WORKFLOW = (ROOT / ".github/workflows/regression.yml").read_text()
WORKERS = {
    "inputs",
    "reference",
    "parents",
    "parts",
    "diamonds",
    "corners",
    "formers-a",
    "formers-b",
    "formers-c",
    "finishing",
}


class GateTests(unittest.TestCase):
    def gate(self, statuses):
        # Run the exact shell guard from the required job without a GitHub runner.
        guard = WORKFLOW.split("Require every worker to succeed", 1)[1]
        script = textwrap.dedent(guard.split("run: |\n", 1)[1].split("      - uses:", 1)[0])
        self.assertTrue(script.strip())
        return subprocess.run(
            ["bash", "-eo", "pipefail", "-c", script],
            env={**os.environ, "RESULTS": json.dumps(statuses)},
            capture_output=True,
            check=False,
            text=True,
        )

    def test_present(self):
        guard = self.gate(["success"] * 6)
        self.assertEqual(guard.returncode, 0, guard.stderr)
        self.assertEqual(WORKFLOW.count("name: maryport-regression"), 1)
        self.assertIn("needs: [inputs, parents, parts, independent, formers, finishing]", WORKFLOW)
        self.assertIn("always()", WORKFLOW.split("name: maryport-regression", 1)[1])
        self.assertCountEqual(ci.UPSTREAM["verify"], WORKERS)
        for group in "abc":
            self.assertEqual(ci.UPSTREAM["formers-" + group], ("parents",))
        self.assertEqual(ci.UPSTREAM["finishing"], ("parents", "parts"))

    def test_missing(self):
        for statuses in ([], ["success"] * 5, ["success"] * 5 + ["skipped"]):
            with self.subTest(statuses=statuses):
                check = self.gate(statuses)
                self.assertNotEqual(check.returncode, 0)
                self.assertIn("Incomplete parallel regression", check.stderr)

    def test_corrupt(self):
        for status in ("failure", "cancelled", "pending"):
            check = self.gate(["success"] * 3 + [status] + ["success"] * 2)
            self.assertNotEqual(check.returncode, 0)
            self.assertIn("Incomplete parallel regression", check.stderr)

    def test_failed_process_escapes_parallel_group(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            together((sys.executable, "-c", "pass"), (sys.executable, "-c", "raise SystemExit(7)"))
        self.assertEqual(failure.exception.returncode, 7)

    def test_wrong_base_prevents_final_success(self):
        with TemporaryDirectory() as temp:
            work = Path(temp)
            identity = {"commit": "a" * 40, "base": "b" * 40, "python": "3.12", "geos": "3.14"}
            record = {
                **identity,
                "base": "c" * 40,
                "digital_regression": "PASS",
                "manufacturing_release": "BLOCKED",
                "unit_tests": 1,
                "reports_sha256": {"unit.json": "1" * 64},
            }
            (work / "verification.json").write_text(json.dumps(record))
            with self.assertRaisesRegex(ValueError, "Wrong final verification"):
                ci.finish(work, work, identity)

    def test_stage_cannot_succeed_without_its_parents(self):
        with (
            TemporaryDirectory() as temp,
            patch.object(ci, "identify", return_value={"run": "1"}),
            patch.object(ci, "record") as execute,
        ):
            work = Path(temp)
            for stage in ["finishing", "formers-a", "verify"]:
                with self.assertRaisesRegex(ValueError, "Missing"):
                    ci.run(stage, "b" * 40, work, work)
            execute.assert_not_called()
