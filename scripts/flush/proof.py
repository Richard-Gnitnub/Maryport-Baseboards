"""Structural checks and native projection replay for engineering review drawings."""

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

from flush.source import MODELS
from r14.plan import ROOT, digest, require

DOCS = ROOT / "docs"
STANDARD = DOCS / "drawing-standard"
TEMPLATE = STANDARD / "reference/approved-example.svg"
SHEET = DOCS / "s1/flush/S1-exploded.svg"
spec = importlib.util.spec_from_file_location("drawing_standard", STANDARD / "check.py")
standard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(standard)


def review():
    # Keep the visual example independent of any subsequent design register.
    require(
        digest(TEMPLATE)
        == "36c9fd2c5f6c216730ba854f28db3ee0c14aecfdf730d0605d493d37867e54cd"
        and digest(TEMPLATE.with_suffix(".png"))
        == "fe75afbb2fd4c0ba613e2b627b16c444a510001bb3811b5d4df888b28edc67fa",
        "Owner-selected drawing reference changed",
    )
    sheets = {f for f in DOCS.rglob("*.svg") if "exploded" in f.name.lower()} | {
        TEMPLATE
    }
    require(SHEET in sheets, "Missing S1 exploded drawing")
    info = json.loads(SHEET.with_suffix(".json").read_bytes())
    title = MODELS["S1_Perimeter.FCStd"]
    require(
        info["source"] == title[:8]
        and info["cad_sha256"] == title
        and info["status"] == "Design review"
        and info["details"] == ["flush", "inset"]
        and info["parts"]
        == {
            "A": "06B-02",
            "B": "06B-01",
            "C": "09B-03",
            "D": "01C-02",
            "J": "06D-11",
            "K": "07D-01",
        }
        and info["excluded"] == ["E"],
        "S1 drawing registration",
    )
    return {str(p.relative_to(ROOT)): standard.verify(p) for p in sorted(sheets)}


def reproject(contours):
    """Build a fresh SVG from the reopened CAD faces without writing to the checkout."""
    result = review()
    with tempfile.TemporaryDirectory(prefix="s1-svg-") as tmp:
        export = Path(tmp) / "S1-exploded.svg"
        subprocess.run(
            ["node", SHEET.with_name("draw.cjs"), contours, export],
            check=True,
            timeout=30,
        )
        require(
            export.read_bytes() == SHEET.read_bytes(),
            "S1 contours differ from the reviewed drawing",
        )
    return {
        "sheets": result,
        "contours_sha256": digest(contours),
        "cad_sha256": MODELS["S1_Perimeter.FCStd"],
    }
