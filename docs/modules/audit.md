# jig.audit: hand-over

The robot audit (spec 6.2, goal G3). It reads a snapshot (or an overlay of one) and reports what is
wrong with the robot as findings, what the CAD cannot show as unknowns, and what it examined as
`checked`. It follows the audit-pipeline contract in ARCHITECTURE.md; the pipeline's fit stage
calls the same `run`.

## Public API

```python
from jig import audit
from jig.snapshot.loader import load

report = audit.run(
    load("robot/snapshot"),   # or an overlay, or a folder path
    checks=None,              # None = all of audit.CHECKS, or a list of names
    focus=None,               # occurrence ids (a subassembly: every part under it): only pairs that involve them are examined
    poses=None,               # extra pose dicts, each checked at exactly its values
    floor_mm=3.0,             # clearance floor for moving parts
    pictures_dir=None,        # one PNG per finding, drawn with jig.render
    preferred_mm=5.0,         # preferred clearance: between floor and this is a note
    rules=None,               # rules dict or JSON path; default rules/ftc-2026-2027.json
    workers=None,             # processes for exact geometry; default from CPUs and memory; 1 = in-process
    exclude_tags=("reference", "removed"),   # scale filler, and parts a brief removes or replaces
    exact_cap_s=20.0,         # CPU seconds for the exact check of one part pair (needs workers > 1)
    motion_budget_s="auto",   # CPU seconds per worker for all motion sweeps (and for all combined searches); see below
    deadline_s=3300.0,        # wall-clock seconds for the whole audit (None: no limit)
)
report.findings   # ranked: severity, then size; ids "<check>-NNNN"
report.unknowns   # ids "unknown-<kind>-NNNN"; never mixed into findings
report.checked    # per check: what was examined, counts, steps, limits, run times
report.write("audit-report.json")   # rounded JSON
audit.score(report, "ground-truth.json")   # found / missed / extra against a test robot
audit.load_rules()                          # the rules as data
```

`report.lines` (and `lines` in the report file, first) is the same list as a person reads it
(`jig.audit.groups`); `findings` and `unknowns` keep every pair, unchanged, and are what the fit
stage uses. `lines.about` says once what they are: findings about the CAD, which can be a design problem, a
modelling mistake, or already different on the real robot. The reply has the same sentence (`about`) before
the counts. In the lines:
- clashes in the saved pose of the same two shapes, in the same or the mirrored arrangement and equally
  deep, are one line with a count and every place; so are those of the same two components at other
  places along one shared axis (rollers on a shaft), equally deep and sharing the same volume. Equally
  deep is within 0.05 mm, or, when a depth is not known, the same shared volume within 5 %. Shapes and
  arrangements are compared by volume, moments and reach, not by name, and a part turned end for end is
  another arrangement;
- clashes in the saved pose between the pieces of one bought part are one `warning` for each arrangement of
  two pieces, equally deep, with `severity_of_each` and `bought_part`. Bought: an assembly named by its
  goBILDA or REV number and at most the vendor's own description of it, with no joint that moves the two
  pieces apart;
- findings, or unknowns, worded the same are one line with a count;
- the order within a severity: deep in view, deep with a hidden part, shallow in view, shallow with a
  hidden part. Shallow is measured under 0.1 mm deep; a depth that is not known counts as deep. Clashes in
  the saved pose are ordered among themselves by shared volume, whether or not their depth is known;
- a clash with a part asked about (`focus`) or a new part always has its own line, as found.
The counts of the lines add up to the number of findings. `jig.audit.groups.read(snap, report)` reads a
saved report the same way, without a new audit. The command's reply has the ten most serious lines and
is never over 8,000 bytes: every unknown when they fit (`unknowns`), else one row per kind with a count
and an example (`unknowns_by_kind`). It says how many blocker lines are not shown, how many of those
have a hidden part, and how many overlaps were counted as `touches`.

`audit.CHECKS` = interference, modelling, motion, clearance, combined, drivetrain, rules, mass, parts,
unknowns. They run in the order `audit.RUN_ORDER`: rules, mass and parts first, then the pairs of the
saved pose, drivetrain, modelling, motion, clearance, combined.

