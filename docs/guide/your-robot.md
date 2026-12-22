# Your robot

How Jig gets your team's robot out of Autodesk Fusion, what it promises about your files, and how
to keep its copy of the robot current.

> **Where the Fusion steps were run.** Not by this guide's author, but by the people building Jig:
> the plugin's import command ran end to end on the 100-part test robot in Fusion
> (`bench/rehearsal/fusion-runs.md`), and the import has run on one team's real robot (365 parts,
> read-only; nothing from it is in the repository). No team has run them yet. The
> commands that do not need Fusion (`jig snapshot info`, `jig snapshot verify`, the doctor) were
> run on the test robot, and their output is shown.

## What you need

- Autodesk Fusion with your robot, and the Fusion MCP connected to Claude Code (Autodesk's
  [Fusion MCP overview](https://help.autodesk.com/cloudhelp/ENU/Fusion-MCP/files/FMCP-OVERVIEW.htm)
  explains how).
- Jig installed ([getting started](getting-started.md)) and the Jig plugin in Claude Code.
- A folder for your team's Jig files, for example your team's robot or notebook repository.
  Run Claude Code from there.

## The team config: `jig-team.json`

One file holds everything that differs between teams, so nothing about your team is built into
Jig. It sits at the top of the folder you run Claude Code from. The first time you use Jig on your
own robot, Claude asks you the questions and writes it for you; you can also copy this example and
edit it. It holds no passwords or secrets; commit it to your team's repository so everyone uses the
same values.

```json
{
  "jig_team_version": 2,
  "team": "FTC 00000 Example Robotics",
  "fusion": {
    "project": "RobotCAD",
    "work_folder": "assemblies/Jig",
    "work_subfolders": ["parts", "reference", "tests"],
    "robot_copy": "assemblies/Jig/robot copy",
    "robot_originals": ["competition/robot", "assemblies/robot wip"],
    "never_edit": ["competition", "subassemblies"]
  },
  "jig": {
    "snapshot": "robots/competition/snapshot",
    "robot_document": "competition/robot",
    "briefs_dir": "jig/briefs",
    "floor_mm": 3.0,
    "preferred_mm": 5.0
  },
  "printer": {"name": "Bambu Lab X1 Carbon", "bed_mm": [256, 256, 256], "nozzle_mm": 0.4,
              "slicer": "Bambu Studio", "print_rates_mm3_s": {}},
  "print_settings": {"infill_percent": 40, "wall_count": 4, "layer_height_mm": 0.2},
  "materials": {"default": "PETG", "available": ["PETG", "PLA", "TPU 95A"],
                "engine_names": {"PETG": "bambu_petg_basic", "PLA": "bambu_pla_basic",
                                 "TPU 95A": "bambu_tpu_95a"}},
  "fits_mm": {"source": "not yet tested: print the fit coupon and fill these in"},
  "agents": {"builder": {"model": "sonnet", "effort": "medium"}, "fit_checker": {"model": "sonnet"},
             "physics_checker": {"model": "haiku"}, "reviewer": {"model": "fable"},
             "token_budget_per_run": 250000},
  "export_folder": "prints",
  "lessons_log": "jig-lessons.md",
  "robot_notes": []
}
```

The parts that matter most:

| Key | What to put | Why |
|---|---|---|
| `fusion.project` | Your Fusion project's name, exactly as Fusion shows it | Every Fusion lookup starts there |
| `fusion.work_folder` | The one folder where Jig may create documents, such as `assemblies/Jig` | Everything else in the project is read-only to Jig |
| `fusion.robot_originals` | Your full-robot documents | Never edited; Jig checks their latest version before each job |
| `fusion.robot_copy` | A copy of the robot inside the work folder | New parts are placed here, never in your originals |
| `fusion.never_edit` | Folders nobody but your team may touch | Added to what Jig refuses to write |
| `jig.snapshot` | Where the imported robot lives on this computer | The audit and the checks read it |
| `printer.bed_mm` | Your printer's build volume from the maker's spec sheet | Bed-fit checks |
| `materials.engine_names` | Your material names mapped to the engine's | Strength numbers in the physics checks |
| `fits_mm` | Sizes that fit on *your* printer, from a printed fit coupon | Hole and bore sizes; untested values are reported as untested |

The full list of keys and what reads each is in the plugin's `ftc-cad` skill,
`references/team-config.md`.

**If your repository is public, add the snapshot folder to `.gitignore`.** The snapshot is your
robot. The doctor warns when it is not ignored.

### Where Jig writes in Fusion

Sending a part to Fusion (`jig fusion-script`, `/jig:send-to-fusion`) reads the `fusion` section
of `jig-team.json`: the new document goes into one of `work_subfolders` inside `work_folder`, and
the script refuses anything on `never_edit` or in `robot_originals`. Run on 2026-12-20 with the
plugin's example team file (`plugin/skills/ftc-cad/references/jig-team.example.json`) and a copy
of the motor bracket next to it:

```
$ jig fusion-script parts/motor-bracket.yaml -o out/bracket.py
{"ok":true,"script":"out/bracket.py","document":"Jig - Motor bracket - 13769330",
 "record":"out/bracket.export.json","folder":"parts",
 "target":"team","config":{"decided_by":".../jig-team.json","why":"jig-team.json's work folder",...},
 "features":11,"fallback_from":null,"fallback_step":null,
 "native":{"part":"Motor bracket","bodies":1,"volume_mm3":8946.301,...}}

$ jig fusion-script parts/motor-bracket.yaml -o out/b2.py --folder prints
{"ok":false,"error":{"code":"bad_folder","message":"folder 'prints' is not one of the work subfolders (parts, reference, tests)"}}
```

The script carries only the paths of your config files, not your project's names, and checks the
project, folder and document again inside Fusion before it creates anything. `config.decided_by`
in the reply names the file that decided where it writes.

**Importing needs only `jig-team.json`.** Reading the robot writes nothing in Fusion, so it needs
no write target: imported robots go into `robots/` next to `jig-team.json`, and the document list
(`jig fusion-candidates-script`) reads the project `jig-team.json` names on the hub you have open.

People developing Jig also keep a second file, `jig-local.json`, which names a sandbox:

```json
{"fusion": {"sandbox_hub": "<a hub Jig may write in>", "sandbox_project": "<a project in it>",
            "sandbox_folders": ["parts", "export-checks"],
            "team_hub_read_only": "<your team's hub>", "team_project_read_only": "<your robot project>"}}
```

Be careful: **when `jig-local.json` names a `sandbox_project`, every Fusion write goes to that
sandbox instead of your team's work folder**, and imports go into `robots/` next to it. A team
does not need it. The engine looks for both files upward from your current folder *and* from the
part file's folder. Keep `jig-local.json` out of git (it names your hubs).

## What Jig promises about your Fusion files

These rules are always on. The plugin's safety hooks enforce the ones marked with a star, so they
hold even if a model makes a mistake.

- **Jig never edits, saves or closes your own documents, or a linked component in place.** It
  writes only *new* documents, only in the work folder, and (when you ask) places parts in the
  robot copy. (*)
- **Every Fusion script first checks which document is open**, and refuses to run on any other.
  Import scripts run read-only. (*)
- **One Fusion script at a time**, and only from the main conversation, never from a helper agent. (*)
- **It asks before any Fusion read or write you have not already approved** in the conversation,
  and never saves without your approval. (*)
- **Your robot stays on your computer.** Nothing from your team's files is sent to an outside
  service by the engine. (The conversation itself goes to Claude, as any Claude Code session does.)

What it does *not* promise: that a part it made is right on the real robot. The checks are only as
good as the CAD; see [limits](limits.md).

**The whole import is read-only.** Fusion's STEP export leaves out hidden parts, so the import
writes each hidden part as a triangle mesh instead, within 0.02 mm of its surface. Clearances
against a hidden part are good to that 0.02 mm, but it has no exact holes or faces, and
`jig snapshot verify` lists it as approximate. (An older exact pass, `--hidden-pass`, changes the
document, so it runs only on a document inside the Jig work folder, such as the robot copy, and
refuses your team's own documents in Fusion before it changes anything.)

## Importing the robot from Fusion

In Claude Code, run the plugin's import command, `/jig:import-robot`, and answer its questions. It
does the steps below. The engine commands are shown so you know what happens; you do not need to
type them.

1. **Which robot is current.** Jig lists your robot documents and their latest versions (the
   newest save is not always the competition robot) and asks you to confirm one.
2. **Write the import script** for that document:

   ```bash
   jig fusion-import-script --doc-name "<robot document>" -o import.py
   ```

   The import goes into `robots/<document name>/`, next to `jig-team.json`.
3. **Run it read-only** through the Fusion MCP, again and again until its `JIG_IMPORT` line says
   `remaining 0`. Each run exports parts for up to 40 seconds and then stops, because the Fusion
   MCP gives up after about a minute; the next run carries on.
4. **Prepare and check** the snapshot:

   ```bash
   jig snapshot prepare robots/<name>
   jig snapshot verify robots/<name> --source both
   ```

   `verify` compares every part's volume, bounding box and face count with Fusion's own numbers.
   A mismatch fails that part, by name. Two kernels measure the same solid a little differently:
   a part whose volume is between 0.01 % and 0.1 % off Fusion's is listed under
   `kernel_difference`, not as a mismatch (decision 012). More than 0.1 % is a mismatch.

On the test robot in Fusion, steps 2 to 4 took 17 to 20 seconds in all (decision 007).

### Field tiles are not your robot

If your robot document has floor tiles or other field parts in it, they must not count towards the
robot's size or mass. `jig snapshot prepare` proposes which parts are the field, and says why: a
grounded part whose name says "field" or "tile", or a grounded part much wider than the starting-size
limit. Claude names them to you and asks once. To set them yourself:

```bash
jig snapshot field robots/<name>
jig snapshot field robots/<name> --add "Field Tile (24 in)"
jig snapshot field robots/<name> --remove "Field Tile (24 in):1"
```

The first command lists what is marked. A name without its `:1` covers every copy of that part. Your
choice is kept in `team.json`, so a re-import keeps it and Jig does not propose again. The audit
says in one line which parts it left out.

### What a good snapshot looks like

These two commands were run on the test robot:

```bash
jig snapshot info robot/snapshot
```

```
{"ok":true,"robot":"jig-test-robot","stage":"ready",...,"documents":[{"name":"jig-test-robot","version":42,
 "saved_at":"2026-12-01T10:00:00Z","root":true},{"name":"Turret","version":7,...,"root":false}],
 "counts":{"components":44,"components_with_geometry":35,...,"occurrences":100,"occurrences_with_geometry":91,
 "hidden_occurrences":2,"linked_components":9,"bodies":36,"joints":22,"rigid_groups":6,...},
 "joints":[{"name":"Drive FR","type":"revolute","rotation_deg":[0.0,0.0,360.0],"moves":1}, ...]}
```

```bash
jig snapshot verify robot/snapshot
```

```
{"ok":true,"checked":35,"mismatch_count":0,"mismatches":[],"unchecked":[],"approximate":[],...,
 "tolerances":{"volume_rel_ratio":0.0001,...,"volume_abs_mm3":0.001,"bbox_mm":0.01,"com_mm":0.01,"face_count":0}}
```

Check in `info` that the document and version are the ones you meant, that hidden parts are
counted (`hidden_occurrences`), and that the joints you expect are there with limits. Joints with
no limits and parts at Fusion's default material show up in the audit.

### Bought parts against the vendor's numbers

A vendor part modelled at the wrong size gives wrong clearances everywhere it sits. Jig carries the
published sizes of the goBILDA and REV parts the plugin's `ftc-parts` skill documents (132 part
numbers, each number with the vendor page it came from), and compares every component whose name
holds a part number with them:

```bash
jig parts check robot/snapshot
```

```
{"ok":true,"status":"fail","counts":{"mismatch":1,"unknown":0,"pass":12,"no_part_number":22,"drawn_in_pieces":0},
 "tolerance":{"length_mm":0.5,"mass_fraction":0.15,"pitch_mm":0.3},"holes_checked":false,
 "results":[{"component":"pulley-htd-16t-rex","part_number":"3417-4008-0016","status":"mismatch",
 "checks":[{"what":"size","dim":"flange_od_mm","published_mm":28.0,"modelled_mm":24.0,"diff_mm":-4.0,
 "tolerance_mm":0.5,"ok":false,"axes":2,"source":"3417 16T REX pulley, schematic","url":"https://www.gobilda.com/..."},...]},...]}
```

That mismatch is planted: the faulty test robot draws its 16-tooth pulley 24 mm across, without
its flanges, and goBILDA publishes a 28 mm flange. The clean robot passes. `jig audit` runs the same
check and reports a mismatch as a warning. A part number the library does not have, or one it knows only by family
(a channel length no vendor page lists), is an **unknown**, never a pass. `--holes` also counts and
spaces the bores of goBILDA channels (slower: it loads the exact shapes). `jig parts lookup
1120-0015-0384` prints one part's published sizes with their sources.

What the import cannot see yet: contact sets, motion links (gear ratios between joints), joint
drive relationships, surface and mesh bodies, sketches and parameters (decision 007). Bodies in the
root component of an assembly are left out and reported; a document that is a single part, with no
components, imports as one part.

## Keeping the snapshot current

The snapshot is a copy. When the robot changes in Fusion, re-import it, or Jig will reason about
the old robot.

- **Re-import only what changed.** Pass the earlier import, and parts whose document version or
  numbers are unchanged are copied instead of exported (9.8 s on the test robot after one part
  changed):

  ```bash
  jig fusion-import-script --doc-name "<robot document>" --previous robots/<name> -o import.py
  ```

  The new import keeps what the team said about the robot: `team.json` (named poses, parts that
  differ from the real robot, field parts) is copied from the earlier import.
- **See what changed** between two imports: `jig fusion-import-changes robots/<old> robots/<new>`.
  Documents are matched by Fusion's own id, so one you renamed is listed as `renamed`, not as a new
  robot.
- **Then re-run the audit, on what changed only.** Claude does this after `/jig:import-robot`:

  ```bash
  jig audit robots/<new> --since robots/<old>
  ```

  It reruns the checks on the parts that changed and everything near them, carries the other
  findings over (marked `carried_over`), and gives the same report a full audit would. It runs a
  full audit instead, and says why, when the settings, the team file or the rigid groups changed.

  On a small robot this can be much quicker than a full audit. On a large one, where most parts are
  connected, it takes nearly as long ([limits](limits.md)).
- **The doctor tells you the snapshot's age** and warns after two weeks:

  ```
  [ok  ] team config: .../jig-team.json (format 2)
  [ok  ] snapshot: robot/snapshot: imported 1 days ago
  [warn] snapshot privacy: the snapshot folder is inside a git repository and not ignored
         fix: If the repository is public, add the snapshot folder to .gitignore: it holds your robot.
  ```

  (Run on a folder with the example team config pointing at the test robot.)

Team notes (a "notes" file next to the snapshot) are read by the audit and checked against the
CAD: a note that says the transfer channel is 146 mm wide when the CAD says 88 mm comes back as
an unknown asking which is the real robot.
