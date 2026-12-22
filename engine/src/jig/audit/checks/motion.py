"""Motion sweeps: each joint swept through its limits against every part that does not move with
it (hidden parts and the field included). Reports what a moving part hits, from which joint value
the clash starts, where it is worst, and the closest approach of each joint in `checked`.

A joint with no limits is swept only as far as it turns freely, to the first part hit on each side;
what it would run into beyond that is one warning that asks for the limits (jig.audit.firsthit).

The sweeps themselves are shared with the clearance check (ctx.sweeps)."""

from __future__ import annotations

import numpy as np

from jig.audit import firsthit, parallel
from jig.audit.context import Ctx, _log_progress
from jig.audit.report import finding, unknown
from jig.audit.sweep import dof_by_label, sweep_pair, swept_boxes
from jig.snapshot.bvh import BVH


def plan(ctx: Ctx) -> dict:
    """For every sweepable dof: moving parts, parts skipped as symmetric, and the pairs to sweep.
    Cached on ctx; the pairs are swept (in parallel) the first time."""
    if "plan" in ctx.sweeps:
        return ctx.sweeps["plan"]
    thr = max(ctx.opt.preferred_mm, ctx.opt.floor_mm)
    ids, lo, hi = ctx.boxes()
    idx = {o: i for i, o in enumerate(ids)}
    per_dof = {}
    tasks = []
    free: dict[str, tuple] = {}  # joints with no limits: the dof and the pairs its free range is searched for
    pairs_saved = ctx.pairs()
    for d in ctx.dofs():
        rng = d.sweep_range()
        info = {"joint": d.joint, "dof": d.dof, "unit": d.unit, "range": list(rng) if rng else None, "limits": d.limits}
        per_dof[d.label] = info
        if rng is None:
            info["skipped"] = "locked" if d.lo is not None and d.hi is not None else "no_limit_on_slide"
            if ctx.focus is not None and info["skipped"] == "no_limit_on_slide" and _open_slide_reaches_focus(ctx, d, thr):
                ctx.focus_joints.add(d.joint)
            continue
        moving = ctx.moved_by(d.joint)
        err = ctx.moved_error(d.joint)
        if err:
            info["skipped"] = err
            continue
        mset = set(moving)
        if ctx.focus is not None and mset & ctx.focus:
            ctx.focus_joints.add(d.joint)
        sym = [o for o in moving if ctx.symmetric(o, d)]
        active = [o for o in moving if o not in set(sym)]
        info.update({"moving_parts": len(moving), "symmetric_parts_not_sampled": len(sym), "sampled_parts": len(active)})
        obstacles = [o for o in ids if o not in mset]
        if not active or not obstacles:
            info["pairs"] = 0
            continue
        sb = swept_boxes(ctx, d, active, rng[0], rng[1])
        ob_idx = [idx[o] for o in obstacles]
        tree = BVH(lo[ob_idx], hi[ob_idx])
        pairs = []
        rest = []
        static_owned = []
        unswept = []  # of those, the ones the saved pose does not report as a clash (a press fit, a thread)
        open_turn = d.unlimited and (ctx.focus is None or ctx.changed is not None)
        focused = d.label in ctx.whole
        for a in active:
            for k in tree.query_box(sb[a][0], sb[a][1], thr):
                b = obstacles[k]
                concerns = ctx.in_focus([a, b])
                focused = focused or concerns
                if not concerns and not open_turn:
                    continue  # with a focus, only pairs that involve it are swept
                p = pairs_saved.get((a, b) if a < b else (b, a))
                if p is not None and p.overlapping:
                    static_owned.append([a, b])
                    if p.kind != "clash" and not ctx.symmetric(b, d):
                        unswept.append((a, b))
                    continue
                v = ctx.speed_bound(d, [a], sb[a][0], sb[a][1])
                if open_turn and not _joined_already(p) and not _drive(ctx, a, b) and not (ctx.changed and {a, b} & ctx.changed):
                    rest.append((a, b, v))
                else:
                    pairs.append((d.label, a, b, rng[0], rng[1], v, thr))
        if open_turn and focused:  # its free range depends on all its pairs
            ctx.whole.add(d.label)
            free[d.label] = (d, rest, [t[1:3] for t in pairs if not _joined_already(pairs_saved.get(tuple(sorted(t[1:3])))) and not _drive(ctx, *t[1:3])])
        elif open_turn:  # nothing that changed can come near it
            pairs, static_owned, unswept = [], [], []
        info["pairs"] = len(pairs) + len(rest) if open_turn and focused else len(pairs)
        if ctx.focus is not None and pairs:
            ctx.focus_joints.add(d.joint)
        info["pairs_overlapping_in_saved_pose_left_to_static"] = static_owned
        info["overlapping_pairs_not_swept"] = unswept
        tasks.extend(pairs)
    tasks.sort(key=lambda t: _cost(ctx, t))  # cheap first: a spent budget leaves the fewest sweeps undone
    spend = firsthit.Spend(ctx, _log_progress)
    # the whole turn of a pair that touches already (or gears, or a belt) ends no free range and takes longest: a budget or
    # a deadline that runs out leaves those out, not how far a joint turns
    own = {(label, *ab) for label, (_d, _rest, pairs) in free.items() for ab in pairs}
    waits = [t[0] in free and t[:3] not in own for t in tasks]
    first, late = [t for t, w in zip(tasks, waits) if not w], [t for t, w in zip(tasks, waits) if w]
    _record(ctx, first, spend.run("jig.audit.checks.motion.sweep_task", first, "motion sweeps"))
    _free_ranges(ctx, spend, per_dof, free, thr)
    _record(ctx, late, spend.run("jig.audit.checks.motion.sweep_task", late, "motion sweeps of touching parts"))
    ctx.sweeps["plan"] = per_dof
    return per_dof


