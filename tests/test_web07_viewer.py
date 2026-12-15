"""MP-GEO-002 / MP-REL-001. Keep native and rendered review records separate."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from web07.viewer.build import (
    CANDIDATE as DIGEST,
)
from web07.viewer.build import (
    LAYERS,
    ORIGINAL,
    REGISTER,
    RETAINED,
    sha,
    validate,
)

MODEL = ROOT / "sources/Web07/Curves_Assembly.FCStd"
PAGE = MODEL.with_name("Curves.html")
TEMPLATE = REGISTER.with_name("review.html")


class ViewerTests(unittest.TestCase):
    def setUp(self):
        prefix, suffix = TEMPLATE.read_text().split("__DATA__")
        page = PAGE.read_text()
        self.assertTrue(page.startswith(prefix) and page.endswith(suffix))
        self.raw = json.loads(page[len(prefix) : -len(suffix)])
        self.ref = json.loads(REGISTER.read_bytes())

    def test_present(self):
        self.assertEqual(sha(MODEL), DIGEST)
        self.assertEqual(
            sha(PAGE),
            "e2f0f2979c30fb2b4be3ee0f009c3b99d8559c1b9d63f55f8d418d770a70b953",
        )
        checked = validate(self.raw, self.ref, DIGEST)
        ends = [e for r in checked["runs"].values() for e in r["ends"].values()]
        self.assertEqual(len(ends), 15)
        self.assertEqual(
            sum(len(e[s]["pilots"]) for s in LAYERS for e in ends),
            12 if DIGEST == ORIGINAL else 30,
        )

    def test_missing(self):
        for k in RETAINED:
            with self.subTest(end=k), self.assertRaises(ValueError):
                bad = deepcopy(self.raw)
                del bad["runs"][k[:3]]["ends"][k[3:]]
                validate(bad, self.ref, DIGEST)
        for layer in LAYERS:
            for key in ("pilots", "fingers"):
                with self.subTest(layer=layer, item=key), self.assertRaises(ValueError):
                    bad = deepcopy(self.raw)
                    bad["runs"]["C1A"]["ends"]["07"][layer][key] = []
                    validate(bad, self.ref, DIGEST)
        for field in ("Upper", "Lower"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = deepcopy(self.raw)
                next(
                    p
                    for p in bad["runs"]["C1B"]["parts"]
                    if p["name"] == field + "Former"
                )[field] = ""
                validate(bad, self.ref, DIGEST)

    def test_corrupt(self):
        for k in RETAINED:
            for layer in LAYERS:
                with self.subTest(site=k, layer=layer), self.assertRaises(ValueError):
                    bad = deepcopy(self.raw)
                    bad["runs"][k[:3]]["ends"][k[3:]][layer]["fingers"][-1][0] += 1
                    validate(bad, self.ref, DIGEST)
        with self.assertRaises(ValueError):
            bad = deepcopy(self.raw)
            bad["runs"]["C2A"]["ends"]["10"]["id"] = "05D-09"
            validate(bad, self.ref, DIGEST)
        with self.assertRaises(ValueError):
            bad = deepcopy(self.raw)
            bad["sha"] = "0" * 64
            validate(bad, self.ref, DIGEST)
        with self.assertRaises(ValueError):
            bad = deepcopy(self.raw)
            bad["runs"]["C1A"]["ends"]["07"]["Upper"]["pilots"][0] += 5
            validate(bad, self.ref, DIGEST)
        if DIGEST != ORIGINAL:
            for layer in LAYERS:
                with (
                    self.subTest(site="C3B02", layer=layer),
                    self.assertRaises(ValueError),
                ):
                    bad = deepcopy(self.raw)
                    bad["runs"]["C3B"]["ends"]["02"][layer]["fingers"].insert(
                        0, [10, 12]
                    )
                    validate(bad, self.ref, DIGEST)
            with self.assertRaises(ValueError):
                bad = deepcopy(self.raw)
                bad["runs"]["C3B"]["ends"]["02"]["tip"] = [2250, 619.770852]
                validate(bad, self.ref, DIGEST)


if __name__ == "__main__":
    unittest.main(verbosity=2)
