# Maryport · Item 5 · Square cheek ends

The six approved layer sections in `docs/square-cheeks/plans/FreeCAD` at `799a138428b9e21d4a640f8f593f4f1275690e57` define the twelve new end seats. The item 4 geometry is retained outside those seats. This is a separate full-assembly candidate under MP-GEO-002. It excludes item 6 and the new collar chamfer study.

| Pair | Cheek A | Cheek B | Upper setback | Lower setback |
| --- | --- | --- | ---: | ---: |
| C1 | 06D-03 | 06D-04 | 40 mm | 69 mm |
| C2 | 05D-05 | 06D-01 | 38 mm | 67 mm |
| C3 | 02D-10 | 02D-11 | 45 mm | 77 mm |

Both setbacks are measured inwards from the exposed end of the 76 mm centre face along the cheek, including on the skew C3 pair. The new end seats have a nominal gap of 0.012 mm. The visible line within a former shoulder marks the joint of the Boolean addition to the old solid. It has no thickness and does not indicate an extra part.

## Verification

The item 4 source SHA-256 is `5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3`. The all-visible item 5 assembly SHA-256 is `5fd59039647bd435d3f07a5d34e55961eabe568fdfb7046be385094a5f4c793d`. All 372 shapes remain visible after reopening and recomputation. The model contains 336 physical shapes and 36 reference shapes. Construction axes stay hidden.

The 24 approved outlines and the centres of all six cheeks match. The 12 former BReps match the approved plans byte for byte. The other 354 shape records match item 4. A second build reproduces all 372 BReps. The screen covered 5,895 affected pairs and the door sweep against all 336 physical shapes. No new interference was detected. The existing small contacts and door lip contacts remain.

These checks concern the frame model only. The earlier plans keep their original labels so the comparison retains its reference point. The outside curves remain unchanged. The 0.012 mm nominal gap is a digital dimension. Stock, nesting and internal cutter relief remain subject to separate review.

## Replay

Use the clean Maryport checkout. Set PY to its pinned FreeCAD 1.1.4 Python executable with OCCT 7.8.1 and Shapely 2.1.2. Set SRC to the folder containing these scripts, accessible to the isolated runtime. Keep the repository root as the current directory. Start with the project's independent main integrity check and regression procedure. Run without Python optimisation.

```bash
set -euo pipefail
SRC="$PWD/scripts/square_cheeks"
work=$(mktemp -d)
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"
"$PY" -B "$SRC/integrate.py" "$work/result"
model="$work/result/Curves_Assembly.FCStd"
"$PY" -B "$SRC/clearance.py" "$model" "$work/clearance.json" 6
"$PY" -B "$SRC/verify.py" "$model" "$work/native.json"
"$PY" -B "$SRC/rebuild_check.py" sources/SquareCheeks/Curves_Assembly.FCStd "$model"
"$PY" -B "$SRC/integrate.py" "$work/rebuild"
python3 -B "$SRC/rebuild_check.py" "$model" "$work/rebuild/Curves_Assembly.FCStd" > "$work/rebuild.json"
```

For checking a delivered file directly, run clearance.py and verify.py with its absolute path. Use rebuild_check.py only with independent builds. Both tests reopen private copies and do not save over the supplied assembly. The six clearance workers partition the affected physical pairs and the entire door sweep. Exact intersections above 0.00001 mm³ must be present in the parent and may not increase above that tolerance. Existing contacts, including the two door lips, are recorded separately. The independent native comparison checks the previously reviewed profiles, three-dimensional body and tongue stock differences, placements and labels. Negative controls remove a mating cheek and tilt a tip. Reviewed former BReps must match exactly.

Keep the earlier item 4 viewer with its own assembly. Stock, nesting, cutter relief, new CAM, hardware and physical trials are not validated by this model. Manufacturing remains blocked.
