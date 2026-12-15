"""Keep the six native changes and both replay paths bound to independently retained data."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_parallel_web as replay
from parallel_web.preserve import equivalent, inventory

HEAD = "6" * 40
RUN = "a" * 32
STAGES = [
    "access",
    "clearance",
    "interfaces",
    "inventory",
    "joints",
    "rebuild",
    "spacing",
]


def results():
    return {
        task: {**replay.identity(task, HEAD, RUN), "result": {"fixture": True}}
        for task in STAGES
    }


class Evidence(unittest.TestCase):
    def test_present(self):
        replay.inputs()
        self.assertEqual(set(replay.verify_records(results(), HEAD, RUN)), set(STAGES))
        self.assertTrue(equivalent(b"1 0.12456277654321", b"1 0.12456277654322"))
        for path in (
            "scripts/run_regression.sh",
            "scripts/replay_stage.py",
            "scripts/verify_regression_evidence.py",
        ):
            data = (ROOT / path).read_text()
            self.assertIn("parallel_web", data)
            self.assertIn("web07", data)
            self.assertIn("ParallelWeb", data)

    def test_missing(self):
        for key in STAGES:
            rows = results()
            del rows[key]
            with self.assertRaisesRegex(ValueError, "Missing native evidence"):
                replay.verify_records(rows, HEAD, RUN)
        with (
            ZipFile(replay.SOURCE) as parent,
            self.assertRaisesRegex(ValueError, "Unexpected or missing native edit"),
        ):
            replay.check_archives(parent, parent)

    def test_corrupt(self):
        for label, value in (
            ("commit", "4" * 40),
            ("run", "c" * 32),
            ("parent", replay.CANDIDATE),
            ("model", replay.PARENT),
            ("status", "FAIL"),
            ("freecad", "1.0.0"),
        ):
            rows = results()
            rows["joints"][label] = value
            with self.assertRaisesRegex(ValueError, "Stale or failed joints"):
                replay.verify_records(rows, HEAD, RUN)
        self.assertFalse(equivalent(b"1 0.12456277", b"1 0.22456277"))
        with ZipFile(replay.SOURCE) as parent, ZipFile(replay.MODEL) as assembly:
            _, shapes = inventory(parent)
            read = assembly.read
            for name in ("Module_C2AWeb08_1", "Module_C2BWeb03_1"):
                # Revert the approved move or substitute an unrelated web on
                # the fixed corner. Keep the same archive inventory.
                replacement = parent.read(shapes["Module_C2AWeb08_1"])

                def damaged(file, selected=shapes[name], payload=replacement):
                    return payload if file == selected else read(file)

                with (
                    patch.object(assembly, "read", damaged),
                    self.assertRaisesRegex(
                        ValueError, "Unexpected or missing native edit"
                    ),
                ):
                    replay.check_archives(parent, assembly)
