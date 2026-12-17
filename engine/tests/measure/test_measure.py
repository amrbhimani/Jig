"""jig.measure against closed-form values."""

import math
from pathlib import Path

import pytest

from jig import measure as m

PARTS = Path(__file__).parents[2] / "examples" / "parts"


@pytest.fixture(scope="module")
def plate():
    from build123d import Box, Cylinder, Location

    p = Box(40, 30, 5) - Location((-10, 0, 0)) * Cylinder(2.2, 5) - Location((10, 0, 0)) * Cylinder(2.2, 5)
    return p.moved(Location((0, 0, 2.5)))


def test_volume_bbox_counts(plate):
    v = 40 * 30 * 5 - 2 * math.pi * 2.2**2 * 5
    assert m.volume(plate)["volume_mm3"] == pytest.approx(v, rel=1e-9)
    bb = m.bounding_box(plate)["bbox_mm"]
    assert bb["min"] == pytest.approx([-20, -15, 0]) and bb["size"] == pytest.approx([40, 30, 5])
    assert m.counts(plate)["faces"] == 8


def test_mass_properties_box():
    from build123d import Box

    b = Box(10, 20, 30)
    mp = m.mass_properties(b, 1.0)
    assert mp["mass_g"] == pytest.approx(6.0)
    assert mp["com_mm"] == pytest.approx([0, 0, 0], abs=1e-9)
    ixx = 6.0 / 12 * (20**2 + 30**2)
    assert mp["inertia_g_mm2"][0][0] == pytest.approx(ixx)
    assert mp["inertia_g_mm2"][2][2] == pytest.approx(6.0 / 12 * (10**2 + 20**2))


def test_holes_plate(plate):
    h = m.holes(plate)
    assert h["count"] == 2
    for hole in h["holes"]:
        assert hole["diameter_mm"] == pytest.approx(4.4) and hole["depth_mm"] == pytest.approx(5) and hole["through"]
        assert hole["axis"] == pytest.approx([0, 0, -1]) and hole["position_mm"][2] == pytest.approx(5)


def test_holes_counterbore_and_blind():
    s = m.load_shape(PARTS / "motor-plate.yaml")
    holes = m.holes(s)["holes"]
    assert len(holes) == 9
    cb = [h for h in holes if "counterbore" in h]
    assert len(cb) == 4
    assert cb[0]["counterbore"]["diameter_mm"] == pytest.approx(7.5) and cb[0]["counterbore"]["depth_mm"] == pytest.approx(3)
    assert {round(abs(c), 6) for h in cb for c in h["position_mm"][:2]} == {8.0}
    fence = m.holes(m.load_shape(PARTS / "fence-wall.yaml"))["holes"]
    assert len(fence) == 4 and all(h["through"] for h in fence)  # through the 4 mm end plate
    assert fence[0]["axis"] == pytest.approx([-1, 0, 0]) and fence[0]["depth_mm"] == pytest.approx(4)
    from build123d import Box, Cylinder, Location

    blind = Box(20, 20, 10) - Location((0, 0, 3.5)) * Cylinder(1.5, 3)  # from the top face 5 down to 2
    h = m.holes(blind)["holes"]
    assert len(h) == 1 and not h[0]["through"] and h[0]["depth_mm"] == pytest.approx(3)
    assert h[0]["position_mm"] == pytest.approx([0, 0, 5]) and h[0]["axis"] == pytest.approx([0, 0, -1])


def test_slots_and_grooves_are_not_holes():
    assert m.holes(m.load_shape(PARTS / "pulley-blank.yaml"))["count"] == 0  # hex bore, grooves
    assert m.holes(m.load_shape(PARTS / "motor-bracket.yaml"))["count"] == 15  # slots excluded


def test_countersink_listed():
    holes = m.holes(m.load_shape(PARTS / "electronics-cup.yaml"))["holes"]
    assert len(holes) == 2
    assert holes[0]["countersink"]["diameter_mm"] == pytest.approx(6.4) and holes[0]["countersink"]["angle_deg"] == pytest.approx(90)


