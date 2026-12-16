# 007: The fit stage on the real audit

Date: 2026-12-15. Modules: `jig.pipeline`, `jig.audit`. Spec: 6.2-6.5, G7, section 10.

## Questions

1. Who samples the joints for a clearance requirement: the pipeline or the audit?
2. What does the fit stage hand the audit, and what does it read back?
3. When an edit changes a part file, which fit and physics checks must run again?
4. How long may a stage result be?

## Decisions

1. **The audit samples; the pipeline names.** The pipeline used to give the stand-in 12 poses
   per nearby joint. It now gives the audit only the saved pose and every pose the brief's
   motions name, and the audit checks those at exactly the values given. Every other joint that
   moves a new part, or brings something near one, is swept continuously by the audit's motion
   and combined checks (conservative advancement, branch and bound for two joints). A sampled
   grid can step over a thin part; the audit's bound cannot.
2. **One call per clearance requirement**, with checks interference, motion, clearance,
   combined and unknowns, focus = the new parts, preferred = max(5 mm, the requirement's
   minimum). The focus limits the work as well as the findings: only pairs that involve a focus
   part are swept (7 s instead of 40 s on the test robot). The pipeline reads `findings`,
   `checked["closest"]` (belt runs and parts turning on their own axis included),
   `checked["closest_search_mm"]` and `unknowns`, and passes unknowns on in the audit's words.
   No closest pair means "at least closest_search_mm".
3. **Fingerprint the shape too.** Fit and physics checks read only the built geometry, the
   brief and the snapshot. Each keeps a second fingerprint made with the hash of the built
   BREP in place of the part file's hash; a part-file change that leaves the shape alone (a
   material line, a comment) reuses them. Measured: changing the fin's material reran the
   material and beam checks and made no audit call.
4. **Short by default, detail in a file.** `stage-<s>.json` holds status, counts, what reran,
   each check's status, the failures with their messages, the three tightest margins and the
   unknowns (0.4-1 KB on the examples, 61 KB before); `stage-<s>.detail.json` holds everything.
   After an edit the summary restates each changed brief value and gives each rerun check's
   deciding number before and after.

## Where the audit and the pipeline disagreed, and how it was settled

| Disagreement | Settled |
|---|---|
| Given poses: the audit decided a part had moved when its box changed, so a fin on a turning round shaft (same box) was measured against its own shaft (3.5 mm "closest") | Movement is decided from placements: parts whose transforms changed the same way move together and are not measured against each other |
| Sampling: the pipeline sampled 12 poses per nearby joint; the audit sweeps continuously | The pipeline gives named poses only (decision 1) |
| Unknowns: the pipeline wrote its own text for joints with no limits | The pipeline passes the audit's unknowns word for word; the audit keeps an unknown that names a joint moving a focus part |
| Focus filtered findings but not work (40 s per fit check) | Focus filters the sweeps too |
| `closest` had no belt runs and no parts turning on their own axis | Both now report their closest approach |
| "Belt guard" was classified as a belt | Guards, covers, tensioners, clamps and mounts are excluded from belt, chain and pulley kinds |
| The pipeline asked for a preferred clearance below its floor (a 3 mm requirement with the default 5 mm was fine, a 6 mm one was not) | The adapter passes max(5, floor) |
| The pipeline had an `audit=` injection and an `audit_not_available` result for the stand-in | Removed with the stand-in |
