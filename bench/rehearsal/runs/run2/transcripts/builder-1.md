
**user (prompt):**

You are the subagent jig:builder. Your definition (system prompt) is <repo>/plugin/agents/builder.md: read it first, then every skill it lists under `skills:` (<repo>/plugin/skills/<skill>/SKILL.md). Tools you may use are the ones its `tools:` line lists. The MCP tool `<tool>` is the CLI command `<scratch>/tools/jig-serial <tool with _ as a space>` with the same arguments: use Bash only for those commands. Your agent file sets effort medium. Your task from the planner follows.
---
Brief: <run>/team/jig/briefs/finger-rotor-a/brief.json (frozen; read brief.md for the frame and intent)
Parts folder: <run>/team/jig/briefs/finger-rotor-a/parts     Run folder: <run>/team/jig/briefs/finger-rotor-a/run
Team config: <run>/team/jig-team.json
Loop: 1. Failure to fix: none


**user (prompt):**

<system-reminder>
Other agents active in this session, addressable via SendMessage({to: name, message}): main, planner-run1, planner-run2, run1-builder-1, run1-fit, run1-physics.
</system-reminder>


**user (prompt):**

<system-reminder>
Your final report is delivered through SubagentHandback: when your work is complete, call SubagentHandback({message: <your full report>}). The call ends your run, so make it your last step. Only a SubagentHandback call reaches your caller as your result; plain text you write at the end is not delivered. Do not also send the report with SendMessage: your caller would get it twice.
</system-reminder>

- tool `Bash`: cat "<repo>/plugin/agents/builder.md"
- tool `Bash`: P="<repo>/plugin/skills"; ls $P 2>/dev/null; ls "$P"; for s in jig-stage-build jig-part-format ftc-parts; do echo "=== $s"; ls "$P/$s" "$P/$s/refe
- tool `Bash`: B=<run>/team; ls -R $B/jig/briefs/finger-rotor-a | head -50; cat $B/jig/briefs/finger-rotor-a/brief.md; cat $B/jig/briefs/finger-rotor-a/brie
- tool `Bash`: T=<scratch>/tools/jig-serial; cat $T | head -40; $T build --help 2>&1 | head -30; $T measure --help 2>&1 | head -30; $T check --help 2>&1 | head -30; cat /priva
- tool `Write`: <run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml
- tool `Bash`: T=<scratch>/tools/jig-serial; F=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; $T bu

**assistant:**

Commas in flow-style comments split them; I'll use semicolons, and `--point=` for negative coordinates.

- tool `Bash`: F=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; sed -i '' -e 's/), brief params}/); brief params}/' -e 's/, brief params}/;
- tool `Bash`: T=<scratch>/tools/jig-serial; F=<run>/team/jig/briefs/finger-rotor-a/parts/finger-rotor-a.yaml; $T bu

**assistant:**

Measurements all meet the part-stage numbers. Running the counted check.

- tool `Bash`: T=<scratch>/tools/jig-serial; D=<run>/team/jig/briefs/finger-rotor-a; $T check $D/brief.json --parts 
- tool `Write`: <run>/team/jig/briefs/finger-rotor-a/run/reports/builder.md
- tool `SubagentHandback`: 
