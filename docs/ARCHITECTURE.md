# Jig engine: architecture and working rules

This file is the shared contract for everyone building the engine, human or agent. `docs/SPEC.md` says what Jig must do; this says how the code is laid out and what every module must respect. If the two disagree, the spec wins and this file gets fixed.

## Stack

- Python 3.12, managed with `uv`. The project lives in `engine/` (`engine/pyproject.toml`, package `jig` in `engine/src/jig`).
- Geometry kernel: OpenCascade through build123d 0.14 (`cadquery-ocp-novtk` 8.0). Drop to `OCP` directly where build123d has no call (exact distance, overlap volume, hidden-line projection).
- No GPU, no VTK, no compiler at install time. Install size budget: under 1 GB (the bare kernel environment is 553 MB).
- Measured on the reference Mac: importing build123d takes about 2.4 s warm; a filleted two-hole plate builds in 18 ms. So a one-shot CLI call always pays about 2.5 s, and the under-1-second rebuild target is met by the long-running MCP server, which imports the kernel once.

Run things from `engine/`:

```bash
uv sync
uv run pytest                          # the default set, under 2 minutes
uv run pytest -m "slow and not fusion"  # the slow set (whole-robot audits, end-to-end pipeline runs)
uv run ruff check .
uv run jig --help
```

## Conventions (every module)

1. **Units in names.** Lengths in mm, angles in degrees, mass in grams, force in N, torque in N·m, stress in MPa, time in seconds. Every numeric JSON field and every numeric keyword argument carries its unit as a suffix: `clearance_mm`, `angle_deg`, `mass_g`, `load_N`, `torque_Nm`, `yield_MPa`, `volume_mm3`, `time_s`. Unitless ratios end in `_ratio` or are named `safety_factor`.
2. **Frames.** Right-handed. A part file is modelled in its own part frame. A robot snapshot has one robot frame, taken from the Fusion root component and converted from Fusion's centimetres to mm on import. The snapshot records which axis is up. A placement is a 4x4 matrix, row-major, 16 floats, mapping part frame to robot frame, translation in mm.
3. **Output.** Tools return one compact JSON document through `jig.core.emit`. Keep it short: numbers, names and file paths, never prose or geometry dumps. Floats are rounded to 4 decimals on output and never rounded during computation. Pictures and geometry are written to files and the JSON gives the path.
4. **Errors.** An expected failure raises `jig.core.JigError(code, message, **data)` with a stable snake_case code and the numbers needed to fix it. Never return a guess in place of an error. A selector that matches nothing, or a different count than expected, is an error. Give a `fix`; a code raised without one needs an entry in `jig.errors.FIXES` (tests/test_errors.py checks). Anything else a command raises is turned into coded JSON with a fix by `jig.errors.as_error`, in `jig.cli.main` and the MCP engine (`internal_error` for a bug; `JIG_DEBUG=1` shows the traceback), and NaN or Infinity is printed as null, listed under `not_finite`.
5. **Numbers decide.** No function returns "ok" without the measured value and the limit it was compared against. Anything that could not be computed is reported as `unknown` with a reason, never as a pass.
6. **Deterministic.** Same inputs, same outputs, byte for byte where practical (sorted keys in hashes, no timestamps in results, no random seeds without a fixed value).
7. **Offline.** Nothing reaches the network at run time.
8. **Imports.** The top of any `cli.py` imports only the standard library and `jig.core`; import build123d and OCP inside functions. `jig --help` must stay fast.
9. **Tests.** Every module has tests in `engine/tests/<module>/`. Check geometry against closed-form values (a 40 x 30 x 5 plate with two 4.4 mm holes has a known volume). Tests that need Fusion are marked `@pytest.mark.fusion` and are skipped by default. Tests that take more than a few seconds are marked `@pytest.mark.slow` and are skipped by the default run; generated test robots are made once per test session under `<basetemp>/robots/<name>` and shared. `uv run pytest`, `uv run pytest -m "slow and not fusion"` and `uv run ruff check .` must pass before you report.
10. **Plain words.** Names in the part format, error messages and reports use the words a robotics student would use (Wall, Lip, hole, clearance), not kernel jargon.

## Modules and who owns them

