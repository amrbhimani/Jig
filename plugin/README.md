# Jig plugin for Claude Code

An engineering partner for robot design (FTC first). It audits your robot snapshot, argues with you using real physics, writes a brief you approve, builds the part headlessly with the Jig engine, has separate agents check it against the brief, the robot and the physics, and shows you pictures. Fusion is used only to import the robot and to send finished parts back.

## Install

First install **uv**, **git** and the engine: steps 1 and 2 of [Getting started](https://github.com/amrbhimani/Jig/blob/main/docs/guide/getting-started.md). Do that before you start Claude Code with the plugin: the plugin's first start installs the engine if it is not there yet, and Claude Code waits only 30 seconds for it ([why](https://github.com/amrbhimani/Jig/blob/main/docs/guide/getting-started.md#6-use-it-from-claude-code)). Then, in Claude Code:

```
/plugin marketplace add amrbhimani/Jig
/plugin install jig@jig
```

The plugin starts the engine as an MCP server with `uvx`, pinned to one engine commit (see `.mcp.json`), and runs offline from uv's cache once everything is downloaded (Python 3.12 and the geometry kernel, about 600 MB, prebuilt, no compiler). For Fusion import and send-back you also need Autodesk Fusion with its MCP connector.

To check the install, ask Claude to check the Jig install: it runs the engine's `doctor` and builds a small test plate that comes with the plugin. A server that only lists its tools has not proved the geometry kernel loads.

Set `JIG_ENGINE_SOURCE` to a local `engine/` folder to run a development checkout of the engine.

## Commands

| Command | What it does |
|---|---|
| `/jig:import-robot` | read the robot from Fusion into a snapshot (read-only), check it, audit it |
| `/jig:audit [mechanism]` | the robot audit: clashes, motion sweeps, clearances, modelling errors, rules, mass, unknowns |
| `/jig:new-part <problem>` | the design conversation: measure, argue with numbers, ask, wait for your go, then brief, build and check |
| `/jig:show [job]` | the latest result: key numbers, three pictures, what changed |
| `/jig:send-to-fusion [job]` | new Fusion documents with a real timeline, in your work folder only, compared with the native build; if you ask, placed in your robot copy |

## Agents and models

| Role | Where | Default model | Sees |
|---|---|---|---|
| Planner | your main conversation (`jig-planner` skill) | the model you chose; the strongest is best | everything |
| Builder (one per part, in parallel) | `agents/builder.md` | sonnet, medium effort, 40 turns | its own part's view of the frozen brief, `brief.md`, the part format, the team config's fits; checks only its own part (`check --part`) |
| Fit checker | `agents/fit-checker.md` | sonnet, 25 turns, fresh context | each part's fit view of the brief, parts, snapshot, engine output; never a builder's reasoning |
| Physics checker | `agents/physics-checker.md` | haiku, 15 turns, fresh context | brief, parts, engine output |
| Reviewer | `agents/reviewer.md` | fable, 15 turns, only for failures and borderline margins | brief, engine output, pictures |

Change a role's model in `jig-team.json` (`agents.<role>.model`); the planner passes it when it starts the agent. The token budget per run is `agents.token_budget_per_run`.

## Safety: what code enforces and what only instructions say

Enforced by code:

| Rule | By |
|---|---|
| Every Fusion script asserts the active document (textual check for `expect_doc`, `guard_write`, or the engine's `.guard()`); the one exception is a read-only run of the engine's document listing (`fusion-candidates-script`), which opens no document | hook `fusion-pre` |
| A Fusion write that saves without the work-folder guard, or names a `never_edit` / `robot_originals` path and saves, is refused | hook `fusion-pre` |
| Fusion hub file deletes, moves, renames and `executeTextCommand` are refused; other Fusion features (purchase, images) are refused | hook `fusion-pre` |
| Every Fusion write, save, save-and-close, undo and redo asks you first | hook `fusion-pre` (permission "ask") |
| Every Fusion read asks you first, once per document per session, naming the document (taken from the engine's script or `expect_doc`); a read whose document the hook cannot name (a screenshot, an unnamed script) asks every time; API documentation reads do not ask | hooks `fusion-pre` / `fusion-post` |
| One Fusion script at a time (lock, 90 s expiry) | hooks `fusion-pre` / `fusion-post` |
| Subagents never call Fusion | hook `fusion-pre` |
| A brief is frozen only when your last message approves (go, yes, approve, build it) | hook `freeze` |
| Approval records (`*.lock.json`, `versions/`) are never edited; subagents never edit a brief; checkers write only their reports | hook `files` |
| No Jig agent has a web, browser or shell tool (a hook test reads every agent's `tools` line) | agent definitions, `plugin/hooks/tests` |
| While the project holds a snapshot of a real robot (any `robots/*` or `jig.snapshot` import that is not the synthetic test robot), every web fetch, web search and browser action from your conversation asks first, saying team data must not go into the request | hook `web` |
| Each builder writes only the one part it owns (its first write claims it) and its own report; a part another running builder owns is refused | hooks `files` / `agent-stop` |
| The pipeline refuses an unapproved brief, or one changed since approval | engine (`jig check`) |
| Each frozen brief version is committed on its own (only the brief, its lock and `versions/`; message `Jig brief <name>: version <n>`), skipped with a line outside a git repository; never pushed | `skills/jig-brief/scripts/commit_brief.py`, run by the planner after each freeze |
| A check failing in two loops stops the pipeline and goes back to you | engine (`jig check`) |
| Each agent's tools and turn limit | agent definitions (`tools`, `maxTurns`) |
| The engine's Fusion scripts assert the hub, project and active document, create new documents or place parts in the robot copy, and save only into allowed folders | engine (`jig fusion-script` runtime) |

Only by instruction (skills and agent prompts): measure before stating; ask before building; disagree once then follow; fewest parts and the deadline rule; nothing built before your go (the freeze hook checks wording, not meaning); never change an approved decision silently; a known clash is a blocker; never save a Fusion document you did not approve beyond the "ask" prompt; checkers never read the builder's report; the token budget across agents (the planner adds the agents' reported tokens); what actually goes into a web request you approve (the `web` hook asks, it cannot read meaning).

The hooks' textual checks prove a guard call is present, not that it runs first or checks the right document; the engine's runtime guards and Fusion itself are the second line.
