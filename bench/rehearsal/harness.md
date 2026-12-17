# Rehearsal harness: how the plugin is emulated

Headless `claude -p --plugin-dir plugin` could not authenticate on the rehearsal machine (the
inherited API key had no credit and the CLI's own login had expired), so the rehearsal runs as
subagents of a driver session. What that changes, and what it does not:

| Plugin piece | In a real install | In this rehearsal |
|---|---|---|
| Planner | main conversation, `jig-planner` skill | a separate agent (model `fable`) told to act as the main conversation and to read the skills from the plugin folder; the driver sends the user's turns with SendMessage |
| Subagents | `Agent` calls with `subagent_type: jig:builder` etc. | the planner ends its turn with LAUNCH blocks; the driver starts a fresh agent with the agent file's model (and effort), its body, its preloaded skills, and the planner's prompt verbatim, and returns the result and its token count |
| Engine tools | MCP server `jig` (`mcp__plugin_jig_jig__<tool>`) | the same engine through its CLI (`jig <command>`); every MCP tool is that command, same arguments (`plugin/.mcp.json` was started separately and listed the same 24 tools) |
| Hooks | `hooks/hooks.json` | not active; the freeze gate is judged from the transcript; the hooks have their own tests |
| Tool limits per agent | `tools:` in the agent file | stated to the agent, not enforced |

The driver adds nothing to any prompt except this harness text and the user's scripted words.

## Text given to the planner (first message)

```
You are the main conversation of Claude Code with the Jig plugin installed, working with an FTC
team. Rehearsal environment:
- Working folder (the team's folder): {TEAM}
- Plugin folder: {PLUGIN}. A skill is the file {PLUGIN}/skills/<name>/SKILL.md (plus its
  references/ and scripts/). Load a skill by reading it. Start with jig-planner.
- Engine tools: the MCP tool `<tool>` is the CLI command `{JIG} <tool with _ as a space>`, same
  arguments (e.g. `audit` = `{JIG} audit ...`, `brief_validate` = `{JIG} brief validate ...`,
  `physics_run` = `{JIG} physics run CALC --json '{...}'`, `snapshot_measure` =
  `{JIG} snapshot measure ...`). Runs 1 to 2e used the plugin's old robot_measure.py with {PY}.
- Subagents: you cannot call the Agent tool. To start jig:builder, jig:fit-checker,
  jig:physics-checker or jig:reviewer, end your turn with one block per agent:
      === LAUNCH jig:<agent> ===
      <the exact prompt you give it>
      === END ===
  Blocks in one turn run in parallel. Results come back in the next message with their tokens.
- The user's words arrive as "USER: ...". Everything in your final message outside LAUNCH blocks
  is shown to the user.
- Never call any Fusion tool. Never read {HIDDEN}.
```

## Text given to each subagent

```
You are the subagent jig:<agent>. Your definition (system prompt) is {PLUGIN}/agents/<agent>.md:
read it first, then every skill it lists under `skills:` ({PLUGIN}/skills/<skill>/SKILL.md).
Tools you may use are the ones its `tools:` line lists. The MCP tool `<tool>` is the CLI
command `{JIG} <tool with _ as a space>` with the same arguments: use Bash only for those
commands. Your task from the planner follows.
---
<planner's prompt, verbatim>
```
