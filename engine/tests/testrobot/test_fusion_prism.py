"""Revision 2's REX shafts use prism recipes. The Fusion builder makes a rectangular prism as an
oriented box (the temporary B-Rep manager cannot extrude a face); this checks that box against
the native build123d prism, and that the Python side refuses any other prism before a script runs."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace as NS

import numpy as np
import pytest

from jig.core import JigError
from jig.testrobot import fusion as tfusion
from jig.testrobot.recipes import build, prism
from jig.testrobot.robot import rex_section


def _runtime(monkeypatch):
    adsk = types.ModuleType("adsk")
    adsk.core = types.ModuleType("adsk.core")
    adsk.fusion = types.ModuleType("adsk.fusion")
    adsk.core.Point3D = NS(create=lambda x, y, z: (x, y, z))
    adsk.core.Vector3D = NS(create=lambda x, y, z: (x, y, z))
    adsk.core.OrientedBoundingBox3D = NS(create=lambda c, a, b, la, lb, h: {"c": c, "a": a, "b": b, "size": (la, lb, h)})
    for k, v in (("adsk", adsk), ("adsk.core", adsk.core), ("adsk.fusion", adsk.fusion)):
        monkeypatch.setitem(sys.modules, k, v)
    g = {"__name__": "testrobot_runtime"}
    exec(compile(tfusion.RUNTIME.read_text(), str(tfusion.RUNTIME), "exec"), g)  # noqa: S102 - the Fusion runtime, against fakes
    return g


def _corners(ob):
    c, a, b = (np.asarray(ob[k], float) for k in ("c", "a", "b"))
    n = np.cross(a, b)
    la, lb, h = (x * 10.0 for x in ob["size"])  # cm -> mm
    c = c * 10.0
    return np.array([c + sa * la / 2 * a + sb * lb / 2 * b + sh * h / 2 * n
                     for sa in (-1, 1) for sb in (-1, 1) for sh in (-1, 1)])


@pytest.mark.parametrize("r", [
    *rex_section(2.0, 40.0).tools,
    prism("yz", [(0, 0), (4, 0), (4, 3), (0, 3)], -1, 6),
    prism("xz", [(1, 1), (1, 5), (-2, 5), (-2, 1)], 2, -3),
])
def test_rect_prism_matches_native(monkeypatch, r):
    g = _runtime(monkeypatch)
    ob = g["Builder"].rect_prism(NS(tb=NS(createBox=lambda o: o)), r.model_dump())
    got = _corners(ob)
    want = np.array([[v.X, v.Y, v.Z] for v in build(r).vertices()])
    assert len(want) == 8
    for p in got:  # every box corner is a corner of the native prism, and the other way round
        assert np.min(np.linalg.norm(want - p, axis=1)) < 1e-9
    for p in want:
        assert np.min(np.linalg.norm(got - p, axis=1)) < 1e-9


def test_revision_2_recipes_pass_and_others_are_refused():
    from jig.testrobot.robot import make_robot

    robot = make_robot()[0]
    assert any("rex" in p.id for p in robot.parts)
    for part in robot.parts:
        for b in part.bodies:
            tfusion.check_recipe(b.solid, part.id)
    for bad in (prism("xy", [(0, 0), (1, 0), (0, 1)], 0, 1), prism("xy", [(0, 0), (2, 0), (3, 1), (0, 1)], 0, 1)):
        with pytest.raises(JigError) as e:
            tfusion.check_recipe(bad, "test")
        assert e.value.code == "unsupported_recipe"
