"""Stage 4 support: the picture set and a short summary of the numbers that matter.

Reads a run folder (built parts, stage files, summary) and draws with jig.render:
- each new part alone, hidden-line, with holes labelled H1.. (same numbering as the checks)
  and the brief's named faces;
- the new parts in place among their neighbours in the robot (saved pose);
- a close-up of the tightest clearance found by the fit stage, and of the lowest physics
  margin, each with its number;
- before and after, for every part the last run rebuilt (an edit).

Writes ``pictures/`` and ``presentation.json`` in the run folder and returns the summary.
Nothing here decides pass or fail; it only shows what the stages measured.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from jig.core import round_floats
from jig.pipeline.brief import load

NEIGHBOUR_MM = 25.0


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _xf(P, p):
    return (P[:3, :3] @ np.asarray(p, dtype=float) + P[:3, 3]).tolist()


def _checks(run_dir: Path) -> dict[str, list[dict]]:
    out = {}
    for stage in ("part", "fit", "physics"):
        doc = _read(run_dir / f"stage-{stage}.detail.json")
        out[stage] = doc["checks"] if doc else []
    return out


def present(run_dir, brief_path, *, snapshot=None, out_dir=None, pictures: bool = True) -> dict:
    """Picture set and summary for a run. snapshot: folder or loaded snapshot (for in-place views)."""
    from jig import measure, render
    from jig.render import Mesh

    t0 = time.perf_counter()
    run_dir = Path(run_dir)
    brief = load(brief_path)
    out = Path(out_dir) if out_dir else run_dir / "pictures"
    out.mkdir(parents=True, exist_ok=True)
    summary_in = _read(run_dir / "summary.json") or {}
    checks = _checks(run_dir)
    built = run_dir / "built"
    shapes = {p.id: measure.load_shape(built / f"{p.id}.brep") for p in brief.parts if (built / f"{p.id}.brep").is_file()}

    snap = None
    if snapshot is not None:
        if hasattr(snapshot, "occurrences"):
            snap = snapshot
        else:
            from jig.snapshot.loader import load as load_snap

            snap = load_snap(snapshot)
    ov = None
    if snap is not None:
        from jig.pipeline.fit import make_overlay

        ov = make_overlay(snap, brief, shapes)

    pics: list[dict] = []
    parts_out = []
    for p in brief.parts:
        if p.id not in shapes:
            parts_out.append({"part": p.id, "built": False})
            continue
        sh = shapes[p.id]
        bb = sh.bounding_box()
        rec = {"part": p.id, "name": p.name, "volume_mm3": sh.volume,
               "bbox_mm": [bb.size.X, bb.size.Y, bb.size.Z]}
        rho, _src = p.density()
        if rho:
            rec["mass_g"] = sh.volume / 1000.0 * rho
        parts_out.append(rec)
        if pictures:
            labels = []
            for r in brief.requirements:
                if r.kind == "faces" and r.part == p.id:
                    labels += [{"name": f.name, "point": list(f.point_mm), "normal": list(f.normal)} for f in r.faces]
            holes = measure.holes(sh)["holes"]
            res = render.line_drawing(sh, out / "parts", name=p.id, labels=labels or None, holes=holes or False)
            pics.append({"kind": "part", "part": p.id, "files": _files(res), "what": f"{p.name} alone, holes labelled as in the checks"})

    placed = [p for p in brief.parts if p.placement is not None and p.id in shapes]
    if pictures and snap is not None and placed:
        focus = [{"geom": shapes[p.id], "name": p.name, "placement": p.placement.matrix} for p in placed]
        near: set[str] = set()
        for p in placed:
            bb = shapes[p.id].bounding_box()
            P = np.asarray(p.placement.matrix, dtype=float).reshape(4, 4)
            corners = np.array([[x, y, z] for x in (bb.min.X, bb.max.X) for y in (bb.min.Y, bb.max.Y) for z in (bb.min.Z, bb.max.Z)])
            w = (P[:3, :3] @ corners.T).T + P[:3, 3]
            near |= set(snap.near_box(w.min(axis=0), w.max(axis=0), NEIGHBOUR_MM))
        context = []
        for o in sorted(near):
            v, t = snap.mesh(o)  # near_box only returns occurrences with geometry
            context.append({"geom": Mesh(v, t), "name": snap.occurrences[o].name})
        res = render.scene_view(focus, context, out / "in-place.png", title=f"{brief.name}: new parts in place")
        pics.append({"kind": "in_place", "files": _files(res), "neighbours": len(context),
                     "what": f"new parts in colour among {len(context)} neighbouring parts (saved pose)"})

    # worst clash: a failing clearance check's worst finding, centred on the overlap
    clash_out = None
    for c in checks["fit"]:
        fnd = (c.get("measured") or {}).get("findings") or []
        if c["status"] != "fail" or c.get("kind") != "clearance" or not fnd:
            continue
        f = fnd[0]
        nums = f.get("numbers") or {}
        if "overlap_volume_mm3" not in nums or ov is None:
            continue
        occ = [o for o in ov.occurrences if ov.occurrences[o].name in (f.get("names") or [])]
        if len(occ) != 2:
            continue
        clash_out = {"check": c["id"], "names": f["names"], "pose": f.get("pose") or {}, "numbers": nums}
        if pictures:
            centre, view = _overlap_centre(ov, occ, f.get("pose") or {})
            if centre is not None:
                items = _pose_items(ov, sorted(occ, key=lambda o: not ov.is_new(o)), f.get("pose") or {})
                res = render.closeup(items, centre, 30.0, out / "closeup-clash.png", view=view, focus=[items[0]["name"]],
                                     caption=f"{c['id']}: {' and '.join(f['names'])} overlap "
                                             f"{nums.get('overlap_depth_mm', 0):.2f} mm, {_pose_words(f.get('pose'))}")
                pics.append({"kind": "closeup_clash", "files": _files(res), "what": f"worst clash, {c['id']}"})
        break

    # tightest clearance
    tight = None
    for c in checks["fit"]:
        cl = (c.get("measured") or {}).get("closest")
        if cl and (tight is None or cl["clearance_mm"] < tight[1]["clearance_mm"]):
            tight = (c, cl)
    tight_out = None
    if tight is not None:
        c, cl = tight
        tight_out = {"check": c["id"], "clearance_mm": cl["clearance_mm"], "parts": cl["parts"], "pose": cl.get("pose", {})}
        if pictures and ov is not None and cl.get("points_mm"):
            items = _pose_items(ov, cl["parts"], cl.get("pose") or {})
            p1, p2 = cl["points_mm"]
            mid = ((np.asarray(p1) + np.asarray(p2)) / 2).tolist()
            res = render.closeup(items, mid, max(15.0, 4 * cl["clearance_mm"]), out / "closeup-clearance.png",
                                 focus=[items[0]["name"]], clearance=(p1, p2),
                                 caption=f"{c['id']}: {cl['clearance_mm']:.2f} mm, {_pose_words(cl.get('pose'))}")
            pics.append({"kind": "closeup_clearance", "files": _files(res), "what": f"tightest clearance, {cl['clearance_mm']:.2f} mm"})

    # lowest margin
    low = None
    for c in checks["physics"]:
        m = c.get("margin") or {}
        if m.get("safety_factor") is not None and m.get("required_safety_factor") and (low is None or m["safety_factor"] / m["required_safety_factor"] < low[1]):
            low = (c, m["safety_factor"] / m["required_safety_factor"])
    low_out = None
    if low is not None:
        c = low[0]
        r = brief.requirement(c["id"])
        low_out = {"check": c["id"], "safety_factor": c["margin"]["safety_factor"], "required": c["margin"]["required_safety_factor"],
                   "governing": c["margin"].get("governing"), "status": c["status"]}
        point = next((getattr(r, k) for k in ("axis_point_mm", "root_point_mm", "hole_point_mm") if hasattr(r, k)), None)
        part = brief.part(r.part)
        if pictures and point is not None and r.part in shapes:
            item = {"geom": shapes[r.part], "name": part.name}
            res = render.closeup([item], list(point), max(12.0, 0.6 * max(parts_out[[q["part"] for q in parts_out].index(r.part)]["bbox_mm"])),
                                 out / "closeup-margin.png", focus=[part.name],
                                 caption=f"{c['id']}: safety factor {c['margin']['safety_factor']:.2f} (needs {c['margin']['required_safety_factor']:g})")
            pics.append({"kind": "closeup_margin", "files": _files(res), "what": f"lowest margin, {c['id']}"})

    # before / after
    for pid in summary_in.get("rebuilt", []):
        prev = built / "previous" / f"{pid}.brep"
        if pictures and prev.is_file() and pid in shapes:
            res = render.before_after(measure.load_shape(prev), shapes[pid], out / f"before-after-{pid}.png")
            pics.append({"kind": "before_after", "part": pid, "files": _files(res), "what": f"{brief.part(pid).name} before and after the edit"})

    doc = {
        "brief": brief.name,
        "status": summary_in.get("status"),
        "parts": parts_out,
        "worst_clash": clash_out,
        "tightest_clearance": tight_out,
        "lowest_margin": low_out,
        "failures": summary_in.get("failures", []),
        "to_reviewer": summary_in.get("to_reviewer", []),
        "rerun": summary_in.get("rerun", []),
        "pictures": pics,
        "time_s": time.perf_counter() - t0,
    }
    (run_dir / "presentation.json").write_text(json.dumps(round_floats(doc, 4), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return round_floats(doc, 4)


def _files(res: dict) -> list[str]:
    files = []
    for pic in res.get("pictures", []):
        files += [str(pic[k]) for k in ("path", "svg") if pic.get(k)]
    return files


def _pose_words(pose) -> str:
    return ", ".join(f"{k} {v:g}" for k, v in (pose or {}).items()) or "saved pose"


def _pose_items(snap, occ_ids, pose) -> list[dict]:
    from jig.render import Mesh

    items = []
    for o in occ_ids:
        v, t = snap.mesh(o, pose)
        items.append({"geom": Mesh(v, t), "name": snap.occurrences[o].name})
    return items


def _overlap_centre(ov, occ_ids, pose):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    a, b = (ov.shape(o, pose) for o in occ_ids)
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    op.Build()
    from build123d import Shape

    common = Shape.cast(op.Shape())
    bb = common.bounding_box()
    size = [bb.size.X, bb.size.Y, bb.size.Z]
    if max(size) <= 0:
        return None, None
    # look across the overlap's thinnest direction so its depth shows; a centre inside both
    # solids hides everything from an oblique camera
    view = "right" if size.index(min(size)) == 1 else "front"
    return [bb.center().X, bb.center().Y, bb.center().Z], view
