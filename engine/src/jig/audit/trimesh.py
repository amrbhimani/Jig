"""Triangle-mesh distance in numpy, for parts whose geometry is a mesh (mesh-only parts).

The distance between two triangles is the smallest of: each vertex of one to the other triangle,
each edge of one to each edge of the other, and zero when an edge of one crosses the other. Over
two meshes, only triangle pairs whose boxes are within the window are measured, a bounded number at a
time (_Search)."""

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


def closed(T: np.ndarray, tol_mm: float = 1e-4) -> bool:
    """Is the triangle soup T (n,3,3) a closed surface that faces one way: every edge run as often in
    one direction as in the other? Corners within tol_mm (on its grid) are one point."""
    return bool(len(T)) and not open_triangles(T, tol_mm).any()


def open_triangles(T: np.ndarray, tol_mm: float = 1e-4) -> np.ndarray:
    """Which triangles of the soup T (n,3,3) have an edge that is not run as often in one direction
    as in the other (closed)?"""
    if not len(T):
        return np.zeros(0, dtype=bool)
    _, inv = np.unique(np.round(T.reshape(-1, 3) / tol_mm).astype(np.int64), axis=0, return_inverse=True)
    t = inv.reshape(-1, 3)
    n = int(t.max()) + 1
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    own = np.tile(np.arange(len(t)), 3)
    real = e[:, 0] != e[:, 1]
    e, own = e[real], own[real]
    lo, hi = e.min(axis=1), e.max(axis=1)
    _, k = np.unique(lo * n + hi, return_inverse=True)
    k = k.reshape(-1)
    bad = np.bincount(k, weights=np.where(e[:, 0] < e[:, 1], 1.0, -1.0)) != 0
    out = np.zeros(len(t), dtype=bool)
    out[own[bad[k]]] = True
    return out


def separated(A: np.ndarray, B: np.ndarray, window: float) -> np.ndarray:
    """Mask of the triangle pairs A[k], B[k] (n,3,3) shown to be more than `window` apart by their
    extents along the two normals and the six in-plane edge normals: the gap between two extents along
    a unit direction is never more than the distance. Much cheaper than triangle_pairs, and most
    pairs whose boxes are near are ruled out by it."""
    out = np.zeros(len(A), dtype=bool)
    left = np.arange(len(A))
    a, b = A, B
    na = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    nb = np.cross(b[:, 1] - b[:, 0], b[:, 2] - b[:, 0])
    for step in range(8):
        if step == 0:
            ax = na
        elif step == 1:
            ax = nb
        else:
            t, n, k = (a, na, step - 2) if step < 5 else (b, nb, step - 5)
            ax = np.cross(t[:, (k + 1) % 3] - t[:, k], n)
        ln = np.sqrt((ax * ax).sum(1))
        pa = np.einsum("nij,nj->ni", a, ax)
        pb = np.einsum("nij,nj->ni", b, ax)
        gap = np.maximum(pa.min(1) - pb.max(1), pb.min(1) - pa.max(1))
        far = (gap > (window + 1e-9) * ln) & (ln > _EPS)  # the margin covers rounding; a degenerate triangle decides nothing
        if far.any():
            out[left[far]] = True
            keep = ~far
            left, a, b, na, nb = left[keep], a[keep], b[keep], na[keep], nb[keep]
        if not len(left):
            break
    return out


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


NODE_PAIRS = 16_384  # pairs of tree nodes held in one block of the search
LEAF_PAIRS = 1024  # leaf pairs opened at a time (LEAF x LEAF triangle pairs each)
ROUNDING_MM = 1e-9  # a distance used as a window is widened by this, so that rounding never drops the pair it came from


