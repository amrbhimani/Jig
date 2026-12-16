"""Poses given by the caller (run(..., poses=[...])): each is checked like the saved pose for
overlaps and for clearance below the floor between parts that moved and parts that did not.
Runs in addition to the audit's own sampling."""

from __future__ import annotations

import numpy as np

from jig.audit.context import Ctx
from jig.audit.report import finding
from jig.snapshot.bvh import BVH


def run(ctx: Ctx, report, enabled: set[str], poses: list[dict]) -> None:
    from jig.audit import geom

    rows = []
    saved = ctx.pairs()
    for pose in poses:
        ids, lo, hi = ctx.boxes(pose)
        _, lo0, hi0 = ctx.boxes()
        moved = {o for i, o in enumerate(ids) if not (np.allclose(lo[i], lo0[i]) and np.allclose(hi[i], hi0[i]))}
        tree = BVH(lo, hi)
        n = 0
        for i, j in tree.pairs(max(ctx.opt.floor_mm, ctx.opt.preferred_mm)):
            a, b = sorted((ids[i], ids[j]))
            if (a in moved) == (b in moved):
                continue
            p = saved.get((a, b))
            if p is not None and (p.touching or p.overlapping):
                continue
            if not ctx.in_focus([a, b]):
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
                            f"In the given pose {pose}, {ctx.label(a)} overlaps {ctx.label(b)}: {vol:.1f} mm³, {dep.depth_mm:.2f} mm deep.",
                            pose=pose, numbers={"overlap_volume_mm3": vol, "overlap_depth_mm": dep.depth_mm}, limit={"overlap_volume_mm3": 0.0},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=dep.depth_mm,
                            draw={"segment": [dep.point_from.tolist(), dep.point_to.tolist()], "label": f"overlap {dep.depth_mm:.2f} mm", "focus": [a, b], "pose": pose, "overlap": True}))
            elif d.distance_mm < ctx.opt.floor_mm and d.distance_mm > ctx.opt.contact_tol_mm:
                report.findings.append(
                    finding("clearance", "warning", "measured", [a, b], [ctx.name(a), ctx.name(b)],
                            f"In the given pose {pose}, {ctx.label(a)} is {d.distance_mm:.2f} mm from {ctx.label(b)}, under the {ctx.opt.floor_mm:g} mm floor.",
                            pose=pose, numbers={"clearance_mm": d.distance_mm}, limit={"clearance_mm": ctx.opt.floor_mm},
                            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=ctx.opt.floor_mm - d.distance_mm,
                            draw={"segment": [d.point_a.tolist(), d.point_b.tolist()], "label": f"{d.distance_mm:.2f} mm", "focus": [a, b], "pose": pose}))
        rows.append({"pose": pose, "moved_parts": len(moved), "pairs_tested": n})
    report.checked["given_poses"] = rows
