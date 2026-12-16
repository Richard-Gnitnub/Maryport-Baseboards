"""Exercise the handoff between independently tested native fit and setup checks."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from eight_sheet import gate, plan

DATA = ROOT / "sources/EightSheet"
COMMIT = "d" * 40
IDENTITY = {
    "commit": COMMIT,
    "status": "PASS",
    "FreeCAD": ["1", "1", "4"],
    "OCCT": "7.8.1",
    "placements_sha256": "41963f647c508aee4821fa23dd0dbf8f9b9997ef8aeba20c7ea468a5d2fb4ae9",
    "stock_sha256": "2cfb654b141812b00fd471a5c4450d0679d5289b9a2fd64c3316f66f830fb9f9",
    "toolpaths": "NOT RUN",
    "workholding": "NOT RUN",
    "manufacturing": "BLOCKED",
}


class EightSheetGate(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        self.selection = plan.verify()
        # Only the report fields exchanged by the two workers belong in this fixture.
        placements = json.loads((DATA / "placements.json").read_bytes())
        stock = json.loads((DATA / "stock.json").read_bytes())["proposed"]
        self.fit = {
            **IDENTITY,
            "measurements": placements,
            "depth_flags": [
                "01D-03",
                "05B-02",
                "06D-02",
                "07A-09",
                "07D-14",
                "08C-09",
                "08C-13",
            ],
        }
        self.jobs = {**IDENTITY, "jobs": {}}
        (self.out / "jobs").mkdir()
        for blank, (_, _, width, length) in stock.items():
            ids = sorted(k for k, v in placements.items() if v["blank"] == blank)
            data = blank.encode()
            (self.out / "jobs" / f"{blank}.FCStd").write_bytes(data)
            self.jobs["jobs"][blank] = {
                "sha256": hashlib.sha256(data).hexdigest(),
                "parts": ids,
                "clones": ids.copy(),
                "stock": [width, length, 12],
            }

    def bind(self):
        (self.out / "fit.json").write_text(json.dumps(self.fit))
        (self.out / "jobs/report.json").write_text(json.dumps(self.jobs))
        return gate.bind(self.out, COMMIT, self.selection, self.fit, self.jobs)

    def test_present(self):
        report = self.bind()
        self.assertEqual({k: report[k] for k in IDENTITY}, IDENTITY)
        self.assertEqual(len(report["generated_sha256"]), 30)
        for name, value in report["generated_sha256"].items():
            self.assertEqual(
                value, hashlib.sha256((self.out / name).read_bytes()).hexdigest()
            )
        workflow = (ROOT / ".github/workflows/regression.yml").read_text()
        inputs = workflow.split("  inputs:\n", 1)[1].split("\n  parents:", 1)[0]
        run = 'run: python3 -B scripts/eight_sheet/gate.py "$RUNNER_TEMP/runtime" "$RUNNER_TEMP/eight-sheet"'
        self.assertLess(
            inputs.index("scripts/perimeter_coverage/gate.py"), inputs.index(run)
        )
        self.assertIn("        " + run, inputs.splitlines())
        step = next(s for s in inputs.split("      - name: ") if run in s)
        self.assertNotIn("if:", step)
        self.assertNotIn("continue-on-error", inputs)
        self.assertIn("/eight-sheet/", inputs.split(run)[1])

    def test_missing(self):
        for mapping, key in (
            (self.fit["measurements"], "01A-01"),
            (self.jobs["jobs"], "01A"),
        ):
            with self.subTest(key=key):
                value = mapping.pop(key)
                with self.assertRaises(ValueError):
                    self.bind()
                mapping[key] = value
        (self.out / "jobs/01A.FCStd").unlink()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.bind()

    def test_corrupt(self):
        for name, report in (("fit", self.fit), ("jobs", self.jobs)):
            for key in IDENTITY:
                with (
                    self.subTest(report=name, key=key),
                    patch.dict(report, {key: "stale"}),
                    self.assertRaisesRegex(ValueError, f"Wrong {name} {key}"),
                ):
                    self.bind()
        for target, change in [
            (self.fit["measurements"]["01A-01"], {"blank": "01B"}),
            (self.jobs["jobs"]["01A"], {"clones": ["01B-01"]}),
            (self.jobs["jobs"]["01A"], {"stock": [665, 1390, 9]}),
        ]:
            with (
                self.subTest(change=change),
                patch.dict(target, change),
                self.assertRaises(ValueError),
            ):
                self.bind()
        (self.out / "jobs/01A.FCStd").write_bytes(b"01B")
        with self.assertRaisesRegex(ValueError, "Changed job 01A"):
            self.bind()

    def test_wrong_or_dirty_checkout(self):
        for event, changes in [
            ("b" * 40, b""),
            (COMMIT, b" M scripts/eight_sheet/gate.py"),
        ]:
            with (
                patch.dict(os.environ, GITHUB_SHA=event),
                patch.object(gate, "git", side_effect=[COMMIT.encode(), changes]),
                self.assertRaisesRegex(ValueError, "checkout"),
            ):
                gate.snapshot()

    def test_stale_directory_or_failed_worker_cannot_publish(self):
        with self.assertRaises(FileExistsError):
            gate.run(self.out, self.out)
        fresh = self.out / "new"
        failure = subprocess.CalledProcessError(1, "fit.py")
        with (
            patch.object(gate, "snapshot", return_value=(COMMIT, {})),
            patch.object(gate, "verified_runtime", return_value=self.out / "AppRun"),
            patch.object(subprocess, "run", side_effect=failure) as launch,
            self.assertRaises(subprocess.CalledProcessError),
        ):
            gate.run(self.out, fresh)
        launch.assert_called_once()
        self.assertFalse((fresh / "summary.json").exists())

    def test_commit_change_during_checks_blocks_summary(self):
        fresh = self.out / "pending"
        runtime = self.out / "extracted"
        (self.out / "jobs/report.json").write_text(json.dumps(self.jobs))
        calls = []

        def worker(command, *, env, cwd, check):
            python, flag, script, target = command
            self.assertEqual(python, runtime / "usr/bin/python")
            self.assertEqual(flag, "-B")
            self.assertEqual(cwd, ROOT)
            self.assertTrue(check)
            self.assertIn(str(ROOT / "scripts"), env["PYTHONPATH"].split(os.pathsep))
            calls.append(script)
            if script.name == "fit.py":
                target.write_text(json.dumps(self.fit))
            else:
                (self.out / "jobs").rename(target)

        with (
            patch.object(gate, "snapshot", side_effect=[(COMMIT, {}), ("a" * 40, {})]),
            patch.object(gate, "verified_runtime", return_value=runtime / "AppRun"),
            patch.object(subprocess, "run", side_effect=worker),
            patch.object(gate, "check") as checked_fit,
            patch.object(gate, "validate", return_value=self.jobs) as checked_jobs,
            self.assertRaisesRegex(ValueError, "Checkout changed"),
        ):
            gate.run(self.out, fresh)
        self.assertEqual(
            calls, [ROOT / "scripts/eight_sheet" / s for s in ("fit.py", "jobs.py")]
        )
        checked_fit.assert_called_once_with(self.fit)
        checked_jobs.assert_called_once_with(fresh / "jobs")
        self.assertFalse((fresh / "summary.json").exists())
