# Maryport R15 diamond placement assessment

**Three crossings have plates in R15. Another 27 are candidates.** All 45 complete crossings were screened across 12 modules. One plate at a time was placed on copies of the two webs in FreeCAD. The master and CAM remain unchanged. Strength testing is outside this review. Manufacturing remains blocked.

## Where a plate fits

The owner accepted sites with reduced wiring gaps for the candidate list. Of the 27 additional options, ten preserve the previous minimum on each web and 17 narrow it. All 27 retain at least 16.065 mm to the nearest wiring wall when rounded to 0.001 mm. The lower limit for new cuts remains 14.36 mm. No existing hole moves.

| Module | Crossings | In R15 | Additional candidates | Of these, reduced gaps | Excluded |
|---|---:|---:|---:|---:|---:|
| C1A | 6 | 0 | 3 | 0 | 3 |
| C1B | 8 | 0 | 5 | 5 | 3 |
| C2A | 6 | 1 | 1 | 0 | 4 |
| C2B | 9 | 0 | 8 | 5 | 1 |
| C3A | 1 | 0 | 1 | 0 | 0 |
| C3B | 5 | 1 | 2 | 1 | 2 |
| C4 | 3 | 0 | 1 | 1 | 2 |
| S1 | 2 | 1 | 1 | 0 | 0 |
| S3 | 1 | 0 | 1 | 1 | 0 |
| S4 | 2 | 0 | 2 | 2 | 0 |
| S5 | 2 | 0 | 2 | 2 | 0 |
| S6 | 0 | 0 | 0 | 0 | 0 |
| **Total** | 45 | 3 | 27 | 17 | 15 |

Every module with a complete crossing has a candidate. S6 has no full lap. Of 48 grid webs, 46 participate in a complete crossing. The two unmatched ends are 01D-07 on S6 and 05B-04 on C3A. All 15 exclusions hit edge parts. Six of them also touch mating cheeks.

### Additional options

Coordinates and distances are assembly millimetres. The X grid web runs along Y. The Y grid web runs along X. Values are rounded for reading. The last column gives the previous and proposed minimum on each affected web. A dash means neither web minimum falls.

| Module | X grid × Y grid | Centre X, Y | Gap to edge | Gap to cheek | Cut to wiring | Reduced web minimum |
|---|---|---|---:|---:|---:|---|
| C1A | 01D-04 × 04B-03 | 222.5, 2227.5 | 88.65 | 519.92 | 16.18 | — |
| C1A | 01D-04 × 05D-09 | 222.5, 2450 | 88.65 | 297.42 | 16.18 | — |
| C1A | 01D-04 × 03D-06 | 222.5, 2672.5 | 26.92 | 74.92 | 16.18 | — |
| C1B | 07D-12 × 07A-01 | 222.5, 3117.5 | 88.65 | 198.38 | 16.18 | 07D-12 from 30.92 to 16.18, 07A-01 from 30.92 to 16.18 |
| C1B | 07D-05 × 07A-01 | 445, 3117.5 | 88.65 | 198.38 | 16.18 | 07D-05 from 30.92 to 16.18 |
| C1B | 01C-04 × 07A-01 | 667.5, 3117.5 | 88.65 | 207.08 | 16.18 | 01C-04 from 30.92 to 16.18 |
| C1B | 01C-06 × 07A-01 | 890, 3117.5 | 88.65 | 339.44 | 16.18 | 01C-06 from 30.92 to 16.18 |
| C1B | 01C-07 × 07A-01 | 1112.5, 3117.5 | 88.65 | 511.14 | 16.18 | 01C-07 from 30.92 to 16.18 |
| C2A | 03D-02 × 04D-07 | 222.5, 1112.5 | 88.65 | 392.04 | 16.18 | — |
| C2B | 01A-06 × 07A-03 | 222.5, 222.5 | 88.65 | 326.29 | 16.18 | 01A-06 from 30.92 to 16.18, 07A-03 from 30.92 to 16.18 |
| C2B | 01A-06 × 08D-02 | 222.5, 445 | 55.77 | 103.84 | 16.18 | — |
| C2B | 01A-07 × 07A-03 | 445, 222.5 | 88.65 | 326.27 | 16.18 | 01A-07 from 30.92 to 16.18 |
| C2B | 01A-07 × 08D-02 | 445, 445 | 55.77 | 103.77 | 55.78 | — |
| C2B | 02A-03 × 07A-03 | 667.5, 222.5 | 88.65 | 326.55 | 16.18 | 02A-03 from 30.92 to 16.18 |
| C2B | 02A-03 × 08D-02 | 667.5, 445 | 16.72 | 104.65 | 102.43 | — |
| C2B | 01C-03 × 07A-03 | 890, 222.5 | 88.65 | 401.91 | 16.18 | 01C-03 from 30.92 to 16.18 |
| C2B | 03C-01 × 07A-03 | 1112.5, 222.5 | 88.65 | 553.96 | 16.18 | 03C-01 from 30.92 to 16.18 |
| C3A | 02C-10 × 03C-02 | 2000, 250 | 64.84 | 112.84 | 18.11 | — |
| C3B | 01D-02 × 05D-10 | 2500, 250 | 116.15 | 215.22 | 31.49 | 01D-02 from 35.00 to 31.49 |
| C3B | 01D-02 × 02C-09 | 2500, 750 | 73.70 | 275.11 | 18.11 | — |
| C4 | 09B-02 × 03C-08 | 2525, 2590 | 45.88 | 1862.54 | 16.95 | 03C-08 from 30.00 to 16.95 |
| S1 | 03D-04 × 01C-02 | 251.564, 1781.667 | 89.48 | 965.75 | 16.06 | — |
| S3 | 07D-08 × 03C-05 | 1542.5, 225 | 73.65 | 569.88 | 16.95 | 07D-08 from 33.42 to 16.95 |
| S4 | 04D-02 × 02C-01 | 2525, 1223.333 | 89.48 | 656.97 | 16.95 | 02C-01 from 30.00 to 16.95 |
| S4 | 04D-02 × 02C-02 | 2525, 1446.667 | 89.48 | 861.31 | 16.95 | 02C-02 from 30.00 to 16.95 |
| S5 | 04D-05 × 02C-05 | 2525, 1893.333 | 89.48 | 1289.03 | 16.95 | 02C-05 from 30.00 to 16.95 |
| S5 | 04D-05 × 02C-06 | 2525, 2116.667 | 89.48 | 1507.02 | 16.95 | 02C-06 from 30.00 to 16.95 |

