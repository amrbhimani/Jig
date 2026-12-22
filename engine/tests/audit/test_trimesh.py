"""Triangle-mesh distance (jig.audit.trimesh) against OpenCascade's exact distance on random
triangles, and on two meshed boxes a known gap apart."""

from __future__ import annotations

import numpy as np
import pytest

from jig.audit import trimesh


def _face(t):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt

    poly = BRepBuilderAPI_MakePolygon(*[gp_Pnt(*map(float, p)) for p in t], True)
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()


def test_triangle_pairs_match_opencascade():
    from jig.audit import geom

    rng = np.random.default_rng(3)
    A = rng.uniform(-1, 1, (300, 3, 3))
    B = rng.uniform(-1, 1, (300, 3, 3)) + rng.uniform(-1.5, 1.5, (300, 1, 3))
    d, pa, pb = trimesh.triangle_pairs(A, B)
    for k in range(len(A)):
        want = geom.distance(_face(A[k]), _face(B[k])).distance_mm
        assert d[k] == pytest.approx(want, abs=1e-7), k
        assert np.linalg.norm(pa[k] - pb[k]) == pytest.approx(d[k], abs=1e-7)
    assert (d == 0).sum() > 10  # some of them cross


def _box(lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return v[np.array(f)]


def test_mesh_distance_and_inside():
    a = _box((0, 0, 0), (10, 10, 10))
    b = _box((10.3, 2, 2), (20, 8, 8))
    d, pa, pb = trimesh.mesh_distance(a, b, 1.0)
    assert d == pytest.approx(0.3) and pa[0] == pytest.approx(10.0) and pb[0] == pytest.approx(10.3)
    assert trimesh.mesh_distance(a, b, 0.2) is None
    c = _box((9, 2, 2), (20, 8, 8))  # crosses a's face x = 10
    assert trimesh.mesh_distance(a, c, 0.05)[0] == 0.0
    assert trimesh.point_inside(np.array([5.0, 5.0, 5.0]), a)
    assert not trimesh.point_inside(np.array([15.0, 5.0, 5.0]), a)


def test_mesh_distance_without_a_window_is_the_closest_pair():
    """With no window the box-tree walk narrows itself (branch and bound): the answer is still the
    closest of all triangle pairs, found by brute force here."""
    rng = np.random.default_rng(11)
    for gap in (0.0, 3.0, 40.0):
        A = rng.uniform(0, 20, size=(300, 3, 3))
        B = rng.uniform(0, 20, size=(250, 3, 3)) + np.array([20.0 + gap, 5.0, -3.0])
        d, _, _ = trimesh.triangle_pairs(np.repeat(A, len(B), axis=0), np.tile(B, (len(A), 1, 1)))
        r = trimesh.mesh_distance(A, B)
        assert r is not None and r[0] == pytest.approx(float(d.min()), abs=1e-9)


def _sphere(n, radius, centre=(0.0, 0.0, 0.0)):
    u, v = np.linspace(0, 2 * np.pi, 2 * n + 1), np.linspace(0.01, np.pi - 0.01, n + 1)
    g = radius * np.stack([np.outer(np.sin(v), np.cos(u)), np.outer(np.sin(v), np.sin(u)), np.outer(np.cos(v), np.ones_like(u))], axis=-1) + centre
    a, b, c, d = g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]
    return np.concatenate([np.stack([a, b, c], axis=2).reshape(-1, 3, 3), np.stack([a, c, d], axis=2).reshape(-1, 3, 3)])


def _peak_mb(f):
    import tracemalloc

    tracemalloc.start()
    try:
        return f(), tracemalloc.get_traced_memory()[1] / 2**20
    finally:
        tracemalloc.stop()


