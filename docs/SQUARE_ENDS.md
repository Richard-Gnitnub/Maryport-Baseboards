# Maryport · Global square-end rule

[Review assembly](../sources/SquareEnds/Curves_Assembly.FCStd) · [Both S1 joints](square-ends/S1.svg) · [C3 rear tongues](square-ends/C3.svg) · [Western plan](square-ends/Western.svg)

The owner requested a global square-end rule. The assembly here is a separate proposal for review. The [item 6 assembly](../sources/Western/Curves_Assembly.FCStd) and previous review files are unchanged. The new assembly must receive owner approval before integration.

## What the approval protects

MP-GEO-002 covers the geometry of every mating cheek and seam panel, including parts added later. Measure each crosscut perpendicular to the board's own long axis. Both sides of each cut must be at the same longitudinal station across the full thickness. Nominal angle is 90°. The digital comparison limit of 0.00001 mm follows the item 5 geometry checks. This is a numerical comparison limit, independent of manufacturing tolerance.

Each of the 22 current panels contributes two ends at three levels. Inspect the lower layer at Z 1356, the body at Z 1425 and the upper layer at Z 1444 mm. Check every internal shoulder on the upper and lower crosscuts. Verify straight coverage across the 12 mm width and inspect intervening planar faces. This catches a local bevel between sections and a bowed section whose corners happen to align. The C3 assembly is skewed to the room axes. Its cheek axes define square.

The prior item 5 checks compared six mating cheeks and their former shoulders to their own approved sections. The 16 seam panels were held at their previous shapes. This preserved the original S1 bevels. The old checks still protect those files. The global rule measures the geometry again on each successor.

Two buried pilot recesses at C2B/S3 and C3B/S4 are separate from exposed crosscuts. These 25 mm high internal seats have existing end differences of 0.000280 and 0.000195 mm respectively across the board. The checker identifies the two specific seats by part, location, depth, area and pilot boundary. It reports them separately. No general exemption applies to small angles. This proposal leaves both recesses unchanged.

## Proposed assembly

| Interface | Previous geometry | Proposed geometry |
| --- | --- | --- |
| C1A / S1 · 06D-11 | S1 tip 3.409° off square | Match 06D-09 at X 503.128073 mm, adding up to 0.715 mm |
| S1 / C2A · 07D-01 | S1 tip 3.406° off square | Match 06D-10 at X 503.128045 mm, adding up to 0.714 mm |
| S1 notches | Eight sloping shoulders | Square both sides of each 26 mm opening around its original pilot centre on each layer |
| C3A / C3B · 02D-10 and 02D-11 | Four rear tongue ends 0.915° off square | Upper stop 23 mm and lower stop 47 mm from the existing rear body face |

The pilot centres remain at X 432.770675 and 432.770925 mm. Each S1 former follows the revised notches and tips. The adjacent panels retain their own socket positions. The centred S1 notch edges differ by about 0.357 mm from the adjacent panel edges at the joint. The change preserves the original fastener axes. The former extends 5.01 mm past each joint. At the inside corner of the S1 panel the minimum distance to the curved rim is about **4.25 mm**. Check handling strength and cutter access before any machining decision.

At C3, the original rear body end is the datum. Following the item 5 method, round the largest existing setback on each layer up to the next millimetre. The proposal trims four tongue ends and adds stock to the four matching seats, retaining the 0.012 mm nominal gap. The front ends, 45 and 77 mm stops, and both body ends remain fixed. The shape added to each former can leave a visible internal face boundary. The part remains a single solid.

Ten shapes change. All 362 other shape records, the original track, collars, web positions and the western perimeter are retained. Both existing door lip contacts and small inherited C3 contacts remain. No new interference was detected in 3,315 affected pairs and the door sweep against 336 physical shapes. All 204 parallel clearances and the 26 western web setbacks are unchanged.

## Regression and traceability

The source is item 6 at `5d41f3b85f705ec4ab190e27f279cd74cc51d9ef`. Its assembly SHA-256 is `30bf3f7f8c89d67b392eb8b13372cd0001c8c73030f50021f401eb22a9fa8575`. The proposal SHA-256 is `0beef08e914c533811a55bb93bf207b45e5da527510a2b34a302aaff64990915`. These identify the review files. Expected angles come from the design rule.

