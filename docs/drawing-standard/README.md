# Exploded assembly review drawings

Use the [owner-selected sheet](reference/approved-example.svg) as the visual reference. Keep [its original preview](reference/approved-example.png) and [part register](reference/approved-example.json) together. The example records a concept. Its old cheek notches and illustrative curve do not specify the next design. Only the presentation carries forward.

## What the sheet must explain

Choose one assembly decision per sheet. Identify each part once in the exploded view. Show the same joint assembled twice, first in plan to locate it and then in section to show contact, clearance and the fixing path. If another pair of views better explains the decision, identify both views explicitly. Answer the decision in a short footer.

1. Start from a verified CAD revision. Record its identity in the footer and its full SHA-256 in the register. Use measured profiles and joint stations. Keep one projection and translate along assembly axes. Mark every omission and every exaggerated gap. Never dimension a photograph or scale the sheet.
2. Match letters to the part schedule, native object and CAM setup. Never recycle a retired letter within the same assembly. Name each part in its SVG group title. Give its separate key a letter, plain name, part number, bent leader and visible endpoint. The endpoint must land on the intended part.
3. Use a 2000 × 1300 sheet with a warm white background, teal top rule and 60 px margins. Reserve the left side through x = 1190 for the assembly, the right side from x = 1274 for details, and the bottom 116 px for the decision and source. Use Liberation Sans or Arial. Use at least 18 px for small labels, 22–25 px for body text, 37 px for detail titles and 54 px for the heading.
4. Keep family colours consistent. Use honey for formers, jade for webs and blue for cheeks. Show material thickness with darker cut faces. Use orange for glue or contact faces and a dashed violet line for the future fascia. Give every colour a text or line-style cue. Use thin dashed registration lines, solid leaders and hatching on cut sections. Other projects may assign the three families to their own components. Keep those assignments stable across revisions.
5. Show scope, status, source and “Not to scale”. Use explicit units for measured values. Distinguish proposed dimensions, measured results and approved limits. Never infer manufacturing approval from an illustration.

## Reuse and review

Copy this directory into a project. Keep its example immutable. Start a separate drawing and a same-stem JSON register in the new project. Use [sheet.cjs](sheet.cjs) for the page, colours, leaders, labels, details and footer. It accepts a register and a header object. Call group and end for each part, guides and edge-key. Call label for each key. Call detail and end for each of the two registered detail groups. Write the SVG returned by finish. Keep the geometry generator and its source record with the project.

Use Node, playwright-core and Chromium for the proof. Set CHROMIUM_PATH if the bundled browser is unavailable. Export to a fresh PNG, never overwrite a reviewed example. The proof checks text collisions, boundaries and independent group movement. Reproduce the reference with the following commands from this directory.

~~~bash
node render.cjs reference/approved-example.svg /tmp/maryport-example-proof.png
python3 -B check.py reference/approved-example.svg
~~~

Inspect the complete drawing and the preview at 100% and at half size. Compare against the example at the same scale. Trace every leader to its part. Check the alignment lines, hidden faces, slots, holes, cut surfaces, contact line and clearances against CAD. Read both details without relying on colour. Fix overlaps and ambiguous pointers. Check again after changes.

After visual review, record SHA-256 digests of the actual SVG and PNG in the new register, then run check.py on that SVG. Retain both images and the register. Review changed digests in the pull request. Never update the reference hashes to silence a failure. The Python gate checks structure, part identities, references, scale warning, proof size and registered bytes. It cannot judge whether a leader points at the right physical part. Keep the visual comparison and native geometry checks mandatory.
