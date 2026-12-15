# R15 · Secondary machining of six webs

**Engineering preview. Manufacturing remains BLOCKED.** The blended gusset revision retains the whole central half-lap. Each web receives two separate seats and two pilots. The web jobs start from the complete, nominal R14 parts after the [sheet operations](R14_CAM.md), release, tab cleanup and inspection. They preserve the first-face wiring and existing profiles. They do not replace any sheet operation.

## Find a part

Open `R15/web/web.json` in the regression artifact. The files in `R15/web/` follow the handoffs recorded in `R15/sequence.json`. For each part inspect `<part>-Face.FCStd` followed by `<part>-Edge.FCStd` in FreeCAD 1.0.0. For example, `03D-04-Face.FCStd` contains the two S1 seats on the X grid web running along Y. Its matching edge job contains the south and north pilots. All dimensions are in mm.

| Joint | Intersection X, Y in assembly | Along Y, south then north | Along X, west then east |
| --- | --- | --- | --- |
| S1 | 251.564037, 1558.333333 | 03D-04 | 09B-03 |
| C2A | 222.5, 890 | 03D-02 | 03D-07 |
| C3B | 2500, 500 | 01D-02 | 04D-06 |

The report retains full-precision coordinates, part and tool IDs, input and job hashes, individual pilot positions, motion counts, stock comparisons and rejected defects. Each document contains the exact input solid as job stock, the target part, its linked CAM clone, one editable cutting operation and a manual stop.

## Datums and order

1. **Broad face up.** Fixture X follows the positive assembly axis of the web. X0 is the crossing of the two midplanes. Fixture Y is assembly Z minus 1350. Z0 is the broad surface on the positive assembly X side for a web running along Y and the negative assembly Y side for a web running along X. The opposite face is at Z−12. The virtual crossing can lie in an existing notch. The replay checks two untouched reference lands at absolute X from 60 to 72, extending 8 into the lower edge across the full 12 thickness.
2. **Seat operation.** T1 is a nominal Ø3.175 flat end mill. Eight passes of 1.5 mm each through the thickness form each 6 mm deep underside seat in X bands −56 to −32 and +32 to +56. Two overlapping lanes and the longer side strokes leave a full-width floor. Four R1.5875 T-bone reliefs have centres at absolute X 33.5875 and 54.4125 on Y6. The deepest point reaches Y7.5875. No seat crosses the middle 64.
3. **Manual change.** The face job retracts to Z18, parks at X0 Y−25, stops the spindle and pauses with M0. The edge job requires a separate operator start after reorientation, tool change to T2 and fresh XYZ registration. Both jobs use local G54. The physical origin changes.
4. **Lower edge up.** The new coordinates from the face fixture are (X, Z+6, −Y). The old lower edge is Z0. T2 is a Ø2 drill with a 118° point. Two cycles on Y0 at X−44 and X+44 start in the seats at Z−6. The tips finish at Z−20, giving 14 including the point. Assembly entry and tip elevations are 1356 and 1370. A second retract, park, spindle stop and M0 marks unloading and restoration of T1 before any next face job.

## Verification and limits

The [independent register](../scripts/r15/web.py) checks the saved archive, links, tools, active operation order and every command. The [native worker](../scripts/r15/web_native.py) reopens and recomputes every job in FreeCAD 1.0.0 with OCCT 7.7.2. The intermediate target comes from filling only the two known pilots in the finished CAD. The simulation instead starts from the R14 solid, extracts the full-depth strokes from the verified motions and subtracts their swept envelope. It rotates that result into the edge fixture and sweeps the drill cylinders and points. Each replay compares stock, model, clone and swept result by solid differences in both directions. The limit is 0.0001 mm³ per comparison. Expected removal per web is 3646.015305 mm³ for the seats and 85.447715 mm³ for both pilots.

Each job must reject an omitted cut, a 0.2 mm displaced cut, a missing manual pause, a 1 mm park error and a 0.2 mm displaced clone in disposable edits. [Unit tests](../tests/test_r15_web.py) also cover the superseded 33 mm pilot station, wrong depth, lost relief, stock volumes and registration. Use the [complete regression](ENGINEERING_CHECKS.md) for commit-specific evidence.

The seat paths reach exactly the nominal far face. The native engraving operation feeds down at the ends of the relief strokes. Confirm a centre-cutting tool, actual flute reach, breakthrough allowance, spoilboard, measured thickness, fixture repeatability, clamp and holder clearance, machine travel and park access before release. Prove the edge drilling, fit and fasteners on representative material. The geometric replay excludes these physical checks, controller behaviour and loads. Feeds and spindle values are zero, postprocessing is disabled and no controller file is produced.
