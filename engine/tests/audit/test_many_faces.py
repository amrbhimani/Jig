"""Two parts with many faces, or freeform ones, are asked by their meshes first (jig.audit.shared.heavy): the kernel's boolean of
them takes seconds. That order may only save time. The same robots audited with the kernel asked first, as for every
other pair, must give the same findings, the same overlaps counted as touches and the same unknowns."""

from __future__ import annotations

import pytest
import test_readable as T

from jig import audit
from jig.audit import shared
from jig.testrobot.recipes import box, union

CHECKS = ["interference", "motion", "combined"]
HEAVY = shared.heavy


def _teeth(x0: float, y0: float, z0: float, z1: float, nx: int, ny: int, size: float) -> list:
    """nx x ny small blocks between two heights: many faces that nothing else comes near."""
    return [box((x0 + 2 * size * i, y0 + 2 * size * j, z0), (x0 + 2 * size * i + size, y0 + 2 * size * j + size, z1)) for i in range(nx) for j in range(ny)]


def _freeform(monkeypatch, *ids: str) -> None:
    """These parts are written with B-spline surfaces in place of planes: the same shape, but freeform to the kernel."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_NurbsConvert

    from jig.testrobot import write

    real = write.build_parts

    def build_parts(robot, only=None):
        return {k: BRepBuilderAPI_NurbsConvert(s, True).Shape() if k in ids else s for k, s in real(robot, only).items()}

    monkeypatch.setattr(write, "build_parts", build_parts)


def _same(a, b) -> None:
    """The two reports say the same, in any order."""

    def said(rep):
        found = sorted((((f["check"], f["severity"], sorted(f["parts"])), f["numbers"]) for f in rep.findings), key=lambda t: (t[0], sorted(t[1].items(), key=str)))
        touch = sorted((sorted(t["parts"]), t["depth_mm"]) for t in rep.checked["interference"]["overlaps_counted_as_touches"])
        return found, touch, sorted((u["kind"], sorted(u["parts"]), u["numbers"].get("overlap_at_most_mm", 0.0)) for u in rep.unknowns)

    (fa, ta, ua), (fb, tb, ub) = said(a), said(b)
    assert [k for k, _ in fa] == [k for k, _ in fb]
    for (k, x), (_, y) in zip(fa, fb):
        assert x.keys() == y.keys() and all(x[n] == pytest.approx(y[n], abs=0.02, rel=1e-3) for n in x), k
    assert [p for p, _ in ta] == [p for p, _ in tb] and [d for _, d in ta] == pytest.approx([d for _, d in tb], abs=1e-4)
    assert [u[:2] for u in ua] == [u[:2] for u in ub] and [u[2] for u in ua] == pytest.approx([u[2] for u in ub], abs=1e-3)


def _both_ways(snap, monkeypatch, checks=CHECKS, **kw):
    """The audit as it is, and with no pair asked by its meshes first. The first must have asked some that way."""
    asked = []

    def heavy(ctx, a, b):
        asked.append(HEAVY(ctx, a, b))
        return asked[-1]

    monkeypatch.setattr(shared, "heavy", heavy)
    a = audit.run(snap, checks=checks, workers=1, **kw)
    assert any(asked), "no pair was asked by its meshes first: this tests nothing"
    monkeypatch.setattr(shared, "heavy", lambda *_: False)
    return a, audit.run(snap, checks=checks, workers=1, **kw)


def _dress(monkeypatch, how: str, part: str, z: float) -> None:
    """Every robot test_readable writes from here on has pairs that are asked by their meshes first. "limit lowered":
    its parts stay plain, and the engine is told that any pair is slow; quick, and the same way through the code.
    Else this part really gets many faces, or freeform ones, on teeth that reach 4 mm down from height z."""
    if how == "limit lowered":
        monkeypatch.setattr(shared, "HEAVY_FACES", 0)
        return
    real = T._robot
    if how == "freeform":
        _freeform(monkeypatch, part)
    teeth = _teeth(2.0, 2.0, z - 4.0, z, *((10, 7) if how == "many faces" else (5, 1)), 2.0)
    monkeypatch.setattr(T, "_robot", lambda out, parts, occ, **kw: real(out, {**parts, part: union(parts[part], *teeth)}, occ, **kw))


REAL = [pytest.param(h, marks=pytest.mark.slow) for h in ("many faces", "freeform")]
KINDS = [*[(s, "limit lowered") for s in (0, 2, 3)], *[pytest.param(s, "limit lowered", marks=pytest.mark.slow) for s in (1, *range(4, 16))],
         *[pytest.param(s, h, marks=pytest.mark.slow) for s, h in ((1, "many faces"), (2, "freeform"))]]


@pytest.mark.parametrize("seed, how", KINDS)
def test_the_order_of_asking_changes_nothing(tmp_path, monkeypatch, seed, how):
    _dress(monkeypatch, how, "plate", 0.0)
    _same(*_both_ways(T._random_robot(tmp_path / "snapshot", seed), monkeypatch))


@pytest.mark.parametrize("how", ["limit lowered", *REAL])
@pytest.mark.parametrize("deep", [0.002, 0.0])
def test_a_clash_with_two_joints_is_named(tmp_path, monkeypatch, how, deep):
    """A car drawn a little into its floor, and a post it reaches only with both slides."""
    from jig.snapshot.models import Joint, SlideDof

    _dress(monkeypatch, how, "plate", -5.0)
    plate = union(box((0, -5, -5), (100, 100, 5)), box((60, 60, -5), (70, 70, 20)))
    joints = [Joint(name=n, type="slider", occurrence_one=one, occurrence_two=two, dofs=[SlideDof(axis=axis, value_mm=0.0, min_mm=0.0, max_mm=45.0, limits="both")])
              for n, one, two, axis in (("X", "Stage:1", "Plate:1", (0.0, 1.0, 0.0)), ("Y", "Car:1", "Stage:1", (1.0, 0.0, 0.0)))]
    s = T._robot(tmp_path / "snapshot", {"plate": plate, "stage": box((-40, 0, 0), (-30, 10, 10)), "car": box((20, 20, 5 - deep), (25, 25, 12))},
                 [("Plate:1", "plate", T.EYE, None, True), ("Stage:1", "stage", T.EYE, None, False), ("Car:1", "car", T.EYE, None, False)], joints=joints)
    a, b = _both_ways(s, monkeypatch)
    _same(a, b)
    (f,) = a.findings
    assert f["check"] == "combined" and f["numbers"]["overlap_depth_mm"] == pytest.approx(5.0, abs=0.01) and not a.unknowns


@pytest.mark.parametrize("how", ["limit lowered", "many faces", "freeform"])
@pytest.mark.parametrize("deep", [0.0, 0.002, 0.02, 0.05, 0.1, 0.3])
def test_a_thin_overlap_in_the_saved_pose_is_not_a_touch(tmp_path, monkeypatch, how, deep):
    """Two plates of 60 x 40 mm, one drawn into the other: thinner than the meshes can tell, but far from nothing."""
    _dress(monkeypatch, how, "low", -5.0)
    s = T._robot(tmp_path / "snapshot", {"low": box((0, 0, -5), (60, 40, 5)), "top": box((0, 0, 5 - deep), (60, 40, 9))},
                 [("Low:1", "low", T.EYE, None, True), ("Top:1", "top", T.EYE, None, False)])
    for focus in (None, ["Top:1"]):
        a, b = _both_ways(s, monkeypatch, checks=["interference"], focus=focus)
        _same(a, b)
        assert [round(f["numbers"]["overlap_depth_mm"], 3) for f in a.findings] == ([deep] if deep else [])
