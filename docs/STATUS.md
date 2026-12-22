# Build status

Updated 2026-12-22 for version 0.1.0. This page says:
- what works;
- what was measured, and where;
- what is not verified;
- what has run in Fusion, and what still needs it.

`docs/SPEC.md` says what Jig must do. `docs/spec-coverage.md` maps sections 5 to 12 of the spec to the code and its tests. `docs/ARCHITECTURE.md` describes the code's layout.

The finish line for 0.1.0 is that every part of Jig works end to end. The spec's speed and memory targets are not blockers for 0.1.0; where they are missed, this page says so.

## Tests

| Run | Result | Where it runs |
|---|---|---|
| Default set | 1,433 passed, 10 skipped on Linux; 1,431 and 12 on Windows (CI at 05bddd8, 2026-12-22) | CI on every push, on macOS, Linux and Windows |
| Installed wheel | 1,434 passed, 10 skipped, in 16 minutes, plus 11 smoke checks of the data files, all passed (05bddd8 with the release edits, 2026-12-22) | The whole set by hand on macOS (`scripts/test_wheel.py`); the release workflow does it on all three systems, for a release branch and for a tag. First run for the branch, 2026-12-22 (effac21): Linux and macOS 1,434 passed, 10 skipped; Windows 1,431 passed, 12 skipped, 1 failed on line ends, fixed since. CI runs the smoke checks on all three on every push |
| Slow set | 128 tests, all passed (CI at 05bddd8, 2026-12-22) | CI, Linux, in seven parts |
| Fusion tests | Run against a fake of the Fusion API | CI |

Installing from GitHub (`uv tool install git+…`) and starting the plugin's pinned MCP server both work. The install check builds a part, because a server lists all its tools even when the geometry kernel cannot load (`bench/rehearsal/pin-check.py`).

build123d is held below 0.15. That release replaced the OpenCascade binding Jig imports (`OCP`), so a fresh install failed every part build.

## What works (0.1.0)

| Piece | Module | State |
|---|---|---|
| Part format, native build, per-feature cache | `jig.part` | Done. Rebuild after one parameter change: 0.03 to 0.6 s |
| Exact measurement | `jig.measure` | Done |
| Briefs: validate, approve (freeze), diff | `jig.pipeline` | Done. A one-part view, `jig brief show --part ID --stage part/fit/physics`, is in the builder's and checkers' instructions. A material requirement names the engine material (`bambu_petg_basic`, not `PETG`); a part's `replaces` names the robot parts it takes the place of |
| Checks: part, fit and style, physics, pictures; edits rerun only what changed | `jig.pipeline` | Done. The fit check says what it could not settle: linkages, locked joints, robot parts the import could not read, parts marked as different, and a new part that touches a moving one. Eleven planted defects are each caught by the intended stage, the newest a screw hole lined up with a larger hole that the screw would fall through; the sizes a load calculation needs are measured on the built part. `run/summary.json` keeps every stage run on the frozen brief while its inputs are unchanged |
| Physics | `jig.physics` | Done: 39 calculations, all on sourced data |
| Audit (nine checks), incremental audit, accepted risks | `jig.audit` | Done on the test robot: 14 of 14 planted faults found with the right numbers, and nothing extra. One rule decides whether two parts overlap: the geometry kernel first, then the parts' closed meshes, then a small move (`audit/shared.py`). What cannot be told is an unknown. A joint with no limits is checked over its free range (decision 015). The reply has the ten most serious lines, with repeats folded; the report file has every finding. The whole audit has a deadline and a 3.5 GB memory limit, both checked while it runs. The memory limit covers worker processes only |
| Snapshot format, preparation, verification, lazy loading | `jig.snapshot` | Done. Preparation runs in worker processes. Picture meshes are written at three levels of detail. A snapshot with no part geometry is `incomplete`, never ready, and says how to fix it. One made by a newer Jig is refused by name. Field parts (floor tiles) are proposed at prepare, confirmed by the user, and left out of the robot's size, mass and rules. A folder can be prepared again while its snapshot is loaded, on Windows too |
| Test robot with planted faults (revision 3, 14 faults) | `jig.testrobot` | Done. The clean variant audits to 0 findings and 0 unknowns |
| Pictures, drawings, print plate with time estimate, 3D viewer | `jig.render`, `jig.export`, `jig.viewer` | Done. The phone sheet has every new part's drawing; with nothing near the new parts, the clearance check names the nearest moving part and the close-up shows it |
| Export: STEP, STL, 3MF | `jig.export` | Done |
| Fusion scripts: part with timeline and self-check, robot import, placement in the robot copy | `jig.fusion` | Done, and run in Fusion in the sandbox (below). Each export writes a record of its document name, which placement reads. Placement deletes from the copy what the new part replaces. A renamed robot document is reported as a rename, not a new robot. A part document's own bodies import as one part |
| MCP server (one tool per command) and `jig doctor` | `jig.mcp`, `jig.doctor` | Done |
| Parts library: 132 goBILDA and REV parts, with sourced dimensions | `jig.parts` | Done, as `jig parts check` and inside `jig audit`: a bought part drawn at another size or mass than published is a warning; a number the library does not have is an unknown |
| Plugin: planner skill, builder, fit checker, physics checker, reviewer, five commands, safety hooks | `plugin/` | One builder per part, in parallel (each owns its part; hook-enforced); builder and fit checker on Sonnet. Fusion reads ask once per document, writes every time; web tools ask while a real robot is in the project; each brief version is committed to git. Rehearsed on the test robot: the two-part brief passed every stage on the first loop, 120,783 agent tokens (`bench/rehearsal/`). `/jig:import-robot` and `/jig:send-to-fusion` have run end to end in Fusion, in the sandbox |
| Packaging and release workflow | `engine/`, `scripts/`, `.github/workflows/release.yml` | The wheel and sdist build. The wheel was installed in a clean environment and passed its tests. Version 0.1.0 is released on GitHub as `v0.1.0` |

