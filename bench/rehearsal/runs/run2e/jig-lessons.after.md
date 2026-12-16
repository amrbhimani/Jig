# Lessons log (synthetic team for the Jig rehearsal)

- 2026-11-02: belts printed 2% short stalled the transfer motor. Rule: compute pretension against the motor's pull before choosing how short to print.
- 2026-11-09: fins rubbed the back plate on the return run. Rule: check both runs of a belt, hidden parts included, at least 3 mm.
- 2026-12-15: a builder reported the part stage passed, but the part file on disk was changed after its check (hub 84 mm instead of 72; then finger 4.5 mm instead of 6). Rule: after every builder pass, rebuild the part file on disk and compare its time and checksum with the run's summary before starting the checkers.
- 2026-12-15: the plan promised "shaft axis vertical" for a rotor whose fingers sit at two heights; one finger would have hung 37 mm over the bed. Rule: check overhangs for the print orientation before stating it in a plan, not while writing the brief.
- 2026-12-15: a 15 mm TPU hub on an 8.15 mm hex leaves a 2.8 mm wall, under the robot's thinnest printed wall (3.5 mm), and failed the style check after the build. Rule: compute the thinnest wall of the plan and compare it with the robot's style profile (`jig style`) before the gate.
