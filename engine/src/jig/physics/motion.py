"""Motion: mass moment of inertia, arm gravity torque over an angle range, move times, and
linear slide forces with stage friction.

Inertia of simple shapes and the parallel-axis theorem: standard tables (e.g. Meriam and Kraige,
Engineering Mechanics: Dynamics, Appendix D). Arm torque and slide forces follow
plugin/skills/ftc-mechanisms/references/arms-and-wrists.md section 2 and linear-slides.md
section 3 (virtual work), with friction added per stage. Move time with a DC motor: the
first-order solution of J dw/dt = tau_s (1 - w/w_f) - tau_load.
"""

from __future__ import annotations

import math

from jig.core import JigError
from jig.physics._base import (
    Check,
    G,
    Result,
    calc,
    choice,
    load,
    non_negative,
    number,
    positive,
    required_sf,
)

INERTIA_SHAPES = {
    "point": ("radius_mm",),
    "rod_about_centre": ("length_mm",),
    "rod_about_end": ("length_mm",),
    "solid_cylinder": ("radius_mm",),
    "hollow_cylinder": ("inner_radius_mm", "outer_radius_mm"),
    "thin_ring": ("radius_mm",),
    "plate_about_centre": ("width_mm", "height_mm"),
    "solid_sphere": ("radius_mm",),
}

_INERTIA_FORMULA = {
    "point": "m r^2",
    "rod_about_centre": "m L^2 / 12",
    "rod_about_end": "m L^2 / 3",
    "solid_cylinder": "m r^2 / 2 (about its axis)",
    "hollow_cylinder": "m (ri^2 + ro^2) / 2 (about its axis)",
    "thin_ring": "m r^2 (about its axis)",
    "plate_about_centre": "m (a^2 + b^2) / 12 (axis normal to the plate)",
    "solid_sphere": "2 m r^2 / 5",
}


@calc("inertia", "motion")
def inertia(
    *,
    shape: str,
    mass_g: float,
    radius_mm: float | None = None,
    length_mm: float | None = None,
    inner_radius_mm: float | None = None,
    outer_radius_mm: float | None = None,
    width_mm: float | None = None,
    height_mm: float | None = None,
    offset_mm: float = 0.0,
) -> Result:
    """Mass moment of inertia of a simple shape, moved to a parallel axis if offset.

    Inputs:
    shape: point, rod_about_centre, rod_about_end, solid_cylinder, hollow_cylinder, thin_ring, plate_about_centre or solid_sphere
    mass_g: mass
    radius_mm: point, solid_cylinder, thin_ring, solid_sphere
    length_mm: rods
    inner_radius_mm: hollow_cylinder
    outer_radius_mm: hollow_cylinder
    width_mm: plate
    height_mm: plate
    offset_mm: distance from the shape's own axis (through its centre of mass) to the parallel axis of rotation; not for rod_about_end or point
    """
    choice("shape", shape, tuple(INERTIA_SHAPES))
    m = positive("mass_g", mass_g) / 1000.0
    given = {
        "radius_mm": radius_mm,
        "length_mm": length_mm,
        "inner_radius_mm": inner_radius_mm,
        "outer_radius_mm": outer_radius_mm,
        "width_mm": width_mm,
        "height_mm": height_mm,
    }
    need = INERTIA_SHAPES[shape]
    missing = [n for n in need if given[n] is None]
    if missing:
        raise JigError("missing_input", f"{shape} needs {', '.join(missing)}", missing=missing)
    v = {n: positive(n, given[n]) / 1000.0 for n in need}  # metres
    if shape == "point":
        j = m * v["radius_mm"] ** 2
    elif shape == "rod_about_centre":
        j = m * v["length_mm"] ** 2 / 12
    elif shape == "rod_about_end":
        j = m * v["length_mm"] ** 2 / 3
    elif shape == "solid_cylinder":
        j = m * v["radius_mm"] ** 2 / 2
    elif shape == "hollow_cylinder":
        if v["inner_radius_mm"] >= v["outer_radius_mm"]:
            raise JigError("invalid_input", "inner_radius_mm must be less than outer_radius_mm")
        j = m * (v["inner_radius_mm"] ** 2 + v["outer_radius_mm"] ** 2) / 2
    elif shape == "thin_ring":
        j = m * v["radius_mm"] ** 2
    elif shape == "plate_about_centre":
        j = m * (v["width_mm"] ** 2 + v["height_mm"] ** 2) / 12
    else:
        j = 2 * m * v["radius_mm"] ** 2 / 5
    off = non_negative("offset_mm", offset_mm) / 1000.0
    if off and shape in ("point", "rod_about_end"):
        raise JigError(
            "invalid_input", f"offset_mm does not apply to {shape}; use the distance itself"
        )
    j_total = j + m * off**2
    r = Result(
        formula=f"J = {_INERTIA_FORMULA[shape]}" + (" + m d^2 (parallel axis)" if off else "")
    )
    r.values = {"inertia_kgm2": j_total, "inertia_own_axis_kgm2": j}
    r.assumptions.append("uniform density; mass from the CAD or a scale, not the default material")
    return r


