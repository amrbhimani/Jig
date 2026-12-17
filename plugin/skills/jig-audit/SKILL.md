---
name: jig-audit
description: "How to run the Jig robot audit on a snapshot and report it honestly: clashes in the saved pose, every joint swept through its range, combined poses, the clearance floor (3 mm, 5 mm preferred) and belt runs, modelling errors (shafts off their bearings, floating parts, duplicate bodies, default materials), drivetrain consistency, FTC size and motor rules, mass, and the unknowns the CAD cannot show. Use it when the user asks to audit or check the robot, asks why a mechanism jams, rubs, drags or stalls, or before designing a part near a mechanism; /jig:audit loads it."
---

# The robot audit

The audit finds what the CAD can show and says plainly what it cannot (spec 6.2). Its numbers are measured or sampled by the engine; your job is to run the right part of it and report without claiming more than was measured.

## Running it

- Whole robot: `audit` with the snapshot folder (`jig audit <snapshot> --pictures <dir> --out <report.json>`). On the test robot (100 occurrences, 22 joints) it took 77 s with pictures in the dry walk (16 GB laptop); a real robot can take several minutes, so say so before you start.
- One mechanism: add `focus` (occurrence ids from `snapshot_measure find`, repeat for each) and `checks` (e.g. `interference,motion,clearance,combined,modelling` for a jam). Only findings involving the focus parts come back.
- After a re-import or a small change: `since` with the old snapshot folder (or its report) reruns only what changed; findings carried over are marked `carried_over`. Say which were rerun and which carried over.
- Options: `floor_mm` (default 3) is the minimum moving clearance; `preferred_mm` (5) makes 3 to 5 mm a note. Use the team's values if `jig-team.json` sets them. `pictures` writes one picture per finding. Newer engines (not yet rehearsed): `view <snapshot> --report <report.json> -o audit.html` puts every finding as a marker in a read-only 3D viewer, and `render --snapshot <dir> --show-hidden --near X,Y,Z,R` draws a finding with hidden parts shown.
- The printed JSON holds counts by severity, the top 10 findings, every unknown and the report path. Read the full report file (`findings`, `unknowns`, `checked`) before you state anything beyond the top 10.

## Reading a finding

`{id, check, severity, confidence, parts, names, pose, numbers, limit, hidden_involved, picture, summary}`

- **severity**: `blocker` (a clash in use, a rule broken), `warning` (below the clearance floor, a modelling error, a flexible part that overlaps), `note` (between floor and preferred, information).
- **confidence**: `measured` (exact at that pose), `sampled` (found by sweeping in steps; the step is in `numbers`, e.g. `step_while_touching_deg`; the clash range is real, the deepest point was searched, not proven), `inferred` (from names, materials or part numbers).
- **numbers** are the evidence: overlap depth and volume, clearance, clash range (`clash_from_deg` to `clash_to_deg`), axis offset. Quote them with units.
- **hidden_involved**: a part hidden in the saved view takes part. Say so: hidden parts are still on the robot.
- `checked` says what was actually examined (pairs, poses, joints, steps, time). Use it to say what the audit covered.

## Reading the unknowns

Unknowns are never passes. Kinds you will see: `joint_no_limits` (swept a full turn; the real range is unknown), `pose_not_modelled` (a joint locked at one value: its other positions are not checked, e.g. a deployed intake), `note_contradicts_cad` (a team note disagrees with the CAD by a stated amount: ask which is real), `note_not_checked`, `mass_unknown`, `motor_not_identified`, `belt_length_not_checked`, `gear_mesh_not_checked`, `import_issue`, parts tagged as differing from the robot.

## Reporting to the user

1. One line: what was audited (which parts or the whole robot, which checks, which snapshot), and how long it took.
2. The findings that matter for their question, most serious first, each as: what, where (part names), the number, at what pose, and what it means on the robot. Example: "The six whips on shaft C reach 9.1 mm into the field tiles between 229 and 311 deg of each turn (sampled every 0.8 deg): that drag is load on the motor every revolution."
3. The unknowns that touch their question, as questions when the user can answer them ("The intake's deployed angle is not modelled; what angle does it sit at when it feeds the transfer?").
4. Pictures only when they help a decision (the finding's `picture`).

Rules:

- Never call something "fine", "clear" or "no clash" beyond what `checked` covers. "No clash found at 24 sampled poses of shaft A" is a claim; "it's clear" is not.
- A modelling error may be a CAD mistake, not a robot fault (a shaft drawn 1.5 mm off its bearings). Say both possibilities and ask: "is shaft B really 1.5 mm off its bearings on the robot, or only in the CAD?".
- A flexible part (TPU, tubing) that overlaps is a warning: the CAD cannot show whether it is meant to deform. Ask or calculate (`physics_run fin_bending`, `elastic_band_force`).
- A team note that contradicts the CAD: say both numbers and ask; never pick one silently.
- Combined poses report clashes only, not tight clearances between two moving mechanisms; say so when it matters.
- Do not re-measure what the audit measured with your own geometry; do measure what it does not cover (`snapshot_measure`).
