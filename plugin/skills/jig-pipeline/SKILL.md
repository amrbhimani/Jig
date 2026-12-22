---
name: jig-pipeline
description: "How the Jig planner runs the build-and-check pipeline after a brief is frozen: which agent runs each stage, what each is given, failure loops, when to stop and ask, the token budget. Loaded by jig-planner step 7."
---

# Running the pipeline (spec 6.4)

Stages exchange files in the run folder, never conversation. You (the planner) start each agent with paths, read the engine's files to decide what happens next, and never forward one agent's reasoning to another.

## The folder

```
<brief dir>/brief.json, brief.md        frozen contract (brief.lock.json, versions/)
<brief dir>/parts/<part id>.yaml        written by the builder only
<brief dir>/run/                        written by the engine: summary.json, state.json,
                                        stage-part|fit|physics.json, checks/<id>.json, built/,
                                        style-profile.json, presentation.json, pictures/
<brief dir>/run/reports/<role>.md       each agent's short report (its findings, not its reasoning)
```

## Budget and models

- Models per role come from `jig-team.json` `agents.<role>.model` (defaults: builder `sonnet` at medium effort, fit checker `sonnet`, physics checker `haiku`, reviewer `fable`; the mid tier is enough for both: the part-format trial was 30 of 30 on Sonnet). Pass the model in the Agent call when the team set one.
- Token budget per run: `jig-team.json` `agents.token_budget_per_run` (default 400000 tokens for all subagents together: one build and both checkers measured about 240,000 in the rehearsal, so 250,000 left no room for one edit). Every Agent result reports its `total_tokens`; keep a running total in `run/reports/budget.json` (and when you pass `--tokens-used` to `check`, pass only the tokens spent since the previous `check` call: the engine adds each value to its counter, so passing the running total counts it twice; a rehearsal planner did that and the engine read 558,658 for 322,111 spent) (`{"budget": N, "used": {"builder-1": n, ...}, "total": n}`). Before starting any agent, add its expected cost (the last run of the same role, or about 85,000 tokens) to the total; if that would go over the budget, or the total already is: stop, tell the user what passed, what is left, what it has cost and what the next agents would cost, and ask before starting them (a rehearsal planner at 501,965 of 550,000 started two checkers it expected to end near 670,000 because the limit "had not been reached yet"). Running the fit or physics stage yourself instead of a fresh checker is the user's choice, made for one named run: offer it as its own option next to the fresh checkers' token cost, and never carry an earlier choice over to a later build or an edit (a rehearsal planner turned "rerun the one style check yourself" into running every fit and physics check itself after the part changed). When you do run a stage yourself, the presentation says so in its first line, and the result is never called "fully checked": say "checked by the engine; fit (or physics) not reviewed by a fresh checker".
- Every agent also has a hard turn limit in its definition (`maxTurns`), enforced by Claude Code.

## Stage 1: build, one builder per part (spec 6.4)

Each part gets its own `jig:builder`, and parts build side by side: start every part's builder in the same message. Parts never depend on each other at this stage: each is built in its own frame, and what two parts share (an interface's holes) is fixed in the brief, and each builder's view lists those holes in its own frame under `interfaces`, so no builder waits for another or can move a shared hole. The part stage does not check interface holes: the fit stage does. On a machine short of memory (`jig doctor`), or past 4 parts, start them in batches of 4.

Start each builder with only:

```
Brief: <abs>/brief.json (frozen; read brief.md for the frame and intent)
Part: <part id>     Part file: <abs>/parts/<file>
Parts folder: <abs>/parts     Run folder: <abs>/run
Team config: <abs>/jig-team.json
Format pages: <abs>/jig-part-format/references/
Loop: 1. Failure to fix: none
```

"Format pages" is the `references` folder of the `jig-part-format` skill, next to this skill's folder: the builder has no search tool, so give it the absolute path.

Not the snapshot (the builder works in the part frame), not the other parts, not your conversation, not your plan notes. A hook lets each builder write only its own part file and `run/reports/builder-<part id>.md`, and refuses a part another running builder owns.

