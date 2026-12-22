"""Sweeping one joint through its range: which parts it brings close to or into others.

Sampling (decision record 006): for a moving part A and a fixed part B, a point of A moves at most
v mm per unit of joint travel (v from the radius of A's swept box about the axis; 1 for a slide).
While A and B are apart by d, nothing can touch before the joint moves d / v, so the next sample
is placed there (conservative advancement) and no part, however thin, can be stepped over. While
they are within the preferred clearance of each other the step is also capped so A's points move
at most `sweep_step_mm` (1 mm), and while they touch or overlap each sample measures the shared
volume at that step. Where a clash starts and ends is found by bisection to 0.001 mm of travel;
the closest approach and the deepest overlap are refined by golden-section search.

Only the joint values at which the two surfaces can come within the clearance threshold (plus one
step) of each other are sampled: jig.audit.reach gives them all at once from the parts' meshes.

Distances come from jig.audit.contact.distance: exact within the clearance threshold (plus one
step), a lower bound from the parts' meshes beyond it. Conservative advancement needs no more than
a lower bound, so a far part costs a box or mesh comparison per sample rather than an exact
distance between two whole parts.
"""

from __future__ import annotations

import math
import time

import numpy as np

from jig.audit.context import Ctx, DofRange

GOLDEN = (math.sqrt(5) - 1) / 2
BISECT_MM = 1e-3
MIN_TRAVEL_MM = 0.02
DEPTH_SAMPLES = 12  # penetration depth samples per clash interval
QUICK_TRIANGLES = 6000  # two parts whose closed meshes have at most this many: asked wherever the boolean finds nothing
DEPTH_TOL_MM = 0.01  # travel tolerance when refining the deepest point


def dof_by_label(ctx: Ctx, label: str) -> DofRange:
    for d in ctx.dofs():
        if d.label == label:
            return d
    raise KeyError(label)


def motion_matrix(ctx: Ctx, d: DofRange, value: float, base_pose: dict | None = None) -> dict:
    """Pose dict with this dof set (on top of an optional base pose)."""
    pose = dict(base_pose or {})
    if d.multi:
        cur = dict(pose.get(d.joint, {}))
        cur[d.dof] = float(value)
        pose[d.joint] = cur
    else:
        pose[d.joint] = float(value)
    return pose


