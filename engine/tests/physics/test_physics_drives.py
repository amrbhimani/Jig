"""Belts and gears against hand-worked values, and the spec section 5 worked example."""

import pytest


def test_htd_16t_pitch_diameter_matches_gobilda(run):
    # d = z p / pi = 16 * 5 / pi = 25.4648 mm; goBILDA 3417 16T publishes 25.46 mm
    v = run("belt_tension_from_torque", torque_Nm=0.51, pulley_teeth=16, profile="HTD_5M")["values"]
    assert v["pitch_diameter_mm"] == pytest.approx(25.46, abs=0.01)
    # Te = T / r = 510 N·mm / 12.7324 mm = 40.055 N
    assert v["effective_tension_N"] == pytest.approx(40.055, rel=1e-4)


def test_gt2_60t_matches_vendor(run):
    v = run("belt_tension_from_torque", torque_Nm=1, pulley_teeth=60, profile="GT2_2mm")["values"]
    assert v["pitch_diameter_mm"] == pytest.approx(38.2, abs=0.05)


def test_belt_capacity_unknown_without_test(run):
    out = run("belt_tension_from_torque", torque_Nm=1, pulley_teeth=20, pitch_mm=2)
    assert out["status"] == "info"
    assert out["unknowns"]


def test_pretension_hookes_law(run):
    # T = strain E A = 0.005 * 9.2 * 30 = 1.38 N; 0.005 * 33.6 * 30 = 5.04 N; 0.005 * 1190 * 30 = 178.5 N
    v = run("printed_belt_pretension", short_percent=0.5, area_mm2=30, tpu_grade="any_95a")[
        "values"
    ]
    assert v["tension_min_N"] == pytest.approx(1.38)
    assert v["tension_max_N"] == pytest.approx(5.04)
    v = run(
        "printed_belt_pretension", short_percent=0.5, area_mm2=30, tpu_grade="bambu_tpu_for_ams"
    )["values"]
    assert v["tension_max_N"] == pytest.approx(178.5)


def test_grade_without_youngs_modulus_is_refused(fails):
    fails(
        "unknown_value",
        "printed_belt_pretension",
        short_percent=0.5,
        area_mm2=30,
        tpu_grade="overture_tpu",
    )


def test_spec_section_5_example(run):
    """Spec section 5: 'Belt tension at 0.5% short is about 15 N against 0.51 N·m available at
    the shaft.' Belt data from printed-belts.md: 30 mm² section (12 mm finned HTD 5M), 16T pulley.

    Available pull at the 16T pitch radius: 510 / 12.732 = 40.06 N.
    With the sourced 95A grades (9.2 to 33.6 MPa) the pretension is 1.38 to 5.04 N, not 15 N:
    margin 40.06 / 5.04 = 7.9. 15 N needs E = 15 / (0.005 * 30) = 100 MPa, which no sourced
    95A grade has; at 100 MPa the margin is 40.06 / 15 = 2.67 (the spec's "margin > 2").
    Bambu TPU for AMS (1190 MPa) gives 178.5 N, which fails (margin 0.22).
    """
    common = {
        "short_percent": 0.5,
        "area_mm2": 30,
        "shaft_torque_Nm": 0.51,
        "pulley_teeth": 16,
        "profile": "HTD_5M",
        "safety_factor": 2,
    }
    soft = run("belt_pretension_vs_motor", tpu_grade="any_95a", **common)
    assert soft["values"]["available_pull_N"] == pytest.approx(40.055, rel=1e-4)
    assert soft["values"]["pretension_max_N"] == pytest.approx(5.04)
    assert soft["safety_factor"] == pytest.approx(40.055 / 5.04, rel=1e-4)
    assert soft["status"] == "pass"
    # 15 N is not reproduced by any sourced 95A grade
    for g in soft["values"]["by_grade"].values():
        assert g["tension_N"] < 15 * 0.5
    at_100 = run("belt_pretension_vs_motor", modulus_MPa=100, **common)
    assert at_100["value"] == pytest.approx(15.0)
    assert at_100["safety_factor"] == pytest.approx(2.67, abs=0.01)
    hard = run("belt_pretension_vs_motor", tpu_grade="bambu_tpu_for_ams", **common)
    assert hard["status"] == "fail"
    assert hard["safety_factor"] == pytest.approx(0.2244, abs=1e-3)


