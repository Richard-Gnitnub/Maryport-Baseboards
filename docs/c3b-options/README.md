# C3B · Web 02 tip comparison

[Open both options](C3B-02-options.svg) alongside the [exploded joint](../web07/03-C3B-02-exploded.svg). Both use the proposed Web 07 joint. The owner has yet to choose the tip. The comparison has two aligned columns so that the original end line and the change in the shortest gap can be read directly.

| Dimension in mm | 01 · Keep | 02 · Trim |
|---|---:|---:|
| Tip Y | 619.770852 | 617.770852 |
| Wood beyond the first finger | 6 | 4 |
| Minimum distance to either curved glue edge | 2.000000 | 3.083717 |
| Upper first finger, fixing and second finger from tip | 12, 30, 48 | 10, 28, 46 |
| Lower first finger, fixing and second finger from tip | 12, 35, 58 | 10, 33, 56 |
| Fixed tip and 1.95–2.05 setback checks | PASS | FAIL |

The inboard direction is −Y. Web centre X stays at 2250 mm. Relative to the assembly the finger centres, both screws, both rear crossings and risers 09 and 11 stay put. The 2 mm difference in the table comes from measuring from a different end. The [native end check](../../scripts/curves/accept_native.py) holds the original end position. The [setback check](../../scripts/curves/accept.py) applies to the minimum gap. Both checks remain unchanged. Passing these two checks alone says nothing about the fit of a new assembly.

## Reading the views

Each cropped plan looks through upper former A at the end of W. The dashed sides show the web beneath A. Orange follows the glue edge. The short black line connects the corner at X 2244 mm to the nearest point on the curve. The [register](C3B-02-options.json) gives both witness coordinates. The native probes use the full 12 mm end segment on each layer. The minimum occurs away from the centreline. The section crosses the same rim at Y 633.006255 mm. Horizontal and vertical enlargement differ in section. The other framing, screw hardware and fascia are omitted.

Both proposals widen upper former 02A-01 and retain the broad lower former 01A-01. Retain the deep rebate behind the second lower finger and add its socket. The existing web 02A-02 contains 0 of 1,728 mm³ in that finger envelope. Both options require a new blank. The common fingers, R4 returns, relieved sockets and fixing profiles follow the [Web 07 proposal](../web07/README.md#dimensions-and-datums). No candidate body or toolpath was generated.

## Reproduction

Use the [original section replay](../web07/README.md#reproduction) with FreeCAD 1.1.4 on the unchanged assembly. Verify the returned sections byte for byte before running the drawing generator. From the repository root with Chromium and playwright-core configured, use a new directory for each run.

```bash
proof=$(mktemp -d)
node docs/c3b-options/draw.cjs "$proof/review"
s=docs/c3b-options/C3B-02-options
cmp "$s.svg" "$proof/review/C3B-02-options.svg"
node docs/drawing-standard/render.cjs "$s.svg" "$proof/proof.png"
cmp "$s.png" "$proof/proof.png"
python3 -B docs/drawing-standard/check.py "$s.svg"
python3 -B -m unittest discover -s tests -p test_c3b_options.py -v
```

The generator emits source data without proof hashes. Retain the reviewed hashes separately in the committed drawing register. Keep original drawing bytes and tolerances unchanged. Integration, full CAD and CAM replay for a revised design, and physical validation are NOT RUN. Manufacturing remains BLOCKED.
