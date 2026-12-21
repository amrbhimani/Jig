# Contributing to Jig

Thanks for helping. Jig's first users are robotics students, so changes are judged by one
question: does this help a team get a part that fits and works, with numbers they can trust?

## Set up

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and git. Nothing has to be
compiled.

```bash
git clone https://github.com/amrbhimani/Jig
cd Jig/engine
uv sync
uv run jig --help
```

## Run the tests

From `engine/`:

```bash
uv run pytest                          # the default set, about 2 to 4 minutes
uv run pytest -m "slow and not fusion"  # the slow set: whole-robot audits, end-to-end pipeline runs
uv run ruff check .
```

Tests marked `fusion` need a running Fusion with the MCP and never run in CI. From the repository
root, the checks CI also runs:

```bash
uv run --no-project python scripts/version.py              # one version everywhere
uv run --no-project python scripts/check_private.py        # no personal paths, emails or private names
cd engine && uv run python ../scripts/gen_commands.py --check   # command reference up to date
```

To test what users install rather than the source tree:

```bash
cd engine && uv build && cd ..
uv run --no-project --python 3.12 python scripts/test_wheel.py engine/dist/jig_cad-*.whl
```

## How the code is organised

`docs/ARCHITECTURE.md` is the contract; read it before changing the engine. In short:

- **Modules have owners.** Each folder under `engine/src/jig/` (part, measure, fusion, render,
  export, physics, snapshot, testrobot, audit, pipeline, mcp, viewer) belongs to one owner, with
  its tests in `engine/tests/<module>/` and its notes in `docs/modules/`. Change another module's
  files only through its owner. `jig.core`, `jig.cli`, `docs/SPEC.md` and `docs/ARCHITECTURE.md`
  belong to the project lead.
- **A module adds commands** with `jig/<module>/cli.py` and a `register(subparsers)` function; the
  command line finds it. The same commands become MCP tools.
- **Decisions are recorded** in `docs/decisions/NNN-title.md` when a choice is settled by
  measurement: what was compared, the numbers, the choice.

## Conventions

1. **Units in names**: `clearance_mm`, `angle_deg`, `mass_g`, `load_N`, `torque_Nm`. Lengths in mm.
2. **One compact JSON result** per command, through `jig.core.emit`. Numbers, names and paths; no
   prose, no geometry dumps.
3. **Errors** are `jig.core.JigError(code, message, **data)` with a stable code, the numbers needed
   to fix it, and a `fix` saying what to do next. Never return a guess in place of an error.
4. **Numbers decide.** Nothing returns "ok" without the measured value and the limit. What could
   not be computed is `unknown` with a reason, never a pass.
5. **Deterministic and offline.** Same inputs, same outputs; nothing reaches the network at run time.
6. **`jig --help` stays fast**: import the geometry kernel inside functions, not at the top of a
   `cli.py`.
7. **Tests check geometry against hand-computed values** (a 40 x 30 x 5 plate with two 4.4 mm holes
   has a known volume). Mark tests over a few seconds `slow`.
8. **Plain words** a student would use (wall, lip, hole, clearance), in names, errors and docs.
9. **Docs show real output.** Anything in `docs/guide/` was run; say so when a step could not be.

## Privacy

The repository is public. Never commit a team's robot files, snapshots, Fusion hub or project
names, personal paths or email addresses. Real robots live in `robots/` (ignored by git); Fusion
names live in `jig-local.json` (ignored by git). `scripts/check_private.py` runs in CI and, on your
machine, also checks for the names in your `jig-local.json`.

## Commits and pull requests

Small commits with plain messages saying what changed. Fill in the pull request checklist. If you
change a command or an option, regenerate `docs/guide/commands.md`. If you change what users see,
add a line to `CHANGELOG.md` under `Unreleased`.

## Licence

By contributing you agree that your work is released under the MIT licence in `LICENSE`.
