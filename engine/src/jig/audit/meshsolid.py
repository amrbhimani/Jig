"""The solid two closed triangle meshes share: its volume, points of it, and how deep it is.

For parts whose geometry is a mesh (hidden parts imported as one). The kernel can only treat such a
part as a solid with one face per triangle, and a boolean between two of those (tens or hundreds of
thousands of faces) runs for minutes. Here the volume is the exact shared volume of the two
polyhedra, from their triangles alone.

Volume. A point p is inside a closed mesh when the signed count of the triangles above it is 1 (a
triangle that faces up counts +1, one that faces down -1) and outside when it is 0. Multiplying the
counts of the two meshes and integrating over space leaves a sum over pairs of triangles (s of A, t
of B) whose shadows on the plane overlap:

    volume = sum of sign(s) sign(t) x integral over the common shadow of min(z of s, z of t)

which is a polygon clip and two linear integrals per pair, all vectorized. Nothing has to be
decided about edges that touch or faces that lie on each other: those have no area or cancel."""

from __future__ import annotations

import numpy as np

from jig.audit import trimesh

BATCH = 30_000  # triangle pairs clipped at a time (trimesh._Search finds them a bounded number at a time)
SAMPLES = (500, 4000, 16000)  # points tried by deep_point, in turn, until one is deep enough
# a fixed general rotation: no edge of an axis-aligned part is vertical in it (used for point-in-mesh)
_ROT = np.linalg.qr(np.array([[0.61, 0.33, -0.72], [-0.47, 0.88, 0.05], [0.64, 0.31, 0.69]]))[0]


def _shadow_pairs(A: np.ndarray, B: np.ndarray):
    """Index pairs of triangles whose shadows' boxes on the xy plane overlap, in blocks of up to BATCH."""
    a, b = A.copy(), B.copy()
    a[:, :, 2] = b[:, :, 2] = 0.0
    return _batches(trimesh._Search(a, b, 0.0))


def _batches(blocks):
    for i, j in blocks:
        for s in range(0, len(i), BATCH):
            yield i[s : s + BATCH], j[s : s + BATCH]


