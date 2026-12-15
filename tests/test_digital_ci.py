"""Workshop status must never decide or obscure the result of a digital replay."""

from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from digital_ci import progress, summary

HEAD = "a" * 40
GOOD = dict(
    digital_regression="PASS",
    commit=HEAD,
    unit_tests=1,
    reports_sha256={"unit.json": "b" * 64},
)


class DigitalTests(unittest.TestCase):
    def test_present(self):
        self.assertEqual(
            summary(GOOD, HEAD),
            summary(dict(GOOD, manufacturing_release="BLOCKED"), HEAD),
        )
        self.assertIn("Digital regression passed", summary(GOOD, HEAD))
        self.assertEqual(
            list(
                progress(
                    [
                        "BLOCKED: physical validation and manufacturing release\n",
                        "PASS: replay\n",
                    ]
                )
            ),
            ["PASS: replay"],
        )

    def test_missing(self):
        for absent in GOOD:
            with self.subTest(field=absent), self.assertRaises(ValueError):
                summary({k: v for k, v in GOOD.items() if k != absent}, HEAD)

    def test_corrupt(self):
        for patch in [
            dict(digital_regression="FAIL"),
            dict(commit="c" * 40),
            dict(unit_tests=0),
            dict(reports_sha256={}),
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                summary({**GOOD, **patch}, HEAD)
        failures = [
            "FAIL: saved path",
            "BLOCKED: missing FreeCAD",
            "BLOCKED: manufacturing release AND missing reports",
        ]
        self.assertEqual(list(progress(failures)), failures)
        job = subprocess.run(
            [
                "bash",
                "-o",
                "pipefail",
                "-c",
                '(echo "FAIL: alignment"; exit 7) | "$1" "$2"',
                "test",
                sys.executable,
                str(SCRIPTS / "digital_ci.py"),
            ],
            text=True,
            capture_output=True,
        )
        self.assertEqual(job.stdout.strip(), "FAIL: alignment")
        self.assertEqual(job.returncode, 7)
