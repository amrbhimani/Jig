# Limits: what Jig does not do, and what it cannot know

Jig is useful because it is strict about numbers. It is only safe to use if you know where those
numbers stop. This page says so plainly.

## What has not been proven yet

As of version 0.1.0 (December 2026):

- **No part designed with Jig has been printed and mounted on a real robot.** The spec's
  real-world test, a team printing a Jig part and it fitting without rework, has not happened.
- **One team's real robot has been imported, by Jig's author, read-only.** The import from Fusion
  was built on a 100-part test robot and then run on a 365-part competition robot; no team has run
  it themselves.
- **No outside team has installed Jig.** Only its author's Mac has run the steps in this guide; CI
  runs the tests on Windows and Linux.
- **Memory has been measured on a 16 GB Mac only.** Jig is aimed at 8 GB laptops; that has not been
  measured.
- **The planner and its agents have not been measured against the benchmark** (the spec's
  planning cases and the timed comparison with building through the Fusion MCP).

## What Jig does not do

From the spec's non-goals and version 1 scope:

- **No manual geometry editing.** You change a part by changing its brief or its sizes, not by
  dragging faces. For that, send it to Fusion.
- **No freeform surfaces, sheet metal or CAM.** Sweeps, lofts, drafts, splines, threads and
  sketch constraints are planned for after version 1.
- **No finite-element analysis.** Strength checks are hand calculations (beam bending, bolt
  bearing, hex bores, belts, gears, motors) with their assumptions stated. They cannot see stress
  peaks at sharp inside corners, or brackets with several load paths (decision 003).
- **No full robot dynamics.** Joints are moved one or two at a time to look for clashes; there is
  no simulation of the robot driving or of game pieces moving through it.
- **No reading `.f3d` files without Fusion.** Your robot comes in through Fusion only.
- **Fusion only, FTC first.** No Onshape yet; the rules file is the FTC 2026-2027 manual.
- **No real-time collaborative editing.**
- **It does not turn your Fusion parts into editable Jig parts.** It imports their exact shapes,
  not their timelines.

## What the CAD cannot show, and how Jig says so

The CAD is not the robot. Jig reports these as **unknowns**, in their own list, never as passed:

- **Joints with no limits.** Their real range is unknown; a rotation is swept a full turn, a slide
  is not swept at all.
- **Poses that are not modelled.** An intake locked at 0° in the CAD may deploy to 90° on the
  robot; Jig cannot check where it goes.
- **Team notes that disagree with the CAD.** "The channel is about 146 mm wide" when the CAD says
  88 mm: which is the real robot?
- **Missing data.** Parts with no mass, motors with no part number (so their legality is not
  checked), belts or gears it cannot read the size of.
- **Things that differ on the real robot**, when you tag them.

And some things it cannot know at all:

- **Whether the CAD matches the robot.** If someone moved a bracket on the robot and not in Fusion,
  every number about that bracket is wrong.
- **Real loads.** A load comes from the brief, which means from you. Jig never invents one. A
  margin of 3 against a guessed load is a guess.
- **How your printer prints.** Printed strength across the layers can be a third of the strength
  along them, and depends on your settings, your filament and the weather. Jig uses the across-layer
  strength by default and your fit-coupon sizes when you give them; until then it says the sizes are
  untested starting values.
- **Whether something meant to bend should.** A flexible part (TPU) that overlaps something is a
  warning, not a blocker: the CAD cannot show whether the bend is intended.
- **Clashes narrower than its step.** Motion is swept with a guaranteed step; the clash range is
  found to 0.001 mm of travel, but the deepest point is found by search, not proven. Sampled
  results say `"confidence":"sampled"` and give their step.

## Fusion export, today

- Supported features: sketches (line, arc, circle, rectangle, slot, polygon), extrude, revolve,
  cut, holes (simple, counterbore, countersink), fillet, chamfer, shell, linear and circular
  pattern, mirror, combine. Anything else comes across as a STEP body from that feature on.
- Exported parts are new documents in the work folder named in `jig-team.json`. Placing them in
  the team's robot copy is written and tested offline but has not been run in a team's project.
- The import cannot see contact sets, motion links between joints, joint drives, surface and mesh
  bodies, bodies in the root component, sketches or parameters.
- Hidden parts come across as triangle meshes (Fusion's STEP export leaves them out). Clearances
  against them are good to 0.02 mm; they have no exact holes or faces.
- Fusion and Jig's kernel measure the same solid a little differently. A part's volume up to 0.1 %
  off Fusion's is reported as a kernel difference, not an error (decision 012).
- The parts library knows 129 goBILDA and REV part numbers and compares overall size and mass (and
  channel bores with `--holes`), not tooth counts or hole patterns. Parts it does not know are
  unknowns.

## Install size

The spec's budget is under 1 GB including the geometry kernel. Measured on macOS (Apple silicon),
a fresh environment from the wheel with Python 3.12.14:

| | MB |
|---|---|
| Environment (all packages, with 89 MB of compiled bytecode) | 621.7 |
| Python itself (uv-managed, shared with other tools) | 70.7 |
| **Total** | **692.4** |

The largest packages:

| Package | MB | Why it is there |
|---|---|---|
| cadquery-ocp-novtk | 232.6 | The OpenCascade geometry kernel. Cannot be dropped. |
| threejs-materials | 90.1 | Rendering-material data (86 MB of it) for build123d's materials support; Jig's own code does not import it. |
| scipy | 70.5 | Needed by build123d (and its Gordon-surface helper). |
| numpy | 20.8 | Used throughout. |
| fonttools | 16.9 | Text in build123d sketches. |
| ezdxf | 15.7 | DXF import and export in build123d. |
| jedi | 14.6 | Pulled in by IPython, a build123d dependency for notebooks. |
| pillow | 12.0 | Pictures. |
| cryptography | 11.2 | Pulled in by the MCP library's optional authentication. |

uv also keeps the downloads in its cache (about 580 MB); `uv cache clean` removes them. On macOS
`du` counts the cache and the environment separately although uv shares their blocks, so it can
report about 1.1 GB for a `uvx` run while the real use is close to the table above.

CI measures this on macOS, Linux and Windows on every push and fails above 1,000 MB
(`scripts/install_size.py`). If it ever gets close, these could go, in order of size saved for the
work involved: threejs-materials (90 MB), jedi with IPython (about 20 MB), and ezdxf (16 MB), by
asking build123d to make them optional or by installing build123d without them; and the 89 MB of
compiled bytecode, by not compiling at install (the first run is then slower).
