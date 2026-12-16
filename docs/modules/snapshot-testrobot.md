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

Errors are JigError: joint_value_out_of_limits, closed_loop, unknown_joint, unknown_occurrence,
snapshot_not_prepared, joint_needs_named_values.

Occurrence tags: "field" = tiles, "reference" = scale filler. Hidden parts are included by default.

## Test robot

`jig testrobot make <dir> [--clean | --faults a,b] [--scale N]` writes `<dir>/snapshot`,
`<dir>/ground-truth.json` (13 faults with exact numbers, contact rules, clean claims) and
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
  one file per body, within 0.02 mm (`--mesh-deviation-mm`); `prepare` sews them into solids and
  marks the parts `mesh_only` (`--hidden-parts skip` leaves them out instead). Nothing changes in
  the document. `--hidden-pass` (exact, by temporary copies, ends in JIG_ROLLBACK and leaves the
  document marked modified) is for the sandbox or copies only, never a team's own document.
- Keep the robot's hub active during the import: switching hubs closes its documents.
- Re-import: `--previous robots/<name>` (an earlier import of the same robot). Parts whose
  document version or fingerprint is unchanged are copied, not exported; `jig
  fusion-import-changes OLD NEW` lists changed documents and parts and what was fetched.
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
