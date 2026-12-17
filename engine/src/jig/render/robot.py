"""Pictures straight from a robot snapshot: the whole robot, a subsystem or the neighbourhood
of a point, at any pose, drawn from the snapshot's coarse meshes (one `Mesh` per unique part,
shared by every occurrence of it). Also the pose strip: one view at several values of a joint.
"""

from __future__ import annotations

import time
import weakref
from pathlib import Path

import numpy as np
from PIL import ImageDraw

from jig.core import JigError
from jig.render import annotate as an
from jig.render.items import CONTEXT_GREY, PALETTE, Item, parse_color
from jig.render.mesh import Mesh
from jig.render.raster import Layer, fit_frame, render

NEUTRAL = "#a9b4c2"
GROUP_PALETTE = PALETTE + ["#8c564b", "#7f7f7f", "#bcbd22", "#17becf", "#9467bd", "#ff9896"]
_MESHES: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


def component_mesh(snap, component_id: str) -> Mesh:
    """The coarse mesh of a component in its part frame, built once per snapshot and shared
    by every occurrence (its feature edges are found once too)."""
    cache = _MESHES.setdefault(snap, {})
    m = cache.get(component_id)
    if m is None:
        v, t = snap.local_mesh(component_id)
        m = Mesh(np.asarray(v, dtype=np.float64), np.asarray(t, dtype=np.int64))
        m.feature_edges()
        cache[component_id] = m
    return m


class SnapshotPart:
    """A snapshot component as an Item's geometry: its full coarse mesh on demand, and its
    lighter picture meshes (jig.render.lod) for pictures where detail under a pixel is lost."""

    __slots__ = ("cid", "snap")

    def __init__(self, snap, cid: str):
        self.snap, self.cid = snap, cid

    def full(self) -> Mesh:
        return component_mesh(self.snap, self.cid)

    def _pm(self):
        from jig.render import lod

        return lod.for_snapshot(self.snap) if getattr(self.snap, "root", None) is not None else None

    @property
    def closed(self) -> bool:
        pm = self._pm()
        return pm.closed(self.cid) if pm is not None else False

    def level_for(self, cell_mm: float):
        pm = self._pm()
        return pm.level_for(cell_mm) if pm is not None else None

    def hull(self):
        """Convex-hull points of the full coarse mesh (part frame), or None."""
        pm = self._pm()
        return pm.hull(self.cid) if pm is not None else None

    def picture(self, level: int) -> Mesh | None:
        pm = self._pm()
        return pm.mesh(self.cid, level) if pm is not None else None


def subsystem_of(snap, occ_id: str) -> str:
    """The top-level assembly an occurrence belongs to (its outermost parent), by name."""
    o = snap.occurrences[occ_id]
    while o.parent is not None and o.parent in snap.occurrences:
        o = snap.occurrences[o.parent]
    return _base(o.name)


def material_of(snap, occ_id: str) -> str:
    comp = snap.components[snap.occurrences[occ_id].component]
    mats = sorted({b.material for b in comp.bodies if b.material})
    return " + ".join(mats) if mats else "no material"


def _base(name: str) -> str:
    import re

    return re.sub(r":\d+$", "", name)


def resolve(snap, names) -> list[str]:
    """Occurrence ids for each id or name given (case-insensitive substring of id or name,
    so a subsystem's name also selects everything inside it). Nothing matched is an error."""
    out: list[str] = []
    for n in names or []:
        if n in snap.occurrences:
            hits = [n] + [o for o in snap.occurrences if o.startswith(n + "+")]
        else:
            hits = snap.find(n)
        if not hits:
            raise JigError("no_match", f"no part or assembly matches {n!r}", name=n)
        out += [h for h in hits if h not in out]
    return out


def snapshot_items(snap, pose=None, *, only=None, show_hidden: bool = True,
                   color_by: str | None = None, exclude_tags=("field", "reference"),
                   color=None) -> tuple[list[Item], dict]:
    """Items for every occurrence with geometry (or only the ids in `only`), placed for `pose`.
    Occurrences tagged "removed" (a brief's removed or replaced parts) are always left out, as
    the audit leaves them out.

    color_by: None (one neutral colour, or `color`), "subsystem" or "material".
    Returns (items, info) where info has the legend entries, the hidden parts left out and
    the count drawn."""
    if color_by not in (None, "subsystem", "material"):
        raise JigError("bad_option", "color_by must be subsystem or material", value=color_by)
    only_set = set(only) if only is not None else None
    items, hidden_left_out, groups = [], [], {}
    for p in snap.iter_occurrences(pose, geometry_only=True, include_hidden=True,
                                   exclude_tags=(*(exclude_tags or ()), "removed")):
        if only_set is not None and p.id not in only_set:
            continue
        if p.hidden and not show_hidden:
            hidden_left_out.append(p.id)
            continue
        group = ""
        if color_by == "subsystem":
            group = subsystem_of(snap, p.id)
        elif color_by == "material":
            group = material_of(snap, p.id)
        if color_by:
            groups.setdefault(group, GROUP_PALETTE[len(groups) % len(GROUP_PALETTE)])
            col = groups[group]
        else:
            col = color or NEUTRAL
        items.append(Item(SnapshotPart(snap, p.component.id), _base(p.name), col, 1.0,
                          p.placement, bool(p.hidden), group, p.id))
    legend = [(g, tuple(parse_color(c) * 255)) for g, c in groups.items()]
    return items, {"legend": legend, "hidden_left_out": hidden_left_out, "drawn": len(items)}


