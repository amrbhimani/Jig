"""Combined poses: two joints moved together, for the parts whose relative position depends on
both (two mechanisms that can reach each other, or a nested arm and wrist against the robot).

Which joint pairs and part pairs to search comes from swept boxes, so the search stays small.
Each part pair is searched over the joints' rectangle of values by branch and bound: a cell is
dropped when its centre distance exceeds the most the parts can move within the cell (each joint's
point-speed bound times the cell's half-width); otherwise it is split until a point moves less
than `combined_resolution_mm` (2 mm) across it. Cells whose centre overlaps are clashes. Leaves
that come close but do not overlap are searched locally, so a clash smaller than a cell is not
missed for want of a sample at its centre, and so are leaves where the parts touch. A leaf that could
hold a clash and was not settled (the kernel could not compute the shared volume there, or the
search ran out of evaluations first) makes the pair an unknown, unless a clash is found anyway.
The worst pose maximises the shared volume; the clash
range of each joint is found by bisection through the worst pose (0.001 mm of travel).

The same search measures clearance: a cell is kept while the parts could come within the clearance
floor in it, and the closest approach found (refined by local descent from the nearest leaves) is
reported when it is under the floor. Pairs joined in the saved pose (a shaft in its bore) are
searched for clashes only, and so is a pair that one joint alone already brings under the floor.

Before any of that, jig.audit.slices cuts one joint into slabs and shows, for most pairs, that the parts
stay farther apart than the floor at every value of both joints; a search covers only the values left.
A joint with no limits is searched over its free range (jig.audit.firsthit).

Clashes and clearances a single joint already shows on its own are left to the motion check."""

from __future__ import annotations

import heapq
import math
import re

import numpy as np

from jig.audit import parallel
from jig.audit.checks import motion
from jig.audit.context import Ctx, DofRange, _log_progress
from jig.audit.report import finding, unknown
from jig.audit.sweep import dof_by_label, motion_matrix, swept_boxes
from jig.snapshot.bvh import box_distance

MAX_EVALS_PER_PAIR = 4000  # for the search, and as many again for refining its leaves
NEAREST_LEAVES = 20  # leaves refined by local descent; the others are split until a clash in them is excluded


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


class Pair2:
    def __init__(self, ctx: Ctx, d1: DofRange, d2: DofRange, a: str, b: str) -> None:
        self.ctx, self.d1, self.d2, self.a, self.b = ctx, d1, d2, a, b
        self.r1, self.r2 = (ctx.search_ranges.get(d.label) or d.sweep_range() for d in (d1, d2))
        self.full1 = abs(self.r1[1] - self.r1[0] - 360) < 1e-9 and d1.kind == "rotate"
        self.full2 = abs(self.r2[1] - self.r2[0] - 360) < 1e-9 and d2.kind == "rotate"
        self.evals = 0
        self.exact_evals = 0
        self.booleans = 0
        self.failed_booleans = 0

    def _wrap(self, x, r, full, d: DofRange):
        if full and (d.lo is not None or d.hi is not None) and not (r[0] <= x <= r[1]):
            return r[0] + (x - r[0]) % 360.0
        return x

    def pose(self, x1, x2):
        p = motion_matrix(self.ctx, self.d1, self._wrap(x1, self.r1, self.full1, self.d1))
        return motion_matrix(self.ctx, self.d2, self._wrap(x2, self.r2, self.full2, self.d2), p)

    def dist(self, x1, x2, window: float, exact: bool = False):
        """Exact distance when within `window` (or exact=True), else a lower bound of at least `window`."""
        from jig.audit import contact

        self.evals += 1
        pl = self.ctx.placements_for([self.a, self.b], self.pose(x1, x2))
        r = contact.distance(self.ctx, self.a, self.b, pl[self.a], pl[self.b], window, exact=exact)
        self.exact_evals += r.exact
        return r

    def common(self, x1, x2):
        """What the parts share there (jig.audit.shared). The one place this search asks for a volume,
        and the one place a volume that is not known (NaN) is counted: never "no clash"."""
        from jig.audit import shared

        self.booleans += 1
        pl = self.ctx.placements_for([self.a, self.b], self.pose(x1, x2))
        o = shared.overlap(self.ctx, self.a, self.b, pl[self.a], pl[self.b])
        self.failed_booleans += o.status == "unknown"
        return o

    def vol(self, x1, x2) -> float:
        return self.common(x1, x2).volume_mm3


