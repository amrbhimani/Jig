# Troubleshooting

Start with the doctor:

```bash
jig doctor
```

It checks Python, uv, the engine, the geometry kernel and how long it takes to load, memory,
disk, whether the MCP server starts, and your team config and snapshot, and prints a `fix:` line
under anything wrong. It changes nothing. If `jig` itself will not install or start, run the same
checks from a copy of the repository (or a downloaded `scripts/jig_doctor.py`):

```bash
uv run --python 3.12 scripts/jig_doctor.py
```

Every `jig` command answers with one line of JSON. When something is wrong you get
`"ok":false` and an `error` with a `code` and a `fix`: do what the fix says first. A file that
cannot be read or written gives `file_not_found`, `is_a_folder`, `not_a_folder`,
`permission_denied`, `disk_full`, `not_utf8`, `bad_json` or `file_unreadable`. An
`internal_error` is a bug in Jig: it names the file and line (`where`); run the same command again
with `JIG_DEBUG=1` in front (for the MCP server, set it in its environment) to see the full
traceback, and report it. A number that is not finite (NaN, Infinity) is never printed: it comes
out as `null` and its place is listed under `not_finite`.
The errors below are the ones you are most likely to meet; each output was produced by running
the command shown (some paths shortened).

## Installing

### `jig: command not found`

uv installed the engine, but its folder for commands is not on your PATH yet. Run
`uv tool update-shell`, close the terminal and open a new one. On Windows, sign out and back in
if a new terminal is not enough.

### `uv: command not found`