def test_distance_and_inside(plate):
    from build123d import Box, Location

    other = Location((0, 0, 12)) * Box(5, 5, 4)  # bottom at z = 10
    d = m.min_distance(plate, other)
    assert d["distance_mm"] == pytest.approx(5)
    touching = m.min_distance(plate, Location((0, 0, 6)) * Box(5, 5, 2))
    assert touching["distance_mm"] == pytest.approx(0) and touching["overlap"]["touching_only"]
    assert m.point_inside(plate, (0, 0, 2.5))["inside"]
    assert m.point_inside(plate, (-10, 0, 2.5))["where"] == "outside"  # in a hole
    assert m.point_inside(plate, (0, 0, 5))["where"] == "on_surface"


def test_min_wall():
    w = m.min_wall(m.load_shape(PARTS / "motor-bracket.yaml"))
    assert w["min_wall_mm"] == pytest.approx(2.6, abs=1e-6)  # grid hole to slot
    w = m.min_wall(m.load_shape(PARTS / "motor-plate.yaml"))
    true = math.hypot(8, 8) - 7 - 3.75  # shaft hole to head pocket
    assert w["min_wall_mm"] == pytest.approx(true, abs=1e-6) and w["refined"]  # exact, not the grid's upper bound
    assert w["sampled_min_wall_mm"] >= w["min_wall_mm"]


def test_min_wall_between_samples():
    """A thin place between grid samples: the exact face distance finds it."""
    import build123d as bd

    b = bd.Box(20, 20, 10) - bd.Pos(10 - 2.8 - 4, 0.37, 0) * bd.Cylinder(4, 12)
    w = m.min_wall(b, spacing_mm=3.0)
    assert w["sampled_min_wall_mm"] > 2.81 and w["min_wall_mm"] == pytest.approx(2.8, abs=1e-6)


def test_section(plate):
    s = m.section(plate, (0, 0, 2.5), (0, 0, 1))
    a_hole = math.pi * 2.2**2
    assert s["area_mm2"] == pytest.approx(40 * 30 - 2 * a_hole)
    i_y = 30 * 40**3 / 12 - 2 * (math.pi * 2.2**4 / 4 + a_hole * 100)  # about the v (Y) axis
    assert s["I_v_mm4"] == pytest.approx(i_y)
    assert s["I_u_mm4"] == pytest.approx(40 * 30**3 / 12 - 2 * math.pi * 2.2**4 / 4)
    assert s["centroid_mm"] == pytest.approx([0, 0, 2.5], abs=1e-9)


def test_cli_measure(capsys):
    import json

    from jig.cli import main

    assert main(["measure", str(PARTS / "spacer.yaml"), "--density", "1.27", "--holes", "--section", "z=4"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["mass_g"] > 0 and out["sections"][0]["area_mm2"] == pytest.approx(
        math.pi / 4 * (10**2 - 5.2**2), rel=1e-6)
    assert out["holes"][0]["diameter_mm"] == pytest.approx(5.2)


def test_cli_build(capsys, tmp_path):
    import json

    from jig.cli import main

    step = tmp_path / "b.step"
    assert main(["build", str(PARTS / "motor-bracket.yaml"), "--set", "plate_t=5", "--step", str(step)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["bbox_mm"][5] == pytest.approx(25) and step.is_file()
    assert main(["build", str(PARTS / "motor-bracket.yaml"), "--set", "nope=1"]) == 1
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "unknown_param"


def test_hole_ids_follow_centre_order_and_ends_span_the_depth():
    out = m.holes(m.load_shape(PARTS / "motor-bracket.yaml"))["holes"]
    assert [h["id"] for h in out] == [f"H{i}" for i in range(1, 16)]
    keys = [tuple(round(v, 3) for v in h["center_mm"]) for h in out]
    assert keys == sorted(keys)
    for h in out:
        a, b = h["ends_mm"]
        assert math.dist(a, b) == pytest.approx(h["depth_mm"])
        assert [(x + y) / 2 for x, y in zip(a, b)] == pytest.approx(h["center_mm"])
