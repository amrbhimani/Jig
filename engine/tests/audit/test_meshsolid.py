"""The solid two closed meshes share (jig.audit.meshsolid), against closed forms and the kernel."""

from __future__ import annotations

import numpy as np
import pytest

from jig.audit import meshsolid


def _tri(solid, tol=0.01):
    from jig.audit import geom

    return geom.solid_triangles(solid, tol)


def _kernel(a, b):
    from jig.audit import geom

    return geom.common(geom.unwrap(a), geom.unwrap(b))[0]


def test_closed_forms():
    from build123d import Box, Cylinder, Pos, Rot

    box = Box(10, 10, 10)
    cases = [
        (box, Pos(7, 6, 8) * Box(10, 10, 10), 24.0),
        (box, Pos(10, 0, 0) * Box(10, 10, 10), 0.0),  # face on face
        (box, Pos(10, 10, 0) * Box(10, 10, 10), 0.0),  # edge on edge
        (box, Pos(5, 5, 2.5) * Box(10, 10, 5), 125.0),  # tops in one plane
        (box, Pos(0, 0, 9.98) * Box(6, 6, 10), 0.72),  # 0.02 mm deep
        (box, Box(3, 3, 3), 27.0),  # wholly inside
        (Box(4, 5, 6), Box(4, 5, 6), 120.0),  # the same part twice
        (box, Pos(30, 0, 0) * box, 0.0),
        (Box(20, 20, 10) - Cylinder(4, 10), Cylinder(3.9, 14), 0.0),  # a pin in a clearance hole
    ]
    turn = Rot(17, 41, 73)
    for k, (a, b, want) in enumerate(cases):
        for A, B in ((_tri(a), _tri(b)), (_tri(turn * a), _tri(turn * b))):
            assert meshsolid.shared_volume(A, B) == pytest.approx(want, abs=1e-6), k
            assert meshsolid.shared_volume(B, A) == pytest.approx(want, abs=1e-6), k


def test_a_flat_bottom_at_the_floor_of_the_shared_box():
    """The other part reaches below that bottom: its triangles must be counted (it once was not)."""
    from build123d import Box, Pos, Rot

    a, b = Rot(20, 30, 40) * Box(10, 10, 10), Pos(5, 3, 2) * Box(8, 8, 8)
    assert meshsolid.shared_volume(_tri(a), _tri(b)) == pytest.approx(_kernel(a, b), rel=1e-6)


def test_random_solids_match_the_kernel():
    from build123d import Box, Pos, Rot

    rng = np.random.default_rng(4)

    def solid():
        d = rng.uniform(3, 10, 3)
        s = Box(*d) if rng.random() < 0.4 else Box(*d) - Pos(d[0] / 4, d[1] / 4, d[2] / 4) * Box(d[0] / 2, d[1] / 2, d[2] / 2)
        r = Rot(*rng.uniform(0, 360, 3)) if rng.random() < 0.6 else Rot(*[90.0 * int(x) for x in rng.integers(0, 4, 3)])
        return Pos(*rng.uniform(-3, 3, 3)) * r * s

    for _ in range(40):
        a, b = solid(), solid()
        assert meshsolid.shared_volume(_tri(a), _tri(b)) == pytest.approx(_kernel(a, b), rel=1e-6, abs=1e-6)


def test_points():
    from build123d import Box, Pos

    A, B = _tri(Box(10, 10, 10)), _tri(Pos(7, 6, 8) * Box(10, 10, 10))
    rng = np.random.default_rng(1)
    q = rng.uniform(-8, 8, (3000, 3))
    assert (meshsolid.points_inside(q, A) == np.all(np.abs(q) < 5, axis=1)).all()
    p, normals = meshsolid.shared_points(A, B)
    assert p.min(axis=0) == pytest.approx([2, 1, 3], abs=1e-9) and p.max(axis=0) == pytest.approx([5, 5, 5], abs=1e-9)
    assert {tuple(np.abs(n).round(6)) for n in normals} == {(1, 0, 0), (0, 1, 0), (0, 0, 1)}
    assert meshsolid.mesh_volume(A) == pytest.approx(1000.0)


def test_only_a_closed_mesh_is_used(monkeypatch):
    """A mesh with a gap in it gives a wrong volume (on a real robot it once made a 14.6 mm3 clash of
    two parts that only touch): such a part has no closed mesh, and the caller asks the kernel."""
    from build123d import Box, Cylinder

    from jig.audit import geom, trimesh

    T = _tri(Box(20, 20, 10) - Cylinder(4, 10))
    assert trimesh.closed(T) and trimesh.closed(T + 0.123456)
    assert not trimesh.closed(T[1:])  # a triangle missing
    flipped = T.copy()
    flipped[0] = flipped[0][::-1]
    assert not trimesh.closed(flipped)
    moved = T.copy()
    moved[0, 0] += 0.01
    assert not trimesh.closed(moved)
    real = geom._solid_triangles
    monkeypatch.setattr(geom, "_solid_triangles", lambda s, tol, angle: real(s, tol, angle)[1:] if angle == 0.25 else real(s, tol, angle))
    assert trimesh.closed(geom.solid_triangles(Box(2, 2, 2), 0.03))  # the second setting is tried
    monkeypatch.setattr(geom, "_solid_triangles", lambda *a: real(*a)[1:])
    assert geom.solid_triangles(Box(2, 2, 2), 0.03) is None
    monkeypatch.setattr(geom, "_solid_triangles", real)
    monkeypatch.setattr(geom, "BRepMesh_IncrementalMesh", lambda *a: None)
    assert geom.solid_triangles(Box(2, 2, 2), 0.03) is None


def test_a_shrunk_mesh_shares_nothing_with_what_the_part_only_touches():
    """Facets of a shaft and of its bore overlap a little; with one mesh shrunk they do not, while an
    overlap deeper than the shrink is still there."""
    from build123d import Box, Cylinder, Pos

    bore, shaft = _tri(Box(20, 20, 10) - Cylinder(4, 10), 0.03), _tri(Cylinder(4, 14), 0.03)
    slim = meshsolid.shrunk(shaft)
    assert np.linalg.norm(slim - shaft, axis=2).max() <= meshsolid.SHRINK_CAP * meshsolid.SHRINK_MM + 1e-9
    assert np.abs(slim[:, :, 2]).max() == pytest.approx(7 - meshsolid.SHRINK_MM, abs=1e-6)
    assert meshsolid.shared_volume(slim, bore) == 0.0
    assert meshsolid.shared_volume(meshsolid.shrunk(_tri(Cylinder(4.2, 14), 0.03)), bore) > 10
    plate, block = _tri(Box(30, 30, 2)), _tri(Pos(0, 0, 5.8) * Box(6, 6, 10))  # 0.2 mm deep
    p = meshsolid.shared_points(meshsolid.shrunk(block), plate)[0]
    q = meshsolid.deep_point(block, plate, p, 0.045)
    assert q is not None and 0.8 + 0.045 <= q[2] <= 1 - 0.045 and np.abs(q[:2]).max() <= 3 - 0.045
    assert meshsolid.deep_point(_tri(Pos(0, 0, 5.95) * Box(6, 6, 10)), plate, p, 0.045) is None  # 0.05 mm deep: not certain
    every = np.ones(12, dtype=bool)
    assert meshsolid.thin(_tri(Box(10, 10, 0.15)), every) and not meshsolid.thin(plate, every)
