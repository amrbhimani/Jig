"""Measure the robot snapshot, read-only, in the robot frame (mm, z up). Prints one JSON document.

Run it with the Jig engine's Python (see the jig-planner skill for the exact command):

    robot_measure.py SNAPSHOT find TEXT                    occurrences whose id or name contains TEXT
    robot_measure.py SNAPSHOT joints                       every joint: type, range, what it moves
    robot_measure.py SNAPSHOT box OCC [--pose JSON]        exact bounding box of one occurrence
    robot_measure.py SNAPSHOT axes OCC [--pose JSON]       round faces: radius, axis direction, a point on the axis
    robot_measure.py SNAPSHOT planes OCC [--normal z]      flat faces: outward normal, position along it, area
    robot_measure.py SNAPSHOT distance A B [--pose JSON]   exact closest distance and the two closest points
    robot_measure.py SNAPSHOT near OCC MM [--pose JSON]    every part within MM, with its exact distance

OCC is an occurrence id, or any text that matches exactly one occurrence. A pose is absolute joint
values, e.g. '{"Transfer A": 90, "Lift": 120}'; the saved pose when left out. Hidden parts are
included (they are still on the robot). Numbers are measured, never estimated.
"""

from __future__ import annotations

import argparse
import json
import sys


def _round(x, n=3):
    if isinstance(x, float):
        return round(x, n)
    if isinstance(x, (list, tuple)):
        return [_round(v, n) for v in x]
    if isinstance(x, dict):
        return {k: _round(v, n) for k, v in x.items()}
    return x


def _resolve(snap, text: str) -> str:
    if text in snap.occurrences:
        return text
    hits = snap.find(text)
    if len(hits) != 1:
        raise SystemExit(json.dumps({"ok": False, "error": {"code": "occurrence_not_unique", "text": text,
                                                             "matches": hits[:20], "count": len(hits)}}))
    return hits[0]


def _get(obj, key, default=None):
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def _name(snap, occ: str) -> str:
    return _get(snap.occurrences[occ], "name", occ)


def _hidden(snap, occ: str) -> bool:
    return bool(_get(snap.occurrences[occ], "hidden", False))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot")
    ap.add_argument("what", choices=["find", "joints", "box", "axes", "planes", "distance", "near"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--pose", default="{}", help="absolute joint values as JSON")
    ap.add_argument("--normal", choices=["x", "y", "z", "any"], default="any")
    a = ap.parse_args()

    from jig.snapshot.loader import load

    snap = load(a.snapshot)
    pose = json.loads(a.pose)
    out: dict = {"ok": True, "pose": pose}

    if a.what == "find":
        text = " ".join(a.args)
        out["matches"] = [{"id": o, "name": _name(snap, o), "hidden": _hidden(snap, o)} for o in snap.find(text)]
    elif a.what == "joints":
        rows = []
        for name, j in snap.joints.items():
            dofs = []
            for d in _get(j, "dofs", None) or []:
                dd = d.model_dump() if hasattr(d, "model_dump") else dict(d)
                dofs.append({k: v for k, v in dd.items() if v is not None})
            rows.append({"name": name, "type": _get(j, "type"), "dofs": dofs,
                         "moves": list(_get(j, "moves", None) or [])})
        out["joints"] = rows
    elif a.what in ("box", "axes", "planes"):
        occ = _resolve(snap, a.args[0])
        shp = snap.shape(occ, pose)
        out.update(occurrence=occ, name=_name(snap, occ), hidden=_hidden(snap, occ))
        if a.what == "box":
            bb = shp.bounding_box()
            out["min_mm"] = [bb.min.X, bb.min.Y, bb.min.Z]
            out["max_mm"] = [bb.max.X, bb.max.Y, bb.max.Z]
            out["size_mm"] = [bb.size.X, bb.size.Y, bb.size.Z]
        elif a.what == "axes":
            from build123d import GeomType

            seen = {}
            for f in shp.faces():
                if f.geom_type != GeomType.CYLINDER:
                    continue
                ax = f.axis_of_rotation
                r = f.radius
                d = [ax.direction.X, ax.direction.Y, ax.direction.Z]
                if max(d, key=abs) < 0:
                    d = [-v for v in d]
                p = ax.position
                key = (round(r, 3), tuple(round(v, 3) for v in d))
                # a point on the axis: project the axis origin onto the plane through 0 normal to d
                t = p.X * d[0] + p.Y * d[1] + p.Z * d[2]
                pt = [p.X - t * d[0], p.Y - t * d[1], p.Z - t * d[2]]
                k2 = key + tuple(round(v, 2) for v in pt)
                if k2 in seen:
                    continue
                seen[k2] = {"radius_mm": r, "diameter_mm": 2 * r, "axis": d, "point_on_axis_mm": pt,
                            "concave": f.is_inside(f.center() + f.normal_at(f.center()) * 0.01) is False and None}
            out["round_faces"] = [{k: v for k, v in s.items() if k != "concave"} for s in seen.values()]
        else:
            idx = {"x": 0, "y": 1, "z": 2}
            rows = []
            for f in shp.faces():
                if f.geom_type.name != "PLANE":
                    continue
                n = f.normal_at(f.center())
                nv = [n.X, n.Y, n.Z]
                if a.normal != "any" and abs(abs(nv[idx[a.normal]]) - 1) > 1e-6:
                    continue
                c = f.center()
                rows.append({"normal": nv, "position_along_normal_mm": c.X * n.X + c.Y * n.Y + c.Z * n.Z,
                             "center_mm": [c.X, c.Y, c.Z], "area_mm2": f.area})
            rows.sort(key=lambda r: -r["area_mm2"])
            out["flat_faces"] = rows[:40]
            out["more"] = max(0, len(rows) - 40)
    elif a.what == "distance":
        from jig.measure.core import min_distance

        oa, ob = _resolve(snap, a.args[0]), _resolve(snap, a.args[1])
        d = min_distance(snap.shape(oa, pose), snap.shape(ob, pose))
        out.update(a=oa, b=ob, names=[_name(snap, oa), _name(snap, ob)],
                   hidden=[_hidden(snap, oa), _hidden(snap, ob)], **d)
    elif a.what == "near":
        from jig.measure.core import min_distance

        occ = _resolve(snap, a.args[0])
        within = float(a.args[1])
        shp = snap.shape(occ, pose)
        rows = []
        for other in snap.near_occurrence(occ, within, pose):
            if other == occ:
                continue
            try:
                d = min_distance(shp, snap.shape(other, pose))["distance_mm"]
            except Exception as e:  # noqa: BLE001 - say unknown, never guess
                d = None
                rows.append({"id": other, "name": _name(snap, other), "distance_mm": None, "unknown": str(e)})
                continue
            if d <= within:
                rows.append({"id": other, "name": _name(snap, other), "hidden": _hidden(snap, other), "distance_mm": d})
        rows.sort(key=lambda r: (r["distance_mm"] is None, r["distance_mm"] or 0))
        out.update(occurrence=occ, within_mm=within, near=rows)
    print(json.dumps(_round(out), separators=(",", ":")))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": {"code": type(e).__name__, "message": str(e)}}))
        sys.exit(1)
