# Maryport · Western perimeter · Item 6

[Full assembly](../sources/Western/Curves_Assembly.FCStd) · [Reviewed curve](western/curve.json) · [Item 5](SQUARE_CHEEKS.md)

## Decision and design

The owner approved the continuous western sweep shown in the item 6 plan. This design implements MP-GEO-002 across C1B, C1A, S1, C2A and C2B, upper and lower. It preserves the track, original straight walls, mating cheeks, panel bevels, leg positions, collars and C3. The separate collar chamfer study is excluded.

The central arc shares the siding centre at X 5777.5, Y 1670 mm. Its 5,280 mm radius gives a 100 mm radial offset from the 5,380 mm siding arc between Y 900 and 2440 mm. The offset varies around the two fifth-degree Bézier returns. Each return is split at the existing cheek plane, with the arc split at the S1 boundaries. The resulting seven native edges per surface match in position, direction and curvature. The model uses the original control points. The sampled plan is an independent comparison.

| Joint | Y (mm) | Extra projection beyond panel at joint (mm) |
| --- | ---: | ---: |
| C1B / C1A | 2833.268523 | 45.96 |
| C1A / S1 | 2005 | 5.01 |
| S1 / C2A | 1335 | 5.01 |
| C2A / C2B | 634.623312 | 17.49 |

The former extends past the square cheek ends. At S1, a narrow strip runs beside each 12 mm panel end to the joint. Each strip belongs to its former. The old flush condition is superseded here. Check the fascia bearing, cutter access and handling strength at these returns before fabrication. The retained south straight runs 270 mm at a slightly different inclination from the 258 mm tangent in the review. The measured discrepancy is 0.0000622° and 0.000000128 mm at the endpoint. Both the approved curve and the physical wall remain as defined.

## Web ends

The engineering choice was to lengthen the plain 12 × 76 mm bodies. This keeps every finger, fixing, relieved socket, lap and opening at its item 5 coordinates. Each station measured inwards from a new end therefore increases by the extension shown below. The line at the former end of each web body is a face boundary on one solid. Nominal clearance is the shortest distance from the complete end to the rim on each layer. The required 1.95–2.05 mm limits still apply.

| Module | Web numbers | Added length in the same order (mm) | Direction |
| --- | --- | --- | --- |
| C1B | 03, 09 | 15.9454, 31.4005 | −Y, +X |
| C1A | 06, 07, 08 | 15.0466, 8.6169, 52.1992 | +X |
| S1 | 02, 03 | 16.9604, 16.9605 | +X |
| C2A | 08, 09, 10 | 11.4961, 15.2784, 15.0572 | +X |
| C2B | 03, 04, 07 | 14.6866, 11.0155, 59.6582 | +Y, +Y, +X |

C2B Web 03 retains its centre line. All 204 parallel clearances are unchanged. C2A Web 08 retains 50 mm. The only gap below the 50 mm target is C1B Web 09 at 43.731477 mm, above the 40 mm minimum.

## Traceability and digital checks

| Input or output | SHA-256 |
| --- | --- |
| Item 5 assembly at 5ba21f3c7e3a448ee62e871d54b8b771371966de | `5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d` |
| Reviewed item 6 curve definition | `08dc8c6be39cebf55c7eb03144ff43896795ea1e050f91ef3132aa45799d2071` |
| Item 6 assembly | `30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575` |

- The native inspection measured all four edges at Z 1350, 1362, 1438 and 1450 mm. The maximum distance between the sampled outlines was 0.000523 mm against the 0.005 mm comparison limit. All 26 tip gaps measured 2.000 mm.
- All 372 shapes remain visible at open and after recomputation. Of these, 349 BRep files match the parent byte for byte. The 23 changed solids only gain stock. All 571 planar inner boundaries on those parts remain intact. The independent rebuild reproduced every shape and all view data. Only the save time differed in the document contents.
- The check covered 7,475 affected pairs and the door sweep against 336 physical shapes. No new or increased interference exceeded the 0.00001 mm³ threshold. The inherited door lip contacts and the two very small C1A Web 02 contacts remain.
- Independently integrating the ten former perimeters and comparing them to the solid additions gives a maximum residual below 0.00000016 mm³. Subtracting whole-part OCCT volumes can give a numerical difference of 0.00652 mm³. Solid differences, preserved openings and the perimeter integral check the actual added stock.
- WESTERN-PERIMETER and WESTERN-WEB-ENDS add six permanent cases. Negative controls include missing stock, a shifted end, altered curvature, a filled socket, a resized bore and a reverted lower former. Existing checks stay bound to their original revisions.

## Replay

Use the verified project environment from [Engineering checks](ENGINEERING_CHECKS.md). Set PY to the FreeCAD 1.1.4 Python executable with OCCT 7.8.1 and Shapely 2.1.2. Set APP to its verified AppRun executable. Use Xvfb for the GUI check. Start at the clean repository root after checking the event base and retained inputs. The generated files go to a fresh directory.

```bash
set -euo pipefail
work=$(mktemp -d)
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"
src=scripts/western
model=sources/Western/Curves_Assembly.FCStd
python3 -B scripts/project_checks.py test --report "$work/tests.json"
"$PY" -B "$src/integrate.py" "$work/build"
python3 -B scripts/square_cheeks/rebuild_check.py "$model" "$work/build/Curves_Assembly.FCStd" > "$work/rebuild.json"
"$PY" -B "$src/check_edges.py" "$model" docs/western/curve.json "$work/edges.json"
"$PY" -B "$src/check_retained.py" "$model" "$work/retained.json" 4
"$PY" -B "$src/check_integrals.py" "$model" "$work/retained.json" "$work/volumes.json"
"$PY" -B "$src/clearance.py" "$model" "$work/assembly.json" 6
python3 -B "$src/reopen.py" "$model" "$APP" "$work/saved"
```

The project tests include the two new archive checks. Run the native inspections separately. Earlier offline viewers, CAM jobs, stock layouts and cutting files describe earlier revisions. No revised CAM or physical validation is included. Manufacturing remains blocked.