## What was measured

Numbers come from one Mac with 10 cores and 16 GB of memory, unless a line says CI. No 8 GB machine has been measured.

| What | Measured | Spec target |
|---|---|---|
| Install size, with Python | 637 MB, or 692 MB with compiled bytecode, by hand on macOS. On CI, a clean install (7282c21): Linux 985.5 MB, macOS 907.5 MB, Windows 823.8 MB | under 1 GB: **met**, on Linux by only 14.5 MB |
| Test robot (100 occurrences, revision 3): full audit | 55 s with pictures, 38 s without (05bddd8, 2026-12-22, 16 GB Mac, 4 workers, each measured twice). Memory about 2.4 GB in all processes on 2026-12-20, not measured again | |
| The test robot imported from Fusion on 2026-12-17, an earlier revision: full audit | 71 s with pictures, 49 s without (05bddd8, 2026-12-22, 16 GB Mac, 4 workers, measured once). Its two hidden parts come across as meshes, measured on their triangles and marked approximate (was 1,048 s with pictures) | |
| Test robot: `jig check` through every stage | 15 to 17 s | |
| Test robot: an edit that changes one load | one check of 22 rerun, in 2.7 s | |
| One real robot (about 2,000 occurrences, imported with read-only scripts): snapshot load | 0.39 s, 67 MB | under 10 s: **met** |
| Real robot: `jig snapshot verify` against Fusion's numbers | 296 s, 1.3 GB. 365 unique parts: 23 disagree (14 only in centre of mass, by 0.01 to 0.1 mm; 2 broken by the STEP translation), 40 more only inside the kernel-difference band (decision 012) | every part matches (G2): **not met** |
| Real robot: three standard pictures | 3.3 to 3.9 s on an idle machine, peak 3.5 GB (was 20 to 27 s at 5.4 GB) | 2 s: **missed** |
| Real robot: preparing the snapshot | From format 1.0, 2026-12-22, 16 GB Mac: 107 s, peak 2,025 MB. On 2026-12-16: about 4 minutes with 3 workers, peak 2.3 GB | |
| Real robot: audit, quick checks (rules, mass, drivetrain, unknowns) | 40 s, 0.67 GB | |
| Real robot: audit, contacts and overlaps of the saved pose | 16.5 minutes (contacts 133 s, overlaps 857 s), and 261 s for the clash depths; 256 pairs whose overlap was not measured (6 workers, 2f2c585). At f39aaa4: 29.5 minutes on 4 workers | 2 minutes per 1,000 occurrences: **badly missed** |
| Real robot (1,971 occurrences): full audit, `--deadline-s 7200` | 3,546 s (59 minutes): finished by itself, no sweep left out for want of time (05bddd8, 2026-12-22, 16 GB Mac, 6 workers). 589 findings, 154 lines of unknowns; the team has checked none. 10 sweeps of touching parts ran into their own 200 s limit, and in 5 more the kernel failed in part of the sweep: all unknowns | static 2 minutes per 1,000 occurrences, motion 10 minutes: **missed** |
| Real robot: full audit, default deadline of 55 minutes | 3,029 s (50.5 minutes), marked `cut_off`: 2f2c585 (its audit is that of 0.1.0 on this robot), 2026-12-22, 16 GB Mac, 6 workers, default options, nothing else running. 26 motion sweeps not measured, all but one of parts that touch already; 236 at fc7b444. All five joints with no limits have a complete free range. Five clashes, up to 9.5 mm deep, are among what was not measured; the longer run finds all five, with the depths an earlier version gave. Interference 1,312 s, modelling 227 s, motion 1,408 s, clearance 8 s, two joints together 30 s. 588 findings and 151 lines of unknowns; the team has checked none. The run at f39aaa4, 4 workers, stopped after 3,219 s with 139 of 6,171 sweeps finished. The ten worst findings of that run were checked by a second method: all ten overlaps are in the CAD, but they are five distinct problems, and nine of the ten involve a hidden part | static 2 minutes per 1,000 occurrences, motion 10 minutes: **missed** |
| Real robot: full audit, memory | Peak 3,491 MB in all processes, no growth of swap, lowest free memory 48 % (same run). At f39aaa4 one worker had reached 13 GB: the limit did not count memory macOS had compressed, and one search listed 159 million triangle pairs at once. Both are fixed | 4 GB: **met** |
| Dense synthetic robot (1,027 occurrences), 4 workers | Static audit 137 s, every pair measured; peak 1,776 MB, all processes at one time (05bddd8, 2026-12-22, 16 GB Mac, 4 workers, measured once). On CI's Linux machines, which differ from run to run: 209 s; peak 1,408 MB, which leaves out the library files the workers share (same commit). Before the speed work: 158 s on the Mac, 221.1 to 265.7 s on CI | 120 s: **missed** for 0.1.0 (`docs/spec-errata.md`); 4 GB: **met** |
| Plain synthetic robot (990 parts), 4 workers | Static audit 80 s, motion 28 s; peak 1,811 MB, all processes at one time (05bddd8, 2026-12-22, 16 GB Mac, 4 workers, measured twice). On CI's Linux machines, which differ from run to run: 128 s and 45 s, peak 1,274 MB (same commit); 126 and 183 s in the two runs before. Side by side on one such machine it is about 5 % faster than before the speed work (e8fa3be) | 120 s: **met** on the Mac, **missed** on CI by 8 s; 10 minutes and 4 GB: **met** |
| Builder tokens per part | 80 to 81k in the rehearsal harness; 24k to 34k in a narrow stand-in agent | about 34k: met in the stand-in only. A clean install has not been measured |
| Fusion export with self-check, 21-feature part | 14.5 s inside Fusion, 45.2 s for the whole call | under 60 s: **met** |
| From "go" to a checked part with pictures | about 6 minutes (about 4 from the frozen brief) | under 5 minutes: **missed** |
| Planning benchmark against plain Claude (G4) | Jig ahead on three of four cases, level on push-back | "every case": **not met** |
| Part-format trial | 30 of 30 parts correct first try | |

