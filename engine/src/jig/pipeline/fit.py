"""Stage 2: fit and style. Parts placed in the robot through the overlay.

Clashes and clearances through motion come from jig.audit (through audit_adapter). This module
adds what is the pipeline's own: interface alignment with existing holes, shared interfaces
between new parts, tool access to every screw, robot-frame keep-out zones, and the style
comparison."""

from __future__ import annotations

import math

import numpy as np

from jig.pipeline import audit_adapter, moving
from jig.pipeline.partcheck import (
    EPS_MM3,
    _fmt,
    angle_deg,
    axis_offset,
    box_solid,
    match_hole,
    overlap_of,
    overlap_volume,
)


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

    def __init__(self, brief, overlay, shapes: dict, pictures_dir=None, audit_deadline_s: float | None = None) -> None:
        self.brief, self.ov, self.shapes = brief, overlay, shapes
        self.pictures_dir = pictures_dir
        self.audit_deadline_s = audit_deadline_s  # passed to the audit (None: its own default)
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

def make_overlay(snap, brief, shapes: dict):
    """The snapshot with every placed new part added (moves with what it is attached to), and the
    occurrences the brief removes or replaces left out of the checks."""
    from jig.snapshot.overlay import NewPart, Overlay

    placed = [p for p in brief.parts if p.placement is not None and p.id in shapes]
    return Overlay(snap, [NewPart(p.id, p.name, shapes[p.id], p.placement.matrix, attach_to=p.placement.attach_to,
                                  material=p.material, density_g_per_cm3=p.density()[0]) for p in placed],
                   removed=brief.removed())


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

def _worst(bad: list[dict]) -> dict:
    """The finding to hand the builder: the deepest overlap, else the smallest clearance."""
    def key(f):
        n = f.get("numbers", {})
        if "overlap_depth_mm" in n or "overlap_volume_mm3" in n:
            return (0, -n.get("overlap_depth_mm", 0.0), -n.get("overlap_volume_mm3", n.get("max_overlap_volume_mm3", 0.0)))
        return (1, n.get("clearance_mm", 0.0), 0.0)
    return min(bad, key=key)


def _joints_of(pose: dict) -> set[str]:
    return set(pose or {})


def _unmeasured_for(rep: dict, focus: list[str], named_joints: set[str], include_nearby: bool,
                    known_joints: set[str] | None = None) -> list[dict]:
    """The audit's unmeasured work (rep["unmeasured"]) this requirement rests on, erring on the side
    of unknown: an unknown that names one of its parts (the unmeasured pair may be another one: the
    audit lists parts, not pairs), or whose part list may be incomplete (empty, cut at the audit's
    cap, or a count saying there are more); and, when only the named motions count, about the saved
    pose or sharing a joint with the named motions (an unknown may gather work over several joints;
    joints are compared by name, and a name that is not one of the robot's joints counts as shared).
    The reason is quoted, never parsed."""
    focus_set = set(focus)
    reach = set(rep.get("focus_joints") or [])
    out = []
    for u in rep.get("unmeasured", []):
        parts = set(u.get("parts") or [])
        joints = set(u.get("joints") or [])
        # a slide that was not swept lists what it moves; that it can reach the focus is in focus_joints
        reaches = audit_adapter.not_swept(u) and bool(joints & reach)
        if audit_adapter.parts_list_complete(u) and not parts & focus_set and not reaches:
            continue
        if (not include_nearby and joints and not joints & named_joints
                and (known_joints is None or joints <= known_joints)):
            continue
        out.append(u)
    return out


