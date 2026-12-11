# Maryport Baseboards — agent governance

Owner: @Richard-Gnitnub. This repository stays private unless the owner explicitly changes visibility.

- Read PROJECT_STATE.md, requirements/requirements.json, the baseline manifest, and engineering decisions before changing anything.
- Identify the approved source commit, revision and exact artefact hashes. Prior conversation context is supporting evidence, not a substitute for an approved baseline.
- Do not change or remove approved features, requirements, geometry, tolerances, tests or baselines without explicit scoped owner authorisation.
- Run the existing applicable regression checks before and after changes. Add permanent negative tests for confirmed defects. Never hide failures by weakening tests, changing tolerances or silently replacing reference geometry.
- Keep native parametric CAD, machining source and reproducible manufacturing inputs. Preserve every approved opening, bore, mating interface, fixing feature and holding-tab requirement.
- CAM export is not simulation. Report unavailable mandatory checks as BLOCKED or NOT RUN, never PASS. Do not release G-code or recommend cutting until all mandatory engineering and workholding checks pass.
- Work on feature branches. All changes to main must be submitted by pull request; the owner alone approves. No self-approval, bypass or automatic merge. A chat instruction to proceed is not approval to merge or override branch protections.
- Update the project state and traceability evidence for the exact commit before ending each development session.
- Do not copy credentials, unrelated projects, private conversation text or third-party assets without permission.
- Pin a verified Engineering Regression Framework version once available. Do not invent adapter or simulation capabilities.
