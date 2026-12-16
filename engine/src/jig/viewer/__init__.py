"""The read-only 3D viewer (spec 6.5): one self-contained HTML file that opens in a browser
with no server and no network. Orbit, pan and zoom; a section plane along X, Y or Z; show or
hide hidden parts and subsystems; click a part, face or hole to copy its name or id; joint
sliders that move the robot with the snapshot's own joint tree; audit findings as markers.
Read-only by design (spec 9: no manual geometry editing). Plain WebGL2, no JavaScript library.

Public API:
- view_snapshot(snap_or_dir, out_path, pose=None, report=None): page for a robot snapshot.
- view_part(path_or_shape, out_path, name=None, holes=None): page for one part
  (.yaml part file, .brep, .step, or a build123d shape).
- data.snapshot_scene / data.part_scene: the scene data (meta dict, binary block).
"""

from __future__ import annotations

from pathlib import Path


def view_snapshot(snap, out_path, *, pose=None, report=None,
                  exclude_tags=("reference",)) -> dict:
    import time

    from jig.viewer.data import snapshot_scene
    from jig.viewer.html import write

    t0 = time.perf_counter()
    if isinstance(snap, (str, Path)):
        from jig.snapshot.loader import load

        snap = load(snap)
    meta, raw = snapshot_scene(snap, pose=pose, report=report, exclude_tags=exclude_tags)
    r = write(meta, raw, out_path)
    r["findings"] = len(meta["findings"])
    r["joints"] = len(meta["joints"])
    r["time_s"] = time.perf_counter() - t0
    return r


def view_part(part, out_path, *, name=None, holes=None) -> dict:
    import time

    from jig.viewer.data import load_part_shape, part_scene
    from jig.viewer.html import write

    t0 = time.perf_counter()
    if isinstance(part, (str, Path)):
        shape, n = load_part_shape(part)
    else:
        shape, n = part, "part"
    meta, raw = part_scene(shape, name or n, holes=holes)
    r = write(meta, raw, out_path)
    r["holes"] = [h["id"] for h in meta["holes"]]
    r["faces"] = len(meta["faces"])
    r["time_s"] = time.perf_counter() - t0
    return r


__all__ = ["view_part", "view_snapshot"]
