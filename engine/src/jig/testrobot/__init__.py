"""Synthetic FTC-style test robot with planted faults (spec section 12, G3).

Public API:
- ``robot.make_robot(faults)``: neutral robot definition, ground truth and handles.
- ``robot.FAULTS``: fault names and one-line descriptions; all planted by default.
- ``scale.add_filler(definition, target_occurrences, target_unique)``: the scale variant.
- ``write.make_snapshot(out_dir, faults=..., scale=None)``: write snapshot, ground truth and definition.
- ``recipes``: the solid recipe vocabulary (box, cylinder, prism, union, cut) and its build123d builder.
"""
