"""Headless CPU pictures (no GPU, no display, no VTK). Every function writes PNG files and
returns a dict with their paths and timings (`time_s`).

Items: one thing or a list of build123d shapes, .brep/.step/.stl paths, `Mesh` objects, or
dicts {geom|shape|mesh|path, name, color, opacity, placement (4x4 row-major, mm)}.

Public API:
- standard_views(items, out_dir, views=("iso","front","top","right"), sheet=True): shaded
  views with feature edges, flat views at one scale, plus a 2 x 2 contact sheet.
- scene_view(focus, context, out_path, context_style="ghost"|"grey"): new parts in colour
  in place among ghosted or grey neighbours.
- closeup(items, center_mm, radius_mm, out_path, clearance=(p1, p2), caption=...): camera on
  a point; optional clearance drawn as a dimension line with its distance in mm.
- line_drawing(items, out_dir, labels=[...], holes=True): hidden-line views with labels
  (H1, H2, ... and named features) and overall dimensions; PNG and SVG.
- section_view(items, out_path, plane_point_mm, plane_normal_mm): straight-on section with
  hatched cut faces beside a 3D cut-away.
- before_after(before, after, out_path): the same view of two versions side by side.
- find_holes(shape): round holes with id, diameter, axis and ends, as labelled in drawings.
- picture_set(parts, out_dir, robot=snap, tightest=..., before=...): spec 6.5's set: parts
  alone labelled, in place among neighbours, close-up of the tightest clearance or lowest
  margin, before/after, and one sheet of the three.
- render_snapshot(snap, out_dir, views, pose, focus, near, show_hidden, color_by): whole robot,
  a subsystem or a neighbourhood from the coarse meshes, with a legend.
- pose_strip(snap, joint, out_path, values=None): one view at several joint values.
- snapshot_items(snap, pose, ...): Items for a snapshot's occurrences (one Mesh per part).
- hole_patterns(holes): group holes into rows and grids, with their callout text.
- tessellate(shape) -> Mesh, Mesh(vertices, triangles): coarse geometry for pictures.
"""

_EXPORTS = {
    "standard_views": "jig.render.views",
    "scene_view": "jig.render.views",
    "closeup": "jig.render.views",
    "section_view": "jig.render.views",
    "before_after": "jig.render.views",
    "line_drawing": "jig.render.drawing",
    "find_holes": "jig.render.drawing",
    "tessellate": "jig.render.mesh",
    "picture_set": "jig.render.present",
    "render_snapshot": "jig.render.robot",
    "pose_strip": "jig.render.robot",
    "snapshot_items": "jig.render.robot",
    "hole_patterns": "jig.render.labels",
    "Mesh": "jig.render.mesh",
    "Item": "jig.render.items",
}

__all__ = list(_EXPORTS)


def __getattr__(name):  # lazy, so `jig --help` does not import numpy or the kernel
    if name in _EXPORTS:
        import importlib

        return getattr(importlib.import_module(_EXPORTS[name]), name)
    raise AttributeError(name)