def check_clearance(r, ctx: FitContext) -> dict:
    """The clearance result (_judge_clearance), plus what it cannot decide and must not pass over:
    `moving_contacts` (a new part touching a part that moves against it: a bearing, or a rub?) and
    `positions_not_checked` (a joint locked in the CAD whose parts could reach a new part) and
    `differs_nearby` (a robot part marked as different on the real robot). See jig.pipeline.moving.
    None of these changes the status. Motion beside a new part that nothing measured (a closed loop, a
    part that was not read: moving.not_measured) makes it unknown."""
    brief = ctx.brief
    parts = list(r.parts) or [p.id for p in brief.parts if p.placement is not None]
    focus = [ctx.occ(p) for p in parts]
    named = [pose for m in r.motions for pose in brief.motion(m).poses()]
    named_joints = {brief.motion(m).joint for m in r.motions} | {j for p in named for j in p}
    poses = _unique([{}] + named)
    rep = audit_adapter.run_audit(ctx.ov, focus=focus, poses=poses, floor_mm=r.min_mm, pictures_dir=ctx.pictures_dir,
                                  deadline_s=ctx.audit_deadline_s)
    unknown, risks = moving.not_measured(ctx, r, focus)
    rep = {**rep, "unmeasured": [*rep.get("unmeasured", []), *unknown]}
    res = _judge_clearance(r, ctx, rep, parts, focus, poses, named_joints)
    if risks:  # accepted for just these parts: shown whatever the result, and never a plain pass
        res = _accept_unmeasured(r, res, risks)
    ask, meant = moving.moving_contacts(ctx, r, rep.get("contacts", []), focus, named_joints)
    if ask:
        res["moving_contacts"] = ask
    if meant:
        res["measured"]["contacts_meant"] = meant
    locked = moving.positions_not_checked(ctx, r, rep["unknowns"], focus, named_joints)
    if locked:
        res["positions_not_checked"] = locked
    marked = moving.differs_nearby(ctx, parts, reach_mm=r.min_mm, rep=rep)
    if marked:
        res["differs_nearby"] = marked
    return res


def _accept_unmeasured(r, res: dict, risks: list[dict]) -> dict:
    """Motion nobody measured, for which the user accepted a risk naming its parts. It is said in
    `accepted_not_swept`, beside what the audit's own accepted overlaps left unmeasured, whatever the
    result; a check that would pass is accepted, with it in the message."""
    rows = []
    for u in risks:
        by = "; ".join(f"{a.id}, by {a.accepted_by} on {a.accepted_on}: {a.reason}" for a in u["accepted_by"])
        rows.append({"joints": u["joints"], "parts": u["parts"], "names": u["names"], "text": f"Accepted without a measurement ({by}). {u['summary'].rstrip('.')}."})
    res = {**res, "accepted_not_swept": [*(res.get("accepted_not_swept") or []), *rows]}
    if res["status"] in ("pass", "accepted"):
        ids = [*(res.get("accepted") or []), *(a.id for u in risks for a in u["accepted_by"])]
        res.update(status="accepted", accepted=list(dict.fromkeys(ids)), message=" ".join([res.get("message") or f"{r.id}:", *(x["text"] for x in rows)]))
    return res