def pair_task(ctx: Ctx, task) -> dict:
    """search_task over the values of the two joints that jig.audit.slices leaves; task: its task and the
    two joints' ranges."""
    from jig.audit import slices

    l1, l2, a, b, v1, v2, floor, r1, r2 = task
    d1, d2 = dof_by_label(ctx, l1), dof_by_label(ctx, l2)
    window = max(floor, ctx.opt.contact_tol_mm)
    left = slices.left(ctx, d1, d2, a, b, v1, v2, r1, r2, window)
    if not left:
        return {"pair": [a, b], "dofs": [l1, l2], "evaluations": 0, "exact_evaluations": 0, "booleans": 0, "exhausted_budget": False, "clash": None,
                "floor_mm": floor, "closest": {"distance_mm": window, "at": None, "exact": False}, "by_slices": True}
    ctx.search_ranges = {l1: (min(p[0] for p, _q in left), max(p[1] for p, _q in left)),
                         l2: (min(q[0] for _p, q in left), max(q[1] for _p, q in left))}
    try:
        return search_task(ctx, task[:7])
    finally:
        ctx.search_ranges = {}


def _range(ctx: Ctx, d: DofRange) -> tuple[float, float]:
    """The values of a joint that are searched: its limits, or how far it turns freely when it has none."""
    return tuple(ctx.sweeps["plan"].get(d.label, {}).get("free_range") or d.sweep_range())