class _Search:
    """The triangle pairs of A and B whose boxes are within `window`, a bounded number at a time.

    The two box trees are walked together depth first, in blocks of at most NODE_PAIRS pairs of
    nodes, the nearest first; the caller may narrow the window (`reach`) as it learns more, and what
    is then too far is dropped unopened. What is held at once does not grow with the number of
    pairs: a wide window between two fine meshes has hundreds of millions (13 GB on a real robot,
    when they were listed). The order depends only on the two meshes, so results that tie are
    settled the same way every time."""

    def __init__(self, A: np.ndarray, B: np.ndarray, window: float, shrink: bool = False) -> None:
        self.A, self.B, self.window, self.shrink = A, B, float(window), shrink

    def reach(self, distance: float) -> None:
        """Only pairs that may be as near as `distance` matter from now on."""
        self.window = min(self.window, distance + ROUNDING_MM)

    def __iter__(self):
        A, B = self.A, self.B
        if not len(A) or not len(B):
            return
        la, ha, lb, hb = A.min(axis=1), A.max(axis=1), B.min(axis=1), B.max(axis=1)
        oa, LA = _tree(la, ha)
        ob, LB = _tree(lb, hb)
        off = np.arange(LEAF)
        zero = np.zeros(1, dtype=np.int64)
        stack = [(len(LA) - 1, len(LB) - 1, zero, zero)]
        while stack:
            ka, kb, i, j = stack.pop()
            g = np.maximum(np.maximum(LA[ka][0][i] - LB[kb][1][j], LB[kb][0][j] - LA[ka][1][i]), 0.0)
            g = (g * g).sum(1)
            k = g <= self.window * self.window
            i, j, g = i[k], j[k], g[k]
            if not len(i):
                continue
            size = LEAF_PAIRS if ka == 0 and kb == 0 else NODE_PAIRS
            if len(i) > size:  # the nearest half is looked at first
                order = np.argsort(g, kind="stable")
                half = len(i) // 2
                stack.append((ka, kb, i[order[half:]], j[order[half:]]))
                stack.append((ka, kb, i[order[:half]], j[order[:half]]))
                continue
            if ka == 0 and kb == 0:
                ti = (i[:, None, None] * LEAF + off[None, :, None]).repeat(LEAF, axis=2).reshape(-1)
                tj = (j[:, None, None] * LEAF + off[None, None, :]).repeat(LEAF, axis=1).reshape(-1)
                ok = (ti < len(oa)) & (tj < len(ob))
                ti, tj = oa[ti[ok]], ob[tj[ok]]
                k = _near(la, ha, lb, hb, ti, tj, self.window)
                if k.any():
                    yield ti[k], tj[k]
                continue
            if ka > 0 and (ka >= kb or kb == 0):
                ka -= 1
                i, j = np.concatenate([2 * i, 2 * i + 1]), np.concatenate([j, j])
                ok = i < len(LA[ka][0])
            else:
                kb -= 1
                i, j = np.concatenate([i, i]), np.concatenate([2 * j, 2 * j + 1])
                ok = j < len(LB[kb][0])
            i, j = i[ok], j[ok]
            if self.shrink:
                self.reach(_far(*LA[ka], *LB[kb], i, j))
            stack.append((ka, kb, i, j))


def mesh_distance(A: np.ndarray, B: np.ndarray, window: float = np.inf, bound: bool = False):
    """(distance, point on A, point on B) of two triangle soups (n,3,3) when they come within
    `window` (by default, whatever their distance), else None. Memory does not grow with the number
    of near triangle pairs (_Search). bound: the window is itself close to their distance; the answer is the
    same, but the separating axes are not asked: they cost about a third of the exact distance, and rule out
    too few pairs then (a fifth more time; within a window chosen for its own sake they save a quarter)."""
    best = (np.inf, None, None)
    search = _Search(A, B, window, shrink=True)
    for i, j in search:
        if not bound:
            k = ~separated(A[i], B[j], search.window)
            i, j = i[k], j[k]
            if not len(i):
                continue
        d, pa, pb = triangle_pairs(A[i], B[j])
        k = int(np.argmin(d))
        if d[k] < best[0]:
            best = (float(d[k]), pa[k], pb[k])
            if best[0] == 0.0:
                break
            search.reach(best[0])
    return best if best[0] <= window else None


def point_inside(p: np.ndarray, T: np.ndarray) -> bool:
    """Is point p inside the closed triangle mesh T (n,3,3)? Ray parity, along a fixed direction
    that no axis-aligned face is parallel to."""
    d = np.array([0.5773, 0.5774, 0.5775])
    far = p + d * 1e6
    hit, _ = segment_crosses(np.broadcast_to(p, (len(T), 3)), np.broadcast_to(far, (len(T), 3)), T)
    return bool(int(hit.sum()) % 2 == 1)


def owner_distances(A: np.ndarray, B: np.ndarray, own_a: np.ndarray, own_b: np.ndarray, window: float, slack: float = np.inf):
    """The closest triangles of every two owners (the faces that triangles own_a, own_b of A and B
    belong to) that come within `window`: (owner in A, owner in B, distance), nearest first. With
    `slack`, only owners within that much of the closest two are sought: some farther ones may be
    listed as well. Only one distance per pair of owners is kept, however many triangles are near."""
    keys, least = np.zeros(0, dtype=np.int64), np.zeros(0)
    if not len(A) or not len(B):
        return keys, keys, least
    n = int(own_b.max()) + 1
    search = _Search(A, B, window)
    for i, j in search:
        k = ~separated(A[i], B[j], search.window)
        i, j = i[k], j[k]
        if not len(i):
            continue
        d, _, _ = triangle_pairs(A[i], B[j])
        k = d <= window
        keys, least = np.concatenate([keys, own_a[i[k]].astype(np.int64) * n + own_b[j[k]]]), np.concatenate([least, d[k]])
        order = np.lexsort((least, keys))
        keys, least = keys[order], least[order]
        first = np.ones(len(keys), dtype=bool)
        first[1:] = keys[1:] != keys[:-1]
        keys, least = keys[first], least[first]
        if len(least):
            search.reach(float(least.min()) + slack)
    order = np.lexsort((keys, least))
    return keys[order] // n, keys[order] % n, least[order]


def near_points(p: np.ndarray, T: np.ndarray, mm: float) -> np.ndarray:
    """Which of the points p (n,3) are within mm of a triangle of T (m,3,3)?"""
    out = np.zeros(len(p), dtype=bool)
    for i, j in _Search(np.repeat(p[:, None], 3, axis=1), T, mm):
        i, j = i[~out[i]], j[~out[i]]
        if len(i):
            _, d = point_triangle(p[i], T[j])
            out[i[d <= mm]] = True
    return out