CLI:

```
jig audit <snapshot-dir> [--checks a,b] [--focus ID ...] [--floor-mm 3] [--preferred-mm 5]
          [--pictures DIR] [--out report.json] [--rules FILE] [--workers N] [--include-reference]
          [--exact-cap-s 20] [--motion-budget-s SECONDS] [--deadline-s 3300]
jig audit <snapshot-dir> --since <old-snapshot-dir or old audit-report.json>
jig audit score <report.json> <ground-truth.json>
```

The first prints compact JSON of at most 8,000 bytes: counts by severity, the ten most serious lines, the
unknowns (or one row per kind when they do not fit), the report path (default `audit-report.json` beside
the snapshot folder) and the time.

## Named poses (snapshot format 1.1)

The snapshot's named poses (team.json: starting, deployed, others) are checked like given poses
when the CAD can reach them. The pairs near each other in them are measured together, all poses in one go, in worker
processes and each within `exact_cap_s`, and so are the gaps beside parts that turn on their own axis; a pair past
the limit is the unknown `pose_pairs_not_measured` or `clearances_not_measured`. The starting-size rule is measured in the starting pose; with no
starting pose named, the saved pose is used and `starting_pose_not_named` is an unknown. A named
pose the CAD cannot reach (`modelled: false`) is the unknown `named_pose_not_modelled`, and a
part marked as differing from the real robot is the unknown `differs_from_real_robot`, so
neither is ever reported as passed. `checked.named_poses` lists them.

## Incremental audit (`--since`)

`incremental.audit_since(snap, since, ...)`, or `jig audit NEW --since OLD`. Every full audit
writes signatures into `checked.signatures` (per occurrence: geometry file hash, part
fingerprint, bodies and materials, placement, hidden, tags, parent; per joint; the team file,
rigid groups, notes and import issues) and the settings into `checked.settings`. With `--since`:

- the changed occurrences are the added, removed and changed ones, plus the parts a changed
  joint moves (before and after) and its two sides;
- the rerun set grows from them, until nothing more is added: the parts touching them before or
  after (box distance 0.5 mm), every occurrence of the same part, and every part of an old pair
  finding or unknown that involves one of them;
- interference, modelling, motion, clearance, combined and drivetrain rerun with that set as
  their focus (what is run again, not parts asked about: the touch floor holds for them, and the old and new
  touches are merged); rules, mass, parts and unknowns rerun in full (about a second); the default-material
  finding is about the whole robot's mass, so the modelling rerun gives it for the whole robot
  and the old one is not carried over;
- every other old finding and unknown of a pair check is carried over with
  `carried_over: true`, and ranking uses the sizes kept in `checked.finding_sizes`, so ids and
  order are those a full audit gives.

On a large connected robot the rerun set is most of the robot. By this rule, without running it, one
changed part of a real robot (1,608 parts with geometry) reached 1,052 to 1,190 parts (8 parts tried), so
the rerun is expected to cost nearly a full audit.

The audit runs in full, and says why in `checked.incremental.reason`, when the old report has no
signatures, the settings differ, the team file or rigid groups changed, the old audit had a focus,
or the old snapshot can no longer be loaded. `checked.incremental` lists what changed, the size of
the rerun set and what was carried over. `tests/audit/test_incremental.py` checks that the
report equals a full audit (same findings, unknowns, ids and order) for a moved part, a changed
joint limit and a changed material, and that a team-file change runs in full.

## Pictures

`pictures_dir` draws one PNG per finding with `jig.render`: the two parts labelled, whatever
hides the spot cut away (`cut="auto"`), a whole-robot locator in the finding's pose with the spot
circled, and the whole finding as a wrapped caption ("mm³" is written "mm3": the render font has
no superscript digits).

## A finding

Exactly the contract's keys: id, check, severity (blocker | warning | note), confidence
(measured | sampled | inferred), parts, names, pose, numbers, limit, hidden_involved, picture,
summary. Every number key ends in its unit (`_mm`, `_mm3`, `_deg`, `_g`) or in `_count`; the one
exception is the rules limits `motors_max` and `servos_max`, named as in the rules file.

