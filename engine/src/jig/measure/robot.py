"""Measure a loaded robot snapshot, read-only, in the robot frame (mm, z up): what a planner
needs to write a brief. Every number is measured on the exact shapes, in the pose given (the
saved pose when none). Hidden parts are included: they are still on the robot.

- find(snap, text): occurrences whose id or name contains text
- joints(snap): each joint's type, degrees of freedom with limits, and what it moves
- box(snap, occ, pose): exact bounding box
- axes(snap, occ, pose): round faces: radius, axis, a point on the axis, convex (a shaft) or not (a bore), length
- planes(snap, occ, pose, normal): flat faces: outward normal, position along it, centre, area
- distance(snap, a, b, pose): exact closest distance and the two closest points
- near(snap, occ, within_mm, pose): every part within a distance, nearest first

`jig snapshot measure DIR WHAT ...` runs these from the command line (and so from MCP).
"""

from __future__ import annotations

from typing import Any

import numpy as np

from jig.core import JigError

MAX_FACES = 40


def resolve(snap, text: str) -> str:
    """An occurrence id, or text that matches exactly one occurrence's id or name."""
    if text in snap.occurrences:
        return text
    hits = snap.find(text)
    if len(hits) != 1:
        raise JigError("occurrence_not_unique" if hits else "unknown_occurrence",
                       f"{text!r} matches {len(hits)} occurrences", text=text, matches=hits[:20], count=len(hits),
                       fix="give the full occurrence id (`jig snapshot measure DIR find TEXT` lists them)")
    return hits[0]


def _who(snap, occ: str) -> dict:
    o = snap.occurrences[occ]
    return {"occurrence": occ, "name": o.name, "hidden": bool(o.hidden)}


def find(snap, text: str) -> dict:
    return {"matches": [_who(snap, o) for o in snap.find(text)]}


def joints(snap) -> dict:
    rows = []
    for name, j in snap.joints.items():
        dofs = [{k: v for k, v in d.model_dump(mode="json").items() if v is not None} for d in j.dofs]
        try:
            moves = snap.moved_by(name) if j.type != "rigid" else []
        except JigError as e:
            moves, err = [], e.code
        else:
            err = None
        row = {"name": name, "type": j.type, "dofs": dofs, "occurrence_one": j.occurrence_one,
               "occurrence_two": j.occurrence_two, "moves": moves}
        if err:
            row["moves_unknown"] = err
        rows.append(row)
    return {"joints": rows}


def box(snap, occ: str, pose=None) -> dict:
    from jig.snapshot import geometry as geo

    lo, hi = geo.bbox(snap.shape(occ, pose).wrapped)
    return {**_who(snap, occ), "min_mm": list(lo), "max_mm": list(hi), "size_mm": [h - lo_ for lo_, h in zip(lo, hi)]}


def axes(snap, occ: str, pose=None) -> dict:
    from jig.audit import geom

    seen: dict[tuple, dict] = {}
    for r in geom.rounds(snap.shape(occ, pose).wrapped):
        d = np.asarray(r.axis, float)
        if d[np.argmax(np.abs(d))] < 0:
            d = -d
        o = np.asarray(r.origin, float)
        pt = o - (o @ d) * d  # the point on the axis nearest the robot origin
        key = (round(r.radius_mm, 3), r.convex, *np.round(d, 3), *np.round(pt, 2))
        row = seen.get(key)
        length = abs(r.t1 - r.t0)
        if row is None:
            seen[key] = {"radius_mm": r.radius_mm, "diameter_mm": 2 * r.radius_mm, "axis": d.tolist(),
                         "point_on_axis_mm": pt.tolist(), "kind": "shaft" if r.convex else "bore",
                         "length_mm": length, "area_mm2": r.area_mm2}
        else:
            row["area_mm2"] += r.area_mm2
            row["length_mm"] = max(row["length_mm"], length)
    rows = sorted(seen.values(), key=lambda x: -x["area_mm2"])
    return {**_who(snap, occ), "round_faces": rows}


def planes(snap, occ: str, pose=None, normal: str = "any") -> dict:
    if normal not in ("x", "y", "z", "any"):
        raise JigError("bad_option", "normal must be x, y, z or any", value=normal, fix="use --normal x, y, z or any")
    k = {"x": 0, "y": 1, "z": 2}.get(normal)
    rows = []
    for f in snap.shape(occ, pose).faces():
        if f.geom_type.name != "PLANE":
            continue
        c = f.center()
        n = f.normal_at(c)
        nv = [n.X, n.Y, n.Z]
        if k is not None and abs(abs(nv[k]) - 1) > 1e-6:
            continue
        rows.append({"normal": nv, "position_along_normal_mm": c.X * n.X + c.Y * n.Y + c.Z * n.Z,
                     "center_mm": [c.X, c.Y, c.Z], "area_mm2": f.area})
    rows.sort(key=lambda r: -r["area_mm2"])
    return {**_who(snap, occ), "flat_faces": rows[:MAX_FACES], "more": max(0, len(rows) - MAX_FACES)}


def distance(snap, a: str, b: str, pose=None) -> dict:
    from jig.measure.core import min_distance

    d = min_distance(snap.shape(a, pose), snap.shape(b, pose))
    return {"a": _who(snap, a), "b": _who(snap, b), **d}


def near(snap, occ: str, within_mm: float, pose=None) -> dict:
    from jig.measure.core import min_distance

    if within_mm < 0:
        raise JigError("bad_value", "the distance must be 0 or more", value=within_mm, fix="give a distance in mm, e.g. 10")
    shp = snap.shape(occ, pose)
    rows: list[dict[str, Any]] = []
    for other in snap.near_occurrence(occ, within_mm, pose):
        if other == occ:
            continue
        d = min_distance(shp, snap.shape(other, pose))["distance_mm"]
        if d <= within_mm:
            rows.append({**_who(snap, other), "distance_mm": d})
    rows.sort(key=lambda r: r["distance_mm"])
    return {**_who(snap, occ), "within_mm": within_mm, "near": rows}


__all__ = ["axes", "box", "distance", "find", "joints", "near", "planes", "resolve"]