def search_task(ctx: Ctx, task) -> dict:
    l1, l2, a, b, v1, v2, floor = task
    d1, d2 = dof_by_label(ctx, l1), dof_by_label(ctx, l2)
    P = Pair2(ctx, d1, d2, a, b)
    res = ctx.opt.combined_resolution_mm
    vt = ctx.opt.volume_tol_mm3
    ctol = ctx.opt.contact_tol_mm
    (lo1, hi1), (lo2, hi2) = P.r1, P.r2
    n1 = max(2, min(16, int(np.ceil(v1 * (hi1 - lo1) / 40.0))))
    n2 = max(2, min(16, int(np.ceil(v2 * (hi2 - lo2) / 40.0))))
    w1, w2 = (hi1 - lo1) / n1, (hi2 - lo2) / n2
    heap = []
    for i in range(n1):
        for j in range(n2):
            heapq.heappush(heap, (0.0, lo1 + (i + 0.5) * w1, lo2 + (j + 0.5) * w2, w1 / 2, w2 / 2))
    clash_cells = []
    near_leaves = []
    touching = []  # (joint values, half sizes) of leaves where the parts touch
    unsettled = 0  # leaves that may hold a clash the kernel could not measure
    closest = (np.inf, None, True)  # (distance or a lower bound of it, joint values, exact)
    while heap and P.evals < MAX_EVALS_PER_PAIR:
        _, c1, c2, h1, h2 = heapq.heappop(heap)
        bound = v1 * h1 + v2 * h2
        r = P.dist(c1, c2, floor + bound + res)
        d = r.distance_mm
        if d < closest[0]:
            closest = (d, (c1, c2), r.exact)
        if d - bound > floor:
            continue  # cannot come within the floor (nor clash) anywhere in this cell
        if d <= ctol:
            vol = P.vol(c1, c2) if d <= 1e-7 else 0.0
            if vol > vt:
                clash_cells.append((vol, c1, c2, h1, h2))
                continue
        if bound <= res:
            if d > ctol:
                near_leaves.append((d, c1, c2, h1, h2))
            else:
                unsettled += d <= 1e-7 and math.isnan(vol)
                touching.append((c1, c2, h1, h2))
            continue
        # split the longer side (in point travel)
        if v1 * h1 >= v2 * h2:
            for s in (-0.5, 0.5):
                heapq.heappush(heap, (d, c1 + s * h1, c2, h1 / 2, h2))
        else:
            for s in (-0.5, 0.5):
                heapq.heappush(heap, (d, c1, c2 + s * h2, h1, h2 / 2))
    exhausted = bool(heap)
    last_eval = P.evals + MAX_EVALS_PER_PAIR

    def descend(d0, c1, c2, h1, h2) -> None:
        """Local descent on distance inside a leaf: reaching zero means a clash in it."""
        nonlocal closest, unsettled
        x, y, dbest = c1, c2, d0
        s1, s2 = h1, h2
        for _ in range(30):
            moved = False
            for dx, dy in ((s1, 0), (-s1, 0), (0, s2), (0, -s2)):
                nx, ny = min(max(x + dx, c1 - h1), c1 + h1), min(max(y + dy, c2 - h2), c2 + h2)
                dn = P.dist(nx, ny, floor + v1 * h1 + v2 * h2 + res).distance_mm
                if dn < dbest:
                    x, y, dbest, moved = nx, ny, dn, True
            if not moved:
                s1, s2 = s1 / 2, s2 / 2
                if v1 * s1 + v2 * s2 < 1e-3:
                    break
        if dbest < closest[0]:
            closest = (dbest, (x, y), dbest <= floor + v1 * h1 + v2 * h2 + res)
        if dbest <= 1e-7:
            vol = P.vol(x, y)
            if vol > vt:
                clash_cells.append((vol, x, y, h1, h2))
            else:  # they only touch there (or it could not be measured): look round it
                unsettled += math.isnan(vol)
                touching.append((c1, c2, h1, h2))

    # The nearest leaves: descent, which also gives the closest approach.
    near_leaves.sort()
    for leaf in near_leaves[:NEAREST_LEAVES]:
        low = leaf[0] - (v1 * leaf[3] + v2 * leaf[4])  # nothing in the leaf is nearer than this
        if low <= 0.0 or (low <= floor and low < closest[0]):
            descend(*leaf)
    # The others are only asked whether they can hold a clash (or, when nothing under the floor was
    # found, an approach under it): split until that is excluded, which takes few evaluations, and
    # descend where it cannot be. What is not reached within the evaluations allowed is counted.
    unrefined = 0
    cells = [] if clash_cells else near_leaves[NEAREST_LEAVES:][::-1]  # nearest last, so taken first
    while cells and not clash_cells:
        d, c1, c2, h1, h2 = cells.pop()
        bound = v1 * h1 + v2 * h2
        if d - bound > (0.0 if closest[0] < floor else floor):
            continue
        if P.evals >= last_eval:
            unrefined += 1
        elif bound <= res / 64:  # two halves cost 2 evaluations, a descent some 40
            descend(d, c1, c2, h1, h2)
        else:
            if v1 * h1 >= v2 * h2:
                halves = [(c1 + s * h1, c2, h1 / 2, h2) for s in (-0.5, 0.5)]
            else:
                halves = [(c1, c2 + s * h2, h1, h2 / 2) for s in (-0.5, 0.5)]
            for x, y, k1, k2 in halves:
                r = P.dist(x, y, floor + bound + res)
                if r.distance_mm < closest[0]:
                    closest = (r.distance_mm, (x, y), r.exact)
                if r.distance_mm > ctol:
                    cells.append((r.distance_mm, x, y, k1, k2))
                    continue
                vol = P.vol(x, y) if r.distance_mm <= 1e-7 else 0.0
                if vol > vt:
                    clash_cells.append((vol, x, y, k1, k2))
                else:
                    unsettled += math.isnan(vol)
                    touching.append((x, y, k1, k2))
    # leaves where the parts touch: a clash may start beside the centre, so their corners are
    # measured too (neighbouring leaves share them)
    corners: dict[tuple, float] = {}
    for c1, c2, h1, h2 in touching:
        if clash_cells:
            break
        for x, y in ((c1 - h1, c2 - h2), (c1 - h1, c2 + h2), (c1 + h1, c2 - h2), (c1 + h1, c2 + h2)):
            at = (round(x, 9), round(y, 9))
            if at in corners:
                continue
            if P.evals >= last_eval:
                unrefined += 1
                break
            corners[at] = vol = P.vol(x, y) if P.dist(x, y, ctol).distance_mm <= 1e-7 else 0.0
            if vol > vt:
                clash_cells.append((vol, x, y, h1, h2))
                break
            unsettled += math.isnan(vol)
    out = {"pair": [a, b], "dofs": [l1, l2], "evaluations": P.evals, "exact_evaluations": P.exact_evals, "booleans": P.booleans, "exhausted_budget": exhausted, "clash": None,
           "failed_booleans": P.failed_booleans, "unsettled": int(unsettled), "unrefined": unrefined, "floor_mm": floor, "closest": {"distance_mm": float(closest[0]), "at": list(closest[1]) if closest[1] else None,
                                          "exact": bool(closest[2])}}  # not exact: a lower bound, beyond the floor
    if not clash_cells:
        if closest[1] is not None and closest[0] < floor:  # touching without a shared volume is a clearance of 0
            dd = P.dist(*closest[1], floor, exact=True)
            out["closest"].update(distance_mm=float(dd.distance_mm), point_a=np.asarray(dd.point_a).tolist(), point_b=np.asarray(dd.point_b).tolist(),
                                  at=[_in_frame(closest[1][0], P.r1), _in_frame(closest[1][1], P.r2)])
        return out
    vol, x, y, h1, h2 = worst_cell(clash_cells, P.r1, P.full1, P.r2, P.full2)
    # refine the worst pose by coordinate golden search on volume
    from jig.audit.sweep import _golden_max

    def seen(x1, x2) -> float:  # for the refinement: a pose that could not be measured is not the worst
        v = P.vol(x1, x2)
        return -1.0 if math.isnan(v) else v

    def around(c, h, r, full):  # within the joint's range: past a limit there is no such pose
        return (c - h, c + h) if full else (max(c - h, r[0]), min(c + h, r[1]))

    found = (x, y)
    for _ in range(2):
        x, vol = _golden_max(lambda t, y=y: seen(t, y), *around(x, h1, P.r1, P.full1), tol=1e-3 / max(v1, 1e-9))
        y, vol = _golden_max(lambda t, x=x: seen(x, t), *around(y, h2, P.r2, P.full2), tol=1e-3 / max(v2, 1e-9))
    tries = [(x, y), found, *((c[1], c[2]) for c in sorted(clash_cells, reverse=True))]
    for x, y in tries:
        o = P.common(x, y)
        if o.overlapping:
            break
    else:  # measured once, not again: an unknown rather than a clash without numbers
        out["unsettled"] += 1
        out["failed_booleans"] = P.failed_booleans
        return out
    vol, dep, centre = o.volume_mm3, o.depth(), o.centre()

    def edge(f, x0, step, limit_lo, limit_hi, wrap):
        """Walk from x0 (clashing) by `step` until clear, then bisect."""
        x_in = x0
        for _ in range(4000):
            nx = x_in + step
            if not wrap and (nx < limit_lo or nx > limit_hi):
                return limit_lo if step < 0 else limit_hi
            if abs(nx - x0) >= 360.0:
                return nx
            if f(nx) <= vt:
                lo_, hi_ = sorted((x_in, nx))
                while hi_ - lo_ > 1e-4:
                    m = (lo_ + hi_) / 2
                    if (f(m) > vt) == (x_in < nx):
                        lo_ = m
                    else:
                        hi_ = m
                return lo_ if step > 0 else hi_
            x_in = nx
        return x_in

    def vol_or_more(x1, x2) -> float:  # for the range: a pose that could not be measured counts as clashing
        v = P.vol(x1, x2)
        return np.inf if math.isnan(v) else v

    s1 = res / v1
    s2 = res / v2
    r1 = (edge(lambda t: vol_or_more(t, y), x, -s1, lo1, hi1, P.full1), edge(lambda t: vol_or_more(t, y), x, s1, lo1, hi1, P.full1))
    r2 = (edge(lambda t: vol_or_more(x, t), y, -s2, lo2, hi2, P.full2), edge(lambda t: vol_or_more(x, t), y, s2, lo2, hi2, P.full2))
    out["clash"] = {
        "worst": [_in_frame(x, P.r1), _in_frame(y, P.r2)],
        "volume_mm3": vol,
        "depth_mm": dep.depth_mm,
        "depth_exact": dep.exact,
        "range1": list(r1),
        "range2": list(r2),
        "segment": [dep.point_from.tolist(), dep.point_to.tolist()],
        "centre": np.asarray(centre).tolist(),
        "cells": len(clash_cells),
    }
    out["evaluations"] = P.evals
    out["exact_evaluations"] = P.exact_evals
    out["booleans"] = P.booleans
    out["failed_booleans"] = P.failed_booleans
    return out


