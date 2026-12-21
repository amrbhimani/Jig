# Build status

Updated 2026-12-17 for version 0.1.0, which is not yet tagged. This page says:
- what works;
- what was measured, and where;
- what is not verified;
- what still needs Fusion.

`docs/SPEC.md` says what Jig must do. `docs/spec-coverage.md` maps sections 5 to 12 of the spec to the code and its tests. `docs/ARCHITECTURE.md` describes the code's layout.

The finish line for 0.1.0 is that every part of Jig works end to end. The spec's speed and memory targets are not blockers for 0.1.0; where they are missed, this page says so.

## Tests

| Run | Result | Where it runs |
|---|---|---|
| Default set | 753 tests: 743 passed, 10 skipped, in about 6 minutes on one Mac | CI on every push, on macOS, Linux and Windows |
| Installed wheel | Default set: 711 passed, plus smoke checks of every data file | macOS by hand (`scripts/test_wheel.py`); the release workflow repeats it on all three systems |
| Slow set | About 80 tests | CI, Linux, in three parts |
| Fusion tests | Run against a fake of the Fusion API | CI |

The wheel run is older than the default run (711 against 719 on that day); the default set has grown since. Installing from GitHub (`uv tool install git+…`) and starting the plugin's pinned MCP server both work: 46 tools.

## What works (0.1.0)

| Piece | Module | State |
|---|---|---|
| Part format, native build, per-feature cache | `jig.part` | Done. Rebuild after one parameter change: 0.03 to 0.6 s |
| Exact measurement | `jig.measure` | Done |
| Briefs: validate, approve (freeze), diff | `jig.pipeline` | Done. A one-part view, `jig brief show --part ID --stage part/fit/physics`, is in the builder's and checkers' instructions |
| Checks: part, fit and style, physics, pictures; edits rerun only what changed | `jig.pipeline` | Done. Ten planted defects are each caught by the intended stage; the sizes a load calculation needs are measured on the built part. `run/summary.json` keeps every stage run on the frozen brief while its inputs are unchanged |
| Physics | `jig.physics` | Done: 39 calculations, all on sourced data |
| Audit (nine checks), incremental audit, accepted risks | `jig.audit` | Done on the test robot: 13 of 13 planted faults found with the right numbers, and nothing extra |
| Snapshot format, preparation, verification, lazy loading | `jig.snapshot` | Done. Preparation runs in worker processes. Picture meshes are written at three levels of detail. A snapshot with no part geometry is `incomplete`, never ready, and says how to fix it |
| Test robot with planted faults (revision 2) | `jig.testrobot` | Done. The clean variant audits to 0 findings and 0 unknowns |
| Pictures, drawings, print plate with time estimate, 3D viewer | `jig.render`, `jig.export`, `jig.viewer` | Done. The phone sheet has every new part's drawing; with nothing near the new parts, the clearance check names the nearest moving part and the close-up shows it |
| Export: STEP, STL, 3MF | `jig.export` | Done |
| Fusion scripts: part with timeline and self-check, robot import, placement in the robot copy | `jig.fusion` | Writing the scripts: done and tested offline. Each export writes a record of its document name, which placement reads. In Fusion: see below |
| MCP server (one tool per command) and `jig doctor` | `jig.mcp`, `jig.doctor` | Done |
| Parts library: 129 goBILDA and REV parts, with sourced dimensions | `jig.parts` | Done. Not yet a check inside `jig audit` |
| Plugin: planner skill, builder, fit checker, physics checker, reviewer, five commands, safety hooks | `plugin/` | One builder per part, in parallel (each owns its part; hook-enforced); builder and fit checker on Sonnet. Fusion reads ask once per document, writes every time; web tools ask while a real robot is in the project; each brief version is committed to git. Rehearsed on the test robot: the two-part brief passed every stage on the first loop, 120,783 agent tokens (`bench/rehearsal/`). A dry walk of the five commands is done offline |
| Packaging and release workflow | `engine/`, `scripts/`, `.github/workflows/release.yml` | The wheel and sdist build. The wheel was installed in a clean environment and passed its tests. No release has been tagged, and nothing is published |

## What was measured

All numbers come from one Mac with 10 cores and 16 GB of memory. No 8 GB machine has been measured.

