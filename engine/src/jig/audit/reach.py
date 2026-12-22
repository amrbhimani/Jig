"""At which values of a joint can a moving part come near a fixed one? All of them at once.

Turning a part about the joint's axis moves each of its points at a fixed height and radius: in
cylindrical coordinates about the axis the turn only adds to the angle. Two points at heights z, z'
and radii r, r' are at least sqrt((z - z')^2 + (r - r')^2) apart whatever their angles, and points
within w of each other differ in angle by at most asin(w / max(r, r')) (any angle, when neither
radius exceeds w). So a patch of the moving part can come within w of a patch of the fixed part only
if their heights and radii do, and only over one range of the joint (and its repeats, a turn apart):
the difference of their angles, widened by that angle at the larger of their least radii. The union
of these ranges over all pairs of patches holds every joint value at which the surfaces can be within
w of each other. A slide is the same with a shift along its axis, widened by w.

Patches are groups of PATCH nearby triangles of the coarse meshes that cover each part
(contact.covering_mesh), boxed in those coordinates; w is the caller's window plus how far both
meshes can stray from the surfaces. Which way, and about which axis, the part really moves is read
from its placements: a joint may move it by the inverse of its value (the part named first may be the
fixed one). Where they do not fit a turn or a slide about the joint's axis, the whole range is given."""

from __future__ import annotations

import numpy as np

from jig.audit import contact

PATCH = 8  # triangles per patch
SPLIT_MM = 6.0  # longer triangles are cut up first
MOST = 40_000  # and no more once there are this many
BINS = 3600  # the joint's range is marked in this many steps
BLOCK = 512  # patches of the moving part compared at a time
SAME_MM = 1e-4  # placements this close to the expected ones are a turn or slide about the axis
ROUNDING_MM = 1e-3  # allowed on the window for that and for rounding


def _frame(axis: np.ndarray) -> np.ndarray:
    z = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    x = np.cross(z, [1.0, 0.0, 0.0] if abs(z[0]) < 0.9 else [0.0, 1.0, 0.0])
    x /= np.linalg.norm(x)
    return np.array([x, np.cross(z, x), z])


def _wrap(a: np.ndarray) -> np.ndarray:
    return (a + np.pi) % (2 * np.pi) - np.pi


def _step(d) -> float:
    """A change of the dof's value that shows how it moves its part, and stays within its limits: towards the further
    one, at most 90 (a quarter turn, whose axis is plain to read)."""
    up = np.inf if d.hi is None else d.hi - d.saved
    down = np.inf if d.lo is None else d.saved - d.lo
    return float(min(up, 90.0) if up >= down else -min(down, 90.0))


def posed(ctx, d, o: str, base: dict):
    """The dof d as it is in the pose `base` (other joints set): its axis and origin, read from how part o
    moves with it there."""
    from dataclasses import replace

    from jig.audit.sweep import motion_matrix

    step = _step(d)
    M = ctx.placement(o, motion_matrix(ctx, d, d.saved + step, base)) @ np.linalg.inv(ctx.placement(o, motion_matrix(ctx, d, d.saved, base)))
    R, t = M[:3, :3], M[:3, 3]
    if d.kind != "rotate":
        return replace(d, axis=t / np.copysign(max(float(np.linalg.norm(t)), 1e-12), step))
    axis = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    axis /= np.copysign(max(float(np.linalg.norm(axis)), 1e-12), step)
    return replace(d, axis=axis, origin=np.linalg.lstsq(np.eye(3) - R, t, rcond=None)[0])


def direction(ctx, d, o: str, base: dict | None = None) -> int:
    """+1 when raising the dof d turns (slides) part o about (along) its axis the right-handed way,
    -1 when it does the opposite, 0 when it moves some other way. base: the other joints' values (d is
    then as posed() gives it)."""
    from jig.audit.sweep import motion_matrix
    from jig.snapshot import transforms as tf

    P = ctx.placement(o, motion_matrix(ctx, d, d.saved, base)) if base else ctx.placement(o)
    lo, hi = ctx.snap.local_box(ctx.occ[o].component)
    corners = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    span = [x for x in (d.lo, d.hi) if x is not None and abs(x - d.saved) > 1e-6] or [d.saved + _step(d)]
    steps = [x - d.saved for x in span] + [(span[0] - d.saved) * 0.37]

    def fits(sign: int) -> bool:
        for s in steps:
            if d.kind == "rotate":
                want = tf.rotation(d.axis, sign * s, d.origin)
            else:
                want = tf.translation(*(np.asarray(d.axis, dtype=float) / np.linalg.norm(d.axis) * sign * s))
            got = ctx.placement(o, motion_matrix(ctx, d, d.saved + s, base))
            if np.abs((got - want @ P) @ corners.T).max() > SAME_MM:
                return False
        return True

    return 1 if fits(1) else -1 if fits(-1) else 0


