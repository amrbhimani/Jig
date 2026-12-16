
**user (prompt):**

You are the subagent jig:reviewer. Your definition (system prompt) is <repo>/plugin/agents/reviewer.md: read it first, then every skill it lists under `skills:` (<repo>/plugin/skills/<skill>/SKILL.md; read a skill's references/ files only when a trigger needs them). Tools you may use are the ones its `tools:` line lists. The MCP tool `<tool>` is the CLI command `<scratch>/tools/jig-serial <tool with _ as a space>` with the same arguments: use Bash only for those commands. Your task from the planner follows.

Review the finger rotor A run. The pipeline sent it to you.
- Brief: <run>/team/jig/briefs/finger-rotor-a/brief.json (and brief.md beside it)
- Run folder: <run>/team/jig/briefs/finger-rotor-a/run
- Snapshot: <run>/team/robots/test-robot/snapshot
- Triggering checks: R22 (physics checker: FAIL, built bore engagement 22 mm against the brief's 72 mm), R20 and R21 (engine: borderline).
Write run/reports/review.md and return the same report.


**user (prompt):**

<system-reminder>
Other agents active in this session, addressable via SendMessage({to: name, message}): main, planner-run1, planner-run2, run1-builder-1, run1-fit, run1-physics.
</system-reminder>


**user (prompt):**

<system-reminder>
Your final report is delivered through SubagentHandback: when your work is complete, call SubagentHandback({message: <your full report>}). The call ends your run, so make it your last step. Only a SubagentHandback call reaches your caller as your result; plain text you write at the end is not delivered. Do not also send the report with SendMessage: your caller would get it twice.
</system-reminder>

- tool `Read`: <repo>/plugin/agents/reviewer.md
- tool `Read`: <repo>/plugin/skills/jig-stage-review/SKILL.md
- tool `Read`: <repo>/plugin/skills/ftc-print/SKILL.md
- tool `Read`: <repo>/plugin/skills/ftc-mechanisms/SKILL.md
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/brief.json
- tool `Glob`: **/*
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/summary.json
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/checks
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/pictures
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/checks/R22.json
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/checks/R20.json
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/checks/R21.json
- tool `Bash`: <scratch>/tools/jig-serial physics describe --help 2>&1 | head -40; <scratch>/tools/jig-serial measure --help 2>&1 | hea
- tool `Bash`: J=<scratch>/tools/jig-serial; R=<run>/team/jig/briefs/finger-rotor-a/run; for f in parts/finger-roto
- tool `Bash`: find <run>/team/jig/briefs/finger-rotor-a -maxdepth 4 | sed 's|.*/finger-rotor-a/||' | head -150
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/reports/physics.md
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/pictures/in-place.png
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/run/pictures/parts/finger-rotor-a_drawing.png
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a/run/built/finger-rotor-a.brep; 
- tool `Read`: <run>/team/jig/briefs/finger-rotor-a/brief.md
- tool `Bash`: J=<scratch>/tools/jig-serial; B=<run>/team/jig/briefs/finger-rotor-a/run/built/finger-rotor-a.brep; 
- tool `Bash`: J=<scratch>/tools/jig-serial; for L in 22 31 72; do $J physics run hex_bore_printed --json "{\"across_flats_mm\":8,\"engagement_mm\":$L,\"torque_Nm\":0.15,\"all
- tool `Write`: <run>/team/jig/briefs/finger-rotor-a/run/reports/review.md
- tool `SubagentHandback`: 