def _clip(P: np.ndarray, n: np.ndarray, side: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convex polygons P (m, k, 2) with n vertices each, cut to side >= 0, where side (m, k) is a
    linear function's value at each vertex. Returns polygons with room for one more vertex."""
    m, k = P.shape[:2]
    idx = np.arange(k)[None]
    valid = idx < n[:, None]
    nxt = np.where(idx + 1 < n[:, None], idx + 1, 0)
    rows = np.arange(m)[:, None]
    Q, sn = P[rows, nxt], side[rows, nxt]
    keep = valid & (side >= 0)
    cross = valid & ((side >= 0) != (sn >= 0))
    den = side - sn
    t = side / np.where(den == 0, 1.0, den)
    X = P + t[..., None] * (Q - P)
    out = np.zeros((m, k + 1, P.shape[2]))
    count = keep.astype(np.int64) + cross
    start = np.cumsum(count, axis=1) - count
    r, c = np.nonzero(keep)
    out[r, np.minimum(start[r, c], k)] = P[r, c]
    r, c = np.nonzero(cross)
    out[r, np.minimum(start[r, c] + keep[r, c], k)] = X[r, c]
    return out, np.minimum(count.sum(axis=1), k + 1)


def _integral(P: np.ndarray, n: np.ndarray, f: np.ndarray) -> np.ndarray:
    """Integral over each convex polygon (m, k, 2) of the linear function with vertex values f."""
    ok = np.arange(P.shape[1])[None, 2:] < n[:, None]
    e1, e2 = P[:, 1:-1] - P[:, :1], P[:, 2:] - P[:, :1]
    area = np.where(ok, 0.5 * (e1[..., 0] * e2[..., 1] - e1[..., 1] * e2[..., 0]), 0.0)
    return np.sign(area.sum(axis=1)) * (area * (f[:, :1] + f[:, 1:-1] + f[:, 2:]) / 3.0).sum(axis=1)


def _plane(T: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(gradient, offset) of z over each triangle: z = g . (x, y) + c; sign and shadow are the caller's."""
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    n = np.cross(e1, e2)
    g = -n[:, :2] / n[:, 2:3]
    return g, T[:, 0, 2] - (g * T[:, 0, :2]).sum(axis=1)


def shared_volume(A: np.ndarray, B: np.ndarray) -> float:
    """Volume common to two closed, outward-oriented triangle meshes (n,3,3) in one frame."""
    lo = np.maximum(A.min(axis=(0, 1)), B.min(axis=(0, 1)))
    hi = np.minimum(A.max(axis=(0, 1)), B.max(axis=(0, 1)))
    if np.any(hi <= lo):
        return 0.0
    best = None
    for ax in range(3):  # look along the axis, and the way along it, that leaves the fewest triangles
        for up in (1.0, -1.0):
            o = [(ax + 1) % 3, (ax + 2) % 3]
            def near(T, o=o, ax=ax, up=up):
                m = (T[:, :, o[0]].min(1) < hi[o[0]]) & (T[:, :, o[0]].max(1) > lo[o[0]]) & (T[:, :, o[1]].min(1) < hi[o[1]]) & (T[:, :, o[1]].max(1) > lo[o[1]])
                # a triangle below the lowest point of the other mesh counts nothing: that mesh's counts
                # cancel over it. One at that height must stay: the cancelling needs the whole mesh
                return m & ((T[:, :, ax].max(1) >= lo[ax]) if up > 0 else (T[:, :, ax].min(1) <= hi[ax]))
            ma, mb = near(A), near(B)
            cost = float(ma.sum()) * float(mb.sum())
            if best is None or cost < best[0]:
                best = (cost, ax, up, o, ma, mb)
    _, ax, up, o, ma, mb = best
    perm = o + [ax]
    centre = np.append((lo[o] + hi[o]) / 2, lo[ax] if up > 0 else hi[ax])

    def turn(T):
        """In the frame (o0, o1, up): a rotation or a mirror image, with the winding put right."""
        Q = T[:, :, perm] - centre
        if up < 0:
            Q = Q * [1.0, 1.0, -1.0]
            Q = Q[:, ::-1]
        return Q

    A, B = turn(A[ma]), turn(B[mb])
    r0, r1 = lo[o] - centre[:2], hi[o] - centre[:2]
    sA = ((A[:, 1, 0] - A[:, 0, 0]) * (A[:, 2, 1] - A[:, 0, 1]) - (A[:, 1, 1] - A[:, 0, 1]) * (A[:, 2, 0] - A[:, 0, 0]))
    sB = ((B[:, 1, 0] - B[:, 0, 0]) * (B[:, 2, 1] - B[:, 0, 1]) - (B[:, 1, 1] - B[:, 0, 1]) * (B[:, 2, 0] - B[:, 0, 0]))
    A, sA = A[np.abs(sA) > 1e-14], sA[np.abs(sA) > 1e-14]  # an upright triangle casts no shadow
    B, sB = B[np.abs(sB) > 1e-14], sB[np.abs(sB) > 1e-14]
    if not len(A) or not len(B):
        return 0.0
    (gA, cA), (gB, cB) = _plane(A), _plane(B)
    total = 0.0
    for i, j in _shadow_pairs(A, B):
        P, n = A[i][:, :, :2], np.full(len(i), 3)
        S = B[j][:, :, :2] * 1.0
        flip = sB[j] < 0
        S[flip] = S[flip][:, ::-1]
        for k in range(3):  # to the inside of each edge of t's shadow
            p, q = S[:, k], S[:, (k + 1) % 3]
            e = q - p
            P, n = _clip(P, n, e[:, None, 0] * (P[..., 1] - p[:, None, 1]) - e[:, None, 1] * (P[..., 0] - p[:, None, 0]))
            ok = n >= 3
            P, n, S, i, j = P[ok], n[ok], S[ok], i[ok], j[ok]
        for c in range(2):  # and to the shared box
            for sg, lim in ((1.0, r0[c]), (-1.0, r1[c])):
                P, n = _clip(P, n, sg * (P[..., c] - lim))
                ok = n >= 3
                P, n, i, j = P[ok], n[ok], i[ok], j[ok]
        if not len(i):
            continue
        za = (P * gA[i][:, None]).sum(-1) + cA[i][:, None]
        zb = (P * gB[j][:, None]).sum(-1) + cB[j][:, None]
        R, m = _clip(P, n, za - zb)  # where s is above t, z of t counts instead
        d = (R * (gA[i] - gB[j])[:, None]).sum(-1) + (cA[i] - cB[j])[:, None]
        total += float((np.sign(sA[i]) * np.sign(sB[j]) * (_integral(P, n, za) - _integral(R, m, d))).sum())
    return abs(total) if abs(total) > 1e-9 else 0.0



def mesh_volume(T: np.ndarray) -> float:
    """Volume of a closed mesh."""
    T = T - T.mean(axis=(0, 1))
    return abs(float(np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])).sum()) / 6.0)


