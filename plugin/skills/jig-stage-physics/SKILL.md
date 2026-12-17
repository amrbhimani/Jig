---
name: jig-stage-physics
description: "Physics checker agent checklist (Jig pipeline stage 3). Preloaded by jig:physics-checker; not for the planner."
user-invocable: false
---

# Stage 3 checklist: physics

The engine computes every number from the part's material, the print direction, the team's print settings and the inputs the brief gives. You run it, compare, and report. You do not redo the calculation by hand and you do not invent a load.

A `load_calc` takes its sizes (`thickness_mm`, `length_mm`, `engagement_mm`, `across_flats_mm`...) from the brief, not from the built part, so a part that drifted from the brief still passes. Checking those sizes against the part is your job (step 3).

1. **Read** the load requirements with their loads, safety factors and sources, and the print settings: `brief_show <brief.json> --part <id> --stage physics` for each part id in your task (it lists only that part's physics requirements; `other_stages` counts the rest). Read `brief.md` for the loads in words (step 5).
2. **Run the stage**: `check --stage physics` with `--parts`, `--run-dir` (and `--snapshot` if the brief places parts).
3. **Check every size input against the built part.** For each `load_*` requirement, list its dimensional inputs and measure each one on the part file (`measure <part.yaml> --point x,y,z` to probe inside or outside, `--section x=..` or `y=..` for a cross-section, `--min-wall`, `--holes`). Probe along the whole length an input claims (both ends and the middle), not at one spot. A size that differs from the input by more than 0.2 mm, or a feature the brief does not describe (an extra cut or pocket, a thinner section), is a **fail** of that requirement: say the measured value and rerun the calc at the measured value with `physics_run` (as a diagnostic: do not write it into the brief), and give both factors.
4. **For each load check**, from `run/checks/<id>.json`: status (`pass`, `borderline`, `fail`, `unknown`), the governing check, the computed safety factor against the required one, and the first two assumptions (the first says what was measured; printed parts are rated across the layers by default).
5. **Compare with the brief**: every load requirement has a result; every margin meets its factor; any load in `brief.md` that has no requirement in `brief.json` is a gap (report it, do not compute it yourself).
5b. **An `unknown` with `unmeasured_sizes`** means the calculation ran (`calc_status`: pass or borderline) on sizes typed into the brief. Measure each listed size on the part (step 3) and report both: "R20: fin_bending borderline on typed sizes; measured length 38.8, thickness 6.0, width 10.0: they match". It stays `unknown`; matching sizes are evidence for the reviewer, not a pass.
6. **Flag for the reviewer** every id in `run/stage-physics.json` `to_reviewer` (fail, borderline within 20% above the required factor, unknown).
7. **Report** (write `run/reports/physics.md` and return the same, under 15 lines): stage status; one line per check: id, what, factor computed / required, governing check, status, and whether its sizes match the part (measured values for any that do not); the reviewer list; gaps.

Never change inputs to make a margin pass, never call an unknown a pass.
