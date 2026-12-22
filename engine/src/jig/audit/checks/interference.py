"""Static interference: parts that overlap in the saved pose.

Coarse: box tree pairs within the contact tolerance. Exact: jig.audit.contact (mesh proximity, then
OpenCascade distance on the faces that come near), then the shared solid for pairs at distance
zero. A pair whose exact check runs past its time limit is an unknown, never a pass. Intended overlaps (press fits, threads) and contacts are counted
and listed in `checked`; overlaps that are modelling errors (a shaft off its bore's axis, a part
placed twice) go to the modelling check when it runs, and are reported here when it does not."""

from __future__ import annotations

import math

import numpy as np

from jig.audit import parallel
from jig.audit.context import INTENDED_OVERLAP, Ctx, _log_progress
from jig.audit.groups import alike, depth_text, volume_text
from jig.audit.report import finding, unknown

DEPTH_BUDGET_S = 120.0  # CPU per worker for the depths of all clashes
SKIN_MM = 0.005  # an overlap no deeper than this, each piece of it no thicker (2 x volume / surface), is two surfaces drawn in one place
CLEAR_MM = 1e-3  # and moving one part out by its depth and this much more clears it (geom.overlap_depth)
SKIN_MAX_MM3 = 0.1  # and only a small one: a larger shared volume is always reported
MODELLING_KINDS = {"misaligned_fit", "duplicate"}


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    from jig.audit import geom

    pairs = ctx.pairs()
    _boxes_from_open_meshes(ctx, report)
    contacts: dict[str, int] = {}
    excluded = []
    deferred = []
    clashes = 0
    unmeasured: dict[tuple, list] = {}
    not_run: list = []
    found = []
    for (a, b), info in sorted(pairs.items()):
        if info.unmeasured:
            if not ctx.in_focus([a, b]):
                continue
            if info.detail.get("not_run"):
                not_run.append(info)
            else:
                unmeasured.setdefault((info.unmeasured, ctx.occ[a].component, ctx.occ[b].component), []).append(info)
            continue
        if not info.overlapping:
            contacts[info.kind] = contacts.get(info.kind, 0) + 1
            continue
        if info.kind in INTENDED_OVERLAP:
            excluded.append({"parts": [a, b], "kind": info.kind, "overlap_volume_mm3": info.overlap_mm3, **_fit_numbers(info)})
            continue
        if info.kind in MODELLING_KINDS and "modelling" in enabled:
            deferred.append({"parts": [a, b], "kind": info.kind, "overlap_volume_mm3": info.overlap_mm3, "reported_by": "modelling"})
            continue
        if not ctx.in_focus([a, b]):
            continue
        clashes += 1
        found.append((a, b, info))
    # the depth of each clash takes many booleans: in workers, each under the exact-check time limit
    # and all within a budget, largest overlaps first (a clash is reported with or without its depth)
    found.sort(key=lambda t: (-t[2].overlap_mm3, t[0], t[1]))
    budget = None if ctx.opt.exact_cap_s is None else DEPTH_BUDGET_S * max(1, ctx.opt.workers)
    order = _depth_order(ctx, found)
    done = parallel.run_capped(ctx, "jig.audit.checks.interference.depth_task", [found[i][:2] for i in order], ctx.opt.exact_cap_s,
                               budget_cpu_s=budget, progress=_log_progress("clash depths"))
    depths = dict(zip(order, done))
    depth_timeouts = 0
    skins = []
    for i, (a, b, info) in enumerate(found):
        d = depths[i]
        if isinstance(d, dict) and is_skin(info.overlap_mm3, d):
            info.skin = True  # to the checks after this one it is a pair that touches, swept and searched as if drawn flush
            ctx.opt.drawn_in[(a, b)] = (a, [float(x) * (d["depth_mm"] + CLEAR_MM) for x in d["direction"]])
            if not protected(ctx, a, b):
                skins.append({"parts": [a, b], "overlap_volume_mm3": info.overlap_mm3, "depth_mm": d["depth_mm"],
                              "mean_thickness_mm": max(2 * v / area for v, area in d["solids"])})
                continue
        dep = centre = None
        cut = isinstance(d, (parallel.TimedOut, parallel.NotRun))
        if cut:
            depth_timeouts += 1
            why = f"the check {d.why}" if isinstance(d, parallel.TimedOut) else "deadline" if d.deadline else "the time budget for clash depths was spent"
            if getattr(d, "deadline", False):
                ctx.note_cut("clash depths")
        elif d is not None:
            dep = geom.Depth(d["depth_mm"], np.asarray(d["direction"]), np.asarray(d["point_from"]), np.asarray(d["point_to"]), d["exact"])
            centre = np.asarray(d["centre"])
        if centre is None:
            centre = (info.point_a + info.point_b) / 2
        numbers = {"overlap_volume_mm3": info.overlap_mm3}
        if dep is not None:
            numbers["overlap_depth_mm"] = dep.depth_mm
        elif isinstance(d, parallel.TimedOut):
            numbers["overlap_depth_time_limit_s"] = round(d.seconds, 1)
        flexible = ctx.is_flexible(a) or ctx.is_flexible(b)
        hidden = ctx.hidden(a) or ctx.hidden(b)
        what = {"misaligned_fit": "sits off the axis of", "duplicate": "is placed twice on top of"}.get(info.kind, "overlaps")
        depth_txt = f" {depth_text(dep.depth_mm)} deep" if dep is not None else f" (its depth was not measured: {why if cut else 'the geometry kernel could not compute it'})"
        summary = (
            f"{ctx.label(a)} {what} {ctx.label(b)} in the saved pose: {volume_text(info.overlap_mm3)}{depth_txt}"
            + (" (a flexible part: check it is meant to deform)" if flexible else "")
            + "."
            + (" (Approximate: measured on fine meshes of the two parts; the kernel could not compute it exactly.)" if info.approximate else "")
        )
        report.findings.append(
            finding(
                "interference",
                "warning" if flexible else "blocker",
                "measured",
                [a, b],
                [ctx.name(a), ctx.name(b)],
                summary,
                numbers=numbers,
                limit={"overlap_volume_mm3": 0.0},
                hidden_involved=hidden,
                size=dep.depth_mm if dep is not None else info.overlap_mm3,
                draw={
                    "centre": np.asarray(centre).tolist(),
                    "segment": [dep.point_from.tolist(), dep.point_to.tolist()] if dep is not None else None,
                    "label": f"overlap {dep.depth_mm:.2f} mm" if dep is not None else "overlap",
                    "focus": [a, b],
                    "overlap": True,
                },
            )
        )
        if info.approximate:
            report.findings[-1]["approximate"] = True
    for (what, _ca, _cb), infos in sorted(unmeasured.items()):
        a, b = infos[0].a, infos[0].b
        more = f" (and {len(infos) - 1} more pairs like them)" if len(infos) > 1 else ""
        worst = max(infos, key=lambda i: i.detail.get("seconds", 0.0))
        secs, why = worst.detail.get("seconds", 0.0), worst.detail.get("why", "was stopped")
        bounds = [i.detail.get("below_mm") for i in infos]
        most = max(bounds) if what == "overlap" and None not in bounds else None
        if most is not None:
            summary = (f"{ctx.label(a)} touches {ctx.label(b)}{more} in the saved pose. Whether they also overlap could not be measured; "
                       f"if they do, it is by at most {_up(most)} mm.")
        elif what == "overlap" and any(i.detail.get("failed") for i in infos):
            summary = (f"{ctx.label(a)} touches {ctx.label(b)}{more} in the saved pose, but whether they overlap was not measured: "
                       f"the geometry kernel could not compute their shared volume. A clash there is possible.")
        elif what == "overlap":
            summary = (f"{ctx.label(a)} touches {ctx.label(b)}{more} in the saved pose, but whether they overlap was not measured: "
                       f"the shared-volume check {why}. A clash there is possible.")
        else:
            check = why if any(i.detail.get("failed") for i in infos) else f"the exact check {why}"
            summary = (f"Whether {ctx.label(a)} and {ctx.label(b)}{more} touch or overlap in the saved pose was not checked: "
                       f"{check}. Their boxes come within {ctx.opt.contact_tol_mm} mm.")
        parts = sorted({p for i in infos for p in (i.a, i.b)})
        report.unknowns.append(unknown("interference", f"{what}_not_measured", summary, parts=parts[:40], names=[ctx.name(p) for p in parts[:40]],
                                       numbers={"time_limit_s": secs, "pairs": len(infos), **({"overlap_at_most_mm": most} if most is not None else {})}, reason=f"exact {what} check {'stopped at its limit' if why.startswith(('ran past', 'needed more')) else why}"))
    if not_run:
        parts = sorted({p for i in not_run for p in (i.a, i.b)})
        n = {w: sum(1 for i in not_run if i.unmeasured == w) for w in ("contact", "overlap")}
        ctx.note_cut("pairs in the saved pose", len(not_run))
        report.unknowns.append(unknown(
            "interference", "pairs_not_measured",
            f"{len(not_run)} pairs of parts close together in the saved pose were not measured: deadline. Whether they touch or overlap is "
            f"not known for {n['contact']}, and {n['overlap']} touch but may also overlap. Clashes there are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]],
            numbers={"pairs": len(not_run), "parts": len(parts), "contact_unknown": n["contact"], "overlap_unknown": n["overlap"]},
            reason="not measured: deadline"))
    report.checked["interference"] = {
        "pairs_tested": ctx.checked_pair_candidates,
        "pair_stage": getattr(ctx, "pair_stats", None),
        "not_measured": sum(len(v) for v in unmeasured.values()) + len(not_run),
        "touching_pairs": sum(contacts.values()),
        "contacts_by_kind": dict(sorted(contacts.items())),
        "contacts": contact_list(ctx),
        "intended_overlaps_excluded": len(excluded),
        "intended_overlaps": excluded,
        "deferred_to_modelling": deferred,
        "clashes": clashes,
        "overlaps_counted_as_touches": skins,  # each a clash above, not reported as a finding
        "touch_floor": {"mean_thickness_mm": SKIN_MM, "overlap_volume_mm3": SKIN_MAX_MM3},
        "clash_depths_not_measured": depth_timeouts,
        "contact_tolerance_mm": ctx.opt.contact_tol_mm,
        "overlap_noise_mm3": ctx.opt.volume_tol_mm3,
        "pose": "saved",
        "hidden_parts_included": True,
        "field_included": True,
    }


