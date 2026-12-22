# Spec coverage: sections 5 to 12

One row per requirement sentence of `docs/SPEC.md` sections 5 to 8, one per line of sections 9 to 12. Each row gives where the
sentence is implemented and how it is tested, or says **missing** or **partial**. Checked against
the code on 2026-12-22 (version 0.1.0, not yet tagged). Paths under `src/` and `tests/` are in
`engine/`. Where the spec is out of date, `docs/spec-errata.md` says so and this table links it.

**Status words:**
- **done:** implemented and tested.
- **done, sandbox:** has run in Fusion in the developers' sandbox, not in a team's own project.
- **skill:** the rule is an instruction to an agent. Code does not enforce it. If it is tested,
  it is by a bench run judged by people or by blind model judges.
- **partial**, **missing**, **differs:** see the row.
- **`PENDING (director)`:** waits for a run on the final engine. The older figure beside it says which code it is from.

## Rows that were or are missing, partial or differ

These were the work items; M4, M9 and M11 are still open. The full table follows.

**Everything still open, and why:**

| Open item | Rows | Why |
|---|---|---|
| A part printed and mounted on a real robot | 12 "Real world" | Needs a team, a printer and a robot |
| A second team using Jig | 12 (not a goal of its own) | No outside team has installed it |
| A team confirming the audit's findings on its real robot | M4, G3 | Needs the full audit of a real robot, then the team's check of each finding |
| The full audit of a real robot | M4, section 10 | PENDING (director): the run with this version. The last one, at f39aaa4, did not finish. On 2026-12-21 it ended at its 55 minute deadline with a report; nearly all of the motion is unknown |
| The 8 GB laptop | G9, section 10 | No such machine has been measured; every number is from a 16 GB Mac or a CI runner |
| Every part of the real robot matching Fusion | G2 | 23 of 365 disagree, most by hundredths of a millimetre in centre of mass |
| Jig against the Fusion MCP on every build case | G1 | One of six Fusion builds is done; the rest need Fusion |
| Beating plain Claude on every planning case | G4 | Level on push-back |
| Pictures pushed to the user's phone | M11 | Depends on the client's file tool; cannot be tested here |
| text-to-cad evaluated first | M9 | Never evaluated; decision 010 |
| "Go" to a checked part in 5 minutes | section 10 | Missed: about 6 minutes |
| Builder tokens in a clean install | section 10 | Needs a signed-in headless Claude |
| Three pictures in 2 s, on a large robot | section 10 | Missed: 3.3 to 3.9 s on the real robot |
| Audit time and memory on a large robot | section 10 | PENDING (director): with this version. Missed at f39aaa4: 29.5 minutes for the saved pose's pairs alone; one worker reached 13 GB (fixed since, not run again) |
| Placement in a team's own Fusion project | M12 | Only the sandbox may be written to here |

