---
name: ftc-cad
description: "The rules and process for FTC robot CAD with Jig: parts are planned in conversation, built and checked headlessly by the Jig engine from a frozen brief, and Autodesk Fusion is touched only to import the robot and to send finished parts back. Holds the hard-won rules (measure before stating, hidden parts count, check moving parts through their whole motion, never change an approved decision silently, a known clash is a blocker, keep it simple near a deadline, the team's files are sacred), the team settings file (jig-team.json), the Fusion helper library and Fusion API gotchas for the two Fusion steps, and the done checklist for a printed part. Use it before any robot CAD work for an FTC or robotics team: reading or measuring the robot, designing or changing a part, checking fit or clearance, preparing parts for printing, or any Fusion read or write, even if the user doesn't say 'skill', 'Fusion' or 'FTC'. Not for Onshape, OpenSCAD or CadQuery work."
---

# FTC CAD with Jig

Most CAD mistakes an agent makes on a robot come from habits, not missing knowledge: stating numbers before measuring them, changing an approved choice without saying so, checking a spinning part where it sits instead of over a full turn, and never checking that a part can actually print. Each rule below exists because one of those habits cost a real FTC team a print, a wrong part or a change to their competition CAD. Keep the reason in mind when a case doesn't quite fit the rule.

## Where the work happens

| Step | Done by | Tooling |
|---|---|---|
| Import the robot | planner, `/jig:import-robot` | Fusion MCP (read-only) → Jig snapshot |
| Audit, measure, plan, argue, brief | planner (`jig-planner`, `jig-audit`, `jig-brief`) | Jig engine on the snapshot |
| Build, check fit, style and physics, pictures | builder and checker agents (`jig-pipeline`) | Jig engine, no Fusion |
| Send parts back | planner, `/jig:send-to-fusion` | Jig Fusion script writer + Fusion MCP |

Parts are never modelled in Fusion by hand or by script during design: the engine builds them from part files, measures them exactly, sweeps every joint, and has no single active document, so checks run in parallel. Fusion has one active document and runs one script at a time, about 1 to 60 s per call.

Related skills: **ftc-parts** (bought-part dimensions with sources: never from memory), **ftc-print** (orientation, walls, fits, materials, inserts, TPU), **ftc-mechanisms** (patterns and checks for intakes, slides, arms, drivetrains, transfers), **ftc-rules** (size limits and legal parts, current season).

## Before anything: the team settings

Team values live in `jig-team.json` at the root of the folder Claude Code runs in (or a parent): Fusion project, work folder, robot documents and copy, never-edit list, printer and bed, materials, fit results, lessons log, snapshot and brief folders, model tiers and token budget. Found: read it, and read the lessons log it names, every time. Not found: stop and set it up with the user (`references/team-config.md`). Without a declared work folder there is no safe place to write.

## Fixed rules