def parse_pose(pairs) -> dict:
    """['Lift=100', 'Cyl.rotation=90'] -> {'Lift': 100.0, 'Cyl': {'rotation': 90.0}}."""
    pose: dict = {}
    for s in pairs or []:
        if "=" not in s:
            raise JigError("bad_pose", f"pose values look like Joint=value, got {s!r}", value=s)
        k, v = s.split("=", 1)
        try:
            val = float(v)
        except ValueError:
            raise JigError("bad_pose", f"{v!r} is not a number", value=s) from None
        if "." in k and k not in pose:
            j, dof = k.rsplit(".", 1)
            pose.setdefault(j, {})[dof] = val
        else:
            pose[k] = val
    return pose


def joint_values(snap, joint: str, count: int = 5) -> list[float]:
    """`count` evenly spaced values across a joint's limits (one degree of freedom)."""
    if joint not in snap.joints:
        raise JigError("unknown_joint", f"no joint named {joint!r}", joint=joint,
                       joints=sorted(snap.joints))
    j = snap.joints[joint]
    if len(j.dofs) != 1:
        raise JigError("joint_needs_named_values", f"joint {joint!r} has several degrees of "
                       "freedom; give the values", joint=joint)
    d = j.dofs[0]
    lo, hi = (d.min_deg, d.max_deg) if d.kind == "rotate" else (d.min_mm, d.max_mm)
    cur = d.value_deg if d.kind == "rotate" else d.value_mm
    if lo is None or hi is None:
        if d.kind != "rotate":
            raise JigError("joint_no_limits", f"joint {joint!r} has no limits; give the values",
                           joint=joint)
        lo, hi = cur, cur + 360.0 * (count - 1) / count
    return [float(x) for x in np.linspace(lo, hi, count)]


def pose_strip(snap, joint: str, out_path, *, values=None, count: int = 5, view="iso",
               base_pose=None, focus=None, show_hidden: bool = True, panel_px: int = 512,
               ssaa: int = 2, exclude_tags=("field", "reference")) -> dict:
    """The same view of the robot at several values of one joint, side by side, at one scale.
    The parts that joint moves are drawn in colour, the rest in grey."""
    from jig.render.views import _decorate, _save, camera_for

    t0 = time.perf_counter()
    values = list(values) if values is not None else joint_values(snap, joint, count)
    if not values:
        raise JigError("bad_option", "give at least one joint value", joint=joint)
    if joint not in snap.joints:
        raise JigError("unknown_joint", f"no joint named {joint!r}", joint=joint,
                       joints=sorted(snap.joints))
    moving = set(snap.moved_by(joint))
    only = resolve(snap, focus) if focus else None
    cam = camera_for(view)
    unit = "deg" if snap.joints[joint].dofs and snap.joints[joint].dofs[0].kind == "rotate" else "mm"
    poses, all_items = [], []
    for v in values:
        pose = dict(base_pose or {})
        pose[joint] = v
        items, _info = snapshot_items(snap, pose, only=only, show_hidden=show_hidden,
                                     exclude_tags=exclude_tags, color=CONTEXT_GREY)
        for it in items:
            if it.ref in moving:
                it.color = PALETTE[1]
        poses.append(pose)
        all_items.append(items)
    from jig.render.views import _picture_meshes

    flat = [it for items in all_items for it in items]

    def frames_for(meshes):
        return {"v": fit_frame(np.concatenate([cam.project(p) for p in meshes]), panel_px, panel_px, 28)}

    meshes, frames, _t = _picture_meshes(flat, frames_for)
    frame = frames["v"]
    by_item = {id(it): m for it, m in zip(flat, meshes, strict=True)}
    tiles, captions = [], []
    for v, items in zip(values, all_items):
        layers = [Layer(by_item[id(it)], it.rgb(NEUTRAL), 1.0, hatch=it.hidden, cull_back=it.closed)
                  for it in items]
        r = render(layers, cam, frame, ssaa=ssaa)
        tiles.append(_decorate(an.to_image(r.color), r, None, None, triad=False, scale=False))
        captions.append(f"{joint} = {v:g} {unit}")
    sheet = an.grid(tiles, len(tiles), captions)
    d = ImageDraw.Draw(sheet)
    an.legend(d, [(f"moved by {joint}", tuple(parse_color(PALETTE[1]) * 255)),
                  ("rest of the robot", tuple(parse_color(CONTEXT_GREY) * 255))],
              sheet.width - 250, sheet.height - 52, 14)
    an.scale_bar(d, frame.scale, sheet.width, sheet.height)
    path = _save(sheet, Path(out_path))
    return {"pictures": [{"kind": "pose_strip", "joint": joint, "values": values,
                          "path": path, "time_s": time.perf_counter() - t0}],
            "moving_parts": len(moving), "time_s": time.perf_counter() - t0}


