"""How far does a joint with no limits turn before it hits something?

Its real range is not in the CAD, so a whole turn drives its parts through half the robot: thousands
of clashes that say nothing, each costly to measure exactly. What matters is the free range: from the
saved pose to the first part hit on each side. It is found exactly, and everything inside it is
measured exactly, as in a sweep of a joint with limits. What lies beyond is told from the parts'
meshes: which pairs certainly clash there, which may, and over which angles (docs/decisions/015).

1. Every pair is looked at once, over the whole turn (look_task): where its surfaces can come within
   the sweep's window, where they can meet at all, and where a point of one is certainly inside the
   other (jig.audit.reach).
2. On each side, pairs are swept in order of the first angle at which they can be near, up to the first
   clash known so far (a certain one from step 1 to begin with). No pair that comes near later can
   clash earlier, so the search ends there; pairs that were swept further are measured again up to it.
3. When only one side has a hit, the other side goes on past half a turn, up to that hit from behind."""

from __future__ import annotations

import time

from jig.audit import parallel
from jig.audit.sweep import (
    BISECT_MM,
    MIN_TRAVEL_MM,
    PairEval,
    _golden_min,
    _missed,
    dof_by_label,
    near_ranges,
)

WAVE = 64  # sweeps started together while no clash is known; four times as many each time after
SIDES = (1, -1)


def look_task(ctx, task) -> dict:
    """Over [lo, hi]: where the pair can be near (within the sweep's window), where its surfaces can
    meet, and where they certainly overlap."""
    from jig.audit import reach

    label, a, b, lo, hi, thr = task
    ctx = ctx.for_pair(a, b)
    t = time.process_time()
    d = dof_by_label(ctx, label)
    ev = PairEval(ctx, d, a, b, window_mm=thr + ctx.opt.sweep_step_mm)
    near = near_ranges(ev, lo, hi)
    touch = reach.near_ranges(ctx, d, a, b, lo, hi, ctx.opt.contact_tol_mm, fine=True) if near else []
    certain = reach.clash_ranges(ctx, d, a, b, lo, hi) if touch else []
    return {"near": near, "touch": touch, "certain": certain, "cpu_s": time.process_time() - t}


def side_task(ctx, task) -> dict:
    """One side of a joint, [u0, u1] turned from the saved pose, for one pair: where its first clash
    starts, and how close it comes before that."""
    label, a, b, side, u0, u1, v, thr = task
    ctx = ctx.for_pair(a, b)
    t = time.process_time()
    s = _Side(ctx, dof_by_label(ctx, label), a, b, side, v, thr)
    try:
        hit = s.first_clash(u0, u1)
        closest = s.closest(u0, u1 if hit is None else hit[0])
    except Late:  # a worker is stopped from outside; here nothing else would end it before it is done
        return parallel.NotRun(deadline=True)
    return {"hit": hit, "closest": closest, "samples": s.samples, "evaluations": s.samples + s.ev.evals, "exact_evaluations": s.ev.exact_evals,
            "booleans": s.ev.booleans, "failed_booleans": s.ev.failed_booleans, "cpu_s": time.process_time() - t}


