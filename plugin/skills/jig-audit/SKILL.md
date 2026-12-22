---
name: jig-audit
description: "How to run the Jig robot audit on a snapshot and report it honestly: clashes in the saved pose, every joint swept through its range, combined poses, the clearance floor (3 mm, 5 mm preferred) and belt runs, modelling errors (shafts off their bearings, floating parts, duplicate bodies, default materials), drivetrain consistency, FTC size and motor rules, mass, bought parts against their published sizes, and the unknowns the CAD cannot show. Use it when the user asks to audit or check the robot, asks why a mechanism jams, rubs, drags or stalls, or before designing a part near a mechanism; /jig:audit loads it."
---

# The robot audit

The audit finds what the CAD can show and says plainly what it cannot (spec 6.2). Its numbers are measured or sampled by the engine; your job is to run the right part of it and report without claiming more than was measured.

## Running it

- Whole robot: `audit` with the snapshot folder (`jig audit <snapshot> --pictures <dir> --out <report.json>`). On the test robot (100 occurrences, 22 joints) it took 77 s with pictures on a 16 GB laptop, and 194 s when the same robot came from Fusion with its deck and turret cover as meshes; a real robot takes longer, up to the audit's own deadline of 55 minutes (`deadline_s`, default 3300 s). Say so before you start, and offer one mechanism first when the user is waiting. The engine runs one call at a time, so its other tools wait until the audit ends.
- One mechanism: add `focus` (occurrence ids from `snapshot_measure find`, repeat for each) and `checks` (e.g. `interference,motion,clearance,combined,modelling` for a jam). Only findings involving the focus parts come back.
- After a re-import or a small change: `since` with the old snapshot folder (or its report) reruns what changed and everything connected to it (touching parts, on through the robot, and every copy of the same part). On a small robot that can take seconds; on a large one it is most of the robot, so expect nearly as long as a full audit (an estimate, not yet measured) and say so before you start. Findings carried over are marked `carried_over`. Say which were rerun and which carried over. It needs an earlier audit that finished, of the whole robot, with the same checks and floor: from one that was cut off, focused or run with other settings, everything runs again (`incremental.full: true`, with the `reason`; pass that on).
- Options: `floor_mm` (default 3) is the minimum moving clearance; `preferred_mm` (5) makes 3 to 5 mm a note. Use the team's values if `jig-team.json` sets them. `pictures` writes one picture per finding. For a closer look: `view <snapshot> --report <report.json> -o audit.html` puts every finding as a marker in a read-only 3D viewer, and `render --snapshot <dir> --show-hidden --near X,Y,Z,R` draws a finding with hidden parts shown.
- The printed JSON (never over 8,000 bytes) holds `cut_off` (only when the deadline stopped the audit), `internal_error` and `task_errors` (only when a bug in Jig stopped some checks), `about` (what a finding is a statement about), `counts` of the findings by severity, `lines` (how many lines there are to read, by severity), `top` (the ten most serious lines), `more_lines` with how many of those are blockers (and, when there are any, how many of these have a hidden part), the unknowns, `touches` (when there are any), the report path, `time_s` and `time_by_check` (where the time went, slowest first). Every unknown is there as `unknowns` when they fit; otherwise `unknowns_by_kind` has one row for each kind, with a count and one example. Read the full report file (`lines`, `findings`, `unknowns`, `checked`) before you state anything beyond that.
- A line can stand for several findings: `findings` names the first and how many more, and the summary says at how many more places. Repeats are the same two parts left and right, mirrored, or along one shaft. In the report file `lines.findings` has every place of a line (`places`), and `findings` every single pair. A summary may also group like parts itself ("and 3 more like it"): count those as places too. Say how many problems there are (lines) and at how many places, never the pair count as the number of problems. A line about the inside of a bought part (`bought_part`) is a warning: it comes from how the vendor drew the part, unless somebody moved its pieces. Ask if it matters.

## Reading a finding

`{id, check, severity, confidence, parts, names, pose, numbers, limit, hidden_involved, picture, summary}`

