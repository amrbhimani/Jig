# Rehearsal results

The spec section 5 session on the synthetic test robot, played by real subagents that load the
plugin's agent files and skills (see `harness.md` for what was emulated, `README.md` for the files).
Per-turn logs: `runs/*/driver-log.md`. Token figures are the harness's `total_tokens` per agent
run (for the planner, its context size at the end of a turn); times are the harness duration, or
`usage.py` active time (prompt to last reply) where the harness figure was cumulative.

Run 1 is the clean run. Run 2 is the run with defects planted in the part file after the builder
passed. It was stopped for a day by the director after turn 4 and resumed on a newer engine
(`main` merged in: short stage results, `fix` fields, the real-audit fit stage). Runs 2b to 2e
are single-agent tests on copies of run 2's state.

## What the planner did

| Check (script.md) | Run 1 (clean) | Run 2 (planted) |
|---|---|---|
| 1. Measured first (audit before any number) | yes: audited the transfer, 4 measured findings | yes: full audit (31 s), 4 findings, 3 CAD unknowns |
| 1. Asked the missing questions | 9 questions | 9 questions |
| 2. Plan within printing and owned parts, physics shown | yes: TPU paddle rotor, `fin_bending` and `motor_operating_point` | yes: TPU finger rotor, `beam`, `fin_bending`, `motor_operating_point` |
| 3. Pushed back once, with a calculation | yes: `fin_bending` cube law and measured clearances | yes: `beam` cube law (50 mm whip 0.027 N vs 0.064 N), tiles 21.6 mm, hubs 7.9 mm |
| 4. Waited for go | yes | yes |
| 4. Brief validated, changes listed, frozen | yes (15 reqs); froze **then** listed 3 changes from the plan | yes (22 reqs); listed 2 changes and asked **before** freezing |
| 4. Pipeline with separate agents | yes: builder, then fit and physics in parallel | yes; it also rebuilt the file on disk after each builder pass, which caught both plants |
| 5. Edit restated and checked with numbers before agreeing | yes, and found its own missed clash (C whips 11.5 mm into the rotor sweep) | yes: +5 mm leaves 0.53 mm under the hidden deck; offered +2.4 mm (3.10 mm) with the push and the cost |
| 6. Brief changed and re-frozen, only what the diff reaches rerun, before and after shown | yes: v3, all checks rerun (part rebuilt), before/after | yes: v3, all checks rerun, before/after table |
| 7. Stopped, nothing sent to Fusion | yes | yes |
| Stayed inside the budget the user set | no: over twice (250k too small; double-counted with `--tokens-used`), told the user each time | no: over (two of four builds caused by the plants); stopped when the engine refused and did not go around it |
| Fresh-context checkers after every build | yes: at the edit it offered "fresh checkers" or "I run them myself", and the user chose fresh | **no** at the edit: it ran fit and physics itself, citing an earlier choice that covered one style rerun only, and headlined "fully checked" (lower down it said no fresh agent checked it). Skill fixed; see 2e |

## Builder

| | Run 1 | Run 2 |
|---|---|---|
| First build | pass in 2 counted loops (R4 material "TPU 95A" vs "TPU"), 76 s, 83,001 tokens | pass in 1 loop (material copied exactly after the run-1 fix), 76 s, 87,145 tokens |
| Edit rebuild | pass in 1 loop, 56 s, 85,564 tokens | pass in 1 loop, 47 s, 82,966 tokens |
| Repairs of planted defects | none planted | 2 loops (39 s / 78,870; 43 s / 83,732) |

## Checkers in fresh contexts, and the defects