TIE_REL = 1e-6  # clash volumes this close (relative) are the same clash seen twice


def worst_cell(cells: list[tuple], r1, full1: bool, r2, full2: bool) -> tuple:
    """The clash cell to refine: the largest shared volume. Cells whose volumes agree to TIE_REL are
    ties (a symmetric clash, such as a turret at +180 and -180 deg, which is one pose seen from both
    ends of the sweep); among ties the one with the larger joint values, each read in its sweep's
    frame, wins. Without this the last bits of a boolean decided, and they differ between
    platforms (Linux reported -180 deg where macOS reported 180 deg)."""
    vmax = max(c[0] for c in cells)
    ties = [c for c in cells if c[0] >= vmax * (1 - TIE_REL)]

    def frame(x, r, full):
        return r[0] + (x - r[0]) % 360.0 if full else x

    return max(ties, key=lambda c: (frame(c[1], r1, full1), frame(c[2], r2, full2)))


def _in_frame(x: float, r) -> float:
    """The worst value as found, in the same frame as its clash range (a full-turn rotation's range
    may run past a limit, e.g. 136 to 224 deg for limits of -180 to 180); a hair past a limit from
    the refinement is put back on it."""
    return min(max(x, r[0]), r[1]) if r[0] - 0.01 <= x <= r[1] + 0.01 else x


