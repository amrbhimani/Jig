"""Belts and gears: belt tension from torque, printed-belt pretension, tension against motor
torque, belt tooth shear, gear tooth forces, the Lewis bending check, and ratio chains.

Belt pitch diameter d = z p / pi (Gates manuals). Effective tension Te = T / r. Printed-belt
pretension: Hooke's law, T = strain x E x A, as in plugin/skills/ftc-print/references/tpu.md
section 4. Gear forces: Wt = 2T/d, Wr = Wt tan(phi). Lewis: sigma = Kv Wt / (F m Y), metric form
of the Lewis equation in Shigley, Mechanical Engineering Design, ch. 14, with the form factor Y of Shigley Table 14-2.
"""

from __future__ import annotations

import itertools
import math
from typing import Any

from jig.core import JigError
from jig.physics._base import (
    Check,
    Result,
    calc,
    data,
    fraction,
    load,
    number,
    positive,
    required_sf,
)
from jig.physics.materials import shear_allowable, strength


def _pitch(pitch_mm: float | None, profile: str | None) -> tuple[float, str]:
    if profile is not None:
        prof = data("belts")["profiles"]
        if profile not in prof:
            raise JigError(
                "unknown_name", f"belt profile {profile!r} not in the data", options=sorted(prof)
            )
        return float(prof[profile]["pitch_mm"]), prof[profile]["source"]
    if pitch_mm is None:
        raise JigError(
            "missing_input",
            "give pitch_mm or profile (e.g. HTD_5M, GT2_2mm)",
            missing_one_of=["pitch_mm", "profile"],
        )
    return positive("pitch_mm", pitch_mm), "given by the caller"


def pitch_diameter(teeth: int, pitch: float) -> float:
    return teeth * pitch / math.pi


def _teeth(name: str, v: Any) -> int:
    n = number(name, v)
    if n != int(n) or n < 3:
        raise JigError("invalid_input", f"{name} must be a whole number of at least 3", value=v)
    return int(n)


@calc("belt_tension_from_torque", "belts")
def belt_tension_from_torque(
    *,
    torque_Nm: float,
    pulley_teeth: int,
    pitch_mm: float | None = None,
    profile: str | None = None,
    belt_capacity_N: float | None = None,
    safety_factor: float | None = None,
) -> Result:
    """Effective belt tension (tight side minus slack side) from the torque on a pulley.

    Inputs:
    torque_Nm: torque on the pulley
    pulley_teeth: tooth count of that pulley
    pitch_mm: belt pitch (or give profile)
    profile: GT2_2mm, GT2_3mm, HTD_3M or HTD_5M
    belt_capacity_N: working tension the belt may carry, if known (vendor or test), for a check
    safety_factor: required safety factor, for the check
    """
    T = load("torque_Nm", torque_Nm)
    z = _teeth("pulley_teeth", pulley_teeth)
    p, _src = _pitch(pitch_mm, profile)
    d = pitch_diameter(z, p)
    te = T * 1000.0 / (d / 2)
    r = Result(formula="Te = T / r, r = z p / (2 pi)")
    r.values = {"pitch_diameter_mm": d, "effective_tension_N": te}
    r.assumptions.append("torque passes through the belt at the pitch radius")
    if belt_capacity_N is not None or safety_factor is not None:
        if belt_capacity_N is None or safety_factor is None:
            raise JigError(
                "missing_input",
                "a belt check needs belt_capacity_N and safety_factor",
                missing=[
                    n
                    for n, v in (
                        ("belt_capacity_N", belt_capacity_N),
                        ("safety_factor", safety_factor),
                    )
                    if v is None
                ],
            )
        r.checks.append(
            Check(
                "effective_tension",
                "N",
                te,
                positive("belt_capacity_N", belt_capacity_N),
                required_sf(safety_factor),
                "given by the caller",
            )
        )
    else:
        r.unknowns.append(
            "belt tension capacity: no published load test of printed belts exists; give "
            "belt_capacity_N from a test to check"
        )
    return r


