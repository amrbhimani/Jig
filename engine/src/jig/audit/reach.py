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


def direction(ctx, d, o: str) -> int:
    """+1 when raising the dof d turns (slides) part o about (along) its axis the right-handed way,
    -1 when it does the opposite, 0 when it moves some other way."""
    from jig.audit.sweep import motion_matrix
    from jig.snapshot import transforms as tf

    P = ctx.placement(o)
    lo, hi = ctx.snap.local_box(ctx.occ[o].component)
    corners = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    span = [x for x in (d.lo, d.hi) if x is not None and abs(x - d.saved) > 1e-6] or [d.saved + 90.0]
    steps = [x - d.saved for x in span] + [(span[0] - d.saved) * 0.37]

    def fits(sign: int) -> bool:
        for s in steps:
            if d.kind == "rotate":
                want = tf.rotation(d.axis, sign * s, d.origin)
            else:
                want = tf.translation(*(np.asarray(d.axis, dtype=float) / np.linalg.norm(d.axis) * sign * s))
            got = ctx.placement(o, motion_matrix(ctx, d, d.saved + s))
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


def _patches(ctx, o: str, d) -> np.ndarray:
    """(n, 6) boxes of the part's patches in the saved pose: for a turn (height, radius, angle), for a
    slide (u, v across the axis, position along it), each as low, high."""
    c = contact.chunks(ctx, ctx.occ[o].component)
    F, P = _frame(d.axis), ctx.placement(o)
    T = _split((contact._world(c["v"][c["t"]], P) - (d.origin if d.kind == "rotate" else 0.0)) @ F.T)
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


def patches(ctx, o: str, d) -> np.ndarray:
    kept = _kept(ctx)
    k = (o, d.label)
    if k not in kept:
        if len(kept) > 400:
            kept.clear()
        kept[k] = _patches(ctx, o, d)
    return kept[k]


def _kept(ctx) -> dict:
    if _KEPT[0] is not ctx.snap:
        _KEPT[:] = [ctx.snap, {}]
    return _KEPT[1]


def near_ranges(ctx, d, a: str, b: str, lo: float, hi: float, window_mm: float) -> list[tuple[float, float]]:
    """The parts of [lo, hi] in which the surfaces of a, moved by the dof d, may come within window_mm
    of those of b (which stays): sorted, apart from each other, never too few. Everywhere else they
    are farther apart than that."""
    everywhere = [(lo, hi)]
    way = _kept(ctx).get((a, d.label, "way"))
    if way is None:
        way = _kept(ctx)[a, d.label, "way"] = direction(ctx, d, a)
    if way == 0 or hi <= lo:
        return everywhere
    stray = contact.MESH_SAFETY * ctx.mesh_pad * sum(not contact.mesh_only(ctx, ctx.occ[o].component) for o in (a, b))
    w = window_mm + stray + ROUNDING_MM
    A, B = patches(ctx, a, d), patches(ctx, b, d)
    if not len(A) or not len(B):
        return everywhere  # nothing to tell from
    for _ in range(2):  # only patches that can meet the other part's extent across the motion
        A = A[_gap2(A, B[:, [0, 2]].min(0), B[:, [1, 3]].max(0)) <= w * w]
        if not len(A):
            return []
        B = B[_gap2(B, A[:, [0, 2]].min(0), A[:, [1, 3]].max(0)) <= w * w]
        if not len(B):
            return []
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
    on = np.concatenate([[False], np.cumsum(mark)[:BINS] > 0, [False]])
    edge = np.nonzero(on[1:] != on[:-1])[0]
    if way < 0:
        edge = BINS - edge[::-1]
    at = [hi if k == BINS else lo + (hi - lo) * k / BINS for k in edge.tolist()]
    return list(zip(at[::2], at[1::2]))


def _gap2(Q: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    g0 = np.maximum(0.0, np.maximum(Q[:, 0] - hi[0], lo[0] - Q[:, 1]))
    g1 = np.maximum(0.0, np.maximum(Q[:, 2] - hi[1], lo[1] - Q[:, 3]))
    return g0 * g0 + g1 * g1