def plan(ctx: Ctx) -> tuple[list, dict]:
    motion.plan(ctx)
    dofs = [d for d in ctx.dofs() if d.sweep_range() is not None and not ctx.moved_error(d.joint) and ctx.moved_by(d.joint)]
    floor = ctx.opt.floor_mm
    margin = max(ctx.opt.contact_tol_mm, floor)
    single_clash = set()
    single_under = set()  # pairs one joint alone already brings under the floor (the motion check reports them)
    for key, r in ctx.sweeps.items():
        if isinstance(key, tuple) and r["clashes"]:
            single_clash.add(tuple(sorted((key[1], key[2]))))
        if isinstance(key, tuple) and r.get("closest") and r["closest"]["distance_mm"] < floor:
            single_under.add(tuple(sorted((key[1], key[2]))))
    for info in ctx.sweeps["plan"].values():  # a joint with no limits: what it runs into past its free range is reported there
        for x, others in info.get("beyond_free_range", {}).get("clash", {}).items():
            single_clash |= {tuple(sorted((x, y))) for y in others}
    saved = ctx.pairs()
    boxes = {}
    for d in dofs:
        lo, hi = _range(ctx, d)
        boxes[d.label] = swept_boxes(ctx, d, ctx.moved_by(d.joint), lo, hi, n=25)
    tasks = []
    info = {"joint_pairs_considered": 0, "joint_pairs_that_can_interact": [], "part_pairs": 0, "skipped_single_joint_clash": 0, "skipped_saved_overlap": 0,
            "floor_mm": floor, "clash_only_pairs": 0}
    ids, glo, ghi = ctx.boxes()
    static_box = {o: (glo[i], ghi[i]) for i, o in enumerate(ids)}
    for i, d1 in enumerate(dofs):
        for d2 in dofs[i + 1 :]:
            if d1.joint == d2.joint:
                continue
            info["joint_pairs_considered"] += 1
            m1, m2 = set(ctx.moved_by(d1.joint)), set(ctx.moved_by(d2.joint))
            a_side = [o for o in m1 | m2]
            cands = []
            for a in sorted(a_side):
                for b in ids:
                    if a == b:
                        continue
                    if not (((a in m1) != (b in m1)) and ((a in m2) != (b in m2))):
                        continue
                    if a > b and b in a_side:
                        continue  # each unordered pair once
                    if ctx.focus is not None and not ctx.in_focus([a, b]):
                        continue  # with a focus, only pairs that involve it are searched
                    mover1 = a if a in m1 else b
                    mover2 = a if a in m2 else b
                    if ctx.symmetric(mover1, d1) or ctx.symmetric(mover2, d2):
                        continue
                    ba = _box(boxes, static_box, d1, d2, a, m1, m2)
                    bb = _box(boxes, static_box, d1, d2, b, m1, m2)
                    if box_distance(ba[0], ba[1], bb[0], bb[1]) > margin:
                        continue
                    key = tuple(sorted((a, b)))
                    p = saved.get(key)
                    if p is not None and p.overlapping:
                        info["skipped_saved_overlap"] += 1
                        continue
                    if key in single_clash:
                        info["skipped_single_joint_clash"] += 1
                        continue
                    v1 = ctx.speed_bound(d1, [mover1], *_box(boxes, static_box, d1, d2, mover1, m1, m2))
                    v2 = ctx.speed_bound(d2, [mover2], *_box(boxes, static_box, d1, d2, mover2, m1, m2))
                    joined = p is not None and p.touching
                    clash_only = joined or key in single_under
                    if clash_only:
                        info["clash_only_pairs"] += 1
                        if box_distance(ba[0], ba[1], bb[0], bb[1]) > ctx.opt.contact_tol_mm:
                            continue  # clash only, and the boxes never meet
                    cands.append((d1.label, d2.label, a, b, v1, v2, 0.0 if clash_only else floor))
            if cands:
                info["joint_pairs_that_can_interact"].append([d1.label, d2.label, len(cands)])
            tasks.extend(cands)
    info["part_pairs"] = len(tasks)
    return tasks, info


