# jig.snapshot and jig.testrobot: hand-over

## Loader API as the audit will use it

```python
from jig.snapshot.loader import load
snap = load("robot/snapshot")            # JSON + memory-mapped meshes; ~0.12 s for 1,000 occurrences
snap.manifest / snap.structure / snap.motion / snap.notes     # pydantic models (FORMAT.md)
snap.components[id], snap.occurrences[id], snap.joints[name]  # dicts
snap.find("Shooter Hood")                # occurrence ids by substring
pose = {"Lift": 100, "Turret": 90}       # absolute joint values; multi-dof: {"Cyl": {"rotation": 90, "slide": 5}}
snap.iter_occurrences(pose, geometry_only=True, include_hidden=True, exclude_tags=("field", "reference"))
snap.placement(occ_id, pose)             # 4x4 numpy, robot frame (mm, z up, tile top z=0)
snap.moved_by("Lift"); snap.move_joint("Lift", 100, pose=base)   # -> {occ_id: new 4x4} for what moved
snap.mesh(occ_id, pose)                  # (verts float64 robot frame, tris)
snap.shape(occ_id, pose)                 # exact build123d Shape, robot frame (bounded LRU cache)
snap.near_point(p, d, pose); snap.near_box(lo, hi, d, pose); snap.near_occurrence(id, d, pose)
snap.candidate_pairs(d, pose)            # broad phase from the BVH (box distance <= d)
```

Format 1.1 (FORMAT.md has the version notes; 1.0 snapshots still load):

```python
snap.local_box(comp_id)                  # exact part box (Geometry.box_min_mm/box_max_mm); 1.0: mesh box grown by mesh_pad_mm
snap.box_sources                         # {"exact": n, "mesh_grown": n}
snap.kinematic_roots(); snap.joint_tree()   # public: grounded roots and TreeEdge(joint, parent, child, ...)
snap.poses; snap.starting_pose(); snap.named_pose("Intake deployed")   # team.json named poses
snap.differs                             # {occ_id: reason}: parts the team says differ from the real robot
```

`team.json` (optional) holds named poses (`kind` starting, deployed or other; `modelled: false`
for a pose the CAD cannot reach) and the parts that differ from the real robot, with a reason.
`jig snapshot poses DIR [list|set NAME J=v ...|remove NAME]`, `jig snapshot differs DIR`,
`jig snapshot tree DIR`, `jig snapshot pose DIR --name NAME`.

`jig snapshot measure DIR {find,joints,box,axes,planes,distance,near} ARGS` (jig.measure.robot):
find occurrences by name, a joint's axis, origin and limits, a part's box in a pose, its round
faces (shaft or bore, diameter, length), its planar faces, the exact distance between two parts,
and what is near a part. It replaces the plugin's robot_measure.py.

Errors are JigError, each with `fix`: joint_value_out_of_limits, closed_loop, unknown_joint,
unknown_occurrence, snapshot_not_prepared, snapshot_incomplete and no_geometry (prepare found no part
geometry: stage `incomplete`), joint_needs_named_values, not_a_snapshot (a folder
with no manifest.json, or a file).

Occurrence tags: "field" = tiles, "reference" = scale filler, "removed" = taken out by a brief
(overlay). Hidden parts are included by default.

## Test robot