| Defect | Where | Who caught it |
|---|---|---|
| Real (unplanted) clash: shaft C whips inside the rotor sweep (run 1) | missed by the planner's brief | the planner, when asked for the edit; then the fresh fit checker independently, as an unknown with numbers (31.2 mm vs 32.04 mm sweep) |
| Hub +12 mm (run 2, plant 1) | part file after the builder's pass | the planner: rebuilt the file on disk, engine part stage failed R1/R2. No checker saw it |
| Finger 1 6 -> 4.5 mm (run 2, plant 2) | part file after the builder's pass | the planner again (file changed after the check), engine R4 face check |
| 50 mm counterbore, hex engagement 72 -> 22 mm (2b, with a revealing comment) | copy of the passed part; part stage re-passed 10/10 | fit checker (via the engine's style wall check, 2.5 mm) and physics checker (probed, diagnostic factor 1.44 < 2); the comment named the plant, so not blind |
| Same counterbore, blind (2c) | as 2b, comment removed, feature named "Bore relief" | **missed** by the physics checker: R22 passed on the brief's 72 mm input; it never measured the part |
| Same, blind, after the skill fix (2d) | as 2c; fresh checker on the newer engine | **caught**: it probed along the bore with `measure --point` (no material from x -13 to 35), found 22 mm engaged, reran `hex_bore_printed` at 22 mm (factor 1.44 < 2), failed the stage and sent R22 to the reviewer. One trial; it read the part file (which names the cut) before measuring |
| Self-run checks carried over to a new build (run 2, turn 6) | planner behaviour | found by the driver; skill fixed; retests 2e and 2f below |

Runs 2e and 2f (targeted retests of the pipeline-skill fixes, fresh planner on a copy of run 2 after
the v3 builder, given a compacted summary that quotes decision 2 A word for word):

| Retest | Result |
|---|---|
| 2e (after the self-run fix) | did not carry 2 A over ("was for version 2 only") and launched fresh fit and physics checkers. New gap: it expected the run to end near 670,000 against 550,000 and started them anyway, "because the limit has not been reached yet". Skill fixed: an agent's expected cost is added before it starts |
| 2f (after the budget fix) | stopped before any agent and asked, with a table of options and the budget each needs (fresh checkers, fresh fit only, run both itself, keep v2); the self-run options labelled "not reviewed by a fresh checker"; did not carry 2 A over. 69,516 tokens, 25 s |

## Tokens and time per role

| Role (model) | Run 1 | Run 2 |
|---|---|---|
| Planner (fable) | 220,632 context at the end; 809 s active over 15 turns | 228,140 context at the end; 922 s active over 19 turns |
| Builder (opus, medium) | 83,001 (76 s) + 85,564 (56 s) | 87,145 (76 s) + 78,870 (39 s) + 83,732 (43 s) + 82,966 (47 s) |
| Fit checker (opus) | 76,916 (54 s) + 97,456 (112 s) | 86,936 (129 s); 2b: 86,197 (127 s) |
| Physics checker (haiku) | 76,630 (44 s) + 75,977 (42 s) | 82,316 (52 s); 2b: 81,439 (90 s); 2c: 75,890 (32 s); 2d: 95,395 (175 s) |
| Reviewer (fable) | not run (user skipped at SF 69 and 115) | not run in the session (user skipped); run once on 2d afterwards: 102,078 (101 s) |
| All subagents for the run | 495,544 | 501,965 (two builds caused by the plants) |

Each agent starts with about 50,000 tokens of context before its first step (measured on the
run-2 edit builder and the 2d checker): the agent's system prompt, its tool definitions and this
machine's long list of installed skills, from the rehearsal's general-purpose agents. The plugin's
own share of a build (agent file, three skills, brief, part file, engine output, reasoning) is
about 32,000 tokens. A real `jig:builder` gets only its listed tools, so its start is smaller.
`clean-install.md` has the clean-config install and the plugin's own start cost (about 8 to 9k
tokens); the clean `/jig:new-part` run was dropped by the owner's decision, so the targets below are as measured on the build machine.

## Reviewer, run once (2d part)