- **severity**: `blocker` (a clash in use, a rule broken), `warning` (below the clearance floor, a modelling error, a flexible part that overlaps), `note` (between floor and preferred, information).
- **confidence**: `measured` (exact at that pose), `sampled` (found by sweeping in steps; the step is in `numbers`, e.g. `step_while_touching_deg`; the clash range is real, the deepest point was searched, not proven), `inferred` (from names, materials or part numbers).
- **numbers** are the evidence: overlap depth and volume, clearance, clash range (`clash_from_deg` to `clash_to_deg`), axis offset. Quote them with units.
- **hidden_involved**: a part hidden in the saved view takes part. Say so: hidden parts are still on the robot.
- **approximate**: true when a size in the finding was measured on a part known only as a mesh (a hidden part from Fusion); `approximate_parts` names them and the summary ends with "(Approximate: ...)". A line in `top` carries `approximate: true` even when its summary is cut short. The finding is real, the number is the mesh's: say "about", and never use it as a design dimension or to call a gap at the floor met. A floating part's gap may instead carry `gap_within_mm`, how far off it can be.
- **A turning joint with no limits**: the first part it hits on each side is an ordinary finding (a blocker, for a flexible part a warning), with its depth and range over the whole turn, or with "How deep was not measured": still a clash. A part met only by a few thousandths of a millimetre is a finding too, but does not end the free range. Everything it runs into past those is one `warning` for the joint: from where to where it turns freely, how many more pairs clash and how many may (`inferred`, told from the meshes). Report it as one problem, "the CAD does not say where this joint stops": ask what stops it on the robot and at which angles, and suggest giving the joint those limits in Fusion and importing again. When that warning says "As far as measured", with or without a number of pairs that could not be measured, pass those words and the number on, and do not say that it turns freely: a clash may be hiding on the way. "May clash" is not clear, and clearances past the free range were not measured. The pairs are in the report file under `checked.motion.joints.<joint>.beyond_free_range`. A part you `focus` on, a new part and a part changed since the last audit always have findings of their own over the full turn.
- `checked` says what was actually examined (pairs, poses, joints, steps, time). Use it to say what the audit covered.

## Reading the unknowns

