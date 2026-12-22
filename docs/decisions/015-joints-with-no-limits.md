# 015: A joint with no limits is checked over its free range

Date: 2026-12-21. Files: `engine/src/jig/audit/firsthit.py`, `reach.py`, `checks/motion.py`,
`checks/combined.py`, `incremental.py`. Spec: sections 6.4 (motion) and 10 (audit time).

## Question

A rotation with no limits in the CAD was swept over a whole turn against every part it can reach. On a
real robot of 1,971 occurrences all 6,171 sweeps came from five such joints. A whole turn drives an arm
through half the robot: thousands of clashes that say nothing about it, and the sweeps did not finish
in 10 minutes. What should be measured, and what should the report say?

## Decision

1. The free range is exact: from the saved pose to the first part hit on each side. Every pair that can
   come near inside it is measured as in any sweep, and its closest approach is an exact distance. When
   only one side has a hit, the other goes on past half a turn, up to the same part from behind.
2. The first part hit on each side is a finding at the severity it had before (a blocker), with the depth
   and range of its clash measured over the whole turn. If there is no time left for that sweep, it is a finding
   without a depth. A part met only by a few thousandths (under the touch floor, 0.005 mm) is a finding too, but
   ends no free range: a drawing error must not turn the real clash behind it into a count.
3. The rest is one warning per joint: how many more pairs certainly clash, how many may, and a request to
   give the joint its limits in Fusion. `checked.motion.joints` lists every such pair with the angles at
   which its surfaces can meet, told from the parts' meshes. "May" is never read as clear, and the
   warning says that clearances past the free range were not measured.
4. Swept over the whole turn and reported on their own, as before: pairs that touch in the saved pose, or whose
   contact there was not measured, meshing gears, belts and chains (27 of the 6,171 touch). They do not
   end the free range: a bearing on its shaft would leave none.
5. A pair with a part in `--focus`, or a new part of `jig check`, or a new or changed part of
   `jig audit --since`, is always a finding of its own, exact over the whole turn. A user who adds a
   part must not find its clash inside a count.
6. Joints with limits (one or two) are swept as before.

## Why the all-angles bound cannot miss

About the joint's axis a turn changes only the angle of a point, never its height z or radius r. Two
points at heights z, z' and radii r, r' are at least sqrt((z - z')^2 + (r - r')^2) apart, and if they
are within w of each other their angles differ by at most asin(w / max(r, r')), or by anything when
neither radius exceeds w. Each part is covered by triangles that lie no farther from its surface than
a known deviation (a face that does not mesh is covered by its untrimmed patch or its box). Triangles
are boxed in (z, r, angle), eight at a time; r starts at 0 where the axis passes through one. With w the
window plus both deviations, two boxes that can hold such points give a range of the joint, and the
union of the ranges, repeated every turn, holds every value at which the surfaces can be within the window.
Which way the value turns the part is read from its placements, since a joint may name the fixed part
first; where they fit no turn about the axis, the whole range is searched.

"Certainly clash" is the opposite test: a point deeper inside one part than its mesh can stray, followed
round the axis, is as deep inside the other.

## How sure the numbers in the free range are

- Where the free range ends: exact. The way to the first clash is walked by conservative advancement (each step no longer
  than the parts are apart), and its edge is halved down to 0.001 mm of travel. The tolerance below plays no part in it.
- A closest approach: an exact distance between the parts at the angle told, and nothing on the way is nearer by more than
  0.5 mm, half a sweep's step (`to_within_mm`), as between two samples of a sweep. This holds at any distance
  from the axis: the way is cut into steps in which no point moves by more than that.
- "At least 5 mm": nothing is nearer. The search begins 1 mm past the threshold and says this only when nothing under
  5.5 mm was found, so the 0.5 mm lie beyond it. Nearer than that the distance itself is told.
- Both are searched on the parts' meshes, which may be off by up to 0.09 mm for two parts. That is counted: "at least 5 mm"
  is said only from 5.59 mm on, and `to_within_mm` is 0.68 mm for such a pair (the meshes may err for both approaches).

## Measured

- 5,838 random joint values outside the ranges, on 514 pairs of the real robot, half of them within 3
  degrees of a range's end: at none were the meshes within the window plus their deviation. 212 pairs never
  come near; for the others and them together 13 percent of the travel is left. 0.03 CPU s a pair.
- 25 of 25 certain clashes checked in the middle of their range are overlaps by the rule of decision 006.
- On random layouts of posts round an arm, the free range, the first hits and the clearances inside it equal
  those of a full sweep of the same robot with limits a turn apart, and every clash the full sweep finds is
  a finding or in the list, over angles that hold it (`tests/audit/test_free_range.py`).
- Fine meshes (0.03 mm) and exact distances differed by at most 0.009 mm on 60 samples of 12 pairs, at a
  sixth of the cost. So the search walks on the meshes' distance less their deviation, and asks for exact
  distances and shared volumes only where that comes to nothing, and for the closest approach it reports.
