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
