# The Jig engine from the plugin

## What the user must have installed

- **uv** (https://docs.astral.sh/uv/). Nothing else: uv fetches Python 3.12 and the engine (about 600 MB with the OpenCascade kernel, prebuilt wheels, no compiler).
- Autodesk Fusion with its MCP connector, only for importing the robot and sending parts back.

The plugin starts the engine as an MCP server named `jig` with:

```
uvx --python 3.12 --from "${JIG_ENGINE_SOURCE:-git+https://github.com/amrbhimani/Jig@38ef1a97591dbc2fb372cd17bdf3ef47aa924d93#subdirectory=engine}" jig mcp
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
| `check` | `jig check BRIEF --parts DIR --snapshot DIR --stage part/fit/physics/all [--run-dir] [--pictures] [--tokens-used N --token-budget N]` | the pipeline stages |
| `style` | `jig style SNAPSHOT [--part FILE --placement JSON --attach-to OCC]` | the robot's style profile, and how a part differs |
| `render` | `jig render FILE [--views iso front top right sheet drawing] [--out DIR]` | pictures of one part |
| `export` | `jig export FILE --to 3mf/stl/step/brep` | print and CAD files, re-imported and compared |
| `fusion_script`, `fusion_params`, `fusion_compare` | | send-to-Fusion only (`/jig:send-to-fusion`) |
| `testrobot_make`, `testrobot_faults` | | the synthetic test robot with planted faults |

Errors come back as `{"ok": false, "error": {"code", "message", ...}}` with the numbers needed to fix them. Never retry an error unchanged.

## Measuring the robot: `robot_measure.py`

The engine has no tool yet for arbitrary measurements between robot parts, so this skill ships a read-only script that uses the engine's snapshot loader and exact distance. Run it with the engine's Python (same source as the server):

```bash
uvx --python 3.12 --from "${JIG_ENGINE_SOURCE:-git+https://github.com/amrbhimani/Jig@38ef1a97591dbc2fb372cd17bdf3ef47aa924d93#subdirectory=engine}" \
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