Install uv ([getting started, step 1](getting-started.md#1-install-uv)) and open a new terminal.

### No solution found (cadquery-ocp-novtk)

```
error: No solution found when resolving dependencies
  cause: Because cadquery-ocp-novtk>=8.0.1.0.0 has no wheels with a matching Python ABI tag (e.g., `cp315`) ...
```

uv picked a Python the geometry kernel has no build for (3.15 here). Install with
`--python 3.12`, as the guide shows. Python 3.13 and 3.14 have kernel builds too, but Jig is
tested on 3.12 only.

### `No module named 'OCP'`

Every command that builds or measures a part fails with this when the geometry library, build123d,
is version 0.15 or newer: that version replaced the kernel module Jig uses. Jig now asks for a version
below 0.15, so installing again fixes it:

```bash
uv tool install --reinstall --python 3.12 --compile-bytecode "git+https://github.com/amrbhimani/Jig@v0.1.0#subdirectory=engine"
```

In Claude Code, update the plugin instead. To check either one, build a part; a server that lists its
tools can still have a broken kernel.

### The first command is slow

The first command after installing loads the geometry kernel for the first time; on the test Mac
it took about 40 s once, then about 2 to 4 s per command. Installing with `--compile-bytecode`
helps. Inside Claude Code the MCP server loads the kernel once and keeps it, so rebuilds take well
under a second.

### The plugin's engine does not start in Claude Code

If this is the first start, Claude Code may have stopped waiting (30 seconds) while the engine was still
downloading. Install the engine first
([getting started, step 2](getting-started.md#2-install-the-jig-engine)), then open `/mcp` in Claude
Code and choose **Reconnect** for Jig. On a slow computer, also give servers more time: put this in
`~/.claude/settings.json` (in milliseconds) and start Claude Code again:

```json
{ "env": { "MCP_TIMEOUT": "180000" } }
```

If `git --version` prints nothing, install git: uv needs it to download the engine.

Otherwise:

The plugin starts the engine with `uvx`, so uv must be on the PATH that Claude Code sees. Check
with the doctor's `mcp` line, and run `jig mcp` in a terminal: it should wait silently (it talks
to Claude Code over its input and output); press Ctrl+D to stop it (on Windows, Ctrl+Z then Enter).

### `uv tool upgrade jig-cad` says it is not installed

Installs made before version 0.1.0 was renamed are called `jig`. `uv tool list` shows the name;
use that one, or uninstall it and install again.

## Running commands

### `file_not_found`

```
$ jig build nothing.yaml
{"ok":false,"error":{"code":"file_not_found","message":"no part file at 'nothing.yaml'","path":"nothing.yaml"}}
```

Check the path. Paths are relative to the folder you are in.

### `unknown_param`

```
$ jig build examples/parts/motor-bracket.yaml --set plate_thick=5
{"ok":false,"error":{"code":"unknown_param","message":"--set plate_thick: no parameter called 'plate_thick';
 parameters: plate_w, plate_h, plate_t, grid, hole_d, slot_len, slot_w, slot_y, tab_t, tab_w, tab_h, corner_r",...}}
```

Use one of the names it lists.

### `selector_no_match` and `selector_count`

```
$ jig build bad-selector.yaml
{"ok":false,"error":{"code":"selector_no_match","message":"feature 'Corner fillets': 'edges' rule
 'edges(parallel=X, within=Plate.sides)' matches nothing","feature":"Corner fillets","field":"edges",
 "rule":"edges(parallel=X, within=Plate.sides)","matched":0,"expected":4}}
```

A part file picks faces and edges by a rule, and says how many it expects. Jig stops rather than
guess when the rule matches nothing or a different number. Fix the rule (here the corner edges are
parallel to Z, not X) or the expected `count`.

### `not_a_snapshot`, `snapshot_file_missing`, `snapshot_not_prepared`

```
$ jig audit examples
{"ok":false,"error":{"code":"not_a_snapshot","message":"examples is not a Jig robot snapshot: it has no manifest.json.",
 "path":"examples","holds":["briefs","parts"],"fix":"point at the snapshot folder itself, the one holding manifest.json,
 structure.json and motion.json"}}
```

Point at the snapshot folder itself, the one holding `manifest.json` (for the test robot,
`robot/snapshot`, not `robot`). After a Fusion import, run `jig snapshot prepare` on it first.

### `snapshot_newer`, and the audit asks you to prepare a snapshot again

`snapshot_newer` means the snapshot was made by a newer Jig than yours: update Jig, or import the robot
again. A snapshot of format 1.0, prepared before 2026-12-16, has to be prepared once more (`jig snapshot
info` shows the format). It needs no Fusion:

```bash
jig snapshot prepare robot/snapshot
```

### `snapshot_in_use`

Another program has the snapshot's mesh files open, and Windows will not replace a file that is in
use. Close the viewer or other Jig process that uses this snapshot, then run the command again. If
Claude Code has the robot loaded, either ask Claude to prepare the snapshot (Jig then closes its own
copy first) or restart Claude Code.

### `joint_value_out_of_limits`

```
$ jig render --snapshot robot/snapshot --pose Lift=999
{"ok":false,"error":{"code":"joint_value_out_of_limits","message":"Lift slide = 999.0 mm is outside its limits",
 "joint":"Lift","dof":"slide","value_mm":999.0,"min_mm":0.0,"max_mm":300.0,
 "fix":"give a value inside the joint's limits, ..."}}
```

Give a value between `min` and `max`. If the limits in your CAD are wrong, fix them in Fusion and
re-import.

### `brief_not_approved` and `brief_changed_without_approval`

```
$ jig check brief.json --parts parts --snapshot robot/snapshot
{"ok":false,"error":{"code":"brief_not_approved","message":"the brief has no approval record; the user must approve
 it (jig brief freeze) before it is built or checked",...,"fix":"show the brief to the user; on their approval run
 `jig brief freeze brief.json --by user`"}}
```

On purpose: nothing is checked against a brief you have not approved, or one changed since you
approved it. Look at the brief (or `jig brief diff` for a change), then freeze it.

### `brief_invalid`

Every problem comes back with where it is and what to do; see
[designing a part](designing-a-part.md#you-approve-it).

### `no_team_config`

```
$ jig fusion-script motor-bracket.yaml -o x.py
{"ok":false,"error":{"code":"no_team_config","message":"no jig-team.json with a fusion section, and no sandbox in jig-local.json",
 "fix":"write jig-team.json (the ftc-cad skill's team setup) or, on a developer machine, a jig-local.json that names the sandbox"}}
```

Run from your team's folder, or set up `jig-team.json`
([your robot](your-robot.md#where-jig-writes-in-fusion)).

### `no_config`

```
$ jig fusion-candidates-script -o cand.py
{"ok":false,"error":{"code":"no_config","message":"neither jig-local.json nor jig-team.json was found in this
 folder or any parent","fix":"run from the team's repository (it holds jig-team.json), or pass --out"}}
```

The import commands need one of the two files to know where `robots/` is. A team machine needs
only `jig-team.json`; see [your robot](your-robot.md#where-jig-writes-in-fusion). Every Fusion
script command says which file decided where it writes, in `config.decided_by`.

### `output_folder_missing`

```
$ jig fusion-script spacer.yaml -o scripts/spacer.py
{"ok":false,"error":{"code":"output_folder_missing","message":"the folder for 'scripts/spacer.py' does not exist",
 ...,"fix":"create the folder or write the script elsewhere"}}
```

Make the folder first, or give `-o` a path in a folder that exists.

### `part_not_in_library`

`jig parts lookup` knows the goBILDA and REV parts the plugin's `ftc-parts` skill documents. A
part number it does not know is an error for `lookup` and an unknown in `jig parts check`, never
a pass. Check the number on the vendor's page; if it is right, the library does not have it yet.

### `plate_too_small`, `part_too_tall`

```
$ jig plate rail-cover-strip.yaml=2 --bed-mm 256 256 256 -o p.3mf
{"ok":false,"error":{"code":"plate_too_small","message":"not every part fits on one plate","bed_mm":[256.0,256.0],
 "spacing_mm":5.0,"not_placed":[{"part":"Rail cover strip #1","footprint_mm":[40.0,255.0]},...],"placed":0}}
```

The parts do not fit the bed with 5 mm between them. Use fewer copies per plate, a smaller
`--spacing-mm`, or check `--bed-mm` against your printer's spec sheet.

### `unknown_material`

```
$ jig physics run printed_allowable --json '{"material":"PETG"}'
{"ok":false,"error":{"code":"unknown_material","message":"'PETG' is not a printed material in the data; use one of
 the options or give allowable_MPa","value":"PETG","options":["bambu_abs","bambu_asa",...,"bambu_petg_basic",...]}}
```

The physics data is per brand and grade, because strengths differ. Pick the closest from
`options` (map your names once in `jig-team.json`, `materials.engine_names`), or give your own
measured `allowable_MPa`.

### A check "fails"

`jig check` prints its short reply with `"status":"fail"`, `failures` and `next_failure`, and
exits with status 1 (0 only when the status is `pass`), so a script can test it. The JSON is
printed either way. Read the failure's message: it gives the number and the limit. Through the
MCP server the reply comes back as a normal result, not a tool error.
`jig parts check` likewise reports `"status":"fail"` when a part does not match the library.

## Memory

A whole-robot audit took about 2.4 GB in all on the 100-part test robot with 4 worker processes, the
largest under 0.6 GB of it. The audit has a 3.5 GB limit for its worker processes. An audit with one
worker and the fit check of a new part have no limit. Pictures of a 1,000-part robot took about 1.5 GB. Only 16 GB machines have been measured. On an 8 GB laptop, close other programs,
and audit one area with `--focus` if a whole-robot audit runs out of memory. The audit uses several
worker processes; set the environment variable `JIG_WORKERS` to a small number, such as 2, to use
fewer.

### The audit lists many unknowns about time

Each contact check and each motion sweep has a CPU limit, and what does not finish is an unknown, not
a pass. If the reply has `cut_off`, the whole audit ran into its deadline (55 minutes). On a large robot,
audit a few parts at a time with `--focus`, or give it more time: `--deadline-s 7200` is two hours,
`--deadline-s 0` no limit. One real robot of about 2,000 occurrences needed 59 minutes.

`--motion-budget-s` does not give the motion sweeps more time when the audit uses several workers, as it
normally does: only the deadline ends them, and a number you give can only end them sooner. With one worker the sweeps
do have a limit of their own; there a larger number, or 0 for no limit, gives them more.

`--focus` takes an id as `jig snapshot tree` prints it, and can be repeated. The id of a
subassembly stands for every part under it:

```bash
jig audit robot/snapshot --focus "Lift:1" --out robot/lift-audit.json
```

`jig snapshot measure robot/snapshot find Carriage` finds an id from part of its name. A focused
audit replaces `audit-report.json` unless you give it another path with `--out`.

## Still stuck

[Open an install issue](https://github.com/amrbhimani/Jig/issues/new?template=install-problem.yml)
with the doctor's output (`scripts/jig_doctor.py --json` gives it as one JSON document). Do not paste anything from your team's robot files or your
Fusion hub names: the repository is public. Read a log before you paste it: an audit's log names your robot's parts.
