# C3B · Web 02 lateral move

[Compare the existing joint and a lateral trial](C3B-02-lateral.svg). The owner clarified that the whole web moves to the right in the joint viewer. This supersedes the [fixed-axis tip comparison](../c3b-options/README.md) as the active design question. The numerical offset remains open. The 35 mm illustration is a design trial. No distance was measured from the annotation.

## Plan and dimensions

Both panels use the same 10 mm grid, with X increasing rightwards and Y upwards. The dashed blue footprint shows the old web. The dashed brown line shows the previous inside edge. The blue cheek is context. The joint viewer shows the upper former, so both views show A at Z 1444 mm. The measurement also checks B at Z 1356 mm. The rear interfaces and hardware are outside this view.

| Datum in mm | Existing | Trial |
|---|---:|---:|
| Web centre X | 2250 | 2285 |
| Tip Y | 619.770852 | 684.960978 |
| Minimum setback at A and B | 2.000 | 2.000 |
| First finger, screw, second finger from tip on A | 12, single | 10, 28, 46 |
| First finger, screw, second finger from tip on B | 12, single | 10, 33, 56 |

The 12 mm web stays parallel to its original axis. With the rear datum held, the new front extends 65.190126 mm farther. The closest point on the native glue edge is at X 2277.161498, Y 685.748323, adjacent to the left tip corner at X 2279. Use the minimum distance to the full end segment. The centreline intercept gives a different measurement.

The proposed fresh upper former 02A-01 has a broad shoulder with R4 returns. It extends to X 2299 and ends 62 mm back from the new tip. The original upper socket moves with the joint. The existing lower outline 01A-01 already contains the two front sockets and seat in plan. In both layers these are new socket locations on replacement material. No existing component can be assumed reusable. The [Web 07 dimensions](../c1b-return/decision.json) determine the 12 mm square fingers and centred screw arrangement. The plan checks translated copies of the relieved native socket and the 6.2 mm seat envelope independently on both layers.

## Open interfaces

The lateral proposal requires a new 02A-02 web and matching sockets. It conflicts with the protected original end position in the [native check](../../scripts/curves/accept_native.py). The retained 1.95–2.05 mm setback check stays in force. No rule, approval or baseline has been replaced. The proposal is a local exception for review under MP-GEO-002.

- Move the rear mortise and its fixing on 08C-13 and the matching half-laps on Web 04 at Y 250 and Web 05 at Y 500. Retain the wiring routes and installed diamonds. Check the full assembly before accepting any change.
- Check the deep lower rebate and intermediate lower tab near Y 380.935 against the opening. The front socket check alone does not demonstrate fit along the web.
- The old and new web footprints do not overlap. Risers 09 and 11 lose their original direct bearing. Keep the risers in place and resolve their support separately. Collar design follows later as requested.

## Reproduce

Use the [verified drawing runtime](../web07/README.md#reproduction) and [input checks](../ENGINEERING_CHECKS.md) with the retained PR 13 assembly at `e25b1e6ced734951a0a252bf26ff586f3662d58d`, SHA-256 `a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287`. Set `u` to the verified FreeCAD 1.1.4 runtime's extracted usr directory and `wheel` to the verified Shapely wheel directory. Use the project browser environment.

```bash
out=$(mktemp -d)
d=docs/c3b-lateral
HOME="$out" LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib:$wheel" "$u/bin/python" -B "$d/measure.py" "$out/profiles.json"
cmp "$out/profiles.json" "$d/profiles.json"
node "$d/draw.cjs" "$out/drawing"
file=C3B-02-lateral
cmp "$d/$file.svg" "$out/drawing/$file.svg"
node docs/drawing-standard/render.cjs "$out/drawing/$file.svg"
cmp "$d/$file.png" "$out/drawing/$file.png"
python3 -B docs/drawing-standard/check.py "$d/$file.svg"
python3 -B -m unittest discover -s tests -p test_c3b_lateral.py -v
```

The measurement reopens and recomputes a temporary copy, then checks that the two local profiles and derived plan results are unchanged. The native curve supplies the gap. The proposed shoulder and endpoint are drawing geometry. Complete revised assembly fit, CAM and physical checks are NOT RUN. Manufacturing is BLOCKED.
