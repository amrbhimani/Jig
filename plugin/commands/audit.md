---
disable-model-invocation: true
description: Audit the robot snapshot with the Jig engine (clashes, motion sweeps, clearances, modelling errors, rules, mass, bought parts' sizes) and report findings and unknowns
argument-hint: "[mechanism or part to focus on, or empty for the whole robot]"
---

Load the `jig-audit` skill and follow it.

Scope: $ARGUMENTS (empty = the whole robot).

1. Find `jig-team.json` and the snapshot folder it names (`jig.snapshot`). No snapshot: say so and offer `/jig:import-robot`; do not audit anything else.
2. Say which snapshot (robot document, version, save date from `snapshot_info`, or from `robots/candidates.json` when it has none) and, for the whole robot, that it can take a few minutes on a small robot and up to 55 minutes on a large one (the audit's own deadline). For a mechanism, find its occurrence ids and pass them as `focus`.
3. Run `audit` with pictures into `<snapshot parent>/audit-pictures/` and the report beside the snapshot folder (its default place; both then belong to that robot version). After a re-import, pass `since` with the previous snapshot folder: what changed and everything connected to it reruns (seconds on a small robot; on a large one expect nearly as long as a full audit, so tell the user before you start), if that snapshot's audit finished; after one that was cut off, everything runs again. Read the full report file before writing.
4. If the reply has `cut_off`, say that first: the audit is not complete, what was not measured by stage, and the choice of a longer `deadline_s` or a narrower audit (skill, "When the audit was cut off"). Then report as the skill says: how many problems (lines) and at how many places, findings with numbers, parts and poses, most serious first; unknowns as unknowns or questions; never "clear" beyond what was checked.

No Fusion read or write in this command, and no design changes: if the user wants a fix, continue with the `jig-planner` skill.
