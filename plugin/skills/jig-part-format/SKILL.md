---
name: jig-part-format
description: "Reference for writing and debugging Jig part files (.yaml feature lists that `jig build` builds headlessly). Use it whenever you write or fix a part file; its references/ pages hold the less common features, the face and edge rules and the error table."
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

### Other features (open `references/features.md` before you write one)

| Kind | Does | Required |
|---|---|---|
| `revolve` | turns a profile round X, Y or Z | `sketch`, `axis`; `angle` (default 360) |
| `hole` | round holes at the `point`s of a hole sketch `on:` a face | `sketch`, `d`, `through_all` or `depth`; optional `counterbore` / `countersink` |
| `fillet`, `chamfer` | round or bevel edges | `edges` (a rule), `count`, `radius` / `distance` |
| `shell` | hollow a body, opening the picked faces | `faces`, `count`, `thickness` |
| `pattern`, `circular_pattern` | copy features or bodies in a line or round an axis | `features` or `bodies`, `count` (with the original), `direction` + `spacing` / `axis` |
| `mirror` | mirror features or bodies in XY, XZ or YZ | `features` or `bodies`, `plane` |
| `combine` | join, cut or intersect bodies | `target`, `tools`, `op` |
| `loft` | avoid unless asked: the Fusion export flattens it | |

Several bodies (from `op: new`, `bodies:` patterns, mirrors) change the rules: every feature that changes one needs `body: Name` (`references/features.md`, "Bodies"). Most parts are one body and never mention bodies.

## Picking faces and edges

Never refer to a face or edge by number. `Feature.group` picks a feature's faces: `top` `bottom` `right` `left` `back` `front` (flat faces facing +Z, -Z, +X, -X, +Y, -Y), `start` `end` `sides` (extrude and cut), `walls` (hole), `faces` (all). Rules like `edges(parallel=Z, within=Plate.sides)` filter by type and direction. Every fillet, chamfer and shell states `count`, and a rule that picks a different number is an error that says how many it found. **Before you write any `edges(...)` / `faces(...)` rule or a `count`, open `references/selectors.md`**: it has the filters, the traps (a feature joined on another also owns the plane it stands on: use `Hub.end`, not `Hub.top`) and patterns that work.

## Errors

Every error is JSON: `{"ok": false, "error": {"code", "message", ...}}`; the message names the feature and field. Fix from the message; if the fix is not plain, the table of codes and fixes is `references/errors.md`.

## Checking the result

`jig build part.yaml` returns `volume_mm3`, `bbox_mm` as `[xmin, ymin, zmin, xmax, ymax, zmax]`, `faces` and `bodies`. Add `--features` to see volume and faces after each feature, which shows the first feature that went wrong. `--set name=value` tries a parameter change without editing the file. Compare the volume and box with a hand estimate before calling a part done.
