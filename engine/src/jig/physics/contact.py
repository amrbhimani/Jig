"""Friction, springs and elastic bands, and compliant fins or flaps bending against a game piece.

Coulomb friction F = mu N and rolling resistance F = Crr N (no coefficients are stored: the
references say measure them, e.g. a tilt test, mu = tan of the slip angle). Springs: Hooke's
law. Elastic tubing: F = E A strain. Fin: a cantilever with a tip deflection,
F = 3 E I d / L^3 and root stress 3 E t d / (2 L^2) (Roark Table 8.1, case 1a).
"""

from __future__ import annotations

import math

from jig.core import JigError
from jig.physics._base import (
    Check,
    Result,
    calc,
    data,
    load,
    non_negative,
    positive,
    required_sf,
)
from jig.physics.drives import _tpu_moduli
from jig.physics.materials import strength


def _optional_check(r: Result, name: str, demand: float, available, sf, what: str) -> None:
    if available is None and sf is None:
        return
    if available is None or sf is None:
        raise JigError("missing_input", f"a check needs {what} and safety_factor")
    r.checks.append(
        Check(name, "N", demand, positive(what, available), required_sf(sf), "given by the caller")
    )


@calc("sliding_friction", "contact")
def sliding_friction(
    *,
    normal_N: float,
    friction_coefficient_ratio: float,
    available_force_N: float | None = None,
    safety_factor: float | None = None,
) -> Result:
    """Sliding friction force F = mu N, optionally against the force available to overcome it.

    Inputs:
    normal_N: normal force between the surfaces
    friction_coefficient_ratio: measured coefficient (tilt test: mu = tan of the slip angle)
    available_force_N: force available to overcome friction, for a check
    safety_factor: required safety factor, for the check
    """
    n = load("normal_N", normal_N)
    mu = positive("friction_coefficient_ratio", friction_coefficient_ratio)
    f = mu * n
    r = Result(formula="F = mu N (Coulomb)")
    r.values = {"friction_force_N": f}
    r.assumptions += [
        "Coulomb friction: independent of area and speed; static friction may be higher",
        "coefficient is an input; no value is stored because the references say measure it",
    ]
    _optional_check(r, "friction_force", f, available_force_N, safety_factor, "available_force_N")
    return r


@calc("rolling_resistance", "contact")
def rolling_resistance(
    *,
    normal_N: float,
    rolling_coefficient_ratio: float,
    available_force_N: float | None = None,
    safety_factor: float | None = None,
) -> Result:
    """Rolling resistance force F = Crr N.

    Inputs:
    normal_N: load on the wheel or roller
    rolling_coefficient_ratio: measured rolling resistance coefficient
    available_force_N: force available, for a check
    safety_factor: required safety factor, for the check
    """
    n = load("normal_N", normal_N)
    c = positive("rolling_coefficient_ratio", rolling_coefficient_ratio)
    f = c * n
    r = Result(formula="F = Crr N")
    r.values = {"rolling_force_N": f}
    r.assumptions.append("coefficient is an input (measure it); constant with speed")
    _optional_check(r, "rolling_force", f, available_force_N, safety_factor, "available_force_N")
    return r


@calc("spring_force", "contact")
def spring_force(
    *,
    stiffness_N_per_mm: float,
    free_length_mm: float,
    length_mm: float,
    initial_tension_N: float = 0.0,
    max_length_mm: float | None = None,
) -> Result:
    """Force of a linear spring at a length; extension positive, compression negative.

    Inputs:
    stiffness_N_per_mm: spring rate (vendor or measured)
    free_length_mm: length at zero force (extension springs: inside the hooks)
    length_mm: installed length
    initial_tension_N: extension springs: built-in initial tension (vendor)
    max_length_mm: vendor maximum extended length, for a check
    """
    k = positive("stiffness_N_per_mm", stiffness_N_per_mm)
    l0 = positive("free_length_mm", free_length_mm)
    length = positive("length_mm", length_mm)
    f0 = non_negative("initial_tension_N", initial_tension_N)
    x = length - l0
    f = k * x + (f0 if x > 0 else 0.0)
    r = Result(formula="F = k (L - L0) + F_initial")
    r.values = {"force_N": f, "deflection_mm": x}
    r.assumptions.append("linear spring within its rated travel")
    if max_length_mm is not None:
        r.checks.append(
            Check(
                "spring_length",
                "mm",
                length,
                positive("max_length_mm", max_length_mm),
                1.0,
                "vendor maximum, given by the caller",
            )
        )
    return r


