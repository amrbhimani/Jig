---
name: jig-part-format
description: "How to write a Jig part file: the YAML feature list (parameters, sketches, extrude, cut, revolve, hole, fillet, chamfer, shell, patterns, mirror, combine) that Jig builds headlessly and exports to Fusion as a real timeline. Covers every feature kind with an example, the sketch coordinate frames, the face and edge selector rules, and each error code with its fix. Use it whenever you write, edit or debug a part .yaml for `jig build` or the Jig MCP `build` tool, even if the user only says 'model this part' or 'make a bracket'."
---

# The Jig part format

A part is one YAML file: a header, named parameters, then an ordered list of named features. `jig build part.yaml` (or the MCP tool `build`) builds it and returns volume, bounding box and face count. Every feature becomes one feature in the Fusion timeline, with the same name, in the same order.

Units: lengths in mm, angles in degrees. Model a printed part with its bed face on Z = 0 unless told otherwise.

## Skeleton

```yaml
jig_part: 0
name: Spacer plate
material: PETG                       # optional; if the brief has a `material` requirement, copy its `material` value character for character (the engine compares the exact string: "TPU 95A" fails a brief that says "TPU")
params:                              # optional; every size should be a parameter
  - {name: plate_w, value: 40, unit: mm, comment: Length along X}
  - {name: plate_h, value: 30, unit: mm, comment: Width along Y}
  - {name: plate_t, value: 5, unit: mm, comment: Thickness}
  - {name: hole_d, value: 4.4, unit: mm, comment: M4 clearance}
  - {name: n, value: 4, unit: '', comment: A plain number (counts)}
features:
  - sketch: Plate profile            # first key = the kind, its value = the feature's name
    plane: XY
    entities:
      - rect: {center: [0, 0], size: [plate_w, plate_h]}
  - extrude: Plate
    sketch: Plate profile
    distance: plate_t
```

- **The first key of a feature is its kind**, and its value is the feature's name: `- extrude: Plate`. Names are unique, plain words, and may not contain `. , ( ) = :`.
- A feature may only refer to features above it.
- **Parameters:** `unit` is `mm`, `deg` or `''` (plain number). A value may use earlier parameters: `value: plate_w - 2 * wall`. Parameter names may not be unit or function words (`mm`, `deg`, `pi`, `e`, `g`, `s`, `min`, `max`, `sin`, `sqrt` ...).
- **Every size field is an expression:** numbers, parameters, `+ - * /` and brackets. No functions, no `pi`. Units are checked: `plate_w * plate_h` is an area, not a length, and is an error; an angle plus a length is an error. A bare number takes the field's unit. Counts (`count`, `count2`) must be plain numbers or `''` parameters.
- Write `true` / `false` for booleans (`yes`, `on` are not booleans here).

## Sketches and their frames

```yaml
- sketch: Name
  plane: XY            # XY, XZ, YZ, or the name of a plane feature
  # or: on: Plate.top  # a rule that picks exactly one flat face facing along X, Y or Z
  entities: [...]
```

| Sketch on | 2D point [a, b] means | Normal (extrude direction) |
|---|---|---|
| `XY`, or a face facing ±Z | (X, Y) | +Z (face: its outward normal) |
| `XZ`, or a face facing ±Y | (X, Z) | **+Y** (face: its outward normal) |
| `YZ`, or a face facing ±X | (Y, Z) | +X (face: its outward normal) |

- **Points on a face sketch are absolute model coordinates**, not offsets from the face. On `Plate.top` (Z = 5), the point `[10, 0]` is X = 10, Y = 0; the face's own position supplies Z. On `Block.right` (a face at X = 30), `[0, 4]` is Y = 0, Z = 4.
- **`on:` needs exactly one face.** `Plate.top` means every flat face on the plane of Plate's top that faces up, so once a later feature (a joined boss, a fillet that splits the top) leaves two separate faces on that plane, `on: Plate.top` fails with `selector_count`. Sketch your face features early, or use a `plane` feature at that height instead (and give cuts `direction: reverse`, since only face sketches cut into the part by default).
- A `plane` feature makes a sketch plane parallel to a base plane: `- plane: Mid level` / `base: XY` / `offset: 6` (the XY plane moved to Z = 6).