class PairEval:
    """Distance and overlap of moving part A against part B as one dof moves."""

    def __init__(self, ctx: Ctx, d: DofRange, a: str, b: str, base_pose: dict | None = None, window_mm: float = 0.0) -> None:
        self.ctx, self.d, self.a, self.b = ctx, d, a, b
        self.base = base_pose or {}
        self._shape_b = None
        self.place_b = ctx.placement(b, self.base or None)
        self.window = window_mm
        self._overlap = None  # (x, volume, jig.audit.shared.Overlap or None) of the last boolean
        self.most = None  # the Overlap with the largest volume measured so far
        self.thorough = False  # ask the meshes at every sample where the boolean finds nothing
        self.evals = 0
        self.exact_evals = 0
        self.booleans = 0
        self.failed_booleans = 0

    @property
    def shape_b(self):
        if self._shape_b is None:
            self._shape_b = self.ctx.shape(self.b, self.base or None)
        return self._shape_b

    def shape_a(self, x: float):
        return self.ctx.shape(self.a, motion_matrix(self.ctx, self.d, x, self.base))

    def place_a(self, x: float) -> np.ndarray:
        return self.ctx.placement(self.a, motion_matrix(self.ctx, self.d, x, self.base))

    def quick(self) -> bool:
        """Are the parts' closed meshes small enough to be asked at every sample?"""
        from jig.audit import contact

        T = [contact.closed_mesh(self.ctx, self.ctx.occ[o].component) for o in (self.a, self.b)]
        return all(t is not None for t in T) and sum(map(len, T)) <= QUICK_TRIANGLES

    def shared(self, x: float):
        """What the parts share at x, by the rule every check uses (jig.audit.shared)."""
        from jig.audit import shared

        o = shared.overlap(self.ctx, self.a, self.b, self.place_a(x), self.place_b)
        if o.overlapping and (self.most is None or o.volume_mm3 > self.most.volume_mm3):
            self.most = o
        return o

    def dist(self, x: float, exact: bool = False):
        """Exact distance when within the window (or exact=True), else a lower bound of at least the window."""
        from jig.audit import contact

        self.evals += 1
        vt = self.ctx.opt.volume_tol_mm3
        try:
            r = contact.distance(self.ctx, self.a, self.b, self.place_a(x), self.place_b, self.window, exact=exact,
                                 overlaps=lambda: self.overlap(x)[0] > vt)
        except contact.NotMeasured:  # taken as touching here, and the sweep reported as not fully checked
            self.failed_booleans += 1
            return contact.Dist(0.0, self.place_b[:3, 3], self.place_b[:3, 3], exact=False)
        self.exact_evals += r.exact
        return r

    def overlap(self, x: float):
        from jig.audit import geom

        if self._overlap is not None and self._overlap[0] == x:
            return self._overlap[1:]
        self.booleans += 1
        o = None
        c = geom.boolean_common(self.shape_a(x), self.shape_b)
        v = c.volume_mm3 if c.proven else math.nan
        if not v > self.ctx.opt.volume_tol_mm3 and (self.thorough or not c.proven):
            o = self.shared(x)
            v = o.volume_mm3
        if math.isnan(v):  # nothing can tell: counted, and the sweep reported as not fully checked
            self.failed_booleans += 1
            v = 0.0
        if v > self.ctx.opt.volume_tol_mm3 and self.ctx.moved_out and o is None:  # shared() has judged its own
            from jig.audit import shared

            if shared.thin_as_drawn(self.ctx, self.a, self.b, self.place_a(x), self.place_b):
                v = 0.0
        self._overlap = (x, v, o)
        return v, o


