# Maryport · Integrated square ends

[Full assembly](../sources/ApprovedEnds/Curves_Assembly.FCStd) · [Design rule and dimensions](SQUARE_ENDS.md) · [S1 plan](square-ends/S1.svg) · [C3 rear joints](square-ends/C3.svg) · [West plan](square-ends/Western.svg)

On 16 December 2026 the owner approved the amended assembly at `19cac6aec98c72f3372f5f36c6cfbca354b6223a`. That review and its drawings remain unchanged. This decision supersedes the pending status in the review notes. The integrated assembly is the current design on the feature branch.

| Record | SHA-256 |
| --- | --- |
| Reviewed FreeCAD assembly | `0beef08e914c533811a55bb93bf207b45e5da527510a2b34a302aaff64990915` |
| Integrated FreeCAD assembly | `4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b` |

Only the document label and comment change. All 372 shapes, object identities, placements, group membership, visibility and the saved camera carry through. The three linked plans show the reviewed geometry. A separate proposal to smooth the southeast rim of C3A and C3B is outside this approval.

## Acceptance

MP-GEO-002 and APPROVED-SQUARE-ENDS retain the S1 tips and eight notch shoulders, the C3 rear tongue stops at 23 mm upper and 47 mm lower, and their matching former seats. Keep the original rear face as the C3 datum. No changes to the approved web positions, C3B Web 02 single fingers, square collars, track or western curve are included.

Apply the [global rule](SQUARE_ENDS.md) to all mating cheeks and seam panels. In local board axes, every exposed crosscut must be square at 90°. The numerical check allows a maximum longitudinal difference of 0.00001 mm across the board. The two recorded internal pilot recesses remain separately identified. The native check must reject the item 6 bevels, then pass both the reviewed and integrated assemblies on 22 panels, 132 end sections and 224 shoulders each. The unit controls also reject a missing cheek, former or saved view, a substituted bevel, an old lower seat and stale review metadata.

## Reproduction

Use a clean checkout and the [regression procedure](ENGINEERING_CHECKS.md). Use FreeCAD 1.1.4, OCCT 7.8.1 and Shapely 2.1.2 with the verified runtime, Python and AppRun paths described in the [review replay](SQUARE_ENDS.md#replay). Use a fresh output directory.

```bash
set -euo pipefail
w=$(mktemp -d)
s=scripts/square_ends
model=sources/ApprovedEnds/Curves_Assembly.FCStd
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"
python3 -B scripts/approved_ends/promote.py "$w/replay.FCStd"
cmp "$model" "$w/replay.FCStd"
python3 -B scripts/project_checks.py test --report "$w/tests.json"
python3 -B "$s/gate.py" "$RUNTIME" "$w/gate"
"$PY" -B "$s/verify.py" "$model" "$w/verify.json"
"$PY" -B "$s/check_stock.py" "$model" "$w/stock.json"
"$PY" -B "$s/clearance.py" "$model" "$w/assembly.json" 4
"$PY" -B scripts/western/check_edges.py "$model" docs/western/curve.json "$w/edges.json"
python3 -B scripts/western/reopen.py "$model" "$APP" "$w/gui"
```

For drawing verification repeat the review plan extraction with the integrated model as the second input. Run the profile checks and compare all three SVGs, allowing only the source digest and its displayed prefix to change. Rebuild the original review from item 6 separately. Exclude only the save timestamp in that comparison.

## Limits

The local delivery records the exact commit and checks. The native square-end check and regression suite are part of the required workflow. Full local GUI, clearance and drawing checks remain separate. Remote checks require the owner-reviewed pull request. The 4.25 mm S1 return still needs handling and cutter review. The two door lip contacts and small inherited C3 contacts remain. Revised CAM, workholding simulation and physical tests are NOT RUN. Manufacturing is BLOCKED.