## The checks

Each is a module in `jig/audit/checks/` with `run(ctx, report, enabled)` and can run alone.

| Check | Method | Finds |
|---|---|---|
| interference | box tree pairs within 0.05 mm, then the contact stages below; shared solid for pairs at 0 | overlaps in the saved pose. Every touching pair is listed in `checked.interference.contacts` with its kind; intended overlaps (press fit, thread) are counted and listed |
| modelling | shaft/bore round faces; contact graph; volume and placement equality; materials | a shaft off its bores' axis (offset, overlap, gap to the mounts); parts or groups that touch nothing (gap to the nearest part); duplicate bodies or occurrences; parts at the design's default material (one finding for them all, heaviest first, with the mass they carry) |
| motion | each degree of freedom through its range, every moving part against everything its swept box reaches, by conservative advancement | clash range (start and end to 0.001 mm of travel), deepest point, overlap depth and volume, step used |
| clearance | the motion sweeps' closest approaches; belts split into runs | moving parts below the floor (warning) or the preferred clearance (note); each belt run's clearance |
| combined | two joints at once, branch and bound on swept boxes | clashes and clearances under the floor that neither joint makes alone: worst pose, clash range of each joint, or the closest pose |
| drivetrain | pitch radii from round faces, tooth counts from names and part numbers | belt length against centre distance; gear mesh distance; two driven shafts on one belt; parts that wrap round two or more parallel axes like a belt but are not named as one (unknown `possible_belt`) |
| rules | exact extremes in the saved pose; every joint through its range | starting size, expansion size and height, motor and servo counts, motors not on the legal list (unknown when the part number is missing) |
| mass | body masses from the snapshot | total, centre of mass, by top-level subsystem (in `checked`); parts with no mass are an unknown |
| parts | each bought goBILDA or REV part against its published size, mass and channel bores (`jig.parts`, docs/modules/parts.md) | a part modelled at another size than the vendor's; part numbers not in the library, and numbers drawn as assemblies of pieces, are one unknown each |
| unknowns | the motion model, the manifest, the notes | joints with no limits, joints locked at one value, suppressed joints, parts tagged as differing from the robot, import issues, notes that contradict the CAD (note value, CAD value, difference) or that the audit cannot check |

## Contacts and overlaps (how a touching pair is classified)

From the exact distance, the shared volume and the round faces of the two parts:

- `shaft_in_bore`, `screw_in_hole`, `belt_on_pulley`, `on_floor`, `contact`: touching, no volume.
- `press_fit`: coaxial (axis offset at most 0.01 mm) with radial interference at most 0.1 mm.
- `thread`: a fastener coaxial with its hole, interference up to a quarter of its radius.
- `misaligned_fit`: a shaft of the bore's size (diameters within 0.1 mm) whose axis is off; reported
  by the modelling check as one finding per shaft.
- `duplicate`: the same component at the same placement, or equal volumes overlapping 99.9 %.
- `clash`: anything else that shares volume. A blocker, or a warning when one part is a flexible
  material (rubber, TPU, foam, ...), which may be meant to deform.

## Do two parts overlap? (`jig.audit.shared`)

One function decides it for every check: the pair stage, sweeps, combined searches, clash depths, a
part's own bodies, `jig measure`, and the part and fit stages of `jig check` (keep-outs, a
screwdriver's path). The kernel's boolean alone cannot be trusted to say "no": where faces nearly
coincide it can return nothing, with or without a warning (four pairs of a real robot, up to 217 mm3),
and by default it raises tolerances inside the shapes it is given, which spoils later booleans on
the same shape. So:

1. `geom.boolean_common`: OpenCascade's boolean, non-destructive, body by body, and "not proven" when
   it reports an error or a warning. A volume it is sure of is the answer.
2. When it finds nothing, or is not sure, the parts' closed triangle meshes (0.03 mm; only a watertight
   mesh is used) are asked. A point deeper in both than a mesh can stray (0.045 mm) is inside both
   parts: they overlap. The boolean is tried again with a small tolerance and a nudge of a few
   micrometres; if none agrees with the meshes' volume to 10 %, theirs is reported, `approximate`.
