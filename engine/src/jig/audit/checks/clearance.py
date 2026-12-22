"""Clearance floor: every moving part against everything that does not move with it, over the
joint's whole range (from the motion sweeps), plus parts that turn on their own axis (constant
clearance, measured in the saved pose) and both runs of every belt and chain.

Below the floor (default 3 mm) is a warning; between the floor and the preferred clearance
(5 mm) a note. Excluded, counted and listed: pairs touching in the saved pose (mounts, slides),
shafts passing through a bore with a bearing or bushing filling the gap, and approaches that
happen while the moving part is already in a reported clash."""

from __future__ import annotations

import numpy as np

from jig.audit.checks import motion
from jig.audit.context import Ctx
from jig.audit.report import finding, unknown
from jig.audit.sweep import dof_by_label


def pass_through(ctx: Ctx, a: str, b: str, pa=None, pb=None) -> dict | None:
    """A round part of A runs through a bore of B with radial room (a shaft through a plate hole)."""
    best = None
    for inner, rin, outer, rout in ((a, ctx.rounds(a, pa), b, ctx.rounds(b, pb)), (b, ctx.rounds(b, pb), a, ctx.rounds(a, pa))):
        for s in rin:
            if not s.convex:
                continue
            for h in rout:
                if h.convex or not s.parallel(h) or s.axial_overlap(h) <= 1e-6:
                    continue
                e = s.offset_to(h)
                if e + s.radius_mm <= h.radius_mm + 1e-6:
                    gap = h.radius_mm - s.radius_mm - e
                    if best is None or gap < best["radial_gap_mm"]:
                        best = {"shaft": inner, "bore": outer, "radial_gap_mm": gap, "offset_mm": e, "bore_diameter_mm": 2 * h.radius_mm, "shaft_diameter_mm": 2 * s.radius_mm}
    return best


