"""Triangle-mesh distance in numpy, for parts whose geometry is a mesh (mesh-only parts).

The distance between two triangles is the smallest of: each vertex of one to the other triangle,
each edge of one to each edge of the other, and zero when an edge of one crosses the other. Over
two meshes, only triangle pairs whose boxes are within the window are measured (sweep and prune
along x)."""

from __future__ import annotations

import numpy as np

_EPS = 1e-12


def point_triangle(p: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Closest points on triangles t (n,3,3) to points p (n,3), and their distances (Ericson,
    Real-Time Collision Detection 5.1.5, vectorized)."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va = d3 * d6 - d5 * d4
    vb = d5 * d2 - d1 * d6
    vc = d1 * d4 - d3 * d2
    out = np.empty_like(p)
    done = np.zeros(len(p), dtype=bool)

    def put(mask, val):
        m = mask & ~done
        out[m] = val[m] if val.ndim == 2 else val
        done[:] |= m

    put((d1 <= 0) & (d2 <= 0), a)
    put((d3 >= 0) & (d4 <= d3), b)
    v = np.where(np.abs(d1 - d3) > _EPS, d1 / np.where(np.abs(d1 - d3) > _EPS, d1 - d3, 1.0), 0.0)
    put((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + v[:, None] * ab)
    put((d6 >= 0) & (d5 <= d6), c)
    w = np.where(np.abs(d2 - d6) > _EPS, d2 / np.where(np.abs(d2 - d6) > _EPS, d2 - d6, 1.0), 0.0)
    put((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + w[:, None] * ac)
    den = (d4 - d3) + (d5 - d6)
    w2 = np.where(np.abs(den) > _EPS, (d4 - d3) / np.where(np.abs(den) > _EPS, den, 1.0), 0.0)
    put((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), b + w2[:, None] * (c - b))
    s = va + vb + vc
    s = np.where(np.abs(s) > _EPS, s, 1.0)
    inside = a + (vb / s)[:, None] * ab + (vc / s)[:, None] * ac
    put(np.ones(len(p), dtype=bool), inside)
    return out, np.linalg.norm(out - p, axis=1)


def segment_segment(p1, q1, p2, q2) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Closest points of segments p1q1 and p2q2 (n,3 each), and their distances (Ericson 5.1.9)."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = (d1 * d1).sum(1), (d2 * d2).sum(1), (d2 * r).sum(1)
    c, b = (d1 * r).sum(1), (d1 * d2).sum(1)
    denom = a * e - b * b
    s = np.where(denom > _EPS, np.clip((b * f - c * e) / np.where(denom > _EPS, denom, 1.0), 0, 1), 0.0)
    t = np.where(e > _EPS, (b * s + f) / np.where(e > _EPS, e, 1.0), 0.0)
    lo, hi = t < 0, t > 1
    t = np.clip(t, 0, 1)
    s = np.where(lo, np.clip(-c / np.where(a > _EPS, a, 1.0), 0, 1), s)
    s = np.where(hi, np.clip((b - c) / np.where(a > _EPS, a, 1.0), 0, 1), s)
    c1, c2 = p1 + s[:, None] * d1, p2 + t[:, None] * d2
    return c1, c2, np.linalg.norm(c1 - c2, axis=1)


def segment_crosses(p, q, t) -> tuple[np.ndarray, np.ndarray]:
    """Does segment pq cross triangle t (Moller-Trumbore)? (mask, crossing point)."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = q - p
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    det = (e1 * h).sum(1)
    ok = np.abs(det) > _EPS
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = p - a
    u = inv * (s * h).sum(1)
    qv = np.cross(s, e1)
    v = inv * (d * qv).sum(1)
    w = inv * (e2 * qv).sum(1)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (w >= 0) & (w <= 1)
    return hit, p + w[:, None] * d


def triangle_pairs(A: np.ndarray, B: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Distance of each triangle pair A[k], B[k] (n,3,3), with the closest points."""
    best = np.full(len(A), np.inf)
    pa = np.zeros((len(A), 3))
    pb = np.zeros((len(A), 3))

    def take(d, x, y):
        m = d < best
        best[m] = d[m]
        pa[m] = x[m]
        pb[m] = y[m]

    for k in range(3):
        q, d = point_triangle(A[:, k], B)
        take(d, A[:, k], q)
        q, d = point_triangle(B[:, k], A)
        take(d, q, B[:, k])
    for i in range(3):
        for j in range(3):
            x, y, d = segment_segment(A[:, i], A[:, (i + 1) % 3], B[:, j], B[:, (j + 1) % 3])
            take(d, x, y)
    for k in range(3):
        hit, x = segment_crosses(A[:, k], A[:, (k + 1) % 3], B)
        take(np.where(hit, 0.0, np.inf), x, x)
        hit, x = segment_crosses(B[:, k], B[:, (k + 1) % 3], A)
        take(np.where(hit, 0.0, np.inf), x, x)
    return best, pa, pb


LEAF = 8  # triangles per leaf of the box trees


def _tree(lo: np.ndarray, hi: np.ndarray):
    """An implicit box tree over boxes: Z-order of their centres, leaves of LEAF consecutive boxes,
    each level's node k the union of nodes 2k and 2k+1 of the level below. Returns the order and
    the levels' (lo, hi), leaves first."""
    c = (lo + hi) / 2
    a, b = c.min(axis=0), c.max(axis=0)
    q = ((c - a) / max(float((b - a).max()), 1e-12) * 1023).astype(np.int64)
    key = np.zeros(len(q), dtype=np.int64)
    for bit in range(10):
        for axis in range(3):
            key |= ((q[:, axis] >> bit) & 1) << (3 * bit + axis)
    order = np.argsort(key, kind="stable")
    lo_s, hi_s = lo[order], hi[order]
    idx = np.arange(0, len(order), LEAF)
    levels = [(np.minimum.reduceat(lo_s, idx, axis=0), np.maximum.reduceat(hi_s, idx, axis=0))]
    while len(levels[-1][0]) > 1:
        l_, h_ = levels[-1]
        idx = np.arange(0, len(l_), 2)
        levels.append((np.minimum.reduceat(l_, idx, axis=0), np.maximum.reduceat(h_, idx, axis=0)))
    return order, levels


def _near(l1, h1, l2, h2, i, j, window):
    g = np.maximum(np.maximum(l1[i] - h2[j], l2[j] - h1[i]), 0.0)
    return (g * g).sum(1) <= window * window


def _far(l1, h1, l2, h2, i, j) -> float:
    """The smallest, over the pairs (i, j), of the largest distance between two points of the two
    boxes: some point of each pair's contents lies within it, so the closest pair is no further."""
    f = np.maximum(h1[i] - l2[j], h2[j] - l1[i])
    return float(np.sqrt((f * f).sum(1).min()))


def _candidates(A: np.ndarray, B: np.ndarray, window: float, shrink: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Index pairs whose triangle boxes are within `window`, by walking the two box trees together
    (vectorized level by level). With shrink, the window also narrows at each level to the closest
    pair's upper bound (_far): what is left holds the closest triangle pair (branch and bound)."""
    if not len(A) or not len(B):
        return np.zeros(0, int), np.zeros(0, int)
    la, ha = A.min(axis=1), A.max(axis=1)
    lb, hb = B.min(axis=1), B.max(axis=1)
    oa, LA = _tree(la, ha)
    ob, LB = _tree(lb, hb)
    ka, kb = len(LA) - 1, len(LB) - 1
    i = np.zeros(1, dtype=np.int64)
    j = np.zeros(1, dtype=np.int64)
    if not _near(*LA[ka], *LB[kb], i, j, window)[0]:
        return np.zeros(0, int), np.zeros(0, int)
    while ka > 0 or kb > 0:
        if ka > 0 and (ka >= kb or kb == 0):
            ka -= 1
            n = len(LA[ka][0])
            i = np.concatenate([2 * i, 2 * i + 1])
            j = np.concatenate([j, j])
            ok = i < n
        else:
            kb -= 1
            n = len(LB[kb][0])
            j = np.concatenate([2 * j, 2 * j + 1])
            i = np.concatenate([i, i])
            ok = j < n
        i, j = i[ok], j[ok]
        k = _near(*LA[ka], *LB[kb], i, j, window)
        i, j = i[k], j[k]
        if not len(i):
            return np.zeros(0, int), np.zeros(0, int)
        if shrink:
            window = min(window, _far(*LA[ka], *LB[kb], i, j))
            k = _near(*LA[ka], *LB[kb], i, j, window)
            i, j = i[k], j[k]
    # leaf pairs to triangle pairs (positions in the sorted orders)
    off = np.arange(LEAF)
    ti = (i[:, None, None] * LEAF + off[None, :, None]).repeat(LEAF, axis=2).reshape(-1)
    tj = (j[:, None, None] * LEAF + off[None, None, :]).repeat(LEAF, axis=1).reshape(-1)
    ok = (ti < len(oa)) & (tj < len(ob))
    ti, tj = oa[ti[ok]], ob[tj[ok]]
    k = _near(la, ha, lb, hb, ti, tj, window)
    ti, tj = ti[k], tj[k]
    if shrink and len(ti):
        window = min(window, _far(la, ha, lb, hb, ti, tj))
        k = _near(la, ha, lb, hb, ti, tj, window)
        ti, tj = ti[k], tj[k]
    return ti, tj


def mesh_distance(A: np.ndarray, B: np.ndarray, window: float = np.inf, batch: int = 200_000):
    """(distance, point on A, point on B) of two triangle soups (n,3,3) when they come within
    `window` (by default, whatever their distance), else None."""
    ia, jb = _candidates(A, B, window, shrink=True)
    if not len(ia):
        return None
    best = (np.inf, None, None)
    for s in range(0, len(ia), batch):
        d, pa, pb = triangle_pairs(A[ia[s : s + batch]], B[jb[s : s + batch]])
        k = int(np.argmin(d))
        if d[k] < best[0]:
            best = (float(d[k]), pa[k], pb[k])
        if best[0] == 0.0:
            break
    return best if best[0] <= window else None


def point_inside(p: np.ndarray, T: np.ndarray) -> bool:
    """Is point p inside the closed triangle mesh T (n,3,3)? Ray parity, along a fixed direction
    that no axis-aligned face is parallel to."""
    d = np.array([0.5773, 0.5774, 0.5775])
    far = p + d * 1e6
    hit, _ = segment_crosses(np.broadcast_to(p, (len(T), 3)), np.broadcast_to(far, (len(T), 3)), T)
    return bool(int(hit.sum()) % 2 == 1)


def pair_distances(A: np.ndarray, B: np.ndarray, window: float, batch: int = 200_000):
    """Every triangle pair (i into A, j into B) whose boxes are within `window`, with its distance
    and closest points."""
    ia, jb = _candidates(A, B, window)
    d = np.empty(len(ia))
    pa = np.empty((len(ia), 3))
    pb = np.empty((len(ia), 3))
    for s in range(0, len(ia), batch):
        d[s : s + batch], pa[s : s + batch], pb[s : s + batch] = triangle_pairs(A[ia[s : s + batch]], B[jb[s : s + batch]])
    return ia, jb, d, pa, pb
