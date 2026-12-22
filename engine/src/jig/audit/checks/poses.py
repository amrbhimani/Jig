"""Poses given by the caller (run(..., poses=[...])): each is checked exactly at the values given,
like the saved pose, for overlaps and for clearance below the floor between parts that move
relative to each other (moved and still, or moved differently by two joints). Runs in addition to
the audit's own sampling, so a pose the caller names is never only approached by a sample near it.

A pair that touches or overlaps in the saved pose is checked too, for clashes only (it is joined, so
a small gap says nothing): once one part has moved, the other may be deep inside it. It is reported
unless the overlap is the saved pose's own: in the same place, no larger and reaching no further. A pair whose shared
volume (jig.audit.shared) or distance cannot be told is an unknown.

The pairs of all poses are measured together, in worker processes and each within Options.exact_cap_s, like those of the
saved pose: a pair that takes longer is stopped, and an unknown. How deep an overlap is comes after that with a limit of
its own: a clash is reported with or without its depth."""

from __future__ import annotations

import numpy as np

from jig.audit.context import Ctx, _log_progress
from jig.audit.report import finding, unknown
from jig.snapshot.bvh import BVH


def run(ctx: Ctx, report, enabled: set[str], poses: list[dict]) -> None:
    from jig.audit import parallel
    from jig.audit.checks.clearance import bridge, pass_through

    rows = []
    todo = []  # per pose: the pose, its row, and its pairs with their tasks
    stopped: dict[str, list[tuple[str, str]]] = {}  # why -> pairs past their own limit
    as_before: dict[str, list[tuple[str, str]]] = {}  # why -> they overlap here and in the saved pose, and whether more was not told
    late: list[tuple[str, str]] = []  # not measured before the deadline
    failed: list[tuple[str, str]] = []  # the kernel could not compute it
    unsure: list[tuple[str, str]] = []  # not measured in the saved pose either
    saved = ctx.pairs()
    for pose in poses:
        ids, lo, hi = ctx.boxes(pose)
        group = motion_groups(ctx, ids, pose)
        pairs = []
        moved = {o for o in ids if group[o] != 0}
        tree = BVH(lo, hi)
        for i, j in tree.pairs(max(ctx.opt.floor_mm, ctx.opt.preferred_mm)):
            a, b = sorted((ids[i], ids[j]))
            if group[a] == group[b]:
                continue  # moved together (or both still): their clearance is that of the saved pose
            p = saved.get((a, b))
            joined = p is not None and (p.touching or p.overlapping)
            if not ctx.in_focus([a, b]):
                continue
            if p is not None and p.unmeasured:  # whether they are joined is not known, nor how long this would take
                unsure.append((a, b))
                continue
            was = (p.overlap_mm3, p.overlap_points, p.detail.get("inside")) if joined and p.overlapping else None
            pairs.append((a, b, pose, joined, was))
        todo.append((pose, len(moved), pairs))
    tasks = [t for _pose, _moved, pairs in todo for t in pairs]
    run = lambda fn, ts, what: parallel.run_capped(ctx, f"jig.audit.checks.poses.{fn}", ts, ctx.opt.exact_cap_s, min_tasks=1, progress=_log_progress(what))
    done = run("pose_task", [t[:4] for t in tasks], "pairs in named poses")
    over = {}  # number of a pair that overlaps -> its saved overlap, when this one is no larger and may be the same
    for k, r in enumerate(done):
        if isinstance(r, dict) and (r["overlap_mm3"] or 0.0) > ctx.opt.volume_tol_mm3:
            was = tasks[k][4]
            over[k] = was if was is not None and _no_larger(ctx, r["overlap_mm3"], was[0]) else None
    depths = dict(zip(over, run("overlap_task", [(*tasks[k][:3], was) for k, was in over.items()], "overlaps in named poses")))
    k = -1
    for pose, n_moved, pairs in todo:
        bridged = []
        n = n_joined = same = 0
        for a, b, _pose, joined, _was in pairs:
            k += 1
            r = done[k]
            if isinstance(r, parallel.NotRun):
                late.append((a, b))
                continue
            n += 1
            n_joined += joined
            if isinstance(r, parallel.TimedOut):
                stopped.setdefault(r.why, []).append((a, b))
                continue
            vol = r["overlap_mm3"]  # None: not proven
            if vol is None:
                failed.append((a, b))
            if "distance_mm" not in r:
                continue
            seg = [r["point_a"], r["point_b"]]
            if not joined:
                ctx.note_closest(a, b, r["distance_mm"], pose, *map(np.asarray, seg))
            if k in depths:
                d = depths[k]
                why = "deadline" if isinstance(d, parallel.NotRun) else f"the check {d.why}" if isinstance(d, parallel.TimedOut) else None
                if isinstance(d, parallel.NotRun):
                    ctx.note_cut("clash depths")
                if why and over[k] is not None:
                    as_before.setdefault(why, []).append((a, b))
                    continue
                if not why and d["as_saved"]:
                    same += 1
                    continue
                dep, seg = (None, None) if why else (d["depth_mm"], d["segment"])
                deep = f" (its depth was not measured: {why})" if why else f", {dep:.2f} mm deep"
                flexible = ctx.is_flexible(a) or ctx.is_flexible(b)
                report.findings.append(
                    finding("interference", "warning" if flexible else "blocker", "measured", [a, b], [ctx.name(a), ctx.name(b)],
                            f"In {ctx.pose_label(pose)}, {ctx.label(a)} overlaps {ctx.label(b)}: {vol:.1f} mm³{deep}"
                            + (" (a flexible part: check it is meant to deform)." if flexible else "."),
                            pose=pose, numbers={"overlap_volume_mm3": vol, **({} if why else {"overlap_depth_mm": dep})}, limit={"overlap_volume_mm3": 0.0},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=vol if why else dep,
                            draw={"segment": seg, "label": "overlap" if why else f"overlap {dep:.2f} mm", "focus": [a, b], "pose": pose, "overlap": True}))
            elif not joined and r["distance_mm"] < ctx.opt.floor_mm:
                # a shaft turning in the bore its bearing fills (measured in this pose, as the
                # clearance check does in the saved pose): the gap is by design, not a clearance
                place = ctx.placements_for([a, b], pose)
                pt = pass_through(ctx, a, b, place[a], place[b])
                br = bridge(ctx, a, b) if pt is not None else None
                if br is not None:
                    bridged.append({"parts": [a, b], "bridged_by": br, **pt})
                    continue
                report.findings.append(
                    finding("clearance", "warning", "measured", [a, b], [ctx.name(a), ctx.name(b)],
                            f"In {ctx.pose_label(pose)}, {ctx.label(a)} is {r['distance_mm']:.2f} mm from {ctx.label(b)}, under the {ctx.opt.floor_mm:g} mm floor.",
                            pose=pose, numbers={"clearance_mm": r["distance_mm"]}, limit={"clearance_mm": ctx.opt.floor_mm},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=ctx.opt.floor_mm - r["distance_mm"],
                            draw={"segment": seg, "label": f"{r['distance_mm']:.2f} mm", "focus": [a, b], "pose": pose}))
        rows.append({"pose": pose, "moved_parts": n_moved, "pairs_tested": n, "bridged_pass_through": bridged,
                     "joined_pairs_tested": n_joined, "overlaps_as_in_saved_pose": same})
    if late:
        ctx.note_cut("pairs in named poses", len(late))
        parts = sorted({p for ab in late for p in ab})
        report.unknowns.append(unknown(
            "interference", "pose_pairs_not_measured",
            f"{len(late)} pairs of parts close together in the named or given poses were not measured: deadline. Clashes there are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], numbers={"pairs": len(late)}, reason="not measured: deadline"))
    possible = "overlap. A clash there is possible."
    for pairs, what, end, reason in (
            *((sorted(set(ab)), f"the check {why}, so it is not known whether", possible, f"the exact check {why}") for why, ab in sorted(stopped.items())),
            *((sorted(set(ab)), "", f"overlap, as they do in the saved pose. Whether more than there was not measured: {why}. A clash is possible.", f"not measured: {why}")
              for why, ab in sorted(as_before.items())),
            (sorted(set(failed)), "the geometry kernel could not compute whether", possible, "distance or shared-volume calculation failed"),
            (sorted(set(unsure)), "it was not measured (nor in the saved pose, where their check did not finish) whether", possible, "not measured in the saved pose either")):
        if not pairs:
            continue
        parts = sorted({p for ab in pairs for p in ab})
        a, b = pairs[0]
        more = f" (and {len(pairs) - 1} more pairs)" if len(pairs) > 1 else ""
        report.unknowns.append(unknown(
            "interference", "pose_pairs_not_measured",
            f"In the named or given poses {what + ' ' if what else ''}{ctx.label(a)} and {ctx.label(b)}{more} {end}",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], numbers={"pairs": len(pairs)},
            reason=reason))
    report.checked["given_poses"] = rows


def pose_task(ctx: Ctx, task) -> dict:
    """One pair in one pose: its distance and what it shares (None: not proven)."""
    from jig.audit import contact, geom, shared

    a, b, pose, joined = task
    P = ctx.placements_for([a, b], pose)
    try:
        if joined:  # only whether they meet: cheap when they have moved apart
            d = contact.distance(ctx, a, b, P[a], P[b], ctx.opt.contact_tol_mm)
        else:
            d = geom.distance(ctx.shape(a, pose), ctx.shape(b, pose))
        o = shared.overlap(ctx, a, b, P[a], P[b]) if d.distance_mm <= 1e-7 else None
    except RuntimeError:  # geom.distance: the kernel found no answer
        return {"overlap_mm3": None}
    return {"distance_mm": d.distance_mm, "overlap_mm3": 0.0 if o is None else None if not o.measured else o.volume_mm3,
            **{k: None if joined else getattr(d, k).tolist() for k in ("point_a", "point_b")}}


def overlap_task(ctx: Ctx, task) -> dict:
    """Is an overlap in a pose the saved pose's own, and if not how deep is it? was: (volume, points or None, the part
    wholly inside the other or None) of the pair's overlap in the saved pose, None when it cannot be that one."""
    from jig.audit import shared

    a, b, pose, was = task
    P = ctx.placements_for([a, b], pose)
    o = shared.overlap(ctx, a, b, P[a], P[b])
    if was is not None and _as_saved(ctx, a, b, was, o, P[a], P[b]):
        return {"as_saved": True}
    dep = o.depth()
    return {"as_saved": False, "depth_mm": dep.depth_mm, "segment": [dep.point_from.tolist(), dep.point_to.tolist()]}


SAME_MM = 0.05  # an overlap that reaches this much further than in the saved pose is another one


def _no_larger(ctx: Ctx, now_mm3: float, saved_mm3: float) -> bool:
    return now_mm3 <= saved_mm3 * 1.02 + ctx.opt.volume_tol_mm3


def _as_saved(ctx: Ctx, a: str, b: str, saved: tuple, o, Pa, Pb) -> bool:
    """Is this overlap the one the pair has in the saved pose? No larger, and reaching no further in
    any direction, seen from the robot, from one part or from the other (a press fit's ring stays
    with its bore while the shaft slides through). Not judged by how far the parts must move to come
    clear: for a ring that depends on how much shaft is left beyond it."""
    from jig.audit import geom, shared

    volume_mm3, was, inside = saved
    if not _no_larger(ctx, o.volume_mm3, volume_mm3):
        return False
    if was is None:  # as Ctx.overlap_points finds them
        was = geom.mesh_points(ctx.shape(inside), 0.05) if inside is not None else shared.overlap(ctx, a, b).points()
    now = o.points()
    if not len(was) or not len(now):
        return False
    lo, hi = was.min(axis=0), was.max(axis=0)
    for m in (np.eye(4), Pa @ np.linalg.inv(ctx.placement(a)), Pb @ np.linalg.inv(ctx.placement(b))):
        back = np.linalg.inv(m)
        moved = now @ back[:3, :3].T + back[:3, 3]
        lo1, hi1 = moved.min(axis=0), moved.max(axis=0)
        if np.all(lo1 >= lo - SAME_MM) and np.all(hi1 <= hi + SAME_MM):
            return True
    return False


def motion_groups(ctx: Ctx, ids, pose) -> dict[str, int]:
    """Parts grouped by how the pose moved them from the saved pose (0 = not moved). Two parts in
    different groups move relative to each other, so their clearance must be measured in this
    pose. Read from the placements, not the boxes: a round shaft turning on its axis keeps its box
    but still carries what is mounted on it."""
    ids = list(ids)
    p0 = ctx.placements_for(ids, None)
    p1 = ctx.placements_for(ids, pose)
    keys: dict[tuple, int] = {}
    out = {}
    for o in ids:
        delta = p1[o] @ np.linalg.inv(p0[o])
        if np.allclose(delta, np.eye(4), atol=1e-7):
            out[o] = 0
            continue
        k = tuple(np.round(delta[:3].ravel(), 6))
        out[o] = keys.setdefault(k, len(keys) + 1)
    return out