Each builder checks its own part with `check --stage part --part <its id>` (counted, one loop per call, results in `run/stage-part.<id>.json`; it builds only that part's file, so builders working in parallel never see each other half-written). When every builder has returned (each reports `ready` or `stopped`), you run the whole part stage once for all parts: `check --stage part` with `--parts`, `--run-dir`, no `--part`. That call also runs any check a builder's call listed in `left_out` (one needing another part's geometry), and it is the result the later stages and the summary go by. Then read `run/summary.json` and `run/stage-part.json` (`check` prints a short reply; a non-pass status is a normal result, not a tool error):

- A builder reports `stopped` (a requirement it cannot meet, a size the brief does not give): stop that part. Take it to the user with the requirement, the number it can reach and the limit. Offer the brief change that would fix it, with its consequence in numbers. Never loosen a test to make it pass. The other parts may go on.
- `stages.part.status == "pass"` and every part-stage check present: go on.
- `status == "stopped"` (`back_to_planner`, `next_failure`): stop, as above.
- `fail`: for each part with a failing requirement, start that part's builder again (loop 2, same message for all of them) with exactly one failure: the failing check's message from `stage-part.json`, verbatim, with its numbers. One failure per part per loop. Parts that passed keep their files; their builders are not restarted.

## Stages 2 and 3: fit and physics, in fresh contexts

When the part stage passes, start both checkers in the same message so they run side by side:

- `jig:fit-checker` with: brief path, parts folder, run folder, snapshot folder, team config, and the part ids (it reads `brief_show --stage fit` per part: placement, `attach_to`, replaces, robot-frame holes, motions, removed occurrences, interfaces and accepted risks).
- `jig:physics-checker` with: brief path, parts folder, run folder, team config, and the part ids (it reads `brief_show --stage physics` per part).

Each gets a fresh context: never paste a builder's report, your plan or the other checker's result into their prompts. Each writes `run/reports/fit.md` or `run/reports/physics.md` and returns a short verdict. Then read `run/summary.json`, `run/stage-fit.json` and `run/stage-physics.json` yourself; the engine's statuses decide, not the agents' words. If an agent's verdict and the engine's files disagree, believe the files and say so.

- Fit `fail` (a clash, a clearance under its floor, an interface off, a style difference not accepted): send the builder of the part that failed that one failure (loop n+1), run the part stage, then rerun the stage that failed. A shared interface hole that does not line up: compare the builder's measured hole with the part-frame point in its view. A builder that missed the point gets that failure; a hole that sits where the view says and still does not line up is a brief error (the interface or a placement). Fix the brief, not a builder. The same when the brief itself fixes the number that fails (a `params` value, a size requirement; often a style difference): do not send it to a builder, ask the user to change the brief or to accept the difference.
- A check with status `accepted` (an accepted risk in the brief that is no worse than its record): the stage passes and it is not a failed loop. Report it as "accepted, still present" with the record's id, who and when, and the reason (`summary.json` `accepted`), every time, never as a pass.
- Physics `fail`: usually the design, not the builder. Start the reviewer, then take its judgement and the numbers to the user.
- **Fit `unknown` because the audit did not finish**: the engine makes a clearance (or an accepted risk) `unknown`, never `pass`, when the audit did not measure everything it rests on. The check's `measured.not_measured` lists what was not measured and why (its deadline, a per-pair or memory limit, the motion budget), and `measured.audit_cut_off` (also `audit_cut_off` in `summary.json`) says when the deadline stopped it. Tell the user which parts and motion were not measured; never present it as fine. To settle it, rerun the fit stage with a longer `audit_deadline_s` (`--audit-deadline-s`; default 3300, 0 for no limit) or measure the worst poses with `snapshot_measure distance`. A longer deadline does not help three kinds: `closed_loop_not_swept` (a linkage Jig cannot move), `neighbour_not_read` (a part the import could not read) and `neighbour_box_not_known` (an old snapshot whose mesh has a gap there: `snapshot_prepare` and check again). Their messages say what settles them: named poses for the linkage's worst positions and a measurement on the robot, or a new import. A closest approach the user measured is recorded as an accepted risk naming those parts, only on their word.
- **`moving_contacts`** in the reply, `summary.json` or `stage-fit.json`: a new part touches a part that moves against it. The clearance passed only because parts that touch count as joined; the CAD cannot tell a bearing from a rub. Put each `text` to the user before you call the fit checked, also when the stage passed. Meant: add it to that requirement's `intended_contacts` with their reason (refreeze, rerun fit) and it is not asked again. A rub: a brief change or a builder's fix, as for a failure. Never answer it yourself.
- **`positions_not_checked`**: a joint is locked at one value or suppressed in the CAD, or a named pose cannot be set, and in another position those parts could reach the new part. Tell the user which and that those positions were not checked; they can free the joint in the CAD (import again) or measure on the robot.
- **`accepted_not_swept`**: what an accepted risk covers that nobody measured: an accepted overlap that a joint could make deeper, or an accepted linkage or unread part. It can stand beside a result of any kind. Say each `text` every time, next to "accepted, still present", and never as measured.
- **`differs_nearby`**: a new part mounts to, touches or comes near a robot part the team marked as different. The stage passed against the CAD, not the robot: tell the user each `text`, and ask them to measure what it names or to correct Fusion and import again, before anything is printed.
- **A later stage with status `not_run`** has a `reason` ("the fit stage failed"): it was not tried on this version. Say so; it is neither passed nor failed. `to_reviewer` is missing from the summary, not empty, when physics did not run.
- Run `status == "review"` (`ok: false`, no failures, `to_reviewer` not empty): every stage ran, but some checks are `unknown` or borderline and need the reviewer. Start the reviewer; the run is not "passed" until the user accepts what it says, and `/jig:send-to-fusion` treats it as not passed.
  - **Borderline** means the number passes but rests on a judgement the engine flags: a margin within 20% above the required factor, or a calculation outside its theory (a fin bending beyond small-deflection theory: the strength factor can be 36 and the result still borderline). Present it as "borderline: <the reason in the message>, factor <n> against <required>", never as a pass, with what would settle it (usually a test of the printed part). The brief does not change for a borderline result unless the user wants a design with more margin; if they choose to build and test instead, record that in brief.md's risks.
  - **Unknown with `unmeasured_sizes`**: a `load_calc` size the engine could not find on the part (the message gives the calculation's own result as `calc_status`, the nearest feature sizes and the `measure` to add). That is a gap in the brief, not in the part: propose the brief edit (the `measure` it names), and on the user's yes edit, refreeze, commit and rerun physics.

## Stage 3b: the reviewer, only when needed

Start `jig:reviewer` (strongest model) only when at least one of these holds:

- `summary.json` `to_reviewer` is not empty (physics fail, borderline margin within 20% of the required factor, or unknown);
- a fit clearance is within 1 mm above its floor;
- a stage failed twice, or the builder says a requirement cannot be met.

Give it the brief, the run folder and the snapshot path, and the list of check ids that triggered it. It returns whether the concept does its job, and what it would change.

## The loop rules (enforced by the engine where it can)

- Each `jig check` call is one loop, a `--stage all` call too: it stops at the first stage that fails, returns that stage's failures, and marks the later ones `not_run`. Fix the failure and call the failed stage again. A check that fails in two loops with its brief inputs unchanged makes the next call return `status: "stopped"` with `back_to_planner`: the engine refuses to go on. Bring it to the user.
- An approved brief edit gives the affected checks fresh loops; part-file changes do not.
- `jig check` refuses an unfrozen brief, or one changed since its approval (`brief_not_approved`): nobody can build to a contract the user did not approve.

## Stage 4: present

When every stage passes (or the user accepted what does not): `check --stage all --pictures` (all checks are reused; only the pictures are drawn). If it comes back with a failure or a `not_run` stage, something changed since the stages passed: go back to that stage, do not present. Then the `jig-show` skill.

## After an edit

`brief_diff` names the checks the edit reaches. Rerun only the stages that hold them: the builder of each part whose part-stage check or params changed, then the fit and physics checkers for theirs. Reused checks stay reused; say which reran.
