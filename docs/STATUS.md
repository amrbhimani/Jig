# Build status

Updated 2026-12-17. This file says what is done, what is in flight, and how to pick it up. `docs/SPEC.md` says what Jig must do; `docs/ARCHITECTURE.md` says how the code is laid out.

## On `main` (tested)

Default test run: 698 tests in about three minutes on an idle machine, and a slow set of about 80 tests. CI runs both on every push (macOS, Linux and Windows for the default run and for the installed wheel; Linux for the slow set, in three parts of 7 to 21 minutes).

| Piece | Module | Spec goal | State |
|---|---|---|---|
| Part format, native build, per-feature cache | `jig.part` | G1, G6 | Done. Rebuild after one parameter change 0.03 to 0.6 s |
| Exact measurement | `jig.measure` | G6 | Done |
| Fusion timeline export with self-check | `jig.fusion` | G8 | Done for part documents: 8 example parts match Fusion on volume, box and faces at every feature |
| Robot import from Fusion | `jig.fusion`, `jig.snapshot` | G2 | Done on the sandbox test robot: every part, joint and placement matches; re-import 9.8 s. A real robot (1,971 occurrences, 121 linked documents) was imported with read-only scripts only; hidden parts come across as meshes |
| Snapshot format, lazy loader, overlay | `jig.snapshot` | G2, G9 | Done |
| Synthetic test robot with planted faults | `jig.testrobot` | G3 | Done at revision 2: the clean variant audits to 0 findings and 0 unknowns. Revision 2 is built in the sandbox (20 joints, 100 placements checked) |
| Audit (nine checks), incremental audit, accepted risks | `jig.audit` | G3 | Done on the test robot: 13 of 13 planted faults found with correct numbers, nothing extra; 990 parts in 38 s. On a real robot the contact stage now finishes (staged mesh then exact distance, identical pairs once, a time limit per pair that gives an unknown), but far over the time target (see known issues) |
| Brief contract, part, fit, style and physics stages, edits | `jig.pipeline` | G5, G6, G7 | Done: ten planted defects caught by the intended stage; load_calc sizes measured on the built part (named features, or a fin's typed sizes found on it) |
| Physics calculations | `jig.physics` | G4, G6 | Done: 39 calculations, sourced data |
| Pictures, print plate, viewer | `jig.render`, `jig.export`, `jig.viewer` | G7 | Done. Lighter picture meshes: three views of a real robot in 6.3 s at 2.3 GB (was about 25 s at 5.4 GB) |
| MCP server | `jig.mcp` | G1, G9 | Done |
| Part format skill and trial | `plugin/skills/jig-part-format`, `bench/format-trial` | | Done: 30 of 30 parts correct first try |
| Plugin: planner skill, builder, fit checker, physics checker, reviewer, five commands, safety hooks | `plugin/` | G4, G5 | Merged. Rehearsed twice on the synthetic robot (`bench/rehearsal/`). Builder tokens (83 to 87k) and "go" to a checked part (about 6 min) miss the spec targets on the build machine; a clean-install measurement is pending. Import and send-to-Fusion commands written, not yet run |
| Exports into the team work folder in `jig-team.json`, with a never-edit list | `jig.fusion` | G8 | Merged, tested offline only. On the build machine `jig-local.json` pins every write to the sandbox |
| Parts library: 129 goBILDA and REV part numbers with sourced dimensions | `jig.parts` | spec 6.1 | Merged. `jig parts lookup` and `jig parts check`; not yet a check inside `jig audit` |
| Export suite: 23 parts covering the feature kinds, as Fusion scripts with scoring | `jig.fusion` (`jig fusion-suite-scripts`, `jig fusion-suite-score`) | G8 | Merged, scored offline. Not yet run in Fusion |
| Tier 3 bench cases (sensor tab, push fin, lift cable guide) | `bench/ftc/tier3/` | G1 | Jig arm: 8 of 9 runs give the expected part. The miss passed a fit check it should have failed (being fixed). Fusion arm: dry run only |
| Packaging, release workflow, user guide, command reference | `engine/`, `scripts/`, `docs/guide/` | G9 | Merged. Install size 692 MB against 1 GB. No release has been tagged |
| Planning benchmark against plain Claude | `bench/g4/` | G4 | Run: Jig ahead on three of four cases, level on the fourth (push-back). G4 as written ("every case") is not met |

## In flight (branches, not merged)

| Branch | Task |
|---|---|
| `claude/integrate-2-bb465a` | Audit time and memory on a real robot (overlap stage, timed-out pairs, motion checks), a denser scale test, the fit-stage hole check, the parts check inside the audit |
| `claude/packaging-fb3e56` | Picture speed and memory on a real robot down to the spec targets; lighter snapshot preparation |
| `claude/agents-d85816` | Builder tokens per part; the G4 verdict wording |
| `claude/fusion-place-80e626` | Waiting for Fusion: import of revision 2 and its recording, robot copy and placement, the export suite in Fusion, the timed baseline, tier 3 Fusion arm |

## Not started

- The import and send-to-Fusion commands run end to end from the plugin in the sandbox (needs Fusion).
- A final check of every spec section against the code.

## Cannot be done from the build machine

- A team printing and mounting a Jig part (spec section 12, real world).
- Another team installing Jig (Milestone 5 exit).
- Measurements on an 8 GB laptop (all numbers so far are from a 16 GB machine).
- The team confirming audit findings against the physical robot.
- Builder tokens and time-to-part on a clean install (needs a signed-in headless Claude; the figures stand as measured on the build machine).

## Known issues

- **The audit is too slow on a real robot.** The contact and overlap stage takes 48 minutes on six workers (was an estimated 36 CPU-hours) against the spec's 2 minutes per 1,000 occurrences, leaves 417 pairs unknown at the 20 s limit, and peaked at 6.0 GB. The cheap checks (rules, mass, unknowns, drivetrain) take 40 s.
- **Fusion write work is paused.** Fusion shows a crash-recovery notice for old recovery files and blocks scripts until a person closes it (decision 007).
- Three pictures of a real robot take 6.3 s against 2 s. Preparing its snapshot peaks at 6.1 GB against 4 GB.
- Builder tokens per part (83 to 87k) and "go" to a checked part (about 6 min) miss the spec targets.
- G4: level with plain Claude on one of four benchmark cases.
- The recorded Fusion import in `engine/tests/fusion/recorded/` is from revision 1 of the test robot; the offline round-trip tests build that revision until the sandbox robot is rebuilt.
- Spec wording that measurement contradicts is listed in `docs/spec-errata.md`.
- Old test documents remain in the sandbox project's `export-checks` folder.

## How to resume

1. Review each in-flight branch, then merge to `main` one at a time, running `uv run pytest` and `uv run ruff check .` in `engine/` after each. CI runs the slow set in three parts; a new push cancels a running CI, so wait for it.
2. Only one session may use Fusion at a time. Writes go only to the sandbox project named in `jig-local.json` (not in git). Team documents are read with read-only scripts only. Never switch hub with a document open (decision 007).
3. Then: the final spec check.
