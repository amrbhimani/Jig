"""Section properties and beam bending, shear and deflection.

Formulas: standard elastic beam theory (Euler-Bernoulli), as tabulated in Roark's Formulas
for Stress and Strain (Young and Budynas, 7th ed., Table 8.1) and any strength-of-materials
text (e.g. Gere, Mechanics of Materials). Shear peak factors: Gere section 5.8-5.9.
"""

from __future__ import annotations

import math
from typing import Any

from jig.core import JigError
from jig.physics._base import (
    Check,
    Result,
    calc,
    choice,
    load,
    number,
    positive,
    required_sf,
)
from jig.physics.materials import shear_allowable, strength

SHAPES = ("rectangle", "round", "tube", "general")


def section_props(section: Any) -> dict[str, Any]:
    """Area, second moment about the bending axis, extreme-fibre distance and the peak
    shear factor (peak shear = factor x V / A) for a section given as a dict."""
    if not isinstance(section, dict):
        raise JigError(
            "invalid_input",
            "section must be an object with a 'shape' and its sizes",
            example={"shape": "rectangle", "width_mm": 10, "height_mm": 6},
        )
    shape = choice("section.shape", section.get("shape"), SHAPES)

    def get(key: str) -> float:
        if key not in section:
            raise JigError(
                "missing_input", f"a {shape} section needs {key}", missing=[f"section.{key}"]
            )
        return positive(f"section.{key}", section[key])

    if shape == "rectangle":
        b, h = get("width_mm"), get("height_mm")
        return {
            "shape": shape,
            "area_mm2": b * h,
            "I_mm4": b * h**3 / 12,
            "c_mm": h / 2,
            "shear_factor": 1.5,
            "note": "height_mm is the depth in the direction of the load",
        }
    if shape == "round":
        d = get("diameter_mm")
        return {
            "shape": shape,
            "area_mm2": math.pi * d**2 / 4,
            "I_mm4": math.pi * d**4 / 64,
            "c_mm": d / 2,
            "shear_factor": 4 / 3,
            "J_mm4": math.pi * d**4 / 32,
        }
    if shape == "tube":
        do = get("outer_diameter_mm")
        wall = get("wall_mm")
        if 2 * wall >= do:
            raise JigError(
                "invalid_input",
                "tube wall_mm must be less than half outer_diameter_mm",
                outer_diameter_mm=do,
                wall_mm=wall,
            )
        di = do - 2 * wall
        return {
            "shape": shape,
            "area_mm2": math.pi * (do**2 - di**2) / 4,
            "I_mm4": math.pi * (do**4 - di**4) / 64,
            "c_mm": do / 2,
            "shear_factor": 2.0,
            "J_mm4": math.pi * (do**4 - di**4) / 32,
            "note": "peak shear factor 2 is the thin-wall value",
        }
    a = get("area_mm2")
    i = get("I_mm4")
    c = get("c_mm")
    return {
        "shape": shape,
        "area_mm2": a,
        "I_mm4": i,
        "c_mm": c,
        "shear_factor": None,
        "note": "general section: shear reported as the average V/A; the peak is higher",
    }


def _section_result(props: dict[str, Any]) -> Result:
    r = Result(formula=f"section properties, {props['shape']} (elastic, about the centroid)")
    r.values = {
        "area_mm2": props["area_mm2"],
        "I_mm4": props["I_mm4"],
        "c_mm": props["c_mm"],
        "Z_mm3": props["I_mm4"] / props["c_mm"],
    }
    if "J_mm4" in props:
        r.values["J_mm4"] = props["J_mm4"]
    if props.get("note"):
        r.assumptions.append(props["note"])
    return r


@calc("section_rectangle", "beams")
def section_rectangle(*, width_mm: float, height_mm: float) -> Result:
    """Area, second moment and section modulus of a solid rectangle.

    Inputs:
    width_mm: size across the load
    height_mm: depth in the direction of the load
    """
    return _section_result(
        section_props({"shape": "rectangle", "width_mm": width_mm, "height_mm": height_mm})
    )


