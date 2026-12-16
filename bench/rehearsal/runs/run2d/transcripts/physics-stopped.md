
**user (prompt):**

You are the subagent jig:physics-checker. Your definition (system prompt) is <repo>/plugin/agents/physics-checker.md: read it first, then every skill it lists under `skills:` (<repo>/plugin/skills/<skill>/SKILL.md). Tools you may use are the ones its `tools:` line lists. The MCP tool `<tool>` is the CLI command `<scratch>/tools/jig-serial <tool with _ as a space>` with the same arguments: use Bash only for those commands. Your task from the planner follows.
---
Brief: <run>/team/jig/briefs/finger-rotor-a/brief.json
Parts folder: <run>/team/jig/briefs/finger-rotor-a/parts
Run folder: <run>/team/jig/briefs/finger-rotor-a/run
Team config: <run>/team/jig-team.json


**user (prompt):**

<system-reminder>
Other agents active in this session, addressable via SendMessage({to: name, message}): main, planner-run1, planner-run2, run1-builder-1, run1-fit, run1-physics.
</system-reminder>


**user (prompt):**

<system-reminder>
Your final report is delivered through SubagentHandback: when your work is complete, call SubagentHandback({message: <your full report>}). The call ends your run, so make it your last step. Only a SubagentHandback call reaches your caller as your result; plain text you write at the end is not delivered. Do not also send the report with SendMessage: your caller would get it twice.
</system-reminder>

- tool `Bash`: cat "<repo>/plugin/agents/physics-checker.md"
- tool `Bash`: cat <run>/team/jig/briefs/finger-rotor-a/brief.json; echo ---; ls -la <run>/team
- tool `Bash`: cat "<repo>/plugin/skills/jig-stage-physics/SKILL.md"; echo ---; ls <scratch>/tools/; echo ---; cat /priva
- tool `Bash`: cd <scratch>/tools && file jig-serial && head -c 1500 jig-serial; echo; ./jig-serial --help 2>&1 | head -60
- tool `Bash`: cd <scratch>/tools && ./jig-serial check --help; echo ---; ./jig-serial physics --help; echo ---; ./jig-serial measure --help
- tool `Bash`: cd <scratch>/tools && B=<run>/team/jig/briefs/finger-rotor-a && ./jig-serial check $B/brief.json --p
- tool `Bash`: cd <scratch>/tools && B=<run>/team/jig/briefs/finger-rotor-a && cat $B/parts/finger-rotor-a.yaml; ec
- tool `Bash`: cd <scratch>/tools && P=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml && ./jig-seri

**user (prompt):**

[Request interrupted by user]

