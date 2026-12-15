# Jig robot snapshot format, version 1.0

A snapshot is a folder holding one robot as it stood in the source CAD at import time
(spec 6.1). The pydantic models in `models.py` are the definitive schema; this page explains
them. Every JSON model rejects unknown fields, so a typo fails loudly.

## Conventions

- Units: millimetres, degrees, grams. Stated in `manifest.units` and in the field names
  (`_mm`, `_deg`, `_g`, `_mm3`).
- Robot frame: z up (`manifest.up_axis = "+z"`), the field tiles' top face at z = 0. In the
  test robot, x runs across the robot (right is +x) and y runs from front (-y) to back (+y).
- Placements: 16 floats, a row-major 4x4 matrix taking the part frame to the robot frame in
  the saved pose. The last row is `0 0 0 1`. Placements are absolute (robot frame), not
  relative to the parent.
- Ids: occurrence ids are full paths in Fusion style, `"Transfer:1+Shaft B:1"`. Component ids
  match `^[a-z0-9][a-z0-9._-]{0,127}$` and name the geometry files.
- Nothing in the snapshot reads the clock. `imported_at` is passed in by the caller, so the
  same input gives the same JSON.

## Layout

```
manifest.json       format, version, stage, units, provenance, import issues
structure.json      components (unique parts) and occurrences (instances)
motion.json         joints, rigid groups, links (derived)
notes.json          team notes and the checkable claims in them (optional)
notes/              the notes as written (markdown)
parts/<id>.step     exact geometry per unique component, as it arrived
cache/<id>.brep     OpenCascade BREP of the same shape, written by prepare
meshes/vertices.npy float32 (N, 3), every component's coarse mesh, part frame
meshes/triangles.npy uint32 (M, 3), indices local to each component's vertex block
```

## Stages

- `raw`: JSON plus STEP files, as an importer writes them.
- `ready`: `prepare` has written the BREP cache, the meshes, the links and each joint's
  `moves`, and recorded any problems in `manifest.issues`. The loader refuses a raw snapshot
  (`snapshot_not_prepared`).

## manifest.json

| Field | Meaning |
|---|---|
| `format`, `format_version` | `"jig-robot-snapshot"`, `"1.0"`. A different major version is refused. |
| `robot_name`, `source_application`, `importer` | What was imported and by what. |
| `documents[]` | Each source document: `key`, `name`, `version`, `saved_at`, `fusion_id`, `is_root`. Exactly one root. |
| `imported_at` | When the import ran (ISO 8601, passed in). |
| `default_material` | The material the source gives new bodies, so the audit can flag parts left at it. |
| `issues[]` | `code`, `message` and the component, occurrence or joint concerned. |
| `mesh_tolerance_mm`, `mesh_angular_tolerance_deg` | How coarse the meshes are. |

## structure.json

`components[]`, one per unique part:

| Field | Meaning |
|---|---|
| `id`, `name`, `description` | |
| `part_number` | Parsed goBILDA or REV number (`vendor`, `sku`, `series`, `kind`, `attributes`), or null. |
| `document`, `linked` | Which source document holds it, and whether it is linked in from there (not editable here). |
| `bodies[]` | `name`, `material` (null: none recorded), `density_g_per_cm3`, `mass_g`, `volume_mm3`, `hidden`. |
| `geometry` | `step`, `brep` (relative paths) and `mesh` (offsets into the mesh arrays, and the mesh's part-frame box). Null for a pure sub-assembly. |
| `source` | The source CAD's own numbers for the part: `volume_mm3`, `bbox_min_mm`, `bbox_max_mm`, `face_count`, `com_mm`, `mass_g`, `area_mm2`. `verify` recomputes these. |

`occurrences[]`, one per instance, parents before children:

| Field | Meaning |
|---|---|
| `id`, `name`, `component`, `parent` | |
| `placement` | See conventions. |
| `hidden` | Not visible in the saved view (its own light bulb or a parent's). Still present and still checked. |
| `grounded` | Fixed in place in the source. |
| `tags` | `"field"`: not part of the robot (tiles). `"reference"`: spare or reference geometry. |

## motion.json

`joints[]`:

| Field | Meaning |
|---|---|
| `name`, `type` | `rigid`, `revolute`, `slider`, `cylindrical`, `pin_slot`, `planar`, `ball`. |
| `occurrence_one`, `occurrence_two` | The two sides. With no ground on either side, one moves relative to two (Fusion's convention); otherwise the grounded side stays put. |
| `dofs[]` | One per degree of freedom, in the robot frame of the saved pose. `rotate`: `axis`, `origin_mm`, `value_deg`, `min_deg`, `max_deg`. `slide`: `axis`, `value_mm`, `min_mm`, `max_mm`. Each has `limits`: `both`, `min_only`, `max_only` or `none`, so a missing limit is always explicit. |
| `suppressed`, `as_built` | |
| `moves` | Occurrences that move when this joint moves (derived by prepare). |

The pattern of dofs per type is checked: revolute has one rotate, slider one slide,
cylindrical and pin-slot one of each, planar two slides and a rotate, ball three rotates.

`rigid_groups[]`: `name`, `occurrences` that move as one.

`links[]` (derived): sets of occurrences that move together. Rigid joints and rigid groups
join occurrences into links; a child occurrence rides with its parent unless it sits on a
non-rigid joint of its own.

### Forward kinematics

A pose gives joint values (absolute, not offsets): `{"Lift": 100, "Turret": 90}`, or for a
multi-dof joint `{"Cyl": {"rotation": 90, "slide": 5}}`. Each joint's motion is the move from
its saved value about its saved axis (translations, then rotations). Starting from the
grounded links, each link's motion is its parent link's motion times the joint's motion, so
nested mechanisms compose. Values outside the limits raise `joint_value_out_of_limits`; a
joint in a closed loop raises `closed_loop` when moved on its own.

## notes.json

`notes[]`: `id`, `file` (under `notes/`), `title`, `author`, `written_at`, and `claims[]`. A
claim is one checkable sentence: `text`, `quantity`, one of `value_mm`, `value_deg`, `value_g`
or `count`, `refers_to` (occurrence ids), `how_to_measure`. Notes may be stale; the audit
compares claims with the CAD.

## Checking the import

`jig snapshot verify <dir> [--source brep|step|both]` reads each part's stored geometry and
recomputes volume (0.01 % relative), bounding box (0.01 mm), face count (exact), centre of
mass (0.01 mm) and body count (exact) against `source`, listing every disagreeing part.

## What version 1.0 does not hold yet

- Named poses and Fusion position snapshots (only the saved pose and joint values).
- Contact sets, motion links between joints (gear ratios), and joint drive relationships.
- Materials per face or appearance; materials are per body.
- Sketches, construction geometry, parameters and the timeline.
- Multi-dof joints are stored and posed, but only revolute and slider are exercised by the
  test robot.
- A continuous joint is written with limits 0..360 by the test robot; a real import of a joint
  with no limits writes `limits: "none"`.