def bridge(ctx: Ctx, a: str, b: str) -> str | None:
    """A third part touching both (a bearing between a shaft and its plate)."""
    ca, cb = set(ctx.contacts_of(a)), set(ctx.contacts_of(b))
    common = sorted((ca & cb) - {a, b})
    pref = [c for c in common if ctx.kind.get(c) in ("bearing", "standoff", "collar", "hub")]
    return (pref or common or [None])[0]


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    from jig.audit import parallel

    floor, pref = ctx.opt.floor_mm, max(ctx.opt.preferred_mm, ctx.opt.floor_mm)
    per_dof = motion.plan(ctx)
    excluded = {"touching_in_saved_pose": [], "bridged_pass_through": [], "while_in_clash": []}
    rows = []  # (label, a, b, distance, value or None, points)
    for key, r in ctx.sweeps.items():
        if not isinstance(key, tuple):
            continue
        label, a, b = key
        cl = r.get("closest")
        if r["clashes"] or cl is None or cl["distance_mm"] >= pref:
            continue
        rows.append((label, a, b, cl["distance_mm"], cl["value"], cl["point_a"], cl["point_b"], "sampled"))
    # parts turning on their own axis: constant clearance, from the saved pose; each pair in a worker and within its limit
    sym_checked = 0
    turning: list[tuple] = []  # (joint, dof's label, part, the part near it)
    stopped: dict[str, list[tuple]] = {}  # why -> pairs past their own limit
    late: list[tuple] = []  # not measured before the deadline
    ids, lo, hi = ctx.boxes()
    idx = {o: i for i, o in enumerate(ids)}
    from jig.snapshot.bvh import BVH

    tree = BVH(lo, hi)
    for d in ctx.dofs():
        if d.sweep_range() is None or ctx.moved_error(d.joint):
            continue
        moving = set(ctx.moved_by(d.joint))
        for a in sorted(moving):
            if not ctx.symmetric(a, d) or a not in idx:
                continue
            for k in tree.query_box(lo[idx[a]], hi[idx[a]], pref):
                b = ids[k]
                if b in moving or (ctx.focus is not None and not ctx.in_focus([a, b])):
                    continue
                turning.append((d.joint, d.label, a, b))
    pairs = list(dict.fromkeys(t[2:] for t in turning))
    gaps = dict(zip(pairs, parallel.run_capped(ctx, "jig.audit.checks.modelling.gap_task", pairs, ctx.opt.exact_cap_s, min_tasks=1)))
    for joint, label, a, b in turning:
        r = gaps[a, b]
        if isinstance(r, parallel.NotRun):
            late.append((joint, a, b))
            continue
        if isinstance(r, parallel.TimedOut):
            stopped.setdefault(r.why, []).append((joint, a, b))
            continue
        sym_checked += 1
        ctx.note_closest(a, b, r["distance_mm"], {}, np.asarray(r["point_a"]), np.asarray(r["point_b"]))
        if r["distance_mm"] < pref:
            rows.append((label, a, b, r["distance_mm"], None, r["point_a"], r["point_b"], "measured"))
    found: dict[tuple, list] = {}
    for label, a, b, dist, value, pa, pb, conf in sorted(rows, key=lambda t: (t[0], t[1], t[2])):
        p = ctx.pair(a, b)
        if p is not None and (p.touching or p.overlapping):
            excluded["touching_in_saved_pose"].append({"joint": label, "parts": [a, b], "kind": p.kind})
            continue
        pt = pass_through(ctx, a, b)
        if pt is not None:
            br = bridge(ctx, a, b)
            if br is not None:
                excluded["bridged_pass_through"].append({"joint": label, "parts": [a, b], "bridged_by": br, **pt})
                continue
        if value is not None and any(f - 1e-6 <= value <= t + 1e-6 for f, t in motion.clash_intervals(ctx, label, a)):
            excluded["while_in_clash"].append({"joint": label, "parts": [a, b], "distance_mm": dist, "at": value})
            continue
        found.setdefault((label, ctx.occ[a].component, ctx.occ[b].component), []).append((a, b, dist, value, pa, pb, conf))
    for (label, _ca, _cb), items in sorted(found.items()):
        a, b, dist, value, pa, pb, conf = min(items, key=lambda t: t[2])
        parts = sorted({p for it in items for p in (it[0], it[1])})
        if label not in ctx.whole and not ctx.in_focus(parts):
            continue
        d = dof_by_label(ctx, label)
        sev = "warning" if dist < floor else "note"
        lim = floor if dist < floor else pref
        where = f" at {label} {value:.1f} {d.unit}" if value is not None else f" (it turns on its own axis with {label})"
        summary = f"{ctx.label(a)} passes {dist:.2f} mm from {ctx.label(b)}{where}, under the {lim:g} mm {'floor' if dist < floor else 'preferred clearance'}."
        pose = {} if value is None else ({d.joint: {d.dof: value}} if d.multi else {d.joint: value})
        report.findings.append(
            finding(
                "clearance",
                sev,
                conf,
                parts,
                [ctx.name(p) for p in parts],
                summary,
                pose=pose,
                numbers={"clearance_mm": dist, **({f"at_{d.unit}": value} if value is not None else {})},
                limit={"clearance_mm": lim, "floor_mm": floor, "preferred_mm": pref},
                hidden_involved=any(ctx.hidden(p) for p in parts),
                size=lim - dist,
                draw={"segment": [pa, pb], "centre": ((np.asarray(pa) + np.asarray(pb)) / 2).tolist(), "label": f"{dist:.2f} mm", "focus": [a, b], "pose": pose},
            )
        )
    if late:
        ctx.note_cut("clearances", len(late))
    for missing, why in ((late, "deadline"), *((ab, f"the exact check {w}") for w, ab in sorted(stopped.items()))):
        if not missing:
            continue
        parts = sorted({p for _j, a, b in missing for p in (a, b)})
        report.unknowns.append(unknown(
            "clearance", "clearances_not_measured",
            f"{len(missing)} clearance{'s' if len(missing) > 1 or missing is late else ''} of parts turning on their own axis {'were' if len(missing) > 1 or missing is late else 'was'} "
            f"not measured: {why}. Tight ones are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=sorted({j for j, _a, _b in missing}),
            numbers={"pairs": len(missing)}, reason=f"not measured: {why}"))
    belts = _belts(ctx, report, floor, pref, excluded)
    report.checked["clearance"] = {
        "floor_mm": floor,
        "preferred_mm": pref,
        "moving_pairs_swept": sum(1 for k, r in ctx.sweeps.items() if isinstance(k, tuple) and not r.get("not_run") and r.get("timed_out_s") is None),
        "turning_parts_pairs_measured": sym_checked,
        "excluded_counts": {k: len(v) for k, v in excluded.items()},
        "excluded": excluded,
        "belts": belts,
        "joints_not_swept": sorted(k for k, v in per_dof.items() if v.get("skipped")),
    }


def belt_pulleys(ctx: Ctx, belt: str) -> list[str]:
    return sorted(c for c in ctx.contacts_of(belt) if ctx.kind.get(c) in ("pulley", "sprocket"))