A module owner may change anything inside its folder and its tests. Nobody edits another module's files; ask the director instead.

| Module | What it does | Spec |
|---|---|---|
| `jig.core`, `jig.cli` | Shared JSON, errors, and the command line that discovers each module's commands | director |
| `jig.part` | Part format (YAML feature list), schema, selectors, builder, per-feature cache | 6.7 |
| `jig.measure` | Exact measurement: distance, containment, holes, mass properties, minimum wall, sections | 6.7 |
| `jig.fusion` | Fusion script writer for parts, the in-Fusion self-check, later the snapshot import script | 6.1, 6.6 |
| `jig.render` | Headless CPU pictures: shaded views, labelled line drawings, contact sheets | 6.5 |
| `jig.export` | STEP, STL, 3MF, BREP | 6.7 |
| `jig.physics` | Closed-form engineering calculations with stated assumptions | 6.4 |
| `jig.snapshot` | Robot snapshot format on disk, lazy loader, coarse meshes | 6.1 |
| `jig.testrobot` | Generator for the synthetic test robot with planted faults | 12 |
| `jig.audit` | Interference, motion sweeps, clearance floor, modelling errors, rules, mass, unknowns | 6.2 |
| `jig.pipeline` | Brief schema (`brief.json`), requirement tests, stage runners, style profile | 6.3, 6.4 |
| `jig.mcp` | MCP server exposing the same commands with the kernel kept loaded | 6.8 |

Shared files, edited only as described:

- `engine/pyproject.toml`: you may add a dependency your module needs, with a one-line reason in your report. Do not commit `uv.lock` changes you did not cause on purpose; the director re-locks on merge.
- `engine/src/jig/cli.py`, `engine/src/jig/core.py`, this file, `docs/SPEC.md`: director only. Propose changes in your report.
- `docs/decisions/NNN-title.md`: add one when you settle a choice by measurement (what was compared, the numbers, the choice). Take the next free number; the director renumbers on a clash.

## How modules talk to each other

- **In memory:** the common currency is a build123d shape (`build123d.Shape`, `Part`, `Compound`). Any function that takes geometry accepts one; any function that makes geometry returns one. Nothing depends on another module's private classes.
- **On disk:** exact geometry as OpenCascade `.brep` (fast to load) and `.step` (portable); meshes as binary `.stl` or `.npz`. A function that takes geometry also accepts a path to a `.brep` or `.step` file.
- **Commands:** a module adds CLI commands by providing `jig/<module>/cli.py` with `register(subparsers)`. Each handler returns a dict.
- **Public API:** each module lists its public functions in its `__init__.py` docstring, with one line each. Everything else is private and may change. Short usage notes per module are in `docs/modules/`; read the ones you build on.

## The part format in one paragraph

A part is a YAML file: a `params` block (name, value, unit, comment), then an ordered list of named features (sketch, extrude, revolve, cut, hole, fillet, chamfer, shell, linear and circular pattern, mirror, combine). Every feature must map one-to-one to a Fusion timeline feature, because the same file drives both the native build and the Fusion script (spec 6.6). Geometry is referred to by rule (`Wall.top`, `edges(parallel=Z)`, `faces(cylindrical, r=2.2)`), never by index. Expressions in dimensions may use parameters and arithmetic only, in a form Fusion's parameter expressions also accept.

## Fusion rules (spec section 7, tightened)

- Only one session at a time may call the Fusion MCP, and only the session the director names. Fusion has one active document and runs one script at a time.
- Writes go only to the sandbox project named in `jig-local.json` at the repo root (ignored by git; it holds the sandbox hub and project names and the read-only team hub name). The team's hub and everything in it is read-only: open, read, close without saving. Never save, rename, move or delete anything outside the sandbox project.
- Every write script begins by asserting the active hub, the active project and the active document name against `jig-local.json`. Read-only scripts pass `readOnly: true`.
- Nothing from the team's real files is committed to this repository, which is public. Real-robot snapshots live in `robots/` (ignored by git). The test robot in the repo is synthetic.

## Working rules for build sessions

