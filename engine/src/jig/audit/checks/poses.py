"""Poses given by the caller (run(..., poses=[...])): each is checked exactly at the values given,
like the saved pose, for overlaps and for clearance below the floor between parts that move
relative to each other (moved and still, or moved differently by two joints). Runs in addition to
the audit's own sampling, so a pose the caller names is never only approached by a sample near it.

A pair that touches or overlaps in the saved pose is checked too, for clashes only (it is joined, so
a small gap says nothing): once one part has moved, the other may be deep inside it. It is reported
unless the overlap is the saved pose's own: in the same place, and no deeper. A pair whose shared
volume or distance the kernel cannot compute is an unknown."""

from __future__ import annotations

import math

import numpy as np

from jig.audit.context import Ctx
from jig.audit.report import finding, unknown
from jig.snapshot.bvh import BVH


def run(ctx: Ctx, report, enabled: set[str], poses: list[dict]) -> None:
    from jig.audit import contact, geom
    from jig.audit.checks.clearance import bridge, pass_through

    rows = []
    late: list[tuple[str, str]] = []  # not measured before the deadline
    failed: list[tuple[str, str]] = []  # the kernel could not compute it
    unsure: list[tuple[str, str]] = []  # not measured in the saved pose either
    saved = ctx.pairs()
    for pose in poses:
        ids, lo, hi = ctx.boxes(pose)
        group = motion_groups(ctx, ids, pose)
        place = ctx.placements_for(ids, pose)
        bridged = []
        moved = {o for o in ids if group[o] != 0}
        tree = BVH(lo, hi)
        n = n_joined = same = 0
        for i, j in tree.pairs(max(ctx.opt.floor_mm, ctx.opt.preferred_mm)):
            a, b = sorted((ids[i], ids[j]))
            if group[a] == group[b]:
                continue  # moved together (or both still): their clearance is that of the saved pose
            p = saved.get((a, b))
            joined = p is not None and (p.touching or p.overlapping)
            if not ctx.in_focus([a, b]):
                continue
            if ctx.past_stop():
                late.append((a, b))
                continue
            if p is not None and p.unmeasured:  # whether they are joined is not known, nor how long this would take
                unsure.append((a, b))
                continue
            n += 1
            n_joined += joined
            sa, sb = ctx.shape(a, pose), ctx.shape(b, pose)
            try:
                if joined:  # only whether they meet: cheap when they have moved apart
                    d = contact.distance(ctx, a, b, place[a], place[b], ctx.opt.contact_tol_mm)
                else:
                    d = geom.distance(sa, sb)
                vol, shp = _shared(sa, sb) if d.distance_mm <= 1e-7 else (0.0, None)
            except RuntimeError:  # geom.distance: the kernel found no answer
                failed.append((a, b))
                continue
            if vol is None:
                failed.append((a, b))
            if not joined:
                ctx.note_closest(a, b, d.distance_mm, pose, d.point_a, d.point_b)
            if vol is not None and vol > ctx.opt.volume_tol_mm3:
                dep = geom.overlap_depth(sa, sb, shp)
                if joined and _as_saved(ctx, p, vol, dep.depth_mm, shp, place[a], place[b]):
                    same += 1
                    continue
                flexible = ctx.is_flexible(a) or ctx.is_flexible(b)
                report.findings.append(
                    finding("interference", "warning" if flexible else "blocker", "measured", [a, b], [ctx.name(a), ctx.name(b)],
                            f"In {ctx.pose_label(pose)}, {ctx.label(a)} overlaps {ctx.label(b)}: {vol:.1f} mm³, {dep.depth_mm:.2f} mm deep"
                            + (" (a flexible part: check it is meant to deform)." if flexible else "."),
                            pose=pose, numbers={"overlap_volume_mm3": vol, "overlap_depth_mm": dep.depth_mm}, limit={"overlap_volume_mm3": 0.0},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=dep.depth_mm,
                            draw={"segment": [dep.point_from.tolist(), dep.point_to.tolist()], "label": f"overlap {dep.depth_mm:.2f} mm", "focus": [a, b], "pose": pose, "overlap": True}))
            elif not joined and d.distance_mm < ctx.opt.floor_mm:
                # a shaft turning in the bore its bearing fills (measured in this pose, as the
                # clearance check does in the saved pose): the gap is by design, not a clearance
                pt = pass_through(ctx, a, b, place[a], place[b])
                br = bridge(ctx, a, b) if pt is not None else None
                if br is not None:
                    bridged.append({"parts": [a, b], "bridged_by": br, **pt})
                    continue
                report.findings.append(
                    finding("clearance", "warning", "measured", [a, b], [ctx.name(a), ctx.name(b)],
                            f"In {ctx.pose_label(pose)}, {ctx.label(a)} is {d.distance_mm:.2f} mm from {ctx.label(b)}, under the {ctx.opt.floor_mm:g} mm floor.",
                            pose=pose, numbers={"clearance_mm": d.distance_mm}, limit={"clearance_mm": ctx.opt.floor_mm},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=ctx.opt.floor_mm - d.distance_mm,
                            draw={"segment": [d.point_a.tolist(), d.point_b.tolist()], "label": f"{d.distance_mm:.2f} mm", "focus": [a, b], "pose": pose}))
        rows.append({"pose": pose, "moved_parts": len(moved), "pairs_tested": n, "bridged_pass_through": bridged,
                     "joined_pairs_tested": n_joined, "overlaps_as_in_saved_pose": same})
    if late:
        ctx.note_cut("pairs in named poses", len(late))
        parts = sorted({p for ab in late for p in ab})
        report.unknowns.append(unknown(
            "interference", "pose_pairs_not_measured",
            f"{len(late)} pairs of parts close together in the named or given poses were not measured: deadline. Clashes there are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], numbers={"pairs": len(late)}, reason="not measured: deadline"))
    for pairs, what, reason in (
            (sorted(set(failed)), "the geometry kernel could not compute whether", "distance or shared-volume calculation failed"),
            (sorted(set(unsure)), "it was not measured (nor in the saved pose, where their check did not finish) whether", "not measured in the saved pose either")):
        if not pairs:
            continue
        parts = sorted({p for ab in pairs for p in ab})
        a, b = pairs[0]
        more = f" (and {len(pairs) - 1} more pairs)" if len(pairs) > 1 else ""
        report.unknowns.append(unknown(
            "interference", "pose_pairs_not_measured",
            f"In the named or given poses {what} {ctx.label(a)} and {ctx.label(b)}{more} "
            f"overlap. A clash there is possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], numbers={"pairs": len(pairs)},
            reason=reason))
    report.checked["given_poses"] = rows


def _shared(sa, sb):
    """(shared volume, shared solid); the volume is None when the kernel did not prove it. The one place
    this check asks for a volume."""
    from jig.audit import geom

    v, shp = geom.common(sa, sb)
    return (None if math.isnan(v) else v), shp


SAME_MM = 0.05  # an overlap this much deeper than in the saved pose, or this far from it, is another one


def _as_saved(ctx: Ctx, p, vol: float, depth: float, shp, Pa, Pb) -> bool:
    """Is this overlap the one the pair has in the saved pose? No larger and no deeper, and in the
    same place: its centre has not moved, seen from the robot, from one part or from the other (a
    press fit's ring stays with its bore while the shaft slides through)."""
    from jig.audit import geom

    if not p.overlapping or vol > p.overlap_mm3 * 1.02 + ctx.opt.volume_tol_mm3:
        return False
    was = ctx.overlap_shape(p)
    if was is None:
        return False
    if depth > geom.overlap_depth(ctx.shape(p.a), ctx.shape(p.b), was).depth_mm + SAME_MM:
        return False
    c0, c1 = geom.volume_centroid(was)[1], geom.volume_centroid(shp)[1]
    for m in (np.eye(4), Pa @ np.linalg.inv(ctx.placement(p.a)), Pb @ np.linalg.inv(ctx.placement(p.b))):
        if np.linalg.norm(m[:3, :3] @ c0 + m[:3, 3] - c1) <= SAME_MM:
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
