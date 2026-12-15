---
name: ftc-cad
description: "How to do FTC robot CAD in Autodesk Fusion through the Fusion MCP without the usual mistakes: a gated process (understand, measure, plan, wait for go, validate, build, check, export, report), fixed safety rules that keep Claude out of the team's own robot files, tested helper scripts for exact clearances of spinning parts and finned belts, interference, bed fit, volume and 3MF export, parametric generators for printed TPU ring belts and HTD pulleys, Fusion API gotchas, and a done checklist. Use it before ANY Fusion work for an FTC or robotics team: reading or measuring the robot CAD, designing, modelling or changing a part or mechanism, checking whether something fits, clears or clashes, preparing or exporting parts for 3D printing, or answering whether a design will fit or print, even if the user doesn't say 'skill', 'Fusion' or 'FTC'. Not for Onshape, OpenSCAD or CadQuery work."
---

# FTC CAD in Fusion

Most CAD mistakes an agent makes on a robot come from habits, not missing knowledge: stating numbers before measuring them, changing an approved choice without saying so, checking a spinning part where it sits instead of over a full turn, and never checking that a part can actually print. Each rule below exists because one of those habits cost a real FTC team a print, a wrong part or a change to their competition CAD. Follow the steps in order, and keep the reason in mind when a case doesn't quite fit the rule.

Related skills in this plugin, use them where they apply:

- **ftc-parts**: dimensions of goBILDA, REV and standard hardware, each with its source. Take every bought-part dimension from there, never from memory.
- **ftc-print**: print rules: orientation for strength, walls, tolerances, materials, fit coupons, heat-set inserts.
- **ftc-mechanisms**: patterns and checks for intakes, slides, arms, wrists and drivetrains.
- **ftc-rules**: robot size limits and legal parts from the current season's game manual.

## Before anything: the team settings

Team-specific values (the Fusion project, the one folder Claude may write in, the robot files it must never touch, the printer and bed, materials, fit results, export folder) live in `jig-team.json` at the root of the folder Claude Code runs in. Look for it there, then in parent folders.

- **Found:** read it, and read the team's lessons log it names (`lessons_log`).
- **Not found:** this is a first run. Stop and set it up with the user before any Fusion work, following `references/team-config.md` (what to ask, why each value matters, the template). The helpers refuse to write anything without it, because without a declared work folder there is no safe place to build.

## Read first

1. The team's lessons log (`lessons_log` in `jig-team.json`), every time. It holds this team's past mistakes and their rules.
2. `references/fusion-api-gotchas.md` before writing any Fusion script.
3. **ftc-print** before designing or exporting any printed part, and `references/printed-belts.md` before any printed belt or pulley.
4. Files in `robot_notes`, if any. They are a cheap starting point, not proof: measure in CAD any number a design depends on. A team write-up once gave a channel as 146 mm wide; the CAD showed 96 mm.

## Fixed rules

- **Write only inside the team's work folder.** Never build in or edit the team's robot files, sub-assemblies, or anything under `never_edit`. Those are the team's real CAD; changing them changes the robot for everyone, and a Claude session has done exactly that to a team's sub-assembly. Work in the robot copy and the work folder's subfolders. `fcad.guard_write()` enforces this; it is the first line of every write script.
- **Never edit a linked component in place,** even inside the copy. A copied assembly still links the team's sub-assemblies, so editing a linked component edits the team's file. Hiding or removing an occurrence in the copy is fine.
- **Check which robot is current first.** Run `fcad.robot_versions()`. The newest save is not always the competition robot (a teammate may be saving future changes), and the copy can fall behind. If an original is newer than the copy, or there are two candidates, ask which one to design against.
- **Ask before any Fusion read or write** unless the user already approved that work in this conversation. A user once had to interrupt because they were in the middle of editing. Never save a document unless the user approved the build, and say when you save.
- **Never change an approved decision silently.** That covers shape, orientation, material, plate layout, bore type and part count. If a better idea comes up, stop and ask. A belt's print shape was once switched inside a list of "savings" without a flag, and the team lost a print.
- **Measure before you state a number.** Don't quote a clearance, length or count until it is measured in CAD. In an options list, mark every unmeasured number "estimate". Print anything a part mates with to 0.01 mm: whole millimetres hid a 0.52 mm difference once.
- **A known clash is a blocker.** Fix it, or get an explicit "build anyway". A plain "yes, build" is not that: name the open clash in the question before building, not in the report afterwards.
- **One active document.** Fusion has one active document shared by every caller, and a switch mid-build sends geometry into the wrong file. Run Fusion work one script at a time, never from parallel agents, and ask the user not to click around in Fusion during a build.
- **Keep it simple, and match the deadline.** Propose the fewest new parts that solve the stated problem; offer complex versions only as options. Ask about the deadline and stock first. With under a week to a competition, design only for 3D printing with what the team owns and normal robotics-room parts. A first plan once listed CNC plates to buy for a team four days out.

