# Plugin rehearsal

The spec section 5 session ("our transfer jams") played against the synthetic test robot, with
real subagents that load the plugin's agent files and skills. It checks the plugin's behaviour
(audit first, ask, push back with a number, freeze on go, separate checkers, edit with
before/after), and measures tokens and time per role. Results: [results.md](results.md).

## Files

| File | What |
|---|---|
| `script.md` | the scripted user: fact sheet, the seven turns word for word, what each turn should show |
| `pin-check.py` | the engine-pin check: starts the server exactly as `plugin/.mcp.json` does, then calls `doctor`, `build` on a part file, `testrobot_make`, `snapshot_info`, `snapshot_measure` and `fusion_place_script` (offline: the run2e brief's three `replaces` must be in the plan, so an engine older than that feature fails); exits 1 on any failure. Run it after every pin move: `python3 bench/rehearsal/pin-check.py plugin/.mcp.json <empty folder> engine/examples/parts/motor-bracket.yaml` |
| `harness.md` | how the plugin is emulated (planner as an agent, LAUNCH blocks for subagents, engine CLI for MCP tools) and the exact text each agent gets |
| `setup.sh` | makes a fresh team folder: test robot, team config, empty lessons log; ground truth kept outside the team folder |
| `team/` | the team config (`jig-team.json`) and the empty lessons log copied into each run |
| `plant.py` | plants a defect in a part file after the builder passed (`--mm`, `--feature NAME`) |
| `usage.py` | tokens and active time per agent from its transcript (`active_s` = prompt to last reply, per turn) |
| `collect.sh` | copies one run's transcripts, usage, brief records and lessons into `runs/<run>/`, with local paths replaced by `<repo>`, `<run>`, `<scratch>`, `<home>` |
| `runs/run1/` | clean run, turns 1 to 7 |
| `runs/run2/` | run with planted defects in the part file, turns 1 to 7 |
| `runs/run2b` to `run2d` | blind checker tests on a copy of run 2's passed part with a defect no engine check sees |
| `runs/run2e` | targeted planner retests 2e and 2f of the pipeline-skill fixes, on a copy of run 2 after the edit build |
| `reader-walk-2026-12-22.md` | one fresh reader on the changed audit, brief and fit skills: what it did, where the text misled it |
| `clean-install.md` | the marketplace install in a clean Claude Code config, and the plugin's own token cost before and after the cuts |
| `runs/run2d/transcripts/reviewer.md` | the reviewer agent's one run, on the 2d part (its report is in `runs/run2d/brief/run/reports/review.md`) |

`run1` and `run2` have `driver-log.md` (one row per turn or agent run, with model, time, tokens and
what happened; the rows for 2b to 2f are in run 2's log). Each run folder has `transcripts/` (each agent's tool calls and messages, and its `.usage.json`),
`brief/` (brief.md, brief.json, versions, part files, run state and reports; no built geometry) and
`jig-lessons.after.md`.

The briefs of `run1` to `run2d` are history and no longer pass `jig brief validate` (engine 53404b7 and later). Each names a material family (`TPU`, `PETG`) in a `material` requirement where its part names the engine material. `run2e` (version 5) and `two-part` (version 2) validate.

## Running it again

1. `sh setup.sh <scratch>/runN <path to jig>`.
2. Start the planner agent with the first-message text in `harness.md` (model `fable`), then send
   the turns of `script.md` as `USER: ...`. For each LAUNCH block, start a fresh agent with the
   subagent text in `harness.md`, the agent file's model and the planner's prompt verbatim; send
   back the result and its tokens. Use a lock wrapper around `jig` so only one engine call runs
   at a time, as the MCP server does.
3. For a planted run, run `plant.py` on the part file after the builder reports a pass and
   before the checkers start.
4. `sh collect.sh runN <scratch>/runN <tasks dir> planner=<id> builder-1=<id> ...`, then check
   the copied files for personal paths before committing.

Nothing here calls Fusion: the rehearsal ends with the user's "don't send anything to Fusion".

The G4 planning benchmark (Jig's planner against plain Claude) is in `bench/g4/`.