def _record(ctx: Ctx, tasks: list, results: list) -> None:
    for t, r in zip(tasks, results):
        if isinstance(r, (parallel.TimedOut, parallel.NotRun)):  # an unknown, never a pass: no clash and no closest approach known
            r = {"dof": t[0], "a": t[1], "b": t[2], "range": [t[3], t[4]], "speed_mm_per_unit": t[5], "step_touching": 0.0, "samples": 0,
                 "clashes": [], "closest": None, "evaluations": 0, "exact_evaluations": 0, "booleans": 0,
                 **({"timed_out_s": r.seconds, "why": r.why} if isinstance(r, parallel.TimedOut) else {"not_run": True, "deadline": r.deadline})}
        ctx.sweeps[(t[0], t[1], t[2])] = r


def _joined_already(p) -> bool:
    """Do the parts touch in the saved pose (or may they: their contact was not measured)? Then the pair is
    swept over the whole turn and reported on its own, and a joint's free range does not end at it."""
    return p is not None and (p.touching or p.unmeasured is not None)


def _drive(ctx: Ctx, a: str, b: str) -> bool:
    """Two gears, or a belt or chain and any part: meant to run in each other, so no end to a free range."""
    k = {ctx.kind.get(a), ctx.kind.get(b)}
    return k == {"gear"} or bool(k & {"belt", "chain"})


def _real(r: dict) -> list[tuple[float, float]]:
    """The clashes of a sweep that are more than two surfaces drawn in one place (deeper than the touch floor)."""
    from jig.audit.checks.interference import SKIN_MM

    return [(c["from"], c["to"]) for c in r["clashes"] if not (c["depth_exact"] and c["depth_mm"] < SKIN_MM)]


def _only_grazes(r: dict, hits: dict, ab: tuple) -> bool:
    """Is the clash that was hit first, now swept, thinner than the touch floor all the way?"""
    at = [h["at"] for h in hits.values() if tuple(h["parts"]) == ab]
    over = [c for c in r["clashes"] if any(c["from"] - 0.01 <= x + k <= c["to"] + 0.01 for x in at for k in (-360.0, 0.0, 360.0))]
    real = _real(r)
    return bool(over) and not any((c["from"], c["to"]) in real for c in over)


