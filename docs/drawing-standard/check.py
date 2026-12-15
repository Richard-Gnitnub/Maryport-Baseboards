"""Check the identity, structure and export of a technical review drawing."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from struct import unpack
from xml.etree import ElementTree

SVG = "{http://www.w3.org/2000/svg}"
SIZE = (2000, 1300)


def need(ok, problem):
    if not ok:
        raise ValueError(problem)


def unique(entries):
    record = dict(entries)
    need(len(record) == len(entries), "Duplicate register key")
    return record


def drawing(raw, register):
    need(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "External definitions")
    doc = ElementTree.fromstring(raw)
    need(
        doc.tag == SVG + "svg"
        and doc.get("viewBox") == "0 0 2000 1300"
        and (doc.get("width"), doc.get("height")) == ("2000", "1300"),
        "Drawing extent",
    )
    need(
        doc.findtext(SVG + "title") == register["title"] and doc.findtext(SVG + "desc"),
        "Missing or incorrect title or accessible description",
    )
    named = {}
    refs = set()
    labels = []
    for el in doc.iter():
        need(
            el.tag.startswith(SVG)
            and el.tag[len(SVG) :]
            in {
                "svg",
                "g",
                "title",
                "desc",
                "metadata",
                "defs",
                "linearGradient",
                "radialGradient",
                "pattern",
                "stop",
                "path",
                "rect",
                "circle",
                "ellipse",
                "line",
                "polyline",
                "polygon",
                "text",
                "tspan",
                "clipPath",
                "use",
                "marker",
            },
            "Only self-contained vectors and text are supported",
        )
        need(
            el.get("display") != "none"
            and el.get("visibility", "visible") == "visible"
            and float(el.get("opacity", 1)) > 0,
            "Hidden content",
        )
        if "id" in el.attrib:
            key = el.get("id")
            need(key and key not in named, "Duplicate SVG identifier")
            named[key] = el
        for name, value in el.attrib.items():
            need(
                not name.lower().startswith("on") and name != "style",
                "Active or inline style",
            )
            if name.endswith("href"):
                need(value.startswith("#"), "External asset")
                refs.add(value[1:])
            for url in re.findall(r"url\(([^)]+)\)", value, flags=re.IGNORECASE):
                need(url.startswith("#"), "External paint")
                refs.add(url[1:])
        if el.tag == SVG + "text":
            need(float(el.attrib["font-size"]) >= 18, "Undersized label")
            labels.append("".join(el.itertext()))
        if el.tag == SVG + "path":
            d = el.get("d", "")
            need(
                d.strip() and re.search(r"NaN|undefined|Infinity", d) is None,
                "Invalid path data",
            )
    need(refs <= named.keys(), "Unresolved internal reference")
    for identifier in doc.get("aria-labelledby", "").split():
        need(identifier in named, "Unresolved accessibility label")
    need(
        all(
            isinstance(register[field], str) and register[field].strip()
            for field in ("title", "source", "status")
        ),
        "Empty review record",
    )
    caption = " ".join(labels).lower()
    need(
        register["status"].lower() in caption
        and register["source"].lower() in caption
        and "not to scale" in caption,
        "Missing review status, source or scale",
    )
    need(
        register["parts"]
        and len(register["details"]) == len(set(register["details"])) == 2,
        "Require a parts register and two separate interface details",
    )
    for retired in register.get("excluded", []):
        need(
            retired not in named and "key-" + retired not in named,
            "Retired part present",
        )
    need(
        {k[4:] for k in named if k.startswith("key-")} == set(register["parts"]),
        "Part callouts disagree with register",
    )
    for key in [*register["parts"], "guides", "edge-key", *register["details"]]:
        item = named.get(key)
        need(
            item is not None
            and item.tag == SVG + "g"
            and item.findtext(SVG + "title")
            and item.find(".//" + SVG + "path") is not None,
            "Missing geometry group " + key,
        )
    for mark, part in register["parts"].items():
        key = named["key-" + mark]
        texts = ["".join(t.itertext()) for t in key.iter(SVG + "text")]
        need(
            part in named[mark].findtext(SVG + "title")
            and len(texts) >= 3
            and texts[0] == mark
            and part in texts[-1].split(" · ")
            and key.find(SVG + "path") is not None
            and len(list(key.iter(SVG + "circle"))) >= 2,
            "Leader or part identity " + mark,
        )
    return len(labels)


def verify(path):
    register = json.loads(
        path.with_suffix(".json").read_bytes(), object_pairs_hook=unique
    )
    vector = path.read_bytes()
    count = drawing(vector, register)
    image = path.with_suffix(".png").read_bytes()
    need(
        image.startswith(b"\x89PNG\r\n\x1a\n")
        and image[12:16] == b"IHDR"
        and unpack(">II", image[16:24]) == SIZE
        and image.endswith(b"IEND\xaeB\x60\x82"),
        "Incorrect PNG preview",
    )
    need(len(vector) <= len(image), "SVG larger than rendered preview")
    result = {
        "drawing": path.name,
        "labels": count,
        "parts": len(register["parts"]),
        "svg_bytes": len(vector),
        "png_bytes": len(image),
        "size": list(SIZE),
        "svg_sha256": hashlib.sha256(vector).hexdigest(),
        "png_sha256": hashlib.sha256(image).hexdigest(),
    }

    for name in ("svg_sha256", "png_sha256"):
        need(
            result[name] == register[name],
            "Drawing and approved proof differ for " + name,
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("svg", type=Path)
    print(json.dumps(verify(parser.parse_args().svg), indent=2))
