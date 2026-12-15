"""Beams and sections against hand-worked values (written out below)."""

import math

import pytest


def test_rectangle_section(run):
    # b = 10, h = 20: A = 200, I = b h^3 / 12 = 10 * 8000 / 12 = 6666.667, Z = I / 10 = 666.667
    v = run("section_rectangle", width_mm=10, height_mm=20)["values"]
    assert v["area_mm2"] == pytest.approx(200)
    assert v["I_mm4"] == pytest.approx(6666.6667, rel=1e-6)
    assert v["Z_mm3"] == pytest.approx(666.6667, rel=1e-6)


def test_round_and_tube_sections(run):
    # d = 10: I = pi 10^4 / 64 = 490.874, J = 981.748
    v = run("section_round", diameter_mm=10)["values"]
    assert v["I_mm4"] == pytest.approx(490.8739, rel=1e-6)
    assert v["J_mm4"] == pytest.approx(981.7477, rel=1e-6)
    # D = 20, wall 2 -> d = 16: I = pi (160000 - 65536) / 64 = 4636.99
    v = run("section_tube", outer_diameter_mm=20, wall_mm=2)["values"]
    assert v["I_mm4"] == pytest.approx(4636.99, rel=1e-5)
    v = run("section_general", area_mm2=50, I_mm4=1000, c_mm=5)["values"]
    assert v["Z_mm3"] == 200


def test_cantilever_point_tip(run):
    # P = 100 N at the tip of L = 100, rect 10 x 20: M = 10 000 N·mm,
    # sigma = M c / I = 10 000 * 10 / 6666.667 = 15.0 MPa; tau = 1.5 V / A = 0.75 MPa;
    # E = 2000: d = P L^3 / (3 E I) = 1e8 / (3 * 2000 * 6666.667) = 2.5 mm.
    out = run(
        "beam",
        support="cantilever",
        load_type="point",
        length_mm=100,
        load_N=100,
        section={"shape": "rectangle", "width_mm": 10, "height_mm": 20},
        allowable_MPa=45,
        modulus_MPa=2000,
        safety_factor=2,
    )
    v = out["values"]
    assert v["bending_stress_MPa"] == pytest.approx(15.0)
    assert v["shear_stress_MPa"] == pytest.approx(0.75)
    assert v["deflection_mm"] == pytest.approx(2.5)
    assert out["governing"] == "bending_stress"
    assert out["safety_factor"] == pytest.approx(3.0)
    assert out["status"] == "pass"
    assert any("point load at the free end" in a for a in out["assumptions"])


def test_status_bands(run):
    args = {
        "support": "cantilever",
        "load_type": "point",
        "length_mm": 100,
        "load_N": 100,
        "section": {"shape": "rectangle", "width_mm": 10, "height_mm": 20},
        "allowable_MPa": 45,
    }
    # SF 3.0 against 2.8 required: within 20% above -> borderline. Against 4: fail.
    assert run("beam", safety_factor=2.8, **args)["status"] == "borderline"
    assert run("beam", safety_factor=4, **args)["status"] == "fail"


def test_simply_supported_uniform(run):
    # W = 200 N over L = 200, round d = 10: M = W L / 8 = 5000 N·mm,
    # sigma = 5000 * 5 / 490.874 = 50.93 MPa; d = 5 W L^3 / (384 E I) with E = 200 000:
    # 5 * 200 * 8e6 / (384 * 2e5 * 490.874) = 0.21221 mm
    v = run(
        "beam",
        support="simply_supported",
        load_type="distributed",
        length_mm=200,
        load_N=200,
        section={"shape": "round", "diameter_mm": 10},
        allowable_MPa=200,
        modulus_MPa=200000,
        safety_factor=1.5,
    )["values"]
    assert v["bending_stress_MPa"] == pytest.approx(50.9296, rel=1e-5)
    assert v["max_shear_force_N"] == pytest.approx(100)
    assert v["deflection_mm"] == pytest.approx(0.212207, rel=1e-5)


def test_simply_supported_point_midspan_and_offset(run):
    # P = 100 at midspan of 200, rect 10 x 10 (I = 833.33): M = P L / 4 = 5000,
    # sigma = 5000 * 5 / 833.33 = 30 MPa; d = P L^3 / (48 E I) = 8e8 / (48 * 2000 * 833.33) = 10 mm
    base = {
        "support": "simply_supported",
        "load_type": "point",
        "length_mm": 200,
        "load_N": 100,
        "section": {"shape": "rectangle", "width_mm": 10, "height_mm": 10},
        "allowable_MPa": 100,
        "modulus_MPa": 2000,
        "safety_factor": 1.5,
    }
    v = run("beam", **base)["values"]
    assert v["bending_stress_MPa"] == pytest.approx(30.0)
    assert v["deflection_mm"] == pytest.approx(10.0)
    # Off-centre at a = 50: M = P a b / L = 100 * 50 * 150 / 200 = 3750; V = P * 150 / 200 = 75
    v = run("beam", load_position_mm=50, **base)["values"]
    assert v["max_moment_Nmm"] == pytest.approx(3750)
    assert v["max_shear_force_N"] == pytest.approx(75)


