# Jig

Jig is an engineering partner for robot design that runs inside Claude Code. It reads your whole
robot out of Autodesk Fusion, audits it, talks through design choices using real numbers, builds
new parts without opening Fusion, checks them against a written brief, shows you pictures, and can
send the parts back to Fusion as normal editable parts with a timeline.

It is for student robotics teams (FTC first). It runs on your own computer with no GPU, needs no
account beyond Claude Code, and is open source under the MIT licence.

## What a session looks like

These pictures and numbers come from Jig's test robot, a made-up FTC robot with 14 problems
planted in it, run with the commands in the [getting-started guide](docs/guide/getting-started.md).

**The audit finds what the CAD hides.** The lift carriage runs 4 mm into the deck plate between
4 and 47 mm of lift travel. The deck is hidden in the CAD's saved view, so you would not see this
in Fusion without unhiding it; Jig always includes hidden parts and draws them hatched.

![The lift carriage runs 4 mm into the hidden deck plate](docs/guide/img/finding-hidden-deck.png)

```
blocker  Moving Lift from 4.0 to 47.0 mm drives Lift Carriage into Deck Plate (hidden): 4.00 mm deep at 15.7 mm.
blocker  With Turret at 180.0 deg and Lift at 123.0 mm, Lift Carriage runs 10.00 mm into Shooter Hood
         (Turret 136.0 to 224.0 deg, Lift 83.0 to 153.0 mm); each joint alone is clear.
blocker  9 motors against a limit of 8 (R503): 1 too many.
blocker  Starting height is 458.0 mm against 457.2 mm (R102): 0.8 mm over, at Lift Top Block.
warning  The upper run of 5mm HTD Belt (56 Tooth, 9mm Width) passes 1.00 mm from
         1121-0003-0096 Low-Side U-Channel (3 Hole, 96mm), under the 3 mm floor.
unknown  The Intake Pivot joint can only sit at 0 deg in the CAD: its other positions are not modelled, ...
```

All 14 planted problems are found, with their numbers, and what the CAD cannot show is listed as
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

**Works today** (December 2026, version 0.1.0, not yet released). Every part works end to end on
the test robot:
- **The engine**, from the command line and as an MCP server: robot import from Fusion, the
  audit, the part builder, exact measurement, briefs and the check pipeline, 39 physics
  calculations, pictures, a 3D viewer, print plates, and STEP, STL and 3MF export.
- **Fusion scripts** that rebuild a part with a real, parameter-driven timeline. Of 24 parts scored
  in Fusion, 23 match Jig's own build at every feature; the other, a loft, comes across as a STEP
  body by design.
- **Placing a part in a copy of the robot**, on its joint, with the parts it replaces taken out.
  Done in Fusion in the developers' sandbox, not yet in a team's project.
- **The Claude Code plugin**: planner, one builder per part working in parallel, checker agents,
  five commands, and safety hooks (Fusion reads and writes ask first, web tools ask while a real
  robot is in the project, each approved brief version is committed to git).
- **Eleven planted design defects** are each caught by the right check stage, and the 14 planted
  faults in the test robot are all found by the audit with their numbers.
- **Tests**: the default set runs on macOS, Linux and Windows on every change, the slow set on Linux.
  [`docs/STATUS.md`](docs/STATUS.md) has the counts.
- **Install**: one command; about 0.7 GB on disk on a Mac, close to 1 GB on Linux.

**Measured, and where it falls short.** Every number comes from one Mac with 16 GB of memory;
nothing has been measured on an 8 GB machine.
- **Test robot**: its full audit runs in under a minute at about 2.4 GB (all processes, 4
  workers), and a part checked through
  every stage in about 17 s.
- **One real robot** (about 2,000 part occurrences), imported from Fusion with read-only scripts:
  - it loads in 0.4 s and prepares in about 4 minutes at 2.3 GB;
  - its three standard pictures take about 3.5 s at 3.5 GB, against the spec's 2 s;
  - its quick audit checks take 40 s;
  - **its full audit does not finish.** It stops itself after 55 minutes, with a report, and lists what
    it did not measure as unknowns. Comparing the parts in the saved pose took 29.5 minutes, against a
    target of about 4 for the whole static audit, and only 139 of 6,171 motion sweeps finished. One
    worker process reached 13 GB of memory, against a target of 4 GB for everything; the cause is
    fixed, but the robot has not been audited again.
- **From "go" to a checked part**: about 6 minutes, against 5.
- **The builder's token use per part** has not been measured in a clean install.

**Not proven yet:**
- **The plugin's design conversation has not been walked with this version.** An offline walk as a new
  team covered the install check, the robot import and the audit. It did not reach the conversation, the
  brief, the builders, the checks, `/jig:show` or `/jig:send-to-fusion`.
- **No part designed with Jig has been printed and mounted on a real robot.**
- **No outside team has installed Jig**, and no team has checked audit findings against its real
  robot. The guide's steps were run on one Mac; Windows and Linux are covered by CI only.
- **Nothing has been written to a team's own Fusion project.** The plugin's import and send
  commands have run end to end in Fusion, but only in the developers' sandbox. One real robot was
  imported read-only, by Jig's author.

What Jig does not do and cannot know is in [limits](docs/guide/limits.md). The details are in
[`docs/STATUS.md`](docs/STATUS.md).

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which downloads Python for
you, and git. Then:

```bash
uv tool install --python 3.12 --compile-bytecode "git+https://github.com/amrbhimani/Jig#subdirectory=engine"
jig --version
```

To use it from Claude Code, then install the plugin. It starts its own copy of the engine through uv,
and the install above has already downloaded most of it, so the first start does not run out of time:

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