| What | Measured | Spec target |
|---|---|---|
| Install size | 692 MB | under 1 GB: **met** |
| Test robot (100 occurrences): full audit | 38 to 49 s, about 1.2 GB | |
| Test robot: `jig check` through every stage | 15 to 17 s | |
| Test robot: an edit that changes one load | one check of 22 rerun, in 2.7 s | |
| One real robot (about 2,000 occurrences, imported with read-only scripts): snapshot load | 0.39 s, 67 MB | under 10 s: **met** |
| Real robot: `jig snapshot verify` against Fusion's numbers | 296 s, 1.3 GB. 365 unique parts: 23 disagree (14 only in centre of mass, by 0.01 to 0.1 mm; 2 broken by the STEP translation), 40 more only inside the kernel-difference band (decision 012) | every part matches (G2): **not met** |
| Real robot: three standard pictures | 3.3 to 3.9 s on an idle machine, peak 3.5 GB (was 20 to 27 s at 5.4 GB) | 2 s: **missed** |
| Real robot: preparing the snapshot | about 4 minutes with 3 workers, peak 2.3 GB (was 7 to 10 minutes at 4 to 6 GB) | |
| Real robot: audit, quick checks (rules, mass, drivetrain, unknowns) | 40 s, 0.67 GB | |
| Real robot: audit, contact and overlap stage | 48 minutes on six workers; 417 pairs left unknown at the 20 s limit; peak 6.0 GB | 2 minutes per 1,000 occurrences: **badly missed** |
| Builder tokens per part | 80 to 81k in the rehearsal harness; 31k and 34k in a narrow stand-in agent | about 34k: met in the stand-in only. A clean install has not been measured |
| From "go" to a checked part with pictures | about 6 minutes (about 4 from the frozen brief) | under 5 minutes: **missed** |
| Planning benchmark against plain Claude (G4) | Jig ahead on three of four cases, level on push-back | "every case": **not met** |
| Part-format trial | 30 of 30 parts correct first try | |

## Not verified

- **Printing:** no part designed with Jig has been printed and mounted on a real robot.
- **Other teams:** no team outside the builders has installed Jig. No real robot's audit findings have been checked against the physical robot.
- **Real robot:** one has been imported, prepared, verified and drawn. Its full audit has not finished.
- **Other systems:** the guide's install steps were run on one Mac only. Windows and Linux are covered by CI.
- **Release:** the release workflow has never run, because no tag has been pushed.
- **Builder tokens:** not measured in a clean Claude Code install. That needs a signed-in headless Claude.

## Needs Fusion (not yet run in Fusion)

- **Plugin commands:** `/jig:import-robot` and `/jig:send-to-fusion` run end to end in the sandbox. The steps are written and checked against the hook offline.
- **Robot copy:** placing parts in the robot copy with a rigid joint. The writer and its expectations are tested against the fake Fusion.
- **Export suite:** 23 parts, covering the feature kinds, scored in Fusion. So far it has been scored offline only.
- **Benchmarks:** the timed baseline and the tier 3 Fusion arm.
- **Test robot revision 2:** its import is not yet recorded. The offline round-trip tests use revision 1's recording.

Already done in Fusion:
- 8 example parts match Fusion on volume, box and faces at every feature;
- the sandbox test robot was imported and re-imported, with every part, joint and placement matching;
- one real robot was imported with read-only scripts.

## Known issues

- **Audit on a large robot:** the audit is far too slow on a real robot (see the measurements above).
- **Fusion work is paused:** Fusion's crash-recovery notice blocks every script until a person closes it (decision 007).
- **Fit-stage interface check:** one tier 3 run put its screws in 14 mm clearance holes, and the fit-stage interface check passed it.
- **Spec wording:** where measurement contradicts the spec's wording, `docs/spec-errata.md` lists it. `docs/spec-coverage.md` lists the requirements that are missing or partial and who has each.

## How to work on it

1. Merge branches into `main` one at a time. After each merge, run `uv run pytest` and `uv run ruff check src tests` in `engine/`, and run `scripts/check_private.py`.
2. Only one session may use Fusion at a time. Writes go only to the sandbox project named in `jig-local.json`, which is not in git. Team documents are read with read-only scripts only.
3. On a 16 GB machine, run one heavy job at a time (real-robot prepare, render or audit), with at most 4 workers.
4. To release, follow `docs/guide/releasing.md`.
