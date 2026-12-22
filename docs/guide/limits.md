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
- **A large robot takes about an hour to audit, a little more than the default time.** The audit stops at its 55
  minute deadline and says what it did not measure. On a real robot of about 2,000 occurrences, with 6 workers
  on a 16 GB Mac, that left out 26 motion sweeps, nearly all of parts that touch already. Five clashes in the CAD,
  up to 9.5 mm deep, were among what was not measured; they are never told as clear. With
  `--deadline-s 7200` the audit finished by itself after 59 minutes, left nothing out for want of time, and found
  all five. So give a large robot that time from the start, or when `cut_off` is in the reply. Or audit a few parts
  at a time ([how to name them](troubleshooting.md#the-audit-lists-many-unknowns-about-time)). No team has
  checked the findings.
- **More time does not help everywhere.** Each motion sweep also has a limit of its own, 200 s. On that robot 10
  sweeps of touching parts ran into it, and in 5 more the geometry kernel failed in part of the sweep. All are
  listed as unknown.
- **Auditing a large robot again after a small change is not quick.** `jig audit --since` reruns the changed
  parts and everything connected to them. On a small robot that can take seconds. On the real robot above,
  one changed part reaches about two thirds of the parts, so expect nearly the time of a full audit. That
  comes from the rule it follows; `--since` has not been run there.
- **Sending parts to Fusion has run in the developers' sandbox only**, not in a team's own project.
- **Nobody has been through a whole design conversation with it**, from the first question to a part in
  Fusion. The steps have been tried one by one, by stand-ins for the user.
- **No outside team has installed Jig.** Only its author's Mac has run the steps in this guide; CI
  runs the tests on Windows and Linux.
- **Memory has been measured on a 16 GB Mac only.** Jig is aimed at 8 GB laptops; that has not been
  measured.
- **The planner does not beat plain Claude on every planning case.** It was ahead on three of four
  and level on the fourth (`bench/g4/`). The timed comparison with building through the Fusion MCP
  is not finished: one case of three has been run both ways.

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

- **Joints with no limits.** Their real range is unknown. A rotation is checked exactly as far as it turns
  freely, to the first part it hits on each side; what lies past that is one warning with approximate angles
  that asks for the limits. Clearances past that are not measured. A slide is not swept at all.
  The nearest distance reported on the way is measured, but between two measured angles the parts can come
  up to 0.5 mm nearer, or 0.68 mm where Jig searched on their meshes (`to_within_mm` in the report). If a gap
  has to hold to half a millimetre, set the joint's limits or check that spot in Fusion. "At least 5 mm" has
  no such margin: nothing comes nearer than that.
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
- **Checks it ran out of time for.** Each contact check and motion sweep has a CPU limit, and
  the whole audit stops after 55 minutes (`--deadline-s`). It also has
  a 3.5 GB memory limit, which covers its worker processes only: the fit check of a new part, and an audit
  with one worker, have none.
  Whatever is not finished is listed as an unknown, never as passed. On a
  large robot that list can be long; a longer `--deadline-s` gives it more time. With one worker, and in the fit
  check of `jig check`, all motion sweeps together have a CPU limit too.
- **In rare cases an audit can run past its deadline.** Most measurements run in worker processes, where Jig
  stops them in time. It cannot stop a few single ones: belts, the saved gap of a motion finding, a misaligned
  shaft. With one worker it can stop none, and the same holds for the fit check of `jig check`, which has no
  workers. Between two measurements Jig looks at the clock, so this usually costs little. But if the
  geometry kernel hangs in one of them, the command does not end by itself: stop it, and audit fewer parts at a
  time with `--focus`.
- **Exact distances to mesh-only parts.** A part hidden in Fusion arrives as triangles. Findings that
  measure one are marked `approximate`.
- **Very thin overlaps of parts that touch.** Where the geometry kernel finds no overlap and the parts' meshes
  agree, an overlap of up to 0.17 mm can still be there; the contact list gives the bound for each pair
  (`overlap_below_mm`). Where neither can tell, the pair is an unknown, with the most the overlap can be
  when that is known.
- **How deep a very thin overlap on two faces really is.** A part drawn a few thousandths of a millimetre
  into both sides of a slot or a corner is reported as a clash, and too deep (2.00 mm for 0.002 mm in one
  test), because no small move clears both faces. No clash is hidden by this.
- **How an overlap grows in motion.** Two parts that already overlap in the saved pose are not checked as a
  joint moves them. That is an unknown.
- **Whether a grounded part inside an assembly stands still.** Jig takes it to move with its assembly.
  Autodesk's documentation does not say, and it has not been checked in Fusion.
- **Clashes narrower than its step.** Motion is swept with a guaranteed step; the clash range is
  found to 0.001 mm of travel, but the deepest point is found by search, not proven. Sampled
  results say `"confidence":"sampled"` and give their step.

## Fusion export, today

- Supported features: sketches (line, arc, circle, rectangle, slot, polygon), extrude, revolve,
  cut, holes (simple, counterbore, countersink), fillet, chamfer, shell, linear and circular
  pattern, mirror, combine. Anything else comes across as a STEP body from that feature on.
- Exported parts are new documents in the work folder named in `jig-team.json`. Of 24 parts scored
  in Fusion, 23 matched Jig's build at every feature; the loft came across as a STEP body, as
  intended.
- Placing a part in the robot copy has run in Fusion in the sandbox, not in a team's project. It
  deletes the parts your brief says the new one replaces, from the copy only. It refuses to remove
  a part inside a linked component; that refusal has been tested offline only.
- The import cannot see contact sets, motion links between joints, joint drives, surface and mesh
  bodies, sketches or parameters. Bodies in an assembly's root component are left out and reported;
  a document that is one part, with no components, does import.
- Hidden parts come across as triangle meshes (Fusion's STEP export leaves them out). Clearances
  against them are good to 0.02 mm; they have no exact holes or faces.
- Fusion and Jig's kernel measure the same solid a little differently. A part's volume up to 0.1 %
  off Fusion's is reported as a kernel difference, not an error (decision 012).
- The parts library knows 132 goBILDA and REV part numbers and compares overall size and mass (and
  channel bores with `--holes`), not tooth counts or hole patterns. Parts it does not know are
  unknowns.

## Install size

The spec's budget is under 1 GB including the geometry kernel. CI measured a clean
install of the wheel with its Python on 2026-12-22:

| System | Environment, MB | Python, MB | Total, MB |
|---|---|---|---|
| Linux | 892.5 | 93.0 | **985.5** |
| macOS | 620.3 | 287.2 | **907.5** |
| Windows | 637.1 | 186.7 | **823.8** |

Linux is only 14.5 MB under the budget. On macOS CI's Python
is a larger build than the one uv installs. By hand on a Mac (Apple silicon), a fresh environment
from the wheel with Python 3.12.14 from uv:

| | MB |
|---|---|
| Environment (all packages, with 89 MB of compiled bytecode) | 621.7 |
| Python itself (uv-managed, shared with other tools) | 70.7 |
| **Total** | **692.4** |

The largest packages, on the Mac:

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
(`scripts/install_size.py`). Linux is close, so the four heaviest packages are held to the versions
measured (`docs/decisions/014-install-size.md`). None of the heavy packages can be left out: build123d
loads them when it starts, including threejs-materials (90 MB), whose textures Jig never uses. The 89 MB
of compiled bytecode can go, by installing without `--compile-bytecode`; the first run is then slower.