3. One mesh drawn in by 0.06 mm that shares nothing with the other shows that no overlap is deeper than
   0.17 mm: the parts touch, and the contact says so (`overlap_below_mm`).
4. Neither can be shown, or a part has no closed mesh: the boolean tried again counts by itself only for the
   separate pieces it finds that are thicker than its own nudge or tolerance can make them (5 times it, and at least
   0.005 mm; a nudge makes a sliver of every flat contact).
5. Failing that, one part is moved a little, both ways along the normals of the faces where the two meet and along both
   parts' axes. Wholly clear after 0.005 mm (the touch floor): they touch, and no overlap is deeper than that. Clear only
   after a larger move, up to 0.1 mm: not measured, but bounded by the least such move. In the audit that is the
   unknown `overlap_not_measured` with `overlap_at_most_mm` ("if they do, it is by at most x mm"); the pair is swept
   and searched like one that touches. No single move frees a pin in a hole of its own size: there the
   meshes decide, or it stays unknown.
6. Otherwise not known: `overlap_not_measured` in the audit, an unknown check in `jig check`, null with a reason in
   `jig measure`.

Volumes from meshes are exact for the meshes: `jig.audit.meshsolid` integrates over the pairs of
triangles whose shadows overlap. A sweep of two parts with small meshes asks them at every sample where
the boolean finds nothing; for larger ones each touching stretch is checked at both ends and in its
middle, and if one is an overlap the sweep is walked again asking everywhere.

In the pair stage every pair is asked by this one rule, with the whole of `exact_cap_s` at once. A shorter first limit for
parts with many faces was tried and taken out: the first pair that uses a part pays for loading and preparing it, a
stopped pair costs its worker all of that, and so on slower machines most of such pairs ran past the short limit, one
after the other, though none needs the whole one. A pair that runs past the
limit is asked without the kernel (`shared.without_kernel`): an overlap only where the meshes show one for
certain, its volume `approximate`; a touch only where the 0.005 mm move frees the two; otherwise unknown, with the
bound that is known. A touch that rests on the 0.005 mm move is swept and searched as drawn flush, like an overlap under the
touch floor (`Ctx.for_pair`). The closed meshes are made once per audit and shared between its processes through a
temporary folder; a process that cannot read or write there makes its own.

## Which joint values are looked at (`jig.audit.reach`, `jig.audit.firsthit`)

`reach.near_ranges` gives every joint value at which two parts can come within a distance, at once, from
their mesh patches in cylindrical coordinates about the joint's axis (decision 015 says why it cannot miss).
Sweeps sample only those. A joint with limits is swept through them. A rotation with no limits is searched
only as far as it turns freely (`firsthit.search`): pairs in the order in which they can first be near, on each
side, up to the first clash. `checked.motion.joints[label]` then has `free_range`, `first_hits` and
`beyond_free_range` (`clash` and `may_clash`: moving part, part it meets, angles), and one warning
sums up the last. A closest approach found on the way is an exact distance, true to within half a sweep's step and what the meshes stray (`to_within_mm`, 0.5 to 0.68 mm: the
parts may come nearer by no more than that between two measured angles); "at least 5 mm" is strict. A clash thinner than the touch floor is a finding but ends no free range. When the sweep of a first part hit is not
done, the clash is reported without its depth; when something on the way was not measured, the warning says "as far as
measured" and for how many pairs, and `free_range_measured` is false. Pairs that touch in the saved pose, meshing gears, belts, and pairs with a focus or changed
part are swept over the whole turn and reported on their own.

Two joints together (`jig.audit.slices`): one joint is cut into slabs; in each it is held at the middle, and
`reach` gives the values of the other at which the parts can come within the clearance floor plus the most
a point moves in half the slab. An empty slab is clear for all its values; one that is not is halved, down to
2 mm of travel. The branch-and-bound search covers only the values left. Joints with no limits take part
over their free range.