def _alone(ctx: Ctx, l1: str, l2: str, a: str, b: str) -> str:
    """What is known of the two parts when only one of the joints moves."""
    not_known = [x for x in (l1, l2) for r in (ctx.sweeps.get((x, a, b)) or ctx.sweeps.get((x, b, a)),)
                 if r is not None and (r.get("not_run") or r.get("timed_out_s") is not None or r.get("failed_booleans"))]
    if not_known:
        return f"whether {' or '.join(not_known)} alone brings them together was not measured"
    free = [x for x in (l1, l2) if dof_by_label(ctx, x).unlimited]
    return "each joint alone is clear" + (f" (as far as {' and '.join(free)} turns freely: it has no limits in the CAD)" if free else "")


def _not_finished(ctx: Ctx, report, tasks: list, results: list) -> None:
    """Searches that found no clash but did not settle it (their evaluation budget or CPU limit ran
    out, or the kernel could not compute a shared volume): one unknown per pair of joints and pair of
    components, never a pass."""
    groups: dict[tuple, list] = {}
    late = [t for t, r in zip(tasks, results) if r.get("deadline") and ctx.in_focus([t[2], t[3]])]
    if late:
        ctx.note_cut("combined searches", len(late))
        parts = sorted({p for t in late for p in (t[2], t[3])})
        joints = sorted({dof_by_label(ctx, x).joint for t in late for x in (t[0], t[1])})
        report.unknowns.append(unknown(
            "combined", "combined_searches_not_run",
            f"{len(late)} searches for clashes with two joints moved at once were not measured: deadline. Clashes there are possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=joints,
            numbers={"pairs": len(late), "joints": len(joints)}, reason="not measured: deadline"))
    for t, r in zip(tasks, results):
        if r.get("deadline"):
            continue
        if not _settled(r):
            groups.setdefault((t[0], t[1], ctx.occ[t[2]].component, ctx.occ[t[3]].component), []).append((t, r))
    for (l1, l2, _ca, _cb), items in sorted(groups.items()):
        parts = sorted({p for t, _r in items for p in (t[2], t[3])})
        if not ctx.in_focus(parts):
            continue
        t = items[0][0]
        more = f" (and {len(items) - 1} more pairs like them)" if len(items) > 1 else ""
        secs = [(r["timed_out_s"], r["why"]) for _t, r in items if r.get("timed_out_s") is not None]
        if all(r.get("not_run") for _t, r in items):
            why = "was not run: the combined check's time budget was spent first"
        elif secs:
            why = max(secs)[1]
        elif any(r["exhausted_budget"] or r.get("unrefined") for _t, r in items):
            why = f"used its {MAX_EVALS_PER_PAIR} distance evaluations"
        else:
            why = "met poses where the geometry kernel could not compute whether they overlap"
        kernel = why.startswith("met poses")
        failed = sum(r.get("failed_booleans", 0) for _t, r in items)
        report.unknowns.append(unknown(
            "combined", "combined_search_not_finished",
            f"Whether {l1} and {l2} moving together drive {ctx.label(t[2])} into {ctx.label(t[3])}{more} was not fully checked: "
            f"the search {why}. A clash there is possible.",
            parts=parts[:40], names=[ctx.name(p) for p in parts[:40]], joints=sorted({dof_by_label(ctx, x).joint for x in (l1, l2)}),
            numbers={"pairs": len(items), **({"time_limit_s": max(secs)[0]} if secs else {} if kernel else {"evaluations_per_pair": MAX_EVALS_PER_PAIR}),
                     **({"failed_booleans": failed} if failed else {})},
            reason="shared-volume boolean failed during the combined search" if kernel else "combined search stopped short"))


def _settled(r: dict) -> bool:
    """Did the search answer whether the parts clash? A clash found is an answer, whatever else failed."""
    return r["clash"] is not None or not (r["exhausted_budget"] or r.get("unsettled") or r.get("unrefined"))


