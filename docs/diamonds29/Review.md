# Maryport · 29 diamonds and 610 × 1,220 mm stock

[Open the assembly and panel drawing](Diamonds.svg)

Open **Frame.FCStd** from below to inspect all 29 diamonds. **Panel.FCStd** shows the same identities, exposed face up, on one 610 × 1,220 × 6 mm panel. The stock is wireframe. Each plate has four clearance holes and four countersinks. This is a fit review. No toolpaths are supplied.

## What changed

The previous assembly at `f7dc1820dc588026fef5c6e7f06dc47200c88941` carried only three fitted diamonds. Its eight-sheet setup covered 12 mm parts. The separate study and the 6 mm plates were outside that delivery. Checking the historical jobs alone could therefore pass with 27 proposed locations absent.

The owner selected the study from `301c0f17710716341d8e1efe56698754a06c08f4` on 16 December 2026 with the following two decisions. The original 30 rows in Sites.csv remain unchanged. Use their original row numbers with selection.json. Historical clearance columns describe the study, not the current frame.

* **16 · C2B · 02A-03 / 08D-02** is omitted. The plate conflicted with the lower former. Its panel position stays empty. Both webs must be free of this crossing's cuts.
* **20 · C3B · 01D-02 / 05D-10** stays at X 2,500, Y 250 mm. The owner accepted the local change in minimum wiring clearance at the south pilot on 01D-02 from 35 mm to 31.491 mm. The check uses the unrounded value at X 2,500, Y 170, Z 1,400 mm with 0.000001 mm numerical tolerance. No other protected minimum may decrease.

## Acceptance and limits

The required input job checks the original three plates plus 26 additions. It compares the register, assembly, drawing, 6 mm panel and final handoff by web pair and number. It checks saved visibility, recomputed solids, all 116 fixing axes, access against 408 retained fixing envelopes (including 34 web seats from the independent parent replay), the wiring on 39 webs and every panel pair. The panel requires at least 20 mm at its edges and 12 mm between plate envelopes. The original frame, register and R12 acceptance records stay separate. A new frame requires an explicit selection and its own evidence.

**12 mm CAM is blocked.** The owner can buy stock up to 610 × 1,220 mm. Of the 28 previous blanks, 18 exceed this limit. The historical jobs also predate the additional web cuts. They serve as regression evidence only. No 12 mm setup is active. Keep all 155 primary references accounted for and all 107 manually made track-bed risers out of CAM. Resolve the oversized parts and stock depths, then check replacement setups against this frame before reconsidering the hold.

The evidence summary identifies the tested revision, source and output hashes, runtime, and measured stock failures. A pass confirms that the checks rejected the old handoff. Current toolpaths, simulation and physical trials are **NOT RUN**. Manufacturing remains **BLOCKED**.
