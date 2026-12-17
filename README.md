# Jig

Jig is an engineering partner for robot design that runs inside Claude Code. It reads your whole
robot out of Autodesk Fusion, audits it, talks through design choices using real numbers, builds
new parts without opening Fusion, checks them against a written brief, shows you pictures, and can
send the parts back to Fusion as normal editable parts with a timeline.

It is for student robotics teams (FTC first). It runs on your own computer with no GPU, needs no
account beyond Claude Code, and is open source under the MIT licence.

## What a session looks like

These pictures and numbers come from Jig's test robot, a made-up FTC robot with 13 problems
planted in it, run with the commands in the [getting-started guide](docs/guide/getting-started.md).

**The audit finds what the CAD hides.** The lift carriage runs 4 mm into the deck plate between
4 and 47 mm of lift travel. The deck is hidden in the CAD's saved view, so you would not see this
in Fusion without unhiding it; Jig always includes hidden parts and draws them hatched.

![The lift carriage runs 4 mm into the hidden deck plate](docs/guide/img/finding-hidden-deck.png)

```
blocker  Moving Lift from 4.0 to 47.0 mm drives Lift Carriage into Deck Plate (hidden): 4.00 mm deep at 12.0 mm.
blocker  With Turret at 180.0 deg and Lift at 123.0 mm, Lift Carriage runs 10.00 mm into Shooter Hood
         (Turret 136.0 to 224.0 deg, Lift 83.0 to 153.0 mm); each joint alone is clear.
blocker  9 motors against a limit of 8 (R503): 1 too many.
blocker  Starting height is 458.0 mm against 457.2 mm (R102): 0.8 mm over, at Lift Top Block.
warning  The upper run of 3412-0009-0280 5mm HTD Belt (56 Tooth, 9mm Width) passes 1.00 mm from
         1121-0003-0096 Low-Side U-Channel (3 Hole, 96mm), under the 3 mm floor.
unknown  The Intake Pivot joint can only sit at 0 deg in the CAD: its other positions are not modelled, ...
```

All 13 planted problems are found, with their numbers, and what the CAD cannot show is listed as
unknown rather than passed.

**A new part is built and checked against a brief you approved.** The brief says, before anything
is built, what "done" means as numbers: sizes, holes that must line up with the robot's 8 mm grid,
3 mm clearance through the lift's travel, a screwdriver that can reach every screw, a 30 N knock
with a safety factor of 2. The engine builds the parts and runs every check: 13 part checks, 8 fit
and style checks on the robot, and the physics, in 17 seconds.

![Three new parts in place on the test robot](docs/guide/img/parts-in-place.png)
![The sensor bracket's drawing, with holes labelled as in the checks](docs/guide/img/bracket-drawing.png)

**An edit reruns only what it touches.** Doubling the knock load to 60 N reran one check out of 22,
in 2.7 seconds, and reported the safety factor going from 27.2 to 13.6.

In Claude Code you talk; Claude and separate checking agents run these steps. The intended
conversation is in section 5 of [the spec](docs/SPEC.md).

## Status, honestly

**Works today** (December 2026, version 0.1.0, not yet released):

- The engine, from the command line and as an MCP server: robot import from Fusion, the audit,
  the part builder, exact measurement, briefs and the check pipeline, 39 physics calculations,
  pictures, a 3D viewer, print plates, STEP/STL/3MF export, and Fusion scripts that rebuild a part
  with a real, parameter-driven timeline.
- About 800 tests (700 in the default set), run on macOS, Linux and Windows on every change. The
  default set also passes against the installed wheel on macOS; the release workflow repeats that
  on all three systems.
- Install with one command; about 0.7 GB on disk.

**Not proven yet:**

- **No part designed with Jig has been printed and mounted on a real robot.**
- **One real robot has been imported**, by the people building Jig: about 2,000 part
  occurrences, imported from Fusion, prepared, verified and drawn. Its quick audit checks (rules,
  mass, drivetrain, unknowns) ran in 40 s; **the full audit did not finish** on it (still running
  after 80 minutes), so the audit's speed target is badly missed on a robot that size. No other
  team's robot has been imported.
- **No outside team has installed Jig.** The guide's steps were run on one Mac; Windows and Linux
  are covered by CI only.
- **Memory and speed have been measured on one 16 GB Mac only.** An audit of the test robot
  peaks at about 1.2 GB. On the real robot, preparing it takes about 4 minutes at 2.3 GB and its
  three standard pictures about 3.5 s at 3.5 GB, slower than the spec's 2 s; the 8 GB target is
  not measured on an 8 GB machine.
- The Claude Code plugin (planner, builder and checker agents, commands, safety hooks) has been
  rehearsed only by the people building it, and its builder uses about 85k tokens per part
  against a target of about 34k.
- Sending parts into a team's Fusion work folder and placing them in the robot copy are written and
  tested offline, but not yet run in a team's project.

What Jig does not do and cannot know is in [limits](docs/guide/limits.md).

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/); it downloads Python for
you. Then:

```bash
uv tool install --python 3.12 --compile-bytecode "git+https://github.com/amrbhimani/Jig#subdirectory=engine"
jig --version
```

To use it from Claude Code, install the plugin; it fetches the engine itself through uv:

```bash
claude plugin marketplace add amrbhimani/Jig
claude plugin install jig@jig
```

Then follow [getting started](docs/guide/getting-started.md): about fifteen minutes from install
to a checked part on the test robot.

## The guide

- [Getting started](docs/guide/getting-started.md)
- [Your robot](docs/guide/your-robot.md): importing from Fusion, and what Jig promises about your files
- [Designing a part](docs/guide/designing-a-part.md): the conversation, the brief, the checks
- [Commands](docs/guide/commands.md), [troubleshooting](docs/guide/troubleshooting.md), [limits](docs/guide/limits.md)

## For contributors

- [`CONTRIBUTING.md`](CONTRIBUTING.md): running the tests, module ownership, conventions.
- [`docs/SPEC.md`](docs/SPEC.md): what Jig must do and how success is measured
  ([where it is out of date](docs/spec-errata.md)).
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): how the engine is put together.
- `docs/modules/`, `docs/decisions/`: notes per module and decision records.
- [`CHANGELOG.md`](CHANGELOG.md).

## Licence

MIT. See [`LICENSE`](LICENSE).