## What the audit cannot be sure of, and how it says so

- Joints with no limits (or a limit at one end only): an unknown `joint_no_limits`. A rotation with no
  limits is checked as far as it turns freely (with `--focus`, through a full turn), one with a single limit
  through a full turn from it; a slide is not swept at all. A joint in a closed loop cannot be moved
  on its own and is not swept: `joint_not_movable_alone`. Suppressed joints: `joint_suppressed`.
  Problems the import recorded in the manifest: `import_issue`.
- Joints locked at one value in the CAD (min = max): an unknown `pose_not_modelled`; their other
  positions are not checked.
- The starting pose: the snapshot has no named starting pose, so the starting size is measured in
  the saved pose and `checked.rules.starting.pose` says so.
- Sampled results carry `confidence: "sampled"` and give their step: motion clashes report
  `step_while_touching_*`, combined clashes `resolution_mm`. A clash narrower than the
  conservative-advancement bound cannot be missed (the bound is a guarantee for the moving part's
  swept box radius), but the deepest point is found by search, not proven.
- Saved-pose contacts (`jig.audit.contact`, used by `Ctx.pairs()`), built for dense robots
  where box-near pairs number in the thousands and a whole-part exact distance on threads, tyres
  or plates full of holes takes minutes:
  1. Mesh: the snapshot's coarse meshes, in chunks of 128 nearby triangles, go through
     OpenCascade's triangle proximity search with the window contact tolerance + 1.5 x (both mesh
     tolerances). No chunk within the window: the parts do not touch. The window allows each
     mesh 1.5 times its tolerance from its surface. A part whose coarse mesh is not closed (a face did
     not mesh, or not whole) is meshed again, and what still fails is covered by the untrimmed patch of
     surface or the face's box (`contact.covering_mesh`), so a gap never reads as "nothing there".
  2. Faces: the faces whose boxes meet a near chunk, less those whose surfaces alone keep them apart
     (coaxial cylinders, parallel planes), are meshed finely (0.03 mm, once per face; a face that will not
     mesh is stood in for by the patch of surface it is trimmed from). OpenCascade's triangle search
     names those that may be within the tolerance plus both meshes' deviation: it misses none, but
     names some that are not. The triangles of the named faces are measured in numpy (`trimesh.py`: box
     trees walked together in blocks of bounded size, a separating-axis test, then exact
     triangle-to-triangle distance). A face pair's triangle distance less both meshes' deviation is a
     lower bound for it; face pairs are measured exactly (OpenCascade) in order of triangle distance
     until that bound passes the best distance found or the contact tolerance, and the search stops at
     the first zero. When the kernel cannot measure one of them, the whole parts are measured; if that
     fails too the pair is unmeasured. A part imported as a mesh (mesh-only) is its own triangles:
     between two such parts the triangle distance is the answer.
  3. Containment: surfaces that never meet are apart unless one part lies wholly inside the
     other (point-in-solid test for each solid whose own extreme points all lie in the other's box; when only
     some of a part's solids are inside, the shared volume is measured).
  4. Overlap of parts at zero distance: `jig.audit.shared` (next section).
  Pairs of the same two components in the same relative placement are checked once. Each pair's
  distance check and its overlap boolean run in worker processes under a CPU-time limit
  (`exact_cap_s`, default 20 s, with 10 times that in wall time as a backstop), also when there is only one: a boolean
  can take many minutes, and only a worker can be stopped; a pair past it is
  kept as a possible contact (`kind: "unmeasured"`, so no part is called floating for want of
  it) and reported as an unknown `contact_not_measured` or `overlap_not_measured`, grouped by the
  two components, never as clear. A worker past its share of 3.5 GB (all workers and the main
  process together) after a task drops its geometry caches, and is replaced if that does not
  bring it under (fewer workers when the budget cannot give each 0.5 GB). If the workers and the main
  process pass 3.5 GB while tasks run, the largest worker is stopped and its task runs again at the
  end with nothing beside it; one that does not fit even so is cut off like one past its time. Memory is
  counted as what each process holds, in RAM, compressed or swapped out (macOS: physical footprint;
  Linux: its own resident pages plus swapped ones, without the library files it maps; Windows: private bytes, which also count memory committed and never touched), and looked at every 0.1 s while tasks run.
  The main process drops its own geometry before workers start when it holds over a quarter of the
  limit. Tasks that run in the main process (`workers=1`, an overlay) have no memory limit. `checked.run.worker_processes`
  counts the workers started, retired, stopped for memory, run again alone, stopped at their limit and
  lost; `checked.run.memory` says how memory was counted, and why when the system did not give the
  footprint and the resident size had to do. A
  worker process that is killed or crashes costs only the task it had: that is an unknown which says
  the process ended, with its signal or exit code, and the audit goes on. An error raised inside a task (a
  bug in Jig, a kernel failure, no memory) also costs only that task: an unknown with the error's type,
  file and line. They are counted in `checked.task_errors` (with the traceback) and in the reply's
  `task_errors`; the same error in more than a quarter of a stage's tasks is `internal_error`, near the
  top of the reply. `JIG_DEBUG=1` raises instead. `checked.interference.pair_stage`
  has the counts and the CPU seconds of each stage.
- Floating parts: the coarse meshes give each loose group's few possible nearest parts; those gaps
  are then measured exactly, each within `exact_cap_s` and all within 60 s of CPU per worker. A gap
  cut off is reported from the meshes with `gap_within_mm` (how far off it can be) and a sentence
  that says so; the part is reported as floating either way.
- Motion and combined sweeps measure distance with `contact.distance`: two parts of few analytic
  faces (at most 20,000 face pairs) by OpenCascade directly, as before; heavier parts by a
  lower bound from their mesh boxes, then from the exact distance between their coarse meshes
  (a branch-and-bound walk of both box trees), less both mesh deviations, and only within the
  window (the clearance threshold plus one step for motion, the floor plus the cell's reach for
  combined) by the stages above. Conservative advancement and the combined search's pruning need
  no more than a lower bound; closest approaches within the window are exact. A part wholly
  inside the other is at distance 0. `checked.motion.*.distance_calls` counts every distance,
  `exact_distance_calls` the exact ones. A pair that never comes within the window has no
  closest approach in `checked["closest"]` (its `closest_approach` in `checked.motion` is marked
  `at_least`).
- Each motion sweep and combined search runs in a worker under a CPU limit of 10 x
  `exact_cap_s` (200 s by default). One stopped there, or a combined search that used its
  4,000 distance evaluations without settling, is an unknown (`sweep_not_finished`,
  `combined_search_not_finished`, grouped by joint(s) and the two components), never a pass.
- **A joint on a way between two grounded parts is not swept.** All parts grounded at the top level are
  one fixed body, so such a joint closes a loop through the ground (`joint_not_movable_alone`, which
  names both parts: a CAD that grounds two where one is really fixed should unground the other). A part
  grounded inside an assembly is fixed to that assembly and moves with it.
- **A calculation that fails is an unknown, not "no clash".** A shared volume the kernel cannot
  compute makes the pair unknown unless a clash is measured anyway: `overlap_not_measured`,
  `sweep_boolean_failed`, `pose_pairs_not_measured`, and `combined_search_not_finished` with the
  reason "shared-volume boolean failed during the combined search". The combined search descends
  into its 20 nearest leaves and splits every other leaf that could hold a clash until one is found or
  excluded, with as many evaluations again as the search; leaves left over also make it unfinished
  (two parts that pass a fraction of a millimetre apart over a wide range of both joints: their
  clearance is reported too). `checked.combined.not_settled` lists those pairs. Joined parts are measured at the
  leaf's centre and corners, so a clash of two joined parts smaller than that spacing (2 mm of
  travel) can still be missed.
