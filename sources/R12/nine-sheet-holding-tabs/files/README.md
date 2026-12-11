# Maryport R12 holding tabs

The nine-sheet pack applies **1,246 native FreeCAD holding tabs** to **267 perimeter previews** on **32 occupied LowRider blanks**. Three dedicated trial files carry another 28 tabs.

## Approved part geometry and machining coverage

The 255 CAD-backed plywood parts use the complete approved FreeCAD solids in the nested stock positions. Their bore geometry, head seats, pockets, rebates, mortises and edge features are kept in the model. Twelve stock reserves and trial blanks retain their oversize preparation shapes.

Stage 2 includes **708 top-accessible circular bores** verified for the 3.175 mm cutter and this stock datum. They run ahead of the centre and outside profiles. The bore schedule lists these operations and the features that need a separate tool or setup. Use the approved CAD for the remaining head seats, edge and angled pilots, reverse-face work and other face machining.

FixingScheduleCoverage.json accounts for the 1,276 authored fixing operations. Seven source solids model a thickness of 12.04 mm. They retain that thickness in the CAD. Their scheduled cuts that need thickness reconciliation appear in the setup review.

The full-solid regression compares the visible part and the CAM model clone against the aligned source BRep. Missing material and excess material are measured separately. The bore regression also checks the ordered Stage 2 cutter sweep, diameter and depth against the source-derived bore schedule.

The regression rejected a filled bore, a shifted bore with unchanged part volume, a stale CAM model, an omitted cutter path for one bore and a bore path 1 mm too shallow.

## Plywood former centres

The 24 plywood former models have their approved open centres. In Stage 2 each inner contour runs before its outer contour. The 164 inner holding tabs keep the centre waste attached during cutting, and the centre comes free when those tabs are removed. The maps show the openings and the former opening index lists each operation.

The approved R12 CAD and its near, middle and far reference sections establish the intended centre shape. The regression checks the saved part solid and the simulated toolpath against those independent boundaries. It checks for missing profiles, uncut perimeter segments, loss of inner tabs and cuts into the retained ring.

## Bore, secure and continue

Each FreeCAD file contains two CAM jobs that use the same stock origin. The screw centres in the maps and workholding CSV are in the waste.

1. **Stage 1.** Secure the blank with temporary workholding. The CAM job bores the nominal Ø4.5 mm clearance holes, then pockets Ø9 mm flat seats 2.75 mm deep. It retracts before moving to the park point and ends there.
2. **Handover.** With the router isolated and the cutter stopped, fit the screws without shifting the stock. The simulation uses a 4 mm shank and flat-bearing heads up to Ø8 mm × 2.5 mm, seated at least 0.25 mm below the stock surface. Check the actual heads, screw purchase in the spoilboard, access at park and clearance to the initial workholding.
3. **Stage 2.** Start the second job as a separate action using the same XY datum. The post must select the established work offset and preserve it at the park point. Verify stock-top Z if the setup changed. The scheduled part bores run first, followed by the tabbed profiles and applicable trial features. Check dust shoe, collet, tool reach and machine clearances on the LowRider.

There are six positions on each nested blank and four on each trial. The stage boundary gives you time to fit the screws and deliberately start the next job. The Jackpot and Makita setup still need a physical trial. [V1 Engineering LowRider CAM notes](https://docs.v1e.com/tools/milling-basics/)

## Find your blank

1. Use the approved cut list for stock dimensions and saw splits. The PDF tab maps follow its sheet and part numbers. [Maryport_R12_Approved_Cut_List.pdf](https://chatgpt.com/library?file_id=libfile_fde3_f-eadea8e3b0b48191bbcfcf779d9abbec_70bf8b2512dc8191ac3bdbde9b4d5fe7&account_id=personal)
2. Open the matching FCStd from Sheet_01 to Sheet_09 in the CAM workbench. Set XY zero at the sawn blank's lower-left and Z zero on the stock top. The Setup object holds the nominal thickness.
3. The holding tabs use the fascia trial settings of 8 mm width, 2 mm height and 45° ramps with a nominal Ø3.175 mm end mill. Each perimeter has 3 to 13 tabs. The coordinates CSV gives the saved locations.

| Profile basis | Perimeters | CAM coverage |
| --- | ---: | --- |
| Through profile | 133 | CAD outside contours. Part 05B-01 includes a separate reference for a narrow through opening that the Ø3.175 mm cutter cannot enter. |
| Face features | 122 | Full approved part solids with tabbed outside profiles, the applicable former centres and scheduled top bores. The bore setup schedule records the features that need further tooling or a separate setup. |
| Stock allowance | 9 | Tabbed oversize pieces for formed fascias and C4 stock. |
| Trial stock | 3 | Tabbed extraction of the S5 and fascia trial stock. |

The CAD pack contains the 3D assembly, DXFs and fixing schedules. [Maryport_R12_Closed_Perimeters_Review_Pack.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-5d206b263b2081919088ae518c19336e_70bf8b2512dc8191ac3bdbde9b4d5fe7&account_id=personal)

The 04B-02 S5 trial file includes its counterbore, fixing, wiring and mortise operations before the four-tab perimeter. The existing trial drawing covers the separate countersink and eight edge pilots. Opening coupon set 08D-03 and closing coupon set 09D-03 use four tabs per coupon and the original kerf depths. Turn each 440 × 308 mm reserve into the 308 X × 440 Y trial orientation. [Maryport_R12_CAM01_Preview_Pack.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-6a0d9722974481919ac13a2a097a88aa_70bf8b2512dc8191ac3bdbde9b4d5fe7&account_id=personal)

## CAM simulation regression

All 35 projects passed the native voxel and layered regression checks with the approved former centre checks enabled. Both checks start with full stock and replay Stage 1 before Stage 2. The layered check verifies the bores and seats, the retract and park sequence, cutter clearance to the modelled screws, the outside cuts and the holding tabs. Verification.json records the saved-file hashes.

The negative controls test a missing holding tab path, a cutter strike into a modelled screw and a low park move. All three triggered the intended regression checks.

The original S5 trial's zigzag pocket paths left edge scallops. The revised S5 trial uses an offset pattern at 40% stepover. The four face operations passed the cutter-reachable area checks. The round end mill still leaves radiused mortise corners, so check that fit in the separate S5 trial.

The cutter solid in each FreeCAD job matches the 3.175 mm cutting diameter. Native holding-tab operations link to their cutting tool for the FreeCAD simulator. Native replay used FreeCAD 1.0.0 at nominal 0.8 mm resolution. The independent check used a 0.01 mm arc sagitta tolerance.

On Linux, extract the pack and run 'bash Regression/run_maryport_cam_regression.sh' from the extracted folder. The command uses Python 3, GEOS C and the FreeCAD command-line executable. Set FREECAD_CMD to its full path if auto-detection fails. All 35 projects must pass simulation. The checks also require all 255 approved part solids, all 24 former centres and the scheduled first-face bores. The script writes fresh results to regression-results.

These files remain CAM previews. The physical fixture, test cuts and Jackpot post remain open. The 05B-01 narrow opening and the pending face features retain the scope shown above.