def points_inside(p: np.ndarray, T: np.ndarray) -> np.ndarray:
    """Which of the points p (n,3) lie inside the closed mesh T (m,3,3)? The signed count of the
    triangles above each, after a general rotation so that no edge or face lines up with it."""
    if not len(p) or not len(T):
        return np.zeros(len(p), dtype=bool)
    p, T = p @ _ROT.T, T @ _ROT.T
    near = (T[:, :, 2].max(1) >= p[:, 2].min()) & np.all(T[:, :, :2].max(1) >= p[:, :2].min(0), axis=1) & np.all(T[:, :, :2].min(1) <= p[:, :2].max(0), axis=1)
    T = T[near]
    if not len(T):
        return np.zeros(len(p), dtype=bool)
    count = np.zeros(len(p))
    for i, j in _shadow_pairs(np.repeat(p[:, None], 3, axis=1), T):
        _count_above(count, i, p[i], T[j])
    return count > 0.5


def _count_above(count: np.ndarray, i: np.ndarray, q: np.ndarray, t: np.ndarray) -> None:
    """Add to count[i] the sign of each triangle t that lies above its point q."""
    e = [(t[:, (k + 1) % 3, 0] - t[:, k, 0]) * (q[:, 1] - t[:, k, 1]) - (t[:, (k + 1) % 3, 1] - t[:, k, 1]) * (q[:, 0] - t[:, k, 0]) for k in range(3)]
    area = e[0] + e[1] + e[2]
    s = np.sign(area)
    over = (area != 0) & (e[0] * s >= 0) & (e[1] * s >= 0) & (e[2] * s >= 0)
    z = (e[1] * t[:, 0, 2] + e[2] * t[:, 1, 2] + e[0] * t[:, 2, 2]) / np.where(area != 0, area, 1.0)
    np.add.at(count, i[over & (z > q[:, 2])], s[over & (z > q[:, 2])])


SHRINK_MM = 0.06  # more than a fine mesh strays from its part (contact.MESH_SAFETY x FINE_MM = 0.045)
SHRINK_CAP = 1.5  # no point moves further than this many times SHRINK_MM


def shrunk(T: np.ndarray) -> np.ndarray:
    """The closed mesh T with every corner moved inward so that the triangles around it move in by
    SHRINK_MM (at a sharp corner less: no corner moves more than SHRINK_CAP times that).

    What it is for: two parts that touch on a curved surface have meshes that overlap a little
    where facets cut across the curve. With one mesh shrunk that is gone, and what is still shared is
    real. Nothing deep is lost: as the surface moves, whether a point is inside can only change
    when the surface passes over it, so a point deeper than SHRINK_CAP x SHRINK_MM stays inside."""
    _, inv = np.unique(np.round(T.reshape(-1, 3) / 1e-4).astype(np.int64), axis=0, return_inverse=True)
    v = inv.reshape(-1, 3)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(n, axis=1)
    ok = ln > 1e-12
    n = n / np.where(ok, ln, 1.0)[:, None]
    total = np.zeros((int(v.max()) + 1, 3))
    for k in range(3):  # each triangle's normal counts by its angle at the corner
        e1, e2 = T[:, (k + 1) % 3] - T[:, k], T[:, (k + 2) % 3] - T[:, k]
        cos = (e1 * e2).sum(1) / np.maximum(np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1), 1e-15)
        np.add.at(total, v[ok, k], n[ok] * np.arccos(np.clip(cos[ok], -1.0, 1.0))[:, None])
    ln = np.linalg.norm(total, axis=1)
    total = np.where(ln[:, None] > 1e-9, total / np.maximum(ln, 1e-9)[:, None], 0.0)
    least = np.ones(len(total))
    for k in range(3):
        np.minimum.at(least, v[ok, k], (total[v[ok, k]] * n[ok]).sum(1))
    move = total * (SHRINK_MM / np.maximum(least, 1.0 / SHRINK_CAP))[:, None]
    return T - move[v]


