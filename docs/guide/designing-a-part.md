# Designing a part

How a part goes from "our transfer jams" to a checked part you can print and send to Fusion. In
Claude Code you only talk; Claude and its helper agents run the commands shown here. They are
shown so you know what is being checked and can run any step yourself.

The engine commands on this page were run on the test robot ([getting started](getting-started.md))
on 2026-12-16 and again on 2026-12-20; outputs are trimmed. The conversation itself, the plugin's agents and the Fusion
steps were not run for this guide; the people building Jig have run them since (see the notes in
each section).

## 1. The conversation

Start it with the plugin's command and your problem in your own words:

```text
/jig:new-part our transfer jams: balls stall halfway up and the motor slows down
```

What the planner (the strongest Claude model) does, from the spec and its skill:

- **Measures before it states.** Every robot number it tells you comes from your snapshot, a
  vendor drawing or you, and estimates are called estimates. It counts hidden parts.
- **Asks what is missing:** how long until your next event, what you can make (printer, parts on
  the shelf), the loads, which existing parts the new one meets, what the code does.
- **Argues with physics, once.** If a plan will not work (a hex too short for the torque, a fin
  that hits the deck) it shows the calculation. If you still want it, it builds it and records
  the risk.
- **Fewest parts that solve the problem**, and under a week to an event, only printing and parts
  you own.
- **Nothing is built until you say "go"** to a stated plan.

> Not run for this guide. The plugin's planner and agents were rehearsed by the people building
> them (`bench/rehearsal/README.md` has the transcripts and timings); the section 5 example session
> in `docs/SPEC.md` shows the intended conversation.

## 2. The brief: the contract

When you say go, the planner writes a **brief**: two files in a folder of its own.

- **`brief.md`** is for you: the purpose, every dimension with where it came from, the
  coordinate frame, materials, print orientation, how each part mounts, what it must not touch,
  and what changed from the plan you saw.
- **`brief.json`** is what the engine checks: every requirement is a number with a tolerance.

Every number in a brief names its **source**: `snapshot` (measured in your robot), `vendor` (a
drawing or datasheet), `fit_test` (your team printed it and tried it), `user` (you said so),
`team_config` (your printer and settings), or `derived` (worked out, and how). A load can only come
from the brief: the engine never invents a force or a size.

The kinds of requirement, and which check stage tests each:

| Stage | Requirements |
|---|---|
| Part (the part alone) | size (`bounding_box`), `volume_range`, `holes` (position, size, through), `faces`, `points` inside or outside, `keep_out` boxes, `bed_fit`, `parameter_drives` (changing a size really changes the feature), `mass_limit`, `material`, `print_orientation` (contact area on the bed), `min_wall` |
| Fit (the part on the robot) | `clearance` through named motions, `interface` (new holes line up with existing ones), `tool_access` (a screwdriver can reach each screw), `keep_out` in the robot frame, plus the style comparison |
| Physics | `load_hex_bore`, `load_beam`, `load_bolt_bearing`, `load_insert_pullout`, and `load_calc` for any of the 39 calculations in `jig physics list` |

Three things to know when you read or edit a brief:

- **Materials are exact.** Write the engine's name for the plastic, such as `bambu_petg_basic`. If
  the part names a specific material, a requirement that says only `PETG` is refused, because any
  PETG would pass it.
- **`replaces` lists the robot parts a new part takes the place of.** The fit checks leave them out,
  and placing the part in the robot copy in Fusion deletes them from the copy, after showing you the
  list.
- **A screw hole must land on a hole of its own size.** An `interface` hole that lines up with an
  existing hole more than 1 mm larger fails, because the screw would fall through. If the larger
  hole is right, set `existing_diameter_max_mm` on that hole.

The full format, with a worked example for the transfer belts of the spec's example session, is
[`docs/brief-format.md`](../brief-format.md). An example you can run is
`engine/examples/briefs/rail-sensor-mount/`.

### You approve it

The brief is frozen when you approve it. After that, nobody (no agent) can change it without your
approval again.

```bash
jig brief validate examples/briefs/rail-sensor-mount/brief.json
jig brief freeze examples/briefs/rail-sensor-mount/brief.json --by user
```

```
{"ok":true,"brief":"Rail sensor mount","parts":["sensor-bracket","sensor-plate","rail-cover-strip"],
 "requirements":18,"interfaces":1,"by_stage":{"part":13,"fit":4,"physics":1},"unknown_kinds":[]}
{"ok":true,"brief":"examples/briefs/rail-sensor-mount/brief.json","version":1,"sha256":"a9cdfb37...","changed":true}
```