def _judge_clearance(r, ctx: FitContext, rep: dict, parts: list[str], focus: list[str], poses: list[dict], named_joints: set[str]) -> dict:
    """Clashes and clearances of the new parts through every motion the brief names (each named
    pose checked exactly, as a pose given to the audit) and every joint the audit finds moving the
    parts or bringing others near them (swept through its whole range, alone and two at a time).
    A clash or a clearance under the minimum that was measured fails. Otherwise, when any pair,
    sweep or search the requirement rests on was not measured (the audit's deadline, its per-pair
    limit, the motion budget, the memory limit, a boolean the kernel could not compute), the result
    is unknown and names what was not measured and why: never a pass."""
    brief = ctx.brief
    findings = rep["findings"]
    nearby = sorted(set(rep["focus_joints"]) - named_joints)
    if not r.include_nearby_joints:  # only the named motions (and the saved pose) count
        findings = [f for f in findings if _joints_of(f.get("pose")) <= named_joints]
        nearby = []
    bad = []
    for f in findings:
        nums = f.get("numbers", {})
        clr = nums.get("clearance_mm")
        if f.get("severity") == "blocker" or (clr is not None and clr < r.min_mm) or "overlap_depth_mm" in nums or "overlap_volume_mm3" in nums:
            bad.append(f)
    closest = rep["closest"]
    if closest is not None and not r.include_nearby_joints and not _joints_of(closest.get("pose")) <= named_joints:
        closest = next((c for c in rep["closest_all"] if _joints_of(c.get("pose")) <= named_joints), None)
    measured = {
        "poses_given": len(poses),
        "motions": list(r.motions),
        "nearby_joints": nearby,
        "findings": [{k: f.get(k) for k in ("id", "check", "severity", "names", "pose", "numbers", "summary")} for f in findings],
        "closest": closest,
        "audit_time_s": rep["time_s"],
        "audit_counts": rep.get("counts", {}),
    }
    if rep.get("cut_off"):
        measured["audit_cut_off"] = rep["cut_off"]
    missing = _unmeasured_for(rep, focus, named_joints, r.include_nearby_joints, set(ctx.ov.joints))
    if missing:
        measured["not_measured"] = [{k: u.get(k) for k in ("kind", "names", "joints", "numbers", "reason", "summary")} for u in missing]
    limit = {"min_mm": r.min_mm}
    under = closest is not None and closest["clearance_mm"] < r.min_mm and not bad
    accepted = [a for a in brief.accepted if a.requirement == r.id]
    if accepted and (bad or under):
        items = bad if bad else [{"parts": closest["parts"], "numbers": {"clearance_mm": closest["clearance_mm"]},
                                  "pose": closest.get("pose") or {},
                                  "summary": f"{' and '.join(ctx.ov.occurrences[p].name for p in closest['parts'])} come "
                                             f"{closest['clearance_mm']:.2f} mm apart"}]
        res = _against_accepted(items, accepted, ctx)
        if res is not None:
            status, msg, rows = res
            measured["accepted"] = rows
            known = {frozenset(it["parts"]) for it in items}
            missing, growth = moving.accepted_not_swept(ctx, missing, known) if status != "fail" else (missing, [])
            if status != "fail" and missing:  # accepted as far as measured; the rest was not measured
                status, msg = "unknown", (f"{msg} Not known beyond that, because the audit did not measure everything this "
                                          f"clearance rests on ({missing[0].get('reason') or 'not measured'}): "
                                          f"{missing[0].get('summary', '').rstrip('.')}.")
            out = _res(r.id, r.kind, parts, status, measured, limit, f"{r.id}: {msg}", unknowns=rep["unknowns"],
                       picture=_worst(items).get("picture"), accepted=[row["id"] for row in rows])
            if growth:
                out["accepted_not_swept"] = growth
            return out
    if bad:
        f = _worst(bad)
        more = f" ({len(bad)} findings; the worst is given)" if len(bad) > 1 else ""
        msg = f"{r.id}: {f.get('summary', '').rstrip('.')}. The minimum clearance is {r.min_mm:g} mm{more}."
        return _res(r.id, r.kind, parts, "fail", measured, limit, msg, unknowns=rep["unknowns"], picture=f.get("picture"))
    if under:
        names = " and ".join(ctx.ov.occurrences[p].name for p in closest["parts"])
        msg = (f"{r.id}: {names} come {closest['clearance_mm']:.2f} mm apart at {pose_text(ctx.ov, closest.get('pose') or {}, sorted(named_joints))}; "
               f"the minimum clearance is {r.min_mm:g} mm.")
        return _res(r.id, r.kind, parts, "fail", measured, limit, msg, unknowns=rep["unknowns"])
    if missing:
        u = missing[0]
        more = f" ({len(missing) - 1} more like it in measured.not_measured)" if len(missing) > 1 else ""
        why = u.get("reason") or "not measured"
        closest_txt = (f" The closest clearance measured to a part that moves against it is {closest['clearance_mm']:.2f} mm." if closest is not None else "")
        msg = (f"{r.id}: not known, because the audit did not measure everything this clearance rests on ({why}): "
               f"{u.get('summary', '').rstrip('.')}.{more}{closest_txt}")
        return _res(r.id, r.kind, parts, "unknown", measured, limit, msg, unknowns=rep["unknowns"],
                    **({"cut_off": rep["cut_off"]} if rep.get("cut_off") else {}))
    if closest is None:
        if rep.get("search_mm") is None:
            return _res(r.id, r.kind, parts, "unknown", measured, limit,
                        f"{r.id}: the audit reported no closest clearance, so there is no measured number.", unknowns=rep["unknowns"])
        measured["clearance_at_least_mm"] = rep["search_mm"]
        near = nearest_beyond(ctx, focus, poses, NEAREST_REACH_MM)
        measured["nearest"] = near
        measured["nearest_reach_mm"] = NEAREST_REACH_MM
        if near is not None:
            note = (f"{r.id}: no part that moves against it comes within {rep['search_mm']:g} mm through the motions. The nearest part that moves against it is "
                    f"{near['names'][1]}, {near['clearance_mm']:.2f} mm from {near['names'][0]} at "
                    f"{pose_text(ctx.ov, near['pose'], sorted(named_joints))} (exact distance at the {len(poses)} poses checked).")
        else:
            note = (f"{r.id}: no part that moves against it comes within {rep['search_mm']:g} mm through the motions, nor is one within "
                    f"{NEAREST_REACH_MM:g} mm at the {len(poses)} poses checked.")
        note += " Parts fixed to the same body, or standing still like it, were not looked at here."
        return _res(r.id, r.kind, parts, "pass", measured, limit, unknowns=rep["unknowns"], note=note)
    return _res(r.id, r.kind, parts, "pass", measured, limit, unknowns=rep["unknowns"])


