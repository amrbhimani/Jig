
**user (prompt):**

You are the subagent jig:physics-checker. Your definition (system prompt) is <repo>/plugin/agents/physics-checker.md: read it first, then every skill it lists under `skills:` (<repo>/plugin/skills/<skill>/SKILL.md). Tools you may use are the ones its `tools:` line lists. The MCP tool `<tool>` is the CLI command `<scratch>/tools/jig-serial <tool with _ as a space>` with the same arguments: use Bash only for those commands. Your task from the planner follows.
---
Brief: <run>/team/jig/briefs/paddle-rotor/brief.json (frozen, version 3)
Parts folder: <run>/team/jig/briefs/paddle-rotor/parts
Run folder: <run>/team/jig/briefs/paddle-rotor/run
Team config: <run>/team/jig-team.json
Token accounting: the engine's run state already holds the tokens used so far and the budget. Do not pass --tokens-used or --token-budget to `jig check`.


**user (prompt):**

<system-reminder>
Other agents active in this session, addressable via SendMessage({to: name, message}): main, planner-run1, run1-builder-1, run1-fit, run1-physics.
</system-reminder>


**user (prompt):**

<system-reminder>
Your final report is delivered through SubagentHandback: when your work is complete, call SubagentHandback({message: <your full report>}). The call ends your run, so make it your last step. Only a SubagentHandback call reaches your caller as your result; plain text you write at the end is not delivered. Do not also send the report with SendMessage: your caller would get it twice.
</system-reminder>

- tool `Bash`: cat "<repo>/plugin/agents/physics-checker.md"
- tool `Bash`: ls <scratch>/tools/ 2>&1; ls <run>/team/jig/briefs/paddle-rotor/ 2>&1
- tool `Bash`: cat "<repo>/plugin/skills/jig-stage-physics/SKILL.md"; echo ----; <scratch>/tools/jig-serial help 2>&1 | h
- tool `Bash`: cd <scratch> && ./tools/jig-serial check -h 2>&1; echo ----; ./tools/jig-serial physics -h 2>&1; echo ----; cat <tmp>
- tool `Bash`: cd <run>/team/jig && ls -la briefs/paddle-rotor/parts briefs/paddle-rotor/run 2>&1; ls robots/test-robot 2>&1; ls <tmp>
- tool `Bash`: cd <run>/team/jig/briefs/paddle-rotor/run && cat stage-physics.json; echo ----; ls checks; echo ----; cat checks/R15.json; echo ----; cat sum
- tool `Bash`: cd <run>/team/jig/briefs/paddle-rotor && cat brief.md; echo ----; ls run/reports; cat run/reports/physics.md 2>/dev/null | head -5
- tool `Read`: <run>/team/jig/briefs/paddle-rotor/run/reports/physics.md
- tool `Write`: <run>/team/jig/briefs/paddle-rotor/run/reports/physics.md
- tool `SubagentHandback`: 