@calc("elastic_band_force", "contact")
def elastic_band_force(
    *,
    free_length_mm: float,
    stretched_length_mm: float,
    modulus_MPa: float | None = None,
    stiffness_N_per_mm: float | None = None,
    outer_diameter_mm: float | None = None,
    inner_diameter_mm: float | None = None,
    area_mm2: float | None = None,
    strands: int = 1,
) -> Result:
    """Force of surgical tubing, a bungee or a band stretched between two points.

    Inputs:
    free_length_mm: unstretched length between the anchor points
    stretched_length_mm: length when installed
    modulus_MPa: Young's modulus of the rubber (no sourced value is stored: measure it) with a cross-section
    stiffness_N_per_mm: measured rate of one strand (hang a weight, measure stretch), instead of modulus
    outer_diameter_mm: tubing outside diameter
    inner_diameter_mm: tubing inside diameter
    area_mm2: cross-section of a solid band, instead of the diameters
    strands: parallel strands
    """
    l0 = positive("free_length_mm", free_length_mm)
    ls = positive("stretched_length_mm", stretched_length_mm)
    if ls < l0:
        raise JigError(
            "invalid_input", "stretched_length_mm is shorter than free_length_mm; bands do not push"
        )
    n = int(positive("strands", strands))
    strain = (ls - l0) / l0
    r = Result(formula="")
    if stiffness_N_per_mm is not None:
        k = positive("stiffness_N_per_mm", stiffness_N_per_mm)
        f = n * k * (ls - l0)
        r.formula = "F = n k (L - L0), measured rate"
    elif modulus_MPa is not None:
        e = positive("modulus_MPa", modulus_MPa)
        if area_mm2 is not None:
            a = positive("area_mm2", area_mm2)
        elif outer_diameter_mm is not None and inner_diameter_mm is not None:
            do = positive("outer_diameter_mm", outer_diameter_mm)
            di = non_negative("inner_diameter_mm", inner_diameter_mm)
            if di >= do:
                raise JigError(
                    "invalid_input", "inner_diameter_mm must be less than outer_diameter_mm"
                )
            a = math.pi * (do**2 - di**2) / 4
        else:
            raise JigError(
                "missing_input",
                "modulus_MPa needs area_mm2 or both tubing diameters",
                missing_one_of=["area_mm2", "outer_diameter_mm+inner_diameter_mm"],
            )
        f = n * e * a * strain
        r.formula = "F = n E A strain (linear)"
        r.values["area_mm2"] = a
    else:
        raise JigError(
            "missing_input",
            "give stiffness_N_per_mm (measured) or modulus_MPa",
            missing_one_of=["stiffness_N_per_mm", "modulus_MPa"],
        )
    if f == 0:
        r.warnings.append("the band is not stretched: no force")
    r.values.update({"force_N": f, "strain_ratio": strain})
    r.assumptions += [
        (
            "rubber is not linear: a single modulus or rate is good only near the stretch it was "
            "measured at; measure at the working stretch"
        ),
        "rubber loses tension over time (creep and relaxation); recheck between events",
    ]
    if strain > 1.0:
        r.warnings.append(f"stretched {strain * 100:.0f}%: far outside a linear model")
    return r


