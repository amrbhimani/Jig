# Part format: every field, and the features beyond the core

The core (`SKILL.md`) explains the skeleton, sketches, `extrude` and `cut`. This page explains the rest. Face and edge rules for `fillet`, `chamfer`, `shell` and `on:` are in `selectors.md`. Engine errors `bad_part`, `bad_field` and `bad_feature` point here: the field names below are exactly what the engine accepts, and any other name is an error.

**The file:** `jig_part` (0, or left out), `name`, `description`, `material`, `print_orientation` (`bed_normal`, `bed_x`, `reason`), `params` (each `name`, `value`, `unit`, `comment`), `features`. Nothing else.

**Every feature kind and its fields** (each feature also starts with its kind and name: `- extrude: Plate`):

| Kind | Fields |
|---|---|
| `plane` | `base`, `offset` |
| `sketch` | `plane` or `on`, `entities` (`point`, `line`, `arc`, `circle`, `rect`, `slot`, `polygon`) |
| `extrude` | `sketch`, `distance`, `direction`, `op`, `body` |
| `cut` | `sketch`, `distance` or `through_all`, `direction`, `body` |
| `revolve` | `sketch`, `axis`, `angle`, `op`, `body` |
| `hole` | `sketch`, `d`, `depth` or `through_all`, `counterbore` (`d`, `depth`), `countersink` (`d`, `angle`), `body` |
| `fillet` | `edges`, `count`, `radius`, `body` |
| `chamfer` | `edges`, `count`, `distance`, `body` |
| `shell` | `faces`, `count`, `thickness`, `body` |
| `pattern` | `features` or `bodies`, `direction`, `count`, `spacing`, `direction2`, `count2`, `spacing2` |
| `circular_pattern` | `features` or `bodies`, `axis`, `count`, `angle` |
| `mirror` | `features` or `bodies`, `plane`, `join` |
| `combine` | `target`, `tools`, `op` (`join`, `cut`, `intersect`), `keep_tools` |
| `loft` | `sketches`, `op`, `body` |

`op` is `new`, `join`, `cut` or `intersect` unless the row says otherwise. Entities: `circle` takes `center` and `d` or `r`; `rect` takes `size` and `center` or `corner`; `line` and `slot` take `from` and `to` (`slot` also `width`); `arc` takes `from`, `to` and `center`; `polygon` takes `center`, `sides`, and `across_flats` or `d`, with an optional `angle`.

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

## Bodies

Most parts are one body and never mention bodies. Several bodies appear with `op: new`, `bodies:` patterns and mirrors. When there are several, every feature that changes one (`extrude` joins, `cut`, `fillet`, `chamfer`, `shell`) needs `body: Name`. A `hole` works on the body its sketch face is on. `combine` merges them.