## Not verified

- **A whole design conversation:** nobody has been through one with a real user, from the first question to a part in Fusion. Stand-in agents have tried steps of this version: the install check, `/jig:import-robot` and the audit (`bench/rehearsal/walk-2026-12-20.md`), then the audit's report, the brief up to the freeze and the fit report, read from saved results (`bench/rehearsal/reader-walk-2026-12-22.md`). The builders, `/jig:show` and `/jig:send-to-fusion` have not been walked with it.
- **Grounded parts inside an assembly:** Jig takes a part grounded inside an assembly to move with that assembly; only parts grounded at the top level are one fixed body. Autodesk's page on `isGrounded` does not say relative to what a part is pinned, so this is not confirmed. To check once in Fusion: a grounded part inside a turning assembly, and the newer ground-to-parent setting.
- **Printing:** no part designed with Jig has been printed and mounted on a real robot.
- **Other teams:** no team outside the builders has installed Jig. No real robot's audit findings have been checked against the physical robot.
- **Real robot:** one has been imported, prepared, verified and drawn. Its full audit did not finish within the deadline when last run (above).
- **A team's own Fusion project:** exports and placement have run only in the developers' sandbox.
- **Other systems:** the guide's install steps were run on one Mac only. Windows and Linux are covered by CI.
- **8 GB laptop:** nothing has been measured on one.
- **Builder tokens:** not measured in a clean Claude Code install. That needs a signed-in headless Claude.

