# Square cheek ends · item 5

[Compare the C2 pair](C2A-square-cheeks.svg) · [Rendered proof](C2A-square-cheeks.png) · [Drawing register](C2A-square-cheeks.json) · [Native survey](sections.json)

This drawing uses the [item 4 assembly](../../sources/SquareCollar/Curves_Assembly.FCStd) at `d74fcbd5d0f992c4bd0bf9e74d8423a0de44bc9b`, SHA-256 `5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3`. The survey gives the same local measurements on the previous item 3a assembly. All changes shown on the right are proposals. The item 4 model retains its angled tongue ends.

The 76 mm centre of 05D-05 already ends square. Its upper and lower tongues taper by 8.82 and 8.28 mm across the 12 mm thickness. The former shoulders match those slopes. Changing the cheek alone would leave a wedge-shaped gap.

## Trial geometry

Keep the centre ends and exterior curves fixed. On each layer, trim both tongues perpendicular to the cheeks and extend the matching former shoulders. The proposed stop rounds the greatest existing setback in the pair up to the next whole millimetre. This gives both halves a common datum without adding cheek stock. Measure inwards from the exposed centre end along each cheek, including on the rotated C3 pair.

| Pair | Cheek A | Cheek B | Upper stop | Lower stop |
| --- | --- | --- | ---: | ---: |
| C1 | 06D-03 | 06D-04 | 40 mm | 69 mm |
| C2 | 05D-05 | 06D-01 | 38 mm | 67 mm |
| C3 | 02D-10 | 02D-11 | 45 mm | 77 mm |

The C2 datum is X 649.247009 mm. Its new tongue ends fall at X 611.247009 and X 582.247009 mm. Former shoulders stop 0.012 mm short of the tongues. This nominal model gap falls below the drawing line weight. Machining allowance remains open.

## Limits of the trial

Treat each mating pair together. Screening the C1B addition against its untrimmed neighbour during development exposed a small overlap at the shared seam. The paired trial checks both new additions against the shortened opposite cheeks.

The native survey checks twelve ends on a temporary copy. It checks the existing former extent in the drawing crop, removal within the original tongue, a valid single solid after each local trim, a 1 mm full-width land, end clearance and interference of added material with nearby parts. It checks both sides together, including the opposite trimmed cheek and both additions. The intersection volume threshold is 0.00001 mm³. No CAD is saved.

The C3 rear tabs sit 0.915° off square to their skew cheeks. Of 16 other seam panels, S1 parts 06D-11 and 07D-01 carry bevels of about 3.41° at the outside ends and matching notches. Those ends need separate review against the S1 flush requirement. Two other seat deviations, C2B to S3 and C3B to S4, amount to less than 0.0003 mm across 12 mm. The trial leaves these details unchanged.

The study does not establish remaining bearing, complete assembly fit, cutter clearance at internal corners, stock or nesting suitability, or chipping performance. Check these before release. Manufacturing remains blocked.

## Replay

Use FreeCAD 1.1.4 with OCCT 7.8.1 and the drawing standard's Chromium environment. From the project root, set FREECAD_PYTHON to the runtime's Python executable and use a fresh directory.

```sh
out=$(mktemp -d)
d=docs/square-cheeks
sheet=C2A-square-cheeks
"$FREECAD_PYTHON" -B "$d/measure.py" "$out/sections.json"
cmp "$out/sections.json" "$d/sections.json"
node "$d/draw.cjs" "$out/sheet"
node docs/drawing-standard/render.cjs "$out/sheet/$sheet.svg"
python3 -B docs/drawing-standard/check.py "$out/sheet/$sheet.svg"
for ext in svg json png
do
    cmp "$out/sheet/$sheet.$ext" "$d/$sheet.$ext"
done
python3 -B -m unittest discover -s tests -p test_square_cheeks.py -v
```