def _free_ranges(ctx: Ctx, spend, per_dof: dict, free: dict, thr: float) -> None:
    """The free range of every joint with no limits, and what lies beyond it (jig.audit.firsthit)."""
    step = ctx.opt.sweep_step_mm
    looks = firsthit.look(ctx, spend, [(label, a, b, *per_dof[label]["range"], thr) for label, (_d, rest, _own) in free.items() for a, b, _v in rest])
    # the joint with the fewest pairs first: when time runs out, as few joints as can be have no free range
    for label, (d, rest, own) in sorted(free.items(), key=lambda t: (len(t[1][1]), t[0])):
        info = per_dof[label]
        known = {ab: _real(ctx.sweeps[(label, *ab)]) for ab in own}
        swept = set(own)
        for _ in range(len(rest) + 1):  # each further round takes a pair out of the rest, so it ends
            got = firsthit.search(ctx, spend, d, rest, looks, {ab: c for ab, c in known.items() if c}, thr)
            hit = {tuple(h["parts"]) for h in got["hits"].values()} - swept
            tasks = [(label, a, b, *info["range"], v, thr) for a, b, v in rest if (a, b) in hit]
            if tasks:
                parallel.log.info("%s: over the whole turn: %s", label, "; ".join(f"{ctx.name(a)} and {ctx.name(b)}" for _l, a, b, *_ in tasks))
            _record(ctx, tasks, spend.run("jig.audit.checks.motion.sweep_task", tasks, "first parts hit"))
            swept |= hit
            # two surfaces drawn a few thousandths into each other: a finding, but no end to a free range
            grazed = {ab for ab in hit if _only_grazes(ctx.sweeps[(label, *ab)], got["hits"], ab)}
            if not grazed:
                break
            known |= {ab: _real(ctx.sweeps[(label, *ab)]) for ab in grazed}
            rest = [t for t in rest if t[:2] not in grazed]
        for side, h in got["hits"].items():  # an end told by the meshes: the sweep of that pair knows it better
            at = [side * (c["from"] if side > 0 else c["to"]) + side * k for c in ctx.sweeps[(label, *h["parts"])]["clashes"] for k in (-360.0, 0.0, 360.0)
                  if c["from"] - 0.01 <= h["at"] - k <= c["to"] + 0.01] if not h["exact"] else []
            if at:
                h["exact"] = True
                if min(at) < side * h["at"]:
                    h["at"] = side * min(at)
                    got["free"] = (got["free"][0], h["at"]) if side > 0 else (h["at"], got["free"][1])
        info["free_range"] = list(got["free"])
        info["first_hits"] = [{f"at_{d.unit}": h["at"], "parts": h["parts"]} for _side, h in sorted(got["hits"].items())]
        for h in got["hits"].values():
            r = ctx.sweeps[(label, *h["parts"])]
            if not r["clashes"]:  # the clash is certain; its sweep was not run, not finished, or lost it
                r["hit_at"] = h["at"]
        whole = {ab for ab in swept if ctx.sweeps[(label, *ab)]["samples"] and not ctx.sweeps[(label, *ab)]["failed_booleans"]}  # over the whole turn
        unsure = {ab for ab in got["failed"] if ab not in whole} | {ab for ab, rs in got["sweeps"].items() if any(x["failed_booleans"] for x in rs)}
        info["pairs_not_measured_in_free_range"] = len(unsure)
        info["free_range_measured"] = not unsure and all(h["exact"] for h in got["hits"].values())
        clash, may = {}, {}
        for a, b, v in rest:
            if (a, b) in swept:
                continue
            if (a, b) in got["failed"]:
                _record(ctx, [(label, a, b, *got["free"], v, thr)], [got["failed"][a, b]])
            else:
                ctx.sweeps[label, a, b] = firsthit.merged(d, a, b, got["free"], got["sweeps"].get((a, b), []), v, step, thr + step)
            look = looks[label, a, b]
            out = firsthit.beyond(d, got["free"], look["touch"])
            if out:
                (clash if look["certain"] else may).setdefault(a, {})[b] = out
        if clash or may:
            info["beyond_free_range"] = {
                "pairs_that_clash": sum(map(len, clash.values())), "pairs_that_may_clash": sum(map(len, may.values())),
                "clash": clash, "may_clash": may,
                "ranges": "moving part: part it meets: [from, to] in deg where their surfaces can meet, told from the parts' meshes"}


def _cost(ctx: Ctx, t) -> tuple:
    """A rough cost of a sweep, for ordering: pairs touching in the saved pose are sampled finely
    all the way (most expensive), the rest by the path length of their fastest point."""
    label, a, b, lo, hi, v, _thr = t
    p = ctx.pairs().get((a, b) if a < b else (b, a))
    return (bool(p is not None and p.touching), (hi - lo) * v, label, a, b)


