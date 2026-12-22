# Getting started

About fifteen minutes of reading, plus about two minutes of downloads. By the end you will have
installed Jig, made a test robot, audited it, looked at its pictures and its 3D viewer, built an
example bracket and checked it against an example design brief.

Everything shown here was run on a Mac (Apple silicon, 16 GB) on 2026-12-16, in empty folders
with nothing cached. The commands in steps 2 to 5 were run again on 2026-12-20, from GitHub. Outputs are
trimmed where you see `...`. Times will differ on your computer.

## What you are installing

- **The Jig engine**: a program called `jig` that does the geometry, the checks and the pictures
  on your own computer. It needs no account and no internet after installing.
- **The Jig plugin for Claude Code** (optional for this page): it lets Claude talk with you
  about your robot and call the engine for you. See [step 6](#6-use-it-from-claude-code).

You need about 0.7 GB of disk space on a Mac, up to 1 GB on Linux (the geometry kernel is most of
it; see
[limits](limits.md#install-size)).

## 1. Install uv

uv is the tool that downloads Python and the engine for you. You do not need Python first.

**macOS and Linux**, in a terminal:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows**, in PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then close the terminal, open a new one, and check:

```bash
uv --version
```

Other ways (Homebrew `brew install uv`, WinGet `winget install --id=astral-sh.uv -e`) are on
[uv's installation page](https://docs.astral.sh/uv/getting-started/installation/).

> Only the macOS steps on this page were run for this guide. The Windows and Linux commands are
> taken from uv's own documentation and were not run by hand; CI installs and tests Jig on
> Windows and Linux on every change (see `.github/workflows/ci.yml`), but through uv's GitHub
> setup action, not these installers. If anything differs on your computer, please
> [open an install issue](https://github.com/amrbhimani/Jig/issues/new?template=install-problem.yml).

uv downloads Jig from GitHub with **git**, and so does the plugin. Check that `git --version` prints a
version. If not: on a Mac run `xcode-select --install`, on Windows install
[Git for Windows](https://git-scm.com/downloads/win), on Linux use your package manager.

## 2. Install the Jig engine

```bash
uv tool install --python 3.12 --compile-bytecode "git+https://github.com/amrbhimani/Jig#subdirectory=engine"
```

What happened on the test Mac, with nothing cached:

```
Downloading cpython-3.12.14-macos-aarch64-none (download) (23.9MiB)
...
 + build123d==0.14.0
 + cadquery-ocp-novtk==8.0.1.1.0
...
Installed 1 executable: jig
```

It took 64 seconds and used 638 MB for the engine plus 67 MB for Python. On Linux it needs more,
close to 1 GB in all. uv also keeps about
580 MB of downloads in its cache; `uv cache clean` deletes them if you need the space.

If the next command says `jig: command not found`, run `uv tool update-shell` and open a new
terminal.

```bash
jig --version
```

```
0.1.0
```

Python 3.12 is the tested version. Do not use 3.15: the geometry kernel has no build for it yet
(see [troubleshooting](troubleshooting.md#no-solution-found-cadquery-ocp-novtk)).

To update later, run the install line again as the guide then shows it, with `--reinstall`. (`uv tool
upgrade jig-cad` also works, unless your install line named a version, as in `Jig@v0.1.0`: then it stays on
that version.) To remove: `uv tool uninstall jig-cad`.

### Get the examples

The engine does not include the example parts and briefs. Download them from GitHub: either the
green **Code** button, **Download ZIP**, then unzip it, or with git:

```bash
git clone --depth 1 https://github.com/amrbhimani/Jig
cp -r Jig/engine/examples examples
```

On Windows use `xcopy /E /I Jig\engine\examples examples` instead of `cp -r`. Run the rest of
this page in the folder that now holds `examples/`.

## 3. Make the test robot and audit it

Jig comes with a made-up FTC robot that has 14 problems planted in it on purpose: a lift that
hits a deck hidden in the CAD, a turret that clashes with the lift only when both move, a belt
1 mm from a channel, nine motors, a pulley drawn smaller than the one goBILDA sells, and so on. It is how you can see what Jig finds without
importing your own robot.

```bash
jig testrobot make robot
```

```
{"ok":true,"snapshot":"robot/snapshot","ground_truth":"robot/ground-truth.json",...,"variant":"faulty",
 "faults":["belt_near_channel","combined_pose_clash","default_material","duplicate_body","floating_part",
 "hidden_deck_hit","joint_no_limits","motor_count","parts_mismatch","pose_not_modelled","shaft_off_bearing",
 "stale_note","starting_size","whip_through_tiles"],"occurrences":100,"unique_parts":35,...}
```

(42 s the first time, because the geometry kernel loads for the first time; about 5 s after.)

`robot/snapshot` is a **snapshot**: the robot's parts, positions, joints and materials, saved as
files Jig can read. Your own robot becomes a snapshot when you import it from Fusion
([your robot](your-robot.md)).

Now the audit. `--pictures` draws one picture per problem.

```bash
jig audit robot/snapshot --pictures robot/findings
```

```
{"ok":true,"about":"These lines are about the CAD: a clash in it can be a design problem, a modelling
  mistake, or already different on the real robot.",
 "counts":{"blocker":4,"warning":7,"note":2},"unknowns_count":4,
 "lines":{"findings":13,"blocker":4,"warning":7,"note":2},"top":[
 {"line":1,"findings":"combined-0001","severity":"blocker","confidence":"sampled","summary":"With Turret at 180.0 deg and
  Lift at 123.0 mm, Lift Carriage runs 10.00 mm into Shooter Hood (Turret 136.0 to 224.0 deg, Lift 83.0 to
  153.0 mm); each joint alone is clear.", ... "picture":"robot/findings/combined-0001.png"},
 {"line":2,"findings":"rules-0001","severity":"blocker","confidence":"measured","summary":"9 motors against a limit of 8
  (R503): 1 too many.", ...},
 {"line":3,"findings":"rules-0002","severity":"blocker","confidence":"measured","summary":"Starting height is 458.0 mm
  against 457.2 mm (R102): 0.8 mm over, at Lift Top Block.", ...},
 {"line":4,"findings":"motion-0001","severity":"blocker","confidence":"sampled","summary":"Moving Lift from 4.0 to 47.0 mm
  drives Lift Carriage into Deck Plate (hidden): 4.00 mm deep at 15.7 mm.", ...},
 ...],
 "more_lines":3,"more_findings":3,
 "unknowns":[
  {"kind":"clashing_pairs_not_swept","summary":"2 pairs of parts that already overlap in the saved pose
  were not checked as Transfer B moves, alone or with another joint: a deeper clash, or one elsewhere,
  is possible."},
 {"kind":"joint_no_limits","summary":"The Turret joint has no limits: its real range is unknown,
  so it is checked only as far as it turns freely."},
 {"kind":"note_contradicts_cad","summary":"Note 'Team notes' (2026-10-02) says \"The transfer
  channel is about 146 mm wide between the side plates.\"; the CAD has 88.0 mm ..., 58.0 mm different.
  Which one is the real robot?"},
 {"kind":"pose_not_modelled","summary":"The Intake Pivot joint can only sit at 0 deg in the CAD:
  its other positions (for example where it is deployed) are not modelled, ..."}],
 "report":"robot/audit-report.json","time_s":49.28}
```

How to read it:

- **top** has the ten most serious lines. A problem that repeats (the same two parts left and right, a
  row of rollers) is one line that says at how many places; the report file has every pair. Lines with a
  hidden part come after the others of their severity.
- **blocker**: must be fixed before the robot works (a clash, a rule broken).
  **warning**: probably wrong (a belt 1 mm from a channel, a part at the wrong material).
  **note**: worth a look (a clearance between the 3 mm floor and the preferred 5 mm).
- **confidence**: `measured` is exact; `sampled` means Jig moved the joints in small steps and
  says the step size; `inferred` comes from names or part numbers.
- **unknowns** are things the CAD cannot show. They are never counted as "fine".
- The whole report, all 13 findings, is in `robot/audit-report.json`. The terminal shows the top
  ten.

The audit took 49 to 72 s here with an earlier version, depending on what else the computer was doing, and
about 2.4 GB of memory in all, with 4 worker processes. PENDING (director): the time with this version.

Because the test robot's problems were planted, Jig can score itself against the list:

```bash
jig audit score robot/audit-report.json robot/ground-truth.json
```

```
{"ok":true,"robot":"jig-test-robot","variant":"faulty","faults":14,"found":14,"found_with_numbers":14,
 "missed":[],"extra_findings":[],"extra_unknowns":[],...}
```

## 4. Look at the pictures and the viewer

Each finding has a picture. This is `robot/findings/motion-0001.png`: the lift carriage (blue)
running 4 mm into the deck plate (green), which is hidden in the CAD's saved view, so you would
not see it in Fusion without unhiding it. Hidden parts are drawn hatched.

![The lift carriage runs 4 mm into the hidden deck plate](img/finding-hidden-deck.png)

Pictures of the whole robot, coloured by subsystem:

```bash
jig render --snapshot robot/snapshot --show-hidden --color-by subsystem --out robot/views
```

```
{"ok":true,"snapshot":"robot/snapshot","pictures":[{"kind":"view","view":"iso","path":"robot/views/robot_iso.png",...},
 {"kind":"view","view":"front",...},{"kind":"view","view":"top",...},{"kind":"sheet","views":["iso","front","top"],
 "path":"robot/views/robot_sheet.png",...}],"parts_drawn":87,...,"total_s":2.22}
```

![The test robot, coloured by subsystem](img/robot-iso.png)

And a 3D viewer you open in any browser, with the audit's findings as markers:

```bash
jig view robot/snapshot --report robot/audit-report.json -o robot/viewer.html
```

```
{"ok":true,"path":"robot/viewer.html","bytes":1257365,...,"instances":91,"meshes":35,"triangles":110964,
 "findings":13,"joints":11,"time_s":0.3432,"total_s":0.4006}
```

Open `robot/viewer.html` (double-click it). Drag to turn the robot, scroll to zoom, use the
section slider to cut through it, move the joint sliders, and click a finding to jump to the pose
where it happens. Clicking a part copies its name, so you can paste it into a question for Claude.
The page is one file, needs no internet and changes nothing.

## 5. Build a part and check it against a brief

### A part is a text file

`examples/parts/motor-bracket.yaml` describes a motor bracket as a list of features (sketch,
extrude, holes, fillet), with named sizes you can change. Build it:

```bash
jig build examples/parts/motor-bracket.yaml --brep bracket.brep
```

```
{"ok":true,"part":"Motor bracket","bodies":1,"volume_mm3":8946.301,"bbox_mm":[-28.0,-20.0,0.0,28.0,20.0,24.0],
 "faces":41,"features":11,"cached_features":0,"time_s":2.93,"params":{"plate_w":56.0,"plate_h":40.0,
 "plate_t":4.0,"grid":8.0,"hole_d":4.4,...,"corner_r":4.0},"brep":"bracket.brep"}
```

Change one size without editing the file: `jig build examples/parts/motor-bracket.yaml --set plate_t=5`.

Measure it (mass at PETG's density, 1.27 g/cm³, and its holes):

```bash
jig measure examples/parts/motor-bracket.yaml --holes --density 1.27
```

```
{"ok":true,...,"volume_mm3":8946.301,"bbox_mm":{"min":[-28.0,-20.0,0.0],"max":[28.0,20.0,24.0],
 "size":[56.0,40.0,24.0]},"faces":41,...,"mass_g":11.3618,...,
 "holes":[{"id":"H1","center_mm":[-16.0,-8.0,2.0],...,"diameter_mm":4.4,"depth_mm":4.0,"through":true},
 {"id":"H2",...}, ...]}
```

Pictures of it, including a drawing with every hole labelled H1, H2, ...:

```bash
jig render bracket.brep --views iso drawing --out bracket-pictures
```

![The motor bracket](img/motor-bracket.png)

### A brief is the contract

A **brief** says, before anything is built, what "done" means, as numbers: sizes, holes that
must line up with the robot's holes, clearances through motion, loads with a safety factor, bed
fit. The example `examples/briefs/rail-sensor-mount/` is written against the test robot: a
sensor bracket, a sensor plate and a cover strip on the drive rails. Its `brief.md` is for
people; its `brief.json` is what Jig checks. [Designing a part](designing-a-part.md) explains
both.

Check that the brief is complete, then approve ("freeze") it. Jig will not check or build a
brief nobody approved.

```bash
jig brief validate examples/briefs/rail-sensor-mount/brief.json
jig brief freeze examples/briefs/rail-sensor-mount/brief.json --by user
```

```
{"ok":true,"brief":"Rail sensor mount","parts":["sensor-bracket","sensor-plate","rail-cover-strip"],
 "requirements":18,"interfaces":1,"by_stage":{"part":13,"fit":4,"physics":1},"unknown_kinds":[]}
{"ok":true,"brief":"examples/briefs/rail-sensor-mount/brief.json","version":1,"sha256":"a9cdfb37...","changed":true}
```

Now run every check: the parts against the brief, then the fit on the robot (clashes, clearances
through the lift's travel, hole alignment, screwdriver access, the robot's style), then the
physics.

```bash
jig check examples/briefs/rail-sensor-mount/brief.json --parts examples/briefs/rail-sensor-mount/parts --snapshot robot/snapshot --pictures
```

```
{"ok":false,...,"status":"fail","stages":{"part":{"status":"pass","counts":{"pass":13,"fail":0,...}},
 "fit":{"status":"fail","counts":{"pass":6,"fail":2,...}},"physics":{"status":"not_run",
 "reason":"the fit stage failed"}},
 "failures":[{"id":"style:sensor-plate","stage":"fit","message":"style:sensor-plate: Sensor plate has a 3.00 mm
 wall, thinner than any printed part on the robot (3.50 mm; median 13.50). Fix it, or the planner lists it in
 style.accepted with a reason."}, {"id":"style:rail-cover-strip",...}], ...,"time_s":14.83}
```

That is a real failure, and a useful one: the faulty test robot's printed parts are all at least
3.5 mm thick, so a 3 mm plate does not match how this robot is built. The physics stage did not
run, because a stage only runs when the one before passes. In a real session the planner would
either thicken the plate or write down why 3 mm is fine.

The example was written for the test robot's clean twin (the same robot without the planted
faults). Against that one, everything passes:

```bash
jig testrobot make clean-robot --clean
jig check examples/briefs/rail-sensor-mount/brief.json --parts examples/briefs/rail-sensor-mount/parts --snapshot clean-robot/snapshot --pictures --run-dir run-clean
```

```
{"ok":true,...,"status":"pass","stages":{"part":{"status":"pass","counts":{"pass":13,...}},
 "fit":{"status":"pass","counts":{"pass":8,...}},"physics":{"status":"pass","counts":{"pass":1,...}}},
 ...,"tightest":{"id":"R6","value":1091.1788,"limit":1000.0,"unit":"mm2","what":"bed contact area",
 "margin_ratio":0.0912,"stage":"part"},...,
 "pictures":["run-clean/pictures/sensor-bracket_drawing.png", ..., "run-clean/pictures/placed-in-place.png",
 "run-clean/pictures/placed-sheet.png","run-clean/pictures/closeup-margin.png"],"time_s":16.6}
```

`tightest` is the closest call (the whole list is in `run-clean/summary.json`): the bracket sits on
the bed with 1,091 mm² against the 1,000 mm² the brief asked for, a 9 % margin. Running the same command again changes nothing, so
every check is reused and it takes 0.02 s.

![The three new parts in place on the clean test robot](img/parts-in-place.png)

![The sensor bracket's drawing, holes labelled as in the checks](img/bracket-drawing.png)

## 6. Use it from Claude Code

Everything above is what Claude does for you in a session, through the engine's MCP server
(`jig mcp`), which keeps the geometry kernel loaded so a rebuild takes well under a second.

> Installing the plugin was run once, on 2026-12-16, on the Mac above with an empty Claude Code
> configuration (`bench/rehearsal/clean-install.md`), using the `claude plugin` form of the commands
> in step 2. A whole design session in that clean setup has not been run.

1. Install Claude Code: `curl -fsSL https://claude.ai/install.sh | bash` on macOS and Linux, or
   `irm https://claude.ai/install.ps1 | iex` in PowerShell on Windows. You need a Claude Pro,
   Max, Team or Enterprise account. Check with `claude --version`.
2. In Claude Code, add the Jig marketplace and install the plugin:

   ```text
   /plugin marketplace add amrbhimani/Jig
   /plugin install jig@jig
   ```

3. Ask, for example, "audit the test robot in robot/snapshot and show me the worst clash".

The plugin starts the engine with `uvx`, so uv and git must be installed (step 1).

**Do step 2 before you start Claude Code with the plugin.** Claude Code waits 30 seconds for a server
to start. A first start with nothing downloaded took 25 seconds on the test Mac, so on a slower
connection it can run out of time. After step 2 it took 3 seconds, because uv keeps what it downloaded.
If Jig's tools are missing, see
[the plugin's engine does not start](troubleshooting.md#the-plugins-engine-does-not-start-in-claude-code).

**Check that it can build**, not only that it starts: ask Claude to "run the Jig doctor, then build a
part". Jig's tools are listed even when the geometry kernel cannot load, so a list of tools proves
nothing.

## Check your setup

The doctor checks Python, the kernel, memory, the MCP server and your team config, and prints
one JSON line with a `fix` for anything that is not `ok`:

```bash
jig doctor
```

```
{"ok":true,"checks":[{"check":"system","status":"ok","detail":"Darwin 25.5.0 (arm64)"},
 {"check":"engine","status":"ok","detail":"jig 0.1.0, given with --engine-python",...},
 {"check":"kernel","status":"warn","detail":"build123d imports in 44.94 s; a 10 mm cube measures 1000.0 mm3",
  "fix":"The first import after installing is slow (files being checked and compiled); run this again. ..."},
 {"check":"mcp","status":"ok","detail":"MCP server 'jig' starts and lists 47 tools (1.3 s)",...},
 ...,
 {"check":"team config","status":"warn","detail":"no jig-team.json in this folder or above it",
  "fix":"Fine for trying Jig on the test robot. For your own robot, ..."}]}
```

That was the first run after installing: the kernel's first import is slow once. Run it again and
the kernel line says `ok` in a few seconds. If you have the repository, `uv run --python
3.12 scripts/jig_doctor.py` prints the same checks as text, one per line, and works even when the engine
does not install:

```
[ok  ] system: Darwin 25.5.0 (arm64)
[ok  ] uv: uv 0.12.21 (Homebrew 2026-09-29 aarch64-apple-darwin)
[ok  ] engine: jig 0.1.0, this interpreter imports jig
[ok  ] python: Python 3.12.13 (arm64)
[ok  ] kernel: build123d imports in 4.47 s; a 10 mm cube measures 1000.0 mm3
[ok  ] mcp: MCP server 'jig' starts and lists 47 tools (2.3 s)
[ok  ] memory: 17.2 GB total, about 2.8 GB free now
[ok  ] disk: 72.2 GB free where you are
[warn] team config: no jig-team.json in this folder or above it
       fix: Fine for trying Jig on the test robot. For your own robot, run Claude Code from your team's
       folder and let Jig set it up (docs/guide/your-robot.md).

Jig is ready. (1 warning)
```

## Next

- [Your robot](your-robot.md): set up your team config, import your own robot from Fusion and keep
  it current.
- [Designing a part](designing-a-part.md): the conversation, the brief and the checks, printing,
  and [sending a part to Fusion](designing-a-part.md#6-sending-it-to-fusion). Sending needs your
  team config: without it, `jig fusion-script` stops with `no_team_config` and says what to write.
- [Commands](commands.md), [troubleshooting](troubleshooting.md), [limits](limits.md).
