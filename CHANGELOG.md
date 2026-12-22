# Changelog

What changed in each version of Jig, newest first. Dates are when the work landed on `main`.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[semantic versioning](https://semver.org/) (while the version starts with 0, any release may
change how things work).

## [Unreleased]

Nothing yet after 0.1.0.

## [0.1.0] - 2026-12-22

The first release. Jig is an engineering partner for robot design in Claude Code: it reads your robot from
Fusion, checks it, and designs parts against a brief you approve, with measured numbers.

### What it does
- **Reads your robot.** A read-only Fusion script saves the robot's parts, joints and materials as a
  snapshot. Jig then compares each part with Fusion's own numbers.
- **Audits it.** `jig audit` looks for clashes in the saved pose and as the joints move, one or two at a
  time, tight clearances, modelling mistakes, bought parts drawn at the wrong size, and FTC rule limits. The
  answer is a list of at most ten lines, the most serious first. Problems that repeat are one line with
  a count; the report file has every one.
- **Designs parts.** You talk it through with Claude and approve a brief. The engine builds the parts and
  checks them alone, on the robot, and against the loads.
- **Hands them over.** Pictures, drawings, a print plate, STEP, STL and 3MF, and scripts that rebuild a
  part in Fusion and place it in a copy of the robot.
- **Says what it does not know.** Whatever was not measured is listed as **unknown**, never as clear.

