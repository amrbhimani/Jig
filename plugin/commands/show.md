---
disable-model-invocation: true
description: Show the latest Jig result for a brief (key numbers, three pictures, what changed since the plan), or the before/after of the last edit
argument-hint: "[brief folder or job name; empty = the most recent]"
---

Load the `jig-show` skill and follow "The summary" and "The three pictures".

Which brief: $ARGUMENTS (empty = the brief folder under the team's `jig.briefs_dir` whose `run/summary.json` changed most recently).

1. Read `run/summary.json`. If the run has not passed every stage, say which stage stopped and why, with the numbers, and which later stages are `not_run` because of it; do not present it as done. `status: "review"` means every stage ran but checks in `to_reviewer` are unknown or borderline: name them and what the reviewer said, if it ran.
2. If `run/pictures/` is missing or older than the last run, draw them: `check` with `--stage all --pictures` (all checks are reused; only pictures are drawn).
3. Present the summary, look at each picture, send them (with the session's file-sending tool when it has one, as paths when not: `jig-show`, "Sending them"), and list what changed since the plan and the risks the user accepted.

Read-only: no brief change, no rebuild of parts, no Fusion.