def _tpu_moduli(tpu_grade: str | None, modulus_MPa: float | None) -> list[tuple[str, float, str]]:
    """(name, modulus, source) for a grade, a group of grades, or a given modulus."""
    if modulus_MPa is not None:
        return [("given", positive("modulus_MPa", modulus_MPa), "given by the caller")]
    if tpu_grade is None:
        raise JigError(
            "missing_input",
            "give tpu_grade (or a group such as any_95a) or modulus_MPa",
            missing_one_of=["tpu_grade", "modulus_MPa"],
        )
    db = data("tpu")
    if tpu_grade in db["groups"]:
        names = db["groups"][tpu_grade]["members"]
    elif tpu_grade in db["grades"]:
        names = [tpu_grade]
    else:
        raise JigError(
            "unknown_material",
            f"{tpu_grade!r} is not a TPU grade or group",
            options=sorted(db["grades"]) + sorted(db["groups"]),
        )
    out = []
    for n in names:
        g = db["grades"][n]
        if g["modulus_MPa"] is None:
            raise JigError(
                "unknown_value",
                f"{g['name']}: the sheet gives no Young's modulus (only a 100% modulus, which is "
                "not usable at belt strains); measure it with the strip test and pass modulus_MPa",
                grade=n,
            )
        out.append((n, float(g["modulus_MPa"]), g["source"]))
    return out


def _pretension(
    short_percent: float, area_mm2: float, tpu_grade: str | None, modulus_MPa: float | None
) -> tuple[list[tuple[str, float, float, str]], list[str]]:
    sp = positive("short_percent", short_percent)
    if sp >= 10:
        raise JigError(
            "invalid_input", "short_percent is in percent and must be under 10", value=sp
        )
    a = positive("area_mm2", area_mm2)
    strain = sp / 100.0
    rows = [(n, e, strain * e * a, src) for n, e, src in _tpu_moduli(tpu_grade, modulus_MPa)]
    notes = [
        (
            f"belt printed {sp:g}% short: pitch length = teeth x pitch / (1 + {strain:g}), so it is "
            f"stretched by a strain of {strain:g} when fitted"
        ),
        (
            "linear elastic at the datasheet Young's modulus (TPU is non-linear; fine at strains "
            "this small)"
        ),
        "area includes teeth and fin roots, not only the backing (printed-belts.md)",
        "fixed centres; the stretch is shared evenly round the loop; no creep relaxation counted",
    ]
    if sp > 1.0:
        notes.append(
            "more than 1% short: the team rule is never above 1% without a strip test; a "
            "2%-short belt stalled a motor"
        )
    return rows, notes


@calc("printed_belt_pretension", "belts")
def printed_belt_pretension(
    *,
    short_percent: float,
    area_mm2: float,
    tpu_grade: str | None = None,
    modulus_MPa: float | None = None,
) -> Result:
    """Static tension in a printed TPU belt printed shorter than its path (T = strain x E x A).

    Inputs:
    short_percent: how much shorter than nominal it is printed, e.g. 0.5
    area_mm2: belt cross-section carrying tension, teeth and fin roots included (12 mm finned HTD 5M: about 30)
    tpu_grade: TPU grade name, or a group: any_95a (unlabelled 95A spool) or any_tpu
    modulus_MPa: measured Young's modulus (strip test: E = 51 / stretch_mm), overrides tpu_grade
    """
    rows, notes = _pretension(short_percent, area_mm2, tpu_grade, modulus_MPa)
    r = Result(formula="T = strain x E x A (Hooke's law)")
    r.values = {
        "tension_min_N": min(t for _, _, t, _ in rows),
        "tension_max_N": max(t for _, _, t, _ in rows),
        "by_grade": {n: {"modulus_MPa": e, "tension_N": t} for n, e, t, _ in rows},
    }
    r.assumptions += notes
    if len(rows) > 1:
        r.assumptions.append("spool grade unknown: softest and stiffest grade of the group shown")
    return r