def _masses(masses: list) -> list[tuple[float, float]]:
    if not isinstance(masses, list) or not masses:
        raise JigError("missing_input", "masses needs at least one {mass_g, radius_mm}")
    out = []
    for i, item in enumerate(masses):
        if not isinstance(item, dict) or "mass_g" not in item or "radius_mm" not in item:
            raise JigError("invalid_input", f"masses[{i}] needs mass_g and radius_mm")
        out.append(
            (
                positive(f"masses[{i}].mass_g", item["mass_g"]) / 1000.0,
                non_negative(f"masses[{i}].radius_mm", item["radius_mm"]) / 1000.0,
            )
        )
    return out


@calc("arm_holding_torque", "motion")
def arm_holding_torque(
    *,
    masses: list,
    from_angle_deg: float,
    to_angle_deg: float,
    available_torque_Nm: float | None = None,
    safety_factor: float | None = None,
) -> Result:
    """Gravity torque about an arm's pivot over an angle range, worst case found.

    Inputs:
    masses: [{"mass_g": m, "radius_mm": distance of its centre of mass from the pivot}]
    from_angle_deg: start of travel, measured from horizontal (up positive)
    to_angle_deg: end of travel
    available_torque_Nm: torque available at the joint (e.g. stall x ratio x efficiency), for a check
    safety_factor: required available / gravity torque (repo default 3.33 = 30% of stall for a motor, 2.5 for a servo)
    """
    ms = _masses(masses)
    a0 = number("from_angle_deg", from_angle_deg)
    a1 = number("to_angle_deg", to_angle_deg)
    lo, hi = min(a0, a1), max(a0, a1)
    mr = sum(m * rr for m, rr in ms)
    if mr == 0:
        raise JigError("zero_load", "every mass sits on the pivot: no gravity torque")
    # |cos| peaks at multiples of 180°; check those inside the range and the ends.
    cands = [lo, hi] + [k * 180.0 for k in range(math.ceil(lo / 180), math.floor(hi / 180) + 1)]
    worst_angle = max(cands, key=lambda a: abs(math.cos(math.radians(a))))
    tau_max = G * mr * abs(math.cos(math.radians(worst_angle)))
    r = Result(formula="tau(theta) = g sum(m r) cos(theta), theta from horizontal")
    r.values = {
        "max_torque_Nm": tau_max,
        "worst_angle_deg": worst_angle,
        "torque_at_from_Nm": G * mr * math.cos(math.radians(a0)),
        "torque_at_to_Nm": G * mr * math.cos(math.radians(a1)),
        "sum_m_r_kgm": mr,
    }
    r.assumptions += [
        "static holding: acceleration and friction not included",
        (
            "every radius is measured to the pivot in the arm's plane; masses on one straight arm "
            "(for a wrist or four-bar, compute each pose separately)"
        ),
    ]
    if available_torque_Nm is not None or safety_factor is not None:
        if available_torque_Nm is None or safety_factor is None:
            raise JigError("missing_input", "a check needs available_torque_Nm and safety_factor")
        r.checks.append(
            Check(
                "gravity_torque",
                "Nm",
                tau_max,
                positive("available_torque_Nm", available_torque_Nm),
                required_sf(safety_factor),
                "given by the caller",
            )
        )
    return r