def sweep_pair(ctx: Ctx, d: DofRange, a: str, b: str, lo: float, hi: float, v: float, threshold_mm: float, base_pose=None) -> dict:
    """Sweep A (moved by dof d) past B over [lo, hi]. Returns plain data: closest approach,
    clash intervals with their worst value, and the sampling actually used."""
    from jig.audit import geom

    t0, c0 = time.perf_counter(), time.process_time()
    ev = PairEval(ctx, d, a, b, base_pose, window_mm=threshold_mm + ctx.opt.sweep_step_mm)
    vt = ctx.opt.volume_tol_mm3
    ctol = ctx.opt.contact_tol_mm
    fine = ctx.opt.sweep_step_mm / v
    ranges = near_ranges(ev, lo, hi)
    if not ranges:  # the parts never come near: only how far apart they stay, at least
        return {"dof": d.label, "a": a, "b": b, "range": [lo, hi], "speed_mm_per_unit": v, "step_touching": fine, "samples": 0, "clashes": [],
                "closest": {"value": min(max(d.saved, lo), hi), "distance_mm": ev.window, "at_least": True, "point_a": None, "point_b": None},
                "evaluations": 0, "exact_evaluations": 0, "booleans": 0, "failed_booleans": 0, "time_s": time.perf_counter() - t0, "cpu_s": time.process_time() - c0}
    ev.thorough = ev.quick()
    samples = _walk(ev, ranges, lo, v, threshold_mm)
    if not ev.thorough and _missed(ev, samples, vt):  # the boolean said "nothing shared" where the parts overlap: trust it nowhere
        ev.thorough, ev._overlap = True, None
        samples = _walk(ev, ranges, lo, v, threshold_mm)
    samples.sort()
    out = {
        "dof": d.label,
        "a": a,
        "b": b,
        "range": [lo, hi],
        "speed_mm_per_unit": v,
        "step_touching": fine,
        "samples": len(samples),
        "clashes": [],
        "closest": None,
    }
    # closest approach among non-overlapping samples, refined
    free = [(s[1], s[0]) for s in samples if s[2] <= vt and s[1] == s[1]]
    if free:
        dmin, xmin = min(free)
        if dmin < threshold_mm and dmin > ctol:
            xmin, dmin = _golden_min(lambda t: ev.dist(t).distance_mm, xmin, samples, lo, hi, fine)
        dd = ev.dist(xmin)
        if dd.exact:
            out["closest"] = {"value": xmin, "distance_mm": dd.distance_mm, "point_a": dd.point_a.tolist(), "point_b": dd.point_b.tolist()}
        else:  # never within the window: only how far at least (an exact distance here can take minutes)
            out["closest"] = {"value": xmin, "distance_mm": dd.distance_mm, "at_least": True, "point_a": None, "point_b": None}
    # clash intervals
    intervals = []
    cur = None
    for s in samples:
        if s[2] > vt:
            if cur is None:
                cur = [s]
            else:
                cur.append(s)
        elif cur is not None:
            intervals.append(cur)
            cur = None
    if cur is not None:
        intervals.append(cur)
    for iv in intervals:
        # the edges are bisected on exact booleans; everything reported about the clash is measured
        # on an even grid between them, so it does not depend on where the sweep's own samples fell
        # (they follow mesh distances, which differ with each machine's tessellation)
        start, end = iv[0][0], iv[-1][0]
        seen: dict[float, tuple[float, float]] = {}

        def at(t: float, seen=seen) -> tuple[float, float]:
            """(overlap volume, penetration depth) with A at t."""
            if t not in seen:
                o = ev.shared(t)
                seen[t] = (o.volume_mm3, o.depth().depth_mm) if o.overlapping else (0.0, 0.0)
            return seen[t]

        def depth(t: float, at=at) -> float:
            return at(t)[1]

        # worst value: the deepest penetration (minimum clearing translation), measured at
        # DEPTH_SAMPLES points spread evenly over the interval, then refined by golden-section
        # search between the deepest point's neighbours
        xs = [float(t) for t in np.linspace(start, end, DEPTH_SAMPLES)] if end > start else [start]
        deps = [depth(t) for t in xs]
        k = int(np.argmax(deps))
        if len(xs) >= 3:
            a_, b_ = xs[max(k - 1, 0)], xs[min(k + 1, len(xs) - 1)]
            xd, dd = _golden_max(depth, a_, b_, tol=DEPTH_TOL_MM / v)
            if dd < deps[k]:
                xd = xs[k]
        else:
            xd = xs[k]
        vmax, xv = max((vol_t, t) for t, (vol_t, _) in seen.items())
        worst = ev.shared(xd)
        if not worst.overlapping:  # an edge point: fall back to the largest overlap
            xd = xv
            worst = ev.shared(xd)
        if not worst.overlapping:  # nor there, though the boolean had found one: the middle of what it found
            xd = (start + end) / 2
            worst = ev.shared(xd) if ev.most is None else ev.most
        if not worst.overlapping:
            ev.failed_booleans += 1
            worst = None
        dep_d = worst.depth() if worst is not None else geom.Depth(0.0, np.array([0.0, 0.0, 1.0]), *([(ev.place_a(xd)[:3, 3])] * 2), False)
        vol_d = worst.volume_mm3 if worst is not None else max(vmax, max(s[2] for s in iv))
        centre = worst.centre() if worst is not None else dep_d.point_from
        intervals_out = {
            "from": start,
            "to": end,
            "worst_value": xd,
            "depth_mm": dep_d.depth_mm,
            "depth_exact": dep_d.exact,
            "volume_at_worst_mm3": vol_d,
            "max_volume_mm3": max(vmax, vol_d),
            "max_volume_value": xv if vmax >= vol_d else xd,
            "segment": [dep_d.point_from.tolist(), dep_d.point_to.tolist()],
            "centre": np.asarray(centre).tolist(),
            "starts_at_range_end": bool(start <= lo + 1e-9),
            "ends_at_range_end": bool(end >= hi - 1e-9),
        }
        out["clashes"].append(intervals_out)
    out["evaluations"] = ev.evals
    out["exact_evaluations"] = ev.exact_evals
    out["booleans"] = ev.booleans
    out["failed_booleans"] = ev.failed_booleans
    out["time_s"] = time.perf_counter() - t0
    out["cpu_s"] = time.process_time() - c0
    return out


