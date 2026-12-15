# C2A Web 08 · parallel clearance

[Matched plans](C2A-Web08-parallel.svg) · [PNG proof](C2A-Web08-parallel.png) · [Register](C2A-Web08-parallel.json)

The 40 mm minimum and 50 mm target apply only where a web runs parallel to a mating cheek. Measure between facing material edges. Positive Y is up. The hatched strip ends at the end of cheek 05D-05. The dashed footprint shows the original position of Web 08.

- **C2A Web 08 (01A-05)** moves up 35.123312 mm. Its centreline Y changes from 667.500000 to 702.623312 mm. The lower edge of the 12 mm web then lies 50.000000 mm above the cheek edge at Y 646.623312 mm. Current clearance is 14.876688 mm. With the opposite end plane fixed, the tip X changes from 622.500038 to 601.027027 mm. Shortening by 21.473011 mm keeps the full tip 2.00 mm inside both former curves.
- **C2B Web 03 (02A-03)** retains centreline X 667.500000 mm and tip Y 608.944398 mm on both layers. The nearest corners of the web and cheek 06D-01 remain 18.364326 mm apart. No change to the web or its sockets.

This position review supersedes the two-move proposal in [the earlier sheet](../c2-clearance/C2-web-clearance.svg). The historical survey retains both trials. Only the current C2B measurements enter this comparison. Both cheeks and the glue edge remain fixed.

## Integration pending review

At the existing finger pitches the proposed C2A rear sockets extend beyond the stock on both layers. The upper and lower C2A shoulders need widening. Check riser 21, rear connections, half-laps, bearing, fixings and wiring at integration. The CAD, viewer and CAM remain unchanged. Revised assembly fit, machining simulation and physical validation are NOT RUN. Manufacturing remains BLOCKED.

## Reproduction

The Web 07 source at `1d5e5c12efc9376e290dd06d07bfe1256a75db65` has SHA-256 `9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6`. The [native survey](../c2-clearance/positions.json) at `1ad8d1b4634718e2143b48d4c89b98f045186145` has SHA-256 `1678915a2206fe9ca587eb3a876f2c1856e5cdfea0d9fbbbb2dc16b8a43406d6`. Reopen and recompute a temporary copy with FreeCAD 1.1.4 and OCCT 7.8.1. Set `u` to the extracted usr directory. Use the [drawing standard](../drawing-standard/README.md) with Chromium 151.0.7922.34.

```bash
set -e
out=$(mktemp -d)
d=docs/c2-parallel
s=C2A-Web08-parallel
HOME="$out" LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib" "$u/bin/python" -B docs/c2-clearance/measure.py "$out/positions.json"
cmp docs/c2-clearance/positions.json "$out/positions.json"
node "$d/draw.cjs" "$out/proof"
node docs/drawing-standard/render.cjs "$out/proof/$s.svg"
python3 -B docs/drawing-standard/check.py "$out/proof/$s.svg"
for ext in svg png json; do cmp "$d/$s.$ext" "$out/proof/$s.$ext"; done
python3 -B -m unittest discover -s tests -p test_c2_parallel.py
```
