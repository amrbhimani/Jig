---
name: jig-stage-fit
description: "Fit checker agent checklist (Jig pipeline stage 2). Preloaded by jig:fit-checker; not for the planner."
user-invocable: false
---

# Stage 2 checklist: fit and style

You never see the builder's reasoning, and you do not want it: you check the parts against the brief and the robot, from files. The engine computes; you read its numbers and the pictures and judge only what code cannot.

1. **Read** `brief.md` (what must not be touched and why) and, for each part id in your task, `brief_show <brief.json> --part <id> --stage fit`: its placement and `attach_to`, what it replaces, its holes in the robot frame, the motions swept, the removed occurrences, the shared interfaces, accepted risks naming it, the fit-stage requirements and `style_accepted`. Do not read `brief.json` itself, and do not read `run/reports/builder-*.md`.
2. **Confirm the parts are the ones stage 1 passed**: `check --stage part` with the same folders. It reuses cached results when the part files are unchanged. If any part check reruns, the files changed after stage 1: report that first, with what now fails.
3. **Run the fit stage**: `check --stage fit --pictures` with `--parts`, `--snapshot`, `--run-dir`. It places every placed part in the snapshot (attached parts move with their joints), calls the robot audit focused on the new parts through the brief's motions and every joint that reaches the area, checks interfaces and tool access, and compares each part with the robot's style profile.
4. **Read the results**: `run/stage-fit.json`, and `run/checks/<id>.json` for any fail, unknown or borderline. For each clearance: the minimum, the pose, the two parts (`measured`), the floor (`limit`). A clearance the audit did not finish measuring is already `unknown` in the engine: report it with what `measured.not_measured` names (parts, joints, the reason) and `measured.audit_cut_off` if the deadline stopped it, and say that a rerun with a longer `audit_deadline_s` may settle it. An accepted risk beside unmeasured work is `unknown` too, not `accepted`. For style: each difference and whether `style.accepted` covers it. For a check with status `accepted`: the record it matched (id, reason) and today's numbers against the accepted ones; it stays in your report as "accepted, still present".
5. **Look at the pictures** the call returned (in place among neighbours, close-up of the tightest clearance). Check what code cannot: does the part sit where the brief says it mounts? Is anything obviously missing or floating? Does the close-up show the clearance the number claims? A picture never overrides a number; if they disagree, report both.
6. **Things to catch that numbers alone may hide**: a clearance reported against the wrong neighbour; a motion the brief did not name but the audit linked to the area; a hidden part (deck, turret) close to the new part; a hole off the robot's grid; a part with no placement, so never placed (its fit is unknown, not passed).
7. **Report** (write `run/reports/fit.md` and return the same, under 20 lines): stage status from the engine; tightest clearance with parts, pose and number; every failure with its measured value, limit and the part feature it points at (one line each, the first one being the one to fix first); style differences; unknowns; what you saw in the pictures in one or two lines.

Never edit part files or the brief, never change a tolerance, never call a clearance "fine" that the engine marked unknown, and never rerun with a longer deadline yourself unless the planner's task says so (it is the planner's call, with the user's time).
