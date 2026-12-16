"""Independent SVG profile controls. Run on S1.svg C3.svg proposed.FCStd FRESH.json."""

import json
import math
import re
import sys
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

SOURCE = "30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575"


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def need(ok, label):
    if not ok:
        raise ValueError(label)


def points(element):
    need(element is not None, "Missing geometry")
    return [
        (float(x), float(y))
        for x, y in re.findall(r"[ML](-?[0-9.]+) (-?[0-9.]+)", element.get("d"))
    ]


def test(root, check, hashes):
    need(root.get("viewBox") == "0 0 2000 1480", "View box")
    desc = root.find("{*}desc").text
    need(all(h in desc for h in hashes), "Assembly identity")
    need(not root.findall(".//*[@transform]"), "Shifted detail")
    labels = [item.text for item in root.findall(".//{*}text")]
    need(len(labels) == (51 if check == "S1" else 50), "Incomplete labels")
    attr = "data-end" if check == "S1" else "data-profile"
    lines = root.findall(".//*[@" + attr + "]")
    need(len(lines) == 4, "Missing profile")
    errors = []
    for i, element in enumerate(lines):
        proposed = i >= 2
        north = i % 2 == 0
        left = 1028 if proposed else 56
        local = points(element)
        if check == "S1":
            tag = "06D-11" if north else "07D-01"
            need(element.get(attr) == tag, "S1 identity")
            y = 345 if north else 1141
            x = left + 494
            tip = (
                0 if proposed else (0.7147936907418853 if north else 0.7142303219488326)
            )
            expected = [(x, y), (x - tip * 26, y + (312 if north else -312))]
            panel = "Frame_S1JoinC1_S1" if north else "Frame_S1JoinS1_C2"
            panelshape = points(
                root.findall('.//*[@data-panel="' + panel + '"]')[int(proposed)]
            )
            for point in expected:
                need(
                    min(math.dist(point, p) for p in panelshape) < 0.001,
                    "Panel mismatch",
                )
        else:
            tag = ("proposed-" if proposed else "current-") + (
                "Upper" if north else "Lower"
            )
            need(element.get(attr) == tag, "C3 identity")
            x = left + 458
            y = 486 if north else 1002
            stop = 23 if north else 47
            world = 36 if north else 60

            def setback(u, stop=stop, world=world, proposed=proposed):
                return (
                    stop
                    if proposed
                    else (world - 13.999745040091938 + 0.01596695514965235 * u)
                    / 0.9998725200460552
                )

            expected = [
                (x + 33 * u, y + 33 * (stop - setback(u))) for u in (-12, 0, 12)
            ]
            g = root.find('.//*[@id="' + tag + '"]')
            for j, side in enumerate("AB"):
                shape = points(g.find('.//*[@data-section="C3' + side + '-cheek"]'))
                for point in expected[j : j + 2]:
                    need(
                        min(math.dist(point, p) for p in shape) < 0.001,
                        "Tongue mismatch",
                    )
                if proposed:
                    former = points(
                        g.find('.//*[@data-section="C3' + side + '-former"]')
                    )
                    for q, _ in expected[j : j + 2]:
                        target = (x + (q - x) * 1.001, y + 0.012 * 33)
                        need(
                            min(math.dist(target, p) for p in former) < 0.0011,
                            "Shoulder mismatch",
                        )
        need(len(local) == len(expected), "Profile size")
        errors.extend(
            math.dist(point, p) for point, p in zip(local, expected, strict=True)
        )
    need(max(errors) < 0.001, "End profile")
    return max(errors)


def run(s1, c3, candidate, out):
    h = digest(candidate)
    need(h != SOURCE, "Current assembly")
    report = {"assembly": h, "parent": SOURCE, "checker": digest(Path(__file__))}
    for name, path, key in [("S1", s1, "data-end"), ("C3", c3, "data-profile")]:

        def inspect_view(element, kind=name):
            return test(element, kind, (SOURCE, h))

        error = inspect_view(ET.parse(path).getroot())
        controls = []
        for defect, what in [("missing", "Missing profile"), ("sloped", "End profile")]:
            root = ET.parse(path).getroot()
            p = root.findall(".//*[@" + key + "]")[-1]
            if defect == "missing":
                del p.attrib[key]
            else:
                last = points(p)[-1]
                p.set(
                    "d",
                    p.get("d").rsplit("L", 1)[0]
                    + f"L{last[0] + (2 if name == 'S1' else 0)} {last[1] + (2 if name == 'C3' else 0)}",
                )
            try:
                inspect_view(root)
            except ValueError as e:
                if str(e) != what:
                    raise
                controls.append(defect)
            else:
                raise ValueError("Failed control")
        report[name] = {
            "sha256": digest(path),
            "max_profile_error_px": error,
            "controls_rejected": controls,
        }
    report["status"] = "PASS"
    with out.open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