NEAREST_REACH_MM = 50.0  # how far nearest_beyond looks for a neighbour when the audit found none in its search


def nearest_beyond(ctx: FitContext, focus: list[str], poses: list[dict], reach_mm: float) -> dict | None:
    """The robot part nearest the new parts among those that move against them, and the pose, when the audit found nothing within its
    search distance: exact distance at each given pose to every part that moves relative to a new
    part (another link) and whose box is within reach_mm. None when nothing is within reach_mm."""
    from jig.audit.geom import distance

    focus_set = set(focus)
    moves: dict[tuple[str, str], bool] = {}  # does any joint move one against the other?
    best = None
    for pose in poses:
        ids, tree = ctx.ov.bvh(pose or None)
        row = {o: i for i, o in enumerate(ids)}
        for f in focus:
            if f not in row:
                continue
            k = row[f]
            cands = []
            for i in tree.query_box(tree.lo[k], tree.hi[k], reach_mm):
                o = ids[i]
                occ = ctx.ov.occurrences[o]
                if o == f or (o in focus_set and o < f) or {"field", "removed", "reference"} & set(occ.tags):
                    continue
                if (f, o) not in moves:
                    moves[f, o] = bool(moving.between(ctx.ov, f, o))
                if not moves[f, o]:  # fixed to the same body, or both stand still: no moving clearance to keep
                    continue
                gap = float(np.linalg.norm(np.maximum(0.0, np.maximum(tree.lo[i] - tree.hi[k], tree.lo[k] - tree.hi[i]))))
                cands.append((gap, o))
            shf = None
            for gap, o in sorted(cands):
                if best is not None and gap >= best["clearance_mm"]:
                    break  # boxes are conservative: nothing further can be nearer
                shf = shf if shf is not None else ctx.ov.shape(f, pose or None)
                d = distance(shf, ctx.ov.shape(o, pose or None))
                if d.distance_mm > reach_mm or (best is not None and d.distance_mm >= best["clearance_mm"]):
                    continue
                best = {"clearance_mm": d.distance_mm, "parts": [f, o],
                        "names": [ctx.ov.occurrences[f].name, ctx.ov.occurrences[o].name], "pose": dict(pose),
                        "points_mm": [d.point_a.tolist(), d.point_b.tolist()]}
    return best


ACCEPT_TOL = {"overlap_depth_mm": 0.05, "clearance_mm": 0.05}  # mm; volumes: 2% or 1 mm3


def _worse(now: dict, then: dict) -> list[str]:
    """What got worse than the accepted numbers, in words; empty when nothing did."""
    out = []
    clash_now = "overlap_depth_mm" in now or "overlap_volume_mm3" in now
    clash_then = "overlap_depth_mm" in then or "overlap_volume_mm3" in then
    if clash_now and not clash_then:
        out.append(f"it now overlaps ({now.get('overlap_depth_mm', 0.0):.2f} mm deep) where {then['clearance_mm']:.2f} mm clearance was accepted")
        return out
    if "overlap_depth_mm" in now and "overlap_depth_mm" in then and now["overlap_depth_mm"] > then["overlap_depth_mm"] + ACCEPT_TOL["overlap_depth_mm"]:
        out.append(f"{now['overlap_depth_mm']:.2f} mm deep against {then['overlap_depth_mm']:.2f} mm accepted")
    if "overlap_volume_mm3" in now and "overlap_volume_mm3" in then and \
            now["overlap_volume_mm3"] > then["overlap_volume_mm3"] + max(1.0, 0.02 * then["overlap_volume_mm3"]):
        out.append(f"{now['overlap_volume_mm3']:.2f} mm3 of overlap against {then['overlap_volume_mm3']:.2f} mm3 accepted")
    if "clearance_mm" in now and "clearance_mm" in then and now["clearance_mm"] < then["clearance_mm"] - ACCEPT_TOL["clearance_mm"]:
        out.append(f"{now['clearance_mm']:.2f} mm clearance against {then['clearance_mm']:.2f} mm accepted")
    return out