- A pair that overlaps in the saved pose without being a clash there (a press fit, a thread) is not
  swept; unless the joint only turns it about its own axis, that is the unknown
  `overlapping_pair_not_swept`. An unknown that lists only the first parts (20 or 40) gives their
  number in `numbers.parts`.
- The motion sweeps together, and apart the combined searches, may use `motion_budget_s` of CPU
  on each worker (`--motion-budget-s`; a number holds always, 0 is no limit). When it is not given there is none
  where workers can be used: each sweep has its own limit there, and the deadline, if any, ends them all. In one process
  nothing stops a sweep, and it is 600 s, the spec's 10 minutes, with `workers=1`. For an overlay (the fit check) it is
  600 s for each worker the machine would have, though only one process works.
  Sweeps run cheapest first (pairs apart in the saved pose before pairs touching, then by the
  path length of the fastest point), then the free ranges of joints with no limits (the joint with the fewest pairs first), and last the pairs that
  such a joint drives and that touch already, gears and belts, over the whole turn: they take longest and end
  no free range. Those not started when the budget is spent are one unknown
  per joint (`sweeps_not_run`, with the count), and combined searches likewise
  (`combined_search_not_finished`). On the owner's real robot (6,186 sweeps, two joints turned a
  full turn for want of limits) more than half the sweeps hold a sliding contact or a clash for
  most of a turn, sampled every 1 mm of travel: 35 s to several minutes each.
