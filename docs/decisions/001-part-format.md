# 001: Part format v0

Status: accepted for the first slice (December 2026). Owner: jig.part.

## The choice

A part is one YAML file. It has four parts: a header, named parameters, then an ordered list of features. The same file drives two things: the native build (build123d on OpenCascade), and a Fusion script that rebuilds the part as a real parametric timeline.

```yaml
jig_part: 0
name: Motor bracket
material: PETG
params:
  - {name: plate_t, value: 4, unit: mm, comment: Plate thickness}
  - {name: corner_r, value: 4, unit: mm, comment: Plate corner fillet radius}
features:
  - sketch: Plate profile          # the first key is the kind, its value the feature's name
    plane: XY
    entities:
      - rect: {center: [0, 0], size: [plate_w, plate_h]}
  - extrude: Plate
    sketch: Plate profile
    distance: plate_t
  - sketch: Slot profile
    on: Plate.top                  # a face picked by rule, never by index
    entities:
      - slot: {from: [-slot_len / 2, slot_y], to: [slot_len / 2, slot_y], width: slot_w}
  - fillet: Corner fillets
    edges: edges(parallel=Z, within=Plate.sides)
    count: 4                       # required: a wrong count is an error, not a guess
    radius: corner_r
```

Rules:

- **Feature names are the contract.**
  - Each feature has a plain name, and names are unique.
  - The Fusion timeline uses the same names, in the same order.
- **Sizes are expressions.**
  - They use parameters, numbers and `+ - * /`, with brackets.
  - Units are checked: a length times a length is not a length.
  - A bare number takes the unit of the field it sits in.
- **Geometry is picked by rules, not indices.**
  - `Feature.top|bottom|left|right|front|back|start|end|sides|walls|faces` picks faces by group.
  - `faces(...)` and `edges(...)` pick by filters: type, direction, radius or diameter, `of=` / `within=` a group, and `max=` / `min=` along an axis.
  - Every pick states its `count`.
  - No match raises `selector_no_match`; a wrong count raises `selector_count`. Each error lists what was found.
- **Sketch regions:**
  - Regions follow even-odd nesting, and outlines may not touch.
  - Every line and arc must belong to a closed outline.
- **The v1 feature set (spec 6.6):** plane, sketch, extrude, cut, revolve, hole (with counterbore or countersink), fillet, chamfer, shell, pattern (1 or 2 directions), circular pattern, mirror and combine.
  - Loft builds natively but is marked "not in Fusion". The Fusion script replaces the bodies from that feature on with a STEP import, and says which feature caused it.

## Alternatives tried, and why they lost

| Tried | What happened | Chosen instead |
|---|---|---|
| Find the kind by looking for any known kind key in the mapping | Failed on the first example: `plane` is both a feature kind and a sketch field | The first key is the kind |
| Plain `yaml.safe_load` | YAML 1.1 reads `on:` as `True`, so `on: Plate.top` became `{True: ...}` | Own loader: only `true`/`false` are booleans |
| Point projection to test "face lies on a group's surface", with each tool face meshed for its normal | Correct, but 0.61 s of a 0.77 s fillet-only rebuild went there (each call re-meshed every tool face) | Planes compared analytically (normal and offset); cylinders and cones by axis, radius and apex; projection kept for other surfaces |
| `list()` over OCP's edge-to-face list in `edges(within=...)` | About 4 ms per edge; 0.30 s of the same rebuild | A one-time edge-to-face map, read with `First()`/`Last()` |
| Fusion sketch: dimension every point from the origin | `VCS_SKETCH_OVER_CONSTRAINTS` once two points share an X or Y. Shown in scratch documents: the second same-orientation dimension is refused | The first point gets the dimension; later points get a horizontal or vertical alignment with it |
| Fusion slot with an `equal` constraint on the two end arcs | The solver refused it | Two radial dimensions `(slot_w)/2`, plus four tangents |
| Fusion entities matched by creation order | Fusion's profile and edge order is not documented and changes between versions | Matched by geometric fingerprint: profiles by area and centroid, faces by area and centroid, edges by type, ends and mid-point (circles by centre and radius) |
| Minimum wall from mesh chord points | Thin false values at chord points | UV-grid samples on the exact surface. Still labelled approximate (an upper bound), because samples near wedge edges can read low |

## Measurements

Machine: Apple-silicon Mac, Fusion 2707.1.23, build123d 0.14, Python 3.12.

### Size of the format

