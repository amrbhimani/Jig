"""Friction, springs, elastic bands and fins against hand-worked values."""

import math

import pytest


def test_friction(run):
    out = run(
        "sliding_friction",
        normal_N=10,
        friction_coefficient_ratio=0.5,
        available_force_N=20,
        safety_factor=2,
    )
    assert out["values"]["friction_force_N"] == pytest.approx(5)
    assert out["safety_factor"] == pytest.approx(4)
    assert run("rolling_resistance", normal_N=100, rolling_coefficient_ratio=0.02)["values"][
        "rolling_force_N"
    ] == pytest.approx(2)


def test_friction_needs_coefficient(fails):
    fails("missing_input", "sliding_friction", normal_N=10)


def test_spring(run):
    # k = 2 N/mm, 50 -> 60 mm: 20 N, plus 3 N initial tension
    assert run("spring_force", stiffness_N_per_mm=2, free_length_mm=50, length_mm=60)["values"][
        "force_N"
    ] == pytest.approx(20)
    assert run(
        "spring_force", stiffness_N_per_mm=2, free_length_mm=50, length_mm=60, initial_tension_N=3
    )["values"]["force_N"] == pytest.approx(23)
    out = run(
        "spring_force", stiffness_N_per_mm=2, free_length_mm=50, length_mm=60, max_length_mm=58
    )
    assert out["status"] == "fail"


def test_surgical_tubing(run, fails):
    # E = 1 MPa, OD 6 ID 3: A = pi (36 - 9) / 4 = 21.206 mm^2; 100 -> 150 mm: strain 0.5,
    # F = 1 * 21.206 * 0.5 = 10.603 N
    v = run(
        "elastic_band_force",
        free_length_mm=100,
        stretched_length_mm=150,
        modulus_MPa=1,
        outer_diameter_mm=6,
        inner_diameter_mm=3,
    )["values"]
    assert v["force_N"] == pytest.approx(math.pi * 27 / 8, rel=1e-6)
    v = run(
        "elastic_band_force",
        free_length_mm=100,
        stretched_length_mm=150,
        stiffness_N_per_mm=0.2,
        strands=2,
    )["values"]
    assert v["force_N"] == pytest.approx(20)
    fails("missing_input", "elastic_band_force", free_length_mm=100, stretched_length_mm=150)
    fails(
        "invalid_input",
        "elastic_band_force",
        free_length_mm=100,
        stretched_length_mm=90,
        stiffness_N_per_mm=1,
    )


def test_fin_bending(run):
    # L 30, t 1.5, w 10, tip pushed 3 mm, E 9.2: I = 10 * 3.375 / 12 = 2.8125 mm^4,
    # F = 3 E I d / L^3 = 3 * 9.2 * 2.8125 * 3 / 27000 = 0.008625 N,
    # sigma = 3 E t d / (2 L^2) = 3 * 9.2 * 1.5 * 3 / 1800 = 0.069 MPa
    out = run(
        "fin_bending",
        length_mm=30,
        thickness_mm=1.5,
        width_mm=10,
        deflection_mm=3,
        tpu_grade="bambu_tpu_95a",
        safety_factor=3,
    )
    v = out["values"]
    assert v["tip_force_max_N"] == pytest.approx(0.008625)
    assert v["root_stress_max_MPa"] == pytest.approx(0.069)
    assert out["limit"] == pytest.approx(29.6)
    assert out["status"] == "pass"
    big = run(
        "fin_bending",
        length_mm=30,
        thickness_mm=1.5,
        width_mm=10,
        deflection_mm=10,
        tpu_grade="any_95a",
    )
    assert big["warnings"]
    assert big["values"]["tip_force_max_N"] > big["values"]["tip_force_min_N"]
