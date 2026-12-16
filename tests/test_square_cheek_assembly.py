"""Compare the item 5 archive to item 4 and the independently approved layer plans."""

import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
MODEL = ROOT / "sources/SquareCheeks/Curves_Assembly.FCStd"
PLANS = ROOT / "docs/square-cheeks/plans/FreeCAD"
APPROVED = {
    "C1-Lower": "b4bf9294f19fbbcac15860d9137da8919205df536e2a036aa4cb94193a70a344",
    "C1-Upper": "88e64296045e2bba57c443cb73fe77346ace5db3db44c96a525764aa43aba298",
    "C2-Lower": "c87d612d9b875a5f6038b8fcd97b0aa2401df2a625715a39bd79d71a889e06a2",
    "C2-Upper": "b27e909738a722e672257e34f5fda39a74077e3e0a06f46fad6b0ddf99b4f33c",
    "C3-Lower": "bdf41004873b2f47d34d2c51f7df7e1012b69622733dd2b5f300327dff101c96",
    "C3-Upper": "ece3f078809087001f96bd817d0884884a4b11f4678e6aaa257c4dc812f63fae",
}


def archive(path, expected=None):
    if expected and sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Changed reference " + path.name)
    with ZipFile(path) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate archive member")
        return {name: z.read(name) for name in z.namelist()}


def objects(data):
    root = ET.fromstring(data["Document.xml"])
    return [
        (
            node.get("name"),
            [
                (prop.get("name"), ET.tostring(prop[0]))
                for prop in node.findall("Properties/Property")
                if len(prop)
                and prop.get("name")
                in {
                    "Visibility",
                    "Placement",
                    "Role",
                    "Group",
                    "Origin",
                    "Label",
                    "Shape",
                }
            ],
        )
        for node in root.find("ObjectData")
    ]


def vertices(blob):
    # OCCT text format V1 stores one tolerance line then a coordinate row per Ve.
    if b"CASCADE Topology V1" not in blob:
        raise ValueError("Unknown BRep format")
    points = {
        tuple(round(float(v), 6) for v in node.splitlines()[1].split())
        for node in blob.split(b"\nVe\n")[1:]
    }
    if not points or any(len(p) != 3 for p in points):
        raise ValueError("Missing native vertices")
    return points


class SquareCheekAssembly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = archive(
            PARENT, "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
        )
        cls.view = archive(
            PLANS / "Maryport-All-visible.FCStd",
            "e1049e7ae408658f5fc3fcc04298526c53d6a11a7daba9f2b8e2b9a82c9518e6",
        )
        cls.current = archive(MODEL)
        cls.formers = {}
        cls.cheeks = {}
        for key, h in APPROVED.items():
            section = archive(PLANS / (key + ".FCStd"), h)
            pair, layer = key.split("-")
            for side in "AB":
                prefix = "Module_" + pair + side
                former = prefix + layer + "Former.Shape.brp"
                cheek = prefix + "MatingCheek.Shape.brp"
                cls.formers[former] = section[former]
                # Retain the centre and inner shoulder vertices. The reviewed
                # upper and lower sections supply the additional square stops.
                centre = {
                    p for p in vertices(cls.base[cheek]) if p[2] not in (1350, 1450)
                }
                cls.cheeks.setdefault(cheek, centre).update(vertices(section[cheek]))

    def verify(self, model):
        self.assertEqual(set(model), set(self.view), "Archive inventory")
        self.assertTrue(objects(model) == objects(self.view), "Objects or placement")
        for key in self.view.keys() - self.base.keys():
            self.assertTrue(model[key] == self.view[key], "Saved presentation " + key)
        files = {name for name in self.base if name.endswith(".brp")}
        self.assertEqual(len(files), 372)
        self.assertEqual((len(self.formers), len(self.cheeks)), (12, 6))
        for name in files:
            if name in self.cheeks:
                self.assertTrue(
                    vertices(model[name]) == self.cheeks[name], "Cheek vertices " + name
                )
            else:
                expected = self.formers.get(name, self.base[name])
                self.assertTrue(model[name] == expected, "Stock mismatch " + name)

    def test_present(self):
        self.verify(self.current)

    def test_missing(self):
        broken = self.current.copy()
        del broken["Module_C2BMatingCheek.Shape.brp"]
        with self.assertRaisesRegex(AssertionError, "Archive inventory"):
            self.verify(broken)

    def test_corrupt(self):
        for name, reason in [
            ("Module_C3AMatingCheek.Shape.brp", "Cheek vertices"),
            ("Module_C2BLowerFormer.Shape.brp", "Stock mismatch"),
        ]:
            with self.subTest(name=name):
                # Reintroduce the old slope on just one side of a mating pair.
                with self.assertRaisesRegex(AssertionError, reason):
                    self.verify({**self.current, name: self.base[name]})