@calc("belt_pretension_vs_motor", "belts")
def belt_pretension_vs_motor(
    *,
    short_percent: float,
    area_mm2: float,
    shaft_torque_Nm: float,
    pulley_teeth: int,
    safety_factor: float,
    tpu_grade: str | None = None,
    modulus_MPa: float | None = None,
    pitch_mm: float | None = None,
    profile: str | None = None,
) -> Result:
    """Printed-belt pretension against the belt pull the motor can make at the driving pulley.

    Inputs:
    short_percent: how much shorter than nominal the belt is printed, e.g. 0.5
    area_mm2: belt section carrying tension, teeth and fin roots included
    shaft_torque_Nm: torque available at the driving pulley's shaft
    pulley_teeth: driving pulley tooth count
    safety_factor: required ratio of available pull to pretension
    tpu_grade: TPU grade or group (any_95a, any_tpu)
    modulus_MPa: measured Young's modulus, overrides tpu_grade
    pitch_mm: belt pitch (or give profile)
    profile: GT2_2mm, GT2_3mm, HTD_3M or HTD_5M
    """
    rows, notes = _pretension(short_percent, area_mm2, tpu_grade, modulus_MPa)
    T = load("shaft_torque_Nm", shaft_torque_Nm)
    z = _teeth("pulley_teeth", pulley_teeth)
    p, _src = _pitch(pitch_mm, profile)
    req = required_sf(safety_factor)
    d = pitch_diameter(z, p)
    pull = T * 1000.0 / (d / 2)
    worst = max(rows, key=lambda row: row[2])
    r = Result(
        formula="available pull = T / r; pretension = strain x E x A; SF = pull / pretension"
    )
    r.values = {
        "pitch_diameter_mm": d,
        "available_pull_N": pull,
        "pretension_min_N": min(t for _, _, t, _ in rows),
        "pretension_max_N": worst[2],
        "governing_grade": worst[0],
        "by_grade": {
            n: {"modulus_MPa": e, "tension_N": t, "safety_factor": pull / t} for n, e, t, _ in rows
        },
    }
    r.checks.append(
        Check(
            "pretension_vs_motor_pull", "N", worst[2], pull, req, "motor torque given by the caller"
        )
    )
    r.assumptions += notes
    r.assumptions += [
        (
            "proxy check: the drag a tight belt adds (bearing friction, belt bending) is not "
            "computed; asking the pretension to stay well below the pull the motor can make keeps "
            "tension alone from stalling it. The only data point is a 2%-short belt that stalled."
        ),
        "stiffest grade governs" if len(rows) > 1 else "single modulus",
    ]
    return r


def _belt_or_tooth_strength(material, tpu_grade, allowable_MPa, direction, calc_name):
    if tpu_grade is not None:
        db = data("tpu")["grades"]
        if tpu_grade not in db:
            raise JigError(
                "unknown_material", f"{tpu_grade!r} is not a single TPU grade", options=sorted(db)
            )
        g = db[tpu_grade]
        from jig.physics.materials import Strength

        s = Strength(allowable_MPa=g["tensile_xy_MPa"], source=g["source"], kind="printed")
        s.assumptions.append(f"{g['name']}: tensile strength along the printed lines (XY)")
        if g["tensile_xy_MPa"] is None:
            s.unknowns.append(f"{g['name']}: tensile strength not on the sheet")
        return s
    return strength(
        material=material, allowable_MPa=allowable_MPa, direction=direction, calc_name=calc_name
    )


@calc("belt_tooth_shear", "belts")
def belt_tooth_shear(
    *,
    torque_Nm: float,
    pulley_teeth: int,
    wrap_deg: float,
    belt_width_mm: float,
    tooth_root_mm: float,
    safety_factor: float,
    pitch_mm: float | None = None,
    profile: str | None = None,
    tpu_grade: str | None = None,
    material: str | None = None,
    allowable_MPa: float | None = None,
    direction: str = "across",
) -> Result:
    """Shear stress at the root of belt (or printed pulley) teeth in mesh.

    Inputs:
    torque_Nm: torque on the pulley
    pulley_teeth: tooth count of that pulley
    wrap_deg: belt wrap angle on that pulley
    belt_width_mm: tooth width (belt width, or pulley face width for pulley teeth)
    tooth_root_mm: tooth thickness at its root, along the pitch line (measure in CAD)
    safety_factor: required safety factor
    pitch_mm: belt pitch (or profile)
    profile: GT2_2mm, GT2_3mm, HTD_3M or HTD_5M
    tpu_grade: TPU belt grade (single grade)
    material: rigid printed material, for printed pulley teeth
    allowable_MPa: tensile allowable, overrides the material
    direction: rigid printed teeth: across (default) or along the layers
    """
    T = load("torque_Nm", torque_Nm)
    z = _teeth("pulley_teeth", pulley_teeth)
    wrap = positive("wrap_deg", wrap_deg)
    if wrap > 360:
        raise JigError("invalid_input", "wrap_deg must be at most 360", value=wrap)
    w = positive("belt_width_mm", belt_width_mm)
    root = positive("tooth_root_mm", tooth_root_mm)
    req = required_sf(safety_factor)
    p, _ = _pitch(pitch_mm, profile)
    if tpu_grade is None and material is None and allowable_MPa is None:
        raise JigError(
            "missing_input",
            "belt_tooth_shear needs tpu_grade, material or allowable_MPa",
            missing_one_of=["tpu_grade", "material", "allowable_MPa"],
        )
    d = pitch_diameter(z, p)
    te = T * 1000.0 / (d / 2)
    n = max(1, math.floor(z * wrap / 360.0))
    tau = te / (n * root * w)
    s = _belt_or_tooth_strength(material, tpu_grade, allowable_MPa, direction, "belt_tooth_shear")
    tau_allow, note = shear_allowable(s)
    r = Result(formula="tau = Te / (n_mesh x root x width), n_mesh = floor(z x wrap / 360)")
    r.values = {"effective_tension_N": te, "teeth_in_mesh": n, "tooth_shear_MPa": tau}
    r.checks.append(Check("tooth_root_shear", "MPa", tau, tau_allow, req, s.source))
    r.assumptions += [
        (
            "load shared equally by the teeth in mesh: real belts load the first teeth more, so "
            "this is not cautious; keep the safety factor high"
        ),
        note,
        "tooth bending and ratcheting (skipping) not checked",
    ]
    s.apply_to(r)
    return r


