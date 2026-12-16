import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from carry import gate
from carry import register as c
from carry import wiring_native as wire

ROOT = c.HERE
DRAWING = c.ROOT / "docs/diamonds29/Diamonds.svg"


class Crossings(unittest.TestCase):
    def test_present(self):
        for f, kind in [("Frame", "assembly"), ("Panel", "panel")]:
            c.verify_sites(c.inspect_sites(ROOT / (f + ".FCStd"), kind), kind)
        self.assertNotIn(c.OMIT, c.sites())
        self.assertEqual(c.sites()[c.KEEP]["assembly"], [2500.0, 250.0, 1350])
        self.assertEqual(c.sites()[c.KEEP]["number"], 20)
        c.verify_svg(DRAWING)

    def test_missing(self):
        for f, kind in [("Frame", "assembly"), ("Panel", "panel")]:
            registry = c.inspect_sites(ROOT / (f + ".FCStd"), kind)
            self.assertEqual(len(registry), 29)
            del registry["01D-02/05D-10"]
            with self.assertRaisesRegex(ValueError, "1 missing"):
                c.verify_sites(registry, kind)
        with (
            tempfile.TemporaryDirectory() as folder,
            self.assertRaisesRegex(ValueError, "Found 0"),
        ):
            c.inspect_sites(Path(folder), "panel")

    def test_corrupt(self):
        for f, kind in [("Frame", "assembly"), ("Panel", "panel")]:
            registry = c.inspect_sites(ROOT / (f + ".FCStd"), kind)
            a, b = "02A-03/07A-03", "01D-02/05D-10"
            registry[a]["xyz"], registry[b]["xyz"] = (
                registry[b]["xyz"],
                registry[a]["xyz"],
            )
            with self.assertRaisesRegex(ValueError, "Wrong identity"):
                c.verify_sites(registry, kind)
            registry[a], registry[b] = registry[b], registry[a]
            with self.assertRaisesRegex(ValueError, "Wrong identity"):
                c.verify_sites(registry, kind)

    def test_relabelled_object(self):
        nodes = c.objects(ROOT / "Frame.FCStd")
        plate = next(n for n in nodes if c.prop(n, "Role") == "Internal gusset")
        plate.set("name", "NewPlate")
        c.verify_sites(c.registry(nodes, "assembly"), "assembly")
        plate.find("Properties/Property[@name='Role']")[0].set("value", "Other")
        with self.assertRaisesRegex(ValueError, "Unclassified"):
            c.registry(nodes, "assembly")

    def test_drawing_loses_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = ET.parse(DRAWING)
            a, b = tree.findall(".//*[@data-plate]")[:2]
            a.set("data-plate", b.get("data-plate"))
            p = Path(tmp) / "swap.svg"
            tree.write(p)
            with self.assertRaisesRegex(ValueError, "drawing"):
                c.verify_svg(p)

    def test_reference_poison(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "Sites.csv"
            p.write_bytes((c.HERE / p.name).read_bytes().replace(b"667.5", b"668.5"))
            with self.assertRaisesRegex(ValueError, "register changed"):
                c.rows("Sites.csv", p.parent)


class Panels(unittest.TestCase):
    def test_present(self):
        self.assertTrue(c.blank_ok(610, 1220))
        self.assertTrue(c.blank_ok(600, 240))
        c.check_ids([row["Reference ID"] for row in self.parts()])

    def parts(self):
        import csv

        with (c.ROOT / "sources/EightSheet/parts.csv").open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def test_missing(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            self.assertRaisesRegex(ValueError, "inventory"),
        ):
            c.inspect_jobs(Path(tmp))
        with self.assertRaisesRegex(ValueError, "inventory"):
            c.check_ids(c.expected() - {"03D-04"})

    def test_corrupt(self):
        for shape in [
            (610.01, 1220),
            (610, 1220.01),
            (1220, 2440),
            (541, 1410),
            (0, 610),
        ]:
            with self.subTest(shape=shape):
                self.assertFalse(c.blank_ok(*shape))
        with self.assertRaisesRegex(ValueError, "inventory"):
            c.check_ids((c.expected() - {"03D-04"}) | {"08D-04"})
        with self.assertRaisesRegex(ValueError, "inventory"):
            c.check_ids(list(c.expected()) + ["03D-04"])


class WireException(unittest.TestCase):
    def test_present(self):
        wire.check_pairs(c.sites())
        self.assertTrue(
            wire.check_clearance(
                "01D-02", c.KEEP, [2500, 170, 1400], 35, 31.490995586512803
            )
        )
        self.assertFalse(
            wire.check_clearance("03D-02", c.KEEP, [2500, 170, 1400], 35, 35)
        )

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "29 pairs"):
            wire.check_pairs(set(c.sites()) - {c.KEEP})

    def test_corrupt(self):
        with self.assertRaisesRegex(ValueError, "29 pairs"):
            wire.check_pairs((set(c.sites()) - {c.KEEP}) | {c.OMIT})
        for i, value in enumerate(
            ["03D-02", "01D-02/04D-06", [2500, 170.01, 1400], 34.99, 31.48]
        ):
            values = [
                "01D-02",
                "01D-02/05D-10",
                [2500, 170, 1400],
                35,
                31.490995586512803,
            ]
            values[i] = value
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "Unapproved"),
            ):
                wire.check_clearance(*values)


