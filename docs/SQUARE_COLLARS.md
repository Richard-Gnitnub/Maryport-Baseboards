# Square leg collars · item 4 integrated

[FreeCAD assembly](../sources/SquareCollar/Curves_Assembly.FCStd) · [Offline viewer](../sources/SquareCollar/Curves.html) · [Approved comparison](square-collar/01-Collar-types.svg) · [Exploded design](square-collar/02-Square-collar-exploded.svg)

The owner approved the two square collars, leg moves and separate flange clearances shown at `3c43df95ec2b831f86136d3c2ee09985c6a005b4`. The item 3a source SHA-256 is `d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17`. Its assembly and all previous reviews stay available. The new assembly SHA-256 is `5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3`. Use the viewer and FCStd from the same directory.

## Changes to the baseboards

| Module | Collar and leg | Leg centre X, Y in mm | Upper / lower | Retained cheek | Removed with packing |
| --- | --- | --- | --- | --- | --- |
| C1A | C1-02 | 468.128073, 2052 | 04A-01 / 03A-01 | 06D-09 | 09D-02 |
| C2A | C2-04 | 468.128045, 1288 | 06A-01 / 05A-01 | 06D-10 | 02D-02 |

The square sleeve surrounds all four sides of the 40 mm leg. The 66 × 66 × 4 mm flange clears the mating cheek by 2 mm and Web 02 by 2.25 mm. These two nominal dimensions apply to both sites. The 40 mm minimum and 50 mm target apply only to parallel webs. Other legs and supported L collars retain their positions. No webs or mating panels move.

Each extrusion moves 2.9 mm inboard and 14.9 mm away from its cheek. The top still bears directly against A at Z 1438 mm. B now has a closed 41.2 mm square opening. Centred clearance is 0.6 mm per face in B and 0.2 mm in the 40.4 mm sleeve. The sleeve outside measures 48.4 mm square by 72 mm. A tangent cubic fills each 50 mm interruption left by a removed support, on both former layers. The western curve elsewhere is unchanged.

## Assembly and fixings

1. Fit each flange from below before B closes the access paths. Four Ø3.2 mm holes on a 56 mm square align with Ø2 × 9 mm blind pilots in the underside of A. The digital model uses flat pilot bottoms and leaves 3 mm of stock. The [review](square-collar/README.md) gives the local coordinates.
2. Close B against the bottom of the sleeve. Insert the leg from below until it bears on A. Use the two accessible faces at Z 1382 and 1412 mm for four Ø6.2 mm bolt paths per leg.
3. The old cheek wings and curved supports are gone. The model closes the three obsolete wing pilots in each cheek. The other six old pilot positions disappear with the two support blocks. Retire the top and bottom fixing at each removed support. The remaining 114 legacy collar pilots and 420 frame fixings stay in the checks.

The driver gauges model an Ø8 mm tool with 45 mm reach. The axial approach to each flange is checked through the full former depth. All eight flange axes are blocked once B is in place. Actual screw heads, bolt length, slot nut engagement, material, loading and service access require hardware trials. A tight leg can move 0.2 mm towards a bolted face, leaving a nominal 0.4 mm at B. Verify the full height stack and internal corner relief before machining.

## Regression and evidence

MP-GEO-003 covers the legs, collar holes, screw access and retained joint features. MP-GEO-002 covers both former interfaces. The builder starts with the unchanged parallel-web assembly. It holds the other 362 saved shape records byte for byte after a round-trip check. Reopen the saved model, recompute all 372 shapes and compare a separate rebuild. The 647 objects include 336 physical parts, one door sweep and 35 guide shapes. The viewer draws fresh native sections through the sleeve, bolts, flange and B opening.

The checks compare both hands against the approved dimensions and probe records. Temporary defects include an absent sleeve, reversed leg offset, old open notch, missing pilot, obstructed bolt path, retained cheek drilling and shifted flange. The test suite also rejects a damaged L collar, lost or repeated hole positions, substituted input bytes, missing results and stale identities. Local material differences are measured directly on the solids gained and lost. This avoids cancellation when subtracting two large whole-former volumes. The independently measured original notch widths and the reviewed cubic profiles set the expected differences.

The integrated checks include 3,315 affected solid pairs, the complete door sweep, riser and leg bearing, all 149 wiring openings and 23 R14 routes, 204 parallel gaps, all 89 former sockets, 58 end fingers, 30 web fixing axes and three diamond plates. Six minute existing contacts at cheek or web interfaces must match the approved parent without an increase beyond 0.00001 mm³. The full regression retains the earlier revision checks.

Run from a clean feature checkout using the [qualified assembly environment](ENGINEERING_CHECKS.md). The separate browser proof needs Node 22, playwright-core and Chromium. The verified runtime directory contains freecad.AppImage and shapely.whl.

```bash
set -e
out=$(mktemp -d)
python3 -B scripts/project_checks.py test --report "$out/unit.json"
python3 -B scripts/run_square_collar.py "$out/SquareCollar" --runtime "$runtime"
node scripts/square_collar/viewer/browser.cjs sources/SquareCollar "$out/SquareCollar/view.json" "$out/browser"
node scripts/web07/viewer/link.cjs sources/SquareCollar "$out/link.json"
```

**BLOCKED** for manufacturing. **NOT RUN** for revised CAM, toolpath simulation, hardware and physical validation. Previous toolpaths do not match these parts. Update both former pairs, the underside drilling setups, both cheek schedules, the two collar parts and the retired support operations before any future release. The legacy pilot checks still apply to their original job files only. No G-code is supplied.