def _boxes_from_open_meshes(ctx: Ctx, report) -> None:
    """A snapshot of format 1.0 has no exact part boxes, only those of the coarse meshes. Where such a mesh
    has a gap its box may leave out some of the part, so pairs near it may never have been looked at."""
    from jig.audit import contact, trimesh

    old = []
    for cid in sorted({ctx.occ[o].component for o in ctx.geom_ids}):
        g = ctx.snap.components[cid].geometry
        if (g.box_min_mm is None or g.box_max_mm is None) and not contact.mesh_only(ctx, cid):
            v, t = ctx.snap.local_mesh(cid)
            if not trimesh.closed(np.asarray(v, dtype=np.float64)[np.asarray(t, dtype=np.int64)]):
                old.append(cid)
    parts = [o for o in ctx.geom_ids if ctx.occ[o].component in set(old)]
    if parts:
        # which parts are near such a gap is just what is not known: with a focus, it is about the parts in focus
        about = [*sorted(ctx.focus & ctx.geom_set)[:20], *parts] if ctx.focus is not None else parts
        report.unknowns.append(unknown(
            "interference", "part_box_not_known",
            f"The snapshot was prepared by an older version, and the coarse meshes of {len(old)} kinds of part ({len(parts)} parts) have gaps: "
            f"what touches them there may have been missed. Run `jig snapshot prepare {ctx.snap.root}` and audit again.",
            parts=list(dict.fromkeys(about))[:40], names=[ctx.name(p) for p in list(dict.fromkeys(about))[:40]], numbers={"parts": len(parts), "components": len(old)},
            reason="no exact box for a part whose mesh is not closed"))