Entities (all sizes are expressions):

```yaml
- point: [x, y]                                   # only for hole sketches
- line: {from: [0, 0], to: [20, 0]}
- arc: {from: [10, 0], to: [0, 10], center: [0, 0]}   # counter-clockwise from 'from' to 'to' (in a, b)
- circle: {center: [0, 0], d: 10}                 # or r: 5 (exactly one)
- rect: {center: [0, 0], size: [40, 30]}          # or corner: [x0, y0] (lowest a and b) with size
- slot: {from: [-8, 0], to: [8, 0], width: 4.4}   # centre to centre, round ends
- polygon: {center: [0, 0], sides: 6, across_flats: 7.2}   # or d: corner-to-corner; angle: 0 puts a corner on +a
```

Sketch rules (each matches what Fusion makes of the same sketch):

- Lines and arcs must join end to end into closed outlines; every end must meet exactly one other end. Coordinates must match exactly, so write shared ends with the same expressions.
- Outlines may sit inside one another but may not touch or cross. Two circles of different diameters around the same centre make a ring; a rect touching a circle is an error.
- An extrude, cut or revolve uses every region an even number of outlines deep: the outer outline minus the outlines directly inside it (a plate with holes), plus any island inside a hole.
- A `hole` sketch holds only `point`s and must be `on:` a face.

## Features

### extrude: add material

```yaml
- extrude: Tab
  sketch: Tab profile
  distance: 20                 # above 0
  direction: normal            # normal (default) | reverse | symmetric (half each way)
  op: join                     # optional: new | join | cut | intersect
  body: Plate                  # optional: which body to change
```

- The default `op` is `new` for the first solid and `join` after that.
- A join must touch the body it joins. A new piece that does not touch is an error (`split_body`); give it `op: new` to make it a separate body.
- `op: new` makes a body named after the feature.

### cut: remove material with a sketch

```yaml
- cut: Slots
  sketch: Slot profile
  through_all: true            # or distance: 3
  direction: reverse           # optional
```

- The default direction is into the part (`reverse`) for a sketch `on:` a face, and `normal` for a sketch on a base or plane feature.
- A base-plane sketch at the bottom of the part with `through_all: true` and no direction cuts upwards through everything above it; use `direction: symmetric` to cut both ways.

### revolve

```yaml
- sketch: Cross section
  plane: XZ                    # [a, b] = (X, Z); keep the profile on one side of the axis
  entities:
    - rect: {corner: [0, 0], size: [10, 6]}
- revolve: Hub
  sketch: Cross section
  axis: Z                      # X, Y or Z, through the origin
  angle: 360                   # default 360
```

### hole: round holes at sketch points, drilled into the face

```yaml
- sketch: Screw points
  on: Plate.top
  entities:
    - point: [-12, 0]
    - point: [12, 0]
- hole: Screw holes
  sketch: Screw points
  d: 3.4
  through_all: true                       # or depth: 4 (flat bottom)
  counterbore: {d: 6.5, depth: 3.4}       # optional; or
  # countersink: {d: 6.4, angle: 90}      # optional (angle defaults to 90)
```

### fillet and chamfer: round or bevel edges

```yaml
- fillet: Corner fillets
  edges: edges(parallel=Z, within=Plate.sides)
  count: 4                     # required: how many edges the rule must pick
  radius: 3
- chamfer: Top chamfer
  edges: edges(circle, d=10, max=Z)
  count: 1
  distance: 0.5
```

### shell: hollow a body, removing the picked faces

```yaml
- shell: Hollow
  faces: Box.top               # the open face(s)
  count: 1
  thickness: 2                 # wall left inside the original outside
```

