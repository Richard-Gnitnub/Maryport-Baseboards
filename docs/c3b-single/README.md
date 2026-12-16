# C3B · Web 02 single rear finger

[Review the revision](C3B-02-single.svg). The owner selected the feature called “Second finger” on the [lateral trial](../c3b-lateral/C3B-02-lateral.svg) at `94b6495cdf8e8c55236472fc2aef7b135bae58f1`. Remove the front finger and its relieved socket at 10 mm from the new tip. Keep the full shoulder. This local exception applies only to C3B Web 02. The global Web 07 standard and the approved crossing rule remain in force elsewhere.

| Part | Finger and socket centre from new tip | Screw from new tip | Basis |
|---|---:|---:|---|
| A · 02A-01 | 46 mm | 28 mm | Owner selected the rear finger shown on the upper plan. Screw unchanged. |
| B · 01A-01 | 56 mm | 33 mm | Matching lower arrangement assumed for review. Screw unchanged. |

The 12 mm finger on Web 02 and its 12.2 mm relieved socket retain their rear positions in the trial. The left view remains the native joint. The right view shows the upper former only. The shift, 2 mm setback, glue curve, R4 shoulder and both fixing axes are unchanged from the trial. This preserves the lateral study's measured front envelopes for the retained parts. The lower arrangement has yet to be selected separately. The new geometry has no assembly or machining approval.

## Verification

Repeat the [native lateral checks](../c3b-lateral/README.md#reproduce) on the retained model. The new generator reads the digest-checked original vector and removes only the front pair and its callout. The tests compare the remaining upper former, socket, finger, bore, web and original view directly with the prior sheet. They reject the wrong retained position and a leftover cut. Run these commands with the project browser environment.

```bash
out=$(mktemp -d)
python3 -B docs/c3b-single/draw.py "$out/review"
s=docs/c3b-single/C3B-02-single
cmp "$s.svg" "$out/review/C3B-02-single.svg"
node docs/drawing-standard/render.cjs "$out/review/C3B-02-single.svg"
cmp "$s.png" "$out/review/C3B-02-single.png"
python3 -B docs/drawing-standard/check.py "$s.svg"
python3 -B -m unittest discover -s tests -p test_c3b_single.py -v
```

The lateral relocation would still fail the protected fixed-end check. See [open interfaces](../c3b-lateral/README.md#open-interfaces) for the rear wall, crossings, lower rebate and tab, wiring and riser bearing. Collar design is deferred. Native integration, full revised assembly checks, CAM simulation and physical validation are NOT RUN. Manufacturing is BLOCKED.
