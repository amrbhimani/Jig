---
disable-model-invocation: true
description: Audit the robot snapshot with the Jig engine (clashes, motion sweeps, clearances, modelling errors, rules, mass) and report findings and unknowns
argument-hint: "[mechanism or part to focus on, or empty for the whole robot]"
---

Load the `jig-audit` skill and follow it.

Scope: $ARGUMENTS (empty = the whole robot).

1. Find `jig-team.json` and the snapshot folder it names (`jig.snapshot`). No snapshot: say so and offer `/jig:import-robot`; do not audit anything else.
2. Say which snapshot (robot document, version, save date from `snapshot_info`) and, for the whole robot, that it can take a few minutes. For a mechanism, find its occurrence ids and pass them as `focus`.
3. Run `audit` with pictures into `<snapshot parent>/audit-pictures/` and the report beside the snapshot. After a re-import, pass `since` with the previous snapshot folder: only what changed reruns (seconds instead of minutes). Read the full report file before writing.
4. Report as the skill says: findings with numbers, parts and poses, most serious first; unknowns as unknowns or questions; never "clear" beyond what was checked.

No Fusion read or write in this command, and no design changes: if the user wants a fix, continue with the `jig-planner` skill.