@calc("gear_forces", "gears")
def gear_forces(
    *, torque_Nm: float, teeth: int, module_mm: float, pressure_angle_deg: float
) -> Result:
    """Tangential, radial and total tooth force of a spur gear from its torque.

    Inputs:
    torque_Nm: torque on the gear
    teeth: tooth count
    module_mm: module (REV plastic gears 0.75, REV metal 0.8)
    pressure_angle_deg: pressure angle, usually 20
    """
    T = load("torque_Nm", torque_Nm)
    z = _teeth("teeth", teeth)
    m = positive("module_mm", module_mm)
    phi = math.radians(positive("pressure_angle_deg", pressure_angle_deg))
    d = m * z
    wt = 2 * T * 1000.0 / d
    r = Result(formula="d = m z; Wt = 2T/d; Wr = Wt tan(phi); W = Wt / cos(phi)")
    r.values = {
        "pitch_diameter_mm": d,
        "tangential_force_N": wt,
        "radial_force_N": wt * math.tan(phi),
        "total_force_N": wt / math.cos(phi),
    }
    r.assumptions.append("spur gears, force at the pitch circle, friction ignored")
    return r


def _lewis_y(teeth: int, pressure_angle: float) -> tuple[float | None, str]:
    db = data("gears")["lewis_form_factor"]
    if abs(pressure_angle - 20.0) > 1e-9:
        return None, "Lewis form factor sourced for 20° full-depth teeth only"
    table = sorted((int(k), v) for k, v in db["values"].items() if k.isdigit())
    if teeth < table[0][0]:
        return None, f"no Lewis form factor below {table[0][0]} teeth"
    if teeth >= table[-1][0]:
        return table[-1][1], ""
    for (z0, y0), (z1, y1) in itertools.pairwise(table):
        if z0 <= teeth <= z1:
            return y0 + (y1 - y0) * (teeth - z0) / (z1 - z0), ""
    return None, "tooth count outside the table"