def test_cantilever_distributed_and_point_inside(run):
    sec = {"shape": "rectangle", "width_mm": 10, "height_mm": 20}
    # W = 100 over L = 100: d = W L^3 / (8 E I) = 1e8 / (8 * 2000 * 6666.667) = 0.9375
    v = run(
        "beam",
        support="cantilever",
        load_type="distributed",
        length_mm=100,
        load_N=100,
        section=sec,
        allowable_MPa=45,
        modulus_MPa=2000,
        safety_factor=2,
    )["values"]
    assert v["deflection_mm"] == pytest.approx(0.9375)
    assert v["max_moment_Nmm"] == pytest.approx(5000)
    # P at a = 50 of L = 100: tip d = P a^2 (3L - a) / (6 E I) = 100 * 2500 * 250 / (6 * 2000 * 6666.667)
    v = run(
        "beam",
        support="cantilever",
        load_type="point",
        length_mm=100,
        load_N=100,
        load_position_mm=50,
        section=sec,
        allowable_MPa=45,
        modulus_MPa=2000,
        safety_factor=2,
    )["values"]
    assert v["deflection_mm"] == pytest.approx(100 * 2500 * 250 / (6 * 2000 * 6666.6667), rel=1e-6)


def test_printed_beam_uses_across_layers_by_default(run):
    out = run(
        "beam",
        support="cantilever",
        load_type="point",
        length_mm=100,
        load_N=20,
        section={"shape": "rectangle", "width_mm": 10, "height_mm": 10},
        material="bambu_petg_basic",
        safety_factor=2,
    )
    # across: min(Z 35, 0.46 * 51 = 23.46) = 23.46 MPa
    assert out["checks"][0]["limit_MPa"] == pytest.approx(23.46)
    assert any("across the layers" in a for a in out["assumptions"])


def test_deflection_check(run):
    out = run(
        "beam",
        support="cantilever",
        load_type="point",
        length_mm=100,
        load_N=100,
        section={"shape": "rectangle", "width_mm": 10, "height_mm": 20},
        allowable_MPa=450,
        modulus_MPa=2000,
        safety_factor=2,
        max_deflection_mm=2,
    )
    assert out["status"] == "fail" and out["governing"] == "deflection"


def test_unit_consistency_scaling(run):
    # Scale every length by k at fixed load: stress ~ 1/k^2, deflection ~ 1/k (P L^3 / (E b h^3)).
    def go(k):
        return run(
            "beam",
            support="cantilever",
            load_type="point",
            length_mm=100 * k,
            load_N=50,
            section={"shape": "rectangle", "width_mm": 10 * k, "height_mm": 20 * k},
            allowable_MPa=1000,
            modulus_MPa=2000,
            safety_factor=1,
        )["values"]

    a, b = go(1), go(2)
    assert b["bending_stress_MPa"] == pytest.approx(a["bending_stress_MPa"] / 4)
    assert b["deflection_mm"] == pytest.approx(a["deflection_mm"] / 2)


def test_beam_edge_cases(fails):
    sec = {"shape": "rectangle", "width_mm": 10, "height_mm": 10}
    base = {
        "support": "cantilever",
        "load_type": "point",
        "section": sec,
        "allowable_MPa": 40,
        "safety_factor": 2,
    }
    fails("invalid_input", "beam", length_mm=0, load_N=10, **base)
    fails("negative_load", "beam", length_mm=100, load_N=-10, **base)
    fails("zero_load", "beam", length_mm=100, load_N=0, **base)
    fails("missing_input", "beam", length_mm=100, **base)
    fails(
        "missing_input",
        "beam",
        support="cantilever",
        load_type="point",
        section=sec,
        length_mm=100,
        load_N=10,
        safety_factor=2,
    )  # no material, no allowable
    fails("invalid_input", "beam", length_mm=100, load_N=10, load_position_mm=150, **base)
    fails("invalid_input", "section_tube", outer_diameter_mm=10, wall_mm=5)
    fails(
        "missing_input",
        "beam",
        support="cantilever",
        load_type="point",
        length_mm=100,
        load_N=10,
        section={"shape": "rectangle", "width_mm": 10},
        allowable_MPa=40,
        safety_factor=2,
    )
    fails("invalid_input", "beam", length_mm=100, load_N=10, **{**base, "safety_factor": 0.5})


def test_round_math_constant():
    assert math.isclose(math.pi * 10**4 / 64, 490.8738521234052)