class _Side:
    """A pair as the joint turns to one side: u is how far, in degrees from the saved pose.

    The distance used is that of the parts' closed fine meshes, less how far those can stray: a lower
    bound, far cheaper than the exact distance, which is asked for where that bound comes to nothing.
    Parts without such meshes are measured exactly all the way."""

    def __init__(self, ctx, d, a: str, b: str, side: int, v: float, thr: float) -> None:
        import numpy as np

        from jig.audit import contact, shared

        self.ctx, self.d, self.a, self.b, self.side, self.v, self.thr = ctx, d, a, b, side, v, thr
        self.ev = PairEval(ctx, d, a, b, window_mm=thr + ctx.opt.sweep_step_mm)
        cids = [ctx.occ[o].component for o in (a, b)]
        A, B = [contact.closed_mesh(ctx, c) for c in cids]
        self.meshed = A is not None and B is not None
        if self.meshed:
            self.A, self.B = np.asarray(A), contact._world(np.asarray(B), self.ev.place_b)
            self.b_lo, self.b_hi = self.B.min(axis=1), self.B.max(axis=1)
        self.stray = shared.STRAY_MM * sum(not contact.mesh_only(ctx, c) for c in cids) if self.meshed else 0.0
        self.samples = 0
        self.cap = thr + ctx.opt.sweep_step_mm  # distances are told up to here: past the threshold, how far tells what else is clear
        self.known: dict[float, float] = {}  # u -> distance (self.cap: that far at least)

    def x(self, u: float) -> float:
        return self.d.saved + self.side * u

    def dist(self, u: float) -> float:
        """The meshes' distance at u, or the parts' own without meshes; at most self.cap."""
        if u not in self.known:
            stop_at = getattr(self.ctx, "stop_at", None)
            if stop_at is not None and time.perf_counter() >= stop_at:
                raise Late
            self.known[u] = min(self._mesh_dist(u) if self.meshed else self.ev.dist(self.x(u)).distance_mm, self.cap)
        return self.known[u]

    def _mesh_dist(self, u: float) -> float:
        from jig.audit import contact, trimesh

        self.samples += 1
        A = contact._world(self.A, self.ev.place_a(self.x(u)))
        w = self.cap
        B = self.B[(self.b_hi >= A.min(axis=(0, 1)) - w).all(axis=1) & (self.b_lo <= A.max(axis=(0, 1)) + w).all(axis=1)]
        if not len(B):
            return w
        A = A[(A.max(axis=1) >= B.min(axis=(0, 1)) - w).all(axis=1) & (A.min(axis=1) <= B.max(axis=(0, 1)) + w).all(axis=1)]
        q = trimesh.mesh_distance(A, B, w) if len(A) else None
        return w if q is None else q[0]

    def _near(self, u0: float, u1: float, window: float):
        """For each of reach.BINS steps of [u0, u1]: may the surfaces come within the window there?"""
        from jig.audit import reach

        lo, hi = sorted((self.x(u0), self.x(u1)))
        on = reach.near_steps(self.ctx, self.d, self.a, self.b, lo, hi, window, fine=True)
        return on if self.side > 0 else on[::-1]

    def first_clash(self, u0: float, u1: float) -> tuple[float, float] | None:
        """(last u found free, first u found overlapping), or None. The parts do not overlap at u0."""
        import numpy as np

        from jig.audit import reach

        if u1 <= u0:
            return None
        on = np.concatenate([[False], self._near(u0, u1, self.ctx.opt.contact_tol_mm), [False]])
        edge = np.nonzero(on[1:] != on[:-1])[0]
        ranges = [(u0 + (u1 - u0) * i / reach.BINS, u1 if j == reach.BINS else u0 + (u1 - u0) * j / reach.BINS)
                  for i, j in zip(edge[::2].tolist(), edge[1::2].tolist())]
        self.ev.thorough = self.ev.quick()
        touching: list[tuple[float, float, float]] = []
        hit = self._walk(ranges, touching)
        if not self.ev.thorough and _missed(self.ev, [(self.x(u), e, vol) for u, e, vol in touching], self.ctx.opt.volume_tol_mm3):
            self.ev.thorough, self.ev._overlap = True, None  # the boolean finds nothing where they do overlap
            hit = self._walk(ranges, [])
        return hit

    def _walk(self, ranges: list, touching: list) -> tuple[float, float] | None:
        """Conservative advancement through the ranges, up to the first overlap, as sweep._walk does it. Every round moves
        on by at least MIN_TRAVEL_MM of the fastest point, so it ends."""
        opt, ev = self.ctx.opt, self.ev
        vt, fine = opt.volume_tol_mm3, opt.sweep_step_mm / self.v
        for start, end in ranges:
            u = before = start
            while True:
                u = min(u, end)
                gap = self.dist(u) - self.stray
                vol = 0.0
                if gap > opt.contact_tol_mm:  # that far apart at least
                    step = gap / self.v
                else:
                    e = ev.dist(self.x(u)).distance_mm
                    if e <= 1e-7:
                        vol = ev.overlap(self.x(u))[0]
                    touching.append((u, e, vol))
                    step = fine if e <= opt.contact_tol_mm else max(min(e / self.v, fine), MIN_TRAVEL_MM / self.v)
                if vol > vt:
                    if u <= before:
                        return (u, u)
                    while u - before > BISECT_MM / self.v:
                        m = (before + u) / 2
                        if ev.overlap(self.x(m))[0] > vt:
                            u = m
                        else:
                            before = m
                    return (before, u)
                before = u
                if u >= end:
                    break
                u += step
        return None

    def closest(self, u0: float, u1: float) -> dict:
        """The closest approach over [u0, u1], where the parts do not overlap: an exact distance, true to within
        `to_within_mm` (they may come nearer by no more than that); or `at_least` the threshold, when nothing is nearer.
        The tolerance is half the sweep's step, as between the samples of a sweep that are a step apart, and twice
        `stray` where the search goes by the parts' meshes: the one found may be nearer on the meshes than it is, and
        another further. Where the first clash starts does not rest on this: _walk goes no further at a time than
        the parts are apart.

        The way is cut into steps. One is settled when the surfaces cannot come nearer in it than the nearest found
        so far (reach), or when a sample says so to within half a sweep's step: a distance changes by at most v per
        degree. The search begins a whole step past the threshold, so where nothing near it is found, nothing is
        nearer than the threshold. The steps are so narrow that a sample in the middle of one always settles that one,
        whatever it finds: every round settles a step, and there are at most as many samples as steps."""
        import numpy as np

        from jig.audit import reach

        slack = self.ctx.opt.sweep_step_mm / 2
        far = {"value": self.x(u0), "distance_mm": self.thr, "at_least": True, "point_a": None, "point_b": None}
        best, at = self.cap, None
        if u1 <= u0:
            best, at = self.dist(u0), u0
        else:
            wide = (u1 - u0) / reach.BINS / 2
            parts = max(1, int(np.ceil(self.v * wide / (0.9 * slack))))  # how many steps to one of reach's
            n = reach.BINS * parts
            half = (u1 - u0) / n / 2
            mid = u0 + (u1 - u0) * (np.arange(n) + 0.5) / n

            def near(window: float):
                return np.repeat(self._near(u0, u1, window), parts)

            def clear(u: float, q: float):
                return q - self.v * (np.abs(mid - u) + half)

            for u, q in self.known.items():  # what the walk measured
                if u0 <= u <= u1 and q < best:
                    best, at = q, u
            on, asked = near(best), best
            bound = np.full(n, -np.inf)
            for u, q in self.known.items():
                bound = np.maximum(bound, clear(u, q))
            for _ in range(n + 1):
                if asked - best > 0.02:
                    on &= near(max(best - 0.01 - self.stray, 0.0))
                    asked = best
                left = np.nonzero(on & (bound < best - slack))[0]
                if not len(left):
                    break
                gaps = np.nonzero(np.diff(left) > 1)[0]
                first, last = np.append(0, gaps + 1), np.append(gaps, len(left) - 1)  # of each stretch still open
                w = int(np.argmax(last - first))
                k = left[(first[w] + last[w] + 1) // 2]  # the middle of the longest
                u = float(mid[k])
                q = self.dist(u)
                if q < best:
                    best, at = q, u
                bound = np.maximum(bound, clear(u, q))
                if bound[k] < best - slack:  # cannot happen (see above): never go on asking the same
                    raise RuntimeError(f"the search for the closest approach did not settle an angle it had asked ({u:.4f} degrees turned)")
            else:
                raise RuntimeError("the search for the closest approach asked more angles than there are")
        if best >= self.thr + slack + self.stray:  # and nothing is nearer than best - slack, less what the meshes stray
            return far
        if u1 > u0:
            step = self.ctx.opt.sweep_step_mm / self.v
            for _ in range(20):  # from the best sample downhill: on with a wider bracket while its end is the lowest
                p, q = max(u0, at - step), min(u1, at + step)
                at, _ = _golden_min(self.dist, at, [(u,) for u in sorted({p, at, q})], u0, u1, self.ctx.opt.sweep_step_mm / self.v)
                if p + 0.01 * step < at < q - 0.01 * step or at - u0 < 0.01 * step or u1 - at < 0.01 * step:
                    break
                step *= 2
        e = self.ev.dist(self.x(at), exact=True)
        return {"value": self.x(at), "distance_mm": e.distance_mm, "to_within_mm": slack + 2 * self.stray, "point_a": e.point_a.tolist(), "point_b": e.point_b.tolist()}


class Late(Exception):
    """The audit's deadline came during a search that runs in the audit's own process."""


class Spend:
    """What is left of the motion check's CPU budget, over several rounds of tasks."""

    def __init__(self, ctx, progress) -> None:
        self.ctx, self.left, self.progress = ctx, parallel.sweep_budget(ctx), progress

    def run(self, fn: str, tasks: list, what: str) -> list:
        if not tasks:
            return []
        if self.left is not None and self.left <= 0:
            return [parallel.NotRun() for _ in tasks]
        out = parallel.run_capped(self.ctx, fn, tasks, parallel.sweep_cap(self.ctx), min_tasks=4, progress=self.progress(what), budget_cpu_s=self.left)
        if self.left is not None:
            self.left -= sum(r.seconds if isinstance(r, parallel.TimedOut) else r.get("cpu_s", 0.0) for r in out if not isinstance(r, parallel.NotRun))
        return out


def look(ctx, spend: Spend, tasks: list) -> dict:
    """(label, a, b) -> look_task's answer; a pair that could not be looked at may be near, and may
    clash, anywhere."""
    out = {}
    for t, r in zip(tasks, spend.run("jig.audit.firsthit.look_task", tasks, "all angles")):
        if isinstance(r, (parallel.TimedOut, parallel.NotRun)):
            r = {"near": [(t[3], t[4])], "touch": [(t[3], t[4])], "certain": [], "not_looked": True}
        out[t[:3]] = r
    return out


def _on_side(ranges, saved: float, side: int, u0: float, u1: float) -> list[tuple[float, float]]:
    """Joint ranges (over one turn) as distances turned from the saved pose to this side, within [u0, u1]."""
    out = []
    for x0, x1 in ranges:
        p, q = (x0 - saved, x1 - saved) if side > 0 else (saved - x1, saved - x0)
        for k in (-360.0, 0.0, 360.0):
            if q + k >= u0 and p + k <= u1:
                out.append((max(p + k, u0), min(q + k, u1)))
    return sorted(out)


def search(ctx, spend: Spend, d, pairs: list, looks: dict, known: dict, thr: float) -> dict:
    """The free range of an unlimited turn d and what is measured in it.

    pairs: (a, b, v); looks: look()'s answers; known: (a, b) -> the clash ranges of pairs already swept
    over the whole turn that also end the free range. Returns {"free": (lo, hi), "hits": {side: {"at",
    "parts", "certain"}}, "sweeps": {(a, b): [sweep results in the free range]}, "failed": {(a, b): TimedOut
    or NotRun}}."""
    hits: dict[int, dict] = {}
    sweeps: dict = {}
    failed: dict = {}
    reached = {}

    def on_side(side: int, u0: float, u1: float) -> None:
        first = []
        for a, b, v in pairs:
            near = _on_side(looks[d.label, a, b]["near"], d.saved, side, u0, u1)
            if near:
                first.append((near[0][0], a, b, v))
        first.sort()
        # the first clash known: (angle, parts, exact); on a tie, the parts that come first by name
        ends = [(r[0][0], ab, True) for ab, c in known.items() if (r := _on_side(c, d.saved, side, u0, u1))]
        ends += [(r[0][0], (a, b), False) for a, b, _v in pairs if (r := _on_side(looks[d.label, a, b]["certain"], d.saved, side, u0, u1))]
        best = min(ends, default=None)
        done: dict = {}
        wave, k = WAVE if best is None else len(first), 0
        while k < len(first) and first[k][0] <= (u1 if best is None else best[0]):
            cap = u1 if best is None else best[0]
            part = [f for f in first[k : k + max(wave, 1)] if f[0] <= cap]
            k += max(wave, 1)
            wave *= 4
            for (_u, a, b, v), r in zip(part, spend.run("jig.audit.firsthit.side_task", [(d.label, a, b, side, u0, cap, v, thr) for _u, a, b, v in part], "free range")):
                if isinstance(r, (parallel.TimedOut, parallel.NotRun)):
                    failed[a, b] = r
                    continue
                done[a, b] = (r, v)
                if r["hit"] and (best is None or (r["hit"][1], (a, b)) < best[:2] or (not best[2] and r["hit"][1] <= best[0])):
                    best = (r["hit"][1], (a, b), True)
        end = u1
        if best is not None:
            hits[side] = {"at": d.saved + side * best[0], "parts": list(best[1]), "certain": True, "exact": best[2]}
            # just before the hit: its edge was bisected to BISECT_MM of travel
            speed = max([v for _a, _b, v in pairs] + [1e-9])
            end = max(u0, best[0] - 2 * BISECT_MM / speed)
        reached[side] = end
        again = []
        for (a, b), (r, v) in done.items():
            if best is not None and (a, b) == best[1]:
                continue
            if r["hit"] or abs(r["closest"]["value"] - d.saved) > end:
                again.append((a, b, v))
            else:
                sweeps.setdefault((a, b), []).append(r)
        for (a, b, _v), r in zip(again, spend.run("jig.audit.firsthit.side_task", [(d.label, a, b, side, u0, end, v, thr) for a, b, v in again], "free range, again")):
            if isinstance(r, (parallel.TimedOut, parallel.NotRun)):
                failed[a, b] = r
            else:
                sweeps.setdefault((a, b), []).append(r)

    for side in SIDES:
        on_side(side, 0.0, 180.0)
    for side in SIDES:
        if side not in hits and -side in hits:
            on_side(side, 180.0, 360.0 - abs(hits[-side]["at"] - d.saved))
            break
    return {"free": (d.saved - reached[-1], d.saved + reached[1]), "hits": hits, "sweeps": sweeps, "failed": failed}


def merged(d, a: str, b: str, free: tuple[float, float], rs: list[dict], v: float, step: float, window_mm: float) -> dict:
    """One sweep result over the free range from those of its sides (none: never near in it)."""
    out = {"dof": d.label, "a": a, "b": b, "range": list(free), "speed_mm_per_unit": v, "step_touching": step / v, "clashes": [],
           "closest": min((r["closest"] for r in rs if r["closest"]), key=lambda c: c["distance_mm"], default=None)}
    if out["closest"] is None and not rs:
        out["closest"] = {"value": d.saved, "distance_mm": window_mm, "at_least": True, "point_a": None, "point_b": None}
    for k in ("samples", "evaluations", "exact_evaluations", "booleans", "failed_booleans"):
        out[k] = sum(r[k] for r in rs)
    return out


def beyond(d, free: tuple[float, float], ranges: list) -> list[list[float]]:
    """The parts of these joint ranges outside the free range, each from its first angle past it, to
    0.1 degree, with the first angle within half a turn of the saved pose."""
    lo, hi = free[1], free[0] + 360.0
    out = []
    for x0, x1 in ranges:
        for k in (-360.0, 0.0, 360.0):
            p, q = max(x0 + k, lo), min(x1 + k, hi)
            if q > p:
                w = 360.0 if p > d.saved + 180.0 else 0.0
                out.append([round(p - w, 1), round(q - w, 1)])
    return sorted(out)