| # | Spec place | Sentence (short) | Status | What is there, what is not | Decided |
|---|---|---|---|---|---|
| M1 | 6.4 Parallel work | "independent parts build in parallel" | **done** (was: missing) | The pipeline skill starts one builder per part, all at once, then runs the counted part stage once for every part (`plugin/skills/jig-pipeline/SKILL.md`, "Stage 1: build, one builder per part"). Checks also run in parallel (`jig check --workers`). Tested by the hook tests below and by the two-part rehearsal: parallel Sonnet builders, part stage 11/11 on the first loop (`bench/rehearsal/runs/two-part/`, 1db4dd1). | Done (agents session). |
| M2 | 6.4 Parallel work | "Each builder owns one part and cannot change an interface" | **done** (was: partial) | Each builder writes only the one part it owns (its first write claims it) and its own report; a part another running builder owns is refused (`plugin/hooks/jig_guard.py` hooks `files` and `agent-stop`; `plugin/hooks/tests/test_jig_guard.py` `test_each_builder_owns_one_part`, `test_a_part_with_a_running_builder_is_refused_to_a_second`, `test_builder_writes_nothing_else`). No builder can change an interface: interfaces are in the frozen brief, which subagents never edit (hook `files`). Each builder reads only its part's view (`jig brief show --part`). | Done (agents session). |
| M3 | 6.7 | "a rule that matches ... a different count than last build is an error" | **done** (was: partial) | A rule that matches nothing is an error (`selector_no_match`). A count is checked only against a `count:` written in the part file (`selector_count`, `src/jig/part/selectors.py` `check_count`, `tests/part/test_selectors.py`). Nothing compares against the last build's count. | Done without a stored count: the part format already makes every rule carry its count (fillet, chamfer and shell need `count:`; a sketch's `on:` must match exactly one face), so a later build whose rule matches a different number always stops with `selector_count` naming the rule and both numbers, unless `count:` was changed too. Recording last-build counts would add a check that can never fire. Test: `tests/part/test_selectors.py` `test_a_later_build_whose_rule_matches_a_different_number_is_an_error`. |
| M4 | 6.2 | "on a real robot every finding the team checks turns out to be real" | **missing** | Not shown: the team has checked no finding. The one real robot's full audit: PENDING (director), the run with this version. The run at f39aaa4: 2026-12-21, 16 GB Mac, 4 workers, default options, nothing reused from earlier runs: stopped by its own 55 minute deadline after 3,219 s, with a full report marked `cut_off`. It did not finish on this robot. Saved-pose pairs 29.5 min: 7,993 close pairs (4,114 distinct), 235 of the 7,993 not measured; none of the 353 clash depths measured. Motion 756 s: 139 of 6,171 sweeps finished, 6,030 never ran, so motion was not checked. Combined: 6 of 186 searches finished. 378 findings (353 blockers, 18 warnings, 7 notes) and 196 unknowns. A guard paused the run once for 76 s, and one worker that had reached 13 GB was stopped by hand. The ten worst findings were checked by a second method: all ten overlaps are in the CAD, but they are five distinct problems, and nine of the ten involve a hidden part. The team has checked none. The test-robot half is done: `tests/audit/test_testrobot.py` finds all 14 planted faults. | Needs an audit that covers a large robot, then the team's check of each finding. |
| M5 | 7 | "Never ... close the team's own Fusion documents" | **done** (was: differs) | Since 7cef0ee the hidden import pass closes the robot document it opened read-only, without saving. A pass also refuses to start while any open document has unsaved changes (`src/jig/fusion/import_runtime.py`, `guard_runtime.close_doc`; `tests/fusion/test_importer.py`). This was asked for on purpose, but it is an exception to the sentence as written. Either the spec sentence or the behaviour should change. | The spec sentence stands. Done: the hidden pass (it unhides, then rolls back) may run only on a document in the Jig work folder (the sandbox, or the robot copy on a team machine), never on a team's own document; there only the read-only route (hidden parts as meshes) is allowed. The guard did not enforce it before; now `import_runtime.hidden_pass_allowed` checks the document against jig-team.json / jig-local.json in Fusion and refuses, leaving the document open (`tests/fusion/test_importer.py` `test_hidden_pass_refuses_a_document_outside_the_work_folder_and_leaves_it_open`). It closes only a work-folder document it changed, without saving. |
| M6 | 7 | "Ask before any Fusion read or write the user has not already approved" | **done** (was: partial) | Writes, saves, undo and redo ask every time. Reads ask once per document per session, naming the document (from the engine's script or `expect_doc`); a read whose document the hook cannot name asks every time; a refused read is not remembered (`plugin/hooks/jig_guard.py` `fusion_pre`; `plugin/hooks/tests/test_jig_guard.py` `test_read_asks_once_per_document_per_session`, `test_read_of_an_unnamed_document_asks_every_time`, `test_a_refused_read_is_not_remembered`, `test_a_write_still_asks_every_time_after_a_read`, `test_fusion_read_tool`). | Done (agents session). |
| M7 | 7 | "Team data stays private: nothing from the team's files goes to outside services" | **done** (was: partial) | The engine makes no network calls (no HTTP or socket code in `src/jig`). No Jig agent has a web, browser or shell tool (`test_no_jig_agent_has_a_web_tool` reads every agent's `tools` line). While the project holds a snapshot of a real robot, every web fetch, web search and browser action from the main conversation asks first, saying why (hook `web`; `test_web_asks_while_a_real_robot_is_in_the_project`, `test_web_has_no_opinion_with_only_the_test_robot_or_no_project`, `test_web_finds_the_team_configs_snapshot_folder`). The show skill sends pictures only through the session's file tool. It asks rather than refuses: the user can still say yes. | Done (agents session). |
| M8 | 6.4 table, stage 1 and 2 | Builder and fit checker are "mid-tier model" | **done** (was: differs) | `sonnet` for both: the builder at medium effort, 40 turns; the fit checker 25 turns, fresh context (`plugin/agents/builder.md`, `fit-checker.md`; `jig-team.json` `agents.<role>.model` changes them). The physics checker `haiku` and the reviewer `fable` match the spec. The two-part rehearsal ran on these defaults. | Done (agents session). |
| M9 | 6.7, last paragraph | "Before building our own, evaluate text-to-cad" | **missing** | Not evaluated; the engine was built on build123d (`docs/decisions/010-text-to-cad.md`, errata). | Stays: decision 010 and the erratum. |
| M10 | 6.3 | "The brief is frozen once approved and versioned in git" | **done** (was: partial) | Frozen by Jig: `jig brief freeze` keeps a copy per version and a hash in `<brief>.lock.json`, and `jig check` refuses an unapproved edit (`src/jig/pipeline/brief.py` `freeze`, `require_frozen`; `tests/pipeline/test_brief.py`). Versioned in git: after every freeze that makes a new version the brief skill runs `commit_brief.py`, which commits only the brief, its lock and `versions/`, one commit per version (`Jig brief <name>: version <n>`), never pushes, and says plainly when the folder is not a repository or is git-ignored (`plugin/skills/jig-brief/scripts/commit_brief.py`; `plugin/hooks/tests/test_commit_brief.py`). Running it is the skill's instruction, not a hook. Engine side: `jig brief show --part ID --stage fit` gives the fit checker its view (`tests/pipeline/test_brief_show.py`). | Done (agents session). |
| M11 | 6.5 | Pictures are "pushed to the user's phone when they are following remotely" | **partial** | The show skill sends pictures with the session's file-sending tool when it has one (`plugin/skills/jig-show/SKILL.md`). No test; it depends on the client offering such a tool. | Stays partial: it depends on the client's file tool and cannot be tested here. |
| M12 | 6.6, 5 | "Placed in the robot copy ... with a rigid joint", "places them in the robot copy" | **done, sandbox** (was: done, offline) | `src/jig/fusion/place.py`, `place_runtime.py`. **Proven in Fusion, in the sandbox, on 2026-12-20**, twice: by the placement session on its own robot copies, and by the plugin's `/jig:send-to-fusion` (`bench/rehearsal/fusion-runs.md`, "Run B, placement to verify"). In Run B the part went in linked at 0 mm and 0°, was jointed to its shaft and followed it through 90°; three replaced parts were deleted from the copy; Fusion found 0 clashes, as `jig audit` did; a re-import verified the result. In the placement session, with the replaced parts left in, Fusion and `jig audit` both found the same 3 clashes. **Not proven in Fusion, offline tests only:** the refusal to remove a part inside a linked component (`removed_in_linked`) and of an id that is not in the snapshot (`unknown_occurrence`), and the brief's own `remove` list (`tests/fusion/test_place_remove.py`). **Never run in a team's own Fusion project.** | Done (placement and agents sessions). |

## Section 5: what a session looks like

| Sentence | Where | How tested | Status |
|---|---|---|---|
| Loads the robot snapshot, runs the transfer part of the audit | `src/jig/snapshot/loader.py`; `jig audit --near/--focus` (`src/jig/audit/cli.py`) | `tests/snapshot/test_loader.py`, `tests/audit/test_testrobot.py` | done |
| Reports overlaps with their depths ("34 mm into the deck") | `src/jig/audit/checks/motion.py`, `interference.py` | `tests/audit/test_testrobot.py` (fault `whip_through_tiles` and others) | done |
| Asks deadline and what the team can make | `plugin/skills/jig-planner/SKILL.md` | G4 bench (`bench/g4/`) | skill |
| Proposes and argues with numbers (belt tension, torque, clearance) | planner skill plus `jig physics` (39 calcs, `src/jig/physics/`) | `tests/physics/*`; G4 bench | done (calcs), skill (argument) |
| "[sketch]" | `jig render` drawings (`src/jig/render/drawing.py`) | `tests/render/test_render_pictures.py` | done |
| Writes the brief, approved by the user | `plugin/skills/jig-brief/`, `jig brief validate/freeze`; hook needs the user's "go" | `tests/pipeline/test_brief.py`, `plugin/hooks/tests/test_jig_guard.py` | done |
| Builder builds the parts; part checks | `jig build`, `jig check --stage part` (`src/jig/pipeline/partcheck.py`) | `tests/pipeline/test_runs.py`, `tests/part/*` | done |
| Fit check by a separate agent, at sampled poses; closest clearance; holes on the grid | `plugin/agents/fit-checker.md`; `src/jig/pipeline/fit.py`, `style.py` | `tests/pipeline/test_poses_unknowns.py`, `test_style.py` | done |
| Physics check: belt tension, hex shear, fin bending | `src/jig/pipeline/physics_map.py`; `physics/drives.py`, `shafts.py`, `beams.py` | `tests/pipeline/test_physics_map.py`, `tests/physics/*` | done |
| Sends 3 pictures: alone, in the robot, close-up of the tightest spot | `src/jig/pipeline/present.py`, `render/present.py` | `tests/pipeline/test_runs.py` (pictures), `tests/render/test_render_pictures.py` | done |
| "2 plates, about 5 h 40 m of printing" | `jig plate` with a print-time estimate (`src/jig/export/plate.py`) | `tests/export/test_export_plate.py` | done (the estimate is not compared with a slicer) |
| An edit is checked with numbers before it is made | planner skill; `jig brief diff` (`src/jig/pipeline/impact.py`) | `tests/pipeline/test_edits.py` | done (diff), skill (restating) |
| Rebuilds, reruns only affected checks | `src/jig/pipeline/runner.py` (reuse by input hash), `impact.py` | `tests/pipeline/test_edits.py`, `test_runs.py` | done |
| Writes Fusion documents with timelines and user parameters | `jig fusion-script` (`src/jig/fusion/writer.py`, `runtime.py`) | `tests/fusion/test_writer.py`; 23 of 24 suite parts matched in Fusion (`bench/baseline/fusion-suite/`) | done |
| Places them in the robot copy | see M12 | | done, sandbox |
| Compares volume, box and faces with the native build | `runtime.py` self-check; `jig fusion-compare` | `tests/fusion/test_writer.py` | done |

## 6. How it works (overview)

| Sentence | Where | How tested | Status |
|---|---|---|---|
| The engine is a local command-line tool and MCP server | `src/jig/cli.py`, `src/jig/mcp/` (one tool per command) | `tests/mcp/test_tools.py`, `test_stdio.py` | done |
| Agents call it; it returns compact JSON and image files | `jig.core.emit`; MCP returns paths and images | `tests/mcp/test_tools.py` | done |
| Fusion is touched only by the import and export steps, through the Fusion MCP | `src/jig/fusion/` writes scripts; the planner runs them through the Fusion MCP; the hook stops subagents from calling it | `plugin/hooks/tests/test_jig_guard.py` | done |

## 6.1 Robot snapshot

| Sentence | Where | How tested | Status |
|---|---|---|---|
| The import runs inside Fusion: a script read through the Fusion MCP writes a snapshot folder | `jig fusion-import-script` (`src/jig/fusion/importer.py`, `import_runtime.py`); a part document's root bodies import as one part | `tests/fusion/test_importer.py`, `test_part_document.py`; test robot in Fusion (decision 007; Run A of the plugin); one real robot | done |
| Geometry: each unique component once, plus every instance's position | `src/jig/snapshot/models.py`, `store.py`, `prepare.py` | `tests/snapshot/test_models.py`, `test_verify_prepare_cli.py` | done |
| Structure: tree, names, hidden bodies, linked components | `snapshot/models.py` (`hidden`, `linked`) | `tests/snapshot/test_models.py`, `tests/testrobot/test_fusion_hidden_mesh.py` | done |
| Motion: joints with type, axis, value and limits; rigid groups; what moves together; joints without limits flagged | `snapshot/kinematics.py`; `audit/checks/unknowns.py` | `tests/snapshot/test_kinematics.py`; fault `joint_no_limits` | done |
| Physical data: material, mass, Fusion's volume and centre of mass | `snapshot/models.py`; `verify.py` | `tests/snapshot/test_verify_kernel.py` | done |
| Part identity: vendor part numbers from names; library lookup | `snapshot/partnumbers.py`; `jig parts` (`src/jig/parts/`) | `tests/snapshot/test_partnumbers.py`, `tests/parts/test_parts.py` | done |
| Provenance: document, version, save date of every source document | `manifest.json` `documents` (`snapshot/models.py`) | `tests/snapshot/test_models.py`; `jig snapshot info` | done |
| Which robot is current: list robot documents and versions; ask if two | `jig fusion-candidates-script` (`fusion/list_runtime.py`); `plugin/commands/import-robot.md` | `tests/fusion/test_importer.py` (candidates) | done (listing), skill (asking) |
| Check the import: volume, box, faces of every unique part; a mismatch fails that part by name | `jig snapshot verify` (`snapshot/verify.py`); a snapshot with no part geometry is `incomplete`, never ready (`prepare` fails with `no_geometry` and a fix, the loader refuses it) | `tests/snapshot/test_verify_kernel.py`, `test_verify_prepare_cli.py` | done (0.01 to 0.1 % is a kernel-difference note: errata, decision 012) |
| Stay current: re-import fetches only changed components | `fusion-import-script --previous`; `jig fusion-import-changes` matches documents by their Fusion id, so a renamed document is a rename | `tests/fusion/test_importer.py`; Run A re-imported with 0 parts exported and 34 reused | done |
| ... then reruns the audit on what changed and what touches it | `jig audit --since` (`src/jig/audit/incremental.py`) | `tests/audit/test_incremental.py` (same report as a full audit) | done; on a large connected robot it is expected to take nearly as long as a full audit |
| Never edit the source: the import is read-only and asserts the active document | `import_runtime.py` (read-only open, `guard`; the hidden pass only in the work folder) | `tests/fusion/test_importer.py` | done |
| Memory: lazy load; coarse mesh for pictures and the first clash search (box tree); exact geometry only near the work | `snapshot/loader.py`, `bvh.py`, `audit/context.py`; picture meshes `render/lod.py` | `tests/snapshot/test_bvh.py`, `tests/render/test_render_lod.py` | done |
| Target: the whole robot in under 2 GB | load measured on the real robot: 0.39 s, 67 MB | real-robot measurement (not in CI) | done for loading; pictures peak 3.5 GB (section 10) |

## 6.2 Audit

| Sentence | Where | How tested | Status |
|---|---|---|---|
| Ranked findings, each with evidence (numbers, parts, a picture) and a confidence | `src/jig/audit/report.py`, `pictures.py`; the list a person reads, repeats folded, `groups.py` | `tests/audit/test_testrobot.py`, `test_readable.py` | done |
| Static interference, intended contacts excluded by classification | `audit/checks/interference.py`, `contact.py`, `kinds.py`; one rule decides an overlap (`audit/shared.py`, `meshsolid.py`), so the kernel's zero alone is never "no overlap" | `tests/audit/test_contact.py`, `test_testrobot.py`, `test_false_zero.py`, `test_meshsolid.py`, `test_many_faces.py` | done |
| Motion sweeps: each joint through its limits, against all bodies including hidden ones | `audit/checks/motion.py`, `sweep.py`, `reach.py`; a joint with no limits over its free range (`firsthit.py`, decision 015); sweeps the CPU budget does not reach are unknowns (`sweeps_not_run`) | fault `hidden_deck_hit`; `tests/audit/test_free_range.py`, `test_reach.py` | done on the test robot; large robot M4 |
| Combined poses at sampled combinations | `audit/checks/combined.py`, `slices.py`; a search not finished is an unknown | `tests/audit/test_combined_ties.py`, `test_slices.py`, `test_silent_pass.py`; fault `combined_pose_clash` | done on the test robot; large robot M4 |
| Clearance floor (3 mm, 5 mm preferred); both runs of every belt | `audit/checks/clearance.py` | fault `belt_near_channel`; `tests/audit/test_possible_belt.py` | done |
| Modelling errors: off-axis shafts, floating, duplicates, default material | `audit/checks/modelling.py` | faults `shaft_off_bearing`, `floating_part`, `duplicate_body`, `default_material`; `tests/audit/test_default_material.py` | done |
| Drivetrain: belt length vs centres and teeth, gear meshes, two driven shafts on one belt | `audit/checks/drivetrain.py` | `tests/audit/test_bench_arm.py`, `test_possible_belt.py` | done |
| Rules: starting size and extension to hard stops; motor and servo counts against the season's manual | `audit/checks/rules.py`, `audit/rules/ftc-2026-2027.json`; field parts left out (`snapshot/field.py`) | faults `starting_size`, `motor_count`; `tests/testrobot/test_fusion_field.py` | done |
| Mass: total, centre of mass, by subsystem | `audit/checks/mass.py` | `tests/audit/test_bench_arm.py` | done |
| Unknowns: no limits, poses not modelled, parts marked as differing | `audit/checks/unknowns.py` | faults `joint_no_limits`, `pose_not_modelled`, `stale_note` | done |
| Test robot: the audit finds every planted fault | `jig audit score` (`audit/scoring.py`) | `tests/audit/test_testrobot.py` (14 of 14, each fault alone) | done |
| Real robot: every finding the team checks is real | | | **missing** (M4) |
| What the CAD cannot show goes in unknowns, not "passed" | `audit/checks/unknowns.py`; timed-out pairs become unknowns. The fit stage reads them since 2026-12-21: a clearance whose work the audit did not finish is unknown (before, it could pass) | `tests/audit/test_testrobot.py`, `tests/pipeline/test_fit_unmeasured.py` | done |

## 6.3 The conversation and the brief

| Sentence | Where | How tested | Status |
|---|---|---|---|
| The planner is the strongest available model | the main session; the model is the user's choice | | skill |
| It uses the FTC skills and the engine's measure, audit and physics tools | `plugin/skills/jig-planner/SKILL.md`, `ftc-*` skills | G4 bench | skill |
| Measure before stating; mark estimates | planner skill, rule 2 | G4 bench (judged) | skill |
| Argue with physics; disagree once, then follow and record the risk | planner skill | G4 bench "push-back" case (a tie with the plain arm) | skill |
| Ask before building | planner skill | G4 bench | skill |
| Fewest parts; under a week, only printing and owned parts | planner skill | G4 bench "four-days" case | skill |
| Gate: nothing is built until the user says "go" | hook `freeze` needs a "go" in the user's last message | `plugin/hooks/tests/test_jig_guard.py` | done |
| `brief.md`: purpose, every dimension with its source, frame, materials, orientation, mounts, keep-outs, changes | `plugin/skills/jig-brief/references/brief-template.md` | example briefs (`examples/briefs/*/brief.md`) | skill |
| `brief.json`: every requirement has a numeric test and tolerance, kinds as listed | `src/jig/pipeline/brief.py` (all listed kinds); a material requirement must name the engine material | `tests/pipeline/test_brief.py` | done |
| Frozen once approved and versioned in git | `jig brief freeze`; `plugin/skills/jig-brief/scripts/commit_brief.py` | `tests/pipeline/test_brief.py`, `plugin/hooks/tests/test_commit_brief.py` | done (M10) |
| The builder may not change it | hook `files`: subagents never edit a brief | `plugin/hooks/tests/test_jig_guard.py` | done |
| A requirement that cannot be met stops the build and goes back to the planner | runner `back_to_planner`, `stopped` | `tests/pipeline/test_runs.py` | done |

## 6.4 Build and verify pipeline

| Sentence | Where | How tested | Status |
|---|---|---|---|
| Each stage is a separate agent with its own context; stages exchange files | `plugin/agents/*.md`; `run/` files (`pipeline/results.py`) | rehearsals (`bench/rehearsal/`) | done |
| Stage 1 build: builder writes part files, engine builds, part tests pass | `plugin/agents/builder.md`; `jig check --stage part`; `jig brief show --part` | `tests/pipeline/test_runs.py`, `test_brief_show.py` | done |
| Stage 2 fit and style: interference, clearance through named and linked motions, interfaces, tool access, style profile | `src/jig/pipeline/fit.py`, `style.py` | `tests/pipeline/test_poses_unknowns.py`, `test_style.py`, `test_overlay.py`, `test_fit_unmeasured.py`, `test_moving_contacts.py`, `test_not_measured.py`; planted defect `screw_on_big_hole` | done; an unmeasured clearance is unknown, never a pass, since 2026-12-21 (`jig check --audit-deadline-s`). Nor is one that a linkage or an unread part could reach |
| Stage 3 physics: engine computes, small model runs the checklist, strongest model reviews failures and borderline margins (each size measured on the built part where it can be: `feature_size`, typed fin sizes matched to one feature; what cannot be measured stays unknown and says why) | `pipeline/physics_map.py`; `physics-checker.md` (haiku), `reviewer.md` (fable) | `tests/pipeline/test_physics_map.py`, `test_feature_sizes.py`; tenth planted defect (a fin too thin) | done |
| Stage 4 present: short summary with key numbers and pictures | `pipeline/present.py`; `jig check --pictures`; `run/summary.json` keeps every stage run on the frozen brief while its inputs are unchanged | `tests/pipeline/test_runs.py` (`test_summary_keeps_every_stage_run_on_the_frozen_brief`) | done |
| Style profile: grid and pitch, fasteners, wall, materials, mounting, fillet and chamfer habits | `pipeline/style.py` (`extract`, `edge_habits`, `mounting`) | `tests/pipeline/test_style.py` | done |
| Fit checker reports style differences; planner decides | `style.accepted` in the brief | `tests/pipeline/test_style.py`, `test_accepted.py` | done |
| Physics tools: closed-form calcs with stated assumptions, tested | `src/jig/physics/` (39 calcs) | `tests/physics/*` | done |
| Later: linear FEA | after version 1 | | not in scope |
| A failed stage sends the builder one failure with its numbers | `next_failure` in `summary.json`; pipeline skill | `tests/pipeline/test_runs.py` | done |
| After two failed loops on one requirement the pipeline stops | `runner.py` (`failed_loops`) | `tests/pipeline/test_runs.py` | done |
| Every run has a token budget; going over stops and reports | `jig check --tokens-used/--token-budget`; pipeline skill | `tests/pipeline/test_runs.py` | done |
| Checks run in parallel | `jig check --workers` | `tests/pipeline/test_runs.py` | done |
| Independent parts build in parallel | pipeline skill: one builder per part, at once | hook tests; two-part rehearsal (`bench/rehearsal/runs/two-part/`) | done (M1) |
| Shared interfaces: named points with position, orientation, keep-out | `SharedInterface`, `MountPoint` (`pipeline/brief.py`) | `tests/pipeline/test_brief.py` | done |
| Each builder owns one part and cannot change an interface | hooks `files`, `agent-stop` | `plugin/hooks/tests/test_jig_guard.py` | done (M2) |
| The fit check verifies every interface on the combined result | `fit.py` `check_shared_interface` | planted defect `interface_disagrees` (`tests/pipeline/defects.py`, run by `test_runs.py`) | done |

## 6.5 Pictures and edits

| Sentence | Where | How tested | Status |
|---|---|---|---|
| At least three pictures: alone with labels, in place with neighbours, close-up of the tightest spot | `pipeline/present.py`, `render/present.py` (every new part's drawing on the phone sheet; with nothing within the 5 mm search, the close-up shows the nearest moving part, measured out to 50 mm) | `tests/pipeline/test_runs.py`, `tests/render/test_render_robot.py` (`test_sheet_shows_every_new_part`, `test_sheet_layout`) | done |
| Line drawings with labels (H3) | `render/drawing.py`, `labels.py` | `tests/render/test_render_pictures.py` | done |
| Rendered headlessly on the CPU | `render/raster.py` (NumPy rasteriser) | `tests/render/*` | done |
| Sent into the chat | MCP `include_images`; show skill | `tests/mcp/test_tools.py` | done |
| Pushed to the user's phone | | | **partial** (M11) |
| An edit is a change to the brief; restated, checked with numbers, approved; only affected stages rerun | `jig brief diff`, `impact.py`, runner reuse; planner skill | `tests/pipeline/test_edits.py` | done |
| Before and after pictures side by side | `present.py` (`before` for every rebuilt part) | `tests/pipeline/test_edits.py` | done |
| Optional read-only 3D viewer with section planes and click-to-copy labels | `jig view` (`src/jig/viewer/`) | `tests/viewer/test_viewer.py` tests the page's data (meshes, joints, findings); the section slider and click-to-copy are page code that no test runs | done |

## 6.6 Back to Fusion

| Sentence | Where | How tested | Status |
|---|---|---|---|
| The engine writes a Fusion script per part; it runs through the Fusion MCP | `jig fusion-script`; `plugin/commands/send-to-fusion.md` | `tests/fusion/test_writer.py` | done |
| New documents only, in the team's work folder, named as the brief says | `fusion/target.py`, `runtime.py`; an export record beside each script names its document, and placement reads the name Fusion saved it under | `tests/fusion/test_target.py`, `test_place.py` | done |
| Every write script asserts the active document | `runtime.guard`; the hook denies scripts that do not assert it | `tests/fusion/test_target.py`, `plugin/hooks/tests/test_jig_guard.py` | done |
| Never edits the team's documents or a linked component in place | `target.py` never-edit list; the hook denies protected paths that save | same | done |
| Real timeline: user parameters with comments, bound sketch dimensions, plain feature names, same order | `fusion/runtime.py` | `tests/fusion/test_writer.py`; export suite in Fusion | done |
| Placed in the robot copy with a rigid joint, when asked | `fusion/place.py`, `place_runtime.py` | `tests/fusion/test_place.py`, `test_place_remove.py`; Run B in Fusion | **done, sandbox** (M12) |
| Self-check: volume, box, faces; a mismatch names the first diverging feature | `runtime.py` per-feature report; `writer.compare` | `tests/fusion/test_writer.py` | done |
| Unsupported features come across as a STEP body; the report says which | `runtime.fallback`, `fallback_from` | `tests/fusion/test_writer.py`; the suite's loft part in Fusion | done |
| Supported: line, arc, circle, rectangle, slot, polygon, extrude, revolve, cut, hole (simple, counterbore, countersink), fillet, chamfer, shell, linear and circular pattern, mirror, combine | `runtime.py` `do_*`, `add_*` | `tests/fusion/test_writer.py`, `tests/part/test_examples.py` | done |

## 6.7 The engine

| Sentence | Where | How tested | Status |
|---|---|---|---|
| Part format: a declarative feature list, parameters then named features | `src/jig/part/schema.py`, `FORMAT.md` | `tests/part/test_format.py` | done |
| Each feature maps to a Fusion feature | `fusion/runtime.py` | `tests/fusion/test_writer.py` | done |
| Geometry referenced by rule, never by index | `part/selectors.py` | `tests/part/test_selectors.py` | done |
| A rule that matches nothing is an error | `selector_no_match` | `tests/part/test_selectors.py` | done |
| ... or a different count than last build | every rule carries a required count (`part/schema.py`); `selectors.check_count` | `tests/part/test_selectors.py` | done (M3) |
| Deterministic and cached per feature; changing one reruns only what follows | `part/builder.py` cache | `tests/part/test_cache.py` | done |
| Exact measurement: distances, point containment, holes, mass, minimum wall, sections, as JSON | `jig measure` (`src/jig/measure/`) | `tests/measure/test_measure.py`, `test_holes_fast.py` | done |
| Headless rendering on the CPU, no GPU | `render/raster.py` | `tests/render/*` | done |
| Exports: 3MF, STL, STEP, Fusion script | `jig export`, `jig fusion-script` | `tests/export/test_export_formats.py`, `tests/fusion/test_writer.py` | done |
| Stack: Python over OpenCascade through build123d; one-command install | `engine/pyproject.toml`; `uv tool install` | CI on three systems; wheel tests (`scripts/test_wheel.py`) | done |
| Evaluate text-to-cad first | | | **missing** (M9) |

## 6.8 Shipping in Claude Code

| Sentence | Where | How tested | Status |
|---|---|---|---|
| One plugin | `plugin/`, `.claude-plugin/marketplace.json` | `claude plugin validate --strict` (2026-12-16) | done |
| Engine as CLI and MCP server (snapshot, audit, build, check, measure, physics, render, export) | `src/jig/*/cli.py`; `plugin/.mcp.json` | `tests/mcp/test_tools.py` (every command is a tool) | done |
| Skills: FTC skills; brief format, audit procedure, each stage's checklist | `plugin/skills/` (`ftc-*`, `jig-brief`, `jig-audit`, `jig-stage-*`) | `tests/pipeline/test_docs.py` (format copies in step) | done |
| Agents: planner, builder, fit checker, physics checker, reviewer; default tier the user can change | `plugin/agents/` (four agents; the planner is the main session with `jig-planner`); `jig-team.json` `agents` | rehearsals | done |
| Team config: project, work folder, robot documents and copy, never-edit, printer, materials, fit tests, lessons log | `jig-team.json` v2 (`plugin/skills/ftc-cad/references/team-config.md`); `src/jig/fusion/config.py`, `snapshot/team.py` | `tests/fusion/test_target.py`, `tests/audit/test_team_file.py` | done |
| Commands: import robot, audit, new part, show, send to Fusion | `plugin/commands/*.md` | rehearsals | done |

## 7. Safety rules

| Sentence | Where | How tested | Status |
|---|---|---|---|
| Never edit, save or close the team's own documents or a linked component in place | `target.py`, `guard_runtime.py`, `import_runtime.hidden_pass_allowed`, hook | `tests/fusion/test_target.py`, `test_importer.py`, `plugin/hooks/tests/test_jig_guard.py` | done (M5) |
| Write only new documents in the work folder and, on request, the robot copy | `target.py`, `place.py` | `tests/fusion/test_target.py`, `test_place.py` | done |
| Ask before any Fusion read or write not already approved | hook `fusion-pre`: writes ask every time, reads once per document per session | `plugin/hooks/tests/test_jig_guard.py` | done (M6) |
| Never save a Fusion document without approval | hook: a save is "ask", and needs the work-folder guard | `plugin/hooks/tests/test_jig_guard.py` | done |
| Every Fusion script asserts the active document first | hook denies otherwise | `plugin/hooks/tests/test_jig_guard.py` | done |
| Only one Fusion script runs at a time | hook lock (`take_lock`, 90 s); subagents denied | `plugin/hooks/tests/test_jig_guard.py` | done |
| Never change an approved decision silently | brief hash; `jig check` refuses an unapproved edit; `jig brief diff` | `tests/pipeline/test_brief.py`, `test_edits.py` | done |
| A known clash is a blocker until fixed or accepted by name | `accepted` risks in the brief | `tests/pipeline/test_accepted.py` | done |
| Team data stays private | no network code in the engine; no web tools in Jig agents; hook `web` asks while a real robot is in the project | `plugin/hooks/tests/test_jig_guard.py` | done (M7) |

## 8. Version 1 scope

| Item | Where | Status |
|---|---|---|
| Snapshot import with motion and materials | 6.1 rows | done |
| The audit | 6.2 rows | done on the test robot; real robot open (M4) |
| Planner, brief, four-stage pipeline | 6.3, 6.4 rows | done |
| Closed-form physics | `src/jig/physics/` | done |
| Part features of 6.6 | 6.6 rows | done |
| 3MF, STL, STEP export | `jig export` | done |
| Fusion timeline export with parameters, and placement in the robot copy | 6.6 rows | done; placement in the sandbox only (M12) |
| Pictures | 6.5 rows | done |
| Multi-part briefs with shared interfaces | 6.4 rows | done |
| FTC parts library and skills | `src/jig/parts/`, `plugin/skills/ftc-*` | done: `jig parts check`, and the same check inside `jig audit` (`audit/checks/parts.py`; planted fault `parts_mismatch`) |

## 9. Non-goals

Each non-goal was checked against the code. Nothing in the engine or the plugin does any of
these.

| Non-goal | What Jig does instead | Status |
|---|---|---|
| Manual geometry editing | Parts are edited as text (the part file) or by changing the brief; the viewer is read-only (`src/jig/viewer/`) | kept out |
| Writing a geometry kernel | OpenCascade through build123d (`engine/pyproject.toml`) | kept out |
| Freeform surfacing | No spline or surface features; loft comes across as a STEP body in Fusion (`examples/parts/loft-fallback.yaml`) | kept out |
| Sheet metal | none | kept out |
| CAM | none; print plates and 3MF only (`jig plate`, `jig export`) | kept out |
| Real-time collaborative editing | none; files in git | kept out |
| Reading `.f3d` files without Fusion | The import runs inside Fusion (`jig fusion-import-script`) | kept out |
| Full robot dynamics simulation | Closed-form calculations only (`src/jig/physics/`) | kept out |

## 10. Performance and cost targets

**Where these were measured.** The spec's reference machine (8 GB, no discrete GPU) has not been
measured. Unless a row says CI, the numbers come from the build machine, a Mac with 10 cores and
16 GB. "CI" is GitHub's shared 4-worker Linux runner on 2026-12-20, where the tests allow twice
the time target. The
synthetic robots are made by `jig testrobot make --scale`. The tests are in
`tests/test_spec_conformance.py`, one per line, and print their numbers with `pytest -s`. A miss
is recorded as a miss.

| Measure | Target | Measured | Where measured | Status |
|---|---|---|---|---|
| "Go" to a checked part with pictures, typical bracket | under 5 min | About 6 min from "go" (132 s of it writing and freezing the brief); about 4 min from the frozen brief. The engine's share (`jig check` through every stage, with pictures) is 15 to 17 s | Rehearsal on the test robot (`bench/rehearsal/results.md`); engine share: `test_s10_go_to_checked_part_with_pictures_engine_share` | **missed** |
| Builder and checker tokens per typical part | half the Fusion-MCP baseline (about 135k builder tokens), so about 68k or less | Builder 79.7k to 81.1k in the rehearsal harness, whose empty agent alone starts at 49.7k. 24.3k to 33.6k in a narrow stand-in agent. Two builders and both checkers on the two-part brief: 120.8k, stand-in agents | `bench/rehearsal/clean-install.md` | **missed** in the harness; met per part by the builder in the stand-in only; a clean install is not measured |
| Rebuild after one parameter change | under 1 s | 0.026 to 0.35 s on the bracket (warm process), depending on how many features rerun. CI: 0.047 s | `docs/decisions/001-part-format.md`; `test_s10_rebuild_after_one_parameter_change` | **met** |
| Full static audit, 1,000-occurrence robot | under 2 min | PENDING (director): times with this version. Before the speed work, synthetic scale robot: 44 s on 6 workers, 57 s in 1 process; CI: 118 s at 82731c0 (133 s before). Its filler parts sit apart, so it is easier than a real robot. Dense synthetic robot (1,027 occurrences, 4.4 near pairs each): CI 221.1 to 265.7 s, the Mac 158 s; a miss for 0.1.0 (`docs/spec-errata.md`). Real robot (about 2,000 occurrences): pairs of the saved pose 29.5 min on 4 workers, 235 of 7,993 not measured | Scale robot: `docs/decisions/006-audit-sampling-and-contacts.md`, `test_s10_full_static_audit_of_a_1000_occurrence_robot`, `test_s10_static_audit_of_a_dense_1000_occurrence_robot` (fails only past a regression limit). Real robot: `docs/STATUS.md` | **met** on the plain synthetic robot (on CI by 2 s); **missed** on the dense one; **badly missed** on the real robot |
| Motion audit, all joints | under 10 min | PENDING (director): times with this version. Before the speed work, synthetic scale robot: 18 s on 6 workers, 43 s in 1 process; CI: 41 s. Real robot: 139 of 6,171 sweeps finished in 756 s, 6,030 never ran | `docs/decisions/006-...`; `test_s10_motion_audit_all_joints` | **met** on the synthetic robot; **missed** on the real robot |
| Snapshot load | under 10 s | Scale robot about 0.12 s (CI: 0.02 s). Real robot 0.39 s, 67 MB | `docs/modules/snapshot-testrobot.md`; real-robot measurement; `test_s10_snapshot_load` | **met** |
| Peak memory with the whole robot loaded | under 4 GB (whole process) | Scale robot audit 2.1 GB (6 workers), an upper bound from each process's own peak. All processes measured at once (4 workers): on the Mac 2,788 MB, dense robot 3,102 MB, with compressed and swapped memory counted (2026-12-21, code a17fd05); on CI at 7282c21 1,290 MB, dense robot 1,437 MB, by the same count without the library files the workers share. Render 1.5 GB. Real robot: three views 3.5 GB; prepare 2.3 GB (3 workers); audit: one worker 13 GB (2026-12-21), before the limit counted compressed memory and the search that grew was bounded; the whole robot has not been run again | `docs/decisions/006-...`, `docs/modules/render-export.md`, `docs/STATUS.md`; `test_s10_peak_memory_whole_robot_loaded` | **met** on the scale robot and for pictures and prepare on the real robot; **missed** by the real-robot audit. The measure changed on 2026-12-20: `docs/spec-errata.md` |
| Three-view picture set | under 2 s | Test robot 1.7 s; scale robot 2.7 s (with the sheet); real robot 3.3 to 3.9 s on an idle machine | `docs/modules/render-export.md`; `test_s10_three_view_picture_set` | **met** on the test robot; **missed** at scale |
| Install size | under 1 GB including the kernel | With Python: CI, a clean install at 7282c21: Linux 985.5 MB, macOS 907.5 MB, Windows 823.8 MB. By hand on macOS 637 MB, or 692 MB with compiled bytecode | CI, 2026-12-20; `docs/guide/limits.md`; `scripts/install_size.py`; `test_s10_install_size` | **met**, on Linux by 8.2 MB; the heaviest packages are bounded (`docs/decisions/014-install-size.md`) |
| Fusion export of a 20-feature part, with self-check | under 60 s | 21-feature coverage block: 14.5 s inside Fusion, 45.2 s for the whole call, script writing included | In Fusion, `bench/baseline/fusion-suite/` | **met** |

## 11. Model tiers and cost

| Role | Spec tier | Default in the plugin | Status |
|---|---|---|---|
| Planner | strongest | The main session's model (`plugin/skills/jig-planner/`); the user picks it | done |
| Builder | mid-tier, medium effort | `sonnet`, medium effort (`plugin/agents/builder.md`, `jig-team.json` `agents.builder`) | done (M8) |
| Fit checker | mid-tier, fresh context | `sonnet`, fresh context (`fit-checker.md`) | done (M8) |
| Physics checklist | small model | `haiku` (`physics-checker.md`) | done |
| Physics review | strongest, only on failures or near-limit margins | `fable` (`reviewer.md`), started only for failures and borderline margins (`plugin/skills/jig-pipeline/SKILL.md`) | done |

| Cost lever | Where | How tested | Status |
|---|---|---|---|
| Engine tools return short JSON | every command; `jig check` returns a short reply by default (`pipeline/cli.py` `compact`); `jig brief show` gives one part's view | `tests/pipeline/test_pipeline_cli.py`, `tests/pipeline/test_brief_show.py` | done |
| Pictures only when they help | MCP `include_images` is off by default; the builder does not render | `tests/mcp/test_tools.py` | done |
| Checks rerun only where an edit reaches | `pipeline/impact.py`, runner reuse | `tests/pipeline/test_edits.py` | done |
| A token budget per run | `jig check --tokens-used/--token-budget`; pipeline skill | `tests/pipeline/test_runs.py` | done |

## 12. How we know it works

The spec says all of these tests run on every change. The ones that the engine can run do run
in CI, as `tests/test_spec_conformance.py` (the slow set). The ones that need Fusion, an agent
run, a real team robot or the 8 GB machine are skipped there, and each skip names its reason.

| Goal | Test | Pass condition | Result | Status |
|---|---|---|---|---|
| G1 | Benchmark build cases through Jig and through the Fusion MCP | Jig faster and cheaper on every case, no less correct | One case has both arms, with one Fusion run: on the bracket both pass, and Jig is about 2 times faster and 3.5 times cheaper in tokens, export included (`bench/baseline/`). The other five Fusion builds are not done, and most Jig parts there have not been checked in Fusion. Tier 3 (`bench/ftc/tier3/`): 8 of 9 Jig runs correct; its Fusion arm is a dry run only | **not shown** (needs Fusion) |
| G2 | Import the test robot and a real team robot | Every part's volume and box match; joints and limits present; re-import after one change under a minute | Test robot in the sandbox: every part, joint and placement matches; re-import after one part changed 9.8 s; the plugin's own import (Run A) verified 68 checks with 0 mismatches (`test_s12_g2_test_robot_import_matches_fusion`, recorded import). Real robot, `jig snapshot verify` on 2026-12-17 (296 s, 1.3 GB): 365 unique parts checked, 23 disagree with Fusion and 40 more differ only inside decision 012's kernel-difference band (0.01 to 0.1 % in volume, listed as notes). Of the 23: 14 differ only in centre of mass, by 0.01 to 0.1 mm; 5 are very small parts whose volume differs by under 0.07 mm³; 2 are solids the STEP translation broke (invalid in OpenCascade, 2.6 and 2.7 mm³ over); 1 differs by 2 mm³ in volume; 1 in face count. Not counted: 45 hidden parts carried as meshes (approximate) and 106 faces split at a seam by the translation (more faces, same shape). The earlier figure, 53 of 365, came before decision 012 and the verify fixes. The real robot's re-import after one change was not timed | **met** on the test robot; **not met** on the real robot (23 parts) |
| G3 | Test robot with planted faults | All found with correct numbers; on a real robot every finding the team checks is real | 14 of 14 with numbers, nothing extra (`test_s12_g3_planted_faults_all_found_with_numbers`). Real robot: see M4 | **met** on the test robot; real robot **not shown** (M4) |
| G4 | Planning cases against plain Claude with the Fusion MCP | Beats it on every case | Ahead on three of four cases, level on push-back (`bench/g4/`) | **not met** |
| G5, G6 | Briefs with planted defects | Each caught by the right stage | Eleven planted defects, each caught by its stage (`tests/pipeline/defects.py`, `test_runs.py`): 7 at the fit stage, 2 at the part stage, 2 at physics. `test_s12_g5_g6_planted_defects_caught_by_the_right_stage` repeats the spec's own three | **met** |
| G7 | Edit cases | Restated with consequences, only affected checks rerun, before and after pictures | Engine: reruns and before-and-after pictures (`test_s12_g7_edit_cases`, `tests/pipeline/test_edits.py`). Restating is the planner skill's rule; the rehearsals show it | **met** (engine); skill for restating |
| G8 | Export suite, every benchmark part | Volume within 0.01 %, same box and faces, parameters drive features | Scored in Fusion on 2026-12-20: 23 of 24 parts match at every feature and after re-import, and in all 17 of them that have parameters a changed parameter matches a native rebuild. The 24th, a loft, is a STEP fallback by design (6.6), so its parameters cannot drive it. The two-tab clamp was rescored from saved Fusion results after a fix to the native builder (`bench/baseline/fusion-suite/`) | **met**, except the by-design fallback |
| G9 | Measure on an 8 GB machine | Section 10 targets met | Not measured; section 10 above is from the 16 GB machine | **not shown** |
| Real world | A team prints and mounts a Jig part | It fits and works without rework | Not done, and no team outside the builders has installed Jig | **not shown** |
| (all) | All run on every change to skills, agents or engine | | The engine's share runs in CI on every push; at d53365c (2026-12-20) everything passed except the dense robot's 120 s time test, a documented miss. Skills and agents are tested by the plugin's hook tests and `claude plugin validate`, plus bench runs by hand | **partial** |

## 6.8, checked again (2026-12-20)

The 6.8 rows above still hold after the merges of 2026-12-20:
- The plugin's five commands are in `plugin/commands/`.
- The four agents are in `plugin/agents/`.
- The skills include the stage checklists.
- `plugin/.mcp.json` starts the engine pinned to a commit on `main`.
  `docs/guide/releasing.md` moves the pin to the tag when a release is made.
- The team config, `jig-team.json` version 2, has `fits_mm` and `lessons_log`. The planner skill reads the lessons log every time.