def _open_slide_reaches_focus(ctx: Ctx, d, thr: float) -> bool:
    """Could a slide with an open end bring its parts near a focus part? Its travel is unknown, so
    its parts' boxes are stretched along the slide axis without end (on the open sides)."""
    moving = ctx.moved_by(d.joint)
    if ctx.moved_error(d.joint) or not moving:
        return False
    if set(moving) & ctx.focus:
        return True
    ids, lo, hi = ctx.boxes()
    idx = {o: i for i, o in enumerate(ids)}
    mi = [idx[o] for o in moving if o in idx]
    fi = [idx[o] for o in ctx.focus if o in idx and o not in set(moving)]
    if not mi or not fi:
        return False
    big = 1e5
    mlo, mhi = lo[mi].min(axis=0), hi[mi].max(axis=0)
    ax = np.asarray(d.axis, dtype=float)
    up = big if d.hi is None else max(0.0, d.hi - d.saved)
    down = big if d.lo is None else max(0.0, d.saved - d.lo)
    ends = [mlo + ax * up, mhi + ax * up, mlo - ax * down, mhi - ax * down]
    slo = np.minimum.reduce([mlo] + ends)
    shi = np.maximum.reduce([mhi] + ends)
    flo, fhi = lo[fi], hi[fi]
    gap = np.maximum(0.0, np.maximum(flo - shi, slo - fhi))
    return bool((np.linalg.norm(gap, axis=1) <= thr).any())


def sweep_task(ctx: Ctx, task) -> dict:
    label, a, b, lo, hi, v, thr = task
    d = dof_by_label(ctx, label)
    return sweep_pair(ctx.for_pair(a, b), d, a, b, lo, hi, v, thr)