def pulley_axis(ctx: Ctx, occ: str):
    rs = [r for r in ctx.rounds(occ) if r.convex]
    if not rs:
        return None
    r = max(rs, key=lambda r: (r.radius_mm, r.area_mm2))
    mid = r.origin + r.axis * (r.t0 + r.t1) / 2
    return mid, r.axis, r.radius_mm


def _run_name(n: np.ndarray) -> str:
    k = int(np.argmax(np.abs(n)))
    s = n[k] > 0
    if k == 2:
        return "upper" if s else "lower"
    return f"{'+' if s else '-'}{'xyz'[k]} side"


def _belts(ctx: Ctx, report, floor: float, pref: float, excluded: dict) -> list[dict]:
    from jig.audit import geom

    out = []
    ids, lo, hi = ctx.boxes()
    idx = {o: i for i, o in enumerate(ids)}
    from jig.snapshot.bvh import BVH

    tree = BVH(lo, hi)
    for belt in ctx.robot_ids:
        if ctx.kind.get(belt) not in ("belt", "chain"):
            continue
        pulleys = belt_pulleys(ctx, belt)
        shape = ctx.shape(belt)
        runs = [("whole belt", shape)]
        entry = {"belt": belt, "pulleys": pulleys, "runs": []}
        axes = [pulley_axis(ctx, p) for p in pulleys]
        if len(pulleys) == 2 and None not in axes:
            (c1, ax1, _), (c2, _ax2, _) = axes
            n = np.cross(ax1, c2 - c1)
            if np.linalg.norm(n) > 1e-6:
                n = n / np.linalg.norm(n)
                if n[int(np.argmax(np.abs(n)))] < 0:
                    n = -n
                runs = []
                for sgn in (1.0, -1.0):
                    part = geom.boolean_common(shape, geom.half_space_box(c1, sgn * n)).shape
                    runs.append((_run_name(sgn * n), part))
                if any(part is None for _, part in runs):  # the kernel could not cut it: the belt whole, never a run left out
                    runs = [("whole belt", shape)]
                    entry["runs_note"] = "the belt could not be split into its runs"
        elif len(pulleys) == 2:
            entry["runs_note"] = "a pulley has no round face to read its axis from: runs not split"
        else:
            entry["runs_note"] = f"{len(pulleys)} pulleys touch the belt: runs not split"
        touching = set(ctx.contacts_of(belt))
        near = [ids[k] for k in tree.query_box(lo[idx[belt]], hi[idx[belt]], pref) if ids[k] != belt and ids[k] not in touching]
        if ctx.focus is not None and belt not in ctx.focus:
            near = [b for b in near if b in ctx.focus]  # with a focus, each run against the focus parts
            if not near:
                continue
        for run_name, part in runs:
            best = None
            for b in near:
                dd = geom.distance(part, ctx.shape(b))
                if best is None or dd.distance_mm < best[1].distance_mm:
                    best = (b, dd)
            row = {"run": run_name, "nearest": best[0] if best else None, "clearance_mm": best[1].distance_mm if best else None}
            if best is not None:  # a belt run moves past everything near it
                ctx.note_closest(belt, best[0], best[1].distance_mm, {}, best[1].point_a, best[1].point_b)
            entry["runs"].append(row)
            if best is None or best[1].distance_mm >= pref:
                continue
            b, dd = best
            pt = pass_through(ctx, belt, b)
            if pt is not None and bridge(ctx, belt, b):
                excluded["bridged_pass_through"].append({"parts": [belt, b], "bridged_by": bridge(ctx, belt, b), **pt})
                continue
            parts = sorted([belt, b])
            if not ctx.in_focus(parts):
                continue
            dist = dd.distance_mm
            lim = floor if dist < floor else pref
            report.findings.append(
                finding(
                    "clearance",
                    "warning" if dist < floor else "note",
                    "measured",
                    parts,
                    [ctx.name(p) for p in parts],
                    f"The {run_name} run of {ctx.label(belt)} passes {dist:.2f} mm from {ctx.label(b)}, under the {lim:g} mm {'floor' if dist < floor else 'preferred clearance'}.",
                    numbers={"clearance_mm": dist},
                    limit={"clearance_mm": lim, "floor_mm": floor, "preferred_mm": pref},
                    hidden_involved=ctx.hidden(belt) or ctx.hidden(b),
                    size=lim - dist,
                    draw={"segment": [dd.point_a.tolist(), dd.point_b.tolist()], "centre": ((dd.point_a + dd.point_b) / 2).tolist(), "label": f"{dist:.2f} mm", "focus": [belt, b], "run": run_name},
                )
            )
        out.append(entry)
    return out
