# 006: Audit sampling and contact classification

Date: 2026-12-15. Module: `jig.audit`. Spec: 6.2, G3, section 10.

## Questions

1. How should the motion sweeps choose their samples, so that no clash is stepped over (a thin
   plate, a 3 mm whip) without sampling every joint at a fine fixed step?
2. How should two joints at once be searched?
3. How does the audit tell an intended contact or overlap (a shaft in its bearing, a screw in its
   hole, a press fit) from a clash, without filtering by part names?
4. What is "how deep" an overlap is?

## What was measured

Machine: Apple silicon laptop, 10 CPUs, 16 GB RAM, macOS 26.5, Python 3.12, build123d 0.14 on
OCP 8.0. Robots: the test robot (`jig testrobot make`, 145 occurrences with geometry, 13 planted
faults), its clean variant, each fault alone, the scale variant (`--scale 1000`: 1,000
occurrences, 150 unique parts, 725k mesh triangles) and the hand-built bench arm
(`engine/tests/audit/assembly2.py`, 9 parts, 4 faults). Peak memory is the summed resident size
of the process and its workers, sampled every 0.1 s.

Correctness (`jig audit score`, tolerances 0.05 mm, 0.5 deg or 0.5 mm, 1 % of volume):

| Robot | Faults | Found | Numbers agree | Extra findings | Extra unknowns |
|---|---|---|---|---|---|
| Test robot, all faults | 13 | 13 | 13 | 0 | 0 |
| Clean test robot | 0 | 0 | | 2 notes (below) | 0 |
| Each fault alone (13 robots) | 1 each | 13 of 13 | 13 of 13 | the same 2 notes | 0 |
| Bench arm (different names, shapes, 4 kinds of fault) | 4 | 4 | 4 | 0 | 0 |

The two notes on the clean robot are real: each surgical-tubing whip's flat end corner reaches
sqrt(45² + 3.175²) = 45.11 mm from its shaft and passes 4.89 mm from the hidden deck, under the
preferred 5 mm (above the 3 mm floor). The test robot's ground truth claims at least 5 mm; that
claim is wrong, and it is reported to the test robot's owner rather than filtered here.

Sampling on the test robot (all faults, one process, 41 s in all):

| Joint | Range | Pairs swept | Samples | Exact distances | Booleans |
|---|---|---|---|---|---|
| Transfer A | 0 to 360 deg | 8 | 281 | 327 | 0 |
| Transfer B | 0 to 360 deg | 12 | 526 | 614 | 0 |
| Transfer C (whips through the tiles) | 0 to 360 deg | 15 | 876 | 913 | 302 |
| Turret | -180 to 180 deg | 2 | 32 | 34 | 0 |
| Lift (carriage through the deck) | 0 to 300 mm | 3 | 668 | 667 | 666 |
| Drives, flywheel | full turn | 0 (symmetric about the axis) | | | |

2,383 samples in all, 24 s. A fixed step of 1 mm of travel at each pair's reach would take at
least 13,800 samples (about 430 per pair for the transfers, 1,080 for the turret, 300 for the lift).
Combined poses: 45 joint pairs considered, 3 part pairs relevant, 3,056 exact distances, 7 s.
Static: 141 candidate pairs from the box tree, 124 touching (41 plain contacts, 4 on the floor,
48 screws in holes, 31 shafts in bores), 0 intended overlaps, 8 s.

Mesh boxes against exact boxes: the 96 mm grip wheel's mesh box falls 0.246 mm short of its exact
geometry, five times the 0.05 mm contact tolerance.