def render_snapshot(snap, out_dir, *, views=("iso", "front", "top"), pose=None, focus=None,
                    near=None, show_hidden: bool = False, color_by: str | None = None,
                    size_px: int = 1024, name: str = "robot", ssaa: int = 2,
                    exclude_tags=("field", "reference"), sheet: bool = True) -> dict:
    """Pictures of a snapshot from its coarse meshes, at a pose.

    focus: ids or names (a subsystem's name selects everything in it): drawn in colour,
        in place among the rest of the robot, ghosted.
    near: (x, y, z, radius_mm): only the parts within radius of the point, framed on it.
    show_hidden: draw parts hidden in the CAD's saved view, hatched; otherwise they are left
        out and the picture says how many.
    color_by: "subsystem" or "material", with a legend."""
    from jig.render.views import closeup, scene_view, standard_views

    t0 = time.perf_counter()
    out = Path(out_dir)
    if isinstance(snap, (str, Path)):
        from jig.snapshot.loader import load

        snap = load(snap)
    t_load = time.perf_counter() - t0
    pose = dict(pose or {})
    note_parts = []
    if pose:
        note_parts.append("pose: " + ", ".join(f"{k} {v:g}" if not isinstance(v, dict) else
                                               f"{k} {v}" for k, v in pose.items()))
    pictures = []
    t1 = time.perf_counter()
    if near is not None:
        x, y, z, rad = (float(v) for v in near)
        ids = snap.near_point((x, y, z), rad, pose)
        items, info = snapshot_items(snap, pose, only=ids, show_hidden=show_hidden,
                                     color_by=color_by, exclude_tags=exclude_tags)
        t_items = time.perf_counter() - t1
        if not items:
            raise JigError("nothing_near", "no parts within that distance of the point",
                           point_mm=[x, y, z], radius_mm=rad)
        for v in views:
            r = closeup(items, (x, y, z), rad, out / f"{name}_near_{v}.png", view=v, labels=False,
                        inset=snap, inset_pose=pose, cut="never", ssaa=ssaa, size_px=size_px,
                        caption=f"Within {rad:g} mm of ({x:g}, {y:g}, {z:g}), {v}"
                                + (f"; {note_parts[0]}" if note_parts else ""))
            pictures += r["pictures"]
    elif focus:
        ids = resolve(snap, focus)
        f_items, info = snapshot_items(snap, pose, only=ids, show_hidden=True,
                                       color_by=color_by, exclude_tags=exclude_tags)
        f_set = set(ids)
        rest, _ = snapshot_items(snap, pose, show_hidden=show_hidden, exclude_tags=exclude_tags)
        rest = [it for it in rest if it.ref not in f_set]
        t_items = time.perf_counter() - t1
        if not color_by:
            for i, it in enumerate(f_items):
                it.color = PALETTE[i % len(PALETTE)]
        title = "Focus: " + ", ".join(focus)
        for v in views:
            r = scene_view(f_items, rest, out / f"{name}_focus_{v}.png", view=v, ssaa=ssaa,
                           size_px=size_px, title=f"{title} ({v})",
                           legend=info["legend"] or None,
                           note="; ".join(note_parts) or None)
            pictures += r["pictures"]
        items = f_items + rest
    else:
        items, info = snapshot_items(snap, pose, show_hidden=show_hidden, color_by=color_by,
                                     exclude_tags=exclude_tags)
        t_items = time.perf_counter() - t1
        if not items:
            raise JigError("nothing_to_draw", "the snapshot has no parts with geometry to draw")
        hidden_out = len(info["hidden_left_out"])
        if hidden_out:
            note_parts.append(f"{hidden_out} parts hidden in CAD not drawn (--show-hidden)")
        r = standard_views(items, out, views=tuple(views), size_px=size_px, name=name,
                           ssaa=ssaa, legend=info["legend"] or None,
                           note="; ".join(note_parts) or None, sheet=sheet and len(views) > 1,
                           title=snap.manifest.robot_name)
        pictures += r["pictures"]
    tri = sum(snap.components[it.geom.cid].geometry.mesh.triangle_count if isinstance(it.geom, SnapshotPart)
              else len(it.mesh().triangles) for it in items)  # the full coarse meshes
    drawn = sum(p.get("triangles", 0) for p in pictures if p.get("kind") == "view") or None
    return {"pictures": pictures, "parts_drawn": len(items), "triangles": tri, "triangles_drawn_per_view": drawn,
            "hidden_left_out": len(info.get("hidden_left_out", [])),
            "legend": [n for n, _c in info["legend"]], "load_s": t_load, "items_s": t_items,
            "time_s": time.perf_counter() - t0}
