# Build status

Paused on 2026-12-15 at the owner's request. This file says what is done, what was in flight, and how to pick it up. `docs/SPEC.md` says what Jig must do; `docs/ARCHITECTURE.md` says how the code is laid out.

## On `main` (tested)

Default test run: 432 tests in under two minutes, and a slow set of 50 tests; both pass on the build machine (Apple silicon). CI runs both on push (macOS, Linux and Windows for the default run; Linux for the slow set) and is failing on Linux and Windows: see Known issues.

| Piece | Module | Spec goal | State |
|---|---|---|---|
| Part format, native build, per-feature cache | `jig.part` | G1, G6 | Done. Rebuild after one parameter change 0.03 to 0.6 s |
| Exact measurement | `jig.measure` | G6 | Done |
| Fusion timeline export with self-check | `jig.fusion` | G8 | Done for part documents: 8 example parts match Fusion on volume, box and faces at every feature |
| Robot import from Fusion | `jig.fusion`, `jig.snapshot` | G2 | Done on the sandbox test robot: every part, joint and placement matches; re-import 9.8 s |
| Snapshot format, lazy loader, overlay | `jig.snapshot` | G2, G9 | Done |
| Synthetic test robot with planted faults | `jig.testrobot` | G3 | Done; the clean variant still shows two 4.89 mm clearance notes |
| Audit (nine checks) | `jig.audit` | G3 | Done: 13 of 13 planted faults found with correct numbers, nothing extra |
| Brief contract, part, fit, style and physics stages, edits | `jig.pipeline` | G5, G6, G7 | Done: nine planted defects caught by the intended stage |
| Physics calculations | `jig.physics` | G4, G6 | Done: 39 calculations, sourced data |
| Pictures, print plate, viewer | `jig.render`, `jig.export`, `jig.viewer` | G7 | Done |
| MCP server | `jig.mcp` | G1, G9 | Done |
| Part format skill and trial | `plugin/skills/jig-part-format`, `bench/format-trial` | | Done: 30 of 30 parts correct first try |

## In flight when paused (branches, not merged)

Each branch holds a "Work in progress" commit. None is reviewed.

| Branch | Task | What was left |
|---|---|---|
| `claude/agents-d85816` | Planner skill, builder, fit checker, physics checker and reviewer agents, the five commands, plugin wiring, rehearsal of the spec section 5 session | Second rehearsal run (with planted defects) was under way; results table and final report not written |
| `claude/integrate-2-bb465a` | Audit and pipeline using the new pictures, snapshot fields for real robots, `print_orientation`, audit rerun after re-import, truly clean control robot, MCP sequence test, spec conformance tests | Barely started: test robot geometry changes only |
| `claude/packaging-fb3e56` | Install paths, install-size check, release workflow, user guide, generated command reference | Early: packaging metadata and two scripts |
| `claude/fusion-place-80e626` | Placing exported parts in a robot copy with a rigid joint, full export suite, timed baseline against building through the Fusion MCP | Early: placement runtime started |

## Not started

- Importing and auditing the real team robot (the document is chosen; nothing was opened).
- Benchmark runs: the planning cases against plain Claude (G4), and the Fusion baseline (G1).
- A final check of every spec section against the code.

## Cannot be done from the build machine

- A team printing and mounting a Jig part (spec section 12, real world).
- Another team installing Jig (Milestone 5 exit).
- Measurements on an 8 GB laptop (all numbers so far are from a 16 GB machine).
- The team confirming audit findings against the physical robot.

## Known issues

- **CI is not green on Linux and Windows.** The last fully green run was commit `776dde3`. Since the audit was merged, two audit tests fail on Linux and Windows and pass on Apple silicon: `tests/audit/test_testrobot.py::test_faulty_robot` and `test_each_fault_alone[combined_pose_clash]`. The two-joint clash search reports turret angles (`turret_worst_deg`, `turret_clash_from_deg`, `turret_clash_to_deg`) outside the ground-truth tolerance on those systems. The fault is still found; its angle numbers differ by platform. Not yet investigated. The runs on the later commits had not finished when the build was paused.

- Spec section 5 quotes "about 15 N" of belt tension at 0.5 percent short. Sourced TPU 95A data gives 1.4 to 5.0 N.
- Fusion's STEP export leaves hidden parts out. The import reads them through a temporary in-memory change that is undone and never saved; the document must then be closed without saving.
- Old test documents remain in the sandbox project's `export-checks` folder.

## How to resume

1. Review and finish each in-flight branch (start from its last commit and the brief in the table above), then merge to `main` one at a time, running `uv run pytest`, `uv run pytest -m "slow and not fusion"` and `uv run ruff check .` in `engine/` after each.
2. Only one session may use Fusion at a time. Writes go only to the sandbox project named in `jig-local.json` (not in git).
3. Then: the real robot import, the benchmark runs, and the final spec check.
