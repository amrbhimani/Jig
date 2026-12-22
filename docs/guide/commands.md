# Command reference

Every `jig` command and its options, taken from the command line's own help. Do not edit this
file by hand: it is written by `scripts/gen_commands.py`, and CI fails when it is out of date.
To refresh it, from `engine/`:

```bash
uv run python ../scripts/gen_commands.py
```

Every command prints one line of JSON. `"ok": true` means it worked; on a problem you get
`"ok": false` and an `error` with a `code`, a `message` and often a `fix` (see
[troubleshooting](troubleshooting.md)). Lengths are in mm, angles in degrees, masses in grams.
The same commands are tools of the MCP server (`jig mcp`), which is how Claude Code calls them.

## Contents

- [`jig audit`](#jig-audit): audit a robot snapshot (clashes, motion, clearance, modelling, drivetrain, rules, mass, parts, unknowns)
- [`jig doctor`](#jig-doctor): check that this computer can run Jig (Python, uv, kernel, memory, disk, MCP server, team config and snapshot) and say what to fix
- [`jig export`](#jig-export): write a .brep/.step part as STEP, STL, 3MF or BREP, then re-import it and compare volume and bounding box
- [`jig plate`](#jig-plate): lay parts out on a print bed, each in its print orientation, and write one 3MF (or STEP) for the plate
- [`jig fusion-script`](#jig-fusion-script): write a Fusion script that makes the part with a real timeline
- [`jig fusion-params`](#jig-fusion-params): write a Fusion script that changes user parameters in a made part
- [`jig fusion-compare`](#jig-fusion-compare): compare a Fusion self-check with the native build
- [`jig fusion-import-script`](#jig-fusion-import-script): write the Fusion script that imports the active robot document
- [`jig fusion-import-changes`](#jig-fusion-import-changes): what changed between two imports of the same robot (documents matched by Fusion id, so a rename is a rename)
- [`jig fusion-candidates-script`](#jig-fusion-candidates-script): write the read-only script that lists the team project's documents
- [`jig fusion-copy-script`](#jig-fusion-copy-script): write the Fusion script that copies the robot into a named copy (sandbox only)
- [`jig fusion-place-script`](#jig-fusion-place-script): write the Fusion script that places a brief's parts in a robot copy, with its self-check
- [`jig fusion-place-compare`](#jig-fusion-place-compare): compare a placement run's output with its expectation
- [`jig fusion-place-verify`](#jig-fusion-place-verify): check a fresh import of the copy holds the placed parts where the brief put them
- [`jig fusion-suite-scripts`](#jig-fusion-suite-scripts): write the export suite: every example, format-trial and brief part, with native expectations
- [`jig fusion-suite-score`](#jig-fusion-suite-score): score an export suite's Fusion results against the native builds
- [`jig mcp`](#jig-mcp): run the MCP server on stdio: every jig command as a tool, with the geometry kernel and build cache kept loaded
- [`jig measure`](#jig-measure): exact measurements: volume, box, mass, holes, wall, distance, sections
- [`jig build`](#jig-build): build a part file natively (volume, bounding box, faces, timings)
- [`jig parts`](#jig-parts): published dimensions of goBILDA and REV parts, and a check of a snapshot's bought parts against them
- [`jig physics`](#jig-physics): closed-form engineering calculations
- [`jig brief`](#jig-brief): brief contract: validate, show one part, freeze (approve), diff
- [`jig check`](#jig-check): run the verification stages for a frozen brief and its parts
- [`jig style`](#jig-style): the robot's style profile; with --part, how a new part differs
- [`jig render`](#jig-render): pictures of a part (shaded views, contact sheet, labelled line drawing) or of a robot snapshot at any pose
- [`jig snapshot`](#jig-snapshot): robot snapshot: info, verify, pose, poses, differs, field, tree, measure, prepare, bench
- [`jig testrobot`](#jig-testrobot): synthetic test robot with planted faults
- [`jig view`](#jig-view): write a self-contained HTML 3D viewer (read-only) for a part file or a robot snapshot

## `jig`

```text
usage: jig [-h] [--version]
           {audit,doctor,export,plate,fusion-script,fusion-params,fusion-compare,fusion-import-script,fusion-import-changes,fusion-candidates-script,fusion-copy-script,fusion-place-script,fusion-place-compare,fusion-place-verify,fusion-suite-scripts,fusion-suite-score,mcp,measure,build,parts,physics,brief,check,style,render,snapshot,testrobot,view}
           ...

Jig engine

positional arguments:
  {audit,doctor,export,plate,fusion-script,fusion-params,fusion-compare,fusion-import-script,fusion-import-changes,fusion-candidates-script,fusion-copy-script,fusion-place-script,fusion-place-compare,fusion-place-verify,fusion-suite-scripts,fusion-suite-score,mcp,measure,build,parts,physics,brief,check,style,render,snapshot,testrobot,view}
    audit               audit a robot snapshot (clashes, motion, clearance, modelling, drivetrain,
                        rules, mass, parts, unknowns)
    doctor              check that this computer can run Jig (Python, uv, kernel, memory, disk,
                        MCP server, team config and snapshot) and say what to fix
    export              write a .brep/.step part as STEP, STL, 3MF or BREP, then re-import it and
                        compare volume and bounding box
    plate               lay parts out on a print bed, each in its print orientation, and write one
                        3MF (or STEP) for the plate
    fusion-script       write a Fusion script that makes the part with a real timeline
    fusion-params       write a Fusion script that changes user parameters in a made part
    fusion-compare      compare a Fusion self-check with the native build
    fusion-import-script
                        write the Fusion script that imports the active robot document
    fusion-import-changes
                        what changed between two imports of the same robot (documents matched by
                        Fusion id, so a rename is a rename)
    fusion-candidates-script
                        write the read-only script that lists the team project's documents
    fusion-copy-script  write the Fusion script that copies the robot into a named copy (sandbox
                        only)
    fusion-place-script
                        write the Fusion script that places a brief's parts in a robot copy, with
                        its self-check
    fusion-place-compare
                        compare a placement run's output with its expectation
    fusion-place-verify
                        check a fresh import of the copy holds the placed parts where the brief
                        put them
    fusion-suite-scripts
                        write the export suite: every example, format-trial and brief part, with
                        native expectations
    fusion-suite-score  score an export suite's Fusion results against the native builds
    mcp                 run the MCP server on stdio: every jig command as a tool, with the
                        geometry kernel and build cache kept loaded
    measure             exact measurements: volume, box, mass, holes, wall, distance, sections
    build               build a part file natively (volume, bounding box, faces, timings)
    parts               published dimensions of goBILDA and REV parts, and a check of a snapshot's
                        bought parts against them
    physics             closed-form engineering calculations
    brief               brief contract: validate, show one part, freeze (approve), diff
    check               run the verification stages for a frozen brief and its parts
    style               the robot's style profile; with --part, how a new part differs
    render              pictures of a part (shaded views, contact sheet, labelled line drawing) or
                        of a robot snapshot at any pose
    snapshot            robot snapshot: info, verify, pose, poses, differs, field, tree, measure,
                        prepare, bench
    testrobot           synthetic test robot with planted faults
    view                write a self-contained HTML 3D viewer (read-only) for a part file or a
                        robot snapshot

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
```

## `jig audit`

Audit a robot snapshot (clashes, motion, clearance, modelling, drivetrain, rules, mass, parts, unknowns).

```text
usage: jig audit [-h] [--checks CHECKS] [--focus OCCURRENCE_ID] [--floor-mm FLOOR_MM]
                 [--preferred-mm PREFERRED_MM] [--pictures DIR] [--out OUT] [--rules RULES]
                 [--workers WORKERS] [--exact-cap-s SECONDS] [--motion-budget-s SECONDS]
                 [--deadline-s SECONDS] [--include-reference] [--since OLD]
                 target [target ...]

jig audit <snapshot-dir> [options] | jig audit score <report.json> <ground-truth.json>

positional arguments:
  target                snapshot folder, or: score REPORT GROUND_TRUTH

options:
  -h, --help            show this help message and exit
  --checks CHECKS       comma-separated: interference,modelling,motion,clearance,combined,drivetra
                        in,rules,mass,parts,unknowns
  --focus OCCURRENCE_ID
                        only findings involving this occurrence; a subassembly stands for every
                        part under it (repeat for more)
  --floor-mm FLOOR_MM   clearance floor for moving parts (default 3)
  --preferred-mm PREFERRED_MM
                        preferred clearance (default 5)
  --pictures DIR        write one picture per finding here
  --out OUT             full report path (default: audit-report.json beside the snapshot folder)
  --rules RULES         rules JSON file (default: FTC 2026-2027)
  --workers WORKERS     processes for exact geometry (default: from the machine)
  --exact-cap-s SECONDS
                        longest exact check of one part pair; a pair past it is an unknown, never
                        a pass (default 20; 0: no limit)
  --motion-budget-s SECONDS
                        CPU the motion sweeps may use per worker (the combined searches the same);
                        sweeps not run are unknowns (default 600, and with a deadline and workers
                        only the deadline; 0: no limit)
  --deadline-s SECONDS  wall-clock time for the whole audit; what is not measured by then is a
                        counted unknown, never a pass, and the reply says cut_off (default 3300,
                        55 minutes; 0: no limit)
  --include-reference   audit parts tagged 'reference' too
  --since OLD           rerun what changed since an earlier audit and everything connected to it
                        (on a large robot nearly all of it): the old snapshot folder (its audit-
                        report.json beside it) or the old report; the rest is carried over, marked
                        carried_over
```

## `jig doctor`

Check that this computer can run Jig (Python, uv, kernel, memory, disk, MCP server, team config and snapshot) and say what to fix.

```text
usage: jig doctor [-h] [--skip-mcp]

options:
  -h, --help  show this help message and exit
  --skip-mcp  do not start the MCP server to list its tools
```

## `jig export`

Write a .brep/.step part as STEP, STL, 3MF or BREP, then re-import it and compare volume and bounding box.

```text
usage: jig export [-h] --to {step,stl,3mf,brep} [-o OUTPUT] [--tolerance-mm TOLERANCE_MM]
                  [--name NAME]
                  file

positional arguments:
  file                  .brep or .step file

options:
  -h, --help            show this help message and exit
  --to {step,stl,3mf,brep}
                        output format
  -o OUTPUT, --output OUTPUT
                        output path (default: next to input)
  --tolerance-mm TOLERANCE_MM
                        mesh tolerance for STL and 3MF (default: 0.02% of the part size)
  --name NAME           body name (default: input name)
```

## `jig plate`

Lay parts out on a print bed, each in its print orientation, and write one 3MF (or STEP) for the plate.

```text
usage: jig plate [-h] --bed-mm MM [MM ...] [-o OUTPUT] [--spacing-mm SPACING_MM]
                 [--layer-mm LAYER_MM] [--infill-percent INFILL_PERCENT] [--walls WALLS]
                 [--material MATERIAL] [--rate-mm3-s RATE_MM3_S]
                 parts [parts ...]

positional arguments:
  parts                 .yaml part files (their print_orientation is used), .brep or .step files;
                        NAME=N after a file prints N copies

options:
  -h, --help            show this help message and exit
  --bed-mm MM [MM ...]  bed size x y [z] in mm, e.g. 256 256 256
  -o OUTPUT, --output OUTPUT
                        output .3mf or .step
  --spacing-mm SPACING_MM
                        gap between parts (mm)
  --layer-mm LAYER_MM   layer height for the print-time estimate (default 0.2)
  --infill-percent INFILL_PERCENT
                        slicer infill for the estimate (default 15)
  --walls WALLS         wall count for the estimate (default 3)
  --material MATERIAL   material for the estimate's print rate (PLA, PETG, ABS, ASA, PC, PA, TPU)
  --rate-mm3-s RATE_MM3_S
                        your printer's solid flow in mm3/s, instead of the material's rough rate
```

## `jig fusion-script`

Write a Fusion script that makes the part with a real timeline.

```text
usage: jig fusion-script [-h] -o OUTPUT [--set NAME=VALUE] [--folder FOLDER] [--doc-name DOC_NAME]
                         [--team-config TEAM_CONFIG] [--local-config LOCAL_CONFIG]
                         part

positional arguments:
  part                  part .yaml file

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        where to write the script (.py)
  --set NAME=VALUE      override a parameter
  --folder FOLDER       work subfolder to save the new document in (from jig-team.json; in the
                        sandbox one of its folders; default export-checks in the sandbox, else the
                        first subfolder)
  --doc-name DOC_NAME   name of the new Fusion document
  --team-config TEAM_CONFIG
                        path to jig-team.json (default: found in a parent folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json, which pins writes to the sandbox (default: found
                        in a parent folder)
```

## `jig fusion-params`

Write a Fusion script that changes user parameters in a made part.

```text
usage: jig fusion-params [-h] -o OUTPUT --set NAME=VALUE --doc-name DOC_NAME [--folder FOLDER]
                         [--team-config TEAM_CONFIG] [--local-config LOCAL_CONFIG]
                         part

positional arguments:
  part                  part .yaml file the document was made from

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        where to write the script (.py); the folder must exist
  --set NAME=VALUE      a parameter's new value
  --doc-name DOC_NAME   the document the export made
  --folder FOLDER       the work subfolder it is in
  --team-config TEAM_CONFIG
                        path to jig-team.json (default: found in a parent folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json, which pins writes to the sandbox (default: found
                        in a parent folder)
```

## `jig fusion-compare`

Compare a Fusion self-check with the native build.

```text
usage: jig fusion-compare [-h] [--set NAME=VALUE] [--record RECORD] part report

positional arguments:
  part              part .yaml file
  report            file holding the Fusion script's output

options:
  -h, --help        show this help message and exit
  --set NAME=VALUE  a parameter override the script was written with
  --record RECORD   the export record to put the saved document name in (default: <report
                    stem>.export.json beside the report, when there is one)
```

## `jig fusion-import-script`

Write the Fusion script that imports the active robot document.

```text
usage: jig fusion-import-script [-h] -o OUTPUT --doc-name DOC_NAME [--out OUT] [--project PROJECT]
                                [--folder FOLDER] [--previous PREVIOUS] [--budget-s BUDGET_S]
                                [--read-properties] [--hidden-parts {mesh,skip}]
                                [--mesh-deviation-mm MESH_DEVIATION_MM] [--hidden-pass]
                                [--team-config TEAM_CONFIG] [--local-config LOCAL_CONFIG]

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        where to write the script (.py)
  --doc-name DOC_NAME   the robot document's name; the script refuses any other active document
  --out OUT             import folder (default: robots/<doc name> next to jig-local.json, ignored
                        by git)
  --project PROJECT     also require the document to be in this project
  --folder FOLDER       also require the document to be in this folder of its project, e.g.
                        robot/assemblies (documents in different folders can share a name)
  --previous PREVIOUS   an earlier import of the same robot: unchanged parts are copied, not
                        exported
  --budget-s BUDGET_S   seconds of STEP export per run (default 40)
  --read-properties     also read part numbers and descriptions (about 1 s per part)
  --hidden-parts {mesh,skip}
                        hidden parts, which Fusion's STEP export leaves out: as triangle meshes
                        (default, read-only) or left out
  --mesh-deviation-mm MESH_DEVIATION_MM
                        how far a hidden part's mesh may lie from its surface
  --hidden-pass         only a document in the Jig work folder (the sandbox or the robot copy),
                        never a team's own document (refused in Fusion otherwise): hidden parts
                        exactly, by temporary copies; not read-only, ends in a deliberate rollback
                        error, never saves, and closes the document without saving
  --team-config TEAM_CONFIG
                        path to jig-team.json; on a team machine the default import folder is
                        robots/ beside it (default: found in a parent folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json; on a developer machine the default import folder
                        is robots/ beside it (default: found in a parent folder)
```

## `jig fusion-import-changes`

What changed between two imports of the same robot (documents matched by Fusion id, so a rename is a rename).

```text
usage: jig fusion-import-changes [-h] previous current

positional arguments:
  previous    the earlier import folder (holds fusion/scan.json)
  current     the newer import folder of the same robot

options:
  -h, --help  show this help message and exit
```

## `jig fusion-candidates-script`

Write the read-only script that lists the team project's documents.

```text
usage: jig fusion-candidates-script [-h] -o OUTPUT [--out OUT] [--budget-s BUDGET_S]
                                    [--team-config TEAM_CONFIG] [--local-config LOCAL_CONFIG]

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        where to write the script (.py); the folder must exist
  --out OUT             JSON to write (default: robots/candidates.json next to jig-local.json,
                        else jig-team.json)
  --budget-s BUDGET_S   seconds per run (default 38; one MCP call times out at about 60)
  --team-config TEAM_CONFIG
                        path to jig-team.json: on a team machine (no jig-local.json) the script
                        lists the project it names on the active hub (default: found in a parent
                        folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json: on a developer machine the script reads the team
                        hub it names and returns to the sandbox hub (default: found in a parent
                        folder)
```

## `jig fusion-copy-script`

Write the Fusion script that copies the robot into a named copy (sandbox only).

```text
usage: jig fusion-copy-script [-h] -o OUTPUT [--source SOURCE] --copy-name COPY_NAME
                              [--action {copy,open,close}] [--team-config TEAM_CONFIG]
                              [--local-config LOCAL_CONFIG]

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        where to write the script (.py); the folder must exist
  --source SOURCE       the robot document to copy (in the sandbox robot folder); required with
                        --action copy
  --copy-name COPY_NAME
                        name of the copy; must contain 'Jig copy'
  --action {copy,open,close}
                        copy (default); open or close the copy unchanged, the steps around a read-
                        only re-import
  --team-config TEAM_CONFIG
                        path to jig-team.json (default: found in a parent folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json, which pins writes to the sandbox (default: found
                        in a parent folder)
```

## `jig fusion-place-script`

Write the Fusion script that places a brief's parts in a robot copy, with its self-check.

```text
usage: jig fusion-place-script [-h] --snapshot SNAPSHOT -o OUTPUT [--copy-name COPY_NAME]
                               [--parts-folder PARTS_FOLDER] [--parts PARTS] [--doc ID=DOCUMENT]
                               [--exports EXPORTS] [--mode {place,check}] [--source-up SOURCE_UP]
                               [--neighbour-mm NEIGHBOUR_MM] [--motion-step MOTION_STEP]
                               [--no-audit] [--team-config TEAM_CONFIG]
                               [--local-config LOCAL_CONFIG]
                               brief

positional arguments:
  brief                 brief.json; its parts/ folder holds the part files

options:
  -h, --help            show this help message and exit
  --snapshot SNAPSHOT   snapshot of the robot copy (from `jig fusion-import-script`)
  -o OUTPUT, --output OUTPUT
                        script to write; the expectation goes beside it (.expect.json)
  --copy-name COPY_NAME
                        the robot copy document; the script refuses any other (sandbox: required,
                        must contain 'Jig copy'; team: default and only allowed value is jig-
                        team.json's fusion.robot_copy)
  --parts-folder PARTS_FOLDER
                        work subfolder holding the exported parts (default parts)
  --parts PARTS         comma-separated part ids (default: every placed part)
  --doc ID=DOCUMENT     the Fusion document a part was exported to (default: from the export
                        records, else the name `jig fusion-script` gives it)
  --exports EXPORTS     folder of the export records (<part>.export.json, written by `jig fusion-
                        script` and completed by `jig fusion-compare`; default: the folder of -o)
  --mode {place,check}  check: only the self-check on an already placed copy (rolled back, nothing
                        saved)
  --source-up SOURCE_UP
                        Fusion's up axis when the snapshot does not record it (+y for the Jig test
                        robot)
  --neighbour-mm NEIGHBOUR_MM
                        interference neighbours: within this distance (default 5)
  --motion-step MOTION_STEP
                        how far to move each mount's joint (default 90 deg or 10 mm)
  --no-audit            skip the jig.audit run on the same overlay
  --team-config TEAM_CONFIG
                        path to jig-team.json (default: found in a parent folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json, which pins writes to the sandbox (default: found
                        in a parent folder)
```

## `jig fusion-place-compare`

Compare a placement run's output with its expectation.

```text
usage: jig fusion-place-compare [-h] expect report

positional arguments:
  expect      the .expect.json written beside the script
  report      file holding the Fusion script's output

options:
  -h, --help  show this help message and exit
```

## `jig fusion-place-verify`

Check a fresh import of the copy holds the placed parts where the brief put them.

```text
usage: jig fusion-place-verify [-h] --snapshot SNAPSHOT expect

positional arguments:
  expect               the .expect.json written beside the placement script

options:
  -h, --help           show this help message and exit
  --snapshot SNAPSHOT  a fresh import of the robot copy after the placement
```

## `jig fusion-suite-scripts`

Write the export suite: every example, format-trial and brief part, with native expectations.

```text
usage: jig fusion-suite-scripts [-h] [--set {examples,format-trial,briefs,fusion-cases}]
                                [--part PART] [--tag TAG] [--folder FOLDER]
                                [--team-config TEAM_CONFIG] [--local-config LOCAL_CONFIG]
                                out

positional arguments:
  out                   suite folder (scripts/, results/, suite.json)

options:
  -h, --help            show this help message and exit
  --set {examples,format-trial,briefs,fusion-cases}
                        part sets (default all)
  --part PART           only these parts (id or file stem)
  --tag TAG             ends every document name (default today's date), so runs do not collide
  --folder FOLDER       subfolder for the documents (default the target's default)
  --team-config TEAM_CONFIG
                        path to jig-team.json (default: found in a parent folder)
  --local-config LOCAL_CONFIG
                        path to jig-local.json, which pins writes to the sandbox (default: found
                        in a parent folder)
```

## `jig fusion-suite-score`

Score an export suite's Fusion results against the native builds.

```text
usage: jig fusion-suite-score [-h] [--markdown MARKDOWN] suite

positional arguments:
  suite                the suite folder

options:
  -h, --help           show this help message and exit
  --markdown MARKDOWN  also write the table here
```

## `jig mcp`

Run the MCP server on stdio: every jig command as a tool, with the geometry kernel and build cache kept loaded.

```text
usage: jig mcp [-h] [--no-warm-up] [--max-features N] [--max-snapshots N]

options:
  -h, --help         show this help message and exit
  --no-warm-up       do not load the geometry kernel at start-up (first call pays about 3 s)
  --max-features N   feature results kept in the build cache (default 256)
  --max-snapshots N  robot snapshots kept loaded (default 2)
```

## `jig measure`

Exact measurements: volume, box, mass, holes, wall, distance, sections.

```text
usage: jig measure [-h] [--set NAME=VALUE] [--density G_PER_CM3] [--holes] [--min-wall]
                   [--wall-spacing MM] [--point X,Y,Z] [--distance FILE]
                   [--section z=5 | ox,oy,oz,nx,ny,nz]
                   file

positional arguments:
  file                  part .yaml (built natively), .step or .brep

options:
  -h, --help            show this help message and exit
  --set NAME=VALUE      override a part parameter
  --density G_PER_CM3   material density for mass properties
  --holes               list round holes
  --min-wall            thinnest wall (approximate, by rays)
  --wall-spacing MM     sample spacing for --min-wall
  --point X,Y,Z         is this point inside? (repeatable)
  --distance FILE       minimum distance to another part or shape file
  --section z=5 | ox,oy,oz,nx,ny,nz
                        section properties of a planar cut (repeatable)
```

## `jig build`

Build a part file natively (volume, bounding box, faces, timings).

```text
usage: jig build [-h] [--set NAME=VALUE] [--features] [--step PATH] [--brep PATH] part

positional arguments:
  part              part .yaml file

options:
  -h, --help        show this help message and exit
  --set NAME=VALUE  override a parameter (repeatable)
  --features        also list each feature's volume and faces
  --step PATH       write the result as STEP
  --brep PATH       write the result as BREP
```

## `jig parts`

Published dimensions of goBILDA and REV parts, and a check of a snapshot's bought parts against them.

```text
usage: jig parts [-h] {lookup,check} ...

positional arguments:
  {lookup,check}
    lookup        the published dimensions of a part number, each with its source
    check         compare every part-numbered component's size (and mass, where published) with
                  the library; unknown part numbers are reported, never passed

options:
  -h, --help      show this help message and exit
```

### `jig parts lookup`

The published dimensions of a part number, each with its source.

```text
usage: jig parts lookup [-h] part_number

positional arguments:
  part_number  a part number such as 1120-0015-0384 or REV-41-1300, or a name that contains one

options:
  -h, --help   show this help message and exit
```

### `jig parts check`

Compare every part-numbered component's size (and mass, where published) with the library; unknown part numbers are reported, never passed.

```text
usage: jig parts check [-h] [--holes] [--tolerance-mm TOLERANCE_MM]
                       [--mass-tolerance MASS_TOLERANCE] [--all]
                       snapshot

positional arguments:
  snapshot              snapshot folder

options:
  -h, --help            show this help message and exit
  --holes               also count and space the bores of channels (exact shapes; about 0.5 s per
                        channel)
  --tolerance-mm TOLERANCE_MM
                        size tolerance (default 0.5)
  --mass-tolerance MASS_TOLERANCE
                        mass tolerance as a fraction (default 0.15)
  --all                 list passing parts too (default: mismatches and unknowns only)
```

## `jig physics`

Closed-form engineering calculations.

```text
usage: jig physics [-h] {list,describe,run} ...

positional arguments:
  {list,describe,run}
    list               names and one-line descriptions
    describe           inputs of one calculation, with units
    run                run one calculation

options:
  -h, --help           show this help message and exit
```

### `jig physics list`

Names and one-line descriptions.

```text
usage: jig physics list [-h]

options:
  -h, --help  show this help message and exit
```

### `jig physics describe`

Inputs of one calculation, with units.

```text
usage: jig physics describe [-h] calc

positional arguments:
  calc        calculation name from `jig physics list`

options:
  -h, --help  show this help message and exit
```

### `jig physics run`

Run one calculation.

```text
usage: jig physics run [-h] [--json JSON] calc

positional arguments:
  calc         calculation name from `jig physics list`

options:
  -h, --help   show this help message and exit
  --json JSON  inputs as a JSON object
```

## `jig brief`

Brief contract: validate, show one part, freeze (approve), diff.

```text
usage: jig brief [-h] {validate,show,freeze,diff} ...

positional arguments:
  {validate,show,freeze,diff}
    validate            check a brief.json; every problem with where and how to fix it
    show                what the builder needs for one part: its spec, requirements, holes it
                        shares; compact
    freeze              record the user's approval: hash, keep a version, append to
                        <brief>.lock.json
    diff                what an edit changes and which checks it reruns

options:
  -h, --help            show this help message and exit
```

### `jig brief validate`

Check a brief.json; every problem with where and how to fix it.

```text
usage: jig brief validate [-h] brief

positional arguments:
  brief       the brief.json to check

options:
  -h, --help  show this help message and exit
```

### `jig brief show`

What the builder needs for one part: its spec, requirements, holes it shares; compact.

```text
usage: jig brief show [-h] --part PART [--stage {part,fit,physics,all}] brief

positional arguments:
  brief                 the brief.json

options:
  -h, --help            show this help message and exit
  --part PART           the part's id in the brief
  --stage {part,fit,physics,all}
                        requirements of this stage only (default part: what the part check
                        verifies; fit adds placement, motions, robot-frame holes, removed
                        occurrences and accepted risks); the others are counted
```

### `jig brief freeze`

Record the user's approval: hash, keep a version, append to <brief>.lock.json.

```text
usage: jig brief freeze [-h] --by BY [--on ON] [--note NOTE] brief

positional arguments:
  brief        the brief.json to approve (a frozen copy is kept beside it)

options:
  -h, --help   show this help message and exit
  --by BY      who approved (a role or handle, e.g. 'user')
  --on ON      approval date, YYYY-MM-DD (default today)
  --note NOTE  what this version changes, in a few words
```

### `jig brief diff`

What an edit changes and which checks it reruns.

```text
usage: jig brief diff [-h] brief [old]

positional arguments:
  brief       the new brief
  old         the old brief (default: the last approved version)

options:
  -h, --help  show this help message and exit
```

## `jig check`

Run the verification stages for a frozen brief and its parts.

```text
usage: jig check [-h] --parts PARTS [--snapshot SNAPSHOT] [--stage {part,fit,physics,all}]
                 [--part PART] [--run-dir RUN_DIR] [--tokens-used TOKENS_USED]
                 [--token-budget TOKEN_BUDGET] [--keep-going] [--pictures] [--workers WORKERS]
                 [--audit-deadline-s SECONDS] [--full]
                 brief

positional arguments:
  brief                 the approved brief.json

options:
  -h, --help            show this help message and exit
  --parts PARTS         folder with the part files named in the brief
  --snapshot SNAPSHOT   prepared robot snapshot folder (needed by the fit stage)
  --stage {part,fit,physics,all}
                        run this stage only (default all, in order)
  --part PART           with --stage part: only this part's own requirements, reading only its
                        file (for one builder of several working in parallel); results in
                        run/stage-part.<id>.json and summary.<id>.json
  --run-dir RUN_DIR     run folder (default: run/ next to the brief)
  --tokens-used TOKENS_USED
                        tokens spent since the last run (added to the run's running total in
                        state.json; not the total so far)
  --token-budget TOKEN_BUDGET
                        the whole run's budget: stop when the running total passes it
  --keep-going          run later stages even when an earlier one fails
  --pictures            also draw the picture set (stage 4)
  --workers WORKERS     parallel checks within a stage (default 4)
  --audit-deadline-s SECONDS
                        wall-clock deadline of the fit stage's audit, for each clearance
                        requirement (default the audit's, 3300; 0: no limit). What it does not
                        measure in time makes the clearance unknown, never a pass; a longer
                        deadline reruns it
  --full                print the whole summary (default: the short reply; the whole one is always
                        in run/summary.json)
```

## `jig style`

The robot's style profile; with --part, how a new part differs.

```text
usage: jig style [-h] [--part PART] [--material MATERIAL] [--placement PLACEMENT]
                 [--attach-to ATTACH_TO]
                 snapshot

positional arguments:
  snapshot              prepared robot snapshot folder

options:
  -h, --help            show this help message and exit
  --part PART           a built part (.brep/.step) to compare
  --material MATERIAL   the new part's material, to compare with the robot's printed parts
  --placement PLACEMENT
                        4x4 row-major matrix as JSON (part frame to robot frame)
  --attach-to ATTACH_TO
                        occurrence the part mounts on
```

## `jig render`

Pictures of a part (shaded views, contact sheet, labelled line drawing) or of a robot snapshot at any pose.

```text
usage: jig render [-h] [--snapshot DIR] [--pose JOINT=VALUE [JOINT=VALUE ...]]
                  [--focus NAME [NAME ...]] [--near X,Y,Z,RADIUS] [--show-hidden]
                  [--color-by {subsystem,material}] [--strip JOINT] [--strip-values V [V ...]]
                  [--views VIEW [VIEW ...]] [--out OUT] [--size SIZE] [--name NAME]
                  [file]

positional arguments:
  file                  .brep, .step or .stl file

options:
  -h, --help            show this help message and exit
  --snapshot DIR        draw a robot snapshot instead of a file
  --pose JOINT=VALUE [JOINT=VALUE ...]
                        joint values (mm or deg), e.g. Lift=100 Turret=90
  --focus NAME [NAME ...]
                        occurrence ids or names (a subsystem name selects all inside it): drawn in
                        colour among the ghosted robot
  --near X,Y,Z,RADIUS   only the parts near a point (mm)
  --show-hidden         draw parts hidden in the CAD's saved view (hatched)
  --color-by {subsystem,material}
                        colour parts by subsystem or material, with a legend
  --strip JOINT         pose strip: the same view at several values of this joint
  --strip-values V [V ...]
                        joint values for the strip (default: 5 across its limits)
  --views VIEW [VIEW ...]
                        any of iso, front, top, right, back, left, bottom, sheet, drawing (default
                        for a file: iso front top right sheet; for a snapshot: iso front top
                        sheet)
  --out OUT             output folder (default: renders)
  --size SIZE           picture size in px
  --name NAME           file name prefix (default: input name)
```

## `jig snapshot`

Robot snapshot: info, verify, pose, poses, differs, field, tree, measure, prepare, bench.

```text
usage: jig snapshot [-h] {info,verify,pose,poses,differs,field,tree,measure,bench,prepare} ...

positional arguments:
  {info,verify,pose,poses,differs,field,tree,measure,bench,prepare}
    info                counts, joints, unknowns and sizes
    verify              recompute volume, bounding box and face count; list disagreements
    pose                move joints (or set a named pose); print placements that changed
    poses               named poses stored with the snapshot (starting, deployed): list, set,
                        remove
    differs             mark a part as different from the real robot (or --clear), or list the
                        marked parts
    field               field components (floor tiles: not the robot): list, --add, --remove,
                        --propose
    tree                the kinematic roots and the joint tree forward kinematics walks
    measure             measure the robot for a brief: find, joints, box, axes, planes, distance,
                        near (robot frame, mm)
    bench               load time, sizes, peak memory, STEP vs BREP read times
    prepare             build the BREP cache, meshes and links for a raw snapshot

options:
  -h, --help            show this help message and exit
```

### `jig snapshot info`

Counts, joints, unknowns and sizes.

```text
usage: jig snapshot info [-h] dir

positional arguments:
  dir         robot snapshot folder (the one holding manifest.json)

options:
  -h, --help  show this help message and exit
```

### `jig snapshot verify`

Recompute volume, bounding box and face count; list disagreements.

```text
usage: jig snapshot verify [-h] [--source {brep,step,both}] dir

positional arguments:
  dir                   robot snapshot folder (the one holding manifest.json)

options:
  -h, --help            show this help message and exit
  --source {brep,step,both}
                        geometry to recompute from (default brep, the cache)
```

### `jig snapshot pose`

Move joints (or set a named pose); print placements that changed.

```text
usage: jig snapshot pose [-h] [--joint NAME=VALUE] [--name NAME] dir

positional arguments:
  dir                 robot snapshot folder (the one holding manifest.json)

options:
  -h, --help          show this help message and exit
  --joint NAME=VALUE  joint value (deg or mm); NAME.DOF=VALUE for multi-dof joints
  --name NAME         start from this named pose (team.json); --joint values go on top
```

### `jig snapshot poses`

Named poses stored with the snapshot (starting, deployed): list, set, remove.

```text
usage: jig snapshot poses [-h] [--kind {starting,deployed,other}] [--description DESCRIPTION]
                          dir [{list,set,remove}] [name] [JOINT=VALUE ...]

positional arguments:
  dir                   robot snapshot folder (the one holding manifest.json)
  {list,set,remove}     list (default), set NAME J=v ..., or remove NAME
  name                  pose name (set, remove)
  JOINT=VALUE           joint values for set (deg or mm); JOINT.DOF=VALUE for multi-dof joints

options:
  -h, --help            show this help message and exit
  --kind {starting,deployed,other}
                        starting: the audit measures the starting size here
  --description DESCRIPTION
                        what the pose is, in the team's words
```

### `jig snapshot differs`

Mark a part as different from the real robot (or --clear), or list the marked parts.

```text
usage: jig snapshot differs [-h] [--reason REASON] [--by BY] [--date DATE] [--clear]
                            dir [occurrence]

positional arguments:
  dir              robot snapshot folder (the one holding manifest.json)
  occurrence       occurrence id; leave out to list

options:
  -h, --help       show this help message and exit
  --reason REASON  how the real part differs, in the team's words
  --by BY          who says so
  --date DATE      when (ISO date)
  --clear          remove the mark
```

### `jig snapshot field`

Field components (floor tiles: not the robot): list, --add, --remove, --propose.

```text
usage: jig snapshot field [-h] [--add NAME|ID] [--remove NAME|ID] [--propose] dir

positional arguments:
  dir               robot snapshot folder (the one holding manifest.json)

options:
  -h, --help        show this help message and exit
  --add NAME|ID     mark as field: an occurrence id, a name, or a base name (every instance); its
                    children follow
  --remove NAME|ID  mark as robot again (also a part tagged or proposed as field)
  --propose         list what the proposal rules would add, changing nothing
```

### `jig snapshot tree`

The kinematic roots and the joint tree forward kinematics walks.

```text
usage: jig snapshot tree [-h] dir

positional arguments:
  dir         robot snapshot folder (the one holding manifest.json)

options:
  -h, --help  show this help message and exit
```

### `jig snapshot measure`

Measure the robot for a brief: find, joints, box, axes, planes, distance, near (robot frame, mm).

```text
usage: jig snapshot measure [-h] [--joint NAME=VALUE] [--name NAME] [--normal {x,y,z,any}]
                            dir {find,joints,box,axes,planes,distance,near} [args ...]

positional arguments:
  dir                   robot snapshot folder (the one holding manifest.json)
  {find,joints,box,axes,planes,distance,near}
                        find TEXT | joints | box OCC | axes OCC | planes OCC | distance A B | near
                        OCC MM
  args                  OCC is an occurrence id or text matching exactly one occurrence

options:
  -h, --help            show this help message and exit
  --joint NAME=VALUE    measure in this pose (absolute joint values)
  --name NAME           measure in this named pose (team.json); --joint values go on top
  --normal {x,y,z,any}  planes: only faces facing along this axis
```

### `jig snapshot bench`

Load time, sizes, peak memory, STEP vs BREP read times.

```text
usage: jig snapshot bench [-h] [--no-formats] dir

positional arguments:
  dir           robot snapshot folder (the one holding manifest.json)

options:
  -h, --help    show this help message and exit
  --no-formats  skip the STEP/BREP format comparison
```

### `jig snapshot prepare`

Build the BREP cache, meshes and links for a raw snapshot.

```text
usage: jig snapshot prepare [-h] dir

positional arguments:
  dir         robot snapshot folder (the one holding manifest.json)

options:
  -h, --help  show this help message and exit
```

## `jig testrobot`

Synthetic test robot with planted faults.

```text
usage: jig testrobot [-h] {make,faults,fusion-scripts,fusion-motion-script,roundtrip} ...

positional arguments:
  {make,faults,fusion-scripts,fusion-motion-script,roundtrip}
    make                write the test robot snapshot, ground truth and definition
    faults              list the fault names
    fusion-scripts      write the Fusion scripts that build the robot in the sandbox test-robot
                        folder
    fusion-motion-script
                        write the Fusion script that poses the built robot and records placements
    roundtrip           compare the native snapshot with the one imported back from Fusion

options:
  -h, --help            show this help message and exit
```

### `jig testrobot make`

Write the test robot snapshot, ground truth and definition.

```text
usage: jig testrobot make [-h] [--clean] [--faults FAULTS] [--scale N] [--unique UNIQUE]
                          [--dense N] [--revision REVISION]
                          out_dir

positional arguments:
  out_dir              folder to write the robot to (snapshot/, ground-truth.json, robot-
                       definition.json)

options:
  -h, --help           show this help message and exit
  --clean              plant no faults (the control)
  --faults FAULTS      comma-separated fault names to plant (default: all)
  --scale N            add filler to reach about N occurrences
  --unique UNIQUE      unique parts to reach with --scale (default 150)
  --dense N            add dense modules (plates, channels, fasteners in holes, threads, tyres) to
                       reach about N occurrences
  --revision REVISION  geometry revision (default: the current one, 3; 2 is the REX revision built
                       in Fusion, 1 the robot first built in the sandbox Fusion)
```

### `jig testrobot faults`

List the fault names.

```text
usage: jig testrobot faults [-h]

options:
  -h, --help  show this help message and exit
```

### `jig testrobot fusion-scripts`

Write the Fusion scripts that build the robot in the sandbox test-robot folder.

```text
usage: jig testrobot fusion-scripts [-h] [--prefix PREFIX] [--local-config LOCAL_CONFIG]
                                    definition out_dir

positional arguments:
  definition            robot-definition.json from `jig testrobot make`
  out_dir               folder to write the scripts to

options:
  -h, --help            show this help message and exit
  --prefix PREFIX       prefix for the Fusion document names
  --local-config LOCAL_CONFIG
                        path to jig-local.json (default: found in a parent folder)
```

### `jig testrobot fusion-motion-script`

Write the Fusion script that poses the built robot and records placements.

```text
usage: jig testrobot fusion-motion-script [-h] -o OUTPUT --out OUT [--doc-name DOC_NAME]
                                          [--local-config LOCAL_CONFIG]
                                          definition

positional arguments:
  definition            robot-definition.json from `jig testrobot make`

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        the script file to write
  --out OUT             JSON the script writes the placements to
  --doc-name DOC_NAME   the Fusion document holding the built robot
  --local-config LOCAL_CONFIG
                        path to jig-local.json (default: found in a parent folder)
```

### `jig testrobot roundtrip`

Compare the native snapshot with the one imported back from Fusion.

```text
usage: jig testrobot roundtrip [-h] [--motion MOTION] [--markdown] native imported

positional arguments:
  native           the native snapshot folder (ready)
  imported         the imported snapshot folder (prepared)

options:
  -h, --help       show this help message and exit
  --motion MOTION  placements the motion script wrote: also compare poses
  --markdown       add the tables as Markdown
```

## `jig view`

Write a self-contained HTML 3D viewer (read-only) for a part file or a robot snapshot.

```text
usage: jig view [-h] [-o OUTPUT] [--pose JOINT=VALUE [JOINT=VALUE ...]] [--report REPORT]
                [--include-reference]
                source

positional arguments:
  source                .yaml part file, .brep, .step, or a snapshot folder

options:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        HTML file (default viewer.html)
  --pose JOINT=VALUE [JOINT=VALUE ...]
                        starting joint values, e.g. Lift=100
  --report REPORT       audit-report.json: findings as markers
  --include-reference   also show parts tagged reference (spares, scale filler)
```
