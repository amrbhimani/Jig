# The Jig engine from the plugin

## What the user must have installed

- **uv** (https://docs.astral.sh/uv/) and **git** (uv downloads the engine from GitHub with it). uv fetches Python 3.12 and the engine (about 600 MB with the OpenCascade kernel, prebuilt wheels, no compiler).
- The engine itself, before Claude Code starts with the plugin: steps 1 and 2 of https://github.com/amrbhimani/Jig/blob/main/docs/guide/getting-started.md. Otherwise the plugin's first start installs it, and Claude Code stops waiting after 30 seconds.
- Autodesk Fusion with its MCP connector, only for importing the robot and sending parts back.

The plugin starts the engine as an MCP server named `jig` with:

```
uvx --python 3.12 --from "${JIG_ENGINE_SOURCE:-git+https://github.com/amrbhimani/Jig@d878e6aa9e734f32651392f3a71075ccc0a86b2f#subdirectory=engine}" jig mcp
```

The engine is pinned to a commit (see `.mcp.json` in the plugin folder), so after the first start it runs offline from uv's cache. If Jig's tools are missing, the first start probably ran out of time: check `uv --version` and `git --version`, warm the cache once in a terminal with the same command and `--version` in place of `mcp`, then reconnect with `/mcp`.

One engine call may take up to 3 hours (`timeout` in `.mcp.json`); past that Claude Code ends it and nothing comes back. Only a whole-robot audit comes near it, and it stops itself first (`deadline_s`, 55 minutes unless you change it).

**Install check.** Tools that start and list do not prove the engine works: the server lists every tool even when the geometry kernel cannot import. Before saying the engine is installed, call `doctor` (its `kernel` check builds a 10 mm cube) and `build` on `check-plate.yaml` in this folder (volume 5923.973 mm3). Both must answer `ok: true`. This does not test Fusion: the first read in `/jig:import-robot` does, so say it is not tested yet. If `build` fails with `No module named 'OCP'` or another import error, the engine's dependencies resolved to a kernel it cannot use: report it as an engine fault, with the `doctor` output.

`JIG_ENGINE_SOURCE` overrides where the engine comes from: a local checkout's `engine/` folder for development (set it in the environment Claude Code starts in).

## Tools (MCP name = `mcp__plugin_jig_jig__<tool>`; same arguments as the `jig` command)

Read a tool's schema before its first call: argument names differ between tools (the snapshot folder is `dir` for the `snapshot_*` tools, `target`, a list, for `audit`, and `snapshot` for `check`, `style` and `parts_check`). A wrong name is refused with `bad_arguments`.

| Tool | `jig` command | Use |
|---|---|---|
| `snapshot_info` | `jig snapshot info DIR` | robot name, document versions and save dates, counts, joints, unknowns, parts marked as different (`differs`) |
| `snapshot_pose` | `jig snapshot pose DIR --joint NAME=VALUE` | placements that change when joints move |
| `snapshot_verify`, `snapshot_prepare` | | check / prepare an imported snapshot |
| `snapshot_field` | `jig snapshot field DIR [--add NAME] [--remove NAME] [--propose]` | which occurrences are the field (tiles, field elements), left out of the robot's size, mass and rules; prepare proposes them, the user decides (`/jig:import-robot` step 4) |
| `snapshot_measure` | `jig snapshot measure DIR WHAT ...` | exact numbers between robot parts at any pose (below) |
| `snapshot_poses` | `jig snapshot poses DIR [list / set NAME J=V ... / remove NAME]` | the poses the team named (team.json); `set` and `remove` only when the user asks or confirms the pose |
| `snapshot_tree`, `snapshot_differs` | `jig snapshot tree DIR`, `jig snapshot differs DIR [OCC --reason ...]` | the joint tree; parts the team says differ from the real robot (setting one only on the user's words) |
| `parts_lookup` | `jig parts lookup PART_NUMBER` | a goBILDA or REV part's published dimensions, each with its source; `part_not_in_library` means unknown |
| `parts_check` | `jig parts check SNAPSHOT [--holes] [--all]` | every part-numbered component's modelled size against the library: `mismatch`, `unknown` (not a pass), `no_part_number` |
| `doctor` | `jig doctor [--skip-mcp]` | what is installed and what is missing, each with a `fix`: run it first when the tools fail to start |
| `audit` | `jig audit DIR [--checks a,b] [--focus OCC] [--floor-mm 3] [--pictures DIR] [--out FILE] [--deadline-s 3300] [--since OLD]` | findings (the `parts` check among them: bought parts drawn at another size or mass than published), unknowns, what was checked, `time_by_check`; stops at `--deadline-s` (55 minutes) with `cut_off` in the reply and what it did not measure as counted unknowns; findings measured on a mesh-only part are marked `approximate`; uses at most about 3.5 GB of memory; `--since` (the old snapshot folder or its report) reruns only what changed and marks the rest `carried_over` |
| `physics_list`, `physics_describe`, `physics_run` | `jig physics list / describe CALC / run CALC --json '{...}'` | closed-form calculations with stated assumptions |
| `brief_validate`, `brief_freeze`, `brief_diff` | `jig brief validate / freeze --by user / diff` | the contract |
| `brief_show` | `jig brief show BRIEF --part ID [--stage part/fit/physics/all]` | one part's view of the brief for one stage: its params, material, print orientation, that stage's requirements, printer and print settings, and a count of the other stages' requirements; the fit view adds the placement, `attach_to`, what the part replaces, its holes in the robot frame, the motions swept, removed occurrences, shared interfaces and accepted risks naming it. The builder and the physics checker read this instead of the whole brief |
| `build` | `jig build PART.yaml [--set n=v] [--brep OUT]` | build one part file |
| `measure` | `jig measure FILE [--holes] [--min-wall] [--point x,y,z] [--distance FILE] [--section z=5]` | exact numbers of one part |
| `check` | `jig check BRIEF --parts DIR --snapshot DIR --stage part/fit/physics/all [--part ID] [--run-dir] [--pictures] [--tokens-used N --token-budget N] [--full]` | the pipeline stages; `--tokens-used` is added to the run's counter, so pass only the tokens spent since the last call. The reply is short (status, stages, failures, `next_failure`, `back_to_planner`, `to_reviewer`, `accepted`, the tightest margin, unknown counts, reruns); with `--stage all`, a stage after a failed one is `not_run` with a `reason`; the whole summary is in `run/summary.json` (`--full` prints it). The CLI exits 1 when the status is not `pass`, with the JSON still printed; through MCP it is a normal result, so read `status`, not the exit code. `--part ID` (with `--stage part`): one part only, built from its file alone, results in `stage-part.<id>.json` and `summary.<id>.json`; the builders' check |
| `style` | `jig style SNAPSHOT [--part FILE --placement JSON --attach-to OCC]` | the robot's style profile, and how a part differs |
| `render` | `jig render FILE [--views iso front top right sheet drawing] [--out DIR]` | pictures of one part |
| `export` | `jig export FILE --to 3mf/stl/step/brep` | print and CAD files, re-imported and compared |
| `fusion_script`, `fusion_params`, `fusion_compare` | | send-to-Fusion only (`/jig:send-to-fusion`) |
| `testrobot_make`, `testrobot_faults`, `testrobot_roundtrip`, `testrobot_fusion_scripts`, `testrobot_fusion_motion_script` | | the synthetic test robot with planted faults (development only) |
| `snapshot_bench` | | timing of a snapshot load (development only) |

`snapshot_measure` replaces the plugin's own measuring script (the same seven measurements, which the rehearsal used as that script).

**What has run (test robot).**

- **Without Fusion (2026-12-17 and 2026-12-20):** `audit` (whole robot 77 s; `--since` 1.7 s with nothing changed, so no guide to a real change or a large robot), `brief_validate`, `check` for every stage and `--pictures`, `view` (also with `--report`), `plate`, `render --snapshot`, `parts_check`, `snapshot_poses` (set, list, remove), `snapshot_differs`, and the script writers.
- **In live Fusion, all in a sandbox (2026-12-17 and 2026-12-20):** the read-only import and a re-import with `--previous`, `snapshot_prepare` and `snapshot_verify` on the result, one part's export and `fusion_compare`, the robot copy (`fusion_copy_script`), placement in that copy with the brief's `replaces` (three occurrences deleted, the new part jointed to its shaft), `fusion_place_compare`, the re-import of the copy, `fusion_place_verify` and `fusion_import_changes`. All passed in the end; the first tries found engine faults, since fixed.
- **Not run with the plugin in Fusion:** anything in a team's own project; the listing of candidate robots (`fusion_candidates_script`); the exact hidden pass (`--hidden-pass`); `fusion_params`; placing more than one part. Tested offline only: placement's refusal of an unknown occurrence or one inside a linked component, and the brief's own `remove` list. Before the first Fusion write in a team's own project, tell the user these steps have only been run in a sandbox.

If a tool fails in a way its error's `fix` does not explain, say so to the user rather than working around it.

| Tool | `jig` command | Use |
|---|---|---|
| `render` with `--snapshot` | `jig render --snapshot DIR [--pose J=V ...] [--focus NAME ...] [--near X,Y,Z,R] [--show-hidden] [--color-by subsystem/material] [--strip JOINT --strip-values V ...]` | pictures of the robot itself: a finding in context, hidden parts shown, a joint's motion as a strip |
| `view` | `jig view SOURCE [-o viewer.html] [--pose J=V ...] [--report audit-report.json] [--include-reference]` | one self-contained, read-only HTML 3D viewer of a part, a snapshot, or audit findings as markers |
| `plate` | `jig plate PART.yaml ... --bed-mm X Y [Z] [-o plate.3mf] [--spacing-mm 5]` | lay parts out on the bed in their print orientation, as one 3MF |
| `fusion_candidates_script` | `jig fusion-candidates-script -o FILE [--out JSON]` | read-only Fusion script that lists the team project's documents (run again until complete) |
| `fusion_import_script` | `jig fusion-import-script -o FILE --doc-name NAME [--project P] [--folder F] [--out DIR] [--previous DIR] [--hidden-parts mesh/skip] [--hidden-pass]` | the import, read-only (hidden parts as meshes by default); `--hidden-pass` (exact hidden parts, not read-only, never saves) only in a sandbox or on the robot copy, never the team's own document |
| `fusion_import_changes` | `jig fusion-import-changes PREVIOUS CURRENT` | what changed between two imports of the same robot |
| `fusion_copy_script` | `jig fusion-copy-script -o FILE --copy-name NAME [--source NAME] [--action copy/open/close]` | copy the robot document into a named copy beside it, and open or close that copy; sandbox only (in a team's project the team makes the copy) |
| `fusion_place_script`, `fusion_place_compare`, `fusion_place_verify` | `jig fusion-place-script BRIEF --snapshot COPY_SNAPSHOT -o FILE`, `jig fusion-place-compare EXPECT OUTPUT`, `jig fusion-place-verify --snapshot DIR EXPECT` | place checked parts in the robot copy (each part's document from the export records `fusion_script` and `fusion_compare` leave in the folder of `-o`), deleting from the copy the occurrences the brief replaces or removes, then check the placement from Fusion's output and from a re-import of the copy |

Every script command refuses `-o` into a missing folder (`output_folder_missing`): make the folder first.

The engine's `check --pictures` draws the spec's picture set (`picture_set` in the engine).

Errors come back as `{"ok": false, "error": {"code", "message", ...}}` with the numbers needed to fix them, most with a `fix` field: follow it. Never retry an error unchanged.

## Measuring the robot: `snapshot_measure`

`jig snapshot measure <snapshot> <what> [args] [--joint NAME=VALUE ...] [--name POSE] [--normal x|y|z|any]`, read-only:

| what | prints |
|---|---|
| `find TEXT` | occurrence ids and names containing TEXT, and whether hidden |
| `joints` | each joint: type, axis, origin, value, limits, what it moves |
| `box OCC` | exact bounding box in the robot frame |
| `axes OCC` | round faces: diameter, axis direction, a point on the axis (shaft and bore positions) |
| `planes OCC [--normal z]` | flat faces: normal, position along it (e.g. a deck's underside z), area |
| `distance A B` | exact closest distance, the two points, overlap volume when they clash |
| `near OCC MM` | every part within MM with its exact distance |

OCC is an id or text that matches exactly one occurrence; anything else is an `unknown_occurrence` error listing the matches. A pose is absolute joint values, one `--joint` per joint (`--joint "Transfer C=274"`), or `--name` for a pose the team named (`snapshot_poses` lists them), with `--joint` values on top. Every reply echoes the pose it measured in. These are static measurements at one pose; for "through the whole motion" use the audit (motion and clearance checks), which sweeps every joint.