- Work in your own worktree and branch. Commit small and often with plain messages and no attribution lines. Do not push and do not merge; the director reviews, merges to `main` and pushes.
- Stay inside your module's folders. If you need something from another module that does not exist yet, write the smallest stand-in inside your own tests and say so in the report.
- Measure, don't assume: timings and sizes in your report come from running the code on this machine.
- Finish with a report: what exists, the public API, test counts, measured timings against the spec section 10 targets, decisions taken, what is not done, and what you need from other modules.

## Contract between the audit and the pipeline

The fit stage of the pipeline is the audit pointed at new parts, so both use one interface. `jig.audit` owns it; `jig.pipeline` calls it and never reimplements a geometric check.

```python
from jig.audit import run

report = run(
    snap,                 # a loaded snapshot, or an overlay that adds new parts to one
    checks=None,          # None = all; or names such as ["interference", "motion", "clearance"]
    focus=None,           # None = whole robot; or occurrence ids: only findings that involve them
    poses=None,           # None = the audit picks its own samples; or a list of pose dicts
    floor_mm=3.0,         # clearance floor for moving parts against fixed structure
    pictures_dir=None,    # where to write one picture per finding; None = no pictures
)
report.findings   # list of dicts, ranked, most serious first
report.unknowns   # list of dicts: what the CAD cannot show, never mixed into findings
report.lines      # the same findings and unknowns as a person reads them, repeats folded: see below
report.checked    # what was actually examined: counts, poses sampled, pairs tested, time_s
report.checked["closest"]            # [{parts, clearance_mm, pose, points_mm}] for pairs that move relative
                                     # to each other and involve a focus occurrence, closest first
report.checked["closest_search_mm"]  # how far it looked: an empty list means "at least this far apart"
```

A finding is a plain dict:

```python
{
  "id": "interference-0007",      # stable for the same robot and settings
  "check": "motion",              # which check produced it
  "severity": "blocker",          # blocker | warning | note
  "confidence": "measured",       # measured | sampled | inferred
  "parts": ["occ-id-a", "occ-id-b"],
  "names": ["Whip shaft C", "Deck plate"],
  "pose": {"Intake": 42.0},       # joint values at which it happens; {} for the saved pose
  "numbers": {"overlap_depth_mm": 3.4, "overlap_volume_mm3": 120.5},  # unit-suffixed
  "limit": {"clearance_mm": 3.0}, # what the number was compared with, when there is one
  "hidden_involved": True,        # a part hidden in the saved view takes part
  "picture": "path/to.png",       # or None
  "summary": "One sentence a student can act on."
}
```

`report.findings` holds every pair and is what the fit stage reads. `report.lines` (in the report file, and the source of the command's reply) is a second view of the same list, `{"about": "...", "findings": [...], "unknowns": [...]}` (`about`: one sentence, that these are findings about the CAD and not the real robot), made by `jig.audit.groups` from the snapshot and the findings alone. A findings line has the fields of the finding it shows, and:

```python
{
  "line": 3,                      # its place in the list, most serious first
  "count": 4,                     # findings it stands for; over all lines they add up to len(report.findings)
  "findings": ["interference-0007", ...],  # their ids
  "places": [{"parts": [...], "hidden": False, "overlap_depth_mm": 1.0}, ...],  # one for each
  "shallow": False,               # every one measured under 0.1 mm deep: listed after the others
  "approximate": True,            # only when one was measured on a part known only as a mesh
  "bought_part": [...],           # only for clashes between the pieces of one bought part: its occurrences
  "severity_of_each": {"blocker": 4}  # and the severity of the findings (the line itself is a warning)
}
```

The command's reply is at most 8,000 bytes: the ten most serious lines (`top`), then `unknowns` when every one fits, else `unknowns_by_kind`, a count and an example for each kind. A clash with a part in `focus` or a new part always has a line of its own.

**Touch floor.** An overlap under 0.1 mm³, measured under 0.005 mm deep, with every separate piece of it that thin, is two surfaces drawn in one place: a touch in every check, listed in `report.checked["interference"]["overlaps_counted_as_touches"]`. It never applies to a part in `focus` or a new part, nor to an overlap whose depth was not measured.

An overlay is a snapshot plus extra occurrences (a new part's shape and placement, attached to an existing occurrence so it moves with that occurrence's joints). It offers the same methods as a loaded snapshot and lives in `engine/src/jig/snapshot/overlay.py`.
