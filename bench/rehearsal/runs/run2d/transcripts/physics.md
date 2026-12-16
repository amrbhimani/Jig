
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
- tool `Bash`: cat "<repo>/plugin/skills/jig-stage-physics/SKILL.md"; echo ---; ls -la <scratch>/tools/
- tool `Bash`: cat <scratch>/tools/jig-serial; echo ---; cd <run>/team/jig/briefs/finger-rotor-a/run && ls checks r
- tool `Bash`: J=<scratch>/tools/jig-serial; $J --help 2>&1 | head -60; echo ---; $J check --help 2>&1 | head -40; echo ---; $J measure --help 2>&1 | head -40
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a; $J check "$B/brief.json" --par
- tool `Bash`: J=<scratch>/tools/jig-serial; P=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; cat 
- tool `Bash`: J=<scratch>/tools/jig-serial; P=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; for 
- tool `Bash`: J=<scratch>/tools/jig-serial; P=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; $J m
- tool `Bash`: J=<scratch>/tools/jig-serial; P=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; $J m
- tool `Bash`: J=<scratch>/tools/jig-serial; $J physics run --help 2>&1 | head -30
- tool `Bash`: J=<scratch>/tools/jig-serial; $J physics run hex_bore_printed --json '{"across_flats_mm":8,"engagement_mm":22,"torque_Nm":0.15,"allowable_MPa":0.92,"safety_fact
- tool `Bash`: ls -la <run>/team/jig/briefs/finger-rotor-a/; ls <run>/team/jig/briefs/finger-ro
- tool `Bash`: cat <run>/team/jig/briefs/finger-rotor-a/brief.md
- tool `Write`: <run>/team/jig/briefs/finger-rotor-a/run/reports/physics.md
- tool `SubagentHandback`: 
