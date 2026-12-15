"""Front wall allowances, cheek stock and the existing collar and bridge schedule."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from curves import wall_data, wall_mill, wall_tools
from verify_collar_cam import parse_commands

STOP = [("G0", {"Z": 18}), ("G0", {"X": 0, "Y": -25}), ("M5", {}), ("M0", {})]


def wing():
    moves = [("G0", {"Z": 12, "F": 0}), ("G90", {}), ("G98", {})]
    for y in (0, 18, 36):
        moves.extend(
            [
                ("G0", {"X": 0, "Y": y, "F": 0}),
                ("G81", {"X": 0, "Y": y, "Z": -12, "R": 12, "F": 0}),
            ]
        )
    return moves + [("G80", {}), ("G0", {"Z": 12, "F": 0}), ("G0", {"Z": 12})]


class WallShots(unittest.TestCase):
    def setUp(self):
        self.groups = wall_tools.schedule()
        self.c1 = wall_tools.frame("09D-02", "Wing", self.groups["09D-02", "Wing"])

    def test_present(self):
        wall_tools.check(self.c1, wing(), STOP)
        self.assertEqual(len(self.groups), 26)
        self.assertEqual(sum(map(len, self.groups.values())), 44)
        for part, centre in [("09D-02", 2078), ("02D-02", 1262)]:
            positions = [r["source_entry_xyz_mm"] for r in self.groups[part, "Wing"]]
            self.assertEqual(
                [(v[1], round(v[2])) for v in positions],
                [(centre, z) for z in (1376, 1394, 1412)],
            )
            for face in ("Upper", "Lower"):
                setup = wall_tools.frame(part, face, self.groups[part, face])
                self.assertEqual(setup["tip"], -15)
        self.assertEqual(self.c1["axes"][2], [-1, 0, 0])

    def test_missing(self):
        cycle = wing()
        del cycle[5:7]
        with self.assertRaisesRegex(ValueError, "Missing wall cycle"):
            wall_tools.check(self.c1, cycle, STOP)

    def test_corrupt(self):
        for field, value in (("Z", -9), ("Y", 0.25), ("R", 11), ("F", 25)):
            cycle = wing()
            cycle[4][1][field] = value
            with self.assertRaisesRegex(ValueError, "Wrong wall drilling"):
                wall_tools.check(self.c1, cycle, STOP)

    def test_park(self):
        for stop in [STOP[:-1], [*STOP[:1], ("G0", {"X": 0, "Y": -24}), *STOP[2:]]]:
            with self.assertRaisesRegex(ValueError, "Wall park"):
                wall_tools.check(self.c1, wing(), stop)


def contour(x, y):
    return [
        f"G0 X{x} Y{y} Z10\nG1 Z{-1.5 * i}\nG1 Y{y + 100}\nG0 Z10\n"
        for i in range(1, 9)
    ]


class WallProfiles(unittest.TestCase):
    def test_present(self):
        for part, x, y in [
            ("06D-09", 18.387463, 661.277),
            ("06D-10", 18.387478, 767.297),
        ]:
            wall_data.cheek(part, "".join(contour(x, y)))
        for key, n in [("01D-05", 6), ("09C-01", 6), ("06D-05", 4), ("07D-04", 4)]:
            self.assertEqual(len(set(wall_data.positions(key))), n)

    def test_missing(self):
        for idx in range(8):
            paths = contour(18.387463, 661.277)
            del paths[idx]
            with self.assertRaisesRegex(ValueError, "Missing cheek pass"):
                wall_data.cheek("06D-09", "".join(paths))

    def test_corrupt(self):
        paths = contour(18.387478, 767.297)
        paths[4] = paths[4].replace(
            "G1 Y", "G1 Y806.4195\nG1 X29.613346\nG1 X18.387478\nG1 Y"
        )
        with self.assertRaisesRegex(ValueError, "Notch still cut"):
            wall_data.cheek("06D-10", "".join(paths))

    def test_all_wall_spans_at_every_depth(self):
        corners = [
            (442.4925, 18.4125),
            (545.6675, 18.4125),
            (545.6675, 178.5875),
            (442.4925, 178.5875),
            (442.4925, 18.4125),
        ]
        layers = [
            "G0 Z10\nG0 X442.4925 Y18.4125\n"
            + "".join(f"G1 X{x} Y{y} Z{-i * 1.5}\n" for x, y in corners)
            + "G0 Z10\n"
            for i in range(1, 9)
        ]
        wall_data.straight("06D-05", "".join(layers))
        del layers[3]
        with self.assertRaisesRegex(ValueError, "Missing rough wall pass"):
            wall_data.straight("06D-05", "".join(layers))

    def test_only_replaced_allowance_disappears(self):
        for part in ("02D-02", "09D-02"):
            name = "Tabs" + part.replace("-", "_")
            before = {"FixturePark": "G0 X303.5 Y5 Z10\n", name: "G1 Z-12\n"}
            wall_data.retained(part, before, {"FixturePark": before["FixturePark"]})
            for after in ({}, before):
                with self.assertRaisesRegex(ValueError, "Wrong wall operation order"):
                    wall_data.retained(part, before, after)


class WallMilling(unittest.TestCase):
    @staticmethod
    def program(part="01D-05", stage="Profile"):
        return list(parse_commands(wall_mill.commands(part, stage)))

    def test_present(self):
        # C1B has through mortises for two straight web ends. Witness their
        # finished sizes and centres in the independent cheek registration.
        traces = wall_mill.traces("01D-05", "Profile", self.program(), STOP)
        for i in range(1, 9):
            level = [p for d, p in traces if d == 1.5 * i]
            through = [
                p for p in level if len(p) > 2 and all(0 < y < 100 for _, y in p)
            ]
            self.assertEqual(len(through), 2)
            for points, centre in zip(through, (222.5, 445), strict=True):
                x, y = zip(*points, strict=True)
                self.assertAlmostEqual((min(x) + max(x)) / 2, centre)
                self.assertAlmostEqual(max(x) - min(x) + 3.175, 12.2)
                self.assertAlmostEqual((min(y) + max(y)) / 2, 49.5)
                self.assertAlmostEqual(max(y) - min(y) + 3.175, 37.5)

    def test_missing(self):
        commands = self.program()
        idx = next(i for i, (_, p) in enumerate(commands) if 215 < p.get("X", 0) < 229)
        finish = commands.index(("G0", {"Z": 18}), idx)
        del commands[idx : finish + 1]
        with self.assertRaisesRegex(ValueError, "Missing wall profile pass"):
            wall_mill.traces("01D-05", "Profile", commands, STOP)

    def test_corrupt(self):
        for part in wall_data.WALLS:
            for stage in (
                ["Inner", "Outer"] if part in wall_data.SUPPORTS else ["Profile"]
            ):
                commands = self.program(part, stage)
                commands[2][1]["Z"] -= 0.03
                with self.assertRaisesRegex(ValueError, "Wall registration or depth"):
                    wall_mill.traces(part, stage, commands, STOP)

    def test_support_registration(self):
        # The top and bottom recesses have equal widths but opposite offsets.
        for part, station in (("09D-02", 2075), ("02D-02", 1265)):
            setup = wall_mill.frame(part, "Inner")
            cmds = self.program(part, "Inner")
            traces = wall_mill.traces(part, "Inner", cmds, STOP)
            lanes = [points for d, points in traces if d > 9]
            self.assertEqual(len(lanes), 2)
            for points in lanes:
                x = [p[0] for p in points]
                self.assertAlmostEqual(max(x) - min(x) + 3.175, 26)
                self.assertAlmostEqual(
                    setup["origin"][1] - (max(x) + min(x)) / 2, station
                )
            with self.assertRaisesRegex(ValueError, "Missing mill stop"):
                wall_mill.traces(part, "Inner", cmds, STOP[:-1])
