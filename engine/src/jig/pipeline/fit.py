"""Stage 2: fit and style. Parts placed in the robot through the overlay.

Clashes and clearances through motion come from jig.audit (through audit_adapter). This module
adds what is the pipeline's own: interface alignment with existing holes, shared interfaces
between new parts, tool access to every screw, robot-frame keep-out zones, and the style
comparison."""

from __future__ import annotations

import math

import numpy as np

from jig.pipeline import audit_adapter
from jig.pipeline.partcheck import (
    EPS_MM3,
    _fmt,
    angle_deg,
    axis_offset,
    box_solid,
    match_hole,
    overlap_volume,
)

MAX_JOINT_SAMPLES = 12


def _res(check_id, kind, parts, status, measured, limit, message=None, **extra) -> dict:
    out = {"id": check_id, "kind": kind, "stage": "fit", "parts": parts, "status": status, "measured": measured, "limit": limit}
    if status != "pass" and message:
        out["message"] = message
    out.update(extra)
    return out


def _xf(P, p):
    return (P[:3, :3] @ np.asarray(p, dtype=float) + P[:3, 3]).tolist()


def _xd(P, d):
    return (P[:3, :3] @ np.asarray(d, dtype=float)).tolist()


class FitContext:
    """Overlay, new-part shapes (part frame) and per-occurrence caches for one fit stage."""

    def __init__(self, brief, overlay, shapes: dict, audit=None, pictures_dir=None) -> None:
        self.brief, self.ov, self.shapes, self.audit = brief, overlay, shapes, audit
        self.pictures_dir = pictures_dir
        self._holes: dict[str, list[dict]] = {}

    def occ(self, part_id: str) -> str:
        return self.ov.new_occurrences[part_id]

    def placement(self, part_id: str) -> np.ndarray:
        return np.asarray(self.brief.part(part_id).placement.matrix, dtype=float).reshape(4, 4)

    def part_holes(self, part_id: str) -> list[dict]:
        key = f"part:{part_id}"
        if key not in self._holes:
            from jig import measure

            self._holes[key] = measure.holes(self.shapes[part_id])["holes"]
        return self._holes[key]

    def placed_holes(self, part_id: str) -> list[dict]:
        P = self.placement(part_id)
        return [{**h, "center_mm": _xf(P, h["center_mm"]), "axis": _xd(P, h["axis"])} for h in self.part_holes(part_id)]

    def occurrence_holes(self, occ_id: str) -> list[dict]:
        """Round holes of an existing occurrence, robot frame, saved pose."""
        if occ_id not in self._holes:
            from build123d import Shape

            from jig.pipeline.style import round_holes

            comp = self.ov.occurrences[occ_id].component
            local = round_holes(Shape.cast(self.ov.local_shape(comp)))
            M = self.ov.placement(occ_id)
            self._holes[occ_id] = [{**h, "center_mm": _xf(M, h["center_mm"]), "axis": _xd(M, h["axis"])} for h in local]
        return self._holes[occ_id]


# ---------------------------------------------------------------- poses

def nearby_joint_poses(ov, focus: list[str], base_poses: list[dict], reach_mm: float) -> tuple[list[dict], list[str], list[dict]]:
    """Sweeps of joints that move the new parts or bring other parts within reach of them."""
    from jig.core import JigError
    from jig.snapshot.bvh import box_distance

    def boxes(ids, pose):
        all_ids, lo, hi = ov.world_boxes(pose)
        idx = {o: i for i, o in enumerate(all_ids)}
        sel = [idx[o] for o in ids if o in idx]
        return lo[sel], hi[sel]

    focus_lo, focus_hi = [], []
    for pose in base_poses or [{}]:
        lo, hi = boxes(focus, pose)
        focus_lo.append(lo)
        focus_hi.append(hi)
    flo, fhi = np.concatenate(focus_lo), np.concatenate(focus_hi)
    poses, joints, unknowns = [], [], []
    for name, j in sorted(ov.joints.items()):
        if j.type == "rigid" or j.suppressed:
            continue
        if len(j.dofs) != 1:
            unknowns.append({"joint": name, "reason": f"{j.type} joint with {len(j.dofs)} degrees of freedom is not swept by the fit stage"})
            continue
        d = j.dofs[0]
        if d.kind == "rotate":
            lo, hi = (d.min_deg, d.max_deg) if d.limits == "both" else (0.0, 360.0)
        else:
            if d.limits != "both":
                unknowns.append({"joint": name, "reason": "slider without both limits: travel unknown"})
                continue
            lo, hi = d.min_mm, d.max_mm
        if hi - lo < 1e-9:
            continue
        n = MAX_JOINT_SAMPLES
        full = d.kind == "rotate" and hi - lo >= 360 - 1e-9
        vals = [lo + (hi - lo) * k / (n if full else n - 1) for k in range(n)]
        try:
            moved = ov.moved_by(name)
        except JigError as e:
            unknowns.append({"joint": name, "reason": e.message})
            continue
        if set(moved) & set(focus):
            hit = True
        else:
            hit = False
            other = [o for o in moved if o not in focus]
            for v in vals:
                lo_, hi_ = boxes(other, {name: v})
                if len(lo_) and float(box_distance(lo_[:, None], hi_[:, None], flo[None], fhi[None]).min()) <= reach_mm:
                    hit = True
                    break
        if hit:
            joints.append(name)
            poses += [{name: v} for v in vals]
        elif d.limits != "both":
            pass
    return poses, joints, unknowns


