# 010: text-to-cad was not evaluated; the engine was built fresh on build123d

Date: 2026-12-16. Spec: 6.7 (last paragraph), 15.1 ("Base"). Written after the fact, from the
repository history and the other decision records.

## What the spec asked

Spec 6.7: "Before building our own, evaluate text-to-cad (MIT, build123d-based, already has
assemblies, joints, a viewer and manufacturing checks) as a base to extend." Spec 15.1: decide
"extend text-to-cad or build the engine fresh on build123d/CadQuery" at the start of Milestone 3
after a one-week trial.

## What was done

- **Not evaluated.** No trial of text-to-cad was run. Its code was not cloned, read, built or
  measured in any session of this build, and no file in the repository refers to it except the
  spec. Nothing below compares the two on numbers.
- The engine was built fresh on build123d 0.14 (`cadquery-ocp-novtk` 8.0). The first commits of
  `jig.part`, `jig.measure`, `jig.render` and `jig.export` all landed on 2026-12-15, before
  Milestone 3's planned trial window, because the build ran the milestones in parallel rather
  than in the spec's order.
- What was trialled instead is the part format against plain build123d (decision 005: 30 of 30
  parts right first try in the Jig format) and the renderer options (decision 002).

## Why the fresh build stands

The reasons are about Jig's needs, which are recorded; they are not a judgement of text-to-cad,
which was not looked at.

1. **The spec's own list of text-to-cad's gaps is where most of the work went.** The spec names
   Fusion import, Fusion timeline export, and the brief and verification pipeline as what
   text-to-cad lacks. In the engine these are `jig.fusion` (import and export with a self-check
   per feature, decision 001 and 007), `jig.snapshot`, `jig.audit` and `jig.pipeline`: the bulk
   of the code and tests.
2. **The part format is shaped by Fusion's timeline.** Every feature maps one-to-one to a Fusion
   feature with parameter-bound sketches (decision 001). Any base would have needed its model
   format replaced or wrapped for this.
3. **The pieces text-to-cad is said to have now exist, measured.** Assemblies and joints
   (`jig.snapshot`, with motion and limits), a viewer (decision 008), manufacturing checks
   (bed fit, print orientation, plate layout, style checks), each with tests.
4. **Switching now has a cost and no measured gain.** 432 default tests and 50 slow tests pass on
   the current engine.

## What is still open

- A real comparison was never made, so it is unknown whether text-to-cad's assembly, joint or
  manufacturing-check code would have saved time, or whether parts of it (for example its
  manufacturing checks) are worth borrowing now. A one-day read of its code against
  `jig.audit` and `jig.pipeline` would settle that.
- Spec 15.1 should be marked decided ("built fresh; text-to-cad not evaluated, see decision
  010"). Listed in `docs/spec-errata.md`.