def test_the_search_finds_what_measuring_every_pair_finds(monkeypatch):
    """However small its blocks: the least distance, and each two owners' least distance, are those of
    all triangle pairs, for random meshes near, far and crossing, with and without a window."""
    rng = np.random.default_rng(23)
    for t in range(60):
        monkeypatch.setattr(trimesh, "NODE_PAIRS", int(rng.choice([4, 64, 16384])))
        monkeypatch.setattr(trimesh, "LEAF_PAIRS", int(rng.choice([1, 8, 1024])))
        n, m = rng.integers(2, 90, 2)
        A = rng.uniform(-3, 3, (n, 1, 3)) + rng.uniform(-0.5, 0.5, (n, 3, 3))
        B = rng.uniform(-3, 3, (m, 1, 3)) + rng.uniform(-0.5, 0.5, (m, 3, 3)) + [rng.uniform(0, 9), 0, 0]
        i, j = np.divmod(np.arange(n * m), m)
        d, _, _ = trimesh.triangle_pairs(A[i], B[j])
        window = float(rng.choice([0.2, 2.0, 50.0]))
        r = trimesh.mesh_distance(A, B, window)
        assert (r is None) == (d.min() > window)
        if r is not None:
            assert r[0] == d.min() and np.linalg.norm(r[1] - r[2]) == pytest.approx(r[0], abs=1e-9)
        own_a, own_b = np.arange(n) // 5, np.arange(m) // 3
        want: dict = {}
        for p, q, x in zip(own_a[i], own_b[j], d):
            if x <= window:
                want[p, q] = min(want.get((p, q), np.inf), x)
        p, q, x = trimesh.owner_distances(A, B, own_a, own_b, window)
        assert dict(zip(zip(p, q), x)) == want and (np.diff(x) >= 0).all()
        p, q, x = trimesh.owner_distances(A, B, own_a, own_b, window, slack=0.4)
        near = {k: v for k, v in want.items() if v <= min(want.values()) + 0.4}
        assert near.items() <= dict(zip(zip(p, q), x)).items()


@pytest.mark.parametrize("n", [16, 36])
def test_memory_does_not_grow_with_the_pairs(n):
    """Spheres one in the other are near everywhere: a wide window takes in every triangle pair (27
    million at the larger size, over 2 GB when they were listed; a real robot once took 13 GB)."""
    A, B = _sphere(n, 10.0), _sphere(n, 10.5)
    r, mb = _peak_mb(lambda: trimesh.mesh_distance(A, B))
    assert 0.4 < r[0] < 0.5 and mb < 50
    own = np.arange(len(A)) // 100
    (_, _, d), mb = _peak_mb(lambda: trimesh.owner_distances(A, B, own, own, 60.0, slack=0.2))
    assert d[0] == r[0] and mb < 50


def test_box_pairs_are_compared_in_bounded_blocks():
    from jig.audit import contact

    rng = np.random.default_rng(3)
    lo1, lo2 = rng.uniform(0, 100, (3000, 3)), rng.uniform(0, 100, (2500, 3))
    (i, j), mb = _peak_mb(lambda: contact._any_within(lo1, lo1 + 1, lo2, lo2 + 1, 30.0))
    assert mb < 60
    p, q, g = contact._pairs_within(lo1, lo1 + 1, lo2, lo2 + 1, 1.5)
    k, m = np.divmod(np.arange(3000 * 2500), 2500)
    near = contact.box_gap(lo1[k], lo1[k] + 1, lo2[m], lo2[m] + 1) <= 1.5
    assert set(zip(p.tolist(), q.tolist())) == set(zip(k[near].tolist(), m[near].tolist())) and (g <= 1.5).all()
    i, j = contact._any_within(lo1, lo1 + 1, lo2, lo2 + 1, 1.5)
    assert (i == np.unique(k[near])).all() and (j == np.unique(m[near])).all()