@calc("motion_profile", "motion")
def motion_profile(*, distance_mm: float, time_s: float) -> Result:
    """Peak speed and acceleration of a triangular (accelerate then brake) move.

    Inputs:
    distance_mm: travel
    time_s: time for the whole move
    """
    d = positive("distance_mm", distance_mm) / 1000.0
    t = positive("time_s", time_s)
    r = Result(formula="triangular profile: v_peak = 2d/t, a = 4d/t^2")
    r.values = {"peak_speed_mm_s": 2 * d / t * 1000.0, "acceleration_m_s2": 4 * d / t**2}
    r.assumptions.append("constant acceleration to the midpoint, constant braking after")
    return r


@calc("move_time", "motion")
def move_time(
    *,
    inertia_kgm2: float,
    angle_deg: float,
    stall_torque_Nm: float | None = None,
    free_speed_rpm: float | None = None,
    load_torque_Nm: float = 0.0,
    net_torque_Nm: float | None = None,
) -> Result:
    """Time to rotate a load through an angle, with a DC motor curve or a constant torque.

    Inputs:
    inertia_kgm2: inertia at the joint (motor and gearbox inertia not included unless added)
    angle_deg: angle to turn
    stall_torque_Nm: motor stall torque at the joint (after reductions), for the motor model
    free_speed_rpm: motor free speed at the joint, for the motor model
    load_torque_Nm: constant opposing torque (friction, average gravity) for the motor model; give 0 explicitly to ignore
    net_torque_Nm: constant net torque instead of a motor (from rest, no speed limit)
    """
    J = positive("inertia_kgm2", inertia_kgm2)
    th = math.radians(positive("angle_deg", angle_deg))
    r = Result(formula="")
    if net_torque_Nm is not None:
        tq = load("net_torque_Nm", net_torque_Nm)
        alpha = tq / J
        t = math.sqrt(2 * th / alpha)
        r.formula = "constant torque from rest: alpha = T/J, t = sqrt(2 theta / alpha)"
        r.values = {
            "time_s": t,
            "angular_accel_rad_s2": alpha,
            "end_speed_rpm": alpha * t * 60 / (2 * math.pi),
        }
        r.assumptions.append("constant torque, starts at rest, no speed limit, no braking")
        return r
    if stall_torque_Nm is None or free_speed_rpm is None:
        raise JigError(
            "missing_input",
            "give stall_torque_Nm and free_speed_rpm, or net_torque_Nm",
            missing_one_of=["stall_torque_Nm+free_speed_rpm", "net_torque_Nm"],
        )
    ts = positive("stall_torque_Nm", stall_torque_Nm)
    wf = positive("free_speed_rpm", free_speed_rpm) * 2 * math.pi / 60
    tl = non_negative("load_torque_Nm", load_torque_Nm)
    if tl >= ts:
        raise JigError(
            "will_not_move",
            "load_torque_Nm is at or above stall: the joint will not move",
            load_torque_Nm=tl,
            stall_torque_Nm=ts,
        )
    tau_m = J * wf / ts  # mechanical time constant
    w_ss = wf * (1 - tl / ts)

    def angle(t: float) -> float:
        return w_ss * (t - tau_m * (1 - math.exp(-t / tau_m)))

    hi = tau_m + th / w_ss * 2 + 1e-9
    while angle(hi) < th:
        hi *= 2
    lo = 0.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if angle(mid) < th:
            lo = mid
        else:
            hi = mid
    t = (lo + hi) / 2
    r.formula = (
        "J dw/dt = tau_s(1 - w/w_f) - tau_L: w(t) = w_ss(1 - e^(-t/tm)), "
        "theta(t) = w_ss(t - tm(1 - e^(-t/tm))), tm = J w_f / tau_s"
    )
    r.values = {
        "time_s": t,
        "time_constant_s": tau_m,
        "steady_speed_rpm": w_ss * 60 / (2 * math.pi),
        "end_speed_rpm": w_ss * (1 - math.exp(-t / tau_m)) * 60 / (2 * math.pi),
    }
    r.assumptions += [
        (
            "motor at full power from rest for the whole move: no braking, no current limit, no "
            "controller ramp, so a real move takes longer"
        ),
        "rotor and gearbox inertia not included unless added to inertia_kgm2",
        "load torque constant over the move",
    ]
    return r


