"""Robot snapshot: on-disk format, lazy loader, coarse meshes, forward kinematics (spec 6.1).

The format is documented in FORMAT.md beside this file. Public API:

- ``loader.load(path) -> Snapshot``: reads JSON, memory-maps meshes; exact shapes on demand.
- ``Snapshot.iter_occurrences(pose=None, geometry_only=False, include_hidden=True, exclude_tags=())``
- ``Snapshot.placements(pose=None)``, ``Snapshot.placement(occurrence_id, pose=None)``: 4x4 arrays.
- ``Snapshot.mesh(occurrence_id, pose=None)``: coarse mesh in the robot frame.
- ``Snapshot.shape(occurrence_id, pose=None)``: exact build123d shape in the robot frame (cached).
- ``Snapshot.local_mesh(component_id)``, ``Snapshot.local_shape(component_id)``: part frame.
- ``Snapshot.near_point / near_box / near_occurrence / candidate_pairs``: bounding-volume tree search.
- ``Snapshot.move_joint(name, value, pose=None)``: placements that change.
- ``Snapshot.moved_by(joint)``: occurrences a joint moves.
- ``prepare.prepare(path, shapes=None)``: raw snapshot (JSON + STEP) to ready (BREP cache, meshes, links).
- ``verify.verify(path, source="brep")``: recompute volume, bounding box, face count, centre of mass.
- ``summary.info(path)``: counts, joints, unknowns, sizes.
- ``partnumbers.parse_part_number(name)``: goBILDA and REV part numbers from component names.
- ``models``: pydantic models of every file; ``transforms``: 4x4 helpers; ``bvh.BVH``.
"""