def _split(T: np.ndarray) -> np.ndarray:
    """The triangles with every edge at most SPLIT_MM long (or MOST of them), each cut in place at the
    middle of its longest edge (a large flat triangle would span a wide range of angles), in spatial
    order."""
    while len(T) < MOST:
        edge = np.linalg.norm(np.roll(T, -1, axis=1) - T, axis=2)  # of corner k to k + 1
        k = edge.argmax(axis=1)
        cut = edge[np.arange(len(T)), k] > SPLIT_MM
        if not cut.any():
            break
        n = np.arange(len(T))
        p, q, r = T[n, k], T[n, (k + 1) % 3], T[n, (k + 2) % 3]
        m = (p + q) / 2
        out = np.repeat(T, 1 + cut, axis=0)
        at = np.cumsum(1 + cut) - (1 + cut)
        out[at[cut]] = np.stack([p, m, r], axis=1)[cut]
        out[at[cut] + 1] = np.stack([m, q, r], axis=1)[cut]
        T = out
    c = T.mean(axis=1)  # neighbours in the list must be neighbours in space, for tight patches
    lo, hi = c.min(axis=0), c.max(axis=0)
    return T[np.argsort(contact._morton(((c - lo) / max(float((hi - lo).max()), 1e-9) * 1023).astype(np.int64)), kind="stable")]


def _pieces(ctx, cid: str, fine: bool) -> np.ndarray:
    """The part's triangles, long ones cut up, in its own frame."""
    kept = _kept(ctx)
    k = (cid, fine, "pieces")
    if k not in kept:
        if fine:
            T = np.asarray(contact.closed_mesh(ctx, cid))
        else:
            c = contact.chunks(ctx, cid)
            T = c["v"][c["t"]]
        kept[k] = _split(T)
    return kept[k]


def _patches(ctx, o: str, d, fine: bool = False, base: dict | None = None) -> np.ndarray:
    """(n, 6) boxes of the part's patches (of its coarse mesh, or its closed fine one) in the saved pose: for a turn (height, radius, angle), for a
    slide (u, v across the axis, position along it), each as low, high."""
    from jig.audit.sweep import motion_matrix

    P = ctx.placement(o, motion_matrix(ctx, d, d.saved, base)) if base else ctx.placement(o)
    T = (contact._world(_pieces(ctx, ctx.occ[o].component, fine), P) - (d.origin if d.kind == "rotate" else 0.0)) @ _frame(d.axis).T
    first = np.arange(0, len(T), PATCH)
    low, high = lambda q: np.minimum.reduceat(q, first), lambda q: np.maximum.reduceat(q, first)
    if d.kind != "rotate":
        return np.stack([f(g) for k in range(3) for f, g in ((low, T[:, :, k].min(1)), (high, T[:, :, k].max(1)))], axis=1)
    p, q = T[:, :, :2], np.roll(T[:, :, :2], -1, axis=1)
    e = q - p
    t = np.clip(-(p * e).sum(2) / np.maximum((e * e).sum(2), 1e-30), 0.0, 1.0)
    r_min = np.linalg.norm(p + t[..., None] * e, axis=2).min(1)  # nearest point of the outline to the axis
    turn = p[..., 0] * q[..., 1] - p[..., 1] * q[..., 0]
    r_min[(turn >= 0).all(1) | (turn <= 0).all(1)] = 0.0  # the axis may pass through the triangle
    ang = np.arctan2(p[..., 1], p[..., 0])
    rel = _wrap(ang - ang[:, :1])
    a_lo, a_hi = ang[:, 0] + rel.min(1), ang[:, 0] + rel.max(1)
    # angles of a patch side by side: each triangle's, turned to within half a turn of the first's
    shift = _wrap(a_lo - np.repeat(a_lo[first], np.diff(np.append(first, len(T))))) + np.repeat(a_lo[first], np.diff(np.append(first, len(T)))) - a_lo
    out = np.stack([low(T[:, :, 2].min(1)), high(T[:, :, 2].max(1)), low(r_min), high(np.linalg.norm(p, axis=2).max(1)),
                    low(a_lo + shift), high(a_hi + shift)], axis=1)
    every = high((r_min <= 1e-6) | (a_hi - a_lo >= np.pi)) | (out[:, 5] - out[:, 4] >= 2 * np.pi)
    out[every, 4:] = (0.0, 2 * np.pi)
    return out