Speed and memory on the scale robot, all 1,000 occurrences audited (`--include-reference`; the 900
filler parts are deliberately loose, so the static audit reports 903 floating parts and has to
find each one's nearest part), 6 worker processes against 1:

| Audit | 6 workers | 1 process | Peak memory, 6 workers | Peak, 1 process | Target (section 10) |
|---|---|---|---|---|---|
| Static (interference, modelling, drivetrain, rules, mass, unknowns) | 44 s | 57 s | 2.1 GB | 0.36 GB | under 2 min |
| Motion (motion, clearance, combined) | 18 s | 43 s | 2.0 GB | 0.32 GB | under 10 min |
| Everything | 58 s | | 2.1 GB | | |
| Everything, filler excluded (the default) | 18 s | | 2.1 GB | | |

Peak memory is under the 4 GB target either way; each worker holds its own OpenCascade kernel
(about 0.3 GB), so the default worker count is at most 6 and is capped by the machine's memory
(`parallel.default_workers`: workers stay within half of memory, counted as at most 8 GB). On an
8 GB laptop that is the 6 workers measured here, 2.1 GB at peak. Exact distance with OpenCascade's minimum-only flag took 0.09 s
against 0.17 s for the default on two 15-hole channels (304 faces each); the static audit fell
from 143 s to 44 s with that and a nearest-part search bounded by box distance.

## Decisions

### 1. Motion: conservative advancement, then bisection

For one moving part against one obstacle, the next sample is placed where the part cannot yet
have reached the threshold: at `(d - threshold) / v` of joint travel, where `d` is the exact
distance now and `v` bounds how fast any point of the part moves per unit of joint travel (the
radius of its box about the joint axis for a rotation, 1 for a slide). Far from anything the
steps are long; near the threshold the step is capped at 1 mm of travel, and while touching or
overlapping at 1 mm of travel. Because `v` bounds every point, no contact can happen between two
samples, however thin the parts: the guarantee does not depend on a step size. Each change
between clear and clashing is then bisected to 0.001 mm of travel, the closest approach is refined
by golden-section search, and the deepest point by golden-section search on the penetration depth
over up to 12 samples spread over the clash.

Rejected: a fixed step. A 1 mm step at each pair's reach would cost at least 5.8 times as many
samples on the test robot (13,800 against 2,383), and a step fixed in degrees or millimetres of
joint travel still steps over a part thinner than the step at the far end of a long arm.

Parts symmetric about the joint axis (every face a plane square to the axis or a surface of
revolution on it) look the same at every angle and are not swept; their clearance is measured in
the saved pose.

### 2. Two joints: branch and bound on swept boxes

A pair is examined only when each joint moves exactly one of its two parts (the other joint
cannot change their relation otherwise), and only when neither joint alone already makes it clash.
The two-joint box is split into cells; a cell is dropped when the exact distance at its centre
exceeds what the parts can move within it (the same speed bound as above). Cells shrink to 2 mm
of travel; at most 4,000 exact evaluations per pair, and running out is recorded
(`checked.combined.budget_exhausted`). The worst pose maximises the shared volume; each joint's
clash range is walked and bisected through it.

### 3. Contacts: geometry, not names

A pair whose exact distance is at most 0.05 mm is touching. A touching pair with no shared volume
(above 0.001 mm³, the noise of a boolean on touching faces) is a contact, named by the round faces
involved (shaft in bore, screw in hole, belt on pulley, on the floor) for the report. A pair that
shares volume is intended only when its round faces say so: coaxial within 0.01 mm and radial
interference at most 0.1 mm (press fit), or a fastener in its hole (thread). A shaft of the bore's
size off its axis is a modelling error (misaligned fit). Everything else is a clash.

Kinds of part (motor, belt, gear, fastener) come from part numbers first and names second; they
choose which checks apply (a belt's runs, a gear's mesh) but never excuse an overlap.

Mesh boxes are grown by the snapshot's mesh tolerance (0.5 mm) before the box tree is queried:
mesh vertices lie on the surface, so a curved face bulges beyond its chords, and without the
growth a wheel standing on a tile was not paired with it (its mesh box is 0.246 mm short).

### 4. Depth: the smallest clearing translation

The depth of an overlap is the shortest move of one part that clears it, over candidate
directions: the robot axes, the overlap's flat-face normals and its radial directions. For each,
the overlap's extent is tried first; if that does not clear (the part reaches past the other one
in that direction), the move is bisected up to full separation. Each answer is confirmed by an
exact boolean. On the bench arm this gives 15.00 mm (lift the arm over the pillar) where the
overlap's own extent gives 10 mm and the best sideways move 18.13 mm.

## Limits

- The speed bound is conservative (box corner radius), so steps near parts are shorter than they
  need to be: on the bench arm the step while touching is 0.25 deg where 1 mm at the arm's reach
  is 0.36 deg.
- The deepest point is searched, not proven: a clash with two separate deep spots could report the
  shallower one's angle (the depth reported is still a real one).
- Combined poses cover pairs of joints only, and report clashes, not near misses.
- Exact distance between parts with hundreds of faces (a 15-hole channel: 304 faces) takes about
  0.09 s; the floating-part search over 900 loose filler parts is the slowest step of the static
  audit on the scale robot.
