"""File exports for printing and CAD exchange. Each takes a shape, a .brep/.step path, a
(name, shape) pair, or a list of these, and returns a dict with the path, body names, size
and time; STL and 3MF also report the triangle count and the tolerance used.

Public API:
- export_step(things, path): STEP in mm, one named body per shape.
- export_stl(things, path, tolerance_mm=None, angle_deg=10): binary STL in mm.
- export_3mf(things, path, tolerance_mm=None, angle_deg=10): 3MF in mm, one object per
  body, names kept.
- export_brep(things, path): OpenCascade BREP (exact geometry; names are not kept).
- export(things, path, fmt=None): pick the format from `fmt` or the file suffix.
- read_back(path): re-import a file: per body name, volume_mm3 and bbox_mm.
- round_trip(things, path): export, re-import and compare volume and bounding box.
- export_plate(parts, path, bed_mm, spacing_mm=5): a whole print plate (3MF or STEP), each
  part in its print orientation ({bed_normal, bed_x}), laid out on the bed without overlap.
- layout_plate(parts, bed_mm): the same layout without writing a file.
- check_plate(path, bed_mm, spacing_mm): read a plate back: inside the bed, on z = 0, apart.
- orientation_matrix(bed_normal, bed_x=None): part frame to bed frame rotation.
- estimate_print_time(plate, layer_height_mm=0.2, infill_percent=15, wall_count=3,
  material="PETG", rate_mm3_s=None): a rough print time for a laid-out plate, with a band
  (-40 % to +60 %, not yet compared with a slicer). export_plate(..., estimate={}) adds it.
- print_rate_mm3_s(material): the rough solid flow used for a material name.
"""

_EXPORTS = {n: "jig.export.formats" for n in (
    "export_step", "export_stl", "export_3mf", "export_brep", "export", "read_back",
    "round_trip", "FORMATS")}
_EXPORTS.update({n: "jig.export.plate" for n in (
    "export_plate", "layout_plate", "check_plate", "orientation_matrix", "estimate_print_time",
    "print_rate_mm3_s")})

__all__ = list(_EXPORTS)


def __getattr__(name):  # lazy, so `jig --help` stays fast
    if name in _EXPORTS:
        import importlib

        return getattr(importlib.import_module(_EXPORTS[name]), name)
    raise AttributeError(name)