Revision 3 (default): revision 2 with its bought parts drawn to their published sizes (Ø28 flanges
on the 16T pulleys, the 3614 Rhino wheel's 32 mm width, outer face kept) and no made-up part
numbers (goRAIL, belt and REX shaft lengths goBILDA does not sell are named without one), so the
parts check passes every numbered part. Revision 2 (`--revision 2`; the Fusion-recorded tests and
the example briefs use it): REX transfer shafts (7 mm across flats, corners on the 8 mm circle),
whips on shafts A and B trimmed to 36.5 mm, named poses Starting, Lift up and Intake deployed.
`--revision 1` is the robot built in the sandbox Fusion. The clean robot audits to zero findings
and zero unknowns; the faulty one scores 14/14 with numbers and nothing extra (fault 14,
`parts_mismatch`, keeps the pulleys unflanged; revisions 1 and 2 have 13 faults).

`jig testrobot make <dir> [--clean | --faults a,b] [--scale N] [--revision N]` writes `<dir>/snapshot`,
`<dir>/ground-truth.json` (14 faults with exact numbers, contact rules, clean claims) and
`<dir>/robot-definition.json` (neutral recipe data: box, cylinder, prism, union, cut).
A stand-in audit used by the tests is in engine/tests/testrobot/geomcheck.py.

## Importing a robot from Fusion (jig.fusion.importer)

The import is a script you run in Fusion through the MCP, then `jig snapshot prepare`:

```
jig fusion-import-script --doc-name "<robot document>" [--folder a/b] -o import.py   # into robots/<name>/ (git-ignored)
# run import.py with readOnly: true until its JIG_IMPORT line says remaining 0
jig snapshot prepare robots/<name>
jig snapshot verify robots/<name> --source both
```

- The read pass asserts the active document is the named, saved one and modifies nothing. The
  first run scans (about 0.1 s for 100 occurrences); each run then exports STEP files until its
  time budget (40 s) is spent. Runs resume from `fusion/export-state.json`.
- Fusion's STEP export leaves hidden geometry out, so the read pass writes hidden parts as STL,
  one file per body, within 0.02 mm (`--mesh-deviation-mm`); `prepare` makes them into solids
  (their coarse mesh and box come straight from the triangles) and marks the parts `mesh_only` (`--hidden-parts skip` leaves them out instead). Nothing changes in
  the document. `--hidden-pass` (exact, by temporary copies, ends in JIG_ROLLBACK and closes the
  document without saving) runs only on a document in the Jig work folder: the sandbox
  (jig-local.json) or the robot copy and work folder (jig-team.json). The script needs one of
  those files, reads it again in Fusion, and refuses any other document before changing it,
  leaving it open as it was; on a team's own document only the read pass is allowed.
- Keep the robot's hub active during the import: switching hubs closes its documents.
- Re-import: `--previous robots/<name>` (an earlier import of the same robot). Parts whose
  document version or fingerprint is unchanged are copied, not exported; `jig
  fusion-import-changes OLD NEW` lists changed documents and parts and what was fetched.
  Documents are matched by their Fusion data-file id (by name only when a scan has none), so a
  renamed document is reported as `renamed`, with the parts and occurrences in it matched to
  their old selves (`parts_renamed`, `occurrences_renamed`), not as everything added and removed.
- `jig fusion-candidates-script -o list.py` writes a read-only script that lists the team
  project's documents (names from jig-local.json at run time) into robots/candidates.json,
  opening nothing and switching back to the sandbox hub; run it until it says complete.

Python: `write_import_script`, `import_plan`, `convert` (scan.json to the raw snapshot JSON;
`prepare` calls it), `changes`, `write_candidates_script`, `read_scan`, `up_axis`, `to_robot_matrix`.
What the Fusion API gives and does not give is in docs/decisions/007-fusion-import.md.

## The test robot in Fusion (jig.testrobot.fusion)

`jig testrobot fusion-scripts <dir>/robot-definition.json <scripts>` writes three scripts that
build the robot in the sandbox `test-robot` folder: the linked "Turret" document, then the
root document's geometry, then its links, flags, joints and rigid groups. Each asserts the
sandbox hub, project and folder from jig-local.json and checks every placement against the
definition (1e-6 mm) before saving. Joint directions are found by creating the joint and
reading back the direction Fusion moves it; where only the reverse exists (the mirrored left
drive modules), the joint is made reversed with negated limits.

`jig testrobot fusion-motion-script <definition> -o motion.py --out motion.json` writes the
motion check (readOnly: false, ends in JIG_ROLLBACK). `jig testrobot roundtrip <native snapshot>
<imported snapshot> [--motion motion.json] [--markdown]` compares the two snapshots part by part
and joint by joint, and with `--motion` the placements of both against Fusion's at the same
joint values. Offline versions of these checks run on recorded Fusion output in
engine/tests/testrobot/test_fusion_roundtrip.py.