def near_ranges(ev: PairEval, lo: float, hi: float) -> list[tuple[float, float]]:
    """The parts of [lo, hi] that need sampling: where the surfaces may come within the sweep's window
    (jig.audit.reach). Between them the parts stay farther apart, unless one lies wholly inside the
    other there: then all of [lo, hi] is sampled."""
    if ev.base:  # the axis may have moved with the base pose
        return [(lo, hi)]
    from jig.audit import contact, reach

    ranges = reach.near_ranges(ev.ctx, ev.d, ev.a, ev.b, lo, hi, ev.window)
    ends = [lo] + [x for r in ranges for x in r] + [hi]
    for g_lo, g_hi in zip(ends[::2], ends[1::2]):  # no surface meets another in a gap: one value tells for all of it
        if g_hi > g_lo and contact._inside(ev.ctx, ev.a, ev.b, ev.place_a((g_lo + g_hi) / 2), ev.place_b) is not None:
            return [(lo, hi)]
    return ranges


def _walk(ev: PairEval, ranges: list[tuple[float, float]], lo: float, v: float, threshold_mm: float) -> list[tuple[float, float, float]]:
    """Samples (x, distance, overlap volume) of the sweep over the ranges, by conservative advancement,
    with the edges of every clash. Before a range that starts after lo the parts are apart."""
    opt = ev.ctx.opt
    vt, ctol = opt.volume_tol_mm3, opt.contact_tol_mm
    fine = opt.sweep_step_mm / v
    floor_step = MIN_TRAVEL_MM / v
    samples: list[tuple[float, float, float]] = []  # (x, distance, overlap volume)
    for start, end in ranges:
        x = before = start
        state_prev = None if start <= lo else False
        while True:
            x = min(x, end)
            vol = ev.overlap(x)[0] if state_prev else 0.0  # inside a clash: a shared volume is distance 0
            if vol > vt:
                dist = 0.0
            else:
                dd = ev.dist(x)
                dist = dd.distance_mm
                if dist <= 1e-7:
                    vol, _ = ev.overlap(x)
            samples.append((x, dist, vol))
            state = vol > vt
            if state_prev is not None and state != state_prev and x > before:
                edge = _bisect(ev, before, x, state_prev, vt, BISECT_MM / v)
                samples.append((edge[0], math.nan, edge[1]))
                samples.append((edge[2], math.nan, edge[3]))
            state_prev, before = state, x
            if x >= end:
                break
            if dist <= ctol:
                step = fine
            elif dist >= threshold_mm + opt.sweep_step_mm:
                step = (dist - threshold_mm) / v
            else:
                step = max(min(dist / v, fine), floor_step)
            x = x + step
    return samples