def test_separated_never_rules_out_a_near_pair():
    """separated() may only rule out triangle pairs that are more than the window apart: random ones,
    slivers, degenerate ones (a point, a line) and coplanar ones at a known gap."""
    rng = np.random.default_rng(5)
    for shape in ([1, 1, 1], [1, 1, 0.01], [2, 0.02, 0.001]):
        A = rng.uniform(-1, 1, (4000, 3, 3)) * shape
        B = rng.uniform(-1, 1, (4000, 3, 3)) * shape + rng.normal(size=(4000, 1, 3)) * 0.8
        A[:50, 1] = A[:50, 0]  # a line
        A[50:100, 1] = A[50:100, 2] = A[50:100, 0]  # a point
        d, _, _ = trimesh.triangle_pairs(A, B)
        for w in (0.0, 0.05, 0.3):
            out = trimesh.separated(A, B, w)
            assert not (out & (d <= w)).any()
            assert out[100:].sum() > 0.5 * (d[100:] > w).sum()  # and it does rule most of the others out
    flat = np.array([[[0, 0, 0], [1, 0, 0], [0, 1, 0]]], dtype=float)
    for gap, w, want in ((0.05, 0.05, False), (0.0501, 0.05, True), (0.0, 0.0, False)):
        assert trimesh.separated(flat, flat + [0, 0, gap], w)[0] == want
        assert trimesh.separated(flat, flat * [-1, 1, 1] - [gap, 0, 0], w)[0] == want


def test_a_window_that_is_a_bound_changes_no_answer():
    """The same distance and points, whatever the window is, as long as they come within it."""
    rng = np.random.default_rng(4)
    for k in range(40):
        A, B = (rng.uniform(-1, 1, (60, 1, 3)) * 10 + rng.uniform(-1, 1, (60, 3, 3)) for _ in range(2))
        B = B + [rng.uniform(0, 25), 0, 0]
        d, pa, pb = trimesh.mesh_distance(A, B)
        for w in (d + 1e-9, d + 1.0, np.inf):
            e, qa, qb = trimesh.mesh_distance(A, B, w)
            assert e == d and np.array_equal(pa, qa) and np.array_equal(pb, qb), (k, w)
        if d > 0:
            assert trimesh.mesh_distance(A, B, d * 0.99) is None


def test_the_gap_of_a_ring_round_a_core_measures_few_pairs(monkeypatch):
    """The rollers of a real robot: O-rings round a core, a window close to their distance. The separating axes rule out most
    of the pairs whose boxes are near. Without them the search for the nearest part took 3.5 times as long there, ran
    into its limit, and the gap was not told."""
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 97), np.linspace(0, 2 * np.pi, 17), indexing="ij")
    P = np.stack([(20 + 1.5 * np.cos(b)) * np.cos(a), (20 + 1.5 * np.cos(b)) * np.sin(a), 1.5 * np.sin(b)], axis=-1)
    core = np.stack([np.stack([18.45 * np.cos(a[:, 0]), 18.45 * np.sin(a[:, 0]), np.full(97, z)], axis=1) for z in (-10.0, 10.0)], axis=1)

    def mesh(P):
        p, q, s, t = P[:-1, :-1], P[1:, :-1], P[1:, 1:], P[:-1, 1:]
        return np.concatenate([np.stack([p, q, s], axis=2).reshape(-1, 3, 3), np.stack([p, s, t], axis=2).reshape(-1, 3, 3)])

    measured, real = [], trimesh.triangle_pairs
    monkeypatch.setattr(trimesh, "triangle_pairs", lambda A, B: (measured.append(len(A)), real(A, B))[1])
    d = trimesh.mesh_distance(mesh(P), mesh(core), 0.06)[0]
    few = sum(measured)
    measured.clear()
    monkeypatch.setattr(trimesh, "separated", lambda A, B, w: np.zeros(len(A), dtype=bool))
    assert d == pytest.approx(0.05, abs=1e-3) and trimesh.mesh_distance(mesh(P), mesh(core), 0.06)[0] == d
    assert few < 0.5 * sum(measured)
