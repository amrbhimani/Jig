---
name: jig-brief
description: "How to write, validate, freeze and edit a Jig brief: brief.md (the design in words, for the user) and brief.json (the contract the build-and-check pipeline tests, every requirement a numeric test with a tolerance and a source). Covers the top-level fields, parts and placements, motions, shared interfaces, all requirement kinds and the stage that checks each, the validator's messages, approval (freeze), and edits (diff). Use it whenever the planner turns an approved plan into a brief, changes one after an edit, or reads one, even if the user only says 'go' or 'build it'."
---

# Writing the brief

The brief is the contract (spec 3.2, 6.3). The builder builds exactly what it says and cannot change it; the checkers test exactly what it says. A wrong or missing number here is a wrong part. Full format: `references/brief-format.md` (every field and requirement kind, with a worked example that validates). `brief.md` template: `references/brief-template.md`.

## Where it goes

One folder per brief under the team's `jig.briefs_dir` (default `jig/briefs/`), named for the job, e.g. `jig/briefs/transfer-belts/`:

```
brief.md          design in words (from the template)
brief.json        the contract
parts/            the builder writes <part id>.yaml here
run/              the pipeline's run folder (engine output; git-ignore it)
```

## Procedure (only after the user's go)

1. **Copy the template** to `brief.md` and fill every section. Every number gets a source: measured in the snapshot (say what was measured, e.g. "shaft A axis y -60 z 70, from the bearing bores"), vendor drawing, team fit test, user, team config, or derived (say how). Mark estimates. Fill "Risks the user accepted" and "Changed from the plan the user saw" honestly ("Nothing" is fine when true).
2. **Write `brief.json`.** The rules that catch planners most often:
   - Units in every name (`_mm`, `_deg`, `_N`, `_Nm`, `_g`); directions are unit vectors.
   - Part-frame numbers (`point_mm`, `axis`, `normal`) are in the part file's own frame. Decide that frame now and write it in `brief.md` (e.g. "pulley: bore axis on +z, bed face on z = 0"): the builder models in it and the checks test in it.
   - `placement.matrix` maps part frame to robot frame (16 numbers, row-major, mm). `attach_to` = the occurrence the part moves with (its joints move the part in the fit check).
   - Every requirement, placement, print orientation, motion and interface names a source id.
   - Loads come only from the brief: give every force, torque and size. The pipeline never invents one, and `load_calc` refuses missing inputs.
   - `params` on a part are fixed values the builder must use: put every number the user agreed on there (e.g. `fin_len`), so an edit is one number.
   - For anything that moves: a `clearance` requirement through named `motions` (min 3 mm unless the user agreed otherwise), and a `keep_out` box for zones it must never enter.
   - For a part that replaces a robot occurrence (a new hub on an existing shaft): the brief cannot mark the old occurrence as removed, so the general clearance check would report the old part as a clash, and planners switch it off. Then every neighbour the new part could reach must get its own `keep_out`, and that includes the sweep of every moving neighbour (whips, rollers and arms on other shafts, through their full turn), not only fixed plates. Before writing them, list the neighbours with `robot_measure.py near` over the new part's swept envelope at several poses of each nearby joint. A rehearsal planner covered the fixed parts only, and an 11.5 mm overlap with the whips on the next shaft went unseen by every checker until the user asked for an edit.
   - For anything that bolts on: an `interface` requirement to the existing holes (`robot_point_mm` measured in the snapshot), plus `tool_access` for each screw.
   - For anything printed: `bed_fit`, `print_orientation`, `min_wall`, `material`.
   - For anything loaded: the load kinds (`load_hex_bore`, `load_beam`, `load_bolt_bearing`, `load_insert_pullout`, `load_calc`) with the safety factor the user accepted (2 by default for printed parts).
   - `parameter_drives` for the numbers the team will want to change (tooth count, length), so the Fusion timeline is editable.
   - Style differences the user accepted go in `style.accepted` with a reason; anything else that differs from the robot's style fails the fit stage.
   - Materials are engine material names: printed `bambu_pla_basic`, `bambu_petg_basic`, `bambu_petg_hf`, `bambu_abs`, `bambu_asa`, `bambu_paht_cf`, `bambu_pa6_cf`, `bambu_pc`, `prusament_petg`, `polymaker_polylite_petg` (and others: `physics_describe printed_allowable`); TPU `bambu_tpu_95a`, `bambu_tpu_95a_hf`, `ninjatek_ninjaflex`, `any_95a`; metals `al_6061_t6`.
3. **Validate**: `brief_validate` (`jig brief validate <brief.json>`). Every problem comes back as `{where, problem, fix}`; fix all and validate again until `ok: true`. `by_stage` says how many tests each stage will run; a part with no part-stage test, or a moving part with no clearance test, is a hole in the contract: add one.
4. **Show the user what changed from the plan they saw**, in one short list (or "nothing"). If anything changed that they have not approved, ask again. Never change shape, orientation, material, plate layout, bore type or part count silently.
5. **Freeze**: `brief_freeze` with `by: "user"` (`jig brief freeze <brief.json> --by user`). It hashes the brief, keeps a copy in `versions/`, and appends to `brief.lock.json`. From then on `jig check` refuses to run if the brief changes until it is frozen again. A hook refuses a freeze unless the user's last message approves, and nobody edits `*.lock.json` or `versions/`.

## Edits after approval

An edit is a change to the brief, never to a part file alone:

1. Restate the edit and check it with numbers first (`jig-show` skill, "Edits").
2. On the user's yes: change `brief.json` (and `brief.md`), `brief_validate`, then `brief_diff` (`jig brief diff <brief.json>`): it lists the checks and stages the edit reaches.
3. `brief_freeze` again, then rerun the pipeline: `jig check` reruns only what the diff reaches and reuses the rest.

## What the planner must not do

- Write a requirement the planner has not measured or sourced, or loosen a tolerance to make a check pass.
- Freeze before the user's go, or with a change the user has not seen.
- Give the builder anything but the brief folder, the snapshot path and the team config: the brief must stand alone.