def make_overlay(snap, brief, shapes: dict):
    """The snapshot with every placed new part added (moves with what it is attached to)."""
    from jig.snapshot.overlay import NewPart, Overlay

    placed = [p for p in brief.parts if p.placement is not None and p.id in shapes]
    return Overlay(snap, [NewPart(p.id, p.name, shapes[p.id], p.placement.matrix, attach_to=p.placement.attach_to,
                                  material=p.material, density_g_per_cm3=p.density_g_cm3) for p in placed])


def pose_text(ov, pose: dict, joints: list[str]) -> str:
    """A pose in words; the saved pose names the saved values of the given joints."""
    if pose:
        return ", ".join(f"{k} {v:g}" for k, v in pose.items())
    vals = []
    for name in joints:
        j = ov.joints.get(name)
        if j is None or len(j.dofs) != 1:
            continue
        d = j.dofs[0]
        v = getattr(d, "value_deg", None) if d.kind == "rotate" else getattr(d, "value_mm", None)
        if v is not None:
            vals.append(f"{name} {v:g}")
    return "the saved pose" + (f" ({', '.join(vals)})" if vals else "")


def _unique(poses: list[dict]) -> list[dict]:
    seen, out = set(), []
    for p in poses:
        k = tuple(sorted((a, round(float(b), 9)) for a, b in p.items()))
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


# ---------------------------------------------------------------- checks

def check_clearance(r, ctx: FitContext) -> dict:
    brief = ctx.brief
    parts = list(r.parts) or [p.id for p in brief.parts if p.placement is not None]
    focus = [ctx.occ(p) for p in parts]
    named = [pose for m in r.motions for pose in brief.motion(m).poses()]
    extra_joints, unknowns = [], []
    poses = [{}] + named
    if r.include_nearby_joints:
        extra, extra_joints, unknowns = nearby_joint_poses(ctx.ov, focus, poses, r.min_mm + 5.0)
        poses += extra
    poses = _unique(poses)
    rep = audit_adapter.run_audit(ctx.audit, ctx.ov, focus=focus, poses=poses, floor_mm=r.min_mm, pictures_dir=ctx.pictures_dir)
    bad = []
    for f in rep["findings"]:
        nums = f.get("numbers", {})
        clr = nums.get("clearance_mm")
        if f.get("severity") == "blocker" or (clr is not None and clr < r.min_mm) or "overlap_depth_mm" in nums or "overlap_volume_mm3" in nums:
            bad.append(f)
    closest = rep["closest"]
    measured = {
        "poses_checked": len(poses),
        "motions": list(r.motions),
        "nearby_joints": extra_joints,
        "findings": [{k: f.get(k) for k in ("id", "check", "severity", "names", "pose", "numbers")} for f in rep["findings"]],
        "closest": closest,
        "audit_checked": rep["checked"],
    }
    limit = {"min_mm": r.min_mm}
    all_unknowns = unknowns + rep["unknowns"]
    if bad:
        f = min(bad, key=lambda f: f.get("numbers", {}).get("clearance_mm", -f.get("numbers", {}).get("overlap_depth_mm", 0.0)))
        nums = f.get("numbers", {})
        names = " and ".join(f.get("names") or f.get("parts", []))
        pose = f.get("pose") or {}
        where = pose_text(ctx.ov, pose, [brief.motion(m).joint for m in r.motions])
        if "overlap_depth_mm" in nums or "overlap_volume_mm3" in nums:
            what = f"{names} overlap" + (f" by {nums['overlap_depth_mm']:.2f} mm" if "overlap_depth_mm" in nums else "") + \
                   (f" ({nums['overlap_volume_mm3']:.1f} mm³)" if "overlap_volume_mm3" in nums else "")
        else:
            what = f"{names} are {nums.get('clearance_mm', float('nan')):.2f} mm apart"
        msg = f"{r.id}: {what} at {where}; the minimum clearance is {r.min_mm:g} mm ({len(bad)} finding(s) in {len(poses)} poses)."
        return _res(r.id, r.kind, parts, "fail", measured, limit, msg, unknowns=all_unknowns, picture=f.get("picture"))
    if closest is None and rep.get("search_mm") is not None:
        measured["clearance_at_least_mm"] = rep["search_mm"]
        return _res(r.id, r.kind, parts, "pass", measured, limit, unknowns=all_unknowns)
    if closest is None:
        return _res(r.id, r.kind, parts, "unknown", measured, limit,
                    f"{r.id}: the audit found no clash or tight clearance but reported no closest clearance, so there is no measured number.",
                    unknowns=all_unknowns)
    return _res(r.id, r.kind, parts, "pass", measured, limit, unknowns=all_unknowns)


