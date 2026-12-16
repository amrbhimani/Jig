# Build status

Resumed on 2026-12-16 after a pause. This file says what is done, what is in flight, and how to pick it up. `docs/SPEC.md` says what Jig must do; `docs/ARCHITECTURE.md` says how the code is laid out.

## On `main` (tested)

Default test run: 532 tests in about two and a half minutes, and a slow set of 51 tests. CI runs both on every push (macOS, Linux and Windows for the default run; Linux for the slow set) and is green on all four jobs at commit `e4ff787`.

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
| Plugin: planner skill, builder, fit checker, physics checker, reviewer, five commands, safety hooks | `plugin/` | G4, G5 | Merged. Rehearsed twice on the synthetic robot (`bench/rehearsal/`). Builder tokens (83 to 87k) and "go" to a checked part (about 6 min) miss the spec targets on the build machine; a clean-install measurement is pending. Import and send-to-Fusion commands written, not yet run |
| Exports into the team work folder in `jig-team.json`, with a never-edit list | `jig.fusion` | G8 | Merged, tested offline only. On the build machine `jig-local.json` pins every write to the sandbox |

## In flight (branches, not merged)

| Branch | Task |
|---|---|
| `claude/integrate-2-bb465a` | Audit and pipeline using the new pictures, accepted risks in the brief, clearance floor in combined poses, engine faults found by the rehearsal, clean control robot, spec conformance tests |
| `claude/fusion-import-ca8f8f` | Importing and auditing a real robot with read-only scripts only; a route for hidden parts that changes nothing in the source document |
| `claude/packaging-fb3e56` | Install paths, install-size check, release workflow, user guide, command reference, print-time estimate |
| `claude/agents-d85816` | Clean-install test, reviewer run, the planning benchmark against plain Claude, plugin token cuts |
| `claude/fusion-place-80e626` | Placing exported parts in a robot copy, the export suite and the timed baseline: waits for Fusion |

## Not started

- A machine-readable parts library to compare CAD against published dimensions (spec 6.1).
- Pictures pushed to the user's phone (spec 6.5).
- The remaining `bench/ftc` build cases.
- A final check of every spec section against the code.

## Cannot be done from the build machine

- A team printing and mounting a Jig part (spec section 12, real world).
- Another team installing Jig (Milestone 5 exit).
- Measurements on an 8 GB laptop (all numbers so far are from a 16 GB machine).
- The team confirming audit findings against the physical robot.

## Known issues

- The import's hidden pass changes the open document in memory, which the spec forbids for team documents. It is not used on real robots; a read-only route is being built.
- The three-view picture set takes 2.2 to 3.4 s at scale against the spec's 2 s.
- Spec section 5 quotes "about 15 N" of belt tension at 0.5 percent short. Sourced TPU 95A data gives 1.4 to 5.0 N.
- Fusion's STEP export leaves hidden parts out. The import reads them through a temporary in-memory change that is undone and never saved; the document must then be closed without saving.
- Old test documents remain in the sandbox project's `export-checks` folder.

## How to resume

1. Review each in-flight branch, then merge to `main` one at a time, running `uv run pytest`, `uv run pytest -m "slow and not fusion"` and `uv run ruff check .` in `engine/` after each.
2. Only one session may use Fusion at a time. Writes go only to the sandbox project named in `jig-local.json` (not in git). Team documents are read with read-only scripts only.
3. Then: the benchmark runs, placement in Fusion, and the final spec check.