- **SQUARE-ENDS-GLOBAL** checks the actual solids in FreeCAD and independently checks archive vertices. The item 6 model must fail at both S1 panels and both C3 cheeks. The preview passes all 132 end sections and 224 shoulders. Controls cover missing panels, a new rotated part, a bowed edge, a local bevel and upper and lower defects.
- **SQUARE-ENDS-SEATS** checks the stock exchanged at S1, C3 rear stops, matching seats, preserved openings, unchanged placements and recomputation. Compare the actual added or removed solids directly. Subtracting whole-part volumes on long curved formers can introduce numerical integration errors.
- **SQUARE-ENDS-REVIEW** checks the assembly identities and the measured geometry shown on the S1 and C3 sheets. A missing or re-sloped profile fails. The full western sheet shows upper and lower planes with the supporting panels at Z 1425.
- **SQUARE-ENDS-SUCCESSORS** adds a FreeCAD step to the inputs job required by `maryport-regression`. The [historical register](square-ends/history.json) identifies pre-rule documents by path and digest. A new filename cannot inherit an exclusion. The check scans native documents under sources and docs for assembly names or panel identities, reopens each applicable candidate, requires the original panel inventory and checks every additional panel in the two roles. Unclassified mating parts fail. Maintain correct roles in the source models. Future approved rules require their own geometry checks under the same project instructions.

## Replay

Start from a clean checkout, verify retained inputs against the event base and run the [project checks](ENGINEERING_CHECKS.md). Use the verified FreeCAD 1.1.4 runtime with OCCT 7.8.1 and Shapely 2.1.2. RUNTIME contains the pinned AppImage and wheel. PY and APP are its Python and AppRun executables. Use Xvfb and the project's Chromium and Playwright environment.

```bash
set -euo pipefail
w=$(mktemp -d)
s=scripts/square_ends
old=sources/Western/Curves_Assembly.FCStd
new=sources/SquareEnds/Curves_Assembly.FCStd
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"
python3 -B scripts/project_checks.py test --report "$w/tests.json"
python3 -B "$s/gate.py" "$RUNTIME" "$w/gate"
"$PY" -B "$s/integrate.py" "$w/build"
python3 -B scripts/square_cheeks/rebuild_check.py "$new" "$w/build/Curves_Assembly.FCStd"
"$PY" -B "$s/check_stock.py" "$new" "$w/stock.json"
"$PY" -B "$s/verify.py" "$new" "$w/verify.json"
"$PY" -B "$s/clearance.py" "$new" "$w/assembly.json" 5
"$PY" -B scripts/western/check_edges.py "$new" docs/western/curve.json "$w/edges.json"
python3 -B scripts/western/reopen.py "$new" "$APP" "$w/saved"
for tool in plan c3_plan; do
  "$PY" -B "$s/$tool.py" "$old" "$w/$tool-old.json"
  "$PY" -B "$s/$tool.py" "$new" "$w/$tool-new.json"
done
python3 -B "$s/draw.py" "$w/plan-old.json" "$w/plan-new.json" "$w/S1.svg"
python3 -B "$s/c3_draw.py" "$w/c3_plan-old.json" "$w/c3_plan-new.json" "$w/C3.svg"
python3 -B "$s/west_plan.py" "$w/plan-new.json" "$w/Western.svg" "$new"
python3 -B "$s/verify_views.py" "$w/S1.svg" "$w/C3.svg" "$new" "$w/visual.json"
for view in S1 C3 Western; do
  cmp "$w/$view.svg" "docs/square-ends/$view.svg"
  node "$s/render.cjs" "$w/$view.svg"
done
```

The native square-end audit and registered unit cases are included in the proposed CI workflow. The full candidate rebuild, interface checks, visual replay and GUI reopening are local engineering checks. Remote CI still needs the owner-reviewed pull request. Revised CAM and physical testing have not run. Manufacturing remains blocked.
