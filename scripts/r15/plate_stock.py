"""Replay actual archived cycles and mill movements against independent offcut sections."""
from functools import lru_cache
import math
import runpy
from types import SimpleNamespace

from .plate import ROOT, check, digest

CENTRES = (110, 300, 490)
PLANES = (-1.5, -3, -4.5, -6)
RADIUS = 1.5875
QUADRANTS = 128  # max chord deviation below 0.00006 mm at the largest seat radius


@lru_cache(maxsize=1)
def geometry():
    source = ROOT / "sources/R12/nine-sheet-holding-tabs/files/Regression/geometry.py"
    check(digest(source) == "bad6dfe52458e29e1cc007d6610afc9c8af7db1349aac423fa43f60e880e2743",
          "Untrusted GEOS adapter")
    return SimpleNamespace(**runpy.run_path(str(source)))


def cycles(paths):
    """The drill shoulder must clear the bottom. The conical cut overlaps the existing bore."""
    fixtures = {(x, y) for x in (12, 300, 588) for y in (12, 228)}
    bores = {(cx+dx, 120+dy) for cx in CENTRES for dx, dy in ((0, 44), (0, -44), (44, 0), (-44, 0))}
    measured = {}
    for stage in ("Fixture", "Through", "Seats"):
        rows = [a for cmd, a in paths[stage] if cmd == "G81"]
        expected = fixtures if stage == "Fixture" else bores
        check(len(rows) == len(expected) and {(a["X"], a["Y"]) for a in rows} == expected,
              stage + " cut inventory")
        for row in rows:
            point = row["X"], row["Y"]
            if stage == "Seats":
                radius = 1-row["Z"]*math.tan(math.pi/4)
                check(abs(radius-3.1) < 1e-8, "Incorrect seat diameter")
                depth = radius-1.75
                net = math.pi*depth*((radius**2+1.75*radius+1.75**2)/3-1.75**2)
                measured[point].update(seat_depth_mm=depth, mouth_mm=2*radius, extra_cut_mm3=net)
            else:
                penetration = -row["Z"]-1.75/math.tan(math.radians(59))-6
                check(0 <= penetration <= .01, "Drill shoulder failed to clear stock or excessive depth")
                measured[point] = dict(xy=list(point), breakthrough_mm=penetration)
    return {k: [measured[xy] for xy in sorted(points)] for k, points in
            (("fixture", fixtures), ("clearances", bores))}


def tracks(commands, profile):
    """Reconstruct contour chains from actual G1 cuts. Rapid traverses require Z10."""
    levels = {z: [] for z in PLANES}
    i = 0
    while i < len(commands):
        retract, approach, plunge = commands[i:i+3]
        check(retract == ("G0", {"Z": 10}) and approach[0] == "G0" and set(approach[1]) == {"X", "Y"}
              and plunge[0] == "G1" and set(plunge[1]) == {"Z"}, "Unsafe mill entry")
        start = plunge[1]["Z"]
        x, y, z = approach[1]["X"], approach[1]["Y"], start
        check(z in PLANES, "Wrong milling depth")
        chain = [(x, y)]
        i += 3
        while i < len(commands) and commands[i][0] == "G1":
            args = commands[i][1]
            check(set(args) == set("XYZ"), "Incomplete milling move")
            pt = args["X"], args["Y"]
            if args["Z"] != z:
                check(profile and start == -6 and chain[-1] == pt and {z, args["Z"]} == {-6, -4.5},
                      "Unexpected bridge transition")
                if z == -6:
                    levels[-6].append(chain)
                chain = [pt]
                z = args["Z"]
            else:
                chain.append(pt)
            i += 1
        check(z == start and len(chain) >= 2 and commands[i] == ("G0", {"Z": 10}), "Incomplete mill pass")
        levels[z].append(chain)
        i += 1
    return levels


def targets(g):
    """Full rectangular slots and the four lateral relief discs at each arm."""
    slots, outlines, bridges = [], [], []
    for x in CENTRES:
        tips = [(x+80, 120), (x, 200), (x-80, 120), (x, 40), (x+80, 120)]
        outlines.append(g.polygon(tips))
        slots.extend([g.polygon(g.rectangle(x-32.15, 113.85, 64.3, 12.3)),
                      g.polygon(g.rectangle(x-6.15, 87.85, 12.3, 64.3))])
        for u, v in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            def arm(r, s):
                return x+r*u-s*v, 120+r*v+s*u

            slots.append(g.polygon([arm(r, s) for r, s in g.rectangle(55.85, -6.15, 29.15, 12.3)]))
            # The rounded end of this cut lies entirely in the perimeter waste.
            cap = g.line([arm(85, -4.5625), arm(85, 4.5625)])
            slots.append(cap.buffer(RADIUS, QUADRANTS))
            for r in (30.5625, 57.4375):
                for s in (-6.15, 6.15):
                    slots.append(g.point(arm(r, s)).buffer(RADIUS, QUADRANTS))
        for i in (-1, 1):
            for j in (-1, 1):
                # A tab must connect retained material to waste across the entire kerf.
                bridges.append(g.polygon([
                    (x+i*(40+(s+t)/math.sqrt(2)), 120+j*(40+(s-t)/math.sqrt(2)))
                    for s, t in g.rectangle(-.1, -3, 3.375, 6)]))
    return g.Geometry.union(slots), g.Geometry.union(outlines), bridges


