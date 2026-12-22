# Jig robot snapshot format, version 1.1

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
team.json           named poses and parts that differ from the real robot (optional, 1.1)
notes/              the notes as written (markdown)
parts/<id>.step     exact geometry per unique component, as it arrived
cache/<id>.brep     OpenCascade BREP of the same shape, written by prepare
meshes/vertices.npy float32 (N, 3), every component's coarse mesh, part frame
meshes/triangles.npy uint32 (M, 3), indices local to each component's vertex block
fusion/             only in a Fusion import: what the import script wrote (below)
```

A Fusion import folder also holds `fusion/`: `scan.json` (everything the script read: the
assembly tree with placements in Fusion's own frame, documents and versions, bodies with
Fusion's numbers, joints, rigid groups, the up vector), `export-state.json` (which STEP files are
written, by part fingerprint), `progress.log` (one line per step, kept when a run is cut off),
`plan.json` (the plan the script last ran with) and, only after a sandbox hidden pass,
`hidden-pass.json`. Hidden parts arrive as `parts/<id>.b<n>.stl`, one per solid body. `prepare` turns
`scan.json` into `manifest.json`, `structure.json` and `motion.json` first, so a raw Fusion
import holds only `fusion/` and `parts/`. A re-import with `previous` copies unchanged parts'
STEP files from the earlier import; `jig fusion-import-changes OLD NEW` says what changed.

## Stages

- `raw`: JSON plus STEP files, as an importer writes them.
- `ready`: `prepare` has written the BREP cache, the meshes, the links and each joint's
  `moves`, and recorded any problems in `manifest.issues`. The loader refuses a raw snapshot
  (`snapshot_not_prepared`).
- `incomplete`: `prepare` ran but no component that has bodies has readable geometry (a Fusion
  import whose parts were never exported). `prepare` reports it as the error `no_geometry`, `info`
  shows the stage with a `fix`, and the loader refuses it (`snapshot_incomplete`). A snapshot
  where only some parts lack geometry is `ready`; `prepare` and `info` count them and give the fix.

## manifest.json

| Field | Meaning |
|---|---|
| `format`, `format_version` | `"jig-robot-snapshot"`, `"1.1"`. A different major version is refused. Snapshots of an earlier 1.x load in later versions of Jig, not the other way round: a file with a field the version does not know is refused (`snapshot_newer`, which names the field). |
| `robot_name`, `source_application`, `importer` | What was imported and by what. |
| `documents[]` | Each source document: `key`, `name`, `version`, `saved_at`, `fusion_id`, `is_root`. Exactly one root. |
| `imported_at` | When the import ran (ISO 8601, passed in). |
| `default_material` | The material the source gives new bodies, so the audit can flag parts left at it. |
| `issues[]` | `code`, `message` and the component, occurrence or joint concerned. |
| `mesh_tolerance_mm`, `mesh_angular_tolerance_deg` | How coarse the meshes are. |
| `source_up_axis` | Up in the source CAD's own frame (`"+y"` for a Fusion design made Y-up), read from its top view. Null for native snapshots. |
| `source_to_robot` | 16 floats: the rotation applied to every source placement, point and axis to make z up. A Y-up Fusion design maps (x, y, z) to (x, -z, y), so its front view (+z) faces -y. |

## structure.json

`components[]`, one per unique part:

| Field | Meaning |
|---|---|
| `id`, `name`, `description` | |
| `part_number` | Parsed goBILDA or REV number (`vendor`, `sku`, `series`, `kind`, `attributes`), or null. |
| `document`, `linked` | Which source document holds it, and whether it is linked in from there (not editable here). |
| `bodies[]` | `name`, `material` (null: none recorded), `density_g_per_cm3`, `mass_g`, `volume_mm3`, `hidden`. |
| `geometry` | `step`, `brep` (relative paths), `mesh` (offsets into the mesh arrays, and the mesh's part-frame box) and, from 1.1, `box_min_mm` / `box_max_mm`: the exact part's part-frame box grown by 1e-6 mm, so it always contains the part; `faces_not_meshed`: how many of its faces the kernel could not mesh, which are missing from the coarse mesh (null when not recorded; the audit covers them itself, see docs/modules/audit.md). Null for a pure sub-assembly. A mesh-only part has `stl` (one file per solid body) instead of `step`, `mesh_only: true` and `mesh_deviation_mm`: its BREP is a polyhedral solid sewn from the triangles, good to that deviation, with no exact faces or holes. |
| `source` | The source CAD's own numbers for the part: `volume_mm3`, `bbox_min_mm`, `bbox_max_mm`, `face_count`, `com_mm`, `mass_g`, `area_mm2`. `verify` recomputes these. |
| `source_id` | The source CAD's persistent component id (Fusion's `Component.id`); the same part across re-imports. |
| `fingerprint` | Hash of the source's own numbers (body names, materials, volumes, areas, faces, box). It changes when the part's geometry does; a re-import fetches only parts whose fingerprint changed. |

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

## team.json (1.1, optional)

What the team knows that the CAD does not show. Written by `jig snapshot poses`,
`jig snapshot differs` and `jig snapshot field` (and by `prepare`, for proposed field components), never by the import script; a re-import should copy it from the previous one.

| Field | Meaning |
|---|---|
| `poses[]` | Named poses: `name` (unique), `kind` (`starting`, `deployed` or `other`; at most one `starting`), `values` (joint values, the same form as a pose), `description`, `source`. The audit checks each pose the CAD can reach, measures the starting size in the `starting` pose, and reports a named pose it cannot reach (an unknown joint, a value outside the limits) as the unknown `named_pose_not_modelled`. With rules that limit the starting size and no `starting` pose, it says so (`starting_pose_not_named`). |
| `differs[]` | Parts known to differ from the real robot: `occurrence`, `reason` (free text), `noted_by`, `noted_at`. The audit reports every finding on such a part with the reason, and an entry naming an occurrence that is not in the snapshot as `differs_unknown_occurrence`. |
| `field[]` | Field components, not the robot (floor tiles): `occurrence`, `rule` (`by hand`, or the proposal rule that fired), `marked_by` (`user`, or `proposed` when `prepare` marked it and nobody has confirmed). The loader tags these occurrences and everything inside them `field`; the audit leaves field parts out of the robot's size, mass and rules and takes their top as the floor. `prepare` proposes them for an import only while `field` and `not_field` are both empty: grounded and named field or tile, or grounded and wider than 1.25 x the starting-size limit. Written by `jig snapshot field`. |
| `not_field[]` | Occurrence ids the team says are robot, though tagged or proposed as field (`jig snapshot field --remove`); a re-prepare never proposes them again. |

## Version history

- **1.1**: `team.json` (named poses, differs-from-real-robot); conservative part boxes in
  `geometry.box_min_mm` / `box_max_mm`. A 1.0 snapshot still loads: with no team file there
  are no named poses and nothing marked as differing, and with no exact box the loader uses
  the mesh box grown by the mesh tolerance (`manifest.mesh_tolerance_mm`, 0.5 mm if absent),
  which also contains the part unless the mesh has a gap (the audit then says that the snapshot
  has to be prepared again). `geometry.faces_not_meshed` was added later within 1.1. The loader also gives the kinematic roots
  (`kinematic_roots()`) and the joint tree (`joint_tree()`) as public API, and every loader,
  overlay and kinematics error carries a `fix`. A folder without `manifest.json` is refused
  as `not_a_snapshot`, naming what the folder holds.
- **1.0**: first version.

## Checking the import

`jig snapshot verify <dir> [--source brep|step|both]` reads each part's stored geometry and
recomputes volume (0.01 % relative), bounding box (0.01 mm), face count (exact), centre of
mass (0.01 mm) and body count (exact) against `source`, listing every disagreeing part.

## Fusion import issues

Codes the Fusion import adds to `manifest.issues` (besides `prepare`'s own): `geometry_not_exported`
(no geometry yet: run the script again), `geometry_mesh_only` (a hidden part that came across as
a triangle mesh; checks on it are approximate), `bodies_and_children` (a component with
its own bodies and sub-components), `surface_bodies` and `mesh_bodies` (not imported),
`root_bodies` (bodies in the root component, not imported), `linked_out_of_date` (an older
version of a linked document is in use), `occurrence_suppressed`, `joint_type_unknown`,
`joint_side_not_imported` (a joint to the root component or to something the scan did not see),
`joint_name_repeated`, `joint_locked`, `joint_unhealthy`, `joint_no_limits` (a degree of freedom
with no limit, or only one), `joint_in_shared_subassembly` (Fusion moves every copy together;
the snapshot moves each on its own), `joint_without_geometry`, `rigid_group_suppressed`,
`rigid_group_unknown_occurrence`.

## What version 1.1 does not hold yet

- Fusion position snapshots (named poses are typed by the team into `team.json`).
- Contact sets, motion links between joints (gear ratios), and joint drive relationships.
- Materials per face or appearance; materials are per body.
- Sketches, construction geometry, parameters and the timeline.
- Multi-dof joints are stored and posed, but only revolute and slider are exercised by the
  test robot.
- A continuous joint is written with limits 0..360 by the test robot; a real import of a joint
  with no limits writes `limits: "none"`.
- Whether a Fusion rigid group was made with "include children" (Fusion's API does not say).
- Part numbers and descriptions typed into Fusion's component properties, unless the import
  script is written with `--read-properties` (about 1 s per part); part numbers are parsed
  from names either way.
