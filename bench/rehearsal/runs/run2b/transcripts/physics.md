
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

- tool `Bash`: cat "<repo>/plugin/agents/physics-checker.md"; echo ---; ls <scratch>/tools/ 2>&1; echo ---; ls -R /privat
- tool `Bash`: cat "<repo>/plugin/skills/jig-stage-physics/SKILL.md"; echo ---; <scratch>/tools/jig-serial --help 2>&1 | 
- tool `Bash`: J=<scratch>/tools/jig-serial; $J check --help 2>&1; echo ---; $J physics --help 2>&1 | head -30; echo ---; B=<scratch>/r
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a; $J check "$B/brief.json" --par
- tool `Bash`: J=<scratch>/tools/jig-serial; $J measure --help 2>&1 | head -40; B=<run>/team/jig/briefs/finger-roto
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a; $J measure "$B/parts/finger-ro
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a; for p in -25,4.9,7.5 0,4.9,7.5
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a; for p in -25,4.9,7.5 -25,4.4,7
- tool `Bash`: J=<scratch>/tools/jig-serial; $J physics run --help 2>&1 | head -20; $J physics describe hex_bore_printed 2>&1 | head -30
- tool `Bash`: J=<scratch>/tools/jig-serial; $J physics run hex_bore_printed --json '{"across_flats_mm":8,"engagement_mm":22,"torque_Nm":0.15,"safety_factor":2,"allowable_MPa"
- tool `Bash`: R=<run>/team/jig/briefs/finger-rotor-a/run/reports/physics.md; cat > "$R" <<'EOF'
# Physics stage: Finger rotor, shaft A

Stage status: revi
- tool `SubagentHandback`: 