class FrameInventory(unittest.TestCase):
    def frame(self, path=ROOT / "Frame.FCStd"):
        with ZipFile(path) as f:
            objects = ET.fromstring(f.read("Document.xml")).findall("Objects/Object")
        return SimpleNamespace(
            Objects=[
                SimpleNamespace(Name=o.get("name"), TypeId=o.get("type"))
                for o in objects
            ]
        )

    def test_present(self):
        for path, expected in [
            (c.BASE, (647, 372)),
            (ROOT / "Frame.FCStd", (674, 398)),
        ]:
            doc = self.frame(path)
            self.assertEqual(c.frame_counts(doc), expected)
            self.assertEqual(len(doc.Objects), expected[0])
            self.assertEqual(
                sum(o.TypeId == "Part::Feature" for o in doc.Objects), expected[1]
            )

    def test_missing(self):
        doc = self.frame()
        doc.Objects.remove(next(o for o in doc.Objects if o.Name == "Trial29"))
        with self.assertRaisesRegex(ValueError, "Diamond additions"):
            c.frame_counts(doc)
        with self.assertRaisesRegex(ValueError, "missing"):
            c.verify_sites(c.inspect_sites(c.BASE, "assembly"), "assembly")

    def test_corrupt(self):
        doc = self.frame()
        next(
            o for o in doc.Objects if o.Name == c.sites()[c.KEEP]["name"]
        ).Name = "Substitute"
        with self.assertRaisesRegex(ValueError, "Diamond additions"):
            c.frame_counts(doc)


