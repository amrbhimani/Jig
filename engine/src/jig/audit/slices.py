"""Two joints moved together: over which of their values can two parts come near each other?

One joint is cut into slabs. In a slab it is held at its middle value, and jig.audit.reach gives every
value of the other joint at which the parts can be within a window there, at once. Anywhere else in
the slab the first joint has moved by at most half its width h, so no point has moved by more than
v h (v: the most a point moves per unit of that joint). With the window widened by v h, an empty answer
shows that the parts stay farther apart than the window in the whole slab, for every value of the
other joint. A slab that is not empty is halved, down to THIN_MM of travel; what is left then still has to be
searched."""

from __future__ import annotations

THIN_MM = 2.0


def left(ctx, d1, d2, a: str, b: str, v1: float, v2: float, r1, r2, window_mm: float, most: int | None = None) -> list[tuple]:
    """Rectangles ((lo1, hi1), (lo2, hi2)) of the two joints' values that hold every pose in which the
    surfaces of a and b come within window_mm (or one part lies inside the other); none: they never do.
    Stops as soon as `most` are found (then the list only says that it is not empty)."""
    swap = v1 * (r1[1] - r1[0]) < v2 * (r2[1] - r2[0])  # the joint with less travel is cut
    whole, cut, vc, rw, rc = (d2, d1, v1, r2, r1) if swap else (d1, d2, v2, r1, r2)
    m, f = (a, b) if a in set(ctx.moved_by(whole.joint)) else (b, a)
    out = []
    n = 8
    w = (rc[1] - rc[0]) / n
    todo = [(rc[0] + k * w, rc[0] + (k + 1) * w) for k in range(n)][::-1]
    while todo:
        lo, hi = todo.pop()
        near = _near(ctx, whole, cut, m, f, rw, (lo + hi) / 2, window_mm + vc * (hi - lo) / 2, vc * (hi - lo) <= THIN_MM)
        if not near:
            continue
        if vc * (hi - lo) > THIN_MM:
            mid = (lo + hi) / 2
            todo += [(mid, hi), (lo, mid)]
            continue
        out += [((lo, hi), x) if swap else (x, (lo, hi)) for x in near]
        if most is not None and len(out) >= most:
            break
    return out


def _near(ctx, whole, cut, m: str, f: str, rng, at: float, window_mm: float, last: bool) -> list[tuple[float, float]]:
    """Values of the joint `whole` at which part m can come within the window of f, with `cut` at `at`."""
    from jig.audit import contact, reach
    from jig.audit.sweep import motion_matrix

    base = motion_matrix(ctx, cut, at)
    ranges = reach.near_ranges(ctx, whole, m, f, *rng, window_mm, base=base)
    if ranges and last:  # before it is left to the search: with the fine meshes
        ranges = reach.near_ranges(ctx, whole, m, f, *rng, window_mm, fine=True, base=base)
    ends = [rng[0]] + [x for r in ranges for x in r] + [rng[1]]
    for lo, hi in zip(ends[::2], ends[1::2]):  # no surface meets another in a gap: one value tells for all of it
        if hi > lo:
            pl = ctx.placements_for([m, f], motion_matrix(ctx, whole, (lo + hi) / 2, base))
            if contact._inside(ctx, m, f, pl[m], pl[f]) is not None:
                return [tuple(rng)]
    return ranges