def _merge_wrap(clashes: list[dict], lo: float, hi: float, full_turn: bool) -> list[dict]:
    if not full_turn or len(clashes) < 2:
        return clashes
    first, last = clashes[0], clashes[-1]
    if first["starts_at_range_end"] and last["ends_at_range_end"]:
        worst = first if first["depth_mm"] >= last["depth_mm"] else last
        merged = dict(worst)
        merged["from"] = last["from"]
        merged["to"] = first["to"] + 360.0
        merged["max_volume_mm3"] = max(first["max_volume_mm3"], last["max_volume_mm3"])
        merged["starts_at_range_end"] = merged["ends_at_range_end"] = False
        return [merged] + clashes[1:-1]
    return clashes


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    per_dof = plan(ctx)
    groups: dict[tuple, list] = {}
    for key, r in ctx.sweeps.items():
        if key == "plan" or not isinstance(key, tuple):
            continue
        label, a, b = key
        d = dof_by_label(ctx, label)
        full = d.sweep_range() is not None and abs((d.sweep_range()[1] - d.sweep_range()[0]) - 360.0) < 1e-6
        clashes = _merge_wrap(r["clashes"], r["range"][0], r["range"][1], full)
        for c in clashes:
            gk = (label, ctx.occ[a].component, ctx.occ[b].component)
            groups.setdefault(gk, []).append((a, b, c, r))
        info = per_dof[label]
        cl = r.get("closest")
        if r["clashes"]:
            w = max(r["clashes"], key=lambda c: c["depth_mm"])
            seg = w.get("segment") or [w["centre"], w["centre"]]
            ctx.note_closest(a, b, 0.0, d.pose(w["worst_value"]), seg[0], seg[1])
        elif cl and not cl.get("at_least"):
            ctx.note_closest(a, b, cl["distance_mm"], d.pose(cl["value"]), cl["point_a"], cl["point_b"])
        if cl and not r["clashes"]:
            best = info.get("closest_approach")
            if best is None or cl["distance_mm"] < best["distance_mm"]:
                info["closest_approach"] = {"parts": [a, b], "distance_mm": cl["distance_mm"], f"at_{d.unit}": cl["value"]}
                if cl.get("at_least"):  # every pair of this joint stayed beyond the sweep window
                    info["closest_approach"]["at_least"] = True
                if cl.get("to_within_mm"):  # it may be nearer by this much between the angles that were measured
                    info["closest_approach"]["to_within_mm"] = cl["to_within_mm"]
        info["samples"] = info.get("samples", 0) + r["samples"]
        info["distance_calls"] = info.get("distance_calls", 0) + r["evaluations"]  # beyond the threshold a mesh bound is enough
        info["exact_distance_calls"] = info.get("exact_distance_calls", 0) + r["exact_evaluations"]
        info["overlap_calls"] = info.get("overlap_calls", 0) + r["booleans"]
        info["step_while_touching"] = max(info.get("step_while_touching", 0.0), r["step_touching"])
    _not_finished(ctx, report, per_dof)
    for (label, _ca, _cb), items in sorted(groups.items()):
        d = dof_by_label(ctx, label)
        u = d.unit
        parts = sorted({p for a, b, _c, _r in items for p in (a, b)})
        if label not in ctx.whole and not ctx.in_focus(parts):
            continue
        a, b, c, r = max(items, key=lambda t: (t[2]["depth_mm"], t[2]["max_volume_mm3"]))
        # the worst moving part may run from one obstacle of the group straight into the next
        # (two floor tiles): report the joined interval
        c = dict(c)
        c["from"], c["to"] = _joined(c, [it[2] for it in items if it[0] == a])
        flexible = any(ctx.is_flexible(p) for p in parts)
        hidden = any(ctx.hidden(p) for p in parts)
        saved_gap = _saved_gap(ctx, a, b)
        movers = sorted({x for x, _y, _c, _r in items})
        others = sorted({y for _x, y, _c, _r in items})
        nm = ctx.label(a) + (f" (and {len(movers) - 1} more like it)" if len(movers) > 1 else "")
        ob = ctx.label(b) + (f" (and {len(others) - 1} more like it)" if len(others) > 1 else "")
        summary = (
            f"Moving {label} from {c['from']:.1f} to {c['to']:.1f} {u} drives {nm} into {ob}: "
            f"{c['depth_mm']:.2f} mm deep at {c['worst_value']:.1f} {u}"
            + (" (a flexible part: check it is meant to deform)" if flexible else "")
            + "."
        )
        numbers = {
            f"clash_from_{u}": c["from"],
            f"clash_to_{u}": c["to"],
            f"worst_at_{u}": c["worst_value"],
            "overlap_depth_mm": c["depth_mm"],
            "overlap_volume_at_worst_mm3": c["volume_at_worst_mm3"],
            "max_overlap_volume_mm3": c["max_volume_mm3"],
            f"step_while_touching_{u}": r["step_touching"],
        }
        if saved_gap is not None:
            numbers["saved_pose_clearance_mm"] = saved_gap
        report.findings.append(
            finding(
                "motion",
                "warning" if flexible else "blocker",
                "sampled",
                parts,
                [ctx.name(p) for p in parts],
                summary,
                pose={label if not d.multi else d.joint: c["worst_value"]} if not d.multi else {d.joint: {d.dof: c["worst_value"]}},
                numbers=numbers,
                limit={"overlap_volume_mm3": 0.0},
                hidden_involved=hidden,
                size=c["depth_mm"],
                draw={"centre": c["centre"], "segment": c["segment"], "label": f"overlap {c['depth_mm']:.2f} mm", "focus": [a, b], "overlap": True},
            )
        )
    _hits_without_depth(ctx, report)
    _beyond(ctx, report, per_dof)
    report.checked["motion"] = {
        "joints": per_dof,
        "sampling": (
            "conservative advancement: next sample after distance / (most travel of any point per unit), "
            f"capped at {ctx.opt.sweep_step_mm} mm of travel within {max(ctx.opt.preferred_mm, ctx.opt.floor_mm)} mm, "
            f"and {ctx.opt.sweep_step_mm} mm of travel per sample while touching; clash edges by bisection to 0.001 mm"
        ),
        "hidden_parts_included": True,
        "field_included": True,
    }


def _hits_without_depth(ctx: Ctx, report) -> None:
    """The first part a joint with no limits hits, when the sweep that says how deep did not get done: a clash all the same."""
    for key, r in sorted((k, r) for k, r in ctx.sweeps.items() if isinstance(k, tuple) and r.get("hit_at") is not None):
        label, a, b = key
        d, u = dof_by_label(ctx, label), dof_by_label(ctx, label).unit
        why = "its sweep was not run: time" if r.get("not_run") else f"its sweep {r['why']}" if r.get("timed_out_s") is not None else "its sweep could not measure it"
        flexible = ctx.is_flexible(a) or ctx.is_flexible(b)
        report.findings.append(finding(
            "motion", "warning" if flexible else "blocker", "sampled", sorted([a, b]), [ctx.name(p) for p in sorted([a, b])],
            f"Moving {label} to {r['hit_at']:.1f} {u} drives {ctx.label(a)} into {ctx.label(b)}, the first part it hits on that side. How deep was not "
            f"measured ({why})" + (" (a flexible part: check it is meant to deform)." if flexible else "."),
            pose=d.pose(r["hit_at"]), numbers={f"clash_from_{u}": r["hit_at"]}, limit={"overlap_volume_mm3": 0.0},
            hidden_involved=ctx.hidden(a) or ctx.hidden(b), size=0.0, draw={"focus": [a, b], "label": "first part hit", "overlap": True}))