_KEPT: list = [None, {}]  # the snapshot, and (part, joint) -> its patches and direction; one part meets many others in turn


def patches(ctx, o: str, d, fine: bool = False) -> np.ndarray:
    kept = _kept(ctx)
    k = (o, d.label, fine, ctx.placement(o).tobytes())  # a Ctx may be a view with a part moved a little
    if k not in kept:
        if len(kept) > 400:
            kept.clear()
        kept[k] = _patches(ctx, o, d, fine)
    return kept[k]


def direction_of(ctx, d, o: str) -> int:
    way = _kept(ctx).get((o, d.label, "way"))
    if way is None:
        way = _kept(ctx)[o, d.label, "way"] = direction(ctx, d, o)
    return way


def _kept(ctx) -> dict:
    if _KEPT[0] is not ctx.snap:
        _KEPT[:] = [ctx.snap, {}]
    return _KEPT[1]


def near_ranges(ctx, d, a: str, b: str, lo: float, hi: float, window_mm: float, fine: bool = False,
                base: dict | None = None) -> list[tuple[float, float]]:
    """The parts of [lo, hi] in which the surfaces of a, moved by the dof d, may come within window_mm
    of those of b (which stays): sorted, apart from each other, never too few. Everywhere else they
    are farther apart than that. With `fine` the parts' closed fine meshes are compared, where both have
    one: narrower ranges for more work."""
    on = np.concatenate([[False], near_steps(ctx, d, a, b, lo, hi, window_mm, fine, base), [False]])
    edge = np.nonzero(on[1:] != on[:-1])[0]
    at = [hi if k == BINS else lo + (hi - lo) * k / BINS for k in edge.tolist()]
    return list(zip(at[::2], at[1::2]))


def near_steps(ctx, d, a: str, b: str, lo: float, hi: float, window_mm: float, fine: bool = False, base: dict | None = None) -> np.ndarray:
    """near_ranges as a flag for each of BINS equal steps of [lo, hi]. base: the other joints' values, when
    not those of the saved pose."""
    from jig.audit import shared

    everywhere, nowhere = np.ones(BINS, dtype=bool), np.zeros(BINS, dtype=bool)
    if base:
        d = posed(ctx, d, a, base)
        way = direction(ctx, d, a, base)
    else:
        way = direction_of(ctx, d, a)
    if way == 0 or hi <= lo:
        return everywhere
    fine = fine and all(contact.closed_mesh(ctx, ctx.occ[o].component) is not None for o in (a, b))
    stray = (shared.STRAY_MM if fine else contact.MESH_SAFETY * ctx.mesh_pad) * sum(not contact.mesh_only(ctx, ctx.occ[o].component) for o in (a, b))
    w = window_mm + stray + ROUNDING_MM
    A, B = (_patches(ctx, o, d, fine, base) if base else patches(ctx, o, d, fine) for o in (a, b))
    if not len(A) or not len(B):
        return everywhere  # nothing to tell from
    for _ in range(2):  # only patches that can meet the other part's extent across the motion
        A = A[_gap2(A, B[:, [0, 2]].min(0), B[:, [1, 3]].max(0)) <= w * w]
        if not len(A):
            return nowhere
        B = B[_gap2(B, A[:, [0, 2]].min(0), A[:, [1, 3]].max(0)) <= w * w]
        if not len(B):
            return nowhere
    turn = d.kind == "rotate"
    unit = np.pi / 180.0 if turn else 1.0
    # the motion u about (along) the axis, right-handed, from the saved pose; over [lo, hi] it covers
    u0, u1 = sorted((way * (lo - d.saved) * unit, way * (hi - d.saved) * unit))
    size = (u1 - u0) / BINS
    mark = np.zeros(BINS + 1, dtype=np.int64)
    for s in range(0, len(A), BLOCK):
        q = A[s : s + BLOCK, None]
        g0 = np.maximum(0.0, np.maximum(q[..., 0] - B[None, :, 1], B[None, :, 0] - q[..., 1]))
        g1 = np.maximum(0.0, np.maximum(q[..., 2] - B[None, :, 3], B[None, :, 2] - q[..., 3]))
        i, j = np.nonzero(g0 * g0 + g1 * g1 <= w * w)
        if not len(i):
            continue
        i += s
        if turn:
            r = np.maximum(A[i, 2], B[j, 2])
            slack = np.where(r > w, np.arcsin(np.minimum(1.0, w / np.maximum(r, 1e-9))), np.pi)
        else:
            slack = w
        first, last = B[j, 4] - A[i, 5] - slack - u0, B[j, 5] - A[i, 4] + slack - u0
        if turn:  # every turn of it that meets the range
            if (last - first >= 2 * np.pi).any():
                return everywhere
            first, last = first % (2 * np.pi), first % (2 * np.pi) + (last - first)
            turns = 2 * np.pi * np.arange(-1, int((u1 - u0) / (2 * np.pi)) + 1)
            first, last = (first[:, None] + turns).ravel(), (last[:, None] + turns).ravel()
        k0, k1 = np.floor(first / size) - 1, np.ceil(last / size) + 1
        on = (k1 > 0) & (k0 < BINS)
        mark += np.bincount(np.clip(k0[on], 0, BINS).astype(np.int64), minlength=BINS + 1)
        mark -= np.bincount(np.clip(k1[on], 0, BINS).astype(np.int64), minlength=BINS + 1)
    on = np.cumsum(mark)[:BINS] > 0
    return on[::-1] if way < 0 else on