## The process (stop at each gate)

1. **Understand.** What problem, which mechanism, what deadline, what stock and printer. List every existing mechanism the new part meets: gates, sensors, the real pose of moving mechanisms, and what the code does. For each, say where the game piece starts and stops; a plan that relied on throwing pieces through a gate never said that pieces wait at rest there. Ask about code behaviour, poses and stock rather than assuming them.
2. **Measure.** Read the CAD with read-only scripts (`readOnly: true`), starting with `fcad.expect_doc(robot_copy=True)`. Locate shafts from bearing bores, not shaft bodies (a shaft body can sit 12 mm from its bearings). Use faces, exact distances and ray casts, never loose bounding boxes. Take bought-part sizes from **ftc-parts**. Write down each number you will design around.
3. **Plan.** The fewest new parts, with measured numbers, material, print orientation and how each part mounts. Show a drawing if asked. **Gate: wait for the user's "go".**
4. **Validate the plan before calling it final.** Every moving tip gets `spin_clearance` (single shaft) or `belt_clearance` (belt fins, both runs) against nearby structure, hidden parts included, with at least 3 mm clearance (5 mm preferred). Check every mechanism the part meets at both ends of its travel. Measure every length and count; on one design, five errors (a 0.7 mm clearance quoted as 2 mm, fins too short, guessed tooth counts, a belt too wide, two driven shafts on one toothed belt) were caught only in a late validation pass. Check the robot still meets the size limits (**ftc-rules**) if the part changes its outline. Any clash found here goes back to the user before building.
5. **Build.** Every write script starts with `fcad.guard_write()`; new documents go in a subfolder from `work_folder(sub)`. Model printed parts in print orientation, bed face on Z = 0. Flexible parts are modelled in their relaxed free state (belts as round rings); the installed shape goes in a separate `... - as installed - reference only` file. Drive sketches from user parameters, so the parameters really control the part (script-computed sketch points don't follow parameters; sketch one feature with parameter dimensions and pattern it). Put each fit value in its own user parameter with its source in the comment.
6. **Check.** Run the done checklist below on every part.
7. **Export.** Each printed body as 3MF (`export_3mf`), with its volume and a print-time estimate.
8. **Report.** Material, quantity, plates, time (say if it is the helpers' rough guess rather than the slicer's), which fit values were coupon results and which were untested starting values, any open risks, and **everything that changed since the approved plan.** Add any new mistake to the team's lessons log the same day, with what happened, why, and the rule that stops it.

## The helper library

Helpers live in `scripts/fcad.py` in this skill's folder (the base directory shown when the skill loads; if it isn't shown, find it with `find ~/.claude -path '*ftc-cad/scripts/fcad.py'`). Fusion runs scripts in its own process, so load the helpers and the team settings from absolute paths at the top of every script:

```python
import sys, importlib
sys.path.insert(0, '/abs/path/to/ftc-cad/scripts')
import fcad; importlib.reload(fcad)
fcad.use_team('/abs/path/to/jig-team.json')

def run(_context: str):
    fcad.expect_doc(robot_copy=True)
    fcad.doc_info()
```