The five options along C1B web 07A-01 and the five along C2B web 07A-03 illustrate why these are individual trials. Review shared webs, access and combined cuts in a single assembly before selecting multiple additions. The assessment gives no structural ranking.

## How the screen works

1. [Discover the inventory](../scripts/r15/crossings.py) from the hash-checked R12 grid parts, sheet transforms and mating extents. Compare the pairs and positions with the independent record of 180 historical relief roots. The three existing pairs must agree with both R15 station records. Unsupported or missing inventory fails the run.
2. [Reopen the assemblies](../scripts/r15/placement_native.py) in FreeCAD 1.1.4 with OCCT 7.8.1. Reproduce the fitted sites from R14 and compare both webs and plate against R15. At each other site, place one [R15 plate](R15_INTERNAL_GUSSETS.md) on copies of the current webs with two local seats and two pilots per web. Keep every fitted plate in the surrounding scene.
3. Check the central 64 mm, net bearing, removed volume, two registration lands on each web, through fingers and all four fixing axes. Screen the 45 mm insertion stroke against the full assembly including the door sweep. Check screw and driver access against the 386 existing fixing pairs and the other R15 fixings. Test the 23 cable gauges, six mating cheeks and 75 edge parts. Direct contact with a cheek or edge excludes a site.
4. [Check wiring](../scripts/r15/placement.py) against the R15 geometry. A new cut must leave at least 14.36 mm to every wiring wall. If the new gap falls below the previous web minimum by more than 0.000001 mm, flag the candidate and record both distances. The original minimum remains mandatory for the three installed sites. The [verifier](../scripts/run_diamond_coverage.py) compares the 96 bore centres on crossing webs against the independently verified R14 register and checks full cuts against the analytic R15 section. The remaining grid opening belongs to an end web. The complete workflow also checks the original 149 layout openings.
5. Save each passing trial as a separate three-solid FreeCAD document. Reopen, recompute and compare it with the measured solids. On disposable copies, test an uncut web, a displaced slot and a displaced fixing. Require the second S1 crossing to pass, S4 web 02C-01 to remain a flagged candidate and the Web006 crossing at the C2A joint to fail. A missing check, failed installed joint or unrecognised input blocks the report.

## Reproduce the assessment

From a clean checkout, use the [pinned assembly runtime](ENGINEERING_CHECKS.md). Keep generated reports outside Git.

```bash
run=$(mktemp -d)
bash scripts/install_assembly_runtime.sh "$run/runtime"
python3 -B scripts/run_diamond_coverage.py "$run/Diamonds" --runtime "$run/runtime"
```

The full regression artifact includes `Diamonds/Coverage.csv`, `Diamonds/Coverage.json` and `Diamonds/Trials/`. The CSV gives the decision, reasons, positions and minimum gaps on both webs. Blank wiring fields mean that member has no wiring port. The JSON records measured details, obstacles and SHA-256 values. Each saved trial contains only the selected pair and plate. Inspect the full assembly for context. The root verification.json binds the checked files to the commit. Trial paths do not authorise additional plates, changes to the protected boundaries, new machining operations or cutting.