def _as_far(info: dict) -> str:
    n = info["pairs_not_measured_in_free_range"]
    if n:
        return f"As far as measured ({n} pair{'s' if n > 1 else ''} of parts in that range could not be), it"
    return "It" if info["free_range_measured"] else "As far as measured, it"


def _beyond(ctx: Ctx, report, per_dof: dict) -> None:
    """One warning per joint with no limits for all it runs into past its free range."""
    for label, info in sorted(per_dof.items()):
        out = info.get("beyond_free_range")
        if not out:
            continue
        u, (lo, hi) = info["unit"], info["free_range"]
        d = dof_by_label(ctx, label)
        turned = {}  # part pairs by how far the joint turns from the saved pose before they can meet
        for pairs in (out["clash"], out["may_clash"]):
            for a, others in pairs.items():
                for b, ranges in others.items():
                    turned[a, b] = min(min((x0 - hi) % 360.0, (lo - x1) % 360.0) for x0, x1 in ranges)
        near = sorted(turned, key=lambda ab: (turned[ab], ab))
        parts = list(dict.fromkeys(p for ab in near for p in ab))[:40]
        n, m = out["pairs_that_clash"], out["pairs_that_may_clash"]
        report.findings.append(finding(
            "motion", "warning", "inferred", parts, [ctx.name(p) for p in parts],
            f"{label} has no limits in the CAD. {_as_far(info)} turns freely from {lo:.1f} to {hi:.1f} {u}; past that it runs moving parts into "
            f"others: {n} more pairs of parts clash and {m} more may (approximate, from their meshes). If it cannot turn that far, "
            f"give the joint its limits in Fusion; clearances past the free range were not measured.",
            pose=d.pose(info["first_hits"][0][f"at_{u}"]) if info["first_hits"] else {},
            numbers={f"free_from_{u}": lo, f"free_to_{u}": hi, "pairs_that_clash": n, "pairs_that_may_clash": m},
            hidden_involved=any(ctx.hidden(p) for p in parts), size=0.0,
            draw={"focus": list(near[0]), "label": "first parts met past the free range"}))


