"""Closed-form checks of the audit's geometry helpers, drivetrain formulas, part kinds and rules."""

import math

import numpy as np
import pytest

from jig.audit import geom
from jig.audit.checks.drivetrain import belt_length, centre_for_length
from jig.audit.context import DofRange
from jig.testrobot.recipes import box, build, cyl_z


def solid(recipe):
    return geom.unwrap(build(recipe))


def test_distance_between_boxes():
    a = solid(box((0, 0, 0), (10, 10, 10)))
    b = solid(box((13, 0, 0), (20, 10, 10)))
    d = geom.distance(a, b)
    assert d.distance_mm == pytest.approx(3.0, abs=1e-9)
    assert not d.inside


def test_common_volume_and_depth_of_two_boxes():
    a = solid(box((0, 0, 0), (30, 30, 40)))
    b = solid(box((-50, -50, -10), (50, 50, 5)))  # a sits 5 mm into b
    vol, shp = geom.common(a, b)
    assert vol == pytest.approx(30 * 30 * 5, rel=1e-9)
    dep = geom.overlap_depth(a, b, shp)
    assert dep.exact
    assert dep.depth_mm == pytest.approx(5.0, abs=2e-3)
    assert dep.direction == pytest.approx([0, 0, 1], abs=1e-9)


def test_depth_finds_a_move_longer_than_the_overlap_extent():
    """A bar (z 100..110) through a post (top z 115): the overlap is 10 mm tall, but lifting the bar
    clears it only after 15 mm; across, the post is 40 mm wide. The smallest clearing move is 15 mm."""
    bar = solid(box((-100, -5, 100), (100, 5, 110)))
    post = solid(box((-20, -20, 0), (20, 20, 115)))
    _, shp = geom.common(bar, post)
    dep = geom.overlap_depth(bar, post, shp)
    assert dep.exact
    assert dep.depth_mm == pytest.approx(15.0, abs=2e-3)
    assert dep.direction == pytest.approx([0, 0, 1], abs=1e-9)
    moved = geom.translated(bar, dep.direction * (dep.depth_mm + 1e-3))
    assert geom.common(moved, post)[0] == pytest.approx(0.0, abs=1e-3)


def test_rounds_of_a_cylinder_and_a_bore():
    shaft = solid(cyl_z(0, 50, 3, 4, 4))
    rs = geom.rounds(shaft)
    assert len(rs) == 1
    r = rs[0]
    assert r.radius_mm == pytest.approx(4.0)
    assert r.convex
    assert abs(r.axis @ np.array([0, 0, 1.0])) == pytest.approx(1.0)
    off = r.origin[:2] - np.array([3, 4])
    assert np.linalg.norm(off) == pytest.approx(0.0, abs=1e-9)
    plate = geom.unwrap(build(box((-10, -10, 0), (10, 10, 5))))
    from build123d import Cylinder, Pos, Solid

    holed = Solid(plate) - Pos(0, 0, 2.5) * Cylinder(3, 10)
    bores = [x for x in geom.rounds(holed.wrapped) if not x.convex]
    assert len(bores) == 1 and bores[0].radius_mm == pytest.approx(3.0)


def test_belt_length_closed_form():
    # equal pulleys: two straight runs plus one full pulley circumference
    assert belt_length(100.0, 10.0, 10.0) == pytest.approx(200.0 + 2 * math.pi * 10.0)
    # unequal pulleys: the textbook open-belt length
    c, r1, r2 = 120.0, 20.0, 8.0
    want = 2 * math.sqrt(c * c - (r1 - r2) ** 2) + math.pi * (r1 + r2) + 2 * (r1 - r2) * math.asin((r1 - r2) / c)
    assert belt_length(c, r1, r2) == pytest.approx(want)
    assert centre_for_length(belt_length(c, r1, r2), r1, r2) == pytest.approx(c, abs=1e-9)
    assert centre_for_length(10.0, r1, r2) is None  # shorter than the pulleys alone