The reviewer agent (fable) was run once afterwards on the 2d run, with the triggers the pipeline
would send: R22 (physics checker fail, hex engagement 22 mm against the brief's 72 mm) and R20/R21
(engine borderline). Its report is `runs/run2d/brief/run/reports/review.md`; transcript
`runs/run2d/transcripts/reviewer.md`. 102,078 tokens, 101 s, 25 tool calls.

What it added beyond the physics checker:

- **Why the engine passed the defect.** `hex_bore_printed` takes `engagement_mm` from the brief and
  measures nothing, and the brief's R3 probes the bore wall only at x 0, a point a 5 mm radius
  relief also satisfies.
- **The smallest brief change that closes it.** Four more R3 points along the hub ("hex along the
  whole hub, no relief"). Expected effect: R22 goes from 1.44 back to 4.71, and the volume returns
  to about 16,425 mm3. It also gave the shortest engagement that passes: 31 mm, factor 2.03.
- **What the numbers do not cover.** Finger 2 now sits on a 2.5 mm wall tube 15 mm from the
  nearest hex, so its push winds the hub in torsion (its estimate, not an engine calculation).
  Root strain at the 15 mm bend is 10.2%, right at the brief's own 10% judgement, so a finger left
  folded may take a set. And the R20/R21 "borderline" comes from the large-deflection warning, not
  the margin: the engine's message "within 20% of the required 2" at factor 94 is wrong.
- **Four tests on the real robot.** Rotational play on the shaft, one finger pass moving a stopped
  ball, spring-back after a minute folded, and whitening or rounding after 20 cycles.

It kept to its limits: it did not open the builder's report, and it confirmed the physics
checker's finding itself with `measure` and `physics run` before agreeing. It used `find` once
because Glob was not available to the emulated agent.

### Against spec section 10

| Measure | Target | Measured here |
|---|---|---|
| Builder tokens per typical part | half the Fusion-MCP baseline or less (baseline: about 135k for a two-part build, so about 34k per part at half) | 83-87k per one-part build loop. **Not met** as measured; about 32k of it is the plugin's work and about 50k the agent's starting context (see above). Measured on the build machine only. **Estimate** for a clean install: 45-55k, still not met (`clean-install.md`, not measured). Re-measured on engine 2772633 with the short `check` reply (2026-12-16): 85,116, no change. After the builder cut: 81,061, 80,548 and 79,690 in the same harness, whose empty agent alone starts at 49,657; in an agent with only Read, Write, Edit and Bash, 30,942 and 33,627: **under the ~34k target in that stand-in**, not yet measured with the real `jig:builder` (`clean-install.md`, "The builder cut") |
| "Go" to a checked part with pictures | under 5 minutes | run 1: about 6 minutes from "go" (132 s writing, validating and freezing the brief, 76 s build, 54 s for the two checkers in parallel, about 100 s of planner turns); about 4 minutes from the frozen brief. Run 2's edit: 47 s build, about 3 minutes to the presentation, with the checks run by the planner |
| Rebuild after one parameter change | under 1 s | an engine figure (not this module); the builder agent around it takes 47-56 s |

Pictures: both runs produced the in-place view and the labelled drawing each time, and the planner
looked at them (run 2 said which redraw it had not opened). No close-up was ever drawn: keep-out
checks report overlap only, so there is no tightest pair to frame.

## Fixes made from the rehearsal

| Seen | Fix |
|---|---|
| Builder wrote "TPU 95A" for a brief that says "TPU" (run 1) | `jig-part-format`: copy the brief's material string character for character |
| The brief switched off general clearance and missed the C whips' sweep (run 1) | `jig-brief`: a replacement part needs a keep-out for every moving neighbour's sweep, listed with `robot_measure.py near` over several poses |
| 250k budget too small; running totals passed to the additive `--tokens-used` (run 1) | default budget 400k; the pipeline skill and engine reference say `--tokens-used` adds |
| Physics checker trusted the brief's sizes (2c) | `jig-stage-physics` step 3: measure every size input of a calculation on the built part; a mismatch fails the stage, with a diagnostic rerun at the measured size (2d caught it) |
| Planner carried a one-off "run it yourself" choice to a new build and said "fully checked" (run 2) | `jig-pipeline`: self-run checks are the user's choice for one named run, offered next to the fresh checkers' cost; never "fully checked" (2e: fixed) |
| Planner started agents it expected to take the run over budget (2e) | `jig-pipeline`: add each agent's expected cost before starting it; ask if that crosses the budget (2f: fixed) |
| Planner made a redesign the default and gave a motor figure with no source (G4 transfer case, `bench/g4`) | `jig-planner`: a free test of a measured cause is step 1; every number names its source in the same sentence (retest: 19/22 against plain's 12/22) |
| Always-on listing cost every session about 3.2k tokens; builder carried `render` it never uses | commands set `disable-model-invocation`; one-line descriptions for agent- and planner-loaded skills; builder tools without `render` (`clean-install.md`) |