- **The team's files are sacred.** Never edit, save or close the team's robot files, sub-assemblies, or anything under `never_edit`. Changing them changes the robot for everyone, and a Claude session has done exactly that to a team's sub-assembly. Jig reads them, and writes only new documents in the work folder and, on request, into the robot copy.
- **Never edit a linked component in place,** even inside the copy: a copied assembly still links the team's sub-assemblies, so editing a linked component edits the team's file.
- **Check which robot is current** before importing (the listing in `/jig:import-robot` step 2; `fcad.robot_versions()` gives the same for the files in `jig-team.json`). The newest save is not always the competition robot (a teammate may be saving future changes), and the copy can fall behind. Two candidates: ask.
- **Ask before any Fusion read or write** the user has not approved in this conversation. A user once had to interrupt because they were in the middle of editing. Never save a document without approval, and say when you save.
- **Never change an approved decision silently:** shape, orientation, material, plate layout, bore type, part count. A belt's print shape was once switched inside a list of "savings" without a flag, and the team lost a print.
- **Measure before you state a number.** In the snapshot, with the engine. In an options list mark every unmeasured number "estimate". Print anything a part mates with to 0.01 mm: whole millimetres hid a 0.52 mm difference once.
- **Documents are a starting point, the CAD is the evidence.** A team write-up gave a channel as 146 mm wide; the CAD showed 96 mm. The audit reports a note that contradicts the CAD as an unknown: ask which is real.
- **Hidden parts are still on the robot.** Robot copies often hide the deck, plates, turret or intake in their saved view. The engine includes hidden parts by default; never exclude them to make a check pass.
- **Locate shafts from bores, not shaft bodies:** a shaft body once sat 12 mm from its own bearings (the audit's modelling check reports shafts off their bores).
- **Static is not spinning.** A wheel 7.9 mm from a plate where it sits came within 3.7 mm over a full turn. Every moving part is checked through its whole motion (the brief's `clearance` with `motions`; the audit sweeps every joint through its limits, a turning joint without limits only as far as it turns freely, a slide without limits not at all), both runs of every belt, at least 3 mm (5 mm preferred).
- **A known clash is a blocker.** Fix it, or get an explicit "build anyway" with the open clash named in your question. A plain "yes, build" is not that.
- **Keep it simple, and match the deadline.** The fewest new parts that solve the stated problem; complex versions only as options. Ask about the deadline and stock first. Under a week to an event: only 3D printing with what the team owns. A first plan once listed CNC plates to buy for a team four days out.
- **Flexible parts are modelled in their free state** (belts as round rings, printed short by a calculated amount), never stretched into their installed shape: a belt modelled stretched could not be printed, and one printed 2% short stalled the motor. Check the tension against the motor (`physics_run belt_pretension_vs_motor`).
- **Every fit carries its allowance from the start**: the team's `fits_mm` coupon results, or **ftc-print**'s starting values marked untested. Mating grooves printed with no allowance are in a real team's lessons log.

## The process

The `jig-planner` skill is the process: understand, measure, plan, validate, gate on "go", brief, build and check, present, edits, lessons. Fusion appears only in the two steps below.

## Fusion steps (import, send back)

Read `references/fusion-api-gotchas.md` before writing or running any Fusion script. The hooks in this plugin refuse a script that does not assert the active document, a write that saves without the work-folder guard or names a protected path, a second script while one runs, Fusion calls from subagents, and hub file deletes, moves and renames; every write asks the user.

- **Import** (`/jig:import-robot`): read-only scripts, one at a time, each starting with `fcad.expect_doc(...)` or the engine's own guard. The engine's import script refuses any document but the one named.
- **Send back** (`/jig:send-to-fusion`): the engine's `fusion_script` writes one self-contained script per part: it asserts the hub, project and active document, creates a NEW document, builds a real timeline with user parameters, saves only into an allowed folder, and prints a self-check that `fusion_compare` reads.

### The Fusion helper library

`scripts/fcad.py` in this skill's folder, for the Fusion steps and for read-only checks in Fusion. Fusion runs scripts in its own process, so load helpers and team settings from absolute paths:

```python
import sys, importlib
sys.path.insert(0, '/abs/path/to/ftc-cad/scripts')
import fcad; importlib.reload(fcad)
fcad.use_team('/abs/path/to/jig-team.json')

def run(_context: str):
    fcad.expect_doc(robot_copy=True)
    print(fcad.doc_info())
```

Reload, then `use_team` (the reload clears the settings). Helpers take and print mm (Fusion works in cm). Set `readOnly: true` on every script that only reads. No try/except around helper calls: the error text is the diagnosis.

| Function | Use it for |
|---|---|
| `use_team(path)` | Load `jig-team.json`; required before folder, guard and export helpers |
| `expect_doc(name=None, robot_copy=False)` | First line of every script: raises unless the active document is the one you mean. Fusion's active document can switch on its own, and a check in the wrong file reports 0 bodies, which reads like a pass |
| `guard_write(new_doc=False)` | First line of every write script: raises unless the active document is in the work folder and not under `never_edit` or a robot original |
| `robot_versions()` | Latest version and save date of the robot originals and the copy, without opening them |
| `doc_info()` | Active document, folder, inside the work folder or not, saved state, unhealthy timeline features |
| `work_folder(sub=None, create=False)` | The work folder or an allowed subfolder |
| `find_file(path)`, `params()`, `fit_view()` | A file by path without opening it; user parameters; zoom to fit before a screenshot |
| `gap`, `nearest`, `spin_clearance`, `belt_clearance`, `interference`, `bed_fit`, `volume`, `export_3mf` | Measuring and exporting inside Fusion, when the user asks for a check on their own Fusion design rather than a Jig part. The engine does these on Jig parts; tested on a real robot to within 0.1 mm of hand measurement |

The Fusion generators `ring_belt.py` and `timing_pulley.py` (TPU ring belt, HTD pulley) predate the engine. Use them only when the user asks to build in Fusion directly; Jig parts are written in the part format and sent back with `fusion_script`.

**Screenshots:** the connector's read tool, `queryType: "screenshot"`. New documents are Y-up, so `top` looks at a flat part edge-on; use `front`. For a fitted view run `fcad.fit_view()` first and take the screenshot with `direction: "current"`.

## Done checklist for a printed part

Each item is a requirement in the brief, checked by a stage; a missing one is a hole in the contract.

1. Fits the team printer's bed in print orientation (`bed_fit`, part stage), measured over fins and flanges.
2. No clash with anything near it, hidden parts included, with each mechanism it meets at both ends of its travel (`clearance`, `keep_out`, fit stage).
3. Every moving tip at least 3 mm from structure through its whole motion, return runs included (`clearance` with `motions`, fit stage).
4. Mating features carry their fit allowance (`holes`, `interface` with diameters from `fits_mm` or **ftc-print**, bought-part sizes from **ftc-parts**).
5. Flexible parts in their free shape, with a calculated tension and a test the team can run (`load_calc` `belt_pretension_vs_motor`).
6. Bed face down, no supports (or listed), load along the layers (`print_orientation`, physics stage rates across the layers).
7. Parameters drive the geometry the team will change (`parameter_drives`).
8. Pictures looked at: parts alone, in place, close-up (stage 4).
9. Exported as 3MF (`export --to 3mf`; several parts on one bed: `plate`), volume and print time reported (say if the time is a rough guess).
10. Changes since the approved plan listed for the user.
11. If the part changes the robot's size, reach, actuators or bought mechanisms: **ftc-rules** check (`references/rules-check.md`) and the audit's rules check.

## When the engine or Fusion is not available

- Engine tools missing: say so and how to start it (`jig-planner` `references/engine.md`). Plan from the user's description, **ftc-parts** and team notes, with every number marked "estimate"; do not report anything as checked.
- Fusion MCP not connected: everything except import and send-back still works on the last snapshot; say which snapshot and how old it is.
