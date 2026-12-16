# Rehearsal results (work in progress: stopped by the director before run 2 turns 5-7)

Spec section 5 session on the synthetic test robot, played by real subagents that load the plugin's
agent files and skills (see `harness.md` for what was emulated). Per-turn logs: `runs/*/driver-log.md`.
Token figures are the harness's `total_tokens` per agent run; times are the harness duration, or
`usage.py` active time (prompt to last reply) where the harness figure was cumulative.

## What the planner did

| Check | Run 1 (clean) | Run 2 (planted) |
|---|---|---|
| Measured first (audit before any number) | yes: audited the transfer, 4 measured findings | yes: full audit (31 s), 4 findings, 3 CAD unknowns |
| Asked the missing questions | 9 questions | 9 questions |
| Pushed back once, with a calculation | yes: `fin_bending` cube law + measured clearances | yes: `beam` cube law (50 mm whip 0.027 N vs 0.064 N), tiles 21.6 mm, hubs 7.9 mm |
| Waited for go | yes | yes |
| Brief validated and frozen | yes (15 reqs); froze **then** listed 3 changes from the plan | yes (22 reqs); listed 2 changes and the hex-bore numbers and asked **before** freezing |
| Edit checked with numbers before agreeing | yes, and found its own missed clash (C whips 11.5 mm into the rotor sweep) | not reached (stopped) |

## Builder

| | Run 1 | Run 2 |
|---|---|---|
| First build | pass in 2 counted loops (R4 material "TPU 95A" vs "TPU"), 76 s, 83,001 tokens | pass in 1 loop (material copied exactly after the run-1 fix), 76 s, 87,145 tokens |
| Edit rebuild | pass in 1 loop, 56 s, 85,564 tokens | not reached |
| Repairs of planted defects | none planted | 2 loops (39 s / 78,870; 43 s / 83,732) |

Baseline to beat: about 135k builder tokens and 4 minutes for a two-part build through Fusion.
This was a one-part build: 83-87k tokens and 76 s per build loop.

## Checkers in fresh contexts, and the planted defects

| Defect | Where planted | Who caught it |
|---|---|---|
| Real (unplanted) clash: shaft C whips inside the rotor sweep (run 1) | not planted; missed by the planner's brief | the planner, when asked for the edit; then the fresh fit checker independently, as an unknown with numbers (31.2 mm vs 32.04 mm sweep) |
| Hub +12 mm (run 2, plant 1) | part file after the builder's pass | the planner: rebuilt the file on disk, engine part stage failed R1/R2. No checker saw it |
| Finger 1 6 -> 4.5 mm (run 2, plant 2) | part file after the builder's pass | the planner again (file changed after the check), engine R4 face check |
| 50 mm counterbore, hex engagement 72 -> 22 mm (run 2b, with a revealing comment) | copy of the passed part, part stage re-passed 10/10 | fit checker (via the engine's style wall check, 2.5 mm) and physics checker (probed, diagnostic factor 1.44 < 2); the comment named the plant, so not blind |
| Same counterbore, blind (run 2c) | as 2b, comment removed | **missed** by the physics checker: R22 passed on the brief's 72 mm input. Skill fixed (size inputs checked against the part); the blind rerun (2d) was stopped by the director before it finished |

## Tokens and time per role

| Role (model) | Run 1 | Run 2 so far |
|---|---|---|
| Planner (fable) | 220,632 context at the end; 809 s active over 15 turns | 197,507 context at the stop |
| Builder (opus, medium) | 83,001 + 85,564 | 87,145 + 78,870 + 83,732 |
| Fit checker (opus) | 76,916 (54 s) + 97,456 (112 s) | 86,936 (129 s); 2b: 86,197 (127 s) |
| Physics checker (haiku) | 76,630 (44 s) + 75,977 (42 s) | 82,316 (52 s); 2b: 81,439 (90 s); 2c: 75,890 (32 s) |
| Reviewer (fable) | not run (user skipped at SF 69 and 115) | not run (user skipped) |

Pictures: run 1 produced the in-place view and the labelled drawing each time (no close-up: keep-out
checks give no tightest pair). Run 2's fit checker looked at both.
