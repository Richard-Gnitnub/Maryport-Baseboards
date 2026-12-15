"""Independent dimensional and retention checks for drawing review 01–03.

Engineering expectations come from the retained joint schedule and original
socket centres. The two proposed adaptations are test cases, never approved
manufacturing geometry. Proof digests are separate from dimensional assertions.
"""

import json
import re
import subprocess
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs/web07"
CAD = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
BASE = "e25b1e6ced734951a0a252bf26ff586f3662d58d"
# Current first socket from source. Upper and lower pitches are explicit decisions.
PITCH = {
    "C1A07": (10, 36, 46),
    "C1B03": (29.5, 26, 46),
    "C1B09": (42, 36, 46),
    "C3B02": (12, 36, 46),
}
# Independently specified paper coordinates of the web-axis sections.
VIEWS = {
    "C1A07": (1617, 847, 3.68, 2.64),
    "C1B03": (1559, 878, 2.26, 1.47),
    "C1B09": (1895, 878, 2.26, 1.47),
    "C3B02": (1617, 847, 3.68, 2.64),
}
# Existing 15 end identities are independent of the proposed station register.
PARTS = [
    "C1A06",
    "04B-03",
    "C1A07",
    "05D-09",
    "C1A08",
    "03D-06",
    "C1B03",
    "01C-04",
    "C1B09",
    "03D-01",
    "C2A08",
    "01A-05",
    "C2A09",
    "03D-07",
    "C2A10",
    "04D-07",
    "C2B03",
    "02A-03",
    "C2B04",
    "01C-03",
    "C2B07",
    "08D-02",
    "C3A01",
    "02C-10",
    "C3A05",
    "05B-04",
    "C3B02",
    "02A-02",
    "C3B06",
    "02C-09",
]
PAIRS = {"C1A07", "C1A08", "C2A09", "C2B03", "C3A01", "C3B06"}
SHEETS = {
    "01-C1A-07-exploded": ("C1A07",),
    "02-C1B-03-09-exploded": ("C1B09", "C1B03"),
    "03-C3B-02-exploded": ("C3B02",),
}
# Frozen review record hashes bind the SVG and PNG together. Never regenerate
# them from another design. Any future revision needs its own reviewed set.
RECORDS = (
    "ff31c19a672d6471468c1b63581f93590f1ee3ed1d4d3dc8e993e78321590338",
    "5b1a23358323bb90ce5a64af03eac2901b959441373e3fb01b303706f8ceec02",
    "b00a3bd02452d73067209f2c634be21ff2c69e0cd8e1d5ebfa7c73763585a62d",
)
INPUTS = {
    "sections.json": "60b9453a47a17e6ce7192bdb7c6e728a3f2e2a1e61308775e24eff17848c0b9a",
    "scope.json": "b19d0a30920406dd3bbfca1cc3b2d4906787644d2a0a99402d5ef706a2471df6",
    "study.json": "a980cdc7cea2103c69ccf608e5d820187fb491e2456397a15c5493a7067f20eb",
    "extract.py": "f55edb206eaacddb94d64c10cc8025913734402c0ea1ba3bee4a002284a8857b",
    "draw.cjs": "c2d537871d77a9df3585bb5b60a6ace0ed16fc71adcb99140faa0a7ebdc6f81d",
    "geometry.cjs": "19ec0bea86c5017a4c791ace8b68723675c145c749662878c01050ef32ae9e20",
}
RETAINED = {
    "sources/Curves/Curves_Assembly.FCStd": CAD,
    "sources/S1/Flush/S1_Assembly.FCStd": "eda3fc539f17581a3952e511191bf2dad13312b604f988772c940b17a15f00e1",
    "docs/drawing-standard/reference/approved-example.json": "3bfff5f8f6b35633a2bbac185f6c04112591d5b693748bfd3c8cbe972fd629c5",
    "docs/drawing-standard/sheet.cjs": "50a240a7a582c5c429b9dbb39174138ee05c53ae06ffec2fdaf89ee971005f9f",
    "docs/drawing-standard/check.py": "91c172b7042d3bf96c8388de5b55aa95939a9d811526b09f24177e688bcef36d",
    "docs/drawing-standard/render.cjs": "56b13bf110595a5a095ba5b469da7ee1e735473cf639fa7e33b4c5d0e963bc6d",
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(kv):
    out = dict(kv)
    need(len(out) == len(kv), "Duplicate key")
    return out


def read(raw):
    return json.loads(raw, object_pairs_hook=unique)


def digest(data):
    return sha256(data).hexdigest()


def check_inventory(scope):
    need(
        scope["layers"] == ["A", "B"] and scope["state"] == "DRAWING REVIEW ONLY",
        "Layer scope",
    )
    actual = [
        (site, part, kind) for site, part, kind, note in scope["ends"] if note.strip()
    ]
    expected = [
        (k, v, "pair" if k in PAIRS else "single")
        for k, v in zip(PARTS[::2], PARTS[1::2], strict=True)
    ]
    need(actual == expected, "Curved web inventory")


def check_stations(stations):
    need(set(stations) == set(PITCH), "Station inventory")
    for key, (f, up, low) in PITCH.items():
        row = stations[key]
        for l, p in [("A", up), ("B", low)]:
            need(
                row.get(l) == [f, f + p / 2, f + p],
                "Finger or pilot station " + key + l,
            )
        need(row["tip"] == (2 if key == "C3B02" else 0), "Tip position")
        need(row["setback"] == (3.084 if key == "C3B02" else 2), "Actual setback")


def check_probes(data):
    need(
        data["native_sha256"] == CAD and set(data["profiles"]) == set(PITCH),
        "Native provenance",
    )
    probes = data["probes"]
    need(
        set(probes) == {k + l for k in PITCH for l in ("Upper", "Lower")},
        "Native measurements",
    )
    for k, (f, up, lo) in PITCH.items():
        for l, p in [("Upper", up), ("Lower", lo)]:
            row = probes[k + l]
            need(
                row["station_mm"] == f + p and row["setback_at_0"] == 2,
                "Retained datum",
            )
            missing = l == "Lower" and k in ("C1B09", "C3B02")
            need(
                row["stock_mm3"] == (0 if missing else 12**3), "Missing stock concealed"
            )
            if k == "C3B02":
                need(
                    row["setback_at_2"] == 3.083717 and row["setback_at_2"] > 2.05,
                    "Setback failure concealed",
                )
            if k == "C1A07":
                expected = [
                    [round(543.900054 - d, 4), 2450] for d in (f + p, f + p / 2, f)
                ]
                need(
                    row["retained_openings_xy_mm"] == expected, "Native centre mismatch"
                )


def geometry(xml, keys):
    doc = ET.fromstring(xml)
    byid = {el.get("id"): el for el in doc.iter() if el.get("id")}

    def coords(key):
        need(key in byid, "Missing path " + key)
        item = byid[key]
        need("transform" not in item.attrib, "Local transform")
        vals = re.findall(r"([0-9.]+),([0-9.]+)", item.get("d", ""))
        need(bool(vals), "Empty geometry")
        return [(float(x), float(y)) for x, y in vals]

    for key in keys:
        x, y, sx, sy = VIEWS[key]
        face = coords("section-" + key)
        f, a, b = PITCH[key]
        for layer, p, outer, sign in [("A", a, y, 1), ("B", b, y + 100 * sy, -1)]:
            for station in [f, f + p]:
                for side in [-6, 6]:
                    target = x - (station + side) * sx
                    need(
                        any(
                            abs(tx - target) < 0.055 and abs(ty - outer) < 0.055
                            for tx, ty in face
                        ),
                        "Finger width or position " + key + layer,
                    )
            pilot = coords("pilot-" + key + "-" + layer)
            need(len(pilot) == 11, "Pilot profile")
            centre = x - (f + p / 2) * sx
            # Outward countersink, through bore, web pilot, then its tip.
            for i, j, diam, depth in [
                (0, 10, 6.2, 0),
                (1, 9, 3.5, 1.35),
                (3, 7, 2, 12),
                (5, 5, 0, 26),
            ]:
                u, v = pilot[i]
                r, t = pilot[j]
                need(
                    abs((u + r) / 2 - centre) < 0.055
                    and abs(abs(u - r) - diam * sx) < 0.105
                    and max(abs(q - (outer + sign * sy * depth)) for q in (v, t))
                    < 0.055,
                    "Fixing path " + key + layer,
                )
        if key == "C3B02":
            need(abs(max(u for u, v in face) - (x - 2 * sx)) < 0.055, "C3B tip trim")
            need(
                "fails the current 1.95–2.05 mm digital check" in xml.decode(),
                "Missing setback warning",
            )
        if key.startswith("C1B"):
            lap, opposite = (
                (13.440344, y + 50 * sy) if key == "C1B03" else (24.565922, y + 50 * sy)
            )
            for offset in [-6, 6]:
                need(
                    any(
                        abs(u - (x - (lap + offset) * sx)) < 0.055
                        and abs(v - opposite) < 2.24 * sy + 0.055
                        for u, v in face
                    ),
                    "Missing half-lap",
                )
    for layer in ["A", "B"]:
        need(
            sum(k.startswith(layer + "-socket-") for k in byid) == 2 * len(keys),
            "Socket inventory",
        )
        for key in keys:
            coords("bore-" + key + "-" + layer)


def packet(folder=FOLDER):
    names = {s + e for s in SHEETS for e in [".svg", ".png", ".json"]} | set(INPUTS)
    need(
        not folder.is_symlink()
        and {
            p.name
            for p in folder.iterdir()
            if p.suffix in [".svg", ".png", ".json", ".cjs", ".py"]
        }
        == names,
        "Review file inventory",
    )
    return {
        n: (folder / n).read_bytes() for n in names if not (folder / n).is_symlink()
    }


def verify(files):
    names = {s + e for s in SHEETS for e in [".svg", ".png", ".json"]} | set(INPUTS)
    need(set(files) == names, "Review file inventory")
    for name, h in INPUTS.items():
        need(digest(files[name]) == h, "Input changed " + name)
    study = read(files["study.json"])
    check_inventory(read(files["scope.json"]))
    check_stations(study["stations"])
    check_probes(read(files["sections.json"]))
    for (name, keys), pin in zip(SHEETS.items(), RECORDS, strict=True):
        raw = files[name + ".json"]
        record = read(raw)
        need(
            record["cad_sha256"] == CAD and record["commit"] == BASE,
            "Unexpected source",
        )
        need(
            record["stations_mm"] == {k: study["stations"][k] for k in keys},
            "Study disagreement",
        )
        for ext in ["svg", "png"]:
            need(
                record[ext + "_sha256"] == digest(files[name + "." + ext]),
                "Changed " + ext,
            )
        geometry(files[name + ".svg"], keys)
        need(digest(raw) == pin, "Independent review record")


class DrawingRetention(unittest.TestCase):
    def test_present(self):
        for path, h in RETAINED.items():
            self.assertFalse((ROOT / path).is_symlink())
            self.assertEqual(digest((ROOT / path).read_bytes()), h)
        files = packet()
        verify(files)
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(
                ["node", str(FOLDER / "draw.cjs"), t], cwd=ROOT, check=True, timeout=30
            )
            for name in SHEETS:
                self.assertEqual(
                    (Path(t) / (name + ".svg")).read_bytes(), files[name + ".svg"]
                )
                record = read(files[name + ".json"])
                for key in ("png_sha256", "svg_sha256"):
                    record.pop(key)
                self.assertEqual(
                    read((Path(t) / (name + ".json")).read_bytes()), record
                )

    def test_missing(self):
        files = packet()
        for item in files:
            with (
                self.subTest(missing=item),
                self.assertRaisesRegex(ValueError, "file inventory"),
            ):
                verify({k: v for k, v in files.items() if k != item})
        for name in SHEETS:
            with self.assertRaisesRegex(ValueError, "file inventory"):
                verify({k: v for k, v in files.items() if not k.startswith(name)})

    def test_corrupt(self):
        for name in SHEETS:
            for ext in ["svg", "png"]:
                files = packet()
                # A replacement proof with its own matching digest must still fail.
                key = name + "." + ext
                files[key] = (
                    files[key].replace(b"Glue edge", b"Glue ends")
                    if ext == "svg"
                    else files[key][:-15] + b"X" + files[key][-14:]
                )
                reg = read(files[name + ".json"])
                self.assertNotEqual(reg[ext + "_sha256"], digest(files[key]))
                reg[ext + "_sha256"] = digest(files[key])
                files[name + ".json"] = json.dumps(reg).encode()
                with self.assertRaisesRegex(ValueError, "Independent review record"):
                    verify(files)
        files = packet()
        files["sections.json"] = files["sections.json"].replace(
            b"3.083717", b"2.000000"
        )
        with self.assertRaisesRegex(ValueError, "Input changed sections"):
            verify(files)
        with self.assertRaisesRegex(ValueError, "Duplicate key"):
            read('{"A":36,"A":46}')


class EndInventory(unittest.TestCase):
    def test_present(self):
        check_inventory(read((FOLDER / "scope.json").read_bytes()))

    def test_missing(self):
        for i in range(15):
            scope = read((FOLDER / "scope.json").read_bytes())
            del scope["ends"][i]
            with self.assertRaisesRegex(ValueError, "web inventory"):
                check_inventory(scope)

    def test_corrupt(self):
        scope = read((FOLDER / "scope.json").read_bytes())
        scope["ends"][0] = scope["ends"][1]
        with self.assertRaisesRegex(ValueError, "web inventory"):
            check_inventory(scope)
        scope["layers"] = ["A", "A"]
        with self.assertRaisesRegex(ValueError, "Layer scope"):
            check_inventory(scope)


class Dimensions(unittest.TestCase):
    def test_present(self):
        check_stations(read((FOLDER / "study.json").read_bytes())["stations"])
        check_probes(read((FOLDER / "sections.json").read_bytes()))
        for name, keys in SHEETS.items():
            geometry((FOLDER / (name + ".svg")).read_bytes(), keys)

    def test_missing(self):
        for name, keys in SHEETS.items():
            raw = (FOLDER / (name + ".svg")).read_bytes()
            for key in keys:
                for path in [
                    "section-" + key,
                    "pilot-" + key + "-A",
                    "pilot-" + key + "-B",
                    "bore-" + key + "-B",
                ]:
                    with (
                        self.subTest(path=path),
                        self.assertRaisesRegex(ValueError, "Missing path"),
                    ):
                        geometry(raw.replace(('id="' + path + '"').encode(), b""), keys)

    def test_corrupt(self):
        for name, keys in SHEETS.items():
            for key in keys:
                rows = read((FOLDER / "study.json").read_bytes())["stations"]
                rows[key]["A"], rows[key]["B"] = rows[key]["B"], rows[key]["A"]
                with self.assertRaisesRegex(ValueError, "Finger or pilot station"):
                    check_stations(rows)
                doc = ET.parse(FOLDER / (name + ".svg"))
                path = doc.find(".//*[@id='pilot-" + key + "-A']")
                path.set(
                    "d",
                    re.sub(
                        r"([0-9.]+),",
                        lambda m, delta=VIEWS[key][2]: (
                            str(float(m.group(1)) + delta) + ","
                        ),
                        path.get("d"),
                    ),
                )
                with self.assertRaisesRegex(ValueError, "Fixing path"):
                    geometry(ET.tostring(doc.getroot()), keys)
        for site, field, value in [
            ("C3B02Upper", "setback_at_2", 2),
            ("C1B09Lower", "stock_mm3", 1728),
            ("C3B02Lower", "stock_mm3", 1728),
        ]:
            data = read((FOLDER / "sections.json").read_bytes())
            data["probes"][site][field] = value
            with self.assertRaisesRegex(ValueError, "concealed"):
                check_probes(data)
