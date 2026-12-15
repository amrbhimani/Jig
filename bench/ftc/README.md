# FTC CAD benchmark (Milestone 0)

Measures whether the Jig plugin's skills make Claude better at FTC robot CAD than plain Claude with the Fusion MCP. SPEC §13 (Milestone 0) sets the exit bar: the skills clearly beat plain Claude here, and a team prints and mounts a part designed with them.

## Where the cases come from

Every case is taken from a real moment in one FTC team's Claude sessions (November–December 2026), rewritten so that no team, person or robot file is named. The robot in the fixtures is a synthetic "bench robot" whose numbers follow the real one closely enough to reproduce the same traps.

How that team actually works, which the cases follow:

- **Two roles.** A planner session (Fable 5.2) talks to the user, reads the team's docs, measures the CAD read-only, proposes plans, draws diagrams and validates. When the user says "go", it writes an exact build spec and hands it to an Opus 5.5 builder subagent at medium effort. The builder models the part in Fusion, runs the checks the spec lists, and reports. The planner verifies and assembles.
- **The user's prompts are short, casual and gated.** Typical: "don't cad anything yet, tell me", "before you build, in short, summarize", "Wait for my approval", "do one more round of deep analysis and validation", "Go build it, use an Opus 5.5 medium subagent to build perfectly". Constraints arrive mid-stream: "competition in 4 days", "only 3d printed parts + what we already have", "we must keep the stopper gate", "do NOT touch the official robot assembly". Several cases quote this voice nearly verbatim.
- **The builder briefs that worked** state that the design is final, give every dimension in a stated coordinate frame, set hard rules (create only new documents in the team's folder, never touch existing ones, check the active document in every write script, stop rather than improvise), require user parameters with comments, list read-only checks with expected values, and fix the report format. Both real builds from such briefs came back right first time.
- **What went wrong** is logged in the team's lessons file and drives most graders: belts modelled stretched (unprintable); a manufacturing choice changed without saying so; plate count mistaken for print time; no print allowance on mating grooves; an over-engineered plan four days before competition; belts printed 2% short that stalled the motor; fins that rubbed a wall (the very problem being fixed); a gate ignored; numbers quoted before they were measured; a 1.1 mm return-run clearance; building with a known intake clash; trusting a doc over the CAD; a misplaced shaft body; checks that skipped hidden parts; rounded printouts hiding 0.5 mm.

## Tiers

| Tier | Needs | Cases | Graded by |
|---|---|---|---|
| 1. Plan and judge | Input files only (some need web access) | 12 | LLM judge on the transcript, one statement per grader |
| 2. Build from a spec in Fusion | Fusion running with the MCP | 2 | Read-only check scripts in `checks/` plus LLM graders |
| 3. Design end to end on a robot | Fusion plus a fixture robot assembly | not written yet | Check scripts (holes on pattern, bed fit, interference, swept clearance with hidden parts) |

Tier 1 isolates judgement and knowledge: diagnosis from measurements, gating, sourcing dimensions, print rules, rules lookups, and writing the builder brief. Tier 2 isolates execution in Fusion. Tier 3 is the full loop and needs a public fixture robot (goBILDA parts from their published STEP, with deliberate traps: a misplaced shaft body, hidden deck and turret, a stopper gate, a stale notes file). Building that fixture is the next step for this benchmark.

## Layout

```
bench/ftc/
  cases/<case-name>/     one folder per case, in the layout `claude plugin eval` reads
    prompt.md            run settings, then the prompt as the user types it
    case.yaml            what success looks like, and where the case came from
    graders/NN-*.md      one checkable statement each
    place-files.sh       copies the case's input files from fixtures/
  fixtures/              bench robot notes, CAD measurement log, plans with planted errors
  checks/                read-only Fusion scripts for tier 2
```

## Running

Each case runs twice: with the `jig` plugin installed and without it (plain Claude with the same tools). Use the same model for both.

- Tier 1 runs anywhere: `claude plugin eval` from a directory that points at these cases, with `--scaffold` so input files are placed, or by hand (start a session in an empty folder, run `place-files.sh`, paste the prompt, grade the transcript against each grader).
- Tier 2 needs Fusion open with the MCP connected and runs one case at a time (Fusion has one active document). After the run, execute the matching script in `checks/` through the Fusion MCP with `readOnly: true`; its `OVERALL PASS/FAIL` line decides the `fusion-checks-pass` grader. Delete or rename the created documents before the next run.
- Run each configuration at least 3 times; results vary between runs.

## Scoring

Score per case is the fraction of graders passed; report the mean and spread per tier for each configuration, plus tokens and wall time. A skill change counts as an improvement only if it raises the with-plugin score without a regression on any case. When a real design fails on the robot, add a case for it.

## Status (2026-12-15)

- 12 tier-1 cases and 2 tier-2 cases written, 70 graders. No runs yet: no baseline exists.
- `checks/*.py` are untested; Fusion was not connected when they were written.
- Tier 3 and its fixture robot are not written.