### Building with a known clash: accepted risks

Sometimes the right answer is to build anyway: the bumper is foam on the real robot, so a 6 mm
overlap with the lift carriage in CAD does not matter. You say so, and the planner records it in
the brief's `accepted` list: which clearance requirement, the parts, the numbers at the time, who
accepted it, when, and why. It is part of the brief, so it needs your approval like any change.

While the clash is no worse than what you accepted, its check reports `accepted`, not `fail`: the
stage passes and the planner tells you it is "accepted, still present" with your reason. If it
gets worse (deeper, or a clearance that now overlaps), it fails again, with both numbers. A new
clash with other parts is not covered. The format is in
[`docs/brief-format.md`](../brief-format.md).

A problem in the brief comes back with where it is and how to fix it:

```
{"ok":false,"error":{"code":"brief_invalid","message":"1 problem(s) in the brief","problems":[{"where":
 "requirements[0] (R1, bounding_box).source","problem":"Field required","fix":"add this field"}],
 "fix":"fix each problem as its fix says, then run `jig brief validate` again"}}
```

## 3. Build and check

A builder agent (a mid-tier model) writes each part as a YAML file (the format is in the plugin's
`jig-part-format` skill) and the engine builds it. Then the checks run, each stage only when the
one before passes. In the plugin, each stage is its own agent that sees the brief, the parts and
the robot, never the builder's reasoning.

```bash
jig check examples/briefs/rail-sensor-mount/brief.json --parts examples/briefs/rail-sensor-mount/parts --snapshot clean-robot/snapshot --run-dir run-clean
```

```
{"ok":true,"run_dir":"run-clean","status":"pass","stages":{"part":{"status":"pass","counts":{"pass":13,
 "fail":0,"unknown":0,"borderline":0,"accepted":0}},"fit":{"status":"pass","counts":{"pass":8,...}},
 "physics":{"status":"pass","counts":{"pass":1,...}}},"failures":[],"to_reviewer":[],
 "rebuilt":["rail-cover-strip","sensor-bracket","sensor-plate"],...,"time_s":15.58,"rerun_count":22,
 "reused_count":0,"tightest":{"id":"R6","value":1091.1788,"limit":1000.0,"unit":"mm2",
 "what":"bed contact area","margin_ratio":0.0912,"stage":"part"},"summary":"run-clean/summary.json"}
```

This is the short reply: statuses and counts, the failures with their messages, what goes to the
reviewer or back to you, and the tightest margin. Everything else is in `run-clean/summary.json`
(`--full` prints it all). `--pictures` adds the picture set and its paths. The command exits with
status 0 when the status is `pass` and 1 otherwise; the reply is printed either way.

What each stage does:

1. **Part checks.** Every part requirement, measured on the built part: sizes, holes (numbered
   H1, H2, ... by position, the same numbers as on the drawing), faces, bed fit with turns on the
   plate, wall thickness, and whether each named size really drives its feature.
2. **Fit and style.** The new parts are placed on the robot snapshot and moved with the joints
   they are attached to. The robot audit runs on them: clashes, clearance through every motion
   the brief names *and* every other joint that can bring something near them (swept, not
   sampled at a few angles), new holes against existing holes, a straight screwdriver to every
   screw. Then the **style** comparison: hole grid, fastener sizes, wall thickness, materials,
   fillets, against what the rest of your robot does. A difference fails unless the brief lists
   it as accepted, with a reason.
3. **Physics.** The margins the brief asks for, using the part's measured geometry (the hex
   engagement length, the root section, the hole depth), its material's strength *across the
   layers* by default, and your print settings. Every result lists its assumptions. A margin
   within 20 % of the requirement, or any warning (creep, heat), is "borderline" and goes to the
   strongest model and to you.
4. **Present.** Pictures: each part's drawing with labelled holes, the parts in place among their
   neighbours, and a close-up of the tightest clearance or lowest margin.

If a stage fails, the builder gets that one failure with its number and tries again. After two
failed tries on the same requirement, it stops and the planner brings it to you. A failure looks
like this one, from the faulty test robot:

```
"failures":[{"id":"style:sensor-plate","stage":"fit","message":"style:sensor-plate: Sensor plate has a 3.00 mm
 wall, thinner than any printed part on the robot (3.50 mm; median 13.50). Fix it, or the planner lists it in
 style.accepted with a reason."}]
```

## 4. Edits

An edit is a change to the brief, so it is restated, approved and checked like the brief itself,
and only the checks it reaches run again. Here the knock load on the bracket's hole (R18) was
doubled from 30 N to 60 N:

