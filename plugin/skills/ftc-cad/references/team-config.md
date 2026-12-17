# Team settings: `jig-team.json`

Everything that differs between teams lives in one file, so the skill and its helpers carry no team's
folder names, robot files or printer. The helpers refuse to write anything until this file exists.

## Where it lives

`jig-team.json` sits at the root of the folder the team runs Claude Code from (their robot or
notebook repository, or any folder they keep for CAD). Look for it there first, then in parent
folders. One file per team; commit it to the team's repository so every member's session uses the
same values. It holds no secrets.

Relative paths inside it (`export_folder`, `lessons_log`, `robot_notes`) are relative to the folder
the file is in.

## First run: writing the file

If no `jig-team.json` is found, stop before any Fusion work and set it up with the user. Ask these
in one message, with the defaults shown, and say why each one matters:

1. **Team** number and name (used only in labels and reports).
2. **Fusion project** that holds the robot CAD (the project name exactly as Fusion shows it).
3. **Work folder**: the one folder in that project where Claude may create and change files, for
   example `assemblies/Jig`. Everything else in the project is read-only to the skill. It must not
   be inside the team's own robot folders. If it doesn't exist yet, Claude creates it only after the
   user says yes.
4. **Robot files**: the team's full-robot assembly or assemblies (competition robot and any
   work-in-progress one), as paths inside the project. Claude never edits these, and checks their
   latest version before each job so it doesn't design against an old robot.
5. **Robot copy**: the copy of the robot inside the work folder that Claude measures and builds
   against. If there isn't one, ask the user to make it in Fusion (copy the robot file in the Data
   Panel and paste it into the work folder): it is a new file in the team's project, so it is their
   call, and they can check it opened correctly. Note that a copy still links the
   team's sub-assemblies, so editing a linked component in it still edits the team's file.
