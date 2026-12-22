"""jig.audit.slices: the poses of two joints in which two parts can come near each other. At random poses
outside the rectangles it gives, the parts are farther apart than the window."""

from __future__ import annotations

import numpy as np
import pytest

from jig.audit import contact, slices
from jig.audit.context import Ctx, Options
from jig.audit.sweep import motion_matrix
from jig.snapshot import transforms as tf
from jig.snapshot.loader import load
from jig.snapshot.models import Joint, RotateDof, SlideDof, SourceDocument
from jig.testrobot.definition import BodyDef, MaterialDef, OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import box
from jig.testrobot.write import write_robot

ALU = "Aluminium 5052"


@pytest.fixture(scope="module")
def robot(tmp_path_factory):
    """A turning arm that carries a wrist (its axis moves with the arm), a slide beside them, and posts."""
    def part(pid, solid):
        return PartDef(id=pid, name=pid.title(), bodies=[BodyDef(name="Body1", material=ALU, solid=solid)])

    def occ(name, m=None, **kw):
        return OccurrenceDef(id=name, name=name, part=name.lower(), placement=tf.to_flat(np.eye(4) if m is None else m), **kw)

    out = tmp_path_factory.mktemp("slices") / "snapshot"
    turn = lambda name, one, two, x, value, lo, hi: Joint(name=name, type="revolute", occurrence_one=one, occurrence_two=two, dofs=[
        RotateDof(axis=(0, 0, 1), origin_mm=(x, 0, 0), value_deg=value, min_deg=lo, max_deg=hi, limits="both")])
    write_robot(RobotDef(
        name="two", documents=[SourceDocument(key="root", name="two", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=[part("base", box((-5, -5, -40), (5, 5, -30))), part("arm", box((5, -5, 0), (100, 5, 10))), part("wrist", box((-5, -4, 12), (50, 4, 20))),
               part("car", box((-10, -10, 0), (10, 10, 20))), part("post", box((-4, -4, 0), (4, 4, 30))), part("away", box((400, 0, 0), (410, 10, 10)))],
        occurrences=[occ("Base", grounded=True), occ("Arm"), occ("Wrist", tf.translation(95, 0, 0)), occ("Car", tf.translation(60, 45, 0)),
                     occ("Post", tf.translation(-60, 110, 0), grounded=True), occ("Away", grounded=True)],
        joints=[turn("Swing", "Arm", "Base", 0, 10.0, -90, 200), turn("Bend", "Arm", "Wrist", 95, 0.0, -120, 120),  # the arm first: it turns the wrist by the inverse
                Joint(name="Slide", type="slider", occurrence_one="Car", occurrence_two="Base", dofs=[
                    SlideDof(axis=(1, 0, 0), value_mm=0.0, min_mm=-80, max_mm=60, limits="both")])]), out, imported_at="2026-12-16T00:00:00Z")
    return load(out)


@pytest.mark.parametrize("lo, hi, saved", [(-90, 200, 10), (0, 90, 90), (None, 5, 5), (3, None, 3), (None, None, 40), (0, 0.5, 0.2), (-720, 700, 0)])
def test_the_step_that_shows_the_axis_stays_within_the_limits(lo, hi, saved):
    from types import SimpleNamespace

    from jig.audit import reach

    x = saved + reach._step(SimpleNamespace(lo=lo, hi=hi, saved=saved))
    assert abs(x - saved) >= 0.3 and abs(x - saved) <= 90 and (lo is None or x >= lo) and (hi is None or x <= hi)


@pytest.mark.parametrize("j1, j2, a, b", [("Swing", "Bend", "Wrist", "Post"), ("Swing", "Bend", "Wrist", "Away"), ("Swing", "Slide", "Arm", "Car"), ("Bend", "Slide", "Wrist", "Car")])
def test_the_parts_are_far_apart_outside_what_is_left(robot, j1, j2, a, b):
    ctx = Ctx(robot, Options(workers=1))
    contact.clear_caches()
    d1, d2 = (next(d for d in ctx.dofs() if d.joint == j) for j in (j1, j2))
    r1, r2 = d1.sweep_range(), d2.sweep_range()
    v1, v2 = [ctx.speed_bound(d, [o], np.full(3, -200.0), np.full(3, 200.0)) for d, o in ((d1, a), (d2, a if a in ctx.moved_by(d2.joint) else b))]
    window = 3.0
    left = slices.left(ctx, d1, d2, a, b, v1, v2, r1, r2, window)
    if b == "Away":
        assert left == []
    else:
        assert left and sum((p[1] - p[0]) * (q[1] - q[0]) for p, q in left) < 0.6 * (r1[1] - r1[0]) * (r2[1] - r2[0])
        assert slices.left(ctx, d1, d2, a, b, v1, v2, r1, r2, window, most=1)
    rng = np.random.default_rng(3)
    near = 0
    for x, y in zip(rng.uniform(*r1, 250), rng.uniform(*r2, 250)):
        pl = ctx.placements_for([a, b], motion_matrix(ctx, d2, y, motion_matrix(ctx, d1, x)))
        d = contact.distance(ctx, a, b, pl[a], pl[b], window).distance_mm
        near += d <= window
        assert d > window or any(p[0] <= x <= p[1] and q[0] <= y <= q[1] for p, q in left), (x, y, d)
    assert (near > 0) == (b != "Away")
