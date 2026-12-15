"""Motor and servo curves, checked against the worked examples in motors-and-servos.md and
arms-and-wrists.md."""

import pytest


def test_5203_curve(run):
    # 19.2:1: 24.3 kg·cm * 0.0980665 = 2.38302 N·m; 312 rpm = 32.673 rad/s; P = 2.383 * 32.673 / 4
    v = run("motor_curve", motor="gobilda_5203_19_2")["values"]
    assert v["stall_torque_Nm"] == pytest.approx(2.38302, rel=1e-5)
    assert v["free_speed_rad_s"] == pytest.approx(32.6726, rel=1e-5)
    assert v["peak_power_W"] == pytest.approx(19.46, abs=0.02)  # table: 19.5 W


def test_arm_example_operating_point(run):
    # arms-and-wrists.md: 5203 50.9:1 (6.708 N·m) holding 1.020 N·m: 15% of stall,
    # current 0.25 + 0.15 * 8.95 = 1.6 A, about 99 rpm while lifting.
    out = run(
        "motor_operating_point", motor="gobilda_5203_50_9", load_torque_Nm=1.020, safety_factor=3.33
    )
    v = out["values"]
    assert v["load_fraction_of_stall_ratio"] == pytest.approx(0.1521, abs=1e-3)
    assert v["current_per_motor_A"] == pytest.approx(1.61, abs=0.01)
    assert v["speed_rpm"] == pytest.approx(99.2, abs=0.1)
    assert out["status"] == "pass"


def test_external_reduction_needs_efficiency(run, fails):
    fails(
        "missing_input",
        "motor_operating_point",
        motor="gobilda_5203_19_2",
        load_torque_Nm=1,
        safety_factor=2,
        gear_ratio=3,
    )
    # 2.383 * 3 * 0.95 = 6.79 N·m at the arm (arms-and-wrists.md table)
    v = run(
        "motor_operating_point",
        motor="gobilda_5203_19_2",
        load_torque_Nm=1.02,
        safety_factor=3.33,
        gear_ratio=3,
        efficiency_ratio=0.95,
    )["values"]
    assert v["stall_torque_Nm"] == pytest.approx(6.79, abs=0.01)


def test_voltage_scaling(run):
    v12 = run("motor_curve", motor="gobilda_5203_5_2")["values"]
    v11 = run("motor_curve", motor="gobilda_5203_5_2", voltage_V=11)["values"]
    assert v11["stall_torque_Nm"] == pytest.approx(v12["stall_torque_Nm"] * 11 / 12)
    assert v11["free_speed_rpm"] == pytest.approx(1150 * 11 / 12)


def test_stalled_load(run):
    out = run("motor_operating_point", motor="rev_core_hex", load_torque_Nm=4, safety_factor=2)
    assert out["status"] == "fail"
    assert out["values"]["speed_rpm"] == 0
    assert any("current" in u for u in out["unknowns"])  # Core Hex free current not published


def test_servo_at_hub_voltage(run):
    # Axon MAX MK2 at 5 V uses the 4.8 V row: 28 kg·cm = 2.7459 N·m; 1.020 N·m is 37%:
    # SF 2.692 against 2.5 required is inside the 20% band -> borderline, plus a current warning.
    out = run(
        "servo_check", servo="axon_max_mk2", voltage_V=5, load_torque_Nm=1.020, safety_factor=2.5
    )
    assert out["limit"] == pytest.approx(2.7459, rel=1e-4)
    assert out["status"] == "borderline"
    assert any("servo power module" in w for w in out["warnings"])


def test_servo_without_low_voltage_rating_is_unknown(run):
    out = run(
        "servo_check",
        servo="rev_smart_robot_servo",
        voltage_V=5,
        load_torque_Nm=0.3,
        safety_factor=2.5,
    )
    assert out["status"] == "unknown"


def test_motor_table_lists_everything(run):
    v = run("motor_table")["values"]
    assert "gobilda_5203_188" in v["motors"]
    assert v["servos"]["gobilda_2000_torque"]["4.8V"]["stall_torque_Nm"] == pytest.approx(
        1.6867, rel=1e-4
    )


def test_custom_motor_requires_both_ratings(fails):
    fails("missing_input", "motor_curve", stall_torque_Nm=1)
