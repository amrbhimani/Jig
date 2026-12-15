"""Bolts, inserts, bearing on printed holes and bolt groups against hand-worked values."""

import pytest

from jig.physics._base import data


def _as(size):
    return data("fasteners")["stress_area_mm2"][size]["value"]


def _cls(name):
    return data("fasteners")["property_classes"][name]


def test_bolt_tension(run):
    # M4 class 8.8, 1000 N: sigma = F / As = 1000 / 8.78 = 113.9 MPa against Sp = 580 MPa
    out = run("bolt_tension", size="M4", property_class="8.8", load_N=1000, safety_factor=2)
    assert _as("M4") == pytest.approx(8.78)
    assert out["value"] == pytest.approx(1000 / 8.78, rel=1e-6)
    assert out["limit"] == pytest.approx(_cls("8.8")["proof_MPa"])
    assert out["safety_factor"] == pytest.approx(_cls("8.8")["proof_MPa"] * 8.78 / 1000)


def test_bolt_shear(run):
    # M4 8.8, one plane, threads in the plane: 0.6 * 800 * 8.78 = 4214 N
    out = run("bolt_shear", size="M4", property_class="8.8", load_N=1000, safety_factor=2)
    c = _cls("8.8")
    assert out["limit"] == pytest.approx(c["shear_alpha_v"] * c["tensile_MPa"] * 8.78)
    two = run(
        "bolt_shear",
        size="M4",
        property_class="8.8",
        load_N=1000,
        safety_factor=2,
        shear_planes=2,
        threads_in_shear_plane=False,
    )
    # shank: pi 4^2 / 4 = 12.566 mm^2, two planes
    assert two["limit"] == pytest.approx(
        c["shear_alpha_v"] * c["tensile_MPa"] * 12.5664 * 2, rel=1e-4
    )


def test_unknown_bolt(fails):
    fails(
        "unknown_name", "bolt_tension", size="M7", property_class="8.8", load_N=10, safety_factor=2
    )
    fails(
        "unknown_name", "bolt_tension", size="M4", property_class="9.9", load_N=10, safety_factor=2
    )


def test_bearing_on_printed_hole(run):
    # F 200 N, d 4, t 5: 200 / 20 = 10 MPa; PETG across layers 23.46 -> SF 2.346
    out = run(
        "bolt_bearing_printed",
        load_N=200,
        bolt_diameter_mm=4,
        thickness_mm=5,
        material="bambu_petg_basic",
        safety_factor=2,
    )
    assert out["value"] == pytest.approx(10)
    assert out["safety_factor"] == pytest.approx(2.346)
    assert out["status"] == "borderline"  # 2.346 < 2 * 1.2


def test_insert_pullout(run):
    # CNC Kitchen PETG ruthex insert: 119 kg * 9.80665 = 1167.0 N; 400 N -> SF 2.92
    out = run(
        "insert_pullout",
        size="M3",
        method="heat_set_insert",
        material="bambu_petg_basic",
        load_N=400,
        safety_factor=2,
    )
    assert out["limit"] == pytest.approx(119 * 9.80665)
    assert out["status"] == "pass"
    # infill below 100%: the tests do not apply
    out = run(
        "insert_pullout",
        size="M3",
        method="heat_set_insert",
        material="PETG",
        load_N=400,
        safety_factor=2,
        infill_percent=40,
    )
    assert out["status"] == "unknown"
    # M4: no test
    out = run(
        "insert_pullout",
        size="M4",
        method="heat_set_insert",
        material="PLA",
        load_N=400,
        safety_factor=2,
    )
    assert out["status"] == "unknown"


def test_insert_torque_out(run):
    # screw into PLA strips at about 1 N·m; 0.8 N·m tightening -> SF 1.25, fails 2
    out = run(
        "insert_torque_out",
        size="M3",
        method="screw_into_plastic",
        material="PLA",
        torque_Nm=0.8,
        safety_factor=2,
    )
    assert out["limit"] == 1.0 and out["status"] == "fail"


def test_bolt_group_offset_load(run):
    # bolts at (-20, 0) and (20, 0); 100 N straight down (270°) acting at x = 100.
    # direct 50 N each; moment 100 N x 100 mm = 10 000 N·mm; sum r^2 = 800;
    # torsional share 10 000 * 20 / 800 = 250 N, vertical: right bolt 50 + 250 = 300 N.
    out = run(
        "bolt_group",
        bolts_mm=[[-20, 0], [20, 0]],
        force_N=100,
        force_point_mm=[100, 0],
        force_direction_deg=270,
        bolt_capacity_N=900,
        safety_factor=2,
    )
    v = out["values"]
    assert v["max_bolt_force_N"] == pytest.approx(300)
    assert sorted(v["bolt_forces_N"]) == pytest.approx([200, 300])
    assert out["safety_factor"] == pytest.approx(3)


def test_bolt_group_concentric(run):
    # force through the centroid: shared equally, 4 bolts, 100 N -> 25 N each
    v = run(
        "bolt_group",
        bolts_mm=[[0, 0], [16, 0], [0, 16], [16, 16]],
        force_N=100,
        force_point_mm=[8, 8],
        force_direction_deg=0,
    )["values"]
    assert v["bolt_forces_N"] == pytest.approx([25, 25, 25, 25])


def test_bolt_group_needs_capacity_for_check(fails):
    fails(
        "missing_input",
        "bolt_group",
        bolts_mm=[[0, 0], [16, 0]],
        force_N=100,
        force_point_mm=[8, 0],
        force_direction_deg=90,
        safety_factor=2,
    )
    fails(
        "invalid_input",
        "bolt_group",
        bolts_mm=[[0, 0]],
        force_N=100,
        force_point_mm=[8, 0],
        force_direction_deg=90,
    )
