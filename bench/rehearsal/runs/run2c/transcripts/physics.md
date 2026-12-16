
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
- tool `Bash`: cd "<repo>/plugin/skills" && cat jig-stage-physics/SKILL.md; echo ---; ls <scratch>/tools/ ; ls -R /privat
- tool `Bash`: cd <run>/team/jig/briefs/finger-rotor-a/ && cat brief.json; echo ---; cat run/stage-physics.json 2>/dev/null; echo ---; ls run/reports; /pri
- tool `Bash`: cd <run>/team && ls; grep -n -i snapshot jig-team.json | head; find <run> -maxde
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a; $J check "$B/brief.json" --par
- tool `Bash`: B=<run>/team/jig/briefs/finger-rotor-a/run; cat $B/stage-physics.json | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['status
- tool `Bash`: B=<run>/team/jig/briefs/finger-rotor-a; cat $B/brief.md; echo ---; ls $B/run/reports; cat $B/run/reports/physics.md 2>/dev/null | head -5
- tool `Write`: <run>/team/jig/briefs/finger-rotor-a/run/reports/physics.md
- tool `SubagentHandback`: 
