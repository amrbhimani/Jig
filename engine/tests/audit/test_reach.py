"""jig.audit.reach: every joint value at which two parts can come near each other, at once. Checked
against the distance between the same meshes at many random values: outside the ranges the parts are
farther apart than the window (so the bound never misses), and a range is not much wider than it
must be."""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import numpy as np
import pytest

from jig.audit import contact, reach, trimesh
from jig.snapshot import transforms as tf


def _d(kind, lo, hi, axis=(0, 0, 1), origin=(0, 0, 0), saved=0.0, sign=1):
    return SimpleNamespace(kind=kind, axis=np.array(axis, float) / np.linalg.norm(axis), origin=np.array(origin, float), saved=saved, lo=lo, hi=hi,
                           sign=sign, multi=False, joint="j", label=f"{kind}{lo}{hi}{axis}{origin}{saved}{sign}")


def _solids():
    from build123d import Box, Cylinder, Pos, Rot

    return {"arm": Pos(20, 0, 0) * Box(30, 6, 4), "post": Pos(25, 20, 0) * Cylinder(3, 20), "far": Pos(60, 0, 0) * Box(5, 5, 5),
            "ring": Cylinder(12, 4) - Cylinder(8, 4), "hub": Pos(0, 0, 1) * Rot(10, 20, 30) * Box(9, 7, 5)}


@pytest.fixture(scope="module")
def meshes():
    from jig.audit import geom

    return {k: geom.solid_triangles(s, 0.05) for k, s in _solids().items()}


def _matrix(d, x):
    s = d.sign * (x - d.saved)
    return tf.rotation(d.axis, s, d.origin) if d.kind == "rotate" else tf.translation(*(d.axis * s))


def _ctx(T, d, monkeypatch):
    """The meshes are the parts; every part moves with the joint, by the inverse of its value when sign is -1."""
    monkeypatch.setattr(contact, "chunks", lambda ctx, cid: {"v": T[cid].reshape(-1, 3), "t": np.arange(3 * len(T[cid])).reshape(-1, 3)})
    monkeypatch.setattr(contact, "mesh_only", lambda ctx, cid: True)
    snap = SimpleNamespace(local_box=lambda cid: (T[cid].min(axis=(0, 1)), T[cid].max(axis=(0, 1))))
    return SimpleNamespace(occ={k: SimpleNamespace(component=k) for k in T}, snap=snap, mesh_pad=0.5,
                           placement=lambda o, pose=None: np.eye(4) if not pose else _matrix(d, pose["j"]))


def _moved(T, d, x):
    M = _matrix(d, x)
    return T @ M[:3, :3].T + M[:3, 3]


DOFS = [_d("rotate", -180, 180), _d("rotate", 0, 360, saved=40.0, sign=-1), _d("rotate", -30, 200, axis=(0.1, 0.2, 1), origin=(2, 1, 0)),
        _d("rotate", -400, 500, origin=(20, 0, 0), saved=30.0), _d("rotate", -720, -300, axis=(0, 1, 0.1), sign=-1),
        _d("slide", -50, 70, axis=(0, 1, 0)), _d("slide", 0, 60, axis=(1, 1, 0.2), saved=10.0, sign=-1)]


@pytest.mark.parametrize("d", DOFS, ids=lambda d: d.label)
@pytest.mark.parametrize("a, b", [("arm", "post"), ("arm", "far"), ("arm", "hub"), ("hub", "ring"), ("ring", "arm")])
def test_ranges_hold_every_near_value(d, a, b, meshes, monkeypatch):
    T, ctx = meshes, _ctx(meshes, d, monkeypatch)
    assert reach.direction(ctx, d, a) == d.sign
    rng = np.random.default_rng(1)
    for w in (0.0, 2.0):
        r = reach.near_ranges(ctx, d, a, b, d.lo, d.hi, w)
        assert all(d.lo <= x0 < x1 <= d.hi for x0, x1 in r) and all(p[1] < q[0] for p, q in itertools.pairwise(r))
        for x in rng.uniform(d.lo, d.hi, 25):
            if not any(x0 <= x <= x1 for x0, x1 in r):
                assert trimesh.mesh_distance(_moved(T[a], d, x), T[b])[0] > w, (x, w, r)


@pytest.mark.parametrize("sign", [1, -1])
def test_ranges_are_not_much_too_wide_and_on_the_right_side(sign, meshes, monkeypatch):
    d = _d("rotate", -180, 180, sign=sign)
    ctx = _ctx(meshes, d, monkeypatch)
    ((x0, x1),) = reach.near_ranges(ctx, d, "arm", "post", -180, 180, 0.0)
    xs = [x for x in np.linspace(-90, 90, 361) if trimesh.mesh_distance(_moved(meshes["arm"], d, x), meshes["post"])[0] <= 0]
    assert x0 <= xs[0] and x1 >= xs[-1] and (xs[0] - x0) + (x1 - xs[-1]) < 15
    assert reach.near_ranges(ctx, d, "arm", "far", -180, 180, 2.0) == []  # out of its reach at any angle


def test_a_range_of_several_turns_repeats(meshes, monkeypatch):
    d = _d("rotate", -360, 720)
    r = reach.near_ranges(_ctx(meshes, d, monkeypatch), d, "arm", "post", -360, 720, 0.0)
    assert len(r) == 3
    assert [q[0] - p[0] for p, q in itertools.pairwise(r)] == pytest.approx([360.0, 360.0], abs=1.0)


def test_a_part_that_moves_some_other_way_gets_the_whole_range(meshes, monkeypatch):
    d = _d("rotate", -180, 180)
    ctx = _ctx(meshes, _d("rotate", -180, 180, origin=(1, 0, 0)), monkeypatch)  # it turns about another line
    assert reach.direction(ctx, d, "arm") == 0
    assert reach.near_ranges(ctx, d, "arm", "far", -180, 180, 0.0) == [(-180, 180)]