@calc("lewis_bending", "gears")
def lewis_bending(
    *,
    torque_Nm: float,
    teeth: int,
    module_mm: float,
    face_width_mm: float,
    pressure_angle_deg: float,
    safety_factor: float,
    material: str | None = None,
    allowable_MPa: float | None = None,
    direction: str = "across",
    speed_rpm: float | None = None,
) -> Result:
    """Lewis bending stress at a spur gear tooth root against the material's allowable.

    Inputs:
    torque_Nm: torque on this gear
    teeth: tooth count of this gear
    module_mm: module
    face_width_mm: tooth face width
    pressure_angle_deg: pressure angle (form factor sourced for 20 only)
    safety_factor: required safety factor
    material: material name (or allowable_MPa)
    allowable_MPa: tensile allowable
    direction: printed gears: across (default) or along: a gear printed flat bends its teeth along the layers
    speed_rpm: gear speed; adds the velocity factor Kv for cut teeth; omitted means static
    """
    T = load("torque_Nm", torque_Nm)
    z = _teeth("teeth", teeth)
    m = positive("module_mm", module_mm)
    F = positive("face_width_mm", face_width_mm)
    phi = positive("pressure_angle_deg", pressure_angle_deg)
    req = required_sf(safety_factor)
    d = m * z
    wt = 2 * T * 1000.0 / d
    y, why = _lewis_y(z, phi)
    gdb = data("gears")
    r = Result(formula="sigma = Kv Wt / (F m Y) (Lewis equation, metric form, Shigley ch. 14)")
    kv = 1.0
    if speed_rpm is not None:
        v = math.pi * d / 1000.0 * number("speed_rpm", speed_rpm) / 60.0
        kv = (6.1 + v) / 6.1
        r.values["pitch_line_speed_m_s"] = v
        r.assumptions.append(
            f"Kv = (6.1 + V)/6.1 for cut or milled profiles ({gdb['velocity_factor']['source']}); "
            "no velocity factor is published for printed teeth"
        )
    else:
        r.assumptions.append("static load: no velocity factor")
    s = strength(
        material=material,
        allowable_MPa=allowable_MPa,
        direction=direction,
        calc_name="lewis_bending",
    )
    sigma = None if y is None else kv * wt / (F * m * y)
    r.values.update({"tangential_force_N": wt, "lewis_Y": y, "Kv": kv, "bending_stress_MPa": sigma})
    if y is None:
        r.unknowns.append(why)
        r.checks.append(
            Check("tooth_bending_stress", "MPa", wt / (F * m), None, req, "", unknown_reason=why)
        )
    else:
        r.checks.append(Check("tooth_bending_stress", "MPa", sigma, s.allowable_MPa, req, s.source))
    r.assumptions += [
        "full load on one tooth at the tip (Lewis): no load sharing, cautious",
        "no stress concentration factor at the root fillet (Lewis ignores it)",
        f"form factor {gdb['lewis_form_factor']['source']}",
    ]
    s.apply_to(r)
    return r


@calc("ratio_chain", "gears")
def ratio_chain(
    *,
    stages: list,
    input_speed_rpm: float | None = None,
    input_torque_Nm: float | None = None,
) -> Result:
    """Overall reduction, output speed and output torque of belt and gear stages in series.

    Inputs:
    stages: [{"driver_teeth": n, "driven_teeth": n, "efficiency_ratio": 0-1}] or [{"ratio": driven/driver, "efficiency_ratio": 0-1}]; efficiency is required, mark it an estimate unless measured
    input_speed_rpm: speed of the first driver
    input_torque_Nm: torque into the first driver
    """
    if not isinstance(stages, list) or not stages:
        raise JigError("missing_input", "stages needs at least one stage")
    g = 1.0
    eta = 1.0
    per = []
    for i, st in enumerate(stages):
        if not isinstance(st, dict):
            raise JigError("invalid_input", f"stages[{i}] must be an object")
        if "efficiency_ratio" not in st:
            raise JigError(
                "missing_input",
                f"stages[{i}] needs efficiency_ratio (no default)",
                missing=[f"stages[{i}].efficiency_ratio"],
            )
        e = fraction(f"stages[{i}].efficiency_ratio", st["efficiency_ratio"])
        if "ratio" in st:
            gi = positive(f"stages[{i}].ratio", st["ratio"])
        else:
            for k in ("driver_teeth", "driven_teeth"):
                if k not in st:
                    raise JigError(
                        "missing_input",
                        f"stages[{i}] needs {k} or ratio",
                        missing=[f"stages[{i}].{k}"],
                    )
            gi = _teeth(f"stages[{i}].driven_teeth", st["driven_teeth"]) / _teeth(
                f"stages[{i}].driver_teeth", st["driver_teeth"]
            )
        g *= gi
        eta *= e
        per.append(gi)
    r = Result(formula="G = product(driven/driver); n_out = n_in / G; T_out = T_in G product(eta)")
    r.values = {"ratio": g, "stage_ratios": per, "efficiency_ratio": eta}
    if input_speed_rpm is not None:
        r.values["output_speed_rpm"] = positive("input_speed_rpm", input_speed_rpm) / g
    if input_torque_Nm is not None:
        r.values["output_torque_Nm"] = load("input_torque_Nm", input_torque_Nm) * g * eta
    r.assumptions += [
        "ratio > 1 is a reduction (output slower)",
        "stage efficiencies are inputs; they are estimates unless measured",
    ]
    return r
