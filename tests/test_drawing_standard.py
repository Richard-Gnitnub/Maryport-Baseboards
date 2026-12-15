"""The reference and each new exploded sheet must preserve traceable part identities."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from flush.proof import SHEET, TEMPLATE, review, standard


class DrawingTests(unittest.TestCase):
    def test_present(self):
        rows = review()
        self.assertGreaterEqual(len(rows), 2)
        for name in (TEMPLATE, SHEET):
            self.assertEqual(standard.verify(name)["parts"], 6)

    def test_missing(self):
        raw = SHEET.read_bytes()
        for anchor in ("key-D", "guides", "inset", "flush", "J"):
            with self.subTest(anchor=anchor), self.assertRaises(ValueError):
                standard.drawing(
                    raw.replace(f'id="{anchor}"'.encode(), b""),
                    json.loads(SHEET.with_suffix(".json").read_bytes()),
                )

    def test_corrupt(self):
        raw = SHEET.read_bytes()
        info = json.loads(SHEET.with_suffix(".json").read_bytes())
        for src, dest in [
            (b"09B-03", b"09B-04"),
            (b'id="key-C"', b'id="key-J"'),
            (b'font-size="18"', b'font-size="8"'),
            (b'id="J"', b'id="J" opacity="0"'),
            (b"url(#honey)", b"url(#lost)"),
            (b"Not to scale", b"Full scale"),
        ]:
            with self.subTest(defect=dest), self.assertRaises(ValueError):
                standard.drawing(raw.replace(src, dest), info)