def _gap2(Q: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    g0 = np.maximum(0.0, np.maximum(Q[:, 0] - hi[0], lo[0] - Q[:, 1]))
    g1 = np.maximum(0.0, np.maximum(Q[:, 2] - hi[1], lo[1] - Q[:, 3]))
    return g0 * g0 + g1 * g1


POINTS = 160  # points of the moving part followed through the fixed one
DEEP_MM = 0.15  # how far inside the moving part they are taken
ARC_MM = 1.0  # a followed point is checked this often along its path (as finely as a clash is sampled)


def clash_ranges(ctx, d, a: str, b: str, lo: float, hi: float) -> list[tuple[float, float]]:
    """Parts of [lo, hi] in which a, moved by the dof d from the saved pose, certainly overlaps b:
    some point deeper inside a than its closed mesh can stray is as deep inside b's. Found by
    following points of a: each runs on a circle about the axis (or a line along it), and it is
    inside b between the triangles of b its path crosses. Not every clash is in them (none is when a
    part has no closed mesh), and a clash may start a little before its range and end after it."""
    from jig.audit import meshsolid, shared
    from jig.audit.trimesh import near_points

    way = direction_of(ctx, d, a)
    if way == 0:
        return []
    A, B = contact.closed_mesh(ctx, ctx.occ[a].component), contact.closed_mesh(ctx, ctx.occ[b].component)
    if A is None or B is None:
        return []
    dev = shared.STRAY_MM
    F, org = _frame(d.axis), d.origin if d.kind == "rotate" else np.zeros(3)
    A, B = (contact._world(np.asarray(A), ctx.placement(a)) - org) @ F.T, (contact._world(np.asarray(B), ctx.placement(b)) - org) @ F.T
    n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0])
    ln = np.linalg.norm(n, axis=1)
    pick = np.nonzero(ln > 1e-9)[0]
    # points spread over the surface by area, drawn inward
    at = np.searchsorted(np.cumsum(ln[pick]), (np.arange(4 * POINTS) + 0.5) / (4 * POINTS) * ln[pick].sum())
    pick = pick[np.minimum(at, len(pick) - 1)]
    k = np.arange(len(pick))
    u, w = np.sqrt((k + 0.5) * 0.7548776662466927 % 1.0), (k + 0.5) * 0.5698402909980532 % 1.0  # evenly spread, the same every time
    at = np.stack([1.0 - u, u * (1.0 - w), u * w], axis=1)
    p = (A[pick] * at[:, :, None]).sum(axis=1) - n[pick] / ln[pick, None] * DEEP_MM
    zr = lambda q: np.stack([q[..., 2], np.linalg.norm(q[..., :2], axis=-1)], axis=-1) if d.kind == "rotate" else q[..., :2]
    lo2, hi2 = zr(B).min(axis=(0, 1)), zr(B).max(axis=(0, 1))
    p = p[np.all((zr(p) >= [lo2[0], 0.0 if d.kind == "rotate" else lo2[1]]) & (zr(p) <= hi2), axis=1)]
    p = p[meshsolid.points_inside(p, A)]
    p = p[~near_points(p, A, dev)][:: max(1, len(p) // POINTS)]
    if not len(p):
        return []
    turn = d.kind == "rotate"
    unit = np.pi / 180.0 if turn else 1.0
    s0, s1 = sorted((way * (lo - d.saved) * unit, way * (hi - d.saved) * unit))
    nb = np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0])
    cb = (nb * B[:, 0]).sum(1)
    box = np.stack([zr(B).min(1), zr(B).max(1)])
    rows, where = [], []  # crossings: the point, the joint value (radians or mm from the saved pose)
    for k, q in enumerate(p):
        if turn:
            r, z, own = np.hypot(q[0], q[1]), q[2], np.arctan2(q[1], q[0])
            m = np.nonzero((box[0, :, 0] <= z) & (box[1, :, 0] >= z) & (box[1, :, 1] >= r))[0]
            flat = np.hypot(nb[m, 0], nb[m, 1])
            c = (cb[m] - nb[m, 2] * z) / np.maximum(r * flat, 1e-30)
            ok = (np.abs(c) <= 1.0) & (flat > 1e-12)
            m, c = m[ok], c[ok]
            mid, half = np.arctan2(nb[m, 1], nb[m, 0]), np.arccos(c)
            ang, m = np.concatenate([mid - half, mid + half]), np.concatenate([m, m])
            x = np.stack([r * np.cos(ang), r * np.sin(ang), np.full(len(ang), z)], axis=1)
            turns = np.arange(int((s1 - s0) / (2 * np.pi)) + 1)
            val = (s0 + (ang - own - s0) % (2 * np.pi) + 2 * np.pi * turns[:, None]).ravel()
            x, m = np.tile(x, (len(turns), 1)), np.tile(m, len(turns))
        else:
            m = np.nonzero(np.all((box[0] <= q[:2]) & (box[1] >= q[:2]), axis=1) & (np.abs(nb[:, 2]) > 1e-12))[0]
            h = (cb[m] - nb[m, 0] * q[0] - nb[m, 1] * q[1]) / nb[m, 2]
            x, val = np.stack([np.full(len(m), q[0]), np.full(len(m), q[1]), h], axis=1), h - q[2]
        if not len(m):
            continue
        inside = np.ones(len(m), dtype=bool)
        for e in range(3):
            u, w = B[m, e], B[m, (e + 1) % 3]
            inside &= (np.cross(w - u, x - u) * nb[m]).sum(1) >= -1e-9 * (nb[m] ** 2).sum(1)
        val = np.sort(val[inside & (val > s0) & (val < s1)])
        rows.append(np.full(len(val) + 1, k))
        where.append(np.stack([np.append(s0, val), np.append(val, s1)], axis=1))
    if not rows:
        return []
    k, span = np.concatenate(rows), np.concatenate(where)

    def moved(k, s):
        q = p[k]
        if not turn:
            return q + np.stack([np.zeros(len(s)), np.zeros(len(s)), s], axis=1)
        c, t = np.cos(s), np.sin(s)
        return np.stack([c * q[:, 0] - t * q[:, 1], t * q[:, 0] + c * q[:, 1], q[:, 2]], axis=1)

    ok = meshsolid.points_inside(moved(k, span.mean(axis=1)), B)
    k, span = k[ok], span[ok]
    if not len(k):
        return []
    # along each stretch inside b, the runs of checks that are deep enough
    speed = np.hypot(p[k, 0], p[k, 1]) if turn else np.ones(len(k))
    count = np.minimum(np.ceil((span[:, 1] - span[:, 0]) * speed / ARC_MM).astype(np.int64) + 1, 720) + 1
    row = np.repeat(np.arange(len(k)), count)
    frac = (np.arange(len(row)) - np.repeat(np.cumsum(count) - count, count)) / np.repeat(count - 1, count)
    s = span[row, 0] + frac * (span[row, 1] - span[row, 0])
    deep = ~near_points(moved(k[row], s), B, dev)
    pair = deep[1:] & deep[:-1] & (row[1:] == row[:-1])
    first, last = s[:-1][pair], s[1:][pair]
    if not len(first):
        return []
    order = np.argsort(first, kind="stable")
    out: list[list[float]] = []
    for x0, x1 in zip(first[order].tolist(), last[order].tolist()):
        if out and x0 <= out[-1][1] + 1e-12:
            out[-1][1] = max(out[-1][1], x1)
        else:
            out.append([x0, x1])
    return sorted(tuple(sorted((d.saved + way * x0 / unit, d.saved + way * x1 / unit))) for x0, x1 in out)