@calc("slide_force", "motion")
def slide_force(
    *,
    stage_masses_g: list,
    stage_friction_N: list,
    rigging: str,
    orientation: str,
    acceleration_m_s2: float,
    spool_radius_mm: float | None = None,
    available_torque_Nm: float | None = None,
    safety_factor: float | None = None,
) -> Result:
    """Force at the spool or pulley of a multi-stage linear slide, with stage friction.

    Inputs:
    stage_masses_g: mass carried by each moving stage, first stage first (the last includes the end effector and game piece)
    stage_friction_N: friction force of each stage's bearings or slides, same order; give 0 explicitly to ignore
    rigging: cascade or continuous
    orientation: vertical or horizontal
    acceleration_m_s2: acceleration of the spool line (cascade) or of the moving group (continuous)
    spool_radius_mm: spool or pulley pitch radius, for torque
    available_torque_Nm: torque available at the spool, for a check
    safety_factor: required safety factor, for the check
    """
    choice("rigging", rigging, ("cascade", "continuous"))
    choice("orientation", orientation, ("vertical", "horizontal"))
    if not isinstance(stage_masses_g, list) or not stage_masses_g:
        raise JigError("missing_input", "stage_masses_g needs at least one stage")
    if not isinstance(stage_friction_N, list) or len(stage_friction_N) != len(stage_masses_g):
        raise JigError(
            "invalid_input",
            "stage_friction_N needs one value per stage",
            stages=len(stage_masses_g),
        )
    ms = [positive(f"stage_masses_g[{i}]", m) / 1000.0 for i, m in enumerate(stage_masses_g)]
    fs = [non_negative(f"stage_friction_N[{i}]", f) for i, f in enumerate(stage_friction_N)]
    a = non_negative("acceleration_m_s2", acceleration_m_s2)
    g = G if orientation == "vertical" else 0.0
    if rigging == "cascade":
        F = sum(k * (m * (g + k * a) + f) for k, (m, f) in enumerate(zip(ms, fs, strict=True), 1))
        hold = sum(k * m * g for k, m in enumerate(ms, 1))
        formula = "cascade, virtual work: F = sum k (m_k (g + k a) + f_k)"
    else:
        F = sum(ms) * (g + a) + sum(fs)
        hold = sum(ms) * g
        formula = "continuous, worst case (stage 1 moving with everything): F = M (g + a) + sum f"
    if F == 0:
        raise JigError("zero_load", "no gravity, acceleration or friction: the force is zero")
    r = Result(formula=formula + " (linear-slides.md section 3)")
    r.values = {"spool_force_N": F, "holding_force_N": hold}
    r.assumptions += [
        "rigid stages, inextensible string or belt, friction constant per stage",
        "stage k moves k times the spool speed (cascade)"
        if rigging == "cascade"
        else "all stages move together at the spool speed",
    ]
    if spool_radius_mm is not None:
        rad = positive("spool_radius_mm", spool_radius_mm) / 1000.0
        r.values["spool_torque_Nm"] = F * rad
        r.values["holding_torque_Nm"] = hold * rad
        if available_torque_Nm is not None or safety_factor is not None:
            if available_torque_Nm is None or safety_factor is None:
                raise JigError(
                    "missing_input", "a check needs available_torque_Nm and safety_factor"
                )
            r.checks.append(
                Check(
                    "spool_torque",
                    "Nm",
                    F * rad,
                    positive("available_torque_Nm", available_torque_Nm),
                    required_sf(safety_factor),
                    "given by the caller",
                )
            )
    elif available_torque_Nm is not None:
        raise JigError(
            "missing_input", "a torque check needs spool_radius_mm", missing=["spool_radius_mm"]
        )
    return r
