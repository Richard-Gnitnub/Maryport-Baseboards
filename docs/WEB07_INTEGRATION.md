# Curved web ends · integrated design

Open [the offline viewer](../sources/Web07/Curves.html) beside [the native FreeCAD assembly](../sources/Web07/Curves_Assembly.FCStd). Both plans look down. A cuts the upper former at Z 1444 mm. B cuts the lower at Z 1356 mm. The lower screw enters from underneath. The dashed web outline represents Z 1417 mm. Use **Show full run** for context.

## Decisions and scope

This revision implements MP-GEO-002 for the 15 registered curved ends. It also checks the existing fixings, support, door and wiring interfaces. The owner approved [C1A Web 07](web07/01-C1A-07-exploded.svg) for both former layers, [the continuous crossing return](c1b-return/02-C1B-03-09-R2-exploded.svg) anywhere a crossing needs it, and [the C3B single rear finger](c3b-single/C3B-02-single.svg) on **both** layers. The earlier C3B axial options and two-finger trial are superseded. The lower single finger is now an owner decision. Local adaptations below are engineering choices for review.

Keep the nominal 2 mm setback to the nearest point of the complete 12 mm tip, with the existing 1.95–2.05 mm limits. Keep flush fingers, through sockets with cutter relief, a screw between the two stations, and R4 returns where the shoulder meets the opening. The standard finger is 12 mm square with a 12.2 mm relieved socket. Preserve two existing 10 mm interfaces. On C3B Web 02 retain the trial fixing even though the front finger has been removed. No change to the outer glue curves, collar design or mating cheek profiles.

## Joint register

Stations are first finger, screw and rear finger in mm measured inwards from the web end. The retained IDs identify part positions. A new part with the same ID needs its own revision and manufacturing checks.

| Web | ID | Upper A | Lower B | Reason |
|---|---|---|---|---|
| C1A 06 | 04B-03 | 10 / 23 / 36 | 10 / 23 / 36 | Keep riser 15 and the Web 02 lower lap. |
| C1A 07 | 05D-09 | 10 / 28 / 46 | 10 / 33 / 56 | Retain the reference. |
| C1A 08 | 03D-06 | 10 / 33 / 56 | 10 / 33 / 56 | Retain the larger pair. |
| C1B 03 | 01C-04 | 29.5 / 42.5 / 55.5 | 29.5 / 52.5 / 75.5 | Keep riser 10 and the crossing. |
| C1B 09 | 03D-01 | 42 / 60 / 78 | 42 / 65 / 88 | Continue the upper shoulder to the edge beside A. |
| C2A 08 | 01A-05 | 10 / 25 / 40 | 10 / 33 / 56 | New stock. Return before riser 21. |
| C2A 09 | 03D-07 | 10 / 23 / 36 | 10 / 33 / 56 | Retain riser 25 and diamond. |
| C2A 10 | 04D-07 | 10 / 23 / 36 | 10 / 23 / 36 | Keep riser 23 and the Web 02 lower lap. |
| C2B 03 | 02A-03 | 11 / 32.5 / 54 | 11 / 43.5 / 76 | Preserve the pair and riser 17. |
| C2B 04 | 01C-03 | 30 / 43 / 56 | 30 / 53 / 76 | Shorten the upper return for riser 22. |
| C2B 07 | 08D-02 | 19.5 / 37.5 / 55.5 | 19.5 / 50.5 / 81.5 | Retain the 10 mm front tongue. Keep the lower screw clear of the lap. |
| C3A 01 | 02C-10 | 10 / 33 / 56 | 10 / 33 / 56 | Retain the larger pair. |
| C3A 05 | 05B-04 | 12 / 31.60005 / 51.2001 | 12 / 30 / 48 | Reuse the 10 mm upper cheek tongue. Centre the screw on the native centres. Add the lower rear finger. |
| C3B 02 | 02A-02 | — / 28 / 46 | — / 33 / 56 | One rear finger and corresponding socket per layer. |
| C3B 06 | 02C-09 | 10 / 33 / 56 | 10 / 33 / 56 | Retain the larger pair and diamond. |

C3B Web 02 moves 35 mm to X 2285. The tip extends to Y 684.960978. The 08C-13 rear mortise and fixing move with it. Webs 04 and 05 receive the relocated laps at Y 250 and 500. The lower tab and its relieved socket move across. The lower former carries a wider land at the tab. The upper former supports the original risers 09 and 11 in their original locations. The two Ø30 wiring holes move with the web at Y 170 and 280. All route gauges stay fixed.

## Provenance and replay

- Drawing base `7b9cd98911d24e34398c34fd21799ee5ddfffc05`. The retained [Curves assembly](../sources/Curves/Curves_Assembly.FCStd) comes from `e25b1e6ced734951a0a252bf26ff586f3662d58d`, merged in main `ef07b131afd87f3b6135652a1a6e33f9e77b086a`. Its SHA-256 is `a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287`.
- Review assembly SHA-256 `9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6`. The [builder](../scripts/web07/build.py) starts from a verified copy. [Presentation](../scripts/web07/appearance.py) transfers the retained views and changes nine web styles. The original 560 headless payloads, including all 376 BReps, survive byte for byte. A fresh rebuild compares geometry since FreeCAD adds timestamps and document identities.
- The 301 original unit tests and the original native assembly replay passed before integration. Existing references, acceptance records and test IDs remain in force for their own revisions. The separate Web 07 verifier measures the new tip against the approved datum, preserving the old fixed-end test on the old design. It starts from the original bore coordinates with a single permitted 35 mm translation. No new gauge derives its expected position from the moved web.
- The new replay covers 651 objects, 340 physical parts, 316 unchanged physical parts, 35 reference shapes and the sweep envelope. It checks all 89 through slots including the 58 local end contacts, 30 seat and pilot pairs, access for 424 fixings, three diamond plates, 126 collar pilots, 149 wiring openings, 23 routes and 7,884 affected assembly pairs. Use the unchanged 0.00001 mm³ interference threshold and 0.08 mm² bearing tolerance. The existing door contacts and small inherited overlaps remain recorded. Any new interference fails.
- Use a clean feature checkout and a new output directory outside the repository. The verified runtime directory contains the locked FreeCAD 1.1.4 AppImage (OCCT 7.8.1) and Shapely wheel from the [regression procedure](ENGINEERING_CHECKS.md). Each report records the exact commit, input hashes and fresh run ID. The full workflow also requires Web 07 evidence. Browser checks use the project Playwright environment.

```bash
python3 -B scripts/project_checks.py test --report "$out/unit.json"
python3 -B scripts/run_web07.py "$out/Web07" --runtime "$runtime"
node scripts/web07/viewer/browser.cjs sources/Web07 "$out/Web07/view.json" "$out/browser"
node scripts/web07/viewer/link.cjs sources/Web07 "$out/link.json"
```

Physical validation and CAM for the revised stock are **NOT RUN**. Manufacturing is **BLOCKED**. All 12 formers, the nine adapted ends, C3B webs 04 and 05 and the rear wall require fresh machining review. The previous stock and paths cannot represent the revision. In particular 01A-05, 03D-01 and 08D-02 require material absent on the previous blanks. The retained collar and workholding holds still apply. This review gives no authority to cut, merge or release.