@calc("section_round", "beams")
def section_round(*, diameter_mm: float) -> Result:
    """Area, second moment, section modulus and polar moment of a solid round.

    Inputs:
    diameter_mm: diameter
    """
    return _section_result(section_props({"shape": "round", "diameter_mm": diameter_mm}))


@calc("section_tube", "beams")
def section_tube(*, outer_diameter_mm: float, wall_mm: float) -> Result:
    """Area, second moment, section modulus and polar moment of a round tube.

    Inputs:
    outer_diameter_mm: outside diameter
    wall_mm: wall thickness
    """
    return _section_result(
        section_props({"shape": "tube", "outer_diameter_mm": outer_diameter_mm, "wall_mm": wall_mm})
    )


@calc("section_general", "beams")
def section_general(*, area_mm2: float, I_mm4: float, c_mm: float) -> Result:
    """Section modulus of any section given its area, second moment and extreme-fibre distance.

    Inputs:
    area_mm2: cross-section area
    I_mm4: second moment of area about the bending axis (e.g. from jig measure)
    c_mm: distance from the neutral axis to the farthest fibre
    """
    return _section_result(
        section_props({"shape": "general", "area_mm2": area_mm2, "I_mm4": I_mm4, "c_mm": c_mm})
    )


def beam_case(
    support: str, load_type: str, length: float, load_n: float, position: float | None
) -> tuple[float, float, float, str, str]:
    """Max moment (N·mm), max shear (N), deflection numerator (N·mm³, divide by E·I),
    the formula name, and a note on where the load sits."""
    L, P = length, load_n
    if support == "cantilever":
        if load_type == "distributed":
            return (
                P * L / 2,
                P,
                P * L**3 / 8,
                "cantilever, uniform load W: M = WL/2, d = WL^3/8EI",
                "",
            )
        a = L if position is None else position
        if not 0 < a <= L:
            raise JigError(
                "invalid_input",
                "load_position_mm must be in (0, length_mm]",
                load_position_mm=a,
                length_mm=L,
            )
        note = "point load at the free end" if position is None else ""
        return (
            P * a,
            P,
            P * a**2 * (3 * L - a) / 6,
            "cantilever, point load at a: M = Pa, tip d = Pa^2(3L-a)/6EI",
            note,
        )
    if load_type == "distributed":
        return (
            P * L / 8,
            P / 2,
            5 * P * L**3 / 384,
            "simply supported, uniform load W: M = WL/8, d = 5WL^3/384EI",
            "",
        )
    a = L / 2 if position is None else position
    if not 0 < a < L:
        raise JigError(
            "invalid_input",
            "load_position_mm must be in (0, length_mm)",
            load_position_mm=a,
            length_mm=L,
        )
    b = L - a
    m = P * a * b / L
    v = P * max(a, b) / L
    # Max deflection of a simply supported beam with an off-centre point load (Roark Table 8.1).
    s = min(a, b)
    d = P * s * (L**2 - s**2) ** 1.5 / (9 * math.sqrt(3) * L)
    note = "point load at midspan" if position is None else ""
    return (
        m,
        v,
        d,
        "simply supported, point load at a: M = Pab/L, max d = Pb(L^2-b^2)^1.5/(9 sqrt3 EIL)",
        note,
    )