On the made-up test robot the audit finds all 14 planted faults with their numbers, and nothing on the
clean one. Start with the [guide](https://github.com/amrbhimani/Jig/blob/main/docs/guide/getting-started.md).

### What nobody has tried yet
- A whole design conversation with a real user, from the first question to a part in Fusion.
- A second team. Only Jig's author has installed it and imported a real robot.
- Printing a part designed with Jig and mounting it on a robot.
- A laptop with 8 GB of memory. Every number comes from a 16 GB Mac or a CI machine.

### Known limits
- **The CAD may differ from the robot.** Every finding is about the CAD. A clash can be a design problem, a
  modelling mistake, or already different on the real robot. Check it on the robot before you act, and mark
  parts that differ (`jig snapshot differs`).
- **A large robot takes about an hour, a little more than the default time.** The audit stops itself after 55
  minutes and lists what it did not measure. On a real robot of about 2,000 part occurrences, with a 16 GB Mac, that
  left out 26 motion sweeps, nearly all of parts that touch already. Five clashes in the CAD, up to
  9.5 mm deep, were among what was not measured. With `--deadline-s 7200` the audit finished by itself after 59
  minutes, left nothing out for want of time, and found all five. So give a large robot more time, above all
  when the reply says `cut_off`. The team has checked none of the findings.
- **More time does not help everywhere.** On that robot 10 sweeps of touching parts ran into their own limit of
  200 s, and in 5 more the geometry kernel failed in part of the sweep. They are listed as unknown.
- **Parts that touch may overlap a little.** Where the geometry kernel finds no overlap and only the parts'
  meshes agree, up to 0.17 mm can still be there. The report gives the bound for each pair.
- **A thin overlap on two faces at once can be a false blocker, or too deep.** This happens when a part is
  drawn a few thousandths of a millimetre into both sides of a slot or a corner. In one test 0.002 mm was
  reported as 2.00 mm. No clash is hidden by this.
- **A joint with no limits is checked only as far as it turns freely**, to the first part it hits on each
  side. Clearances past that are not measured. The nearest distance it reports on the way can be up to 0.5 mm
  too large, or 0.68 mm for some parts; "at least 5 mm" means nothing comes nearer. A slide with no limits is not moved at all. Set the limits
  in Fusion.
- **Two parts that already overlap are not checked in motion.** The report says so, as an unknown. An overlap
  you accepted stays accepted, with a sentence that its growth in motion was not checked.
- **Two joints moving together:** a clash between two parts that touch can be missed when it is smaller
  than 2 mm of travel.
- **`jig check` says little about problems that were already there beside a new part:** a team note that
  contradicts the CAD, a bought part drawn at the wrong size, a clash between two old parts. Audit the
  whole robot before you approve a brief. The plugin's planner is told to name these to you first.
- **In rare cases an audit can run past its deadline.** Most measurements run in worker processes and are stopped
  in time. A few single ones are not: belts, the saved gap of a motion finding, a misaligned shaft. With one
  worker none is, and neither is the fit check of `jig check`. If the geometry kernel hangs in one of
  these, nothing stops it: end the command yourself and audit fewer parts at a time.
- **The memory limit (3.5 GB) covers the audit's worker processes only.** The fit check of a new part
  and an audit with one worker have no limit. The limit is checked ten times a second, so a
  very fast check can pass it for a moment.
- **A part grounded inside an assembly is taken to move with that assembly.** Autodesk's documentation does
  not say so either way, and it has not been checked in Fusion.
- **On a cut-off audit, more clearances may be unknown than necessary.** The audit names at most 40 parts it
  did not measure. `jig check --audit-deadline-s` gives it more time.
- **Some bad input gets a general error**, or is accepted: impossible numbers for some options, damaged
  brief locks, odd dates and approvers in `jig brief freeze`.

More are in [limits](https://github.com/amrbhimani/Jig/blob/main/docs/guide/limits.md), and every measured
number is in [STATUS](https://github.com/amrbhimani/Jig/blob/main/docs/STATUS.md).

### Planned for 0.1.1
First, an audit that always ends on time:
- Run the measurements that nothing can stop today in worker processes too, those of `jig check` included, so
  that the time and memory limits cover them all.
- Keep the worker processes from one step of the audit to the next. Starting one takes about half a second, which
  small robots feel most.

Then speed on a large robot. The two times are estimates from one full audit of 50 minutes; what the other items
save is not known.
- Search for the first parts hit by all joints together (about 5 minutes less), and measure clash depths with all
  workers (about 2 minutes less).
- Keep the results of pairs and sweeps between audits, so that after one changed part you wait only for
  what changed, not nearly as long as for a full audit.
- Check the inside of bought assemblies last, or only when you ask. What is left out is counted as not
  checked, never as passed.
- Follow touching parts through a joint's travel on their meshes, and use the exact shapes only where the meshes
  cannot tell.
- Look at every joint once before any joint gets a second, longer look, so that a short audit says something
  about each joint.
- Go back at the very end to the motion checks that were left out, with the time that is left.
- Check your own parts and the parts that joints move first, so that a 10 minute audit answers what you
  asked. The whole audit takes as long as before.

After that:
- Judge a thin overlap one face at a time, and measure a clash's depth without the faces it only touches.
- Give a tighter bound than 0.17 mm where moving a part by 0.005 mm frees it.
- Say "15 clearances between 3 and 5 mm" in one line instead of 15.
- Fold overlaps inside a bought part into one line per part number (57 lines for 14 numbers on one robot).
- Say in the fit result what is already wrong with a new part's neighbours: notes, sizes, clashes.
- Check in Fusion how a part grounded inside a turning assembly behaves, and the ground-to-parent setting.
- Bring a robot like a real one (1,000 parts, dense) under 2 minutes.
- Limit the snapshot's cache of exact shapes by memory, not by file size.
- Check the remaining bad input by name, and test the commands not yet swept.
- Walk the plugin's design conversation with a user, and an audit of over 10 minutes in a real session.
- Four small faults: the candidates script must be run until complete, not once; an unread part is not
  always named; the cut-off line counts pictures; the list of searches out of budget includes some the
  deadline stopped.

### If you used Jig before this release
**Install the plugin again.** Its version was already 0.1.0, and Claude Code does not replace a plugin
whose version has not changed:

```bash
claude plugin marketplace update jig
claude plugin uninstall jig@jig
claude plugin install jig@jig
```

Then start Claude Code again. If you installed the engine itself, run the install line in the README again.

**Audit your robot again**, in full, without `--since`. Earlier versions could miss real clashes:
- The geometry kernel sometimes said "no overlap" for parts that do overlap. 12 such pairs were proven on the
  dense test robot, and 19 among 1,000 pairs checked on one real robot.
- A calculation that failed or was skipped could be read as "no clash".
- A focus on an assembly left out the parts inside it.

Run `jig check` again too, for parts you have not printed yet.

**A snapshot prepared before 2026-12-16 (format 1.0) has to be prepared again once.** It needs no Fusion:
`jig snapshot prepare <folder>`. The audit asks for it when a part's mesh has a gap. `jig snapshot info`
shows the format. On a real robot of about 2,000 occurrences it took 107 s and 2.0 GB of memory, on a 16 GB Mac.

### History before this release
For those who used Jig from `main`, newest first.

#### Changed: the audit's list is one a person can read (2026-12-22)
- Clashes that repeat are one line with a count and every place: the same parts left and right, mirrored,
  or along one shaft. Overlaps between the pieces of one bought goBILDA or REV part are warnings, one line
  for each arrangement of two pieces. The report file still has every single finding.
- The printed reply is at most 8,000 bytes: the ten most serious lines, and one row per kind of unknown
  when they do not all fit.
- `about` says once that the list is about the CAD, not the real robot.
- An overlap under 0.1 mm³ and under 0.005 mm deep is two surfaces drawn in one place. It counts as a touch
  and is listed as one. The parts are still checked in motion. For a new part or one in `--focus` it stays
  a finding.
- Clash depths have a share of the deadline of their own, one of every arrangement first.

#### Changed: the fit check says what it could not settle (2026-12-22)
- **Linkages.** Joints that close a loop cannot be moved one at a time, so a linkage is not swept. If one of
  its parts could reach the new part, the clearance is unknown (`closed_loop_not_swept`).
- **Unread parts.** If the import could not read a robot part that stands near the new part, or could be moved
  near it, the clearance is unknown (`neighbour_not_read`). So are tool access and keep-out zones there.
- **Parts that differ.** A robot part you marked as different is named when the new part mounts to it,
  touches it or comes near it, with your reason (`differs_nearby`).
- The nearest part it names is one that really moves against the new part.

#### Changed: how grounded parts move (2026-12-22)
- Parts grounded at the top level are one fixed body. A joint between two of them cannot move alone, and is
  an unknown that names both. A part grounded inside an assembly moves with it.

#### Changed: a snapshot from a newer Jig says so (2026-12-22)
- A snapshot file with a field this version does not know is refused with `snapshot_newer`: the error names the
  field and says to update Jig or to import the robot again. Snapshots of earlier versions load as before.
  In `team.json`, which is written by hand, an unknown field is still reported as a slip.

#### Changed: a joint with no limits is checked over its free range (2026-12-21)
- A rotation with no limits is no longer swept a whole turn through the robot. `jig audit` finds how far it
  turns freely from the saved pose, reports the first part it hits on each side as before, and measures
  every clearance in between. What it would hit past that is one warning per joint that asks for the
  joint's limits in Fusion; the report lists every pair with its approximate angles
  (`checked.motion.joints`, `free_range` and `beyond_free_range`). See docs/decisions/015.
- The closest approach on the way says how sure it is: the parts may come nearer by `to_within_mm` (0.5 to
  0.68 mm). "At least 5 mm" is said only when nothing is nearer.
- When time runs out, how far the joint turns has been measured first. Left out first, as unknowns, are the
  whole-turn sweeps of parts that touch already, gears and belts.
- A new or changed part, or a part in `--focus`, is still a finding of its own over the whole turn.
- Sweeps sample only the joint values at which two parts can come near each other, found all at once.
- Two joints moved together: most pairs of parts are shown to stay clear in slabs of one joint's range, without
  a search, and the rest are searched only where they can come near (`pairs_shown_clear_by_slices`). A
  joint with no limits is searched over its free range. A finding no longer says that each joint alone is
  clear when that sweep did not finish.
- With several workers the motion sweeps no longer have a time budget of their own: only the audit's deadline
  ends them, unless you give `--motion-budget-s`. With one worker, and in `jig check`, the budget stays.
- `jig audit --since` a report of an earlier version runs in full once.

#### Fixed: parts that overlap could be reported as only touching (2026-12-21)
- The geometry kernel sometimes says that two solids share nothing when they do, without an error:
  where faces nearly coincide, and for a part whose own bodies overlap. It also altered the shapes it
  was given, so that later volumes could be wrong. The audit took such a zero as a contact, and
  `jig check` could pass a filled keep-out or a blocked screwdriver path. 12 such pairs were proven on
  the dense test robot. On one real robot there were 19 among 1,000 pairs checked; one shared 217 mm³.
- Every check now goes through one function that never changes its inputs and, when the kernel finds
  nothing or is not sure, asks fine closed meshes of the two parts. A certain overlap is reported,
  marked approximate when only the meshes can measure it; a contact says how deep an overlap is ruled out
  (`overlap_below_mm`: 0.005 mm where a move of that size frees the parts, 0.17 mm where only their meshes
  tell); and what cannot be told is unknown, never clear, with the most it can be where that is known.
- Two faces whose distance the kernel cannot measure no longer make their parts "apart".
- A contact or a clash at a face that is missing from a part's coarse mesh is found. Some faces of real
  parts do not mesh, and the audit's first stage took the gap for empty space. 26 of a real robot's 365
  parts have such a gap; none of their 470 close pairs had been missed. It holds for snapshots prepared
  before this version. Only one of format 1.0, which has no exact part boxes, has to be prepared again,
  and the audit says so. `prepare` now records the number of faces left out (`geometry.faces_not_meshed`),
  and the audit lists the parts (`checked.interference.pair_stage.open_meshes`).

#### Added: the fit check asks about a new part that rubs (2026-12-21)
- Parts that touch in the saved pose count as joined, so no clearance is measured between them. When a
  joint moves a robot part against a new part it touches, the check still passes but now asks "a
  bearing, or a rub?" (`moving_contacts`). Record a contact that is meant in the brief's
  `intended_contacts`.
- A joint that the CAD locks at one position, but that could reach the new part in another, is named under
  `positions_not_checked`.

#### Fixed: a failed or skipped calculation is never "no clash" (2026-12-21)
- When the geometry kernel could not compute the volume two parts share, some checks went on as if they
  shared none: the search over two joints, named poses, and one part inside another. The pair is now an
  unknown, unless a clash is measured another way.
- The search over two joints splits every range that could hold a clash until one is found or excluded.
  What it does not settle is an unknown.
- Two cases that were skipped without a word are now unknowns: a pair that already overlaps in the
  saved pose without being a clash there (a press fit, a thread) and then moves, and a slide with an
  open end.
- An unknown that lists only the first parts gives the full number of parts.
- Known gap: a clash between two joined parts that is smaller than 2 mm of travel can still be missed in the
  search over two joints.

#### Fixed: the audit's memory limit counts what a process really holds (2026-12-21)
- It counted resident memory, which leaves out what the system has compressed or swapped out. On a Mac
  a worker held 13 GB and was never stopped. Compressed and swapped memory now count, and the limit is
  checked every 0.1 s while tasks run.
- A worker process that is killed or crashes costs only the task it had, and so does an error inside one
  task. Each is an unknown that says what happened, and the audit goes on.

#### Fixed: `jig audit --focus` with a subassembly (2026-12-21)
- The id of a subassembly, such as `Lift:1`, now stands for every part under it. Before, it was
  accepted but covered none of them, so the audit reported nothing about them. An id that is not in
  the snapshot points to `jig snapshot measure <dir> find <name>`.

#### Fixed: a distance between two detailed parts could take over 10 GB (2026-12-21)
- The audit listed every pair of nearby triangles of two parts before measuring any. In a search
  over two joints nearly all of them are "nearby": 159 million for one pair of a real robot, 13 GB.
  They are now looked at a bounded number at a time, nearest first, and the search narrows as it
  goes. The distances are the same. This matters most for `jig check` and for one worker, where no
  memory limit applies.

#### Fixed: commands that said ok when nothing happened (2026-12-21)
- `jig build --brep` into a folder that does not exist, or onto a folder, answered ok and wrote
  nothing (`--step` gave a traceback). Both now fail before building (`folder_not_found`,
  `is_a_folder`), and a writer that fails without saying so is `brep_write_failed` or
  `step_write_failed`.
- `jig snapshot poses` and `jig snapshot differs` on a missing, empty or non-snapshot folder
  answered ok with an empty list; they now fail with `snapshot_not_found` or `not_a_snapshot`.

#### Fixed: every command ends with coded JSON and a fix, never a traceback (2026-12-21)
- A file that cannot be read or written, a text file that is not UTF-8, JSON that does not parse,
  a junk .brep, a failure in the geometry kernel, a number that overflows or running out of memory
  each give a coded error with a `fix`, from the command line and the MCP server alike. Anything
  else is `internal_error` with the file and line; `JIG_DEBUG=1` shows the original traceback.
  Every error code now has a fix (a table supplies one where the code had none).
- NaN and Infinity are never printed (they were invalid JSON): they come out as `null`, listed
  under `not_finite`.

#### Fixed: a clearance the audit did not finish measuring is unknown, not a pass (2026-12-21)
- The fit stage passed a clearance when the audit under it stopped before measuring everything (its
  deadline, the per-pair limit or the memory limit, the motion budget, a sweep's own limit, a
  boolean the kernel could not compute): "nothing comes within 5 mm", while its own unknowns said
  pairs were not measured. Such a clearance is now `unknown`, with the parts, joints and reason in
  `measured.not_measured`; a measured clash still fails, and work about other parts or joints the
  requirement does not count leaves it a pass. A clearance beside an accepted
  risk is unknown too when work it depends on was not measured, keeping the accepted rows. An audit cut off by its deadline is reported as
  `audit_cut_off` in the reply and summary.json. New `jig check --audit-deadline-s`.
- A keep-out or a screwdriver's path whose shared volume the kernel could not compute was taken as
  no overlap (a pass); the check is now unknown.

#### Fixed: `jig check --stage all` when the part or fit stage fails (2026-12-20)
- The command crashed (`KeyError: 'physics'`) instead of reporting the failure, and wrote neither
  `summary.json` nor `state.json`, so the failed loop was not counted. It now returns the failed
  stage's findings, marks the later stages `not_run` with the reason ("the fit stage failed") in the
  reply, `summary.json` and the stage files, and counts the loop. `to_reviewer` is left out when the
  physics stage did not run, instead of being empty. Every shape is tested: each stage failing, with
  and without `--keep-going` and `--pictures`, a part that does not build, the MCP tool, `--part`.

#### Changed: heavy dependencies are held to measured versions (2026-12-20)
- cadquery-ocp-novtk, scipy, numpy and threejs-materials have upper bounds. On Linux the install is
  about 992 MB against a limit of 1,000 MB, so a larger new version could have stopped a release
  (`docs/decisions/014-install-size.md`).

#### Fixed and proven: placing a part in the robot copy (2026-12-20)
- A part's `replaces` and the brief's `remove` are now deleted from the robot copy before the new
  parts go in, listed in the plan first, and checked by `jig fusion-place-compare` and
  `jig fusion-place-verify`. An id that is not in the snapshot (`unknown_occurrence`), or that sits
  inside a linked component (`removed_in_linked`), is refused. Before, a part always clashed with
  the parts it replaced.
- Placement finds a part's export record when the brief writes a size as `72.0` and the part file
  as `72`.
- The digest that ties an export to its record covers only what the part file declares, so it is the same
  on every system. Digests changed once; records of older exports are still found on the kind of
  system that made them.
- Fusion scripts wait for the version a save makes and report that one, or say it is unknown.
- The interference report no longer reads a property Fusion's result does not have, which stopped
  the placement whenever a clash was found.

#### Fixed: through-all cuts and part documents in Fusion (2026-12-17 and 2026-12-20)
- A symmetric through-all extrude or cut came out one-sided in Fusion (a hex bore cut half way). It
  is now two through-all sides, and the script checks the extent Fusion made.
- Importing a part document (bodies in the root component, no occurrences) gives one part at the
  origin. Before, it came back empty.
- The export suite is scored in Fusion: `bench/baseline/fusion-suite/`.

#### Added: a screw hole on a hole too large for it fails (2026-12-20)
- An `interface` hole that lines up with an existing hole more than 1 mm larger than itself fails
  the fit stage, with both diameters: the screw would pass through and hold nothing. Set
  `existing_diameter_max_mm` on the hole to allow another size. An eleventh planted defect,
  `screw_on_big_hole`, tests it.

#### Changed: the audit's limits, and what it says when it reaches them (2026-12-17 and 2026-12-20)
- The whole audit has a wall-clock deadline (`--deadline-s`, 3300 s by default, 0 for none). Each stage
  has a share of it. What is not measured is counted by stage as an unknown, the reply says `cut_off`,
  and the report is still written in full. A cut-off audit cannot be the base of `--since`.
- The audit's 3.5 GB memory limit is now checked while tasks run: the largest worker is stopped and its
  task runs again alone. It covers worker processes only (known limits above). A task that does not fit even alone is an unknown.
- The search for floating parts runs under the audit's time limits. A gap that was cut off is given
  from the coarse meshes, with how far off it can be. Clash depths share a CPU budget too.
- Parts that came from Fusion as meshes only are measured on their triangles in every sweep. Findings
  that measure such a part are marked `approximate`.
- Motion sweeps and combined searches bound distances with the coarse meshes and measure exactly
  only near contact. They share a CPU budget only if you give one
  (`--motion-budget-s`), or where only one process works (600 s by default).
  Whatever is not finished is an unknown, never a pass.
- A result counts only if its task stayed within its CPU limit.
- Fixed: measured contacts were kept by part id between audits in one process, so a second audit
  could reuse an earlier version of a part. They now belong to one snapshot.
- `JIG_WORKERS` caps the audit's worker processes on a shared computer.

#### Fixed: a fresh install builds parts again (2026-12-20)
- build123d 0.15.0 (released 2026-12-18) replaced its OpenCascade binding (`cadquery-ocp`, module
  `OCP`) with `nanocct`. Jig imports `OCP` directly, so a fresh install that resolved 0.15 failed
  every part build with `ModuleNotFoundError: No module named 'OCP'` (the repository's own tests
  use the lock file and did not see it; the installed-wheel job did). The requirement is now
  `build123d>=0.14.0,<0.15`. Moving to 0.15 is later work.

#### Fixed: re-preparing a snapshot that is loaded, on Windows (2026-12-20)
- `jig snapshot prepare` on a folder whose snapshot was loaded in the same process (the MCP server
  keeps snapshots loaded) failed on Windows with `OSError: [Errno 22]` on `meshes/vertices.npy`:
  Windows cannot rewrite a memory-mapped file. A loaded snapshot now has `close()`, and before
  prepare or the picture meshes rewrite a folder every snapshot of it loaded in this process is
  closed and dropped from the server's cache (`loader.release`). Mesh calls return copies, so no
  caller keeps a file mapped. Each mesh file is written under a temporary name and then put in
  place; a replace that another program blocks is `snapshot_in_use` with a fix line.

#### Fixed: a symmetric extrude or cut leaves no seam (2026-12-20)
- The native builder made a symmetric extrude or cut as two halves fused at the sketch plane,
  and a cut's cylinder kept the seam: the format trial's two-tab clamp had 15 faces where Fusion
  has 14. It is now one tool solid from -d/2 to +d/2 (distance and through all). Of the 24
  export-suite parts only the clamp changes (15 to 14 faces, 39 to 36 edges, same volume);
  `tests/part/face_counts.json` records every suite part's face count, and a test fails on any
  change.

#### Fixed: a renamed Fusion document is a rename, not a new robot (2026-12-20)
- `jig fusion-import-changes` matched documents by name, so renaming the documents at the same
  versions listed them as new and every part as added and removed. It now matches documents by
  their Fusion data-file id (names only when a scan has no ids), reports `renamed` (with
  `from_name`, `to_name` and any version change) and `removed`, and lists `parts_renamed` and
  `occurrences_renamed`: occurrence ids carry a linked document's name, so they are matched by
  their path of parts instead. Parts are matched by key, then within a matched document by their
  own id (keys recorded in the older form), then by unique name.

#### Added: field components in a Fusion import (2026-12-20)
- A Fusion import has no notion of the field, so the audit counted floor tiles as robot (starting
  size 1219.2 mm, false blockers). `jig snapshot prepare` now proposes field components and marks
  them in `team.json`, saying which rule fired for each: grounded and named field or tile, or
  grounded and wider than 1.25 x the starting-size limit. It proposes only while the team has said
  nothing about the field, so a choice is never overridden, and a re-import keeps it.
- `jig snapshot field DIR [--add NAME|ID] [--remove NAME|ID] [--propose]` (MCP `snapshot_field`)
  sets or clears it by hand; a base name marks every instance. `jig snapshot info` lists the field.
- The audit report says in one line which field parts it left out of the robot's size, mass and
  rule checks. On the recorded import of the test robot its rules and mass findings now match the
  native snapshot's.

#### Fixed: a material requirement names the part's engine material (2026-12-17)
- `jig brief validate` refuses a `material` requirement that names a family (`PETG`) when the part
  names a specific material (`bambu_petg_basic`), since any material of that family would pass,
  and one that names a different specific material. The two example briefs, and their part
  files, now name `bambu_petg_basic`.

#### Changed: the part view marks the holes the fit stage checks (2026-12-17)
- `jig brief show --part ID` already gave, at every stage, each hole the part shares with another
  new part or must line up with on the robot, in the part's own frame; each `interfaces` entry
  now says it is checked at the fit stage (`stage`, `checked_by`, `frame`) and that the builder
  makes those holes there (`build`), so a builder does not copy them into its own `holes`
  requirement.

#### Added: check one part (2026-12-17)
- `jig check BRIEF --parts DIR --stage part --part ID` (MCP: `check` with `part`): the part stage
  for one part's own requirements, reading only that part's file, so builders working on several
  parts at once each check their own; results in `stage-part.<id>.json` and `summary.<id>.json`.
  Each call is counted as a loop. Calls on one run folder now take turns, so parallel calls
  never interleave the run's state.

#### Fixed: one exported part, one document name (2026-12-17)
- `jig fusion-script` writes an export record (`<script>.export.json`) naming the document it
  makes; `jig fusion-compare` adds the name Fusion saved it under; `jig fusion-place-script` reads
  the name from there (`--exports`, default the script's folder), so a `--doc-name` export or a
  `name (2)` save is placed under its real name. `--doc` still wins; each placed part says where
  its document name came from.

#### Fixed: what a run shows after the two-part rehearsal (2026-12-17)
- The phone sheet has every new part's drawing, not only the first one's, then the parts in
  place and the close-up (three tiles a row, two rows of two for four). Parts with no placement
  are on the same sheet as the placed ones.
- When nothing comes within the clearance search distance (5 mm), the clearance check says which
  moving part is nearest, how far and at which pose (exact distance at every pose checked, out to
  50 mm), or plainly that nothing is within 50 mm. Parts fixed to the new part (the same link)
  do not count. The close-up shows that nearest clearance.
- `run/summary.json` holds every stage run on the frozen brief, not only the last `check` call's.
  A stage this call did not run keeps its last result (marked `from_loop`) while its checks'
  inputs are unchanged, and is dropped when they changed.

#### Fixed: a snapshot with no geometry is never called ready (2026-12-17)
- `jig snapshot prepare` on an import whose parts were never exported fails with `no_geometry`
  and marks the snapshot `incomplete` (a new stage), with a fix line; `jig snapshot info` shows
  that stage and the fix, and loading it fails with `snapshot_incomplete`. A snapshot where only
  some parts lack geometry is ready, and both commands count those parts and give the fix.
- A re-prepare no longer keeps the mesh of a part whose file has gone (it crashed the picture
  meshes).

#### Changed: load_calc sizes measured on the built part (2026-12-17)
- A `load_calc` can measure any size from a named feature of the part file (`measure` kind
  `feature_size`, with a direction, and the free part only by default), including nested inputs
  such as `section.height_mm`. A fin's typed length, thickness and width count as measured when
  they are one feature's sizes along three axes; a fin's bending check is no longer always sent to
  the reviewer. A size that cannot be measured stays `unknown` and the result says which, with the
  nearest feature sizes.
- A tenth planted defect: a fin thinned to 2 mm fails the physics stage with measured numbers.

#### Added: the builder's view of one part (2026-12-17)
- `jig brief show BRIEF --part ID [--stage part|fit|physics|all]` (MCP: `brief_show`): one part's
  material (the engine's name and family), fixed parameters, print orientation, the requirements of
  the stage that name it, the holes it shares (in its own frame) and the printer, in about a fifth
  of the brief's size. `--stage fit` adds what the fit checker places and moves: placement and
  attach_to, what the part replaces, robot-frame hole positions, the motions its requirements sweep
  through, the occurrences the brief removes and the accepted risks that name it.
- A part whose selection rule matches a different number of edges or faces than its `count:` (for
  example after a parameter change) stops with `selector_count`, naming the rule and both numbers.

#### Added: checks, the real-robot import fixes and team machines (2026-12-16)
- `jig doctor`: checks that a computer can run Jig (Python, uv, kernel, memory, disk, the MCP
  server, team config and snapshot) and says what to fix. The same checks as
  `scripts/jig_doctor.py`, which still runs before Jig is installed.
- `jig audit --since OLD`: reruns only what changed since an earlier audit and carries the rest
  over, giving the report a full audit would; it runs in full, and says why, when that is not safe.
- Accepted risks in the brief (`accepted`): a clash the user decided to build with reports
  `accepted`, not `fail`, while it is no worse than the numbers they accepted.
- `jig parts` as MCP tools (`parts_lookup`, `parts_check`).
- `jig snapshot verify` reports a translated part whose volume is 0.01 % to 0.1 % off the source
  CAD's as a kernel difference, not a mismatch (decision 012).
- A team machine with only `jig-team.json` can import the robot and list its documents; imports
  go into `robots/` beside it. Fusion script replies name the config file that decided where they
  write.
- A re-import keeps `team.json` (named poses, parts that differ from the real robot).

#### Changed: picture speed and prepare memory (2026-12-16)
- Whole-robot pictures draw lighter picture meshes that `jig snapshot prepare` writes beside the
  coarse meshes, chosen by on-screen size (decision 013).
  - On a 365-part robot the three views went from 20 to 27 s at 5.4 GB to about 5 s at under 3 GB.
  - Framing, labels and captions are unchanged. Close-ups keep full detail.
  - Re-run `jig snapshot prepare` on an existing robot to get the speed-up; until then it draws as
    before.
- `jig snapshot prepare` reads parts in worker processes capped by memory, and takes an STL part's
  mesh straight from its triangles. On the same robot it went from 7 to 10 min at 4 to 6 GB to
  about 4 min at 2.3 GB.
- `jig fusion-import-script --hidden-pass` runs only on a document in the Jig work folder (the
  sandbox, or the robot copy): it needs jig-team.json or jig-local.json, and in Fusion it refuses
  any other document, a team's own robot included, before changing anything (spec 7).
- `jig fusion-import-script --hidden-pass` closes the document without
  saving when it ends, and refuses to start while any open document has unsaved changes. Before,
  it left the document marked modified, and Fusion's autosave recovery dialog then blocked every
  MCP call.

#### Changed (2026-12-16)
- `jig check` prints a short reply by default (statuses, counts, failures, the tightest margin);
  `--full` prints the whole summary, which is always in `run/summary.json`. It exits with status 1
  when the result is not `pass`.
- Hidden parts are imported as triangle meshes in the read-only pass, so the whole import is
  read-only. The old exact hidden pass is behind `--hidden-pass`, for Jig's sandbox only.
- A Fusion script command given `-o` in a folder that does not exist answers with
  `output_folder_missing` instead of a traceback.
- Pictures write mm³ and mm² with raised digits; robot pictures leave out parts a brief removes;
  the plate uses a part file's `print_orientation` when none is given; the viewer uses the
  snapshot's own joint tree.

#### Added: the parts library (2026-12-16)
- `jig.parts`: published dimensions of 129 goBILDA and REV part numbers, each with its vendor
  source; `jig parts lookup` and `jig parts check SNAPSHOT`, which compares each bought part's size
  (and mass, where published) with the library. Unknown part numbers are reported, never passed.

#### Added: the Claude Code plugin and Fusion placement (2026-12-16)
- The `jig` plugin and its marketplace: commands `/jig:import-robot`, `/jig:audit`,
  `/jig:new-part`, `/jig:show` and `/jig:send-to-fusion`; planner, builder and checker agents;
  safety hooks; team config `jig-team.json` version 2.
- Fusion writes go to the team's work folder from `jig-team.json`; placing parts in the robot
  copy (`jig fusion-place-script` and its compare and verify commands).

#### Added: installing, releasing and docs (2026-12-16)
- Install from the repository with `uv tool install` or `uvx`, a wheel and sdist built with
  `uv build`, and tests run against the installed wheel (`scripts/test_wheel.py`).
- The engine is distributed as `jig-cad` (the name `jig` on PyPI is taken); the command and
  package are still `jig`. Decision 011.
- Install-size check on macOS, Linux and Windows in CI, failing above 1 GB
  (`scripts/install_size.py`).
- Release workflow for version tags: build once, test the wheel on three systems, GitHub release,
  optional PyPI trusted publishing. Not yet run.
- One version for the engine, `jig --version`, the plugin and the marketplace
  (`scripts/version.py`), checked in CI.
- `scripts/jig_doctor.py`: checks a computer can run Jig and says what to fix.
- A print-time estimate for a plate in `jig plate`, with its method and error band.
- The user guide in `docs/guide/`, a command reference generated from the program's help (checked
  in CI), contributing notes, issue templates, and a privacy check for tracked files.
- Decision records 010 (text-to-cad was not evaluated) and 011 (distribution name); decision 003
  accepted for version 1 with one case open; `docs/spec-errata.md`.

#### Added: the engine (2026-12-15)
- Part format (a YAML feature list that maps one-to-one to a Fusion timeline), native builder on
  build123d and OpenCascade, and a per-feature cache.
- Exact measurement: volume, box, mass properties, holes numbered by position, thinnest wall,
  distances, sections.
- Fusion script writer: parts rebuilt in Fusion with user parameters and a feature-by-feature
  self-check; 8 example parts match Fusion.
- Robot import from Fusion (read pass, hidden-part pass, re-import of changed parts only), the
  snapshot format with a lazy loader, and overlays of new parts.
- A synthetic test robot with 13 planted faults and its ground truth, buildable in Fusion.
- The robot audit: interference, motion sweeps, combined poses, clearance floor, modelling errors,
  drivetrain, FTC 2026-2027 rules, mass, and unknowns; 13 of 13 planted faults found.
- The brief contract (20 requirement kinds, sources, approval by freezing, diffs) and the
  verification pipeline: part, fit and style (on the real audit), physics, pictures, and edits that
  rerun only the checks they reach.
- 39 closed-form physics calculations with sourced material, fastener, belt, gear, bearing and motor
  data.
- Headless pictures (shaded views, labelled line drawings, close-ups, contact sheets), print-plate
  export, STEP, STL, 3MF and BREP export, and a self-contained HTML 3D viewer.
- The MCP server (`jig mcp`) offering every command as a tool with the kernel kept loaded.
- The part-format skill and its trial (30 of 30 parts right first try), Milestone 0 FTC skills and
  benchmark, CI on macOS, Linux and Windows.

#### Changed
- Licence changed from AGPL-3.0 to MIT (2026-12-10). The repository was started on 2026-12-06.