### pattern and circular_pattern: copy features (or bodies)

```yaml
- pattern: Hole grid
  features: [Grid hole]        # or bodies: [Pin]
  direction: X                 # X, Y, Z with optional + or -
  count: 5                     # including the original
  spacing: 8
  direction2: Y                # optional second direction: all three or none
  count2: 3
  spacing2: 8
- circular_pattern: Bolt circle
  features: [Bolt hole]
  axis: Z                      # through the origin
  count: 6                     # including the original
  angle: 360                   # default 360 = full circle, evenly spaced
```

- `features:` copies what those features did (a hole copy is a hole, an extrude copy joins). Patternable kinds: extrude, cut, revolve, hole, pattern, circular_pattern, mirror.
- `bodies:` makes new bodies named `<feature> 1`, `<feature> 2`, ...
- With `angle` below 360, the copies are spread from 0 to `angle` inclusive.

### mirror

```yaml
- mirror: Tab mirror
  features: [Tab]              # or bodies: [Clip] (adds a body named after the mirror; join: true merges it)
  plane: YZ                    # XY, XZ or YZ, through the origin
```

### combine: boolean between bodies

```yaml
- combine: Join flange
  target: Spacer
  tools: [Flange]
  op: join                     # join | cut | intersect
  keep_tools: false            # default: tool bodies disappear
```

### loft (native only)

`- loft: Neck` / `sketches: [Low, High]`: one outline each, no holes. It builds natively, but the Fusion export turns everything from it on into a plain STEP body. Avoid it unless asked.

## Picking faces and edges (selectors)

Never refer to a face or edge by number. A rule picks by what the geometry is, and every fillet, chamfer and shell states `count`: a rule that matches nothing (`selector_no_match`) or a different number (`selector_count`) is an error that lists what was found.

**Face groups of a feature**, written `Feature.group`:

| Group | Faces |
|---|---|
| `top` `bottom` `right` `left` `back` `front` | flat faces the feature made facing +Z, -Z, +X, -X, +Y, -Y (still found after later features trim or merge them) |
| `start` `end` `sides` | extrude and cut only: the face at the sketch plane, the far face, and the side walls |
| `walls` | hole only: the round (and cone) walls |
| `faces` | every face the feature made (fillet, chamfer, shell, pattern: the new faces) |

`Plate.top` is every upward flat face lying on a plane of one of Plate's faces. After a hole through it, it is still one face (with holes). After a tab extruded on it, the part of it still showing.

**Trap: a feature joined on top of another also owns the plane it stands on.** A hub extruded from `Disc.top` has its own bottom face at the disc's top, so `Hub.top` matches the hub's top *and* the disc's top around it (2 faces). For the far face of an extrude use `Hub.end`; for the face it started from, `Hub.start`.

**Filter rules**, `faces(...)` and `edges(...)`, filters separated by commas, all must hold:

| Filter | Meaning |
|---|---|
| `planar`, `cylindrical`, `conical` | face type |
| `line`, `circle`, `arc`, `circular` | edge type (`circle` = full circle, `circular` = circle or arc) |
| `parallel=Z` | edges running along Z; flat faces whose normal is along Z; round faces with their axis along Z; circles lying in a plane square to Z |
| `perpendicular=Z` | edges square to Z (horizontal edges); faces whose normal is square to Z |
| `normal=+Z` | flat faces facing +Z (sign required) |
| `r=2.2`, `d=hole_d` | radius or diameter of a circle, arc or round face (expressions allowed) |
| `of=Plate.sides` | edges touching at least one face of that group (faces: belonging to it) |
| `within=Plate.sides` | edges whose faces all belong to that group |
| `max=Z`, `min=Z` | keep only the items with the highest or lowest centre along that axis (applied last) |

A YAML list of rules is their union: `edges: [edges(circle, d=10, max=Z), edges(circle, d=10, min=Z)]`.

Patterns that work:

