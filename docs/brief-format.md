# The brief: format reference for planners

A brief is two files the planner writes when the user says "go" (spec 6.3):

- `brief.md`: the design in words, for the user. Template: `engine/examples/briefs/brief-template.md`.
- `brief.json`: the contract the pipeline checks. Every requirement is a numeric test with a
  tolerance, and every number names where it came from.

`jig brief validate brief.json` lists every problem with where it is and how to fix it.
`jig brief freeze brief.json --by user` records the user's approval. After that the pipeline
refuses to run if the file changes until it is approved again. Each approval keeps a copy in
`versions/` and a line in `brief.lock.json`. Edits are brief changes: `jig brief diff brief.json`
says which checks and stages an edit reaches, and `jig check` reruns only those.

## Rules

- **Units are in the names.** `_mm`, `_deg`, `_g`, `_N`, `_Nm`, `_mm2`, `_mm3`, `_C`. Directions
  are unit vectors (`[0, 0, 1]`); the validator says what to divide by when one is not.
- **Frames.** `point_mm`, `axis`, `normal` and the like inside a part's requirement are in the
  part file's own frame. `robot_point_mm`, `position_mm` of a shared interface, `frame: "robot"`
  boxes and screws, and placements are in the snapshot's robot frame (mm, z up).
- **Every number has a source.** `sources` lists them; each requirement, placement, print
  orientation, motion and interface names one by `id`. Kinds: `snapshot` (measured in the robot
  snapshot), `vendor` (a drawing or datasheet), `fit_test` (the team printed and tried it),
  `user` (the user said so), `team_config` (jig-team.json: printer, print settings), `derived`
  (worked out from the others; say how in `ref`).
- **Loads come only from the brief.** The pipeline fills in material data, the print direction
  and the team's print settings. It never invents a force, a torque or a size: a load check
  missing one is refused at validation.
- **The builder cannot change the brief.** `params` on a part are fixed values; a requirement
  that cannot be met goes back to the planner and the user.

## Top level

| Field | What |
|---|---|
| `jig_brief` | format version, `0` |
| `name`, `purpose` | plain words |
| `frame` | the robot frame in words (origin, axes) |
| `snapshot` | which snapshot the numbers were measured in (a note; the run is given the folder) |
| `team.printer` | `{name, bed_mm: [x, y, z], source}` |
| `team.print_settings` | `{infill_percent, wall_count, layer_height_mm, source}` (used by physics) |
| `sources` | `[{id, kind, ref, note?}]` |
| `parts` | see below |
| `motions` | named poses to check through: `{name, joint, values: [...] or range: {start, stop, step}, base: {other joint: value}, source}` |
| `interfaces` | shared interfaces between new parts, see below |
| `style.accepted` | style differences the user accepted: `{item, part?, reason}`; `item` is `hole_grid`, `fasteners`, `wall`, `material`, `fillets` or `chamfers` |
| `requirements` | the tests, see below |
| `remove` | robot occurrences taken off with the new parts: `[{occurrence, reason, source}]`; with a part's `replaces: [occurrence ids]`, they are left out of the fit checks |
| `accepted` | clashes or clearances the user decided to build with (spec section 7): see below |

