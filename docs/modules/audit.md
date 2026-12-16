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
    focus=None,               # occurrence ids: only pairs that involve them are examined
    poses=None,               # extra pose dicts, each checked at exactly its values
    floor_mm=3.0,             # clearance floor for moving parts
    pictures_dir=None,        # one PNG per finding, drawn with jig.render
    preferred_mm=5.0,         # preferred clearance: between floor and this is a note
    rules=None,               # rules dict or JSON path; default rules/ftc-2026-2027.json
    workers=None,             # processes for exact geometry; default from CPUs and memory; 1 = in-process
    exclude_tags=("reference",),
)
report.findings   # ranked: severity, then size; ids "<check>-NNNN"
report.unknowns   # ids "unknown-<kind>-NNNN"; never mixed into findings
report.checked    # per check: what was examined, counts, steps, limits, run times
report.write("audit-report.json")   # rounded JSON
audit.score(report, "ground-truth.json")   # found / missed / extra against a test robot
audit.load_rules()                          # the rules as data
```

`audit.CHECKS` = interference, modelling, motion, clearance, combined, drivetrain, rules, mass,
unknowns (the order they run in).

CLI:

```
jig audit <snapshot-dir> [--checks a,b] [--focus ID ...] [--floor-mm 3] [--preferred-mm 5]
          [--pictures DIR] [--out report.json] [--rules FILE] [--workers N] [--include-reference]
jig audit score <report.json> <ground-truth.json>
```

The first prints compact JSON: counts by severity, the top 10 findings, every unknown, the
report path (default `audit-report.json` beside the snapshot folder) and the time.

## A finding

Exactly the contract's keys: id, check, severity (blocker | warning | note), confidence
(measured | sampled | inferred), parts, names, pose, numbers, limit, hidden_involved, picture,
summary. Every number key ends in its unit (`_mm`, `_mm3`, `_deg`, `_g`) or in `_count`; the one
exception is the rules limits `motors_max` and `servos_max`, named as in the rules file.

## The checks

Each is a module in `jig/audit/checks/` with `run(ctx, report, enabled)` and can run alone.

| Check | Method | Finds |
|---|---|---|
| interference | box tree pairs within 0.05 mm (boxes grown by the mesh tolerance), then exact distance; shared solid for pairs at 0 | overlaps in the saved pose. Every touching pair is listed in `checked.interference.contacts` with its kind; intended overlaps (press fit, thread) are counted and listed |
| modelling | shaft/bore round faces; contact graph; volume and placement equality; materials | a shaft off its bores' axis (offset, overlap, gap to the mounts); parts or groups that touch nothing (gap to the nearest part); duplicate bodies or occurrences; bodies at the design's default material |
| motion | each degree of freedom through its range, every moving part against everything its swept box reaches, by conservative advancement | clash range (start and end to 0.001 mm of travel), deepest point, overlap depth and volume, step used |
| clearance | the motion sweeps' closest approaches; belts split into runs | moving parts below the floor (warning) or the preferred clearance (note); each belt run's clearance |
| combined | two joints at once, branch and bound on swept boxes | clashes that neither joint makes alone: worst pose, clash range of each joint |
| drivetrain | pitch radii from round faces, tooth counts from names and part numbers | belt length against centre distance; gear mesh distance; two driven shafts on one belt |
| rules | exact extremes in the saved pose; every joint through its range | starting size, expansion size and height, motor and servo counts, motors not on the legal list (unknown when the part number is missing) |
| mass | body masses from the snapshot | total, centre of mass, by top-level subsystem (in `checked`); parts with no mass are an unknown |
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

## What the audit cannot be sure of, and how it says so

- Joints with no limits (or a limit at one end only): an unknown `joint_no_limits`. A rotation is
  swept through a full turn; a slide is not swept at all. A joint in a closed loop cannot be moved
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
- The combined check reports clashes only: it does not report closest approaches below the floor
  for two joints at once (single joints do).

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
  that move together keep their saved-pose relation and are not re-measured.

## Errors

Every JigError from `jig audit` says what to do next in `fix`. `next_step.py` holds the fixes for
errors from the modules the audit and the pipeline call (snapshot loader, overlay, kinematics);
`with_next_step` adds them at the command line.

## Names

`kinds.py` classifies parts by name. A belt guard, cover, tensioner, clamp or mount is not a
belt; a chain guard or tensioner is not a chain; a pulley cover or mount is not a pulley.

## Files

`__init__.py` (run, score, load_rules), `context.py` (Ctx: shapes, placements, boxes, pairs and
their classification), `geom.py` (OpenCascade helpers: distance, common, overlap depth, round
faces), `sweep.py` (one moving part against one obstacle through a range), `parallel.py`,
`report.py`, `pictures.py`, `scoring.py`, `kinds.py`, `next_step.py`, `cli.py`, `checks/*.py`,
`rules/ftc-2026-2027.json` (from `plugin/skills/ftc-rules/references/2026-2027.md`).

Tests: `engine/tests/audit/` (closed-form geometry, the bench-arm assembly in `assembly2.py`
check by check, the test robot scored; the test-robot tests are marked slow).

Decision record: docs/decisions/006-audit-sampling-and-contacts.md.