def _missed(ev: PairEval, samples: list, vt: float) -> bool:
    """Where the parts touch (distance 0) and the boolean found nothing shared, is there an overlap after
    all? Each stretch of such samples is checked with the meshes at both ends and in its middle."""
    touching = [s[1] <= 1e-7 and s[2] <= vt for s in samples if s[1] == s[1]]
    xs = [s[0] for s in samples if s[1] == s[1]]
    k = 0
    while k < len(xs):
        if not touching[k]:
            k += 1
            continue
        first = k
        while k < len(xs) and touching[k]:
            k += 1
        for x in sorted({xs[first], xs[(first + k - 1) // 2], xs[k - 1]}):
            o = ev.shared(x)
            if o.overlapping:
                return True
            if not o.measured:
                ev.failed_booleans += 1
    return False


def _bisect(ev: PairEval, xa: float, xb: float, state_a: bool, vt: float, tol: float):
    """Edge between overlap states. Returns (x_a side, vol, x_b side, vol)."""
    va = vb = 0.0
    while xb - xa > tol:
        m = (xa + xb) / 2
        v, _ = ev.overlap(m)
        if (v > vt) == state_a:
            xa, va = m, v
        else:
            xb, vb = m, v
    return xa, va, xb, vb


def _golden_min(f, x0: float, samples, lo: float, hi: float, fine: float):
    xs = [s[0] for s in samples]
    i = xs.index(x0) if x0 in xs else int(np.argmin(np.abs(np.asarray(xs) - x0)))
    a = xs[i - 1] if i > 0 else lo
    b = xs[i + 1] if i + 1 < len(xs) else hi
    best_x, best_f = x0, f(x0)
    tol = max(fine * 1e-3, 1e-6)
    c = b - GOLDEN * (b - a)
    e = a + GOLDEN * (b - a)
    fc, fe = f(c), f(e)
    for _ in range(40):
        if b - a <= tol:
            break
        if fc < fe:
            b, e, fe = e, c, fc
            c = b - GOLDEN * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, e, fe
            e = a + GOLDEN * (b - a)
            fe = f(e)
    for x, fx in ((c, fc), (e, fe)):
        if fx < best_f:
            best_x, best_f = x, fx
    return best_x, best_f


def _golden_max(f, a: float, b: float, tol: float):
    c = b - GOLDEN * (b - a)
    e = a + GOLDEN * (b - a)
    fc, fe = f(c), f(e)
    for _ in range(40):
        if b - a <= tol:
            break
        if fc > fe:
            b, e, fe = e, c, fc
            c = b - GOLDEN * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, e, fe
            e = a + GOLDEN * (b - a)
            fe = f(e)
    return (c, fc) if fc >= fe else (e, fe)


# ---------------------------------------------------------------- planning


def swept_boxes(ctx: Ctx, d: DofRange, occ_ids: list[str], lo: float, hi: float, base_pose=None, n: int | None = None):
    """Boxes (robot frame) each part covers over the range, from its mesh box corners at samples,
    padded by the most a point can stray between samples."""
    if n is None:
        n = 73 if d.kind == "rotate" else 31
    xs = np.linspace(lo, hi, n)
    out = {o: [np.full(3, np.inf), np.full(3, -np.inf)] for o in occ_ids}
    for x in xs:
        pl = ctx.placements_for(occ_ids, motion_matrix(ctx, d, x, base_pose))
        for o in occ_ids:
            lo_l, hi_l = ctx.snap.local_box(ctx.comp_of[o].id)  # contains the whole part
            c = np.array([[p, q, r] for p in (lo_l[0], hi_l[0]) for q in (lo_l[1], hi_l[1]) for r in (lo_l[2], hi_l[2])])
            w = c @ pl[o][:3, :3].T + pl[o][:3, 3]
            out[o][0] = np.minimum(out[o][0], w.min(axis=0))
            out[o][1] = np.maximum(out[o][1], w.max(axis=0))
    step = (hi - lo) / (n - 1)
    res = {}
    # between samples a point strays from the sampled boxes only across the axis of rotation
    across = np.sqrt(np.clip(1.0 - d.axis**2, 0.0, 1.0)) if d.kind == "rotate" else np.zeros(3)
    for o, (a, b) in out.items():
        v = ctx.speed_bound(d, [o], a, b)
        pad = across * (v * step / 2)
        res[o] = (a - pad, b + pad)
    return res
