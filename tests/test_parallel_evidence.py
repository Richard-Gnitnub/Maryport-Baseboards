"""Check exact-run handoffs with independent, disposable evidence files."""

import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from parallel_evidence import collect, package

RUN = {"commit": "a" * 40, "base": "b" * 40, "run": 7, "attempt": 1, "python": "3.12"}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inbox = self.root / "artifacts"
        self.results = self.root / "results"
        self.output = self.root / "worker"
        self.assertEqual(collect(self.inbox, self.output, (), RUN), {})
        (self.output / "trace.log").write_bytes(b"raw transcript")
        package(self.output, self.inbox / "initial", "initial", RUN, {})

    def test_present(self):
        inherited = collect(self.inbox, self.results, ("initial",), RUN)
        self.assertEqual(inherited, {"trace.log": sha256(b"raw transcript").hexdigest()})
        self.assertEqual((self.results / "trace.log").read_bytes(), b"raw transcript")
        native = self.results / "Curves" / "Assembly.FCStd"
        native.parent.mkdir()
        native.write_bytes(b"\x00\xff")
        package(self.results, self.inbox / "native", "native", RUN, inherited)
        self.assertFalse((self.inbox / "native/files/trace.log").exists())
        merged = collect(self.inbox, self.root / "merged", ("native", "initial"), RUN)
        self.assertEqual(
            merged, {**inherited, "Curves/Assembly.FCStd": sha256(b"\x00\xff").hexdigest()}
        )

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing or unexpected stage"):
            collect(self.inbox, self.results, ("initial", "native"), RUN)
        (self.inbox / "initial/files/trace.log").unlink()
        with self.assertRaisesRegex(ValueError, "empty evidence"):
            collect(self.inbox, self.results, ("initial",), RUN)
        self.assertFalse(self.results.exists())

    def test_corrupt(self):
        (self.inbox / "initial/files/trace.log").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "contents"):
            collect(self.inbox, self.results, ("initial",), RUN)
        self.assertFalse(self.results.exists())

    def test_mixed_workers(self):
        second = self.root / "second-worker"
        second.mkdir()
        (second / "other.log").touch()
        for key in RUN:
            with self.subTest(key=key), TemporaryDirectory() as folder:
                inbox = Path(folder)
                package(self.output, inbox / "first", "first", RUN, {})
                package(second, inbox / "second", "second", {**RUN, key: "different"}, {})
                with self.assertRaisesRegex(ValueError, "Wrong run"):
                    collect(inbox, self.results, ("first", "second"), RUN)
                self.assertFalse(self.results.exists())

    def test_unchanged_parent_required(self):
        inherited = collect(self.inbox, self.results, ("initial",), RUN)
        with self.assertRaisesRegex(ValueError, "empty evidence"):
            package(self.results, self.inbox / "new", "new", RUN, inherited)
        (self.results / "trace.log").write_bytes(b"altered")
        (self.results / "child.log").touch()
        with self.assertRaisesRegex(ValueError, "Inherited evidence changed"):
            package(self.results, self.inbox / "new", "new", RUN, inherited)
        self.assertFalse((self.inbox / "new").exists())

    def test_overlap(self):
        package(self.output, self.inbox / "second", "second", RUN, {})
        with self.assertRaisesRegex(ValueError, "Duplicate evidence"):
            collect(self.inbox, self.results, ("initial", "second"), RUN)
        with self.assertRaisesRegex(ValueError, "Duplicate stage"):
            collect(self.inbox, self.results, ("initial", "initial"), RUN)
        self.assertFalse(self.results.exists())

    def test_conflicting_paths(self):
        second = self.root / "second-worker"
        (second / "trace.log").mkdir(parents=True)
        (second / "trace.log/another").touch()
        package(second, self.inbox / "second", "second", RUN, {})
        with self.assertRaisesRegex(ValueError, "Path conflict"):
            collect(self.inbox, self.results, ("second", "initial"), RUN)
        self.assertFalse(self.results.exists())

    def test_wrong_stage(self):
        (self.inbox / "initial").rename(self.inbox / "changed")
        with self.assertRaisesRegex(ValueError, "stage"):
            collect(self.inbox, self.results, ("changed",), RUN)
        with self.assertRaisesRegex(ValueError, "unexpected stage"):
            collect(self.inbox, self.results, (), RUN)

    def test_traversal(self):
        manifest = self.inbox / "initial/manifest.json"
        manifest.write_bytes(manifest.read_bytes().replace(b"trace.log", b"../escaped.log"))
        with self.assertRaisesRegex(ValueError, "contents"):
            collect(self.inbox, self.results, ("initial",), RUN)
        self.assertFalse((self.root / "escaped.log").exists())

    def test_links_and_unlisted_files(self):
        spare = self.inbox / "initial/files/extra"
        spare.mkdir()
        with self.assertRaisesRegex(ValueError, "empty directory"):
            collect(self.inbox, self.results, ("initial",), RUN)
        spare.rmdir()
        spare.touch()
        with self.assertRaisesRegex(ValueError, "contents"):
            collect(self.inbox, self.results, ("initial",), RUN)
        spare.unlink()
        spare.symlink_to(self.output)
        with self.assertRaisesRegex(ValueError, "linked"):
            collect(self.inbox, self.results, ("initial",), RUN)
        spare.unlink()
        spare.hardlink_to(self.output / "trace.log")
        with self.assertRaisesRegex(ValueError, "linked"):
            collect(self.inbox, self.results, ("initial",), RUN)
