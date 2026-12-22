---
name: jig-brief
description: "How to write, validate, freeze and edit a Jig brief (brief.md for the user, brief.json the tested contract). Loaded by jig-planner when the user says go, and for every brief edit."
---

# Writing the brief

The brief is the contract (spec 3.2, 6.3). The builder builds exactly what it says and cannot change it; the checkers test exactly what it says. A wrong or missing number here is a wrong part. Full format: `references/brief-format.md` (every field and requirement kind, with a worked example that validates). `brief.md` template: `references/brief-template.md`.

## Where it goes

One folder per brief under the team's `jig.briefs_dir` (default `jig/briefs/`), named for the job, e.g. `jig/briefs/transfer-belts/`:

```
brief.md          design in words (from the template)
brief.json        the contract
parts/            each part's builder writes its <part id>.yaml here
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
   - When the new part takes the place of existing robot parts (a new hub on an existing shaft, in place of the old hub and its whips): give that part `replaces: [occurrence ids]`, copied from `snapshot_measure find`. Those occurrences are left out of the fit checks, and placement deletes them from the robot copy, never from the team's document. Use the top-level `remove` (`occurrence`, `reason`, `source`) only for occurrences that come off with no new part in their place. An id inside a linked component cannot be removed: placement refuses it. Never switch the general clearance check off to silence the old part. Then list every neighbour the new part could reach with `snapshot_measure near` over its swept envelope at several poses of each nearby joint (`--joint NAME=VALUE`), and make sure the clearance requirement's `motions` cover the sweep of every moving neighbour (whips, rollers and arms on other shafts, through their full turn), not only fixed plates; add a `keep_out` where a zone must never be entered. A rehearsal planner covered the fixed parts only, and an 11.5 mm overlap with the whips on the next shaft went unseen by every checker until the user asked for an edit.
   - For anything that bolts on: an `interface` requirement to the existing holes (`robot_point_mm` measured in the snapshot), plus `tool_access` for each screw. Set `existing_diameter_max_mm` on a hole only when the existing hole is meant to be more than 1 mm larger than the new one (a bushing, an insert or a wide washer takes up the difference), and say in brief.md what holds the screw; otherwise a larger existing hole fails the fit stage, because the screw would pass through it.
   - Two new parts that bolt to each other: a shared interface (`interfaces`, robot frame). Do not copy its holes, or an `interface` requirement's holes, into a part-stage `holes` requirement: each builder sees them in its part's view (`brief_show --part`, under `interfaces`, already in that part's own frame, with diameters), builds them there, and the fit stage checks that they line up. A copy is a second number for one hole that can drift from the first. A part-stage `holes` requirement is for holes that belong to that part alone (a sensor's own holes, a bearing seat). An interface point gives no hole direction for a hole to the robot: say it in brief.md's frame section ("the four base holes run along z").
   - For anything printed: `bed_fit`, `print_orientation`, `min_wall`, `material`.
   - For anything loaded: the load kinds (`load_hex_bore`, `load_beam`, `load_bolt_bearing`, `load_insert_pullout`, `load_calc`) with the safety factor the user accepted (2 by default for printed parts). Prefer the kinds that measure the part (`load_hex_bore`, `load_beam`, `load_bolt_bearing`). In a `load_calc`, every size of this part must be measured on the built part, so an edit that thins it reaches the calculation. Put each one under `measure` (`references/brief-format.md`, "Sizes in a `load_calc`"): `feature_size` for a feature's extent along a part axis (`{"length_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 0, 1]}}`; nested inputs by path, `section.height_mm`; `free` by default, so a fin's length runs from the hub face to the tip), `hex_engagement` for a hex bore's grip, `hole_depth` and `hole_diameter` at a point on a hole's axis. Name the feature as the part file will (the builder copies feature names from the brief: say "feature `Fin`" in brief.md). For `fin_bending`, `beam` and `section_rectangle`, sizes typed into `inputs` also count as measured when all of them are the free sizes of one feature along its three axes (within 0.05 mm); prefer `measure`, which also says which feature. A size that belongs to another part (a shaft, a screw, a pulley) is fine typed in: add `"sizes_from_brief_ok": true`. Anything else comes back `unknown` with the nearest feature sizes and a fix: add the `measure` it names before freezing.
   - `parameter_drives` for the numbers the team will want to change (tooth count, length), so the Fusion timeline is editable.
   - Style differences the user accepted go in `style.accepted` with a reason; anything else that differs from the robot's style fails the fit stage.
   - **Accepted risks**: a clash or clearance the user decided to build with, in their words, after you named it with its number ("build anyway"), goes in `accepted` (`references/brief-format.md`, "Accepted risk"): `{id, requirement, parts, numbers (as the fit stage reported them), accepted_by: "user", accepted_on, reason (the user's), source}`, and in `brief.md` under "Risks the user accepted". Never write one the user did not accept. It covers those numbers only: if the finding gets worse, the check fails again.
   - A `material` requirement names the same engine material as its part (`bambu_tpu_95a`, not the family `TPU`): the builder copies the requirement's string into the part file, and two names for one material confuse every later stage.
   - Materials are engine material names: printed `bambu_pla_basic`, `bambu_petg_basic`, `bambu_petg_hf`, `bambu_abs`, `bambu_asa`, `bambu_paht_cf`, `bambu_pa6_cf`, `bambu_pc`, `prusament_petg`, `polymaker_polylite_petg` (and others: `physics_describe printed_allowable`); TPU `bambu_tpu_95a`, `bambu_tpu_95a_hf`, `ninjatek_ninjaflex`, `any_95a`; metals `al_6061_t6`.
3. **Validate**: `brief_validate` (`jig brief validate <brief.json>`). Every problem comes back as `{where, problem, fix}`; fix all and validate again until `ok: true`. `by_stage` says how many tests each stage will run; a part with no part-stage test, or a moving part with no clearance test, is a hole in the contract: add one.
4. **Show the user what changed from the plan they saw**, in one short list (or "nothing"). If anything changed that they have not approved, ask again. Never change shape, orientation, material, plate layout, bore type or part count silently.
5. **Check the CAD against the robot.** Name the few CAD dimensions the new part depends on (the hole pattern it mounts to, the shaft it sits on, the nearest clearance: three to five, with their values) and ask the user to confirm them on the real robot, with the plan's "Go?" when you can. Record each in `brief.md` under "Confirmed on the real robot": what they measured, who and when, or **unconfirmed**; never "confirmed" without their answer. Unconfirmed does not block the freeze, but say it again before they print. When the robot has another value, the fit stage still checks against the CAD: ask them to correct Fusion and import again, or mark the part (`snapshot_differs`) and say that the fit check does not cover it.
   List the marks (`snapshot_differs` with the folder alone) and the audit's findings for every part the new one mounts to or passes near: a clash or a mark there is named to the user before the freeze. A focused audit does not repeat a neighbour's mark.
6. **Freeze**: `brief_freeze` with `by: "user"` (`jig brief freeze <brief.json> --by user`). It hashes the brief, keeps a copy in `versions/`, and appends to `brief.lock.json`. From then on `jig check` refuses to run if the brief changes until it is frozen again. A hook refuses a freeze unless the user's last message approves, and nobody edits `*.lock.json` or `versions/`.
7. **Commit the version** (spec 6.3, versioned in git), at once, for every freeze that made a new version (`changed: true`): `uv run --quiet --no-project --python 3.12 <this skill's folder>/scripts/commit_brief.py <brief.json>`. It commits only `brief.json`, `brief.md`, `brief.lock.json` and `versions/`, one commit per version with the message `Jig brief <name>: version <n>`, and leaves the user's other changes, staged or not, as they are. It never pushes, and neither do you. It prints one JSON line: on `committed: true` tell the user the version and the commit; on `committed: false` say its `say` line as it is (not a git repository, the folder is git-ignored, already committed, or git's own error) and go on. Never work around a refusal (no `--no-verify`, no editing `.gitignore`).

## Edits after approval

An edit is a change to the brief, never to a part file alone:

1. Restate the edit and check it with numbers first (`jig-show` skill, "Edits").
2. On the user's yes: change `brief.json` (and `brief.md`), `brief_validate`, then `brief_diff` (`jig brief diff <brief.json>`): it lists the checks and stages the edit reaches.
3. `brief_freeze` again, commit the new version (step 7 above), then rerun the pipeline: `jig check` reruns only what the diff reaches and reuses the rest.

## What the planner must not do

- Write a requirement the planner has not measured or sourced, or loosen a tolerance to make a check pass.
- Freeze before the user's go, or with a change the user has not seen.
- Give the builder anything but the brief folder, the snapshot path and the team config: the brief must stand alone.