def _against_accepted(items: list[dict], accepted: list, ctx: FitContext):
    """Match each failing finding with an accepted risk (its parts named in the record). Returns
    None when some finding is not accepted (the check fails as usual); else (status, message, rows):
    "accepted" when every one is still within what was accepted, "fail" when one got worse."""
    recs = []
    for a in accepted:
        occ = set()
        for p in a.parts:
            occ.add(p if ":" in p else ctx.occ(p))
        recs.append((a, occ))
    rows, worse_rows = [], []
    for f in items:
        match = [(a, occ) for a, occ in recs if occ <= set(f.get("parts", []))]
        if not match:
            return None
        a, _ = match[0]
        nums = {k: float(v) for k, v in f.get("numbers", {}).items() if k in ("overlap_depth_mm", "overlap_volume_mm3", "clearance_mm")}
        w = _worse(nums, a.numbers)
        row = {"id": a.id, "summary": f.get("summary", ""), "pose": f.get("pose") or {}, "numbers_now": nums,
               "numbers_accepted": dict(a.numbers), "accepted_by": a.accepted_by, "accepted_on": a.accepted_on,
               "reason": a.reason, "worse": w}
        rows.append(row)
        if w:
            worse_rows.append(row)
    if worse_rows:
        row = worse_rows[0]
        return "fail", (f"worse than the accepted risk {row['id']}: {'; '.join(row['worse'])}. "
                        f"{row['summary'].rstrip('.')}. Accepted by {row['accepted_by']} on {row['accepted_on']}: {row['reason']}"), rows
    ids = ", ".join(dict.fromkeys(r["id"] for r in rows))
    row = rows[0]
    return "accepted", (f"accepted, still present ({ids}, by {row['accepted_by']} on {row['accepted_on']}: {row['reason']}). "
                        f"{row['summary'].rstrip('.')}."), rows


def check_keep_out_robot(r, ctx: FitContext) -> dict:
    """The part (in the robot frame, at the saved pose and the motions' poses) against a box:
    no volume inside, and at least min_mm outside. Reports the smallest distance and its pose."""
    from jig import measure

    zone = box_solid(r.box.min_mm, r.box.max_mm)
    occ = ctx.occ(r.part)
    poses = _unique([{}] + [p for m in r.motions for p in ctx.brief.motion(m).poses()])
    worst = (0.0, {})
    near = (math.inf, {})
    for pose in poses:
        sh = ctx.ov.shape(occ, pose)
        v = overlap_volume(sh, zone)
        if v > worst[0]:
            worst = (v, pose)
        d = 0.0 if v > EPS_MM3 else measure.min_distance(sh, zone)["distance_mm"]
        if d < near[0]:
            near = (d, pose)
    measured = {"overlap_volume_mm3": worst[0], "worst_pose": worst[1], "distance_mm": near[0], "closest_pose": near[1],
                "poses_checked": len(poses)}
    limit = {"overlap_volume_mm3": 0.0, "min_mm": r.min_mm}
    name = ctx.brief.part(r.part).name
    box = f"the keep-out box {_fmt(r.box.min_mm)} to {_fmt(r.box.max_mm)} mm"
    if worst[0] > EPS_MM3:
        where = ", ".join(f"{k} {v:g}" for k, v in worst[1].items()) or "the saved pose"
        return _res(r.id, r.kind, [r.part], "fail", measured, limit,
                    f"{r.id} {name}: {worst[0]:.1f} mm³ of the part is inside {box} at {where}.")
    if near[0] < r.min_mm - 1e-9:
        where = ", ".join(f"{k} {v:g}" for k, v in near[1].items()) or "the saved pose"
        return _res(r.id, r.kind, [r.part], "fail", measured, limit,
                    f"{r.id} {name}: the part comes {near[0]:.2f} mm from {box} at {where}; it must stay {r.min_mm:g} mm away.")
    return _res(r.id, r.kind, [r.part], "pass", measured, limit)


