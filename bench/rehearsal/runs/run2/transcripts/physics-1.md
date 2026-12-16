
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
- tool `Bash`: ls "<repo>/plugin/skills/jig-stage-physics/" && cat "<repo>/plugin/skills/jig-stage-physics/
- tool `Bash`: cat <run>/team/jig/briefs/finger-rotor-a/brief.json; echo ---; ls -la <run>/team/j
- tool `Bash`: cd <run>/team/jig/briefs/finger-rotor-a/run && <scratch>/tools/jig-serial check --help 2>&1 | head -4
- tool `Bash`: find <run> -maxdepth 4 -type d -name snapshot 2>/dev/null; find <run> -maxdepth 3 
- tool `Bash`: cd <run>/team/jig/briefs/finger-rotor-a && <scratch>/tools/jig-serial check brief.json --stage physic
- tool `Bash`: cd <run>/team/jig/briefs/finger-rotor-a/run && for f in R20 R21 R22; do echo "== $f"; cat checks/$f.json; echo; done; echo ---; cat stage-phy
- tool `Bash`: cd <run>/team/jig/briefs/finger-rotor-a && ls -la; ls run/reports; test -e run/reports/physics.md && echo EXISTS || echo absent
- tool `Bash`: cat <run>/team/jig/briefs/finger-rotor-a/brief.md
- tool `Write`: <run>/team/jig/briefs/finger-rotor-a/run/reports/physics.md
- tool `SubagentHandback`: 