def _not_finished(ctx: Ctx, report, per_dof: dict) -> None:
    """Sweeps stopped at their CPU limit: one unknown per joint and pair of components. Sweeps not
    started for want of budget: one unknown per joint."""
    skipped: dict[str, list] = {}
    late: set[str] = set()
    for key, r in ctx.sweeps.items():
        if isinstance(key, tuple) and r.get("not_run"):
            if r.get("deadline"):  # the audit was cut off, also when the clash itself is known
                ctx.note_cut("motion sweeps")
            if r.get("hit_at") is not None:
                continue  # a first hit is a finding instead
            skipped.setdefault(key[0], []).append(key[1:])
            if r.get("deadline"):
                late.add(key[0])
    for label, pairs in sorted(skipped.items()):
        parts = sorted({p for ab in pairs for p in ab if label in ctx.whole or ctx.in_focus(ab)})
        if not parts:
            continue
        per_dof[label]["sweeps_not_run"] = len(pairs)
        if label in late:
            report.unknowns.append(unknown(
                "motion", "sweeps_not_run",
                f"{len(pairs)} of the moving parts' sweeps for {label} were not measured: deadline. Clashes there are possible.",
                parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=[per_dof[label]["joint"]],
                numbers={"pairs": len(pairs)}, reason="not measured: deadline"))
            continue
        report.unknowns.append(unknown(
            "motion", "sweeps_not_run",
            f"{len(pairs)} of the moving parts' sweeps for {label} were not run: the motion check's time budget "
            f"({ctx.opt.motion_budget_s:.0f} s on each worker) was spent first. Clashes there are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=[per_dof[label]["joint"]],
            numbers={"pairs": len(pairs), "budget_s": ctx.opt.motion_budget_s}, reason="motion check time budget spent"))
    for label, info in sorted(per_dof.items()):  # a press fit that turns or slides: its own overlap hides any other
        pairs = [ab for ab in info.get("overlapping_pairs_not_swept", []) if ctx.in_focus(ab)]
        if not pairs:
            continue
        parts = sorted({p for ab in pairs for p in ab})
        a, b = pairs[0]
        more = f" (and {len(pairs) - 1} more pairs)" if len(pairs) > 1 else ""
        report.unknowns.append(unknown(
            "motion", "overlapping_pair_not_swept",
            f"{ctx.label(a)} and {ctx.label(b)}{more} already overlap in the saved pose (a {ctx.pair(a, b).kind.replace('_', ' ')}), so moving "
            f"{label} was not swept for them: whether it drives them further into each other is not known.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=[info["joint"]],
            numbers={"pairs": len(pairs)}, reason="the parts overlap in the saved pose"))
    failed: dict[str, list] = {}
    for key, r in ctx.sweeps.items():
        if isinstance(key, tuple) and r.get("failed_booleans") and (key[0] in ctx.whole or ctx.in_focus(key[1:])):
            failed.setdefault(key[0], []).append(key[1:])
    for label, pairs in sorted(failed.items()):
        parts = sorted({p for ab in pairs for p in ab})
        a, b = pairs[0]
        more = f" (and {len(pairs) - 1} more pairs)" if len(pairs) > 1 else ""
        report.unknowns.append(unknown(
            "motion", "sweep_boolean_failed",
            f"Moving {label}: at some positions the geometry kernel could not compute whether {ctx.label(a)} and "
            f"{ctx.label(b)}{more} overlap. A clash there is possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=[per_dof[label]["joint"]],
            numbers={"pairs": len(pairs)}, reason="shared-volume boolean failed during the sweep"))
    groups: dict[tuple, list] = {}
    for key, r in ctx.sweeps.items():
        if isinstance(key, tuple) and r.get("timed_out_s") is not None and r.get("hit_at") is None:
            label, a, b = key
            groups.setdefault((label, ctx.occ[a].component, ctx.occ[b].component), []).append((a, b, r["timed_out_s"], r["why"]))
    for (label, _ca, _cb), items in sorted(groups.items()):
        parts = sorted({p for a, b, _s, _w in items for p in (a, b)})
        if label not in ctx.whole and not ctx.in_focus(parts):
            continue
        a, b, *_ = items[0]
        more = f" (and {len(items) - 1} more pairs like them)" if len(items) > 1 else ""
        limit, why = max((s, w) for _a, _b, s, w in items)
        per_dof[label]["sweeps_not_finished"] = per_dof[label].get("sweeps_not_finished", 0) + len(items)
        report.unknowns.append(unknown(
            "motion", "sweep_not_finished",
            f"Whether moving {label} drives {ctx.label(a)} into {ctx.label(b)}{more} was not checked: the sweep "
            f"{why}. A clash there is possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=[per_dof[label]["joint"]],
            numbers={"time_limit_s": limit, "pairs": len(items)}, reason="motion sweep stopped at its limit"))


def _joined(c: dict, others: list[dict]) -> tuple[float, float]:
    lo, hi = c["from"], c["to"]
    changed = True
    while changed:
        changed = False
        for o in others:
            if o["from"] <= hi + 1e-6 and o["to"] >= lo - 1e-6 and (o["from"] < lo or o["to"] > hi):
                lo, hi = min(lo, o["from"]), max(hi, o["to"])
                changed = True
    return lo, hi


def clash_intervals(ctx: Ctx, label: str, a: str) -> list[tuple[float, float]]:
    """Joint values at which moving part A overlaps anything (for masking clearance findings)."""
    out = []
    for key, r in ctx.sweeps.items():
        if isinstance(key, tuple) and key[0] == label and key[1] == a:
            out.extend((c["from"], c["to"]) for c in r["clashes"])
    return out


def _saved_gap(ctx: Ctx, a: str, b: str) -> float | None:
    from jig.audit import geom

    p = ctx.pair(a, b)
    if p is not None:
        return 0.0 if p.touching else p.distance_mm
    try:
        return geom.distance(ctx.shape(a), ctx.shape(b)).distance_mm
    except RuntimeError:
        return None


def boxes_union(items) -> tuple[np.ndarray, np.ndarray]:
    lo = np.min([i[0] for i in items], axis=0)
    hi = np.max([i[1] for i in items], axis=0)
    return lo, hi
