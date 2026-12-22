"""The kernel's boolean of two parts with many faces, or freeform ones, takes seconds (jig.audit.shared.heavy): it gets a
short time first, then the parts' meshes are asked, then it gets the whole time. That may only save time. Random robots
audited that way must give the same findings and unknowns as when every pair is simply asked; and where the kernel never
answers, what is then missing must be an unknown."""

from __future__ import annotations

import importlib

import pytest
import test_readable as T

from jig import audit
from jig.audit import parallel, shared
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
        return found, sorted((u["kind"], sorted(u["parts"]), u["numbers"].get("overlap_at_most_mm", 0.0)) for u in rep.unknowns)

    (fa, ua), (fb, ub) = said(a), said(b)
    assert [k for k, _ in fa] == [k for k, _ in fb]
    for (k, x), (_, y) in zip(fa, fb):
        assert x.keys() == y.keys(), k
        for n in x:
            if k[0] == "combined" and (n == "overlap_depth_mm" or "_worst_" in n):
                continue  # of the pose with the largest shared volume, and a part wholly inside another has many
            near = x["resolution_mm"] if "_clash_" in n and k[0] == "combined" else 0.02
            assert x[n] == pytest.approx(y[n], abs=near, rel=1e-3), (k, n)
    assert [u[:2] for u in ua] == [u[:2] for u in ub] and [u[2] for u in ua] == pytest.approx([u[2] for u in ub], abs=1e-3)


def _audit(monkeypatch, snap, late: str | None, checks=CHECKS, **kw):
    """late: the kernel does not answer for the slow pairs in the "short" time they get first, or "never" in the saved
    pose. None: no pair counts as slow."""
    stopped = []

    def run_capped(ctx, fn, tasks, cap, **_):
        mod, name = fn.rsplit(".", 1)
        out = []
        for t in tasks:
            if name == "overlap_task" and HEAVY(ctx, *t) and (late == "never" or late == "short" and cap < ctx.opt.exact_cap_s):
                stopped.append(t)
                out.append(parallel.TimedOut(cap))
            else:
                out.append(getattr(importlib.import_module(mod), name)(ctx, t))
        return out

    with monkeypatch.context() as m:
        m.setattr(parallel, "can_fork", lambda ctx: True)  # the time limits hold only for tasks in workers of their own
        m.setattr(parallel, "run_capped", run_capped)
        if late is None:
            m.setattr(shared, "heavy", lambda *_: False)
        rep = audit.run(snap, checks=checks, workers=1, **kw)
    assert bool(stopped) == (late is not None), "no pair was slow: this tests nothing"
    return rep


def _compare(monkeypatch, snap, **kw):
    """Audited with the short time run out, as with every pair asked alike. Returns that report."""
    want, got = _audit(monkeypatch, snap, None, **kw), _audit(monkeypatch, snap, "short", **kw)
    _same(got, want)
    never = _audit(monkeypatch, snap, "never", **kw)
    unknown = [set(u["parts"]) for u in never.unknowns]
    have = {(f["check"], *sorted(f["parts"])) for f in never.findings}
    for f in want.findings:
        if f["numbers"].get("overlap_depth_mm", 1.0) <= shared.TOUCH_FLOOR_MM:
            continue  # a small move frees the parts: known to be no deeper than that
        assert (f["check"], *sorted(f["parts"])) in have or any(set(f["parts"]) <= u for u in unknown), f["summary"]
    return got


def _dress(monkeypatch, how: str, part: str, z: float) -> None:
    """Every robot test_readable writes from here on has slow pairs. "limit lowered":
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
def test_slow_pairs_get_the_same_answers(tmp_path, monkeypatch, seed, how):
    _dress(monkeypatch, how, "plate", 0.0)
    _compare(monkeypatch, T._random_robot(tmp_path / "snapshot", seed))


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
    a = _compare(monkeypatch, s)
    (f,) = a.findings
    assert f["check"] == "combined" and f["numbers"]["overlap_depth_mm"] >= 4.99 and not a.unknowns


@pytest.mark.parametrize("how", ["limit lowered", "many faces", "freeform"])
@pytest.mark.parametrize("deep", [0.0, 0.002, 0.02, 0.05, 0.1, 0.3])
def test_a_thin_overlap_in_the_saved_pose_is_not_a_touch(tmp_path, monkeypatch, how, deep):
    """Two plates of 60 x 40 mm, one drawn into the other: thinner than the meshes can tell, but far from nothing."""
    _dress(monkeypatch, how, "low", -5.0)
    s = T._robot(tmp_path / "snapshot", {"low": box((0, 0, -5), (60, 40, 5)), "top": box((0, 0, 5 - deep), (60, 40, 9))},
                 [("Low:1", "low", T.EYE, None, True), ("Top:1", "top", T.EYE, None, False)])
    for focus in (None, ["Top:1"]):
        a = _compare(monkeypatch, s, checks=["interference"], focus=focus)
        assert [round(f["numbers"]["overlap_depth_mm"], 3) for f in a.findings] == ([deep] if deep else [])
