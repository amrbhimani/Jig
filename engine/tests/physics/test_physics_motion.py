"""Inertia, arm torque, move time and slide forces against hand-worked values."""

import math

import pytest


def test_inertia_shapes(run):
    # rod 300 g, 400 mm about its end: m L^2 / 3 = 0.3 * 0.16 / 3 = 0.016 kg m^2
    assert run("inertia", shape="rod_about_end", mass_g=300, length_mm=400)["values"][
        "inertia_kgm2"
    ] == pytest.approx(0.016)
    # solid cylinder 200 g, r 50 mm: 0.2 * 0.0025 / 2 = 2.5e-4
    assert run("inertia", shape="solid_cylinder", mass_g=200, radius_mm=50)["values"][
        "inertia_kgm2"
    ] == pytest.approx(2.5e-4)
    # parallel axis: rod 300 g, 400 mm about centre (0.004) + 0.3 * 0.2^2 (0.012) = 0.016
    assert run("inertia", shape="rod_about_centre", mass_g=300, length_mm=400, offset_mm=200)[
        "values"
    ]["inertia_kgm2"] == pytest.approx(0.016)
    # plate 100 g, 30 x 40 mm: 0.1 * (0.0009 + 0.0016) / 12
    assert run("inertia", shape="plate_about_centre", mass_g=100, width_mm=30, height_mm=40)[
        "values"
    ]["inertia_kgm2"] == pytest.approx(0.1 * 0.0025 / 12)


def test_inertia_errors(fails):
    fails("missing_input", "inertia", shape="thin_ring", mass_g=100)
    fails("invalid_input", "inertia", shape="point", mass_g=100, radius_mm=10, offset_mm=5)
    fails("invalid_input", "inertia", shape="rod_about_end", mass_g=0, length_mm=10)


def test_arm_worked_example(run):
    # arms-and-wrists.md: 0.40 kg at 0.18 m and 0.10 kg at 0.32 m: g * 0.104
    # (the reference uses g = 9.81 and gets 1.020 N·m; standard g 9.80665 gives 1.0199)
    out = run(
        "arm_holding_torque",
        masses=[{"mass_g": 400, "radius_mm": 180}, {"mass_g": 100, "radius_mm": 320}],
        from_angle_deg=-30,
        to_angle_deg=60,
        available_torque_Nm=6.708,
        safety_factor=3.33,
    )
    assert out["values"]["max_torque_Nm"] == pytest.approx(1.020, abs=0.001)
    assert out["values"]["worst_angle_deg"] == 0
    assert out["status"] == "pass"  # 6.708 / 1.0199 = 6.58
    # range 30..60: worst at 30°, 1.0199 cos 30 = 0.8833
    v = run(
        "arm_holding_torque",
        masses=[{"mass_g": 400, "radius_mm": 180}, {"mass_g": 100, "radius_mm": 320}],
        from_angle_deg=30,
        to_angle_deg=60,
    )["values"]
    assert v["max_torque_Nm"] == pytest.approx(0.8833, abs=1e-3)


def test_motion_profile(run):
    # linear-slides.md: 700 mm in 0.6 s: 2.33 m/s peak, 7.78 m/s^2
    v = run("motion_profile", distance_mm=700, time_s=0.6)["values"]
    assert v["peak_speed_mm_s"] == pytest.approx(2333.33, rel=1e-4)
    assert v["acceleration_m_s2"] == pytest.approx(7.7778, rel=1e-4)


def test_move_time_constant_torque(run):
    # J = 0.01, T = 1: alpha = 100 rad/s^2; 90° = pi/2: t = sqrt(2 * 1.5708 / 100) = 0.17725 s
    v = run("move_time", inertia_kgm2=0.01, angle_deg=90, net_torque_Nm=1)["values"]
    assert v["time_s"] == pytest.approx(0.177245, rel=1e-5)


def test_move_time_motor_curve(run, fails):
    j, ts, wf_rpm, th = 0.02, 2.0, 100.0, 90.0
    v = run(
        "move_time",
        inertia_kgm2=j,
        angle_deg=th,
        stall_torque_Nm=ts,
        free_speed_rpm=wf_rpm,
        load_torque_Nm=0.5,
    )["values"]
    wf = wf_rpm * 2 * math.pi / 60
    tm = j * wf / ts
    wss = wf * (1 - 0.5 / ts)
    t = v["time_s"]
    # theta(t) from the closed form must equal the requested angle
    assert wss * (t - tm * (1 - math.exp(-t / tm))) == pytest.approx(math.radians(th), rel=1e-6)
    assert v["time_constant_s"] == pytest.approx(tm)
    # slower than a constant-torque move at the full stall torque
    fast = run("move_time", inertia_kgm2=j, angle_deg=th, net_torque_Nm=ts)["values"]
    assert t > fast["time_s"]
    fails(
        "will_not_move",
        "move_time",
        inertia_kgm2=j,
        angle_deg=th,
        stall_torque_Nm=1,
        free_speed_rpm=100,
        load_torque_Nm=1,
    )


def test_slide_worked_example(run):
    # linear-slides.md cascade, 3 stages (0.15, 0.15, 0.75 kg), spool accel 2.59 m/s^2:
    # 1*0.15*(g + 2.59) + 2*0.15*(g + 5.18) + 3*0.75*(g + 7.77) = 45.9 N
    v = run(
        "slide_force",
        stage_masses_g=[150, 150, 750],
        stage_friction_N=[0, 0, 0],
        rigging="cascade",
        orientation="vertical",
        acceleration_m_s2=2.59,
        spool_radius_mm=13,
    )["values"]
    assert v["spool_force_N"] == pytest.approx(45.9, abs=0.05)
    assert v["holding_force_N"] == pytest.approx(26.5, abs=0.05)
    assert v["spool_torque_Nm"] == pytest.approx(45.9 * 0.013, abs=1e-3)
    # continuous worst case: 1.05 * (g + 7.78) = 18.47 N
    v = run(
        "slide_force",
        stage_masses_g=[150, 150, 750],
        stage_friction_N=[0, 0, 0],
        rigging="continuous",
        orientation="vertical",
        acceleration_m_s2=7.78,
    )["values"]
    assert v["spool_force_N"] == pytest.approx(18.47, abs=0.01)


def test_slide_friction_and_horizontal(run, fails):
    # horizontal cascade, 2 stages, friction 2 N each, a = 1: 1*(0.2*1 + 2) + 2*(0.3*2 + 2) = 7.4
    v = run(
        "slide_force",
        stage_masses_g=[200, 300],
        stage_friction_N=[2, 2],
        rigging="cascade",
        orientation="horizontal",
        acceleration_m_s2=1,
    )["values"]
    assert v["spool_force_N"] == pytest.approx(7.4)
    fails(
        "invalid_input",
        "slide_force",
        stage_masses_g=[200, 300],
        stage_friction_N=[2],
        rigging="cascade",
        orientation="horizontal",
        acceleration_m_s2=1,
    )
    fails(
        "missing_input",
        "slide_force",
        stage_masses_g=[200],
        rigging="cascade",
        orientation="horizontal",
        acceleration_m_s2=1,
    )