def test_dof_sweep_ranges():
    common = {"joint": "J", "dof": "rotation", "kind": "rotate", "axis": np.array([0, 0, 1.0]), "origin": np.zeros(3), "multi": False}
    assert DofRange(saved=30.0, lo=None, hi=None, limits="none", **common).sweep_range() == (-150.0, 210.0)
    assert DofRange(saved=0.0, lo=-10.0, hi=None, limits="min_only", **common).sweep_range() == (-10.0, 350.0)
    assert DofRange(saved=5.0, lo=5.0, hi=5.0, limits="both", **common).sweep_range() is None  # locked
    slide = dict(common, kind="slide", dof="slide")
    assert DofRange(saved=0.0, lo=0.0, hi=None, limits="min_only", **slide).sweep_range() is None  # open slide


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Spur Gear 40T Mod1", "gear"),
        ("Gearbox Housing", None),
        ("Motor Mount Plate", None),
        ("Drive Motor", "motor"),
        ("8mm REX Shaft (96mm)", "shaft"),
        ("Shaft Collar", "collar"),
        ("Timing Belt 120T", "belt"),
        ("Belt guard", None),
        ("Pulley Cover", None),
        ("Chain Guard", None),
        ("Servo Horn", None),
    ],
)
def test_kind_from_name(name, kind):
    from types import SimpleNamespace

    from jig.audit.kinds import kind_of

    assert kind_of(SimpleNamespace(name=name, part_number=None))[0] == kind


def test_tooth_count_and_belt_pitch_length_from_name():
    from types import SimpleNamespace

    from jig.audit import kinds

    belt = SimpleNamespace(name="HTD 5mm pitch belt 80 tooth", part_number=None)
    assert kinds.tooth_count(belt) == 80
    assert kinds.belt_pitch_mm(belt) == 5.0
    assert kinds.belt_pitch_length_mm(belt) == 400.0


def test_rules_are_read_from_the_rules_file():
    from jig.audit import load_rules

    r = load_rules()
    assert r["starting_size_mm"]["x"] == pytest.approx(18 * 25.4)
    assert sorted(r["expansion_mm"]["horizontal"]) == pytest.approx([18 * 25.4, 24 * 25.4])
    assert r["expansion_mm"]["height"] == pytest.approx(29 * 25.4)
    assert r["motors_max"]["value"] == 8 and r["servos_max"]["value"] == 8
    assert "ftc-rules" in r["source"]


def test_a_motor_counts_once_with_its_own_parts():
    """A motor modelled as "motor shaft" + "motor shield" under one assembly is one motor; two motors
    side by side in one assembly stay two (seen counted double on a real robot)."""
    from jig.audit.checks.rules import actuator_units

    names = {
        "Lift:1+Gearmotor A:1+motor shaft:1": "motor shaft:1",
        "Lift:1+Gearmotor A:1+motor shield:1": "motor shield:1",
        "Lift:1+Gearmotor B:1+motor shaft:1": "motor shaft:1",
        "Lift:1+Gearmotor B:1+motor shield:1": "motor shield:1",
        "Drive:1+Motor L:1": "Motor L:1",
        "Drive:1+Motor R:1": "Motor R:1",
        "Shooter:1+Motor:1": "Motor:1",
        "Shooter:1+Motor:1+motor shaft:1": "motor shaft:1",
    }

    def parent(o):
        return o.rsplit("+", 1)[0] if "+" in o else None

    units = actuator_units(sorted(names), names.get, parent)
    assert sorted(units) == ["Drive:1+Motor L:1", "Drive:1+Motor R:1", "Lift:1+Gearmotor A:1", "Lift:1+Gearmotor B:1", "Shooter:1+Motor:1"]
    assert sorted(units["Shooter:1+Motor:1"]) == ["Shooter:1+Motor:1", "Shooter:1+Motor:1+motor shaft:1"]