- **Reload, then `use_team`:** Fusion keeps modules loaded between runs, so always reload; the reload clears the settings, so `use_team` comes after it.
- **Units:** helpers take and print mm. Fusion works in cm internally.
- **Read-only:** set `readOnly: true` on every script that only measures. Exports, `fit_view` and temporary measuring bodies still work in read-only scripts.
- **No try/except** around helper calls: the error text is the diagnosis.

| Function | Use it for |
|---|---|
| `use_team(path)` | Load `jig-team.json`. Required before any folder, guard or export helper. |
| `expect_doc(name=None, robot_copy=False)` | First line of every script, read-only ones too: raises unless the active document is the one you mean. Fusion's active document can switch on its own, and a check in the wrong file reports 0 bodies, which reads like a pass. |
| `guard_write(new_doc=False)` | First line of every write script: raises unless the active document is inside the work folder and not under `never_edit` or a robot original. |
| `robot_versions()` | Latest version and save date of the robot originals and the copy, without opening them |
| `doc_info()` | Active document, its folder, whether it is inside the work folder, saved state, unhealthy timeline features |
| `work_folder(sub=None, create=False)` | The work folder or an allowed subfolder (subfolders created when missing; the work folder itself only with `create=True`, after the user agrees) |
| `find_file(path)` | A file in the team project by path, without opening it |
| `find_bodies(pattern, visible_only=True)` | Bodies whose occurrence path and name match a regex |
| `gap(a, b)` | Exact minimum distance between two bodies, in their current pose |
| `nearest(body, within_mm, exclude, visible_only)` | Closest other bodies to one body, in their current pose |
| `spin_clearance(axis_pt, axis_dir, radius, half_len, exclude, visible_only)` | **Exact** worst case for a spinning part (wheel, roller, fins round one shaft) over a full turn. Separates parts in its path from parts beside it. About 5-30 s. |
| `belt_clearance(p1, p2, axis_dir, tip_radius, half_width, exclude, visible_only)` | **Exact** worst case for fins or cleats on a belt between two equal pulleys: both straight runs and both wraps. About 6 s per belt. |
| `sweep(...)` | Ray-cast version of `spin_clearance`. It can miss thin edges between rays, so use it only as a second look. |
| `interference(patterns)` | Clashes between matching bodies, by name, volume and position |
| `bed_fit(bodies=None, bed_mm=None)` | Size against the team printer's bed (`printer.bed_mm`), bed face at Z = 0, height. Warns about hidden solid bodies. |
| `volume(bodies=None, material=None, copies=1)` | Volume and a rough print-time guess |
| `export_3mf(bodies=None, folder=None)` | One 3MF per body to `export_folder`, mesh refinement High |
| `fit(key, default, material=None)` | A fit value from `fits_mm` (the team's coupon results; `by_material` for a non-default material), else the starting value, printed either way |
| `params()` | User parameters with expressions |
| `fit_view()` | Zoom to fit before a `current` screenshot |

The measuring, printing and export helpers were tested on a real FTC robot; the clearance helpers matched clearances measured by hand to within 0.1 mm. The team-settings layer (`use_team`, `guard_write`, `expect_doc`, `work_folder`, `find_file`, `robot_versions`, `fit`) is newer; see "Status" at the end.

**Measuring tips:**
- **Hidden parts are still on the robot.** Robot copies often hide the deck, plates, turret or intake in their saved view. Pass `visible_only=False` to clearance checks and exclude the moving part itself, its shaft, bearings, spacers, pulleys and parts already removed, by regex, for example `r'my new part|bearing|shaft|spacer|pulley'`.
- **Static versus spinning:** `gap` and `nearest` measure parts where they sit now. For anything that rotates use `spin_clearance` or `belt_clearance`: one wheel read 7.9 mm static and 3.7 mm worst case.
- **Beside versus in the path:** the spin and belt helpers list "beside it" separately. For a roller that covers only part of a wall, clip the wall to the roller's span before trusting a small number.
- **Zero bodies is a failure.** `spin_clearance` and `belt_clearance` raise if they checked 0 bodies; `nearest` warns. Find out why before calling anything clear.
- **One heavy check per script:** the MCP call times out after about 60 s, and a timed-out call may still be running.

**Generators** make a new document each, parametric, in print orientation, saved into a work subfolder. Load the helpers as above, then run the generator from disk and override its `CFG`:

```python
import sys, importlib
sys.path.insert(0, '/abs/path/to/ftc-cad/scripts')
import fcad; importlib.reload(fcad)
fcad.use_team('/abs/path/to/jig-team.json')
path = '/abs/path/to/ftc-cad/scripts/ring_belt.py'
exec(compile(open(path).read(), path, 'exec'))
CFG.update({'name': 'Transfer belt - PRINT - 59 teeth', 'folder': 'parts', 'teeth': 59, 'fins': 8, 'fin_len_mm': 53})
```

- `ring_belt.py`: TPU timing belt as a round ring, printed 0.5% short by default (fin height is never shrunk), optional fin root fillets. Changing `Teeth`, `FinCount` or `FinLength` rebuilds it correctly. Read `references/printed-belts.md` first: tension, strip and deflection tests.
- `timing_pulley.py`: HTD pulley, hex or round bore for 8 mm REX, 45° flanges, axis vertical. Bore and groove sizes come from `fits_mm` when the team has coupon results. Changing `Teeth` or `FlangeDia` rebuilds it.
- **Fit coupon:** there is one, in **ftc-print** (`scripts/fit_coupon.py`, with goBILDA, REV, insert and horizontal-hole presets, and the procedure). Print it once per printer and material and record the results in `fits_mm`; `timing_pulley.py` and `fcad.fit` read them.

**Screenshots:** use the connector's read tool, not a script: `queryType: "screenshot"`. New documents are Y-up, so `top` looks at a flat part edge-on; use `front` for a part lying on XY. For a fitted view, run `fcad.fit_view()` and then take the screenshot with `direction: "current"`. Look from at least two views before calling a part done.

## Done checklist for a printed part

1. Fits the team printer's bed in print orientation, measured over fins and flanges (`bed_fit`). No stray hidden bodies in the PRINT file; if there are, the visible one must be the real print version (a file once held the wrong body visible and the right one hidden).
2. No interference with nearby bodies, with each mechanism it meets at both ends of its travel (`interference`).
3. Every moving tip has a measured clearance of 3 mm or more against structure, hidden parts included, return runs included (`spin_clearance`, `belt_clearance`).
4. Mating features carry their fit allowance from the start (bores, hex, grooves, slots, holes): the team's `fits_mm` or **ftc-print**, with bought-part sizes from **ftc-parts**.
5. Flexible part: the PRINT file is in its free shape; anything stretched on has a calculated tension and a test the team can run.
6. Bed face at Z = 0, no supports needed (or listed), load along the layers.
7. Timeline healthy, and user parameters drive the geometry (`doc_info`, `params`).
8. Screenshots from two views, actually looked at.
9. Exported as 3MF, volume and time reported.
10. Changes since the approved plan listed for the user.
11. Rules check: if the change affects robot size, reach, actuators or bought mechanisms, run **ftc-rules** (its `references/rules-check.md`) and include its table.

## When the Fusion MCP is not connected

Say so, and don't guess at what the CAD contains. You can still plan from the user's description, **ftc-parts** and the team's notes, with every number marked "estimate" until measured, and you can prepare scripts to run once Fusion is back. Do not report a design as checked.

## Status

The process, rules and measuring helpers come from a team's tested `fusion-cad` skill. The generic version changed the folder, guard and export code to read `jig-team.json`, added `expect_doc`, `robot_versions`, `find_file` and `fit`, and made the clearance helpers fail on a 0-body check. That new code has been run against a stub of the Fusion API, not yet inside Fusion; if a team-settings helper raises an API error, report it as a bug in this skill.

Not built yet: the six helpers **ftc-mechanisms** asks for (`motion_sweep`, `set_pose` / `restore_pose`, `extent` / `envelope`, `joints_report`, `gravity_torque`, `belt_clearance2`; specs in its `references/helpers-needed.md`). They wait until the Fusion MCP is connected and they can be tested on a real robot. Until then, do those checks by hand with the existing helpers (for example `spin_clearance` at several poses the user sets) and say in the report that they were sampled, not swept.
