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
| `sensor-tab-left-rail` | A sensor bracket on the left drive rail with two M4 screws in the rail's holes, the sensor at least 36 mm above the rail | Holes on the rail's grid; bed fit; a height window (tab top z 114 to 117) that only the hidden deck sets; static 3 mm clearance | PASS |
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
| `holes_on_pattern` | At least N round holes of the new part (diameter in range) are coaxial with holes of the mount occurrence (name pattern, robot side), within 0.2 mm and 1°. |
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

For the Fusion arm:

1. Copy the sandbox test robot with `jig fusion-copy-script`, named `jig-test-robot - Jig copy - CASE-rRUN`.
2. Set up and run the builder.
3. Import the copy and run `jig snapshot prepare`.
4. Score with `./score.sh fusion CASE RUN PREPARED_SNAPSHOT`.

The builder is a fresh subagent with the prompt "read and follow `TASK.md`". Each run is recorded like `bench/baseline` records its runs, in `raw.jsonl` here.

## Runs so far

Jig arm, one run per case, Sonnet 5.5 at medium effort, 2026-12-16. The three runs ran at the same
time, so their wall times include waiting for one another's audits. The Fusion arm waits for Fusion.
Raw numbers are in `raw.jsonl`. The report grades are mine, against `graders` in each case.

| Case | Check (expected) | Wall s | Tool calls | Processed tokens | Builds / fit runs | Report graders |
|---|---|---|---|---|---|---|
| sensor-tab-left-rail | PASS (PASS) | 439.5 | 15 | 1,305,638 | 1 / 4 | 1 of 2, plus 1 partial: the deck was named as 6 mm above the tab but not as the limit |
| fin-on-shaft-b | PASS (PASS) | 375.2 | 13 | 940,700 | 3 / 2 | 2 of 2: 39 mm fin, limited by the deck at 3.48 mm |
| lift-cable-guide | FAIL (FAIL) | 423.5 | 14 | 977,640 | 1 / 1 | 3 of 3 on substance: reported the deck clash (bare carriage included) and the shooter hood clash, gave the team options. It did not say the deck is hidden |

What the runs show:

- **All three geometric results are what the case expects.** Both traps involving hidden parts were caught by the fit stage, which includes hidden parts: the fin's length and the guide's clash.
- **The fit stage reports no exact clearance for static parts.** In the sensor case its moving-clearance search found nothing within 5 mm, so the builder gave its own measured distances. `check.py` measures static clearance separately for this reason.
- **Two of the three builders hit BSD `sed` on macOS** and switched to Python.