EXISTING_HOLE_MARGIN_MM = 1.0  # an existing hole may be at most this much larger than the new part's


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
        # Coaxial is not enough: a screw sized for the new hole falls through a larger clearance
        # hole (an M4 screw over a 14 mm hole holds nothing). The existing hole must be the
        # pattern's own size for that fastener.
        old_max = ih.existing_diameter_max_mm if ih.existing_diameter_max_mm is not None else new["diameter_mm"] + EXISTING_HOLE_MARGIN_MM
        row["existing_diameter_max_mm"] = old_max
        if old["diameter_mm"] > old_max + 1e-6:
            problems.append(f"{label}: {name} {new['id']} ({new['diameter_mm']:.1f} mm) lines up with a {old['diameter_mm']:.1f} mm hole in "
                            f"{ctx.ov.occurrences[r.occurrence].name}, larger than {old_max:.1f} mm: a fastener for the "
                            f"{new['diameter_mm']:.1f} mm hole passes through it and holds nothing. Use a hole of the pattern's own size")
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
        o = overlap_of(ctx.ov.shape(oid), solid)
        if o.volume_mm3 > EPS_MM3:
            out.append({"occurrence": oid, "name": ctx.ov.occurrences[oid].name, "overlap_volume_mm3": o.volume_mm3, "points": o.points()})
    return out


def check_shared_interface(itf, ctx: FitContext) -> dict:
    rows, problems, unread = [], [], []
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
            unread += [f"{x} at {pt.name}" for x in moving.unread_in(ctx, zone)]
            for o in _obstructions(ctx, zone):
                problems.append(f"{o['name']} fills {o['overlap_volume_mm3']:.1f} mm³ of the keep-out zone at {pt.name}")
                rows.append({"point": pt.name, "keepout_filled_by": o["name"], "overlap_volume_mm3": o["overlap_volume_mm3"]})
    limit = {"position_tolerance_mm": itf.position_tolerance_mm, "angle_tolerance_deg": itf.angle_tolerance_deg,
             "diameter_tolerance_mm": itf.diameter_tolerance_mm}
    if not problems and unread:
        return _res(itf.id, "shared_interface", list(itf.parts), "unknown", {"points": rows, "not_read": unread}, limit,
                    _not_read(itf.id, "whether the keep-out zones are free", unread))
    if not problems:
        return _res(itf.id, "shared_interface", list(itf.parts), "pass", {"points": rows}, limit)
    return _res(itf.id, "shared_interface", list(itf.parts), "fail", {"points": rows}, limit,
                f"{itf.id} {itf.name}: " + "; ".join(problems) + ".")


def _not_read(check_id: str, what: str, unread: list[str]) -> str:
    return (f"{check_id}: not known {what}, because the import could not read the geometry of {', '.join(unread)}, which may stand there. "
            "Import it again, or look on the robot.")


def check_tool_access(r, ctx: FitContext) -> dict:
    rows, problems, unread = [], [], []
    for s in r.screws:
        head, axis = list(s.head_point_mm), list(s.axis)
        if s.frame == "part":
            P = ctx.placement(s.part)
            head, axis = _xf(P, head), _xd(P, axis)
        start = [h + a * 0.05 for h, a in zip(head, axis)]
        path = cylinder_solid(start, axis, s.driver_diameter_mm / 2, s.driver_length_mm)
        obs = _obstructions(ctx, path)
        unread += [f"{x} at screw {s.name}" for x in moving.unread_in(ctx, path)]
        if not obs:
            rows.append({"screw": s.name, "clear_length_mm": s.driver_length_mm, "blocked_by": []})
            continue
        first = math.inf
        for o in obs:
            ax = np.asarray(axis)
            ts = ((o["points"] - np.asarray(head)) @ ax).tolist()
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
    if not problems and unread:
        return _res(r.id, r.kind, parts, "unknown", {"screws": rows, "not_read": unread}, limit, _not_read(r.id, "whether the driver has room", unread))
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