def replay(paths):
    g = geometry()
    union = g.Geometry.union
    result = cycles(paths)
    slot_paths, profile_paths = tracks(paths["Slots"], False), tracks(paths["Profiles"], True)
    slots, diamonds, tabs = targets(g)
    blank = g.polygon(g.rectangle(0, 0, 600, 240))
    fasteners = union([g.point(p["xy"]) for p in result["fixture"]])
    through = [g.point(p["xy"]) for p in result["clearances"]]
    # Assume a projected 8 mm fixture-head diameter, 3 mm proud of the top face.
    clearance = min(pt.distance(fasteners) for pt in through) - 4 - 4
    ring = diamonds.buffer(3.175, QUADRANTS).difference(diamonds)
    # Overlay the entire cutter at each compensated profile corner. The preceding
    # notch has to remove that envelope without crossing the stock boundary.
    tips = union([g.point((x+dx, 120+dy)).buffer(RADIUS, QUADRANTS) for x in CENTRES
                  for dx, dy in ((82.245065, 0), (0, 82.245065), (-82.245065, 0), (0, -82.245065))])
    drill = union([g.point(p["xy"]).buffer(1.75, QUADRANTS)
                   for p in result["fixture"]+result["clearances"]])
    levels = []
    for z in PLANES:
        check(len(slot_paths[z]) == 18 and len(profile_paths[z]) == (15 if z == -6 else 3),
              "Missing slot, profile or bridge")
        pockets = union([g.line(chain).buffer(RADIUS, QUADRANTS) for chain in slot_paths[z]])
        missing = slots.difference(pockets).area
        extra = pockets.difference(slots).area
        check(max(missing, extra) < .0001, "Slot sweep mismatch")
        kerf = union([g.line(chain).buffer(RADIUS, QUADRANTS) for chain in profile_paths[z]])
        margin = min(kerf.distance(fasteners), pockets.distance(fasteners))-4
        clearance = min(clearance, margin)
        check(kerf.intersection(diamonds).area < 1e-7 and blank.contains(kerf),
              "Profile enters a finished plate or leaves the blank")
        # The inner kerf must meet the original edge. The outside of a mitred
        # path is allowed to extend beyond a round offset at the four corners.
        retained = ring.difference(kerf)
        if z == -6:
            check(all(tab.intersection(kerf).area < .00001 for tab in tabs),
                  "Through cut damaged a bridge")
            # Exclude only the sub-micron rounding film for the component count.
            # Keep the full unmodified geometry for bridge widths and areas.
            check(len(list(retained.buffer(-.001).parts())) == 12 and all(
                abs(bridge.intersection(retained).area-6*3.175) < .00001 for bridge in tabs),
                "Insufficient tab material")
            # A 9.175 mm lift leaves 6 mm between cutter radii and rounded tab ends.
            expected = 12*(9.175*3.175-math.pi*RADIUS**2)
            check(abs(retained.area-expected) < .005, "Unintended profile retention")
        else:
            check(retained.area < .002, "Profile does not clear edge")
        check(pockets.contains(tips), "Notch stops short of profile")
        slotted = blank.difference(union([pockets, drill]))
        check(len(list(slotted.parts())) == 1 and blank.contains(pockets), "Loose tip scrap or edge exit")
        remaining = slotted.difference(kerf)
        count = len(list(remaining.parts()))
        check(remaining.valid and count == (1 if z == -6 else 4), "Lost attachment to stock")
        levels.append(dict(depth_mm=z, remaining_mm2=remaining.area, pieces=count,
                           slot_short_mm2=missing, slot_extra_mm2=extra,
                           retained_kerf_mm2=retained.area, kerf_mm2=kerf.area))
    check(clearance > 0, "Fixture interference")
    # A complete pocket can look correct even if the tool first detaches a slug.
    # Test connectivity after each through stroke against the actual remaining stock.
    strokes = 0
    for cx in CENTRES:
        stock = g.polygon(g.rectangle(cx-94, 0, 188, 240)).difference(drill)
        group = [chain for chain in slot_paths[-6] if abs(chain[0][0]-cx) < 94]
        check(len(group) == 6, "Incomplete cross or end passes")
        for chain in group:
            for start, end in zip(chain, chain[1:]):
                stock = stock.difference(g.line([start, end]).buffer(RADIUS, QUADRANTS))
                check(len(list(stock.parts())) == 1, "Detached scrap during slot clearing")
                strokes += 1
    result.update(through_strokes=strokes, layers=levels, crosses=3, open_notches=12, profiles=3, tabs=len(tabs),
                  min_projected_fixture_margin_mm=clearance, stock_mm=[600, 240, 6])
    return result