def check_keep_out_robot(r, ctx: FitContext) -> dict:
    zone = box_solid(r.box.min_mm, r.box.max_mm)
    occ = ctx.occ(r.part)
    poses = _unique([{}] + [p for m in r.motions for p in ctx.brief.motion(m).poses()])
    worst = (0.0, {})
    for pose in poses:
        v = overlap_volume(ctx.ov.shape(occ, pose), zone)
        if v > worst[0]:
            worst = (v, pose)
    measured = {"overlap_volume_mm3": worst[0], "worst_pose": worst[1], "poses_checked": len(poses)}
    if worst[0] <= EPS_MM3:
        return _res(r.id, r.kind, [r.part], "pass", measured, {"overlap_volume_mm3": 0.0})
    where = ", ".join(f"{k} {v:g}" for k, v in worst[1].items()) or "the saved pose"
    name = ctx.brief.part(r.part).name
    return _res(r.id, r.kind, [r.part], "fail", measured, {"overlap_volume_mm3": 0.0},
                f"{r.id} {name}: {worst[0]:.1f} mm³ of the part is inside the keep-out box {_fmt(r.box.min_mm)} to {_fmt(r.box.max_mm)} mm at {where}.")


def check_interface(r, ctx: FitContext) -> dict:
    P = ctx.placement(r.part)
    name = ctx.brief.part(r.part).name
    new_holes = ctx.part_holes(r.part)
    old_holes = ctx.occurrence_holes(r.occurrence)
    rows, problems = [], []
    for k, ih in enumerate(r.holes):
        label = ih.name or f"hole {k + 1}"
        old, off_old, _ = _nearest_any(old_holes, ih.robot_point_mm)
        if old is None or off_old > 0.5:
            problems.append(f"{label}: {ctx.ov.occurrences[r.occurrence].name} has no hole within 0.5 mm of {_fmt(ih.robot_point_mm)}")
            rows.append({"name": label, "existing": None})
            continue
        new, off_pt, _ = _nearest_any(new_holes, ih.part_point_mm)
        if new is None or off_pt > 2.0:
            problems.append(f"{label}: {name} has no hole near {_fmt(ih.part_point_mm)} (part frame)")
            rows.append({"name": label, "new": None})
            continue
        c = _xf(P, new["center_mm"])
        a = _xd(P, new["axis"])
        off = axis_offset(c, old["center_mm"], old["axis"])
        ang = angle_deg(a, old["axis"])
        row = {"name": label, "new_hole": new["id"], "existing_hole": old["id"], "offset_mm": off, "angle_deg": ang,
               "new_diameter_mm": new["diameter_mm"], "existing_diameter_mm": old["diameter_mm"]}
        rows.append(row)
        if off > r.position_tolerance_mm:
            problems.append(f"{label}: {name} {new['id']} is {off:.2f} mm off the axis of the {old['diameter_mm']:.1f} mm hole in "
                            f"{ctx.ov.occurrences[r.occurrence].name} (limit {r.position_tolerance_mm:g} mm)")
        if ang > r.angle_tolerance_deg:
            problems.append(f"{label}: {new['id']} is {ang:.2f}° out of line (limit {r.angle_tolerance_deg:g}°)")
        if ih.diameter_min_mm is not None and new["diameter_mm"] < ih.diameter_min_mm - 1e-6:
            problems.append(f"{label}: {new['id']} is {new['diameter_mm']:.2f} mm, below {ih.diameter_min_mm:g}")
        if ih.diameter_max_mm is not None and new["diameter_mm"] > ih.diameter_max_mm + 1e-6:
            problems.append(f"{label}: {new['id']} is {new['diameter_mm']:.2f} mm, above {ih.diameter_max_mm:g}")
    limit = {"position_tolerance_mm": r.position_tolerance_mm, "angle_tolerance_deg": r.angle_tolerance_deg}
    if not problems:
        return _res(r.id, r.kind, [r.part], "pass", {"holes": rows}, limit)
    return _res(r.id, r.kind, [r.part], "fail", {"holes": rows}, limit, f"{r.id}: " + "; ".join(problems) + ".")


