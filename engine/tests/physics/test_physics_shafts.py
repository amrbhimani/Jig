"""Shafts, printed bores, keys and bearing loads against hand-worked values."""

import math

import pytest


def test_round_torsion(run):
    # tau = 16 T / (pi d^3) = 16 * 10 000 / (pi * 512) = 99.47 MPa
    out = run(
        "shaft_torsion",
        shape="round",
        diameter_mm=8,
        torque_Nm=10,
        allowable_MPa=400,
        safety_factor=1.5,
    )
    assert out["value"] == pytest.approx(99.472, rel=1e-4)
    assert out["limit"] == pytest.approx(0.5 * 400)  # allowable_MPa given: treated as non-metal


def test_hex_and_d_torsion(run, fails):
    # hex 7 across flats as a 7 mm round: 16 * 5000 / (pi * 343) = 74.24 MPa
    out = run(
        "shaft_torsion",
        shape="hex",
        across_flats_mm=7,
        torque_Nm=5,
        allowable_MPa=400,
        safety_factor=1.5,
    )
    assert out["value"] == pytest.approx(74.24, rel=1e-3)
    out = run(
        "shaft_torsion",
        shape="d_shaft",
        diameter_mm=6,
        flat_to_round_mm=5.5,
        torque_Nm=1,
        allowable_MPa=400,
        safety_factor=1.5,
    )
    assert out["value"] == pytest.approx(16000 / (math.pi * 5.5**3))
    fails(
        "missing_input",
        "shaft_torsion",
        shape="hex",
        torque_Nm=1,
        allowable_MPa=400,
        safety_factor=2,
    )


def test_hex_bore_printed(run):
    # AF 7, L 10, T 1 N·m: flats p = 6 T / (s^2 L) = 6000 / 490 = 12.245 MPa;
    # corners tau = T / (2 pi Rc^2 L), Rc = 7 / sqrt3 = 4.0415: 1000 / (2 pi 16.333 10) = 0.9744
    out = run(
        "hex_bore_printed",
        across_flats_mm=7,
        engagement_mm=10,
        torque_Nm=1,
        material="bambu_petg_basic",
        direction="along",
        safety_factor=2,
    )
    v = out["values"]
    assert v["flat_peak_pressure_MPa"] == pytest.approx(12.2449, rel=1e-4)
    assert v["corner_shear_MPa"] == pytest.approx(0.97442, rel=1e-4)
    assert out["governing"] == "bore_bearing_pressure"
    assert out["safety_factor"] == pytest.approx(51 / 12.2449, rel=1e-4)


def test_d_bore_printed(run):
    # d 6, flat-to-round 5.5: centre to flat 2.5, flat width c = 2 sqrt(9 - 6.25) = 3.3166;
    # p = 12 T / (c^2 L) = 12 * 500 / (11 * 10) = 54.55 MPa -> fails PETG across layers
    out = run(
        "d_bore_printed",
        diameter_mm=6,
        flat_to_round_mm=5.5,
        engagement_mm=10,
        torque_Nm=0.5,
        material="bambu_petg_basic",
        safety_factor=2,
    )
    assert out["value"] == pytest.approx(54.545, rel=1e-4)
    assert out["status"] == "fail"


def test_key(run):
    # T 10 N·m, d 10: F = 2000 N; key 3 x 3 x 10: tau = 2000/30 = 66.67, hub bearing 2000/15 = 133.3
    out = run(
        "key_drive",
        torque_Nm=10,
        shaft_diameter_mm=10,
        key_width_mm=3,
        key_height_mm=3,
        key_length_mm=10,
        key_allowable_MPa=400,
        hub_allowable_MPa=300,
        safety_factor=1.5,
    )
    v = out["values"]
    assert v["key_shear_MPa"] == pytest.approx(66.667, rel=1e-4)
    assert v["hub_bearing_MPa"] == pytest.approx(133.33, rel=1e-4)


def test_bearing_reactions(run, fails):
    # span 40, 100 N at 10: R_B = 25, R_A = 75; overhang 100 N at 60: R_B = 150, R_A = -50
    v = run("bearing_load", span_mm=40, loads=[{"position_mm": 10, "force_N": 100}])["values"]
    assert (v["reaction_A_N"], v["reaction_B_N"]) == pytest.approx((75, 25))
    v = run("bearing_load", span_mm=40, loads=[{"position_mm": 60, "force_N": 100}])["values"]
    assert (v["reaction_A_N"], v["reaction_B_N"]) == pytest.approx((-50, 150))
    out = run(
        "bearing_load",
        span_mm=40,
        loads=[{"position_mm": 60, "force_N": 100}],
        static_rating_N=600,
        safety_factor=2,
    )
    assert out["safety_factor"] == pytest.approx(4)
    fails(
        "missing_input",
        "bearing_load",
        span_mm=40,
        loads=[{"position_mm": 60, "force_N": 100}],
        safety_factor=2,
    )
    fails("zero_load", "bearing_load", span_mm=40, loads=[{"position_mm": 60, "force_N": 0}])


def test_metal_shaft_and_named_bearing(run):
    # REV 5 mm hex (SUS303 annealed, yield 172): shear yield 0.577 * 172 = 99.24 MPa;
    # 1 N·m on the 5 mm inscribed round: 16000 / (pi 125) = 40.74 MPa -> SF 2.436
    out = run(
        "shaft_torsion",
        shape="hex",
        across_flats_mm=5,
        torque_Nm=1,
        material="stainless_303_annealed",
        safety_factor=2,
    )
    assert out["limit"] == pytest.approx(0.577 * 172)
    assert out["value"] == pytest.approx(16000 / (math.pi * 125))
    # 608 bearing C0r 1370 N (NSK), 150 N max reaction -> SF 9.13
    out = run(
        "bearing_load",
        span_mm=40,
        loads=[{"position_mm": 60, "force_N": 100}],
        bearing="608",
        safety_factor=2,
    )
    assert out["limit"] == 1370 and out["safety_factor"] == pytest.approx(1370 / 150)
    # 6700 is not sourced: refused, not guessed
    from jig.core import JigError

    with pytest.raises(JigError):
        run(
            "bearing_load",
            span_mm=40,
            loads=[{"position_mm": 60, "force_N": 100}],
            bearing="6700",
            safety_factor=2,
        )


def test_class_12_9_shear_is_unknown(run):
    out = run("bolt_shear", size="M4", property_class="12.9", load_N=500, safety_factor=2)
    assert out["status"] == "unknown"