def test_belt_shortening_limits(run, fails):
    out = run("printed_belt_pretension", short_percent=2, area_mm2=30, tpu_grade="bambu_tpu_95a")
    assert any("2%-short" in a for a in out["assumptions"])
    fails(
        "invalid_input",
        "printed_belt_pretension",
        short_percent=0,
        area_mm2=30,
        tpu_grade="bambu_tpu_95a",
    )
    fails(
        "invalid_input",
        "printed_belt_pretension",
        short_percent=50,
        area_mm2=30,
        tpu_grade="bambu_tpu_95a",
    )


def test_belt_tooth_shear(run):
    # 16T HTD 5M, 0.51 N·m: Te = 40.055 N; wrap 180° -> floor(8) = 8 teeth;
    # tau = 40.055 / (8 * 2 * 12) = 0.2086 MPa; Bambu TPU 95A tensile 29.6, shear 14.8
    out = run(
        "belt_tooth_shear",
        torque_Nm=0.51,
        pulley_teeth=16,
        wrap_deg=180,
        belt_width_mm=12,
        tooth_root_mm=2,
        profile="HTD_5M",
        tpu_grade="bambu_tpu_95a",
        safety_factor=3,
    )
    assert out["values"]["teeth_in_mesh"] == 8
    assert out["value"] == pytest.approx(40.055 / 192, rel=1e-4)
    assert out["limit"] == pytest.approx(14.8)


def test_gear_forces(run):
    # T = 1 N·m, z = 20, m = 1: d = 20 mm, Wt = 2T/d = 100 N, Wr = 100 tan 20 = 36.397 N
    v = run("gear_forces", torque_Nm=1, teeth=20, module_mm=1, pressure_angle_deg=20)["values"]
    assert v["tangential_force_N"] == pytest.approx(100)
    assert v["radial_force_N"] == pytest.approx(36.397, rel=1e-4)
    assert v["total_force_N"] == pytest.approx(106.418, rel=1e-4)


def test_lewis(run):
    # Wt = 100 N, F = 10, m = 1, Y(20T) = 0.322: sigma = 100 / (10 * 1 * 0.322) = 31.06 MPa
    out = run(
        "lewis_bending",
        torque_Nm=1,
        teeth=20,
        module_mm=1,
        face_width_mm=10,
        pressure_angle_deg=20,
        allowable_MPa=60,
        safety_factor=1.5,
    )
    assert out["value"] == pytest.approx(31.056, rel=1e-3)
    # with speed: V = pi * 0.020 * 600 / 60 = 0.6283 m/s, Kv = (6.1 + V) / 6.1 = 1.1030
    out = run(
        "lewis_bending",
        torque_Nm=1,
        teeth=20,
        module_mm=1,
        face_width_mm=10,
        pressure_angle_deg=20,
        allowable_MPa=60,
        safety_factor=1.5,
        speed_rpm=600,
    )
    assert out["values"]["Kv"] == pytest.approx(1.10300, rel=1e-4)
    # 14.5° pressure angle: form factor not sourced -> unknown
    out = run(
        "lewis_bending",
        torque_Nm=1,
        teeth=20,
        module_mm=1,
        face_width_mm=10,
        pressure_angle_deg=14.5,
        allowable_MPa=60,
        safety_factor=1.5,
    )
    assert out["status"] == "unknown"


def test_ratio_chain(run, fails):
    # 16 -> 48 at 0.95, 20 -> 40 at 0.90: G = 3 * 2 = 6, eta = 0.855
    v = run(
        "ratio_chain",
        stages=[
            {"driver_teeth": 16, "driven_teeth": 48, "efficiency_ratio": 0.95},
            {"driver_teeth": 20, "driven_teeth": 40, "efficiency_ratio": 0.90},
        ],
        input_speed_rpm=300,
        input_torque_Nm=1,
    )["values"]
    assert v["ratio"] == pytest.approx(6)
    assert v["output_speed_rpm"] == pytest.approx(50)
    assert v["output_torque_Nm"] == pytest.approx(6 * 0.855)
    fails("missing_input", "ratio_chain", stages=[{"driver_teeth": 16, "driven_teeth": 48}])
