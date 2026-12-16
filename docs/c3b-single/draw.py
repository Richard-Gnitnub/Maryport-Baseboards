"""Derive a single-finger review from the retained lateral sheet. No CAD writes."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parents[1] / "c3b-lateral/C3B-02-lateral.svg"
DIGEST = "70de014b5d234e675e08e1cfbbbbee82167981ddbebe56bfc212386117d42b84"
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)


def generate(out):
    raw = BASE.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected lateral drawing")
    doc = ET.fromstring(raw)
    trial = doc.find(".//*[@id='trial']")
    former = trial.find(".//*[@id='trial-former']")
    for key in ("trial-finger-10", "trial-socket-10"):
        former.remove(former.find(f"./*[@id='{key}']"))
    (first,) = [i for i, e in enumerate(trial) if e.text == "First finger"]
    for mark in list(trial)[first - 3 : first + 1]:
        trial.remove(mark)

    def label(old):
        (node,) = [e for e in doc.iter(f"{{{NS}}}text") if e.text == old]
        return node

    label("Lateral move").text = "Single finger"
    label("Move the whole web right").text = "One finger on the wider shoulder"
    label("02    /    TRIAL POSITION").text = "02    /    REVISED TRIAL"
    for old, title, d in [
        ("Centred screw", "Screw", 28),
        ("Second finger", "Retained finger", 46),
    ]:
        node = label(old)
        node.text = title
        extra = ET.Element(
            node.tag,
            {
                **node.attrib,
                "y": str(int(node.get("y")) + 28),
                "font-size": "21",
                "font-weight": "400",
                "fill": "#455f6a",
            },
        )
        extra.text = f"{d} mm from tip"
        trial.insert(list(trial).index(node) + 1, extra)
    label(
        "Web 07 pattern on both faces. The rear joint and both crossing slots move with the web."
    ).text = "Keep the rear finger and its socket. Leave the former solid at the tip. Both screw positions stay fixed."
    title = "Maryport · C3B Web 02 · Single rear finger"
    doc.find("./*[@id='name']").text = title
    doc.find(
        "./*[@id='desc']"
    ).text = "Existing upper joint at left. The trial on the right keeps the 35 mm shift, the widened shoulder and the finger 46 mm from the tip. The front finger and socket are removed."
    reg = json.loads(BASE.with_suffix(".json").read_bytes())
    for k in ("svg_sha256", "png_sha256", "stations_from_new_tip_mm"):
        del reg[k]
    reg.update(
        title=title,
        parent_sha256=DIGEST,
        previous_review="94b6495cdf8e8c55236472fc2aef7b135bae58f1",
        stations_from_new_tip_mm={
            "A": {
                "finger": 46,
                "socket": 46,
                "screw": 28,
                "scope": "Owner selection on upper plan",
            },
            "B": {
                "finger": 56,
                "socket": 56,
                "screw": 33,
                "scope": "Assumed matching lower arrangement for review",
            },
        },
    )
    out.mkdir()
    (out / "C3B-02-single.svg").write_bytes(ET.tostring(doc, encoding="utf-8"))
    (out / "C3B-02-single.json").write_text(
        json.dumps(reg, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