```yaml
edges(parallel=Z, within=Plate.sides)        # the 4 vertical corner edges of a rectangular plate
edges(parallel=Z)                            # every vertical edge (on a plain box: 4)
edges(of=Plate.top)                          # every edge around the top face (box: 4, plus hole rims)
edges(line, of=Plate.top)                    # only the straight top edges (box: 4)
edges(circle, d=hole_d, max=Z)               # the top rim of every hole of that size
edges(line, perpendicular=Z, of=Hex bore.sides)   # both end outlines of a hex bore (12)
faces(normal=+Z, max=Z)                      # the highest flat upward face(s)
```

Count carefully before you write `count`: a slot or a hole cut through a plate adds edges and faces; a fillet adds faces. If unsure, build without the fillet first, then add it and read the error, which says how many the rule matched.

## Bodies

Most parts are one body and never mention bodies. Several bodies appear with `op: new`, `bodies:` patterns and mirrors. When there are several, every feature that changes one (`extrude` joins, `cut`, `fillet`, `chamfer`, `shell`) needs `body: Name`. A `hole` works on the body its sketch face is on. `combine` merges them.

## Errors and fixes

Every error is JSON: `{"ok": false, "error": {"code", "message", ...}}`. The message names the feature and field.

| Code | Meaning | Fix |
|---|---|---|
| `bad_yaml` | not valid YAML | check indentation; quote text that has `:` or `#` |
| `bad_feature` | a feature does not start with `kind: Name` | `- extrude: Plate`, kind first |
| `bad_field` | unknown, missing or wrong-valued field; or a pair rule (`distance` or `through_all`; `plane` or `on`; `features` or `bodies`) | use the field names above exactly |
| `bad_entity` | a sketch entity is malformed | one entity kind per list item; `circle` needs `d` or `r`; `rect` needs `center` or `corner` |
| `unknown_param` | a name that is not a parameter (or used before it is defined) | define it in `params`, above where it is used |
| `bad_units` | expression has the wrong unit (area, angle + length, length in a count) | fix the arithmetic; counts use `''` parameters |
| `bad_param_name`, `duplicate_param`, `duplicate_feature`, `bad_feature_name` | naming | rename |
| `unknown_feature`, `wrong_feature_kind` | a reference to a feature that is not above, or is the wrong kind | order features; `sketch:` must name a sketch |
| `sketch_not_closed` | an open end at the given point | make ends meet with identical coordinates |
| `outlines_touch` | two outlines touch or cross | separate them, or draw one combined outline with lines and arcs |
| `no_profile` | the sketch has no closed outline | add one; points alone only work for holes |
| `face_not_square` | `on:` face does not face along X, Y or Z | sketch on a base plane or a `plane` feature |
| `hole_needs_face`, `no_points`, `hole_sketch_curves` | hole sketch problems | hole sketches are `on:` a face and hold only points |
| `selector_no_match`, `selector_count` | a rule picked nothing, or not `count` items; `matched` says how many | fix the rule or the count |
| `bad_selector` | rule syntax, unknown group or filter | groups and filters are listed above |
| `split_body` | the result is in separate pieces | make the pieces touch, or use `op: new` for a separate body |
| `empty_result` | a cut removed everything | check direction and position |
| `which_body`, `unknown_body`, `no_body` | several bodies and no `body:`; wrong name; nothing to work on yet | add `body: Name` |
| `kernel_failed` | the geometry kernel could not make a fillet, chamfer or shell | smaller size, fewer edges, or fillet before cutting nearby features |
| `bad_value`, `bad_count` | a size of 0 or less, an angle out of range, a count that is not a whole number | fix the value |

## Checking the result

`jig build part.yaml` returns `volume_mm3`, `bbox_mm` as `[xmin, ymin, zmin, xmax, ymax, zmax]`, `faces` and `bodies`. Add `--features` to see volume and faces after each feature, which shows the first feature that went wrong. `--set name=value` tries a parameter change without editing the file. Compare the volume and box with a hand estimate before calling a part done.
