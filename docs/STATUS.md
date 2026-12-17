# Build status

Updated 2026-12-16. This file says what is done, what is in flight, and how to pick it up. `docs/SPEC.md` says what Jig must do; `docs/ARCHITECTURE.md` says how the code is laid out.

## On `main` (tested)

Default test run: 627 tests in about three minutes, and a slow set of about 80 tests (34 minutes). CI runs both on every push (macOS, Linux and Windows for the default run and for the installed wheel; Linux for the slow set).

| Piece | Module | Spec goal | State |
|---|---|---|---|
| Part format, native build, per-feature cache | `jig.part` | G1, G6 | Done. Rebuild after one parameter change 0.03 to 0.6 s |
| Exact measurement | `jig.measure` | G6 | Done |
| Fusion timeline export with self-check | `jig.fusion` | G8 | Done for part documents: 8 example parts match Fusion on volume, box and faces at every feature |
| Robot import from Fusion | `jig.fusion`, `jig.snapshot` | G2 | Done on the sandbox test robot: every part, joint and placement matches; re-import 9.8 s. A real robot (1,971 occurrences, 121 linked documents) was imported with read-only scripts only; hidden parts come across as meshes |
| Snapshot format, lazy loader, overlay | `jig.snapshot` | G2, G9 | Done |
| Synthetic test robot with planted faults | `jig.testrobot` | G3 | Done at revision 2: the clean variant audits to 0 findings and 0 unknowns |
| Audit (nine checks), incremental audit, accepted risks | `jig.audit` | G3 | Done on the test robot: 13 of 13 planted faults found with correct numbers, nothing extra; 990 parts in 38 s. **Does not finish on a real robot** (see known issues) |
| Brief contract, part, fit, style and physics stages, edits | `jig.pipeline` | G5, G6, G7 | Done: nine planted defects caught by the intended stage |
| Physics calculations | `jig.physics` | G4, G6 | Done: 39 calculations, sourced data |
| Pictures, print plate, viewer | `jig.render`, `jig.export`, `jig.viewer` | G7 | Done |
| MCP server | `jig.mcp` | G1, G9 | Done |
| Part format skill and trial | `plugin/skills/jig-part-format`, `bench/format-trial` | | Done: 30 of 30 parts correct first try |
| Plugin: planner skill, builder, fit checker, physics checker, reviewer, five commands, safety hooks | `plugin/` | G4, G5 | Merged. Rehearsed twice on the synthetic robot (`bench/rehearsal/`). Builder tokens (83 to 87k) and "go" to a checked part (about 6 min) miss the spec targets on the build machine; a clean-install measurement is pending. Import and send-to-Fusion commands written, not yet run |
| Exports into the team work folder in `jig-team.json`, with a never-edit list | `jig.fusion` | G8 | Merged, tested offline only. On the build machine `jig-local.json` pins every write to the sandbox |
| Parts library: 129 goBILDA and REV part numbers with sourced dimensions | `jig.parts` | spec 6.1 | Merged. `jig parts lookup` and `jig parts check`; not yet a check inside `jig audit` |
| Packaging, release workflow, user guide, command reference | `engine/`, `scripts/`, `docs/guide/` | G9 | Merged. Install size 692 MB against 1 GB. No release has been tagged |
| Planning benchmark against plain Claude | `bench/g4/` | G4 | Run: Jig ahead on three of four cases, level on the fourth (push-back). G4 as written ("every case") is not met |

## In flight (branches, not merged)

| Branch | Task |
|---|---|
| `claude/integrate-2-bb465a` | Making the audit finish on a real robot: fewer exact-distance calls, a time cap per pair, a denser scale test; parts check inside the audit; one grouped default-material finding |
| `claude/fusion-place-80e626` | In Fusion (sandbox only): test robot rebuilt at revision 2, placing exported parts in a robot copy, the export suite, the timed baseline, the remaining `bench/ftc` cases |
| `claude/agents-d85816` | Plugin follows the engine changes (short `jig check` reply, accepted risks, `jig snapshot measure`, parts lookup) |
| `claude/packaging-fb3e56` | `parts` tools in the MCP server, small `jig.fusion` fixes, verify tolerance for imported parts, guide pages for what is new |

## Not started

- Picture speed and memory on a real robot (10 s per view and 6.3 GB measured).
- The import and send-to-Fusion commands run end to end from the plugin in the sandbox.
- A final check of every spec section against the code.

## Cannot be done from the build machine

- A team printing and mounting a Jig part (spec section 12, real world).
- Another team installing Jig (Milestone 5 exit).
- Measurements on an 8 GB laptop (all numbers so far are from a 16 GB machine).
- The team confirming audit findings against the physical robot.
- Builder tokens and time-to-part on a clean install (needs a signed-in headless Claude; the figures stand as measured on the build machine).

## Known issues

- **The full audit does not finish on a real robot.** 7,883 part pairs need an exact distance, at a mean 16 s each: about 36 CPU-hours against the spec's 2 minutes per 1,000 occurrences. The cheap checks (rules, mass, unknowns, drivetrain) take 40 s.
- Pictures of a real robot take about 10 s per view at 6.3 GB, against 2 s for three views and 4 GB. Preparing its snapshot peaks at 6.1 GB.
- Builder tokens per part (83 to 87k) and "go" to a checked part (about 6 min) miss the spec targets.
- G4: level with plain Claude on one of four benchmark cases.
- The recorded Fusion import in `engine/tests/fusion/recorded/` is from revision 1 of the test robot; the offline round-trip tests build that revision until the sandbox robot is rebuilt.
- Spec wording that measurement contradicts is listed in `docs/spec-errata.md`.
- Old test documents remain in the sandbox project's `export-checks` folder.

## How to resume

1. Review each in-flight branch, then merge to `main` one at a time, running `uv run pytest`, `uv run pytest -m "slow and not fusion"` and `uv run ruff check .` in `engine/` after each.
2. Only one session may use Fusion at a time. Writes go only to the sandbox project named in `jig-local.json` (not in git). Team documents are read with read-only scripts only. Never switch hub with a document open (decision 007).
3. Then: the final spec check.