class VisibleReview(unittest.TestCase):
    def view(self):
        with ZipFile(ROOT / "Panel.FCStd") as z:
            providers = ET.fromstring(z.read("GuiDocument.xml")).findall(
                ".//ViewProvider"
            )
        return {
            "Stock": "Part::Feature",
            **{f"Diamond{i:02}": "Part::Feature" for i in range(1, 31) if i != 16},
        }, providers

    def test_present(self):
        c.verify_view(ROOT / "Frame.FCStd", "assembly")
        c.check_view(*self.view(), "panel")

    def test_missing(self):
        types, providers = self.view()
        with self.assertRaisesRegex(ValueError, "Missing"):
            c.check_view(types, providers[:-1], "panel")

    def test_corrupt(self):
        for name, field, value in [
            ("Diamond20", "Visibility", "false"),
            ("Stock", "DisplayMode", "0"),
        ]:
            types, providers = self.view()
            node = next(o for o in providers if o.get("name") == name)
            node.find(f"Properties/Property[@name='{field}']")[0].set("value", value)
            with self.assertRaisesRegex(ValueError, "Hidden|hides"):
                c.check_view(types, providers, "panel")


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.selected = gate.inputs(c.selection())
        for path in self.selected:
            shutil.copyfile(path, self.root / path.name)

    def test_present(self):
        c.review_only(c.active())
        self.assertEqual(len(gate.manifest(self.root, self.selected)), 7)
        c.accept_primary(
            {"jobs": 1, "primary_parts": 155, "oversize": {}, "status": "PASS"}
        )

    def test_missing(self):
        (self.root / "Panel.FCStd").unlink()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            gate.manifest(self.root, self.selected)

    def test_corrupt(self):
        for change in [
            {"active_12mm_jobs": ["01A"]},
            {"primary_stock_status": "PASS"},
            {"manufacturing": "PASS"},
        ]:
            with self.assertRaisesRegex(ValueError, "Unapproved"):
                c.review_only(c.selection() | change)
        with self.assertRaisesRegex(ValueError, "Stock exceeds"):
            c.accept_primary(
                {
                    "jobs": 28,
                    "primary_parts": 155,
                    "oversize": {"01A": [611, 1220]},
                    "status": "PASS",
                }
            )
        extra = self.root / "01A.FCStd"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "additional"):
            gate.manifest(self.root, self.selected)
        extra.unlink()
        (self.root / "manual.csv").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Changed delivery"):
            gate.manifest(self.root, self.selected)


class Access(unittest.TestCase):
    def test_present(self):
        rows = c.parent_seats()
        self.assertEqual(len(rows), 34)
        self.assertEqual(
            [round(v, 6) for v in rows["C1A06Lower"]], [486.323723, 2227.5, 1350]
        )

    def test_missing(self):
        with (
            tempfile.TemporaryDirectory() as root,
            self.assertRaisesRegex(ValueError, "Missing"),
        ):
            c.parent_seats(Path(root) / "ParentSeats.json")

    def test_corrupt(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "ParentSeats.json"
            path.write_bytes(c.SEATS.read_bytes().replace(b"486.3237", b"485.3237"))
            with self.assertRaisesRegex(ValueError, "altered"):
                c.parent_seats(path)


class RequiredCheck(unittest.TestCase):
    workflow = (c.ROOT / ".github/workflows/regression.yml").read_text()
    command = '        run: python3 -B scripts/carry/gate.py "$RUNNER_TEMP/runtime" "$RUNNER_TEMP/eight-sheet" "$RUNNER_TEMP/delivery"'

    def validate(self, workflow):
        inputs = workflow.split("\n  inputs:\n", 1)[1].split("\n  parents:", 1)[0]
        c.require(self.command in inputs.splitlines(), "Missing native check")
        step = next(s for s in inputs.split("      - name: ") if self.command in s)
        c.require(
            "if:" not in step and "continue-on-error" not in inputs,
            "Optional native check",
        )
        c.require(
            inputs.index("scripts/eight_sheet/gate.py") < inputs.index(self.command)
            and "path: ${{ runner.temp }}/delivery/" in inputs.split(self.command)[1]
            and "with: {stage: inputs}" in inputs,
            "Incomplete evidence",
        )
        c.require(
            "    name: maryport-regression\n    needs: [inputs, parents, parts, independent, formers, finishing]"
            in workflow
            and 'if results != ["success"] * 6:' in workflow,
            "Skipped dependency",
        )

    def test_present(self):
        self.validate(self.workflow)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "Missing native"):
            self.validate(self.workflow.replace(self.command, ""))

    def test_corrupt(self):
        with self.assertRaisesRegex(ValueError, "Optional"):
            self.validate(
                self.workflow.replace(
                    self.command, "        if: false\n" + self.command
                )
            )
        with self.assertRaisesRegex(ValueError, "Skipped"):
            self.validate(
                self.workflow.replace("needs: [inputs, parents", "needs: [parents")
            )


if __name__ == "__main__":
    unittest.main()
