
**user (prompt):**

You are the subagent jig:physics-checker. Your definition (system prompt) is <repo>/plugin/agents/physics-checker.md:
read it first, then every skill it lists under `skills:` (<repo>/plugin/skills/<skill>/SKILL.md).
Tools you may use are the ones its `tools:` line lists. The MCP tool `<tool>` is the CLI
command `<scratch>/tools/jig-serial <tool with _ as a space>` with the same arguments: use Bash only for those
commands. Your task from the planner follows.
---
Brief: <run>/team/jig/briefs/paddle-rotor/brief.json (frozen)
Parts folder: <run>/team/jig/briefs/paddle-rotor/parts
Run folder: <run>/team/jig/briefs/paddle-rotor/run
Team config: <run>/team/jig-team.json


**user (prompt):**

<system-reminder>
Other agents active in this session, addressable via SendMessage({to: name, message}): main, planner-run1, run1-builder-1, run1-fit.
</system-reminder>


**user (prompt):**

<system-reminder>
Your final report is delivered through SubagentHandback: when your work is complete, call SubagentHandback({message: <your full report>}). The call ends your run, so make it your last step. Only a SubagentHandback call reaches your caller as your result; plain text you write at the end is not delivered. Do not also send the report with SendMessage: your caller would get it twice.
</system-reminder>

- tool `Bash`: cat "<repo>/plugin/agents/physics-checker.md"
- tool `Bash`: cat <run>/team/jig/briefs/paddle-rotor/brief.json; echo ---; ls -la <run>/team/jig
- tool `Bash`: cat "<repo>/plugin/skills/jig-stage-physics/SKILL.md"; echo ---; ls -la <scratch>/tools/ 2>&1; cat /privat
- tool `Bash`: J=<scratch>/tools/jig-serial; $J --help 2>&1 | head -60; echo ---; $J check --help 2>&1 | head -40; echo ---; $J physics list --help 2>&1 | head -20; echo ---; 
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/paddle-rotor; ls -R "$B/run" | head -80; echo -
- tool `Bash`: B=<run>/team/jig/briefs/paddle-rotor; ls "$B/run/checks"; echo ---; cat "$B/run/checks/R15.json" 2>/dev/null; echo ---; ls "$B/run/"; cat "$B
- tool `Bash`: B=<run>/team/jig/briefs/paddle-rotor; ls -la "$B"; J=<scratch>/tools/jig-serial; $J physics list 2>&1
- tool `Bash`: cat "<run>/team/jig/briefs/paddle-rotor/brief.md"
- tool `Write`: <run>/team/jig/briefs/paddle-rotor/run/reports/physics.md
- tool `SubagentHandback`: 
