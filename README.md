# Jig

Jig is an engineering partner for robot design that runs inside Claude Code. The plan is that it pulls a whole robot out of Autodesk Fusion, audits it, talks through design choices using real physics, builds new parts without opening Fusion, checks them, shows you pictures, and sends them back to Fusion as normal editable parts with a timeline.

It is aimed at student robotics teams (FTC first) and has to run on an ordinary 8 GB laptop with no GPU.

## Status

Early. Parts of the engine work and are tested. The full loop (import from Fusion, audit, conversation, build, check, back to Fusion) is not finished.

What works today, from the command line and as MCP tools:

- `jig build`: build a part from a short YAML file (sketches, extrudes, cuts, holes, fillets, patterns and so on) and report volume, bounding box and timings.
- `jig measure`: exact volume, box, mass, holes, thinnest wall, distances and sections.
- `jig render`: shaded views, a contact sheet and a labelled line drawing as PNG files.
- `jig export`: STEP, STL, 3MF or BREP, re-imported and compared after writing.
- `jig physics`: closed-form engineering calculations.
- `jig snapshot` and `jig testrobot`: robot snapshots and a synthetic test robot with planted faults.
- `jig fusion-script`, `fusion-params`, `fusion-compare`: write Fusion scripts that rebuild a part with a real timeline, and compare the result.
- `jig mcp`: an MCP server that offers every command above as a tool.

Not done yet: the robot audit, the requirement checks, the brief writer, and the style checks. CI has been written but has not run yet, and nothing has been tested on Windows.

## Install

You need [uv](https://docs.astral.sh/uv/). In Claude Code, install the plugin; it fetches the engine itself through uv:

```bash
claude plugin marketplace add amrbhimani/Jig
claude plugin install jig@jig
```

Then `/jig:new-part` starts a part. To work on the engine directly instead, clone it. Nothing has to be compiled: the geometry kernel (OpenCascade, through build123d) comes as prebuilt wheels. Python 3.12 is recommended; 3.15 does not have kernel wheels yet.

```bash
git clone https://github.com/amrbhimani/Jig
cd Jig/engine
uv sync
```

The environment takes about 600 MB on disk.

## First commands

These were run from `engine/` on a Mac:

```bash
uv run jig --help
uv run jig build examples/parts/motor-bracket.yaml
uv run jig measure examples/parts/motor-bracket.yaml --holes
uv run pytest
uv run ruff check .
```

`jig build` prints one line of JSON, for example:

```
{"ok":true,"part":"Motor bracket","bodies":1,"volume_mm3":8946.301,"bbox_mm":[-28.0,-20.0,0.0,28.0,20.0,24.0],"faces":41,"features":11,...}
```

To run the MCP server without cloning into a project, from the repo root:

```bash
uvx --python 3.12 --from ./engine jig mcp
```

The server keeps the kernel and a build cache loaded, so changing one parameter and rebuilding a part takes well under a second (measurements in `engine/src/jig/mcp/__init__.py` and `docs/decisions/005-part-format-trial.md`).

## Where things are

- `docs/SPEC.md`: what Jig must do and how success is measured.
- `docs/ARCHITECTURE.md`: how the engine is put together and the contract between modules.
- `docs/modules/`: notes on using each module.
- `docs/decisions/`: decision records.
- `engine/`: the Python engine (`jig` command, tests, example parts).
- `plugin/skills/`: Claude Code skills, including `jig-part-format`, the reference for writing part files.
- `bench/`: benchmark parts and the part-format trial.

## Licence

MIT. See `LICENSE`.