Unknowns are never passes. Kinds you will see: `joint_no_limits` (the real range is unknown: a turning joint with no limits is checked only as far as it turns freely, with `focus` or with a limit at one end through a full turn; a slide is not swept at all (`not_swept`)), `part_box_not_known` (the snapshot was prepared by an older version and some parts' meshes have gaps, so what touches them there may have been missed: say it before the findings, run `snapshot_prepare` on the folder once they agree, and audit again), `pose_not_modelled` (a joint locked at one value: its other positions are not checked, e.g. a deployed intake), `joint_not_movable_alone` (a closed loop, so its motion was not checked; when it names two grounded parts, ask which is really fixed: ungrounding the other in Fusion and importing again lets the joint be checked), `overlapping_pair_not_swept` (a press fit or thread that the joint moves: whether it goes in deeper was not measured), `clashing_pairs_not_swept` (these pairs already overlap as drawn, so their motion was not checked: fix the overlap in the CAD and audit again, and until then never say how deep it gets in motion), `overlap_not_measured` (two parts touch, and whether they also overlap is not known; when it says "if they do, it is by at most x mm", that is a bound to pass on, not a clash and not a pass), `possible_belt` (rare: a real closed band over two axes whose name does not say belt), `note_contradicts_cad` (a team note disagrees with the CAD by a stated amount: ask which is real), `note_not_checked`, `mass_unknown`, `motor_not_identified`, `belt_length_not_checked`, `gear_mesh_not_checked`, `starting_pose_not_named` (the size rule was checked in the saved pose: ask whether that is the starting pose, and once they confirm it, save it with `snapshot_poses set`, `kind` `starting`, and say so), `import_issue` (it may not name the part: `snapshot_verify` lists the mesh-only ones under `approximate`), parts tagged as differing from the robot.

Work the audit did not finish is also an unknown; the `reason` (or the summary) says why, and what helps depends on it:

| The unknown says | Why | What helps |
|---|---|---|
| "not measured: deadline" | the whole audit ran out of time (`cut_off` is set) | the next section |
| "ran past its N s limit" | one pair or sweep was too heavy for `exact_cap_s` (20 s) | rerun with `focus` on those parts and a larger `exact_cap_s` |
| "time budget ... was spent first" | the motion sweeps used up `motion_budget_s` (600 s per worker) | a larger `motion_budget_s`, or `focus` |
| "did not finish: its worker process ended unexpectedly" | the system or somebody ended that process, often for memory | run it again with fewer other programs open, or `focus` on those parts |
| "was stopped by an internal error in Jig" | a bug in Jig, counted in `task_errors` | report it with the error and file it names; that check was not done, and more time does not help |
| "the geometry kernel could not compute" | that shape defeats the geometry library | more time does not help; ask for that spot to be looked at on the robot, or in Fusion |
| "needed more than the audit's 3.5 GB of memory, even run alone" | the audit's fixed memory limit | more time does not help; measure that pair at the poses that matter (`snapshot_measure distance`), and say it was not swept |

## When the audit was cut off

If the reply has `cut_off`, that is the first thing you say, before any finding: "This audit ran out of time after 55 minutes (or: at the 20 seconds you gave it), so it is not complete." Then:

1. **What was not measured, by stage**, with the counts from the report's `checked.deadline.not_measured`, in plain words, and which mechanisms (the `joints` and `names` of the unknowns with the reason "not measured: deadline"):
   - pairs in the saved pose: parts that may touch or overlap as drawn;
   - motion sweeps: clashes while one joint moves (one unknown per joint);
   - clearances: how close parts turning on their own axis come;
   - combined searches: clashes with two joints moved at once;
   - pairs in named poses, gaps of floating parts, parts with several bodies, clash depths (the clash itself is reported, listed as if it were deep: say that its depth is not known);
   - pictures: findings without a picture. Nothing is unmeasured there, although the reply counts them with the rest: leave them out of the list.
2. **The findings it did make**: they stand. The counts are a minimum: say "at least 4 blockers", never "4 blockers". A mechanism with no finding and an unmeasured stage is "not checked", never fine, and "no clash found" may name only stages that finished.
3. **Offer the next run, and let the user pick**: when the deadline was a short one the user chose, the normal audit (say how long); otherwise a longer deadline (`deadline_s` 7200 for two hours; Claude Code ends any one engine call after 3 hours, with no report, so for more than that give the user the `jig audit ... --deadline-s 0` command to run in a terminal); or a narrower audit, which is usually better: `focus` on the mechanism they care about, or `checks` limited to a stage that was cut. `since` does not help here: an audit that was cut off is no base for it and everything runs again. It helps after a change to a robot whose last audit finished.

## Reporting to the user

0. If the reply has `cut_off`: that first, as in "When the audit was cut off". If it has `internal_error`: say it right after, a bug in Jig stopped a large part of a check, so that check is incomplete.
1. One line: what was audited (which parts or the whole robot, which checks, which snapshot), and how long it took.
2. The findings that matter for their question, most serious first, each as: what, where (part names), the number, at what pose, and what it means on the robot. Example: "The six whips on shaft C reach 9.1 mm into the field tiles between 229 and 311 deg of each turn (sampled every 0.8 deg): that drag is load on the motor every revolution."
3. The unknowns that touch their question, as questions when the user can answer them ("The intake's deployed angle is not modelled; what angle does it sit at when it feeds the transfer?").
4. Pictures only when they help a decision (the finding's `picture`).

Rules:

- Never call something "fine", "clear" or "no clash" beyond what `checked` covers. "No clash found at 24 sampled poses of shaft A" is a claim; "it's clear" is not. An unknown is never evidence that something is fine, however many findings came back clean around it.
- **A finding is about the CAD, not yet about the robot** (the reply's `about` says the same). For the few that matter most (about five questions in all, the unknowns only the user can answer among them; never line by line through a long report), ask which it is, in the finding's own words: "is shaft B really 1.5 mm off its bearings on the robot, or only in the CAD?"
  - A real design problem: offer to work on it (`jig-planner`).
  - A modelling mistake: they fix it in Fusion and import again. Say which part and by how much.
  - Already different on the built robot: ask how, then mark the part in their words with `snapshot_differs` (`occurrence`, `reason`, `by`: "user", or the name or role they give). Later audits list it as an unknown and a re-import that names the previous snapshot keeps it. The finding stays in the report with that reason: never drop one silently.
  - They do not know: say what to measure on the robot, and leave it open.
- Never argue that a finding is false because the robot works, or that the robot is faulty because the CAD clashes. Say what the CAD shows and ask what the robot has.
- A `parts` finding is a bought goBILDA or REV part drawn at another size than the vendor publishes (a `warning`, with the published and modelled numbers) or at another mass (a `note`). It says the CAD and the vendor disagree, not which one is on the robot: ask, and until it is settled treat other findings that rest on that part's size (a belt or clearance at a pulley) as uncertain by what that size changes there: a flange drawn 4 mm small across changes a gap beside it by 2 mm. If the published size takes a gap under the floor, say so with both numbers. Never design to either number silently; the vendor's comes with its source from `parts_lookup`. `parts_not_in_library` and `parts_drawn_in_pieces` are unknowns: those parts were not compared, which is not a pass.
- `touches` counts overlaps under 0.005 mm deep: two surfaces drawn in one place. They are not problems; mention them only if asked. A part you `focus` on has no such floor.
- Put findings about the same part together before you report them: a motor over the limit that also floats free may be a leftover in the CAD, not a ninth motor.
- The user answers "I don't know, check the CAD": measure what the CAD can settle (`snapshot_measure axes` on the shaft and both bearings shows which one is out of line), and keep the rest as unknown, with what to measure on the robot.
- A flexible part (TPU, tubing) that overlaps is a warning: the CAD cannot show whether it is meant to deform. Ask or calculate (`physics_run fin_bending`, `elastic_band_force`).
- A team note that contradicts the CAD: say both numbers and ask; never pick one silently.
- Two joints moved together: the audit looks for clashes and for gaps under the floor. It does not list gaps between the floor and the preferred clearance there, and never moves three joints at once; say so when it matters.
- Do not re-measure what the audit measured with your own geometry; do measure what it does not cover (`snapshot_measure`).
