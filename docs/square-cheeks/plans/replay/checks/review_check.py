"""Item 4 full-visibility review copy. Verify saved bytes, membership and visible objects."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ORIGINAL = "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
GROUPS = {"App::Part", "App::DocumentObjectGroup"}
PART = "Part::Feature"
GUIDES = {
    "DoorSweep",
    "FixedInner",
    "FixedOuter",
    "PlanStation",
    "PlanXo1",
    "PlanXo2",
    "PlanXo3",
    "PlanYard",
    "PlanHeadshunt",
    "UpOuterRail",
    "UpInnerRail",
    "DownOuterRail",
    "DownInnerRail",
    "WiringGuide",
    *(f"WiringGuide{i:03d}" for i in range(1, 23)),
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def load(path):
    with ZipFile(path) as z:
        need(len(z.namelist()) == len(set(z.namelist())), "Ambiguous archive")
        return {k: z.read(k) for k in z.namelist()}


def prop(obj, key):
    return obj.find(f"Properties/Property[@name='{key}']/*")


def members(root, query):
    nodes = root.findall(query)
    values = {p.attrib["name"]: p for p in nodes}
    need(len(nodes) == len(values), "Duplicate object")
    return values


def attrs(p):
    if p is None:
        return None
    return p.tag, tuple(sorted(p.attrib.items())), tuple(attrs(c) for c in p)


def check(base, review):
    need("GuiDocument.xml" in review, "Missing GUI archive")
    before = ET.fromstring(base["Document.xml"])
    now = ET.fromstring(review["Document.xml"])
    gui = ET.fromstring(review["GuiDocument.xml"])
    original = members(before, "ObjectData/Object")
    actual = members(now, "ObjectData/Object")
    views = members(gui, "ViewProviderData/ViewProvider")
    types = {k: o.get("type") for k, o in members(before, "Objects/Object").items()}
    need(
        types == {k: o.get("type") for k, o in members(now, "Objects/Object").items()}
        and set(original) == set(actual) == set(types)
        and len(types) == 647,
        "Object inventory",
    )
    shapes = {k for k, v in types.items() if v == PART}
    groups = {k for k, v in types.items() if v in GROUPS}
    need(len(groups) == 33 and len(shapes) == 372, "Assembly inventory")
    need(
        {k for k in shapes if prop(original[k], "Visibility").get("value") == "false"}
        == GUIDES,
        "Hidden reference set",
    )
    need(set(views) >= shapes | groups, "GUI providers")
    need(
        gui.find("Camera") is not None and gui.find("Camera").get("settings"),
        "No saved camera",
    )
    brps = {k for k in base if k.endswith(".brp")}
    need(
        len(brps) == 372 and brps == {k for k in review if k.endswith(".brp")},
        "BRep inventory",
    )
    for k in brps:
        need(base[k] == review[k], "Altered BRep " + k)
    parents = Counter()
    for k in sorted(types):
        a, b = original[k], actual[k]
        for field in ("Group", "Placement", "Label", "Origin", "Role"):
            need(
                attrs(prop(a, field)) == attrs(prop(b, field)), field + " changed " + k
            )
        if k in groups:
            parents.update(p.attrib["value"] for p in prop(b, "Group").findall("Link"))
        if k in shapes:
            name = prop(a, "Shape").get("file")
            need(
                name in brps and name == prop(b, "Shape").get("file"),
                "Shape assignment " + k,
            )
        if k in shapes | groups:
            for node in (b, views[k]):
                need(
                    prop(node, "Visibility") is not None
                    and prop(node, "Visibility").get("value") == "true",
                    "Hidden " + k,
                )
            opacity = prop(views[k], "Transparency")
            if opacity is not None:
                need(float(opacity.get("value")) < 100, "Transparent " + k)
        elif types[k] in {"App::Line", "App::Plane", "App::Point"}:
            need(prop(b, "Visibility").get("value") == "false", "Datum shown " + k)
    need(all(parents[k] == 1 for k in shapes), "Parent mismatch")
    return {
        "objects": len(types),
        "visible_shapes": len(shapes),
        "visible_containers": len(groups),
        "unchanged_breps": len(brps),
        "newly_enabled": sorted(GUIDES),
    }


def negative(base, review):
    for key, tag, name in [
        ("Document.xml", "ObjectData/Object", "WiringGuide022"),
        ("GuiDocument.xml", "ViewProviderData/ViewProvider", "DoorSweep"),
        ("GuiDocument.xml", "ViewProviderData/ViewProvider", "Corner_C1"),
    ]:
        doc = ET.fromstring(review[key])
        prop(members(doc, tag)[name], "Visibility").set("value", "false")
        try:
            check(base, {**review, key: ET.tostring(doc)})
        except ValueError as e:
            need(str(e) == "Hidden " + name, "Unexpected failure " + str(e))
        else:
            raise ValueError("Accepted hidden " + name)
    k = next(k for k in base if k.endswith(".brp"))
    try:
        check(base, {**review, k: review[k] + b" "})
    except ValueError as e:
        need(str(e) == "Altered BRep " + k, "Unexpected shape failure")
    else:
        raise ValueError("Accepted broken BRep")


def runtime(doc, gui):
    """Run immediately after opening a review copy in FreeCAD GUI, without unhiding anything."""
    counts = []
    for stage in ("open", "recomputed"):
        if stage == "recomputed":
            doc.recompute()
        gui.updateGui()
        visible = 0
        for obj in doc.Objects:
            if obj.TypeId not in GROUPS | {PART}:
                continue
            vo = obj.ViewObject
            need(
                obj.Visibility and vo.Visibility and vo.isVisible(),
                stage + " hidden " + obj.Name,
            )
            if obj.TypeId == PART:
                need(
                    vo.Transparency < 100 and not obj.Shape.isNull(),
                    stage + " invisible " + obj.Name,
                )
                visible += 1
        need(visible == 372 and len(doc.Objects) == 647, "Live inventory")
        counts.append(visible)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("review", type=Path)
    args = parser.parse_args()
    need(sha256(args.original.read_bytes()).hexdigest() == ORIGINAL, "Wrong baseline")
    base, review = load(args.original), load(args.review)
    result = check(base, review)
    negative(base, review)
    print(
        json.dumps(
            {
                "status": "PASS",
                "original_sha256": ORIGINAL,
                "review_sha256": sha256(args.review.read_bytes()).hexdigest(),
                "negative_controls": 4,
                **result,
            },
            indent=2,
        )
    )
