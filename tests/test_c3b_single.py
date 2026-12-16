"""Compare the single rear finger revision directly with the prior trial sheet."""

import json
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parents[1] / "docs/c3b-single"
SVG = HERE / "C3B-02-single.svg"
BASE = HERE.parent / "c3b-lateral/C3B-02-lateral.svg"
PARENT = "70de014b5d234e675e08e1cfbbbbee82167981ddbebe56bfc212386117d42b84"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def get(doc, key):
    items = doc.findall(f".//*[@id='{key}']")
    require(len(items) == 1, "Missing or duplicate " + key)
    return items[0]


def verify(doc, reg):
    previous = BASE.read_bytes()
    require(
        sha256(previous).hexdigest() == reg.get("parent_sha256") == PARENT, "Parent"
    )
    old = ET.fromstring(previous)
    require(
        reg.get("decision") == "OPEN" and reg.get("manufacturing") == "BLOCKED",
        "Approval",
    )
    for layer, finger, screw in [("A", 46, 28), ("B", 56, 33)]:
        row = reg["stations_from_new_tip_mm"][layer]
        require(
            (row["finger"], row["socket"], row["screw"]) == (finger, finger, screw),
            "Station " + layer,
        )
    for key in [
        "current",
        "trial-web",
        "old-web",
        "shift",
        "minimum",
        "trial-socket-46",
        "trial-finger-46",
    ]:
        require(
            ET.tostring(get(doc, key)) == ET.tostring(get(old, key)), "Changed " + key
        )
    reference = get(old, "trial-former")
    for key in ["trial-finger-10", "trial-socket-10"]:
        reference.remove(get(reference, key))
    require(
        ET.tostring(get(doc, "trial-former")) == ET.tostring(reference),
        "Unexpected cut or moved fixing",
    )
    labels = set(get(doc, "trial").itertext())
    require(
        {"46 mm from tip", "28 mm from tip", "Retained finger"} <= labels
        and "First finger" not in labels,
        "Callouts",
    )


class SingleFinger(unittest.TestCase):
    def setUp(self):
        self.reg = json.loads(SVG.with_suffix(".json").read_bytes())

    def test_present(self):
        verify(ET.fromstring(SVG.read_bytes()), self.reg)
        self.assertEqual(
            self.reg["png_sha256"],
            "777a3a77afba82e62e722266cfcc1c6902d4a8898106862c7b147be870db1e84",
        )
        for ext in ("svg", "png"):
            self.assertEqual(
                sha256(SVG.with_suffix("." + ext).read_bytes()).hexdigest(),
                self.reg[ext + "_sha256"],
            )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "review"
            subprocess.run(
                [sys.executable, "-B", str(HERE / "draw.py"), str(folder)],
                check=True,
                timeout=15,
            )
            self.assertEqual((folder / SVG.name).read_bytes(), SVG.read_bytes())
            self.assertEqual(
                json.loads((folder / SVG.with_suffix(".json").name).read_bytes()),
                {
                    k: v
                    for k, v in self.reg.items()
                    if k not in ("svg_sha256", "png_sha256")
                },
            )

    def test_missing(self):
        for key in ("trial-finger-46", "trial-socket-46"):
            doc = ET.fromstring(SVG.read_bytes())
            get(doc, "trial-former").remove(get(doc, key))
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "Missing or duplicate " + key),
            ):
                verify(doc, self.reg)
        with self.assertRaisesRegex(ValueError, "Unexpected cut"):
            verify(ET.fromstring(BASE.read_bytes()), self.reg)

    def test_corrupt(self):
        old = ET.fromstring(BASE.read_bytes())
        doc = ET.fromstring(SVG.read_bytes())
        get(doc, "trial-former").append(get(old, "trial-socket-10"))
        with self.assertRaisesRegex(ValueError, "Unexpected cut"):
            verify(doc, self.reg)
        # Retain one finger but use the wrong station, including the matching socket.
        doc = ET.fromstring(SVG.read_bytes())
        for part in ["finger", "socket"]:
            get(doc, "trial-" + part + "-46").set(
                "d", get(old, "trial-" + part + "-10").get("d")
            )
        with self.assertRaisesRegex(ValueError, "Changed trial-socket-46"):
            verify(doc, self.reg)
        self.reg["stations_from_new_tip_mm"]["B"]["finger"] = 10
        with self.assertRaisesRegex(ValueError, "Station B"):
            verify(ET.fromstring(SVG.read_bytes()), self.reg)
