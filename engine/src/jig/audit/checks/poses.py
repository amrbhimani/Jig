"""Poses given by the caller (run(..., poses=[...])): each is checked exactly at the values given,
like the saved pose, for overlaps and for clearance below the floor between parts that move
relative to each other (moved and still, or moved differently by two joints). Runs in addition to
the audit's own sampling, so a pose the caller names is never only approached by a sample near it."""

from __future__ import annotations

import numpy as np

from jig.audit.context import Ctx
from jig.audit.report import finding, unknown
from jig.snapshot.bvh import BVH


def run(ctx: Ctx, report, enabled: set[str], poses: list[dict]) -> None:
    from jig.audit import geom
    from jig.audit.checks.clearance import bridge, pass_through

    rows = []
    late: list[tuple[str, str]] = []  # not measured before the deadline
    saved = ctx.pairs()
    for pose in poses:
        ids, lo, hi = ctx.boxes(pose)
        group = motion_groups(ctx, ids, pose)
        place = ctx.placements_for(ids, pose)
        bridged = []
        moved = {o for o in ids if group[o] != 0}
        tree = BVH(lo, hi)
        n = 0
        for i, j in tree.pairs(max(ctx.opt.floor_mm, ctx.opt.preferred_mm)):
            a, b = sorted((ids[i], ids[j]))
            if group[a] == group[b]:
                continue  # moved together (or both still): their clearance is that of the saved pose
            p = saved.get((a, b))
            if p is not None and (p.touching or p.overlapping):
                continue
            if not ctx.in_focus([a, b]):
                continue
            if ctx.past_stop():
                late.append((a, b))
                continue
            n += 1
            sa, sb = ctx.shape(a, pose), ctx.shape(b, pose)
            d = geom.distance(sa, sb)
            vol = geom.common(sa, sb)[0] if d.distance_mm <= 1e-7 else 0.0
            ctx.note_closest(a, b, d.distance_mm, pose, d.point_a, d.point_b)
            if vol > ctx.opt.volume_tol_mm3:
                _, shp = geom.common(sa, sb)
                dep = geom.overlap_depth(sa, sb, shp)
                report.findings.append(
                    finding("interference", "blocker", "measured", [a, b], [ctx.name(a), ctx.name(b)],
                            f"In {ctx.pose_label(pose)}, {ctx.label(a)} overlaps {ctx.label(b)}: {vol:.1f} mm³, {dep.depth_mm:.2f} mm deep.",
                            pose=pose, numbers={"overlap_volume_mm3": vol, "overlap_depth_mm": dep.depth_mm}, limit={"overlap_volume_mm3": 0.0},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=dep.depth_mm,
                            draw={"segment": [dep.point_from.tolist(), dep.point_to.tolist()], "label": f"overlap {dep.depth_mm:.2f} mm", "focus": [a, b], "pose": pose, "overlap": True}))
            elif d.distance_mm < ctx.opt.floor_mm and d.distance_mm > ctx.opt.contact_tol_mm:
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
        rows.append({"pose": pose, "moved_parts": len(moved), "pairs_tested": n, "bridged_pass_through": bridged})
    if late:
        ctx.note_cut("pairs in named poses", len(late))
        parts = sorted({p for ab in late for p in ab})
        report.unknowns.append(unknown(
            "interference", "pose_pairs_not_measured",
            f"{len(late)} pairs of parts close together in the named or given poses were not measured: deadline. Clashes there are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], numbers={"pairs": len(late)}, reason="not measured: deadline"))
    report.checked["given_poses"] = rows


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
