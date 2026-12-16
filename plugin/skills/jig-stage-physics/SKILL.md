---
name: jig-stage-physics
description: "Checklist for the Jig physics checker agent (pipeline stage 3): run the computed physics checks the frozen brief asks for (hex bores, beams, bolt bearing, insert pull-out, belt pretension against motor pull, fin bending), compare every margin with the brief's safety factor, list the assumptions, and flag failures, borderline margins and unknowns for the reviewer. Loaded by the jig:physics-checker agent."
user-invocable: false
---

# Stage 3 checklist: physics

The engine computes every number from measured geometry, the part's material, the print direction and the team's print settings. You run it, compare, and report. You do not redo the calculation by hand and you do not invent a load.

1. **Read** the load requirements in `brief.json` (kinds `load_*`) with their loads, safety factors and sources, and `team.print_settings`.
2. **Run the stage**: `check --stage physics` with `--parts`, `--run-dir` (and `--snapshot` if the brief places parts).
3. **For each load check**, from `run/checks/<id>.json`: status (`pass`, `borderline`, `fail`, `unknown`), the governing check, the computed safety factor against the required one, and the first two assumptions (the first says what was measured; printed parts are rated across the layers by default).
4. **Compare with the brief**: every load requirement has a result; every margin meets its factor; any load in `brief.md` that has no requirement in `brief.json` is a gap (report it, do not compute it yourself).
5. **Flag for the reviewer** every id in `run/stage-physics.json` `to_reviewer` (fail, borderline within 20% above the required factor, unknown).
6. **Report** (write `run/reports/physics.md` and return the same, under 15 lines): stage status; one line per check: id, what, factor computed / required, governing check, status; the reviewer list; gaps.

Never change inputs to make a margin pass, never call an unknown a pass.