def thin(T: np.ndarray, near: np.ndarray) -> bool:
    """Is the part thinner than twice the largest shrink behind any of the triangles near (a mask)?
    Shrinking turns such a sheet inside out, and what it shares would count against the rest."""
    t = T[near]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ln = np.linalg.norm(n, axis=1)
    t, n = t[ln > 1e-6], (n[ln > 1e-6].T / ln[ln > 1e-6]).T
    return bool(len(t)) and not points_inside(t.mean(axis=1) - n * (2 * SHRINK_CAP * SHRINK_MM), T).all()


def deep_point(A: np.ndarray, B: np.ndarray, pts: np.ndarray, depth_mm: float) -> np.ndarray | None:
    """A point more than depth_mm inside both closed meshes, or None when none of those tried is.
    pts are points of the shared solid (shared_points); points of its box are tried, the same ones
    for the same input. With depth_mm the most either mesh strays from its part, such a point is
    inside both parts: they overlap, whatever happens near their surfaces."""
    if not len(pts):
        return None
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    if np.any(hi - lo <= depth_mm):
        return None
    near = [T[np.all(T.max(axis=1) >= lo - depth_mm, axis=1) & np.all(T.min(axis=1) <= hi + depth_mm, axis=1)] for T in (A, B)]
    rng = np.random.default_rng(0)
    for n in SAMPLES:
        q = rng.uniform(lo, hi, (n, 3))
        q = q[points_inside(q, A)]
        q = q[points_inside(q, B)]
        for s in range(0, len(q), 64):
            p = q[s : s + 64]
            ok = np.ones(len(p), dtype=bool)
            for T in near:
                if ok.any() and len(T):
                    ok &= ~trimesh.near_points(p, T, depth_mm)
            if ok.any():
                return p[int(np.argmax(ok))]
    return None


def shared_points(A: np.ndarray, B: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(points, normals): the corners of the solid two closed meshes share (vertices of each inside
    the other, and where edges of one cross triangles of the other), and the unit normals of the
    triangles that bound it, largest first."""
    pts, normals = [], []
    lo = np.maximum(A.min(axis=(0, 1)), B.min(axis=(0, 1)))
    hi = np.minimum(A.max(axis=(0, 1)), B.max(axis=(0, 1)))
    used = [np.zeros(len(A), dtype=bool), np.zeros(len(B), dtype=bool)]
    for i, j in _batches(trimesh._Search(A, B, 0.0)):
        a, b = A[i], B[j]
        for k in range(3):
            for x, y in ((a, b), (b, a)):
                hit, p = trimesh.segment_crosses(x[:, k], x[:, (k + 1) % 3], y)
                pts.append(p[hit])
                used[0][i[hit]] = True
                used[1][j[hit]] = True
    for n, (X, Y) in enumerate(((A, B), (B, A))):
        v = X.reshape(-1, 3)
        cand = np.nonzero(np.all((v >= lo) & (v <= hi), axis=1))[0]
        if len(cand):
            u, inv = np.unique(np.round(v[cand], 9), axis=0, return_inverse=True)
            inside = points_inside(u, Y)
            pts.append(u[inside])
            used[n][cand[inside[inv.reshape(-1)]] // 3] = True
        nr = np.cross(X[used[n], 1] - X[used[n], 0], X[used[n], 2] - X[used[n], 0])
        normals.append(nr)
    p = np.concatenate(pts) if pts else np.zeros((0, 3))
    nr = np.concatenate(normals)
    ln = np.linalg.norm(nr, axis=1)
    nr, ln = nr[ln > 0], ln[ln > 0]
    if len(nr):  # one entry per direction, by the area that faces it
        key, inv = np.unique(np.round(nr / ln[:, None], 3), axis=0, return_inverse=True)
        w = np.bincount(inv.reshape(-1), weights=ln)
        nr = key[np.argsort(-w, kind="stable")]
        nr = nr / np.linalg.norm(nr, axis=1)[:, None]
    return p, nr