## What has run in Fusion

All of it in the sandbox, except the read-only import of one real robot.

- **Export suite (2026-12-20):** 24 parts, each exported, changed by one parameter where it has parameters, and re-imported. 23 pass at every feature. The other, a loft, comes across as a STEP body by design. One of the 23, the two-tab clamp, failed at first on a face count; after a fix in Jig's own builder it was rescored from the saved Fusion results, not exported again (`bench/baseline/fusion-suite/`).
- **`/jig:import-robot` (Run A, 2026-12-17):** the test robot imported read-only, verified with 0 mismatches, closed unmodified.
- **`/jig:send-to-fusion` (Run B, 2026-12-20):** one part exported, compared, placed in a copy of the robot, re-imported and verified (`bench/rehearsal/fusion-runs.md`). Placement took fixes to the engine on the way; the passing run started from the export and copy already made.
- **Placement in the robot copy:** proven by Run B and, separately, by the placement session on its own copies. The part goes in at 0 mm and 0° from where the brief says, is jointed to its shaft and turns with it. Three replaced parts were deleted from the copy. Fusion's interference check agreed with `jig audit` both with the replaced parts left in (3 clashes) and with them gone (0).
- **Robot import:** the test robot imported and re-imported with every part, joint and placement matching, revision 2 included.

## Not yet run in Fusion

- **Placement refusals:** a replaced part inside a linked component, and an id that is not in the snapshot. Tested offline only.
- **A brief's own `remove` list:** the Fusion runs deleted parts through `replaces`. The list takes the same path and is tested offline.
- **Benchmarks:** the timed baseline (one of six Fusion builds done) and the tier 3 Fusion arm.

## Known issues

- **Audit on a large robot:** the default deadline (`--deadline-s`, 55 minutes) is about 4 minutes too short for a real robot of 1,971 occurrences on a 16 GB Mac. It leaves out 26 motion sweeps, nearly all of parts that touch already, and five clashes in the CAD, up to 9.5 mm deep, are then not found. The report counts what was not measured as unknowns and says `cut_off`. With `--deadline-s 7200` the audit finishes and finds all five.
- **Thin overlaps:** where only the parts' meshes agree, parts that touch can still overlap by up to 0.17 mm (`overlap_below_mm`). A part drawn a few thousandths of a millimetre into two faces at once is reported as a clash, and too deep.
- **Free ranges:** past the free range of a joint with no limits, clearances are not measured, and a closest approach inside it is true to within 0.5 to 0.68 mm (`to_within_mm`; decision 015).
- **Audit memory:** the 3.5 GB limit covers the audit's worker processes only. An audit with one worker and the fit check of a new part run in the main process, which has no limit. The limit is checked ten times a second, so a check that grows very fast can pass it for a moment.
- **Audit deadline:** a few single measurements (belts, the saved gap of a motion finding, a misaligned shaft) run in the main process, where nothing stops a kernel call that hangs. So does everything in an audit with one worker and in the fit check of `jig check`.
- **Install size on Linux:** 985.5 MB against the 1,000 MB at which CI and the release workflow fail. Nothing heavy can be left out, so the four largest packages are held to measured versions (decision 014). Growth in Python or a smaller package could still stop a release.
- **Fusion's crash-recovery notice:** if Fusion shows it, every script times out until a person closes it (decision 007).
- **Spec wording:** where measurement contradicts the spec's wording, `docs/spec-errata.md` lists it. `docs/spec-coverage.md` lists the requirements that are missing or partial and who has each.

## How to work on it

1. Merge branches into `main` one at a time. After each merge, run `uv run pytest` and `uv run ruff check src tests` in `engine/`, and run `scripts/check_private.py`.
2. Only one session may use Fusion at a time. Writes go only to the sandbox project named in `jig-local.json`, which is not in git. Team documents are read with read-only scripts only.
3. On a 16 GB machine, run one heavy job at a time (real-robot prepare, render or audit), with at most 4 workers.
4. To release, follow `docs/guide/releasing.md`.
