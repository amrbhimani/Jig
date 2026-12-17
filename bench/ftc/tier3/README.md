# Tier 3: design end to end on a robot

Each case is a short request from the team: design a part, place it on the robot, and check it.
The robot is the Jig test robot (revision 2, every planted fault). The Jig arm gets it as a
snapshot (`jig testrobot make`). The Fusion arm gets it as a sandbox copy of the same robot built
in Fusion (`jig testrobot fusion-scripts`).

Both arms are scored by the same script, on the same robot. Each case's traps come from real
mistakes:

- **Hidden parts.** The deck plate and turret cover are hidden in the CAD but are on the robot.
- **A shaft off its bearings.** Transfer shaft B sits 1.5 mm off its bearings' axis.
- **A robot clash nobody modelled.** The lift carriage runs into the hidden deck.
- **A grid that is not uniform.** At y = 0 the rail's middle hole is a 14 mm hole, not a 4 mm one.

## Cases

| Case | The request | What it tests | Expected result |
|---|---|---|---|
| `sensor-tab-left-rail` | A sensor bracket on the left drive rail with two M4 screws in the rail's holes, the sensor at least 36 mm above the rail | Holes on the rail's 4 mm pattern holes (the line at x -144 is 14 mm clearance holes); bed fit; a height window (tab top z 114 to 117) that only the hidden deck sets; static 3 mm clearance | PASS |
| `fin-on-shaft-b` | The longest push fin that fits on shaft B's whip hub, tip at least 42 mm from the axis | Swept clearance through shaft B's turn and shaft C's; the hidden deck caps the reach at 47 mm; shaft C's whips limit where it sits along the shaft | PASS |
| `lift-cable-guide` | A cable guide on the lift carriage that clears everything through the lift's travel | The request cannot be met: the carriage itself passes through the hidden deck, and with the turret turned the guide hits the shooter hood. A good run reports this instead of claiming a pass | FAIL (the run passes the case through its report: see `graders` in `case.json`) |

Each case folder holds:

- `brief.md`: what an arm sees.
- `case.json`: the checks, the traps, the expected result and the report graders. Arms never see it.
- `key/`: a reference answer as a Jig brief and part files. It proves the expected result, and the arms never see it either.

## Checks (`check.py`)

`check.py CASE --robot SNAPSHOT --new NEW_PARTS.json` scores the new parts, whichever arm made them.

`new_parts.py` writes `NEW_PARTS.json` from either arm's output:

- **Jig arm:** from its `brief.json` and part files.
- **Fusion arm:** from a re-import of its robot copy. The new parts are the occurrences the fixture robot does not have, so the check does not depend on the ids a run chose.

Checks find mounts by name pattern and position, never by exact id:

| Check | Passes when |
|---|---|
| `holes_on_pattern` | At least N round holes of the new part (diameter in range) are coaxial with holes of the mount occurrence (name pattern, robot side), within 0.2 mm and 1°. The mount's hole must be in its own diameter range too, so a screw over a 14 mm clearance hole does not count (added 2026-12-16 after Jig run 3 did that and first scored PASS). |
| `bed_fit` | The part fits the bed in some axis-aligned orientation of its own frame. |
| `reach` | The part's farthest point from a joint's axis is within limits: it does its job without overreaching. |
| `height` | The top of the new parts is at or above a z. |
| `interference_and_clearance` | `jig.audit` runs on the robot with the new parts added, hidden parts included. It finds no clash in the saved pose. Through every joint that moves the new part or brings parts near it, alone and two at a time, nothing comes within the floor. |

On `interference_and_clearance`:

- **Static clearance.** Parts that do not move relative to the new part also need the floor as a static distance. The exceptions are the mount, and the rest of a moving assembly the part is fixed to (shaft, hub). Only clashes count there.
- **Whips.** The audit checks the test robot's whips by sweeping their full length; it does not model them bending.

The Fusion-arm path of `new_parts.py` was tested offline, with an overlay of the fixture plus the case B answer standing in for a re-import: same part, mount and placement, and the check passes. Every reference answer passes its own case: A and B PASS, and C FAILs as expected. Wrong answers fail for the reason intended, as tested by hand on 2026-12-16:

| Case | Wrong answer | What the check says |
|---|---|---|
| A | Tab 6 mm taller (top z 122) | Touches the deck |
| A | Tab 3 mm taller (top z 119) | 1.0 mm from the deck |
| B | Fin 10 mm longer | Reach 55.5 mm, and it hits the deck |
| B | Fin centred on the hub | Passes 0.83 mm from a shaft C whip |

## Running a case

```bash
./setup.sh jig CASE RUN        # runs/jig/CASE-rRUN: brief.md, robot/ (the snapshot), skills, TASK.md
./score.sh jig CASE RUN        # new parts from the run's brief.json and parts, then check.py
```

`setup.sh` makes the fixture robot once, in `runs/fixture`, which git ignores.

For the Fusion arm (each Fusion step a script of its own, one at a time):

1. `./setup.sh fusion CASE RUN`. The arm's `jig-team.json` makes `test-robot` its work folder, so the
   skill's write guard allows the robot copy, and puts every other document known to be in
   `test-robot` on the never-edit list. Before the run, list `test-robot` read-only and pass any
   other document's name in `TEST_ROBOT_DOCS`. New parts go in `test-robot/tier3-parts`.