**Part**: `{id (lowercase slug), name, file? (default <id>.yaml), material (a jig.physics
material such as bambu_petg_basic), density_g_cm3? (needed for mass), params: {name: value},
print_orientation?: {bed_normal, bed_x?, source}, placement?: {matrix (16 numbers, row-major,
part frame to robot frame), attach_to? (existing occurrence id; the part moves with that
occurrence's joints), source}, replaces? (robot occurrence ids this part takes the place of;
needs a placement), note?}`. `bed_normal` is the part-frame direction that points
down into the bed. `bed_x` (at right angles to it) fixes the layout on the plate.
`jig fusion-place-script` deletes the occurrences in a part's `replaces` and in the top-level
`remove` from the robot copy before the part goes in (never from the team's own document), and
refuses an id that is not in the snapshot or that sits inside a linked component.

**Accepted risk** (spec section 7, "build anyway with the clash named"; principle 7, "record the
risk"): `{id, requirement (a clearance requirement), parts (the finding's parts: brief part ids
or robot occurrence ids), numbers (at acceptance: overlap_depth_mm, overlap_volume_mm3 and/or
clearance_mm, as the fit stage reported them), accepted_by, accepted_on (YYYY-MM-DD), reason,
source}`. When every failing finding of that requirement involves the parts of an accepted risk
and is no worse than its numbers (0.05 mm on depth and clearance; 2% or 1 mm³ on volume), the
check's status is `accepted`: the stage still passes, it is not a failed loop, and
`summary.accepted` and the stage file's `not_passed` list it with the message "accepted, still
present (A1, by user on ...: reason)". A finding that is not accepted fails as usual. One that got
worse fails with both numbers ("worse than the accepted risk A1: 7.00 mm deep against 6.00 mm
accepted"); a clearance accepted that now overlaps is worse. When a joint moves the two parts apart, the
check stays `accepted` and carries a sentence to show the user (`accepted_not_swept`): the overlap was
measured in the saved and the named poses, and whether it grows while that joint moves was not checked.
It is `unknown` only when something else it rests on was not measured. Adding, changing or removing a record
reruns that requirement's check.

```jsonc
"accepted": [{"id": "A1", "requirement": "R2", "parts": ["bumper", "Lift:1+Lift Carriage:1"],
              "numbers": {"overlap_depth_mm": 6.0}, "accepted_by": "user", "accepted_on": "2026-12-16",
              "reason": "the bumper is foam on the real robot", "source": "S9"}]