- **Deadline.** The whole audit has a wall-clock deadline (`deadline_s`, `--deadline-s`; default
  3300 s, so that it ends within the hour; 0 or None: no limit). Each stage has a share of it
  (`audit.SHARES`, the pairs of the saved pose the largest), and time a stage leaves goes to the
  later ones. At the end of its share a stage starts no more work and its running workers are
  stopped. What is left is a counted unknown with the reason "not measured: deadline"
  (`pairs_not_measured`, `sweeps_not_run` per joint, `clearances_not_measured`,
  `combined_searches_not_run`, `pose_pairs_not_measured`, `bodies_not_compared`), never a pass, and
  the least serious findings go without a picture. `checked.deadline` has `cut_off`, the counts and
  a one-line summary, which the command's reply repeats as `cut_off`. The report is written in
  full either way. Work in the main process (classifying the contacts, one belt, one picture)
  cannot be stopped, so the audit may end past the deadline, and a kernel call that hangs there holds it
  for good. In one process
  (`workers=1`, or an overlay) it ends at the next task. An audit that was cut off is no base for
  `--since`: that runs in full.
- The depths of all clashes share 120 s of CPU per worker and have a share of the deadline of their own
  after the pairs. One clash of every arrangement comes first, largest first, then the repeats; a clash
  whose depth was not measured is reported with its volume and the reason.
- The touch floor: an overlap under 0.1 mm³ whose measured depth is under 0.005 mm, and each separate piece
  of it no thicker than that (twice its volume over its surface), is two surfaces drawn in one place. It is
  a touch, listed in `checked.interference.overlaps_counted_as_touches`, not a finding. The motion sweeps
  and combined searches check the pair as if it were drawn flush, with one part moved out by that depth
  (`Ctx.for_pair`), so a clash on the way is found as for any two parts that touch. Moved out of
  one face the part may meet another it is drawn flush with: on the way, pieces that are slabs thinner than
  the floor as drawn are touches too, and end neither a sweep nor a search. Known limits: a thin overlap on two
  faces at once in the saved pose (a tongue in a slot, a square peg, a right angle) has no single direction
  that clears it, so it is a finding with too large a depth; and a part that sits between two faces while it
  hits a third is reported too deep. An overlap whose depth was not measured is a finding, and so is one of a part asked about
  (`focus`) or a new part.
- A pair that already clashes in the saved pose is not swept or searched: `clashing_pairs_not_swept` is an
  unknown for each joint that moves such a pair, as moving it may go deeper or hit elsewhere.
- A possible belt is a band whose name does not say so: it runs over a different part on each of two axes
  or more, keeps one thickness round them, closes a loop, and is not a piece of a bought part with what
  it wraps. Other parts that wrap round faces (cases, circuit boards) are in
  `checked.drivetrain.wraps_that_are_no_belt` with why.
- Belt length is checked only for a belt on exactly two pulleys with a pitch length and pitch it
  can read; otherwise an unknown `belt_length_not_checked`. Gear mesh needs tooth counts from names or
  part numbers; otherwise `gear_mesh_not_checked`.