```bash
jig brief diff examples/briefs/rail-sensor-mount/brief.json
```

```
{"ok":true,...,"changes":{"requirements":{"added":[],"removed":[],"changed":["R18"]}},
 "restated":[{"where":"requirements[R18].load_N","old":30,"new":60}],"rerun":["R18"],
 "reuse":["IF1","R1","R10",...,"style:sensor-plate"],"stages":["physics"],"rebuild_parts":[]}
```

Checking before approving is refused:

```
{"ok":false,"error":{"code":"brief_changed_without_approval","message":"brief.json changed since approval v1;
 an edit is a change to the brief and needs a new approval (jig brief freeze)",...}}
```

After `jig brief freeze ... --by user`, the check reruns only R18 (1.4 s) and says what changed:

```
"restated":[{"where":"requirements[R18].load_N","old":30,"new":60}],
"consequences":[{"id":"R18","before":{"status":"pass","what":"bearing_stress","value":27.2,"limit":2.0,
 "unit":"safety factor"},"after":{"status":"pass","what":"bearing_stress","value":13.6,"limit":2.0,
 "unit":"safety factor"}}]
```

When an edit changes a part's shape, the pictures include before and after.

## 5. Printing

`jig plate` puts parts on one print bed, each in the orientation the brief gives, and writes one
3MF for your slicer. It also prints a rough print time:

```bash
jig plate examples/briefs/rail-sensor-mount/parts/sensor-bracket.yaml examples/briefs/rail-sensor-mount/parts/sensor-plate.yaml --bed-mm 256 256 256 -o sensor-plate.3mf
```

```
{"ok":true,"path":"sensor-plate.3mf","bodies":["Sensor bracket","Sensor plate"],"used_mm":[74.0,37.0],
 "print_time_estimate":{"hours":0.8178,"low_hours":0.4907,"high_hours":1.3085,"layers_count":200,...,
 "method":"shell (area x walls) at half the solid rate + infill at the solid rate + time per layer +
 start-up; not compared with a slicer, band -40 % to +60 %; the slicer's figure wins"},...}
```

The estimate is from the geometry only and has not been compared with a slicer yet; use your
slicer's time.

## 6. Sending it to Fusion

When you ask, Claude writes a Fusion script for each part and runs it through the Fusion MCP. The
part arrives as a **new document** with a real timeline: user parameters with comments, sketches
whose dimensions use them, features with plain names, in the same order as Jig built it, so you
can edit it like your own work. The script then compares volume, bounding box and face count in
Fusion with Jig's build, feature by feature; a mismatch names the first feature where they differ.
In the plugin: `/jig:send-to-fusion`.

Writing the script was run for this guide. Running it in Fusion was done separately, in the
developers' sandbox (`bench/rehearsal/fusion-runs.md`). It needs a
`jig-team.json` in the folder you run it from (or above it): without one it stops with
`no_team_config`. To try it, copy the example in [your robot](your-robot.md#the-team-config-jig-teamjson)
into `jig-team.json` and make the output folder first:

```bash
mkdir out
jig fusion-script examples/parts/motor-bracket.yaml -o out/bracket.py
```

```
{"ok":true,"script":"out/bracket.py","document":"Jig - Motor bracket - 13769330",
 "record":"out/bracket.export.json","folder":"parts",
 "target":"team","config":{"decided_by":".../jig-team.json",...},"features":11,"fallback_from":null,"fallback_step":null,
 "native":{"part":"Motor bracket","bodies":1,"volume_mm3":8946.301,...}}
```

It took 2 s. Keep the `record` file: placing the part in the robot copy finds the exported document
through it. Before it creates anything, the script checks that Fusion's active project is the
one in `jig-team.json`, that the folder is one of its work subfolders, and that nothing it touches
is on the never-edit list or one of your robot originals ([your robot](your-robot.md#where-jig-writes-in-fusion)).
Of 24 parts scored in Fusion on 2026-12-20, 23 matched Jig's build at every feature
(`bench/baseline/fusion-suite/`). The other is a loft, which comes across as a STEP body by design.

Today's limits, stated plainly:

- The script makes a *new* document in the work folder. If you also ask for it, Jig places the part
  in your **copy** of the robot (`jig fusion-place-script`): on its mount with a rigid joint, with
  the parts it replaces deleted from the copy. A re-import of the copy then checks where it sits.
  This has passed in the sandbox, not yet in a team's project. You make the copy yourself.
- Jig refuses to remove a part that sits inside a linked component, because that would change the
  component's own document.
- Features the Fusion writer does not support come across as a STEP body from that point on, and
  the report says which feature stopped it (`fallback_from`).
