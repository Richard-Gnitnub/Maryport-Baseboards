# C2 web clearance · position review

[Compare both webs in the SVG](C2-web-clearance.svg) · [PNG proof](C2-web-clearance.png) · [Drawing register](C2-web-clearance.json)

The agreed minimum clearance to a mating cheek is **40 mm**, targeting **50 mm**. Measure the shortest distance between material edges. A web deliberately jointed into a cheek is a separate interface. This drawing proposes positions for two webs only. The integrated [Web 07 assembly](../../sources/Web07/Curves_Assembly.FCStd), its viewer and all acceptance limits for that assembly remain unchanged.

Both panels use the same XY coordinates, viewed from above. Positive X runs right and positive Y runs up. The blue shapes are the stock envelopes of cheeks 05D-05 and 06D-01. The orange line follows the upper and lower glue edges. The hatched region extends 40 mm from the cheeks, including the radius around the end. The right-hand plan retains the old footprints in dashed outline. Joint details, internal cut-outs, risers and rear connections are omitted to isolate the position decision.

| Part | Current tip XY, mm | Proposed tip XY, mm | Lateral shift, mm | Shortening, mm | Cheek gap, mm |
|---|---|---|---:|---:|---|
| C2A Web 08 · 01A-05 | 622.500038, 667.500000 | 601.027027, 702.623312 | +35.123312 Y | 21.473011 | 14.876688 to 50.000000 |
| C2B Web 03 · 02A-03 | 667.500000, 608.944398 | 689.698683, 586.386837 | +22.198683 X | 22.557561 | 18.364326 to 50.000000 |

**How the gaps are measured.** Web 08 lies parallel to the cheek. Its lower face in plan sits 50 mm above Y 646.623312. Web 03 passes the end of its cheek. Its nearest corner is at (683.698683, 586.386837), 50 mm diagonally from (649.247009, 622.623312). The two end segments are 12 mm wide. Solve against the native outer curve at both layers for a minimum 2.00 mm inset along each complete tip. Hold the opposite end planes fixed. The existing 1.95–2.05 mm digital setback check concerns the glue edge only. Coordinates above retain computational precision for replay.

**Open interfaces.** The two shifts take the existing rear sockets beyond the available stock on both layers at the current finger pitches. Both upper and lower shoulders need adaptation. Keep risers 21 and 17 supported in place. Recheck rear connections, slots, half-laps, fixings, wiring and bearing in a separate integration after review. These projections test position and inset only. Full revised fit, CAM and physical validation are NOT RUN. Manufacturing is BLOCKED.

## Reproduction

Source commit `1d5e5c12efc9376e290dd06d07bfe1256a75db65`, SHA-256 `9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6`. The native measurement reads a temporary copy with FreeCAD 1.1.4 and OCCT 7.8.1 and repeats the survey after recomputing. Use the [verified runtime](../ENGINEERING_CHECKS.md), with `u` set to the extracted usr directory and the same Playwright environment as the [sheet template](../drawing-standard/README.md). The generator checks the survey digest before drawing. The reviewed PNG corresponds to Chromium 151.0.7922.34.

```bash
out=$(mktemp -d)
d=docs/c2-clearance
HOME="$out" LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib" "$u/bin/python" -B "$d/measure.py" "$out/positions.json"
cmp "$out/positions.json" "$d/positions.json"
node "$d/draw.cjs" "$out/drawing"
s=C2-web-clearance
cmp "$d/$s.svg" "$out/drawing/$s.svg"
cmp "$d/$s.json" "$out/drawing/$s.json"
node docs/drawing-standard/render.cjs "$out/drawing/$s.svg"
cmp "$d/$s.png" "$out/drawing/$s.png"
python3 -B docs/drawing-standard/check.py "$out/drawing/$s.svg"
python3 -B -m unittest discover -s tests -p test_c2_cheek_clearance.py
```