@calc("fin_bending", "contact")
def fin_bending(
    *,
    length_mm: float,
    thickness_mm: float,
    width_mm: float,
    deflection_mm: float,
    tpu_grade: str | None = None,
    modulus_MPa: float | None = None,
    material: str | None = None,
    safety_factor: float | None = None,
    allowable_MPa: float | None = None,
) -> Result:
    """Force a compliant fin or flap pushes on a game piece when bent by a given tip deflection,
    and the bending stress at its root.

    Inputs:
    length_mm: free length of the fin from its root to the contact point
    thickness_mm: fin thickness in the bending direction
    width_mm: fin width
    deflection_mm: how far the piece pushes the fin tip (the interference)
    tpu_grade: TPU grade or group (any_95a, any_tpu): gives the modulus and, for one grade, the strength
    modulus_MPa: measured modulus, overrides tpu_grade
    material: rigid printed material instead of TPU (thin printed flap)
    safety_factor: required safety factor for a root stress check
    allowable_MPa: allowable root stress, overrides the data
    """
    L = positive("length_mm", length_mm)
    t = positive("thickness_mm", thickness_mm)
    w = positive("width_mm", width_mm)
    d = load("deflection_mm", deflection_mm)
    i = w * t**3 / 12
    r = Result(
        formula="cantilever with tip deflection: F = 3 E I d / L^3; sigma_root = 3 E t d / (2 L^2)"
    )
    s = None
    if material is not None:
        s = strength(
            material=material,
            allowable_MPa=allowable_MPa,
            direction="along",
            calc_name="fin_bending",
        )
        if s.modulus_MPa is None and modulus_MPa is None:
            raise JigError("unknown_value", "no modulus for this material; give modulus_MPa")
        rows = [("material", modulus_MPa if modulus_MPa is not None else s.modulus_MPa, s.source)]
        r.assumptions.append("flap printed flat: bending runs along the layers (tpu.md section 3)")
    else:
        rows = _tpu_moduli(tpu_grade, modulus_MPa)
    by = {}
    for name, e, _ in rows:
        f = 3 * e * i * d / L**3
        sig = 3 * e * t * d / (2 * L**2)
        by[name] = {"modulus_MPa": e, "tip_force_N": f, "root_stress_MPa": sig}
    forces = [v["tip_force_N"] for v in by.values()]
    stresses = [v["root_stress_MPa"] for v in by.values()]
    r.values = {
        "tip_force_min_N": min(forces),
        "tip_force_max_N": max(forces),
        "root_stress_max_MPa": max(stresses),
        "root_strain_ratio": 3 * t * d / (2 * L**2),
        "deflection_to_length_ratio": d / L,
        "by_grade": by,
    }
    r.assumptions += [
        "small-deflection beam theory, root fully fixed, force at the tip, normal to the fin",
        "TPU stiffness is not linear; the datasheet modulus is the small-strain value",
    ]
    if d / L > 0.1:
        r.warnings.append(
            f"tip deflection is {d / L:.0%} of the length: beyond small-deflection theory "
            "(a Jig judgement, not a sourced limit); the force is rough, test the fin"
        )
    if safety_factor is not None:
        req = required_sf(safety_factor)
        if allowable_MPa is not None:
            lim, src = positive("allowable_MPa", allowable_MPa), "given by the caller"
        elif s is not None:
            lim, src = s.allowable_MPa, s.source
            s.apply_to(r)
        elif tpu_grade is not None and tpu_grade in data("tpu")["grades"]:
            g = data("tpu")["grades"][tpu_grade]
            lim, src = g["tensile_xy_MPa"], g["source"]
            if lim is None:
                r.unknowns.append(f"{g['name']}: tensile strength not on the sheet")
        else:
            lim, src = None, ""
            r.unknowns.append("root strength: give one TPU grade, a material or allowable_MPa")
        r.checks.append(Check("root_bending_stress", "MPa", max(stresses), lim, req, src))
    return r