def _pose(ctx: Ctx, l1: str, l2: str, at) -> dict:
    pose: dict = {}
    for d, v in ((dof_by_label(ctx, l1), at[0]), (dof_by_label(ctx, l2), at[1])):
        if d.multi:
            pose.setdefault(d.joint, {})[d.dof] = v
        else:
            pose[d.joint] = v
    return pose


def _box(boxes, static_box, d1, d2, o, m1, m2):
    """Box a part can reach with both joints moving (union of its single-joint sweeps, grown by
    the other joint's sweep for a part both move)."""
    if o in m1 and o in m2:
        a1, b1 = boxes[d1.label][o]
        a2, b2 = boxes[d2.label][o]
        lo0, hi0 = static_box[o]
        # growth from each joint, added together (conservative for nested motion)
        grow_lo = (lo0 - a1) + (lo0 - a2)
        grow_hi = (b1 - hi0) + (b2 - hi0)
        return lo0 - grow_lo, hi0 + grow_hi
    if o in m1:
        return boxes[d1.label][o]
    if o in m2:
        return boxes[d2.label][o]
    return static_box[o]


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    tasks, info = plan(ctx)
    ranges = {d.label: _range(ctx, d) for d in ctx.dofs() if d.sweep_range() is not None}
    results = parallel.run_capped(ctx, "jig.audit.checks.combined.pair_task", [(*t, ranges[t[0]], ranges[t[1]]) for t in tasks], parallel.sweep_cap(ctx), min_tasks=2,
                                  progress=_log_progress("combined searches"), budget_cpu_s=parallel.sweep_budget(ctx))
    for k, (t, r) in enumerate(zip(tasks, results)):
        if isinstance(r, parallel.NotRun):
            results[k] = {"pair": [t[2], t[3]], "dofs": [t[0], t[1]], "evaluations": 0, "exact_evaluations": 0, "booleans": 0,
                          "exhausted_budget": True, "clash": None, "floor_mm": t[6],
                          "closest": {"distance_mm": float("inf"), "at": None, "exact": False}, "not_run": True, "deadline": r.deadline}
        elif isinstance(r, parallel.TimedOut):  # an unknown, never a pass
            results[k] = {"pair": [t[2], t[3]], "dofs": [t[0], t[1]], "evaluations": 0, "exact_evaluations": 0, "booleans": 0,
                          "exhausted_budget": True, "clash": None, "floor_mm": t[6],
                          "closest": {"distance_mm": float("inf"), "at": None, "exact": False}, "timed_out_s": r.seconds, "why": r.why}
    groups: dict[tuple, list] = {}
    evals = exact = 0
    for t, r in zip(tasks, results):
        evals += r["evaluations"]
        exact += r["exact_evaluations"]
        if r["clash"] is not None:
            gk = (t[0], t[1], ctx.occ[t[2]].component, ctx.occ[t[3]].component)
            groups.setdefault(gk, []).append((t, r))
    info["pairs_shown_clear_by_slices"] = sum(1 for r in results if r.get("by_slices"))
    info["free_ranges_used"] = sorted({x for t in tasks for x in t[:2] if dof_by_label(ctx, x).unlimited})
    info["distance_calls"] = evals  # beyond the floor a mesh bound is enough
    info["exact_distance_calls"] = exact
    info["budget_exhausted"] = [r["pair"] for r in results if r["exhausted_budget"]]
    info["not_settled"] = [r["pair"] for r in results if not _settled(r)]
    info["failed_booleans"] = sum(r.get("failed_booleans", 0) for r in results)
    _not_finished(ctx, report, tasks, results)
    info["resolution_mm"] = ctx.opt.combined_resolution_mm
    for (l1, l2, _ca, _cb), items in sorted(groups.items()):
        t, r = max(items, key=lambda it: (it[1]["clash"]["volume_mm3"]))
        c = r["clash"]
        d1, d2 = dof_by_label(ctx, l1), dof_by_label(ctx, l2)
        a, b = t[2], t[3]
        parts = sorted({p for it in items for p in (it[0][2], it[0][3])})
        if not ctx.in_focus(parts):
            continue
        flexible = any(ctx.is_flexible(p) for p in parts)
        pose = {}
        for d, v in ((d1, c["worst"][0]), (d2, c["worst"][1])):
            if d.multi:
                pose.setdefault(d.joint, {})[d.dof] = v
            else:
                pose[d.joint] = v
        s1, s2 = _slug(l1), _slug(l2)
        numbers = {
            "overlap_depth_mm": c["depth_mm"],
            "max_overlap_volume_mm3": c["volume_mm3"],
            f"{s1}_worst_{d1.unit}": c["worst"][0],
            f"{s2}_worst_{d2.unit}": c["worst"][1],
            f"{s1}_clash_from_{d1.unit}": c["range1"][0],
            f"{s1}_clash_to_{d1.unit}": c["range1"][1],
            f"{s2}_clash_from_{d2.unit}": c["range2"][0],
            f"{s2}_clash_to_{d2.unit}": c["range2"][1],
            "resolution_mm": ctx.opt.combined_resolution_mm,
        }
        summary = (
            f"With {l1} at {c['worst'][0]:.1f} {d1.unit} and {l2} at {c['worst'][1]:.1f} {d2.unit}, {ctx.label(a)} runs "
            f"{c['depth_mm']:.2f} mm into {ctx.label(b)} ({l1} {c['range1'][0]:.1f} to {c['range1'][1]:.1f} {d1.unit}, "
            f"{l2} {c['range2'][0]:.1f} to {c['range2'][1]:.1f} {d2.unit}); {_alone(ctx, l1, l2, a, b)}."
        )
        report.findings.append(
            finding(
                "combined",
                "warning" if flexible else "blocker",
                "sampled",
                parts,
                [ctx.name(p) for p in parts],
                summary,
                pose=pose,
                numbers=numbers,
                limit={"overlap_volume_mm3": 0.0},
                hidden_involved=any(ctx.hidden(p) for p in parts),
                size=c["depth_mm"],
                draw={"centre": c["centre"], "segment": c["segment"], "label": f"overlap {c['depth_mm']:.2f} mm", "focus": [a, b], "pose": pose, "overlap": True},
            )
        )
    # clearance under the floor that only two joints moving together bring
    near: dict[tuple, list] = {}
    for t, r in zip(tasks, results):
        c = r["closest"]
        if r["clash"] is None and c.get("point_a") is not None:
            pose = _pose(ctx, t[0], t[1], c["at"])
            ctx.note_closest(t[2], t[3], c["distance_mm"], pose, c["point_a"], c["point_b"])
            if c["distance_mm"] < t[6]:
                gk = (t[0], t[1], ctx.occ[t[2]].component, ctx.occ[t[3]].component)
                if gk not in groups:
                    near.setdefault(gk, []).append((t, r, pose))
    for (l1, l2, _ca, _cb), items in sorted(near.items()):
        t, r, pose = min(items, key=lambda it: it[1]["closest"]["distance_mm"])
        c = r["closest"]
        a, b = t[2], t[3]
        parts = sorted({p for it in items for p in (it[0][2], it[0][3])})
        if not ctx.in_focus(parts):
            continue
        d1, d2 = dof_by_label(ctx, l1), dof_by_label(ctx, l2)
        floor = t[6]
        summary = (f"With {l1} at {c['at'][0]:.1f} {d1.unit} and {l2} at {c['at'][1]:.1f} {d2.unit}, {ctx.label(a)} comes "
                   f"{c['distance_mm']:.2f} mm from {ctx.label(b)}, under the {floor:g} mm floor; each joint alone keeps it clear.")
        report.findings.append(
            finding(
                "combined",
                "warning",
                "sampled",
                parts,
                [ctx.name(p) for p in parts],
                summary,
                pose=pose,
                numbers={"clearance_mm": c["distance_mm"], f"{_slug(l1)}_at_{d1.unit}": c["at"][0], f"{_slug(l2)}_at_{d2.unit}": c["at"][1],
                         "resolution_mm": ctx.opt.combined_resolution_mm},
                limit={"clearance_mm": floor},
                hidden_involved=any(ctx.hidden(p) for p in parts),
                size=floor - c["distance_mm"],
                draw={"segment": [c["point_a"], c["point_b"]], "centre": ((np.asarray(c["point_a"]) + np.asarray(c["point_b"])) / 2).tolist(),
                      "label": f"{c['distance_mm']:.2f} mm", "focus": [a, b], "pose": pose},
            )
        )
    info["clearance_findings"] = len(near)
    info["closest_without_clash"] = sorted(
        ({"parts": r["pair"], "dofs": r["dofs"], "distance_mm": r["closest"]["distance_mm"], "at": r["closest"]["at"],
          **({} if r["closest"].get("exact", True) else {"at_least": True})} for r in results
         if _settled(r) and r["clash"] is None),
        key=lambda x: x["distance_mm"],
    )[:10]
    report.checked["combined"] = info