def _nearest_any(holes, point):
    best, off = None, math.inf
    for h in holes:
        o = axis_offset(point, h["center_mm"], h["axis"])
        if o < off:
            best, off = h, o
    return best, off, None


def cylinder_solid(start, axis, radius, length):
    from build123d import Align, Cylinder, Location, Plane

    pl = Plane(origin=tuple(float(x) for x in start), z_dir=tuple(float(x) for x in axis))
    c = Cylinder(radius, length, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Location(pl) * c


def _obstructions(ctx: FitContext, solid, exclude=()) -> list[dict]:
    bb = solid.bounding_box()
    lo, hi = (bb.min.X, bb.min.Y, bb.min.Z), (bb.max.X, bb.max.Y, bb.max.Z)
    out = []
    for oid in ctx.ov.near_box(lo, hi, 0.0):
        if oid in exclude or "field" in ctx.ov.occurrences[oid].tags:
            continue
        v = overlap_volume(ctx.ov.shape(oid), solid)
        if v > EPS_MM3:
            out.append({"occurrence": oid, "name": ctx.ov.occurrences[oid].name, "overlap_volume_mm3": v,
                        "common": solid.intersect(ctx.ov.shape(oid))})
    return out


def check_shared_interface(itf, ctx: FitContext) -> dict:
    rows, problems = [], []
    for pt in itf.points:
        for pid in itf.parts:
            want = pt.hole_diameter_mm[pid]
            name = ctx.brief.part(pid).name
            h, off, ang = match_hole(ctx.placed_holes(pid), pt.position_mm, pt.axis)
            if h is None:
                problems.append(f"{name} has no hole along {list(pt.axis)} at mounting point {pt.name}")
                rows.append({"point": pt.name, "part": pid, "hole": None})
                continue
            rows.append({"point": pt.name, "part": pid, "hole": h["id"], "offset_mm": off, "angle_deg": ang,
                         "diameter_mm": h["diameter_mm"], "want_diameter_mm": want})
            if off > itf.position_tolerance_mm:
                problems.append(f"{name} {h['id']} is {off:.2f} mm from mounting point {pt.name} at {_fmt(pt.position_mm)} (limit {itf.position_tolerance_mm:g} mm)")
            if ang > itf.angle_tolerance_deg:
                problems.append(f"{name} {h['id']} is {ang:.2f}° off the axis of {pt.name}")
            if abs(h["diameter_mm"] - want) > itf.diameter_tolerance_mm:
                problems.append(f"{name} {h['id']} is {h['diameter_mm']:.2f} mm at {pt.name}; the interface says {want:g} mm")
        if pt.keepout is not None:
            k = pt.keepout
            start = [p + a * k.from_mm for p, a in zip(pt.position_mm, pt.axis)]
            zone = cylinder_solid(start, pt.axis, k.radius_mm, k.to_mm - k.from_mm)
            for o in _obstructions(ctx, zone):
                problems.append(f"{o['name']} fills {o['overlap_volume_mm3']:.1f} mm³ of the keep-out zone at {pt.name}")
                rows.append({"point": pt.name, "keepout_filled_by": o["name"], "overlap_volume_mm3": o["overlap_volume_mm3"]})
    limit = {"position_tolerance_mm": itf.position_tolerance_mm, "angle_tolerance_deg": itf.angle_tolerance_deg,
             "diameter_tolerance_mm": itf.diameter_tolerance_mm}
    if not problems:
        return _res(itf.id, "shared_interface", list(itf.parts), "pass", {"points": rows}, limit)
    return _res(itf.id, "shared_interface", list(itf.parts), "fail", {"points": rows}, limit,
                f"{itf.id} {itf.name}: " + "; ".join(problems) + ".")


def check_tool_access(r, ctx: FitContext) -> dict:
    rows, problems = [], []
    for s in r.screws:
        head, axis = list(s.head_point_mm), list(s.axis)
        if s.frame == "part":
            P = ctx.placement(s.part)
            head, axis = _xf(P, head), _xd(P, axis)
        start = [h + a * 0.05 for h, a in zip(head, axis)]
        path = cylinder_solid(start, axis, s.driver_diameter_mm / 2, s.driver_length_mm)
        obs = _obstructions(ctx, path)
        if not obs:
            rows.append({"screw": s.name, "clear_length_mm": s.driver_length_mm, "blocked_by": []})
            continue
        first = math.inf
        for o in obs:
            ax = np.asarray(axis)
            ts = [float((np.array([v.X, v.Y, v.Z]) - np.asarray(head)) @ ax) for v in o["common"].vertices()]
            o["from_mm"] = max(0.0, min(ts)) if ts else 0.0
            first = min(first, o["from_mm"])
        blockers = sorted(obs, key=lambda o: o["from_mm"])
        rows.append({"screw": s.name, "clear_length_mm": first,
                     "blocked_by": [{"name": o["name"], "from_mm": o["from_mm"], "overlap_volume_mm3": o["overlap_volume_mm3"]} for o in blockers]})
        b = blockers[0]
        problems.append(f"screw {s.name}: a {s.driver_diameter_mm:g} mm driver along {_fmt(axis)} is blocked by {b['name']} "
                        f"{b['from_mm']:.1f} mm from the head ({b['overlap_volume_mm3']:.0f} mm³ in the way); it needs {s.driver_length_mm:g} mm clear")
    limit = {"driver_length_mm": {s.name: s.driver_length_mm for s in r.screws}}
    parts = sorted({s.part for s in r.screws if s.part})
    if not problems:
        return _res(r.id, r.kind, parts, "pass", {"screws": rows}, limit)
    return _res(r.id, r.kind, parts, "fail", {"screws": rows}, limit, f"{r.id}: " + "; ".join(problems) + ".")


def check_style(part, ctx: FitContext, profile: dict) -> dict:
    from jig.pipeline import style

    cid = f"style:{part.id}"
    pl = part.placement
    cmp_ = style.compare(profile, ctx.shapes[part.id], name=part.name, material=part.material,
                         placement=None if pl is None else pl.matrix, attach_to=None if pl is None else pl.attach_to,
                         snap=ctx.ov, grid_tolerance_mm=ctx.brief.style.grid_tolerance_mm)
    accepted = ctx.brief.style.accepted
    open_, ok = [], []
    for d in cmp_["differences"]:
        reason = next((a.reason for a in accepted if a.item == d["item"] and a.part in (None, part.id)), None)
        if reason:
            ok.append({**d, "accepted": reason})
        else:
            open_.append(d)
    measured = {"differences": open_ + ok, "info": cmp_["info"]}
    limit = {"profile_pitch_mm": profile["hole_grid"]["pitch_mm"], "fasteners": profile["fasteners"]["sizes"],
             "printed_wall_min_mm": profile["printed_wall"]["min_mm"]}
    if not open_:
        return _res(cid, "style", [part.id], "pass", measured, limit)
    return _res(cid, "style", [part.id], "fail", measured, limit,
                f"{cid}: " + "; ".join(d["text"] for d in open_) + ". Fix it, or the planner lists it in style.accepted with a reason.")