| Part | Features | YAML lines | YAML bytes | Generated Fusion script, bytes (part-specific plan) |
|---|---|---|---|---|
| motor-bracket | 11 | 65 | 2,313 | 44,325 (5,587) |
| motor-plate | 11 | 65 | 2,146 | 43,722 (4,984) |
| pulley-blank | 9 | 59 | 2,547 | 46,580 (7,842) |
| spacer | 6 | 38 | 1,247 | 41,338 (2,600) |
| fence-wall | 8 | 70 | 3,497 | 45,586 (6,848) |
| electronics-cup | 6 | 41 | 1,366 | 41,714 (2,976) |
| coverage-block | 21 | 115 | 3,825 | 48,997 (8,446) |

The Fusion runtime is a constant 40.6 KB (38.7 KB when the first six were written) that no agent writes or reads. An agent writes only the YAML: about 600 tokens for the bracket. No hand-written Fusion baseline was measured here, so no token ratio is claimed.

### Native build times

The cache key of each feature is a hash of: the previous key, the feature's own text, and the values of the parameters it names.

| Measure | Result | Spec §10 target |
|---|---|---|
| Rebuild after one parameter change, bracket, warm process | `corner_r` 0.026 s (1 feature rerun), `tab_h` 0.081 s (3), `hole_d` 0.30 s (8), `plate_t` 0.35 s (10) | under 1 s: met |
| Same rebuilds before the selector speed-up | 0.79 / 0.86 / 1.35 / 1.44 s | |
| Rebuild with nothing changed (all cached) | 0.003–0.007 s | |
| First build in a fresh process | 2.7 s for the bracket, mostly OpenCascade's first-use loading; later parts 0.07–0.29 s each | |
| `jig build` command end to end, bracket | 4.5 s wall, 449 MB peak memory | |

### Fusion and native agreement

Every part was exported to Fusion through the MCP, one script at a time, as a new document in the sandbox `export-checks` folder. Each script printed its self-check after every feature. The rows below compare every feature, not only the last.

| Part | Worst volume difference (relative) | Worst bbox difference (mm) | Faces (native/Fusion) | Sketches fully constrained | Fusion: features / total (s) |
|---|---|---|---|---|---|
| motor-bracket | 5.5e-15 | 3.6e-15 | 41/41 | 4/4 | 0.87 / 17.0 |
| motor-plate | 3.4e-15 | 3.6e-15 | 27/27 | 4/4 | 0.13 / 17.6 |
| pulley-blank | 7.4e-14 | 3.6e-15 | 88/88 | 3/3 | 0.17 / 16.1 |
| spacer | 4.3e-14 | 0 | 7/7 | 2/2 | 0.04 / 4.5 |
| fence-wall | 1.7e-15 | 1.4e-14 | 18/18 | 4/4 | 0.19 / 5.3 |
| electronics-cup | 4.0e-16 | 0 | 23/23 | 2/2 | 0.10 / 6.0 |
| loft-fallback (STEP from "Neck") | 2.7e-11 | 1.0e-7 | 12/12 | 3/3 | 0.14 / 8.1 |
| coverage-block (21 features, 7 bodies) | 7.8e-15 | 8.9e-16 | 63/63 | 7/7 | 0.40 / 12.6 |

The targets were 1e-4 relative volume, 0.001 mm bbox and identical face counts. Most of the total time is the cloud save: 2–16 s, varying from run to run (the last three runs, made one after another, each took about 15 s). Building the features takes under 0.5 s. The 21-feature coverage block is the spec's 20-feature case: 12.6 s including the self-check, against a 60 s target. The time per MCP call adds about 2–4 s.

The coverage block exists because the five bench parts never used some Fusion paths. Running it found two runtime bugs, both fixed before the run recorded above:
- A one-direction rectangular pattern kept Fusion's default second row, giving 9 copies instead of 3.
- Bodies made by a pattern were named from `feature.bodies`. That list also contains the source body, so the names were wrong. New bodies are now matched to the native copies by volume and centre of mass.

Points probed with `pointContainment` agree with `jig measure --point` on both sides of the half revolve.

**Live parameter check (bracket).** `corner_r` was changed 4 → 3 and `tab_h` 20 → 26 in the saved Fusion document. Fusion recomputed to 9546.336361 mm³, against 9546.336361 natively (difference below 1e-9 relative), with 41 faces and no unhealthy features. The parameters were then restored, and the part returned to 8946.300956 mm³.

## Consequences

- **Selectors.** A selector must keep working when geometry merges. `lies_on` tests the whole underlying surface, so a face that `clean()` merged with a flush neighbour still belongs to its group.
- **Format change.** A new feature kind costs three things: a schema model, a native builder method, and a Fusion `do_<kind>` with a fingerprint match. Until the Fusion method exists, the feature falls back to STEP.
- **Files.** The runtime reads `jig-local.json` by absolute path when it runs. Sandbox names never enter the generated script or the repository.