def protected(ctx: Ctx, a: str, b: str) -> bool:
    """A clash with a part in focus or a new part: always reported as found, never folded or lowered."""
    new = getattr(ctx.snap, "is_new", None)
    return any(o in ctx.protect or (new is not None and new(o)) for o in (a, b))


def _depth_order(ctx: Ctx, found: list) -> list[int]:
    """Whose depth is measured first: parts in focus and new parts, then one clash of every arrangement,
    largest first, then the repeats (the same parts alike or mirrored elsewhere), largest first."""
    first = [i for i, (a, b, _) in enumerate(found) if protected(ctx, a, b)]
    rest = [i for i in range(len(found)) if i not in set(first)]
    rows = [{"parts": [found[i][0], found[i][1]], "pose": {}, "severity": "", "numbers": {"overlap_volume_mm3": found[i][2].overlap_mm3}} for i in rest]
    seen, repeats = set(), []
    for i, g in zip(rest, alike(ctx.snap, rows)):
        (repeats if g in seen else first).append(i)
        seen.add(g)
    return first + repeats


def is_skin(volume_mm3: float, d: dict) -> bool:
    """Whether a measured overlap is only two surfaces drawn in one place: small, moving one part by less than
    the floor clears it, and every separate piece of it is thinner than the floor (a thin face with one deep
    pin is not)."""
    return bool(volume_mm3 < SKIN_MAX_MM3 and d["exact"] and d["depth_mm"] < SKIN_MM and d["solids"]
                and all(area > 0 and 2 * v / area < SKIN_MM for v, area in d["solids"]))