```

**Intended contact**: parts that touch in the saved pose count as joined, so no clearance is
measured between them. When a new part touches a part that a joint moves against it, the check still
passes but asks "a bearing, or a rub?" (`moving_contacts`). Once the user says the contact is meant,
record it in the clearance requirement's `intended_contacts`: `part` is the new part's id, `occurrence`
what it touches (a robot occurrence id, a subassembly standing for its parts, or another new part's
id). An interface, a shared interface or an accepted risk between the two answers it too, and
so does a robot part that is itself a bearing by its part number or name (a bearing holder or block is
not; the new part's own name never counts).

**Shared interface** (spec 6.4, parallel parts): named mounting points owned by neither part.
`{id, name, parts: [a, b], points: [{name, position_mm, axis (head to tip), hole_diameter_mm:
{part: d}, keepout?: {radius_mm, from_mm, to_mm} along the axis}], position_tolerance_mm (0.2),
angle_tolerance_deg (1), diameter_tolerance_mm (0.1), source}`. The fit stage checks that each
part has a hole of its diameter on each point's axis and that nothing sits in the keep-out.

## Requirement kinds

Every requirement has `id` (R1, R12), `kind`, `source`, and optional `text` in plain words.

| Kind | Stage | Fields | Passes when |
|---|---|---|---|
| `bounding_box` | part | `part, size_mm, tolerance_mm (0.1), min_mm?` | each side within tolerance (and the box starts at `min_mm`) |
| `volume_range` | part | `part, min_mm3, max_mm3` | volume inside the range |
| `holes` | part | `part, holes: [{name?, point_mm, axis, diameter_mm, through?}], count?, diameter_mm?, position_tolerance_mm (0.1), diameter_tolerance_mm (0.05), angle_tolerance_deg (0.5)` | every listed hole found within tolerance; exactly `count` round holes; all of `diameter_mm` |
| `faces` | part | `part, faces: [{name, point_mm, normal}], angle_tolerance_deg, point_tolerance_mm` | a planar face through the point with that outward normal |
| `points` | part | `part, points: [{name?, point_mm, where: inside or outside}]` | each point on the stated side |
| `keep_out` | part (frame part) or fit (frame robot) | `part, frame, box: {min_mm, max_mm}, motions` | no material in the box (at any pose of the motions) |
| `clearance` | fit | `parts ([] = all placed), min_mm, motions, include_nearby_joints (true), intended_contacts?: [{part, occurrence, reason, source}]` | no clash, and every moving clearance at or above `min_mm` through the motions and any joint that reaches the area |
| `interface` | fit | `part, occurrence, holes: [{name?, part_point_mm, robot_point_mm, diameter_min_mm?, diameter_max_mm?, existing_diameter_max_mm?}], position_tolerance_mm (0.2), angle_tolerance_deg (1)` | each new hole lines up with the existing hole (axis offset, angle) and has its diameter, and the existing hole is no larger than `existing_diameter_max_mm` (default: the new hole's diameter + 1 mm), so a fastener for the new hole cannot fall through a clearance hole |
| `tool_access` | fit | `screws: [{name, frame, part?, head_point_mm, axis (away from the head), driver_diameter_mm, driver_length_mm}]` | a straight driver of that size is clear of every part for its length |
| `bed_fit` | part | `part, bed_mm? (default team printer), margin_mm (0), allow_rotation (true)` | the footprint in the print orientation fits the bed (turned on the plate if allowed) and the height fits |
| `parameter_drives` | part | `part, param, test_value, feature, expect_hole_diameter_mm?` | rebuilding with `param = test_value` changes the named feature (and makes a hole of that size) |
| `mass_limit` | part | `part, max_g` (part needs `density_g_cm3`) | volume x density at or under the limit |
| `material` | part | `part, material` | the part file's material matches. Name the part's engine material (`bambu_petg_basic`, as in `parts[].material`); `jig brief validate` refuses a family (`PETG`) when the part names a specific material, since a family would let any material of it pass, and two different specific materials |
| `print_orientation` | part | `part, min_contact_area_mm2` (part needs `print_orientation`) | flat area on the bed at least this |
| `min_wall` | part | `part, min_mm` | thinnest wall at least this |
| `load_hex_bore` | physics | `part, axis_point_mm, axis, across_flats_mm, torque_Nm, safety_factor` | hex bore contact and corner shear (engagement length measured) |
| `load_beam` | physics | `part, root_point_mm, beam_axis, load_direction, length_mm, load_N, safety_factor, max_deflection_mm?` | cantilever bending, shear, deflection (root section measured) |
| `load_bolt_bearing` | physics | `part, hole_point_mm, bolt_diameter_mm, load_N, safety_factor` | bolt bearing on the printed hole (thickness measured) |
| `load_insert_pullout` | physics | `part, size, method, load_N, safety_factor` | insert or thread pull-out |
| `load_calc` | physics | `part, calc, inputs, safety_factor, measure?, sizes_from_brief_ok?` | any `jig physics` calculation; `inputs` and `measure` together give every required input except material, direction, print settings and the safety factor |

All load kinds also take `sustained_load` (false) and `temperature_C`. Physics results come back
with the margin, every assumption, and `to_reviewer` set for failures, borderline margins
(within 20% above the required factor) and unknowns.

### Sizes in a `load_calc`: measured, not typed

A size typed into a `load_calc`'s `inputs` is a number the part file may no longer have: an edit
that thins a fin or counterbores a bore would leave the brief's number, and the calculation,
unchanged. So the physics stage takes the part's own sizes from the built part:

- **`measure`** maps an input name to where to measure it. A nested input is named by its path,
  e.g. `section.height_mm` for a `beam`'s section. Kinds:

  | `what` | fields | measures |
  |---|---|---|
  | `feature_size` | `feature`, `direction`, `free` (true) | how far the material a named feature of the part file made reaches along `direction` (part frame); with `free`, only the part no other feature's material covers, so a fin's length runs from the hub face to the tip |
  | `hex_engagement` | `point_mm`, `axis`, `across_flats_mm` | grip length of the hex bore on that axis |
  | `hole_depth`, `hole_diameter` | `point_mm` | the round hole whose axis passes within 0.5 mm of the point |

  A size measured this way follows every edit. An input that is both typed and measured is
  refused.
- **Typed sizes found on the part.** For a calculation whose sizes are a piece of material's
  extents (`fin_bending`: length, thickness and width; `beam`: length and section; `section_rectangle`),
  the typed sizes count as measured when every one of them is the free size of one feature of the
  built part, each along its own part axis, within 0.05 mm. The result names the feature and axis
  of each. A size that only shares a value with something on the part (a bore's grip typed as the
  hub length) is never taken this way.
- **Anything else stays `unknown`** when the calculation would pass, with `unmeasured_sizes`, the
  calculation's own status in `calc_status`, the nearest feature sizes, and a fix naming what to
  add to `measure`. A failing calculation still fails.
- **`sizes_from_brief_ok: true`** says the typed sizes are not this part's (a belt's pulley, a
  bought shaft): the calculation then runs on them as typed. Loads, deflections and standard
  profiles (`deflection_mm`, `pitch_mm`, `module_mm` and the like) are never treated as sizes.

```js
{"id": "R11", "kind": "load_calc", "part": "fin", "calc": "beam", "safety_factor": 2, "source": "S3",
 "inputs": {"support": "cantilever", "load_type": "point", "load_N": 4, "direction": "along", "section": {"shape": "rectangle"}},
 "measure": {"length_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 0, 1]},
             "section.width_mm": {"what": "feature_size", "feature": "Fin", "direction": [1, 0, 0]},
             "section.height_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 1, 0]}}}
```

The style comparison (fit stage) needs no requirement: every part is compared with the robot's
style profile, and a difference fails unless `style.accepted` lists it with a reason.

## Worked example: the transfer belts (spec section 5)

The user's transfer jams; the audit shows the whips dragging through the deck. The plan they
approved: keep the shafts, replace the whips on run A-B with a printed TPU belt carrying fins,
on printed 16-tooth HTD 5M pulleys, and give the D-F run a printed gauge to trim its whips to
3 mm clearance. Four parts. The numbers below are in the Jig test robot's frame, so the brief
validates against the real schema (`engine/tests/pipeline/test_docs.py` checks it).

### brief.md (abridged)

```markdown
# Transfer belts, run A-B

Purpose: stop the whips dragging. A finned TPU belt on run A-B carries the ball; run D-F keeps
whips trimmed to 3 mm clearance with a printed gauge. Event in 4 days: printing and shelf parts only.

Frame: snapshot robot frame, mm, z up, origin on the tile top under the robot centre (S1).

| Part | Material | Mounts | Prints |
|---|---|---|---|
| Pulley A, Pulley B | Bambu PETG Basic | on 8 mm REX shafts A and B, x = 30 | bore up, 2 x 25 min |
| Belt A-B | Bambu TPU 95A | on the two pulleys, printed 0.5% short | flat, 1 h 50 m |
| Trim gauge | Bambu PETG Basic | loose tool | flat, 12 min |

Dimensions and sources: shaft centres A (y -60, z 70) and B (y 40, z 70), deck underside z 120,
shafts 8 mm REX (snapshot, S1); HTD 5M pitch and 16T outside diameter 24.4 mm (vendor, S2);
8.15 mm hex bore prints to fit the shaft (team fit test, S3); 0.51 N m available at shaft A
(user's motor and ratio, S4); the ball bends a fin 6 mm (planned interference, S5).

Must not touch: the deck (3 mm minimum at every angle of shafts A and B), the back plate.
Changed from the plan you saw: fins on run A-B only (D-F has 36 mm to the back plate).
```

### brief.json

```json
{
 "jig_brief": 0,
 "name": "Transfer belts, run A-B",
 "purpose": "A finned TPU belt on printed 16T HTD 5M pulleys replaces the whips on shafts A and B; a gauge trims the D-F whips.",
 "frame": "Snapshot robot frame, mm, z up, origin on the tile top under the robot centre.",
 "snapshot": "test robot, clean",
 "team": {
  "printer": {"name": "Bambu X1C", "bed_mm": [256, 256, 256], "source": "S6"},
  "print_settings": {"infill_percent": 40, "wall_count": 4, "layer_height_mm": 0.2, "source": "S6"}
 },
 "sources": [
  {"id": "S1", "kind": "snapshot", "ref": "shaft A axis y -60 z 70, shaft B axis y 40 z 70 (both along x); deck underside z 120; Transfer A and B turn 0-360"},
  {"id": "S2", "kind": "vendor", "ref": "goBILDA 3417 HTD 5M 16T pulley drawing: pitch 5 mm, outside diameter 24.4 mm"},
  {"id": "S3", "kind": "fit_test", "ref": "team fit test: 8.15 mm across-flats hex prints to a sliding fit on 8 mm REX"},
  {"id": "S4", "kind": "user", "ref": "transfer motor and ratio: 0.51 N m at shaft A"},
  {"id": "S5", "kind": "derived", "ref": "fin geometry: 30 mm free length, 2.4 mm thick, 12 mm wide; the 71 mm ball bends a fin 6 mm (planned interference)"},
  {"id": "S6", "kind": "team_config", "ref": "jig-team.json printer and print settings"},
  {"id": "S7", "kind": "vendor", "ref": "Bambu PETG Basic and TPU 95A datasheets: density 1.27 and 1.22 g/cm3"},
  {"id": "S8", "kind": "derived", "ref": "volumes from the planned design, +-10%"}
 ],
 "parts": [
  {"id": "pulley-a", "name": "Pulley A", "material": "bambu_petg_basic", "density_g_cm3": 1.27,
   "params": {"teeth": 16, "hex_af": 8.15},
   "print_orientation": {"bed_normal": [0, 0, -1], "source": "S3"},
   "placement": {"matrix": [0,0,1,30, 0,1,0,-60, -1,0,0,70, 0,0,0,1], "attach_to": "Transfer:1+2106-4008-1200 8mm REX Shaft (120mm):1", "source": "S1"}},
  {"id": "pulley-b", "name": "Pulley B", "material": "bambu_petg_basic", "density_g_cm3": 1.27,
   "params": {"teeth": 16, "hex_af": 8.15},
   "print_orientation": {"bed_normal": [0, 0, -1], "source": "S3"},
   "placement": {"matrix": [0,0,1,30, 0,1,0,40, -1,0,0,70, 0,0,0,1], "attach_to": "Transfer:1+2106-4008-1200 8mm REX Shaft (120mm):2", "source": "S1"}},
  {"id": "belt-ab", "name": "Belt A-B", "material": "bambu_tpu_95a", "density_g_cm3": 1.22,
   "params": {"teeth": 52, "short_percent": 0.5, "fin_len": 30},
   "print_orientation": {"bed_normal": [0, 0, -1], "source": "S6"},
   "note": "flexes around the pulleys, so it is checked on its own; the fins' sweep is checked as a keep-out of the pulleys' motion"},
  {"id": "trim-gauge", "name": "Whip trim gauge", "material": "bambu_petg_basic", "density_g_cm3": 1.27,
   "print_orientation": {"bed_normal": [0, 0, -1], "source": "S6"}}
 ],
 "motions": [
  {"name": "Shaft A turn", "joint": "Transfer A", "range": {"start": 0, "stop": 345, "step": 15}, "source": "S1"},
  {"name": "Shaft B turn", "joint": "Transfer B", "range": {"start": 0, "stop": 345, "step": 15}, "source": "S1"}
 ],
 "style": {"accepted": [
  {"item": "material", "part": "belt-ab", "reason": "a belt must flex; TPU is already used on the robot"}
 ]},
 "requirements": [
  {"id": "R1", "kind": "bounding_box", "part": "pulley-a", "size_mm": [24.4, 24.4, 16], "tolerance_mm": 0.1, "source": "S2",
   "text": "Pulley A is 24.4 mm across the teeth and 16 mm long."},
  {"id": "R2", "kind": "volume_range", "part": "pulley-a", "min_mm3": 4300, "max_mm3": 5300, "source": "S8"},
  {"id": "R3", "kind": "faces", "part": "pulley-a", "source": "S2",
   "faces": [{"name": "Flange inner", "point_mm": [0, 13, 2], "normal": [0, 0, 1]}]},
  {"id": "R4", "kind": "points", "part": "pulley-a", "source": "S3",
   "points": [{"name": "bore centre", "point_mm": [0, 0, 8], "where": "outside"},
              {"name": "between flats and corner", "point_mm": [4.4, 0, 8], "where": "inside"}]},
  {"id": "R5", "kind": "parameter_drives", "part": "pulley-a", "param": "teeth", "test_value": 18, "feature": "Teeth", "source": "S2",
   "text": "The tooth count drives the teeth, so a ratio change is one number."},
  {"id": "R6", "kind": "bounding_box", "part": "pulley-b", "size_mm": [24.4, 24.4, 16], "source": "S2"},
  {"id": "R7", "kind": "material", "part": "pulley-b", "material": "bambu_petg_basic", "source": "S3"},
  {"id": "R8", "kind": "load_hex_bore", "part": "pulley-a", "axis_point_mm": [0, 0, 8], "axis": [0, 0, 1],
   "across_flats_mm": 8, "torque_Nm": 0.51, "safety_factor": 2, "source": "S4",
   "text": "Pulley A's hex carries the shaft torque at stall with a factor of 2."},
  {"id": "R9", "kind": "clearance", "parts": ["pulley-a", "pulley-b"], "min_mm": 3, "motions": ["Shaft A turn", "Shaft B turn"], "source": "S1",
   "text": "Nothing comes within 3 mm of the pulleys as the transfer turns."},
  {"id": "R10", "kind": "keep_out", "part": "pulley-a", "frame": "robot", "box": {"min_mm": [-60, -80, 117], "max_mm": [60, 60, 125]},
   "motions": ["Shaft A turn"], "source": "S1", "text": "No part of pulley A within 3 mm of the deck underside."},
  {"id": "R11", "kind": "bed_fit", "part": "belt-ab", "margin_mm": 5, "source": "S6"},
  {"id": "R12", "kind": "mass_limit", "part": "belt-ab", "max_g": 40, "source": "S7"},
  {"id": "R13", "kind": "print_orientation", "part": "belt-ab", "min_contact_area_mm2": 2000, "source": "S6"},
  {"id": "R14", "kind": "min_wall", "part": "belt-ab", "min_mm": 1.2, "source": "S6"},
  {"id": "R15", "kind": "load_calc", "part": "belt-ab", "calc": "belt_pretension_vs_motor", "safety_factor": 2, "source": "S4",
   "inputs": {"short_percent": 0.5, "area_mm2": 30, "shaft_torque_Nm": 0.51, "pulley_teeth": 16, "tpu_grade": "bambu_tpu_95a", "profile": "HTD_5M"},
   "text": "Printed 0.5% short, the belt's pretension stays under half the pull the motor can make."},
  {"id": "R16", "kind": "load_calc", "part": "belt-ab", "calc": "fin_bending", "safety_factor": 2, "source": "S5",
   "inputs": {"length_mm": 30, "thickness_mm": 2.4, "width_mm": 12, "deflection_mm": 6, "tpu_grade": "bambu_tpu_95a"},
   "text": "A fin bent 6 mm by the ball pushes it without overstressing its root."},
  {"id": "R17", "kind": "bounding_box", "part": "trim-gauge", "size_mm": [40, 20, 3], "source": "S1",
   "text": "The gauge's step is the whip length that leaves 3 mm to the back plate."},
  {"id": "R18", "kind": "bed_fit", "part": "trim-gauge", "source": "S6"}
 ]
}
```

What happens next: `jig brief freeze`, then the builder writes `pulley-a.yaml` and the other
part files and runs `jig check brief.json --parts parts --snapshot <robot> --stage part` until
stage 1 passes; the fit checker runs `--stage fit`, the physics checklist `--stage physics`.
"Make the fins 5 mm longer" is an edit: change `belt-ab.params.fin_len`, run `jig brief diff`
(it lists R11 to R16 and the belt's style check; the pulleys' checks are reused), get approval,
and run `jig check` again.
