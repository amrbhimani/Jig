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