- Notes: a claim with a length is measured; angles and claims with no part references are
  reported as `note_not_checked`, never as agreeing.
- Mass: parts with no body mass are counted in an unknown `mass_unknown`, never as zero.
- Motors with no part number: `motor_not_identified` (legality not checked).
- Parts tagged as differing from the robot (`differs`, `not_as_built`, ...): the format has no
  field for this yet, so only tags are read.
- Flexible parts that overlap are warnings, not blockers: the CAD cannot show whether deforming
  is intended.
- The combined check reports clashes and clearance under the floor that only two joints moving
  together bring (a warning with `clearance_mm` and the pose), and adds those closest approaches
  to `checked["closest"]`. Pairs joined in the saved pose, and pairs one joint alone already
  brings under the floor (the motion check reports those), are searched for clashes only. The
  floor search costs about 70% more exact distance calls than clashes alone (test robot: 2,044 to
  3,448 clean, 5,668 to 9,732 faulty; 3 to 5 s more per whole-robot audit).

## For the pipeline (fit stage)

- `report.checked["closest"]`: for pairs that move relative to each other and involve a focus
  occurrence, the closest approach over the motion sweeps and the given poses:
  `{parts, clearance_mm, pose, points_mm}` (0 when they clash). Pairs joined in the saved pose
  (a shaft in its bore) are left out.
- `report.checked["closest_search_mm"]`: how far it looked (the larger of floor and preferred).
  No entry for a pair means it never came closer than this.
- Overlays run in-process (worker processes load a plain snapshot from its folder only).
- Belt runs and parts that turn on their own axis are in `closest` too.
- With a focus, the motion, combined and clearance checks examine only pairs that involve a
  focus occurrence (a fit-stage call on the test robot takes about 7 s, against 40 s for the whole
  robot). `checked["run"]["focus_joints"]` lists the joints that move a focus part or bring
  something near one; an unknown is kept when it names no parts, names a focus part, or names one
  of those joints (so a joint with no limits that moves a new part is reported to the pipeline in
  the audit's own words).
- Given poses: two parts are moved relative to each other in a pose when their placements
  changed differently (not when their boxes changed: a round shaft turning keeps its box). Parts
  that move together keep their saved-pose relation and are not re-measured. A pair that touches or
  overlaps in the saved pose is checked for clashes only, and reported unless the overlap is the
  saved one: in the same place, no larger, and reaching no further (0.05 mm). Parts that come into contact in the
  pose without sharing volume are a clearance of 0.
- A slide with an open end is not swept; its `joint_no_limits` has `numbers.not_swept`, and the fit
  stage takes a clearance that slide can reach as unknown.

## Errors

Every JigError from `jig audit` says what to do next in `fix`. `next_step.py` holds the fixes for
errors from the modules the audit and the pipeline call (snapshot loader, overlay, kinematics);
`with_next_step` adds them at the command line.

## Names

`kinds.py` classifies parts by name. A belt guard, cover, tensioner, clamp or mount is not a
belt; a chain guard or tensioner is not a chain; a pulley cover or mount is not a pulley.

## Files

`__init__.py` (run, score, load_rules), `shared.py` and `meshsolid.py` (what two parts share), `reach.py` and `firsthit.py` (which joint values are looked at), `context.py` (Ctx: shapes, placements, boxes, pairs and
their classification), `geom.py` (OpenCascade helpers: distance, common, overlap depth, round
faces), `sweep.py` (one moving part against one obstacle through a range), `parallel.py`,
`report.py`, `pictures.py`, `scoring.py`, `kinds.py`, `next_step.py`, `cli.py`, `checks/*.py`,
`rules/ftc-2026-2027.json` (from `plugin/skills/ftc-rules/references/2026-2027.md`).

Tests: `engine/tests/audit/` (closed-form geometry, the bench-arm assembly in `assembly2.py`
check by check, the test robot scored; the test-robot tests are marked slow).

Decision record: docs/decisions/006-audit-sampling-and-contacts.md.