@calc("beam", "beams")
def beam(
    *,
    support: str,
    load_type: str,
    length_mm: float,
    load_N: float,
    section: dict,
    safety_factor: float,
    material: str | None = None,
    allowable_MPa: float | None = None,
    modulus_MPa: float | None = None,
    direction: str = "across",
    infill_percent: float | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
    load_position_mm: float | None = None,
    max_deflection_mm: float | None = None,
) -> Result:
    """Bending stress, shear stress and deflection of a cantilever or simply supported beam.

    Inputs:
    support: cantilever or simply_supported
    load_type: point or distributed (uniform over the whole length)
    length_mm: span (cantilever: fixed end to free end)
    load_N: point load, or the total of a distributed load
    section: {"shape": rectangle|round|tube|general, sizes with _mm suffixes}
    safety_factor: required safety factor
    material: material name (or give allowable_MPa)
    allowable_MPa: allowable tensile stress, overrides material
    modulus_MPa: Young's modulus for deflection, overrides material
    direction: printed parts only: across (default) or along the layers at the high-stress spot
    infill_percent: printed parts: slicer infill
    sustained_load: true if the load is held for a long time
    temperature_C: hottest temperature under load
    load_position_mm: point loads only: distance from the fixed end (cantilever, default the tip) or the left support (default midspan)
    max_deflection_mm: allowed deflection; adds a deflection check
    """
    choice("support", support, ("cantilever", "simply_supported"))
    choice("load_type", load_type, ("point", "distributed"))
    L = positive("length_mm", length_mm)
    P = load("load_N", load_N)
    req = required_sf(safety_factor)
    props = section_props(section)
    pos = None if load_position_mm is None else positive("load_position_mm", load_position_mm)
    if load_type == "distributed" and pos is not None:
        raise JigError("invalid_input", "load_position_mm applies to point loads only")
    m, v, dnum, formula, note = beam_case(support, load_type, L, P, pos)

    s = strength(
        material=material,
        allowable_MPa=allowable_MPa,
        direction=direction,
        infill_percent=infill_percent,
        sustained_load=sustained_load,
        temperature_C=temperature_C,
        calc_name="beam",
    )
    r = Result(formula=formula + " (Roark Table 8.1); sigma = Mc/I")
    sigma = m * props["c_mm"] / props["I_mm4"]
    avg_tau = v / props["area_mm2"]
    k = props["shear_factor"]
    tau = avg_tau * (k if k is not None else 1.0)
    r.values = {
        "max_moment_Nmm": m,
        "max_shear_force_N": v,
        "bending_stress_MPa": sigma,
        "shear_stress_MPa": tau,
        "I_mm4": props["I_mm4"],
        "c_mm": props["c_mm"],
    }
    r.assumptions += [
        "linear elastic, small deflection, slender beam (length much greater than depth)",
        "fixed end fully rigid; supports frictionless and pinned"
        if support == "simply_supported"
        else "fixed end fully rigid (a printed or bolted root is less stiff)",
        "no stress concentration at holes, notches or the root fillet",
    ]
    if note:
        r.assumptions.append(note)
    if props.get("note"):
        r.assumptions.append(props["note"])
    r.checks.append(Check("bending_stress", "MPa", sigma, s.allowable_MPa, req, s.source))
    tau_allow, tau_note = shear_allowable(s)
    if tau_note:
        r.assumptions.append(tau_note)
    r.checks.append(Check("shear_stress", "MPa", tau, tau_allow, req, s.source))
    s.apply_to(r)

    e = positive("modulus_MPa", modulus_MPa) if modulus_MPa is not None else s.modulus_MPa
    if e is None:
        r.unknowns.append("deflection: no Young's modulus for this material")
        r.values["deflection_mm"] = None
    else:
        defl = dnum / (e * props["I_mm4"])
        r.values["deflection_mm"] = defl
        r.values["modulus_MPa"] = e
        if modulus_MPa is None and s.kind == "printed":
            r.assumptions.append(
                "modulus from solid datasheet bars; partial infill makes the part less stiff"
            )
        if max_deflection_mm is not None:
            lim = positive("max_deflection_mm", max_deflection_mm)
            r.checks.append(Check("deflection", "mm", defl, lim, 1.0, "given by the caller"))
            r.assumptions.append(
                "deflection is checked against max_deflection_mm directly (no safety factor)"
            )
    return r


def bending_stress(moment_Nmm: float, props: dict[str, Any]) -> float:
    return number("moment", moment_Nmm) * props["c_mm"] / props["I_mm4"]