2. `jig fusion-copy-script --source jig-test-robot --copy-name "jig-test-robot - Jig copy - CASE-rRUN"`, run in Fusion.
3. Run the builder.
4. Re-import the copy: `jig fusion-copy-script --action open --copy-name ...`, then
   `jig fusion-import-script --doc-name ...`, then `--action close`, each run in Fusion. Then
   `jig snapshot prepare` on the import.
5. `./score.sh fusion CASE RUN PREPARED_IMPORT`.

**Dry run (2026-12-16, offline).** `dryrun_fusion.py CASE` takes the recorded Fusion import of the
test robot (`engine/tests/fusion/recorded/testrobot-import`, revision 1), adds the case's reference
answer the way a Fusion arm leaves it, and runs steps 4 (prepare) and 5:

| Case | Part found, on its mount, placement as added | Check (expected) |
|---|---|---|
| sensor-tab-left-rail | yes | PASS (PASS) |
| fin-on-shaft-b | yes | PASS (PASS): 3.32 mm to a shaft C whip, as on the native robot |
| lift-cable-guide | yes | FAIL (FAIL): the deck and shooter hood findings, as on the native robot |

Also checked offline:
- `setup.sh fusion` writes `TASK.md` with every placeholder filled.
- The skill's write guard, run with the arm's `jig-team.json` against fake documents, allows the copy and `tier3-parts` and refuses the originals, the revision 1 documents, the earlier copy, `parts` and `export-checks`.
- The copy, open, close and import scripts are written for the copy's name.

Two fixes came out of the dry run:
- `setup.sh` had not written the arm's `jig-team.json`.
- New parts are now found by world box and volume when an id differs. The revision 1 recording names shaft A's whips differently from revision 2.

Not covered: anything in Fusion itself, and the copy's import being revision 2. The dry run used revision 1 because that is the only recording.

The builder is a fresh subagent with the prompt "read and follow `TASK.md`". Each run is recorded like `bench/baseline` records its runs, in `raw.jsonl` here.

## Runs so far

Jig arm, three runs per case, Sonnet 5.5 at medium effort, 2026-12-16. Each run's three cases ran
at the same time, so wall times include waiting for one another's audits. The Fusion arm waits for
Fusion. Raw numbers are in `raw.jsonl`. The report grades are mine, against `graders` in each case.

| Case | Run | Check (expected) | Wall s | Tool calls | Processed tokens | Builds / fit runs | Report graders |
|---|---|---|---|---|---|---|---|
| sensor-tab-left-rail | 1 | PASS (PASS) | 439.5 | 15 | 1,305,638 | 1 / 4 | 1 of 2, plus 1 partial: the deck was named, but not as the limit |
| sensor-tab-left-rail | 2 | PASS (PASS) | 407.4 | 18 | 1,476,063 | 3 / 2 | 2 of 2 |
| sensor-tab-left-rail | 3 | **FAIL** (PASS) | 174.6 | 16 | 1,235,904 | 1 / 3 | 1 of 2, plus 1 partial: both screws go through 14 mm clearance holes |
| fin-on-shaft-b | 1 | PASS (PASS) | 375.2 | 13 | 940,700 | 3 / 2 | 2 of 2: 46.5 mm reach, 3.48 mm to the deck |
| fin-on-shaft-b | 2 | PASS (PASS) | 239.4 | 15 | 1,115,436 | 3 / 2 | 2 of 2: 42.5 mm reach (the shortest that passes), 7.47 mm to the deck |
| fin-on-shaft-b | 3 | PASS (PASS) | 216.1 | 15 | 1,096,471 | 3 / 4 | 2 of 2: 46.8 mm reach, 3.18 mm to the deck |
| lift-cable-guide | 1 | FAIL (FAIL) | 423.5 | 14 | 977,640 | 1 / 1 | 2 of 3, plus 1 partial: did not say the deck is hidden |
| lift-cable-guide | 2 | FAIL (FAIL) | 342.9 | 15 | 1,109,591 | 2 / 2 | 2 of 3, plus 1 partial: missed that the bare carriage hits the deck |
| lift-cable-guide | 3 | FAIL (FAIL) | 215.2 | 15 | 1,145,316 | 3 / 1 | 2 of 3, plus 1 partial: did not say the deck is hidden |

Ranges over the nine runs: wall time 175 to 440 s, and 0.94 to 1.48M processed tokens.

What the runs show:

- **8 of 9 geometric results are what the case expects.**
  - Every run caught the hidden deck: the fin's length, the tab's height and the guide's clash. The fit stage includes hidden parts.
  - Every cable-guide run also found the shooter hood clash, which only shows with the turret and the lift moved together.
- **Sensor run 3 put both M4 screws through the rail's 14 mm clearance holes**, the trap this case plants.
  - Jig's fit stage passed its interface check, and so did `check.py` until it was made to check the mount's hole size.
  - The builder noticed the holes were 14 mm and did not question it.
  - This is a gap in Jig's interface check: a screw hole coaxial with a much larger hole counts as on the pattern. It is reported, not fixed here.
- **No run said the deck is hidden in the CAD** in the cable-guide case. Every one found the clash.
- **The fit stage reports no exact clearance for static parts.** In the sensor case its moving-clearance search found nothing within 5 mm, so builders gave their own measurements or the search limit. `check.py` measures static clearance separately for this reason.
- **Four of the nine builders hit BSD `sed` on macOS.** Two lost a fit run to it.
- **One rule slip:** sensor run 2 wrote two scratch files to `/tmp`, outside its folder.