def _up(mm: float) -> str:
    """A bound, rounded up to 0.001 mm."""
    return f"{math.ceil(mm * 1000 - 1e-6) / 1000:g}"


def depth_task(ctx: Ctx, task) -> dict | None:
    """The overlap's depth and centre for a clash (in a worker: many booleans), and the (volume, surface
    area) of each separate piece of it (none when only the parts' meshes could measure it). None when it is
    not proven here: the clash keeps its volume and has no depth."""
    from jig.audit import geom, shared
    from jig.snapshot.geometry import area

    a, b = task
    o = shared.overlap(ctx, a, b)
    if not o.overlapping:
        return None
    dep, centre = o.depth(), o.centre()
    return {"depth_mm": dep.depth_mm, "direction": dep.direction.tolist(), "point_from": dep.point_from.tolist(),
            "point_to": dep.point_to.tolist(), "exact": dep.exact and not o.approximate,
            "solids": [(geom.volume(x), area(x)) for x in geom.solids(o.shape)] if o.shape is not None else [],
            "centre": np.asarray(centre).tolist()}


def _fit_numbers(info) -> dict:
    d = info.detail or {}
    out = {}
    for k in ("offset_mm", "interference_mm", "shaft_diameter_mm", "bore_diameter_mm"):
        if k in d:
            out[k] = d[k]
    return out


def contact_list(ctx: Ctx) -> list[dict]:
    """Every touching pair with its kind and gap (listed in the report so each exclusion can be read)."""
    return [
        {"parts": [a, b], "kind": i.kind, "gap_mm": round(float(i.distance_mm), 4),
         **({"overlap_below_mm": i.overlap_below_mm} if i.overlap_below_mm is not None else {})}
        for (a, b), i in sorted(ctx.pairs().items())
        if not i.overlapping and not i.unmeasured
    ]
