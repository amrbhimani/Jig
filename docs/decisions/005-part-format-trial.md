# 005: Part format trial: Jig YAML against plain build123d

Date: 2026-12-15. Modules: `jig.part`, `plugin/skills/jig-part-format`. Spec: 6.3, 6.8, G1, G9.

## Question

Can a mid-tier model, given only a written brief, write a correct part in the Jig part format as
reliably as it writes the same part in plain build123d Python? And what does each cost in tokens?

## Setup

- Ten student-style briefs in `bench/format-trial/parts/`. Five come from `bench/ftc`: motor plate,
  pulley blank, spacer, motor bracket, and a simplified fence wall. Five are new: a counterbored
  standoff block, a shelled electronics cup, a servo horn adapter with a circular pattern, a
  chamfered belt guard, and a mirrored two-tab clamp. Each brief gives dimensions in words, the
  way a student would. None gives code.
- The answer key (`bench/format-trial/key/answer_key.py`, `answers.json`) is volume and bounding
  box, computed by hand in closed form. A reference Jig file for each part
  (`key/ref/*.yaml`) matches its key to within 4.3e-7 relative volume, with an exact box.
- Model: Claude Sonnet (the `sonnet` subagent model), the same for both groups. Three runs per
  part per group, 60 runs in all. Each run was a fresh subagent in its own folder, allowed
  to read and write only that folder, with no internet and at most 10 builds.
  - Jig group: the brief, `SKILL.md` and a `build.sh` that runs `jig build`.
  - build123d group: the brief and a `build.sh` that runs the script and prints volume, solid
    count and box. build123d 0.14 was installed, with no extra documentation.
- Every attempt was copied and its output logged by `build.sh`, so the counts below come from
  the logs, not from what the agents reported. A run is correct when it is one solid, its
  volume is within 0.1 % of the key and every box coordinate is within 0.01 mm.
- Harness, grader and every attempt: `bench/format-trial/harness/` and
  `bench/format-trial/results/`.

## Results

| Part | Jig first try | Jig attempts (r1 r2 r3) | Jig tokens, mean | build123d first try | build123d attempts (r1 r2 r3) | build123d tokens, mean |
|---|---|---|---|---|---|---|
| 01-motor-plate | 3/3 | 1 1 1 | 65,016 | 3/3 | 1 1 1 | 57,805 |
| 02-pulley-blank | 3/3 | 1 1 1 | 64,965 | 3/3 | 1 1 1 | 57,987 |
| 03-spacer | 3/3 | 1 1 1 | 64,090 | 3/3 | 1 1 1 | 57,325 |
| 04-motor-bracket | 3/3 | 1 2 1 | 65,865 | 3/3 | 1 1 1 | 58,011 |
| 05-fence-wall | 3/3 | 1 1 1 | 65,446 | 1/3 | 2 1 3 | 58,736 |
| 06-standoff-block | 3/3 | 1 1 1 | 64,946 | 3/3 | 1 1 1 | 57,813 |
| 07-electronics-cup | 3/3 | 1 1 1 | 64,865 | 3/3 | 1 1 1 | 57,566 |
| 08-servo-horn-adapter | 3/3 | 1 1 1 | 64,202 | 3/3 | 1 1 1 | 57,457 |
| 09-belt-guard | 3/3 | 1 1 1 | 64,940 | 3/3 | 1 1 1 | 57,673 |
| 10-two-tab-clamp | 3/3 | 1 1 1 | 64,694 | 3/3 | 1 1 1 | 57,599 |
| **All 30 runs** | **30/30** | 31 builds | **64,903** (63,979 to 67,088) | **28/30** | 33 builds | **57,797** (57,207 to 59,295) |

"Tokens" is the subagent's total as the harness reported it. About 55k of it is the same fixed
agent overhead in both groups. Mean wall time was 18.8 s (Jig) and 16.0 s (build123d).

Every run in both groups ended with a correct part. The only error codes logged were
build123d's own.

- Jig 04, run 2: the second build was the same file again with `--features`, to look at each
  feature. It was not a correction.
- build123d 05, run 1: the first script built but was wrong (28,245 mm³ against 26,895). The
  relief cutter was extruded from Y = 2 toward −Y and covered only part of the wall's
  thickness. The agent moved it and the second run was right.
- build123d 05, run 3: two `NameError`s from a stray `Min` in an `align=` argument, then
  correct on the third run.

## What this says, honestly

- **At this difficulty the trial does not separate the formats.** 30/30 against 28/30 is
  within noise for 30 runs. The two build123d misses both fell on the one part with an
  off-axis cut on a thin wall. The parts are too easy: every one is under 15 features, and
  each brief fixes every dimension. A harder set (more parts with features placed on faces,
  edits to an existing part, and briefs that leave a design choice open) is needed before this
  says anything about accuracy.
- **Jig costs more tokens per part: about 7,100 more (+12 %).** Nearly all of it is reading
  `SKILL.md` (16 kB). The Jig files are also longer, averaging 1,431 bytes against 496 for the
  build123d scripts. The YAML names every feature and puts the dimensions in a `params` block,
  which the scripts mostly did not do. That extra length is what makes `--set` edits, the
  build cache and the Fusion timeline possible, but in this trial it is a cost with no matching
  gain. In a long session the skill is read once, so the per-part difference shrinks. A single
  part done cold pays it in full.
- **What the format did buy:** no agent ever hit a Jig error, so the skill's error table and
  selector rules went unused here. The two selector traps in the format (below) were found
  while checking the skill before the trial, not by the agents. The skill described both, and
  the servo adapter runs worked around the second one (`on: Disc.top`, or cuts instead of
  holes).
- **build123d wins on cost at this level, and ties on accuracy.** The case for the Jig format
  has to rest on the things this trial did not measure: rebuilds after one parameter change
  (0.03 to 0.4 s through the MCP server, against 2.2 s for a cold CLI build), named features
  for checks and pictures, and export to a Fusion timeline.

## Skill changes from the failures

There were no Jig failures to learn from, so the rerun of failed cases had nothing to rerun on
the Jig side. The build123d failures are not something the Jig skill can fix. The skill was
improved before round 1, from failures found while checking it against the reference parts:

1. `on: <Feature>.top` needs exactly one face. It matched two when a later feature had a
   coplanar face. The skill now says so and shows the `plane:` workaround.
2. A directional group (`Hub.top`) on a feature joined onto another also matched the face the
   feature stands on (the disc top), because the group tests all the planes of the feature's
   faces, including its start face. The skill now says to use `Hub.end` for an extrude.
3. Arc points are in the sketch's (a, b) frame. Polygon `angle: 0` puts a corner on +a.

## Changes wanted in other modules

- `jig.part` selectors: a directional group (`top`, `bottom` and so on) should leave out the
  feature's start face, or say in the error that the match includes it. This is the trap in
  item 2 above.
- `jig.part` errors: when `on:` matches more than one face, list each match with its feature
  and its centre, so the fix is obvious without `--features`.

## Consequences

- The Jig format stays. Nothing here argues against it, but this trial cannot be used to argue
  for it on accuracy.
- Spec 12's format-accuracy measure needs a harder benchmark: edit tasks, longer parts and open
  briefs. The harness in `bench/format-trial/harness/` is reusable for that. Add parts to
  `parts/`, add keys, and run `setup.sh GROUP PART RUN`.
- The skill's token cost (about 7k) is worth trimming. A short core page with the frames, the
  ops and the selectors, plus the rest as a reference file read only on error, would likely
  halve it.
