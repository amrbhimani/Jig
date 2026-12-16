# The Jig engine from the plugin

## What the user must have installed

- **uv** (https://docs.astral.sh/uv/). Nothing else: uv fetches Python 3.12 and the engine (about 600 MB with the OpenCascade kernel, prebuilt wheels, no compiler).
- Autodesk Fusion with its MCP connector, only for importing the robot and sending parts back.

The plugin starts the engine as an MCP server named `jig` with:

```
uvx --python 3.12 --from "${JIG_ENGINE_SOURCE:-git+https://github.com/amrbhimani/Jig@9d661ddb23feb2b235b7759d7c43983b40a24e1a#subdirectory=engine}" jig mcp
```

The engine is pinned to a commit (see `.mcp.json` in the plugin folder), so after the first start it runs offline from uv's cache. The first start downloads the kernel and can take a few minutes; if the tools are missing after that, warm the cache once in a terminal with the same command and `--version` in place of `mcp`, then reconnect with `/mcp`.

`JIG_ENGINE_SOURCE` overrides where the engine comes from: a local checkout's `engine/` folder for development (set it in the environment Claude Code starts in).

## Tools (MCP name = `mcp__plugin_jig_jig__<tool>`; same arguments as the `jig` command)

| Tool | `jig` command | Use |
|---|---|---|
| `snapshot_info` | `jig snapshot info DIR` | robot name, document versions and save dates, counts, joints, unknowns |
| `snapshot_pose` | `jig snapshot pose DIR --joint NAME=VALUE` | placements that change when joints move |
| `snapshot_verify`, `snapshot_prepare` | | check / prepare an imported snapshot |
| `audit` | `jig audit DIR [--checks a,b] [--focus OCC] [--floor-mm 3] [--pictures DIR] [--out FILE]` | findings, unknowns, what was checked |
| `physics_list`, `physics_describe`, `physics_run` | `jig physics list / describe CALC / run CALC --json '{...}'` | closed-form calculations with stated assumptions |
| `brief_validate`, `brief_freeze`, `brief_diff` | `jig brief validate / freeze --by user / diff` | the contract |
| `build` | `jig build PART.yaml [--set n=v] [--brep OUT]` | build one part file |
| `measure` | `jig measure FILE [--holes] [--min-wall] [--point x,y,z] [--distance FILE] [--section z=5]` | exact numbers of one part |
| `check` | `jig check BRIEF --parts DIR --snapshot DIR --stage part/fit/physics/all [--run-dir] [--pictures] [--tokens-used N --token-budget N]` | the pipeline stages; `--tokens-used` is added to the run's counter, so pass only the tokens spent since the last call |
| `style` | `jig style SNAPSHOT [--part FILE --placement JSON --attach-to OCC]` | the robot's style profile, and how a part differs |
| `render` | `jig render FILE [--views iso front top right sheet drawing] [--out DIR]` | pictures of one part |
| `export` | `jig export FILE --to 3mf/stl/step/brep` | print and CAD files, re-imported and compared |
| `fusion_script`, `fusion_params`, `fusion_compare` | | send-to-Fusion only (`/jig:send-to-fusion`) |
| `testrobot_make`, `testrobot_faults`, `testrobot_roundtrip`, `testrobot_fusion_scripts`, `testrobot_fusion_motion_script` | | the synthetic test robot with planted faults (development only) |
| `snapshot_bench` | | timing of a snapshot load (development only) |

Newer engine tools (in the pinned engine and checked against its help text, but **not yet rehearsed** with the plugin: the rehearsal ran on an older engine). If one fails in a way its error's `fix` does not explain, say so to the user rather than working around it.

| Tool | `jig` command | Use |
|---|---|---|
| `render` with `--snapshot` | `jig render --snapshot DIR [--pose J=V ...] [--focus NAME ...] [--near X,Y,Z,R] [--show-hidden] [--color-by subsystem/material] [--strip JOINT --strip-values V ...]` | pictures of the robot itself: a finding in context, hidden parts shown, a joint's motion as a strip |
| `view` | `jig view SOURCE [-o viewer.html] [--pose J=V ...] [--report audit-report.json] [--include-reference]` | one self-contained, read-only HTML 3D viewer of a part, a snapshot, or audit findings as markers |
| `plate` | `jig plate PART.yaml ... --bed-mm X Y [Z] [-o plate.3mf] [--spacing-mm 5]` | lay parts out on the bed in their print orientation, as one 3MF |
| `fusion_candidates_script` | `jig fusion-candidates-script -o FILE [--out JSON] [--budget-s 38]` | read-only Fusion script that lists the team project's documents (resumable) |
| `fusion_import_script` | `jig fusion-import-script -o FILE --doc-name NAME [--project P] [--out DIR] [--previous DIR] [--budget-s 40] [--read-properties] [--hidden-pass]` | the import: read pass (read-only, resumable), then the hidden pass only if parts are hidden |
| `fusion_import_changes` | `jig fusion-import-changes PREVIOUS CURRENT` | what changed between two imports of the same robot |

The engine's `check --pictures` draws the spec's picture set (`picture_set` in the engine); newer engines also return short stage results and a `fix` field on every error: follow the `fix`.

Errors come back as `{"ok": false, "error": {"code", "message", ...}}` with the numbers needed to fix them. Never retry an error unchanged.

## Measuring the robot: `robot_measure.py`

The engine has no tool yet for arbitrary measurements between robot parts, so this skill ships a read-only script that uses the engine's snapshot loader and exact distance. Run it with the engine's Python (same source as the server):

```bash
uvx --python 3.12 --from "${JIG_ENGINE_SOURCE:-git+https://github.com/amrbhimani/Jig@9d661ddb23feb2b235b7759d7c43983b40a24e1a#subdirectory=engine}" \
  python "<this skill's folder>/scripts/robot_measure.py" <snapshot> <what> ...
```

| what | prints |
|---|---|
| `find TEXT` | occurrence ids and names containing TEXT, and whether hidden |
| `joints` | each joint: type, axis, origin, value, limits, what it moves |
| `box OCC [--pose JSON]` | exact bounding box in the robot frame |
| `axes OCC` | round faces: diameter, axis direction, a point on the axis (shaft and bore positions) |
| `planes OCC [--normal z]` | flat faces: normal, position along it (e.g. a deck's underside z), area |
| `distance A B [--pose JSON]` | exact closest distance, the two points, overlap volume when they clash |
| `near OCC MM [--pose JSON]` | every part within MM with its exact distance |

OCC is an id or text that matches exactly one occurrence. A pose is absolute joint values: `--pose '{"Transfer C": 274}'`. These are static measurements at one pose; for "through the whole motion" use the audit (motion and clearance checks), which sweeps every joint.