6. **Never edit**: any other folders or files that must never be written (sub-assembly folders,
   other subteams' work). The robot files from item 4 are added automatically.
7. **Printer**: model, bed size in mm (x, y, z, from the maker's spec sheet), nozzle, slicer, and
   whether the slicer is installed on this computer.
8. **Materials** the team prints with, and the default.
9. **Export folder** on this computer for 3MF/STL files (default `prints` next to the config).
10. **Fit results**: if the team has printed a fit coupon, the sizes that fit. Otherwise leave
    `fits_mm` empty and offer the fit coupon from **ftc-print** (`scripts/fit_coupon.py`).
11. **Print settings** the team normally uses (infill %, wall count, layer height): the physics
    stage rates printed parts with them.
12. **Snapshot and brief folders** on this computer (defaults `robots/<robot>/snapshot` and
    `jig/briefs`). If the team's repository is public, the snapshot folder must be git-ignored:
    it holds their robot.
13. **Agents**: the default model tiers (builder `sonnet` at medium effort, fit checker `sonnet`,
    physics checker `haiku`, reviewer `fable`) and the token budget per run (default 400,000
    tokens for all agents of one build). Change them only if the user asks; say what it costs.

Then write the file from the template (`references/jig-team.example.json`), show it to the user,
and create an empty lessons log if there isn't one. Confirm the Fusion paths exist with a read-only
script (`fcad.robot_versions()`) once the Fusion MCP is connected; a typo in a path makes
`guard_write` refuse every write, which is safe but confusing.

## Fields

| Key | Meaning | Used by |
|---|---|---|
| `jig_team_version` | Format version, `2` (2 added `jig`, `print_settings`, `materials.engine_names`, `agents`; a version 1 file still works, with the defaults) | |
| `team` | Team number and name | reports |
| `fusion.project` | Fusion project name | all folder lookups, `guard_write` |
| `fusion.work_folder` | Folder path in the project where writing is allowed | `guard_write`, `work_folder()` |
| `fusion.work_subfolders` | Subfolders the generators may save into (created when missing). Default `parts`, `reference`, `tests` | `work_folder(sub)` |
| `fusion.robot_copy` | Path of the robot copy, file name last | `expect_doc(robot_copy=True)`, `robot_versions()` |
| `fusion.robot_originals` | Paths of the team's full-robot files. Never edited | `robot_versions()`, `guard_write` |
| `fusion.never_edit` | More folder or file paths that are never written | `guard_write` |
| `printer.name` | Printer model | reports |
| `printer.bed_mm` | Build volume `[x, y, z]` in mm. Use the maker's figure, not a remembered one | `bed_fit()` |
| `printer.nozzle_mm` | Nozzle size | wall thickness rules (ftc-print) |
| `printer.slicer` | Slicer used. Its time estimate beats the helpers' guess | reports |
| `printer.print_rates_mm3_s` | Optional overrides of the rough print rates, e.g. `{"PETG": 12, "TPU": 3}` | `volume()` |
| `materials.default` | Default material | `volume()`, plans |
| `materials.available` | What the team can print with now | plans |
| `fits_mm` | The team's fit-coupon results in mm. Number keys are read; text keys such as `source` are notes | `fit()`, generators |
| `export_folder` | Local folder for exports | `export_3mf()` |
| `lessons_log` | The team's mistake log, read before every job | process |
| `robot_notes` | Team documents about the robot (a cheap starting point, never proof) | process |
| `jig.snapshot` | Folder of the robot snapshot the engine reads (git-ignored if public) | planner, audit, fit stage |
| `jig.robot_document` | Which Fusion document the snapshot was imported from (path in the project) | import, planner |
| `jig.briefs_dir` | Folder for brief folders (`<job>/brief.json`, `parts/`, `run/`) | planner, pipeline |
| `jig.floor_mm`, `jig.preferred_mm` | Clearance floor and preferred clearance for moving parts (3 and 5 by default) | audit, briefs |
| `print_settings` | `infill_percent`, `wall_count`, `layer_height_mm`: copied into each brief's `team.print_settings` | physics stage |
| `materials.engine_names` | Team material name to the engine's material name (`bambu_petg_basic`); see `jig physics describe printed_allowable` | briefs, physics |
| `agents.<role>.model`, `.effort` | Model per role: `builder`, `fit_checker`, `physics_checker`, `reviewer` (`opus`, `sonnet`, `haiku`, `fable`, or a full model id) | pipeline |
| `agents.token_budget_per_run` | Tokens all agents of one build may use before the pipeline stops and reports | pipeline |

Paths in `fusion.*` are folder names joined with `/`, starting below the project root, with no
project name: `assemblies/Jig`, not `RobotCAD/assemblies/Jig`. Names are matched exactly, case
included.

### `fits_mm` keys the helpers read

| Key | Feature | Starting value if unset |
|---|---|---|
| `m3_clear` | M3 clearance hole | 3.4 |
| `m4_clear` | M4 clearance hole | 4.5 |
| `rex8_hex_drive_af` | Hex bore, drive fit on an 8 mm REX shaft, across flats | 7.2 |
| `rex8_round_free` | Round bore, free spin on an 8 mm shaft | 8.3 |
| `groove_extra_r` | Extra radius on a printed groove for a printed tooth | 0.2 |

Each value is the **modelled** size that gave the wanted fit, except `groove_extra_r`, which is an
allowance added to the nominal groove radius. **ftc-print** defines more keys (REV hex, bearing seats,
heat-set insert holes, D-shaft, sideways holes) and `fits_mm.by_material` for non-default materials;
see its SKILL.md. `fcad.fit(key, default, material)` reads all of them.

Starting values are design values from FTC practice, not tested on the team's printer. When a
helper falls back to one it prints "starting value, not yet tested", and the report should say so.
More keys can be added freely; read them in scripts with `fcad.fit('key', default)`.

## How the helpers read it

Every Fusion script loads it right after loading `fcad`:

```python
import sys, importlib
sys.path.insert(0, '<absolute path to ftc-cad/scripts>')
import fcad; importlib.reload(fcad)
fcad.use_team('<absolute path to jig-team.json>')
```

Fusion runs scripts in its own process with its own working folder, so both paths must be absolute.
`importlib.reload` clears the loaded settings, so `use_team` comes after it every time.

## Fit-test results and the brief

Every number in `fits_mm` that a brief uses becomes a `fit_test` source in that brief, with the key
and value (for example `fits_mm.rex8_hex_drive_af = 7.2`). A value the helpers fell back to
(starting value, not tested) is a `derived` source marked untested, and the report says so.

## The lessons log

`lessons_log` (default `jig-lessons.md`) is the team's own record of CAD mistakes: what happened,
why, and the rule that stops it. Read it before every job; add to it the same day a new mistake is
found. Start it with a one-line header and nothing else; it fills up with real entries. Generic
lessons that would help every team belong in this skill instead (open an issue on the Jig
repository).
