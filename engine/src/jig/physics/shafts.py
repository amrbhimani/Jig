"""Shafts: torsion, printed hex and D bores, keys, and bearing loads.

Torsion of a round: tau = 16 T / (pi d^3) (any strength-of-materials text). Hex and D shafts are
checked as their inscribed round (a lower bound on strength). Key: Shigley, Mechanical
Engineering Design, section 7-7 (shear on the key, bearing on the half-height). Printed bores:
a simple contact model written out in the formula strings, because no published model for
printed polygon bores was found. Bearing loads: statics of a shaft on two supports.
"""

from __future__ import annotations

import math

from jig.core import JigError
from jig.physics._base import (
    Check,
    Result,
    calc,
    choice,
    data,
    load,
    number,
    positive,
    required_sf,
)
from jig.physics.materials import shear_allowable, strength

SHAFT_SHAPES = ("round", "hex", "d_shaft")


@calc("shaft_torsion", "shafts")
def shaft_torsion(
    *,
    shape: str,
    torque_Nm: float,
    safety_factor: float,
    diameter_mm: float | None = None,
    across_flats_mm: float | None = None,
    flat_to_round_mm: float | None = None,
    material: str | None = None,
    allowable_MPa: float | None = None,
) -> Result:
    """Torsional shear stress in a round, hex (incl. goBILDA REX) or D shaft.

    Inputs:
    shape: round, hex or d_shaft
    torque_Nm: torque carried by the shaft
    safety_factor: required safety factor
    diameter_mm: round and d_shaft: full diameter
    across_flats_mm: hex: size across the flats (REX 8 mm: 7 across flats)
    flat_to_round_mm: d_shaft: flat to the opposite round side (goBILDA 6 mm D: 5.5)
    material: metal or printed material name (or give allowable_MPa, a tensile allowable)
    allowable_MPa: tensile allowable; shear allowable is derived from it
    """
    choice("shape", shape, SHAFT_SHAPES)
    T = load("torque_Nm", torque_Nm) * 1000.0  # N·mm
    req = required_sf(safety_factor)
    r = Result(formula="tau = 16 T / (pi d^3) on the round (or inscribed round)")
    if shape == "round":
        if diameter_mm is None:
            raise JigError(
                "missing_input", "round shaft needs diameter_mm", missing=["diameter_mm"]
            )
        d = positive("diameter_mm", diameter_mm)
    elif shape == "hex":
        if across_flats_mm is None:
            raise JigError(
                "missing_input", "hex shaft needs across_flats_mm", missing=["across_flats_mm"]
            )
        d = positive("across_flats_mm", across_flats_mm)
        r.assumptions.append(
            "hex checked as its inscribed round (diameter = across flats): the corners add "
            "strength, so this is cautious"
        )
    else:
        if diameter_mm is None or flat_to_round_mm is None:
            raise JigError(
                "missing_input",
                "d_shaft needs diameter_mm and flat_to_round_mm",
                missing=[
                    n
                    for n, v in (
                        ("diameter_mm", diameter_mm),
                        ("flat_to_round_mm", flat_to_round_mm),
                    )
                    if v is None
                ],
            )
        dd = positive("diameter_mm", diameter_mm)
        d = positive("flat_to_round_mm", flat_to_round_mm)
        if d >= dd:
            raise JigError("invalid_input", "flat_to_round_mm must be less than diameter_mm")
        r.assumptions.append(
            "D shaft checked as its inscribed round (diameter = flat to round side): cautious"
        )
    tau = 16 * T / (math.pi * d**3)
    s = strength(
        material=material, allowable_MPa=allowable_MPa, direction="along", calc_name="shaft_torsion"
    )
    tau_allow, note = shear_allowable(s)
    r.values = {"shear_stress_MPa": tau, "effective_diameter_mm": d}
    r.checks.append(Check("torsional_shear_stress", "MPa", tau, tau_allow, req, s.source))
    r.assumptions += [note, "static torque; no bending combined, no keyway or groove stress raiser"]
    s.apply_to(r)
    return r


def _printed_bore_result(
    formula: str, p: float, tau: float | None, s, req: float, values: dict
) -> Result:
    r = Result(formula=formula)
    r.values = values
    r.checks.append(Check("bore_bearing_pressure", "MPa", p, s.allowable_MPa, req, s.source))
    if tau is not None:
        tau_allow, note = shear_allowable(s)
        r.checks.append(Check("bore_corner_shear", "MPa", tau, tau_allow, req, s.source))
        r.assumptions.append(note)
    r.assumptions += [
        "no published model or test for printed polygon bores: this is a contact estimate",
        (
            "the limit for contact pressure is the tensile allowable, a stand-in (no published "
            "compressive or bearing test of printed plastic)"
        ),
        (
            "bore fits the shaft with no play; a loose bore rocks and digs in at the corners "
            "(failure-modes.md row 10)"
        ),
    ]
    s.apply_to(r)
    return r


@calc("hex_bore_printed", "shafts")
def hex_bore_printed(
    *,
    across_flats_mm: float,
    engagement_mm: float,
    torque_Nm: float,
    safety_factor: float,
    material: str | None = None,
    allowable_MPa: float | None = None,
    direction: str = "across",
    infill_percent: float | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
) -> Result:
    """Contact pressure on the flats and shear at the corners of a printed hex bore under torque.

    Inputs:
    across_flats_mm: hex size across the flats (5 mm REV hex, 7 mm goBILDA REX)
    engagement_mm: length of bore in contact with the shaft
    torque_Nm: torque through the bore
    safety_factor: required safety factor
    material: printed material name (or give allowable_MPa)
    allowable_MPa: allowable stress, e.g. from a coupon
    direction: across (default) or along: a hub printed axis-vertical carries this load along the layers
    infill_percent: infill round the bore (local 100% recommended)
    sustained_load: true if the torque is held
    temperature_C: hottest temperature under load
    """
    s_af = positive("across_flats_mm", across_flats_mm)
    L = positive("engagement_mm", engagement_mm)
    T = load("torque_Nm", torque_Nm) * 1000.0
    req = required_sf(safety_factor)
    s = strength(
        material=material,
        allowable_MPa=allowable_MPa,
        direction=direction,
        infill_percent=infill_percent,
        sustained_load=sustained_load,
        temperature_C=temperature_C,
        calc_name="hex_bore_printed",
    )
    a = s_af / math.sqrt(3)  # flat length
    rc = s_af / math.sqrt(3)  # corner radius of a sharp hex
    p = 6 * T / (s_af**2 * L)
    tau = T / (2 * math.pi * rc**2 * L)
    return _printed_bore_result(
        "flats: triangular pressure on half of each of 6 flats, peak p = 6T/(s^2 L); "
        "corners: shear on the corner cylinder, tau = T/(2 pi Rc^2 L), Rc = s/sqrt3",
        p,
        tau,
        s,
        req,
        {
            "flat_peak_pressure_MPa": p,
            "corner_shear_MPa": tau,
            "flat_length_mm": a,
            "corner_radius_mm": rc,
        },
    )


@calc("d_bore_printed", "shafts")
def d_bore_printed(
    *,
    diameter_mm: float,
    flat_to_round_mm: float,
    engagement_mm: float,
    torque_Nm: float,
    safety_factor: float,
    material: str | None = None,
    allowable_MPa: float | None = None,
    direction: str = "across",
    infill_percent: float | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
) -> Result:
    """Contact pressure on the flat of a printed D bore driven by a D shaft.

    Inputs:
    diameter_mm: shaft diameter
    flat_to_round_mm: flat to opposite round side (goBILDA 6 mm D: 5.5)
    engagement_mm: length of bore in contact
    torque_Nm: torque through the bore
    safety_factor: required safety factor
    material: printed material name (or give allowable_MPa)
    allowable_MPa: allowable stress
    direction: across (default) or along the layers
    infill_percent: infill round the bore
    sustained_load: true if held
    temperature_C: hottest temperature under load
    """
    d = positive("diameter_mm", diameter_mm)
    f = positive("flat_to_round_mm", flat_to_round_mm)
    if f >= d:
        raise JigError("invalid_input", "flat_to_round_mm must be less than diameter_mm")
    L = positive("engagement_mm", engagement_mm)
    T = load("torque_Nm", torque_Nm) * 1000.0
    req = required_sf(safety_factor)
    s = strength(
        material=material,
        allowable_MPa=allowable_MPa,
        direction=direction,
        infill_percent=infill_percent,
        sustained_load=sustained_load,
        temperature_C=temperature_C,
        calc_name="d_bore_printed",
    )
    rad = d / 2
    e = f - rad  # centre to flat
    c = 2 * math.sqrt(rad**2 - e**2)  # flat width
    p = 12 * T / (c**2 * L)
    return _printed_bore_result(
        "one flat carries all torque, triangular pressure on half the flat: p = 12T/(c^2 L)",
        p,
        None,
        s,
        req,
        {"flat_peak_pressure_MPa": p, "flat_width_mm": c},
    )


@calc("key_drive", "shafts")
def key_drive(
    *,
    torque_Nm: float,
    shaft_diameter_mm: float,
    key_width_mm: float,
    key_height_mm: float,
    key_length_mm: float,
    safety_factor: float,
    key_material: str | None = None,
    key_allowable_MPa: float | None = None,
    hub_material: str | None = None,
    hub_allowable_MPa: float | None = None,
    hub_direction: str = "across",
) -> Result:
    """Shear on a square or rectangular key and bearing on the hub side of the keyway.

    Inputs:
    torque_Nm: torque through the key
    shaft_diameter_mm: shaft diameter
    key_width_mm: key width
    key_height_mm: key height (half sits in the hub)
    key_length_mm: engaged key length
    safety_factor: required safety factor
    key_material: key material name (or key_allowable_MPa)
    key_allowable_MPa: key tensile allowable
    hub_material: hub material name (or hub_allowable_MPa)
    hub_allowable_MPa: hub allowable stress
    hub_direction: printed hub: across (default) or along the layers
    """
    T = load("torque_Nm", torque_Nm) * 1000.0
    d = positive("shaft_diameter_mm", shaft_diameter_mm)
    w = positive("key_width_mm", key_width_mm)
    h = positive("key_height_mm", key_height_mm)
    L = positive("key_length_mm", key_length_mm)
    req = required_sf(safety_factor)
    F = T / (d / 2)
    tau = F / (w * L)
    sigma_b = F / (h / 2 * L)
    ks = strength(
        material=key_material,
        allowable_MPa=key_allowable_MPa,
        direction="along",
        calc_name="key_drive (key)",
    )
    hs = strength(
        material=hub_material,
        allowable_MPa=hub_allowable_MPa,
        direction=hub_direction,
        calc_name="key_drive (hub)",
    )
    tau_allow, note = shear_allowable(ks)
    r = Result(formula="F = T/r; key shear F/(wL); hub bearing F/((h/2)L) (Shigley 7-7)")
    r.values = {"key_force_N": F, "key_shear_MPa": tau, "hub_bearing_MPa": sigma_b}
    r.checks.append(Check("key_shear", "MPa", tau, tau_allow, req, ks.source))
    r.checks.append(Check("hub_bearing", "MPa", sigma_b, hs.allowable_MPa, req, hs.source))
    r.assumptions += [
        "force acts at the shaft surface; uniform pressure along the key",
        note,
        "hub bearing limit is the hub's tensile allowable (stand-in for printed hubs)",
    ]
    ks.apply_to(r)
    hs.apply_to(r)
    return r


@calc("bearing_load", "shafts")
def bearing_load(
    *,
    span_mm: float,
    loads: list,
    safety_factor: float | None = None,
    bearing: str | None = None,
    static_rating_N: float | None = None,
) -> Result:
    """Radial reactions at two bearings from loads along a shaft, against the static rating.

    Inputs:
    span_mm: distance between bearing A (at 0) and bearing B
    loads: [{"position_mm": x from bearing A (negative or beyond span = overhang), "force_N": radial force}], forces in one plane, signed
    safety_factor: required static safety factor s0 (needed for a check)
    bearing: bearing name from the data, e.g. 608 (gives the sourced static rating C0r)
    static_rating_N: basic static load rating C0r, overrides bearing
    """
    L = positive("span_mm", span_mm)
    if not isinstance(loads, list) or not loads:
        raise JigError("missing_input", "loads needs at least one {position_mm, force_N}")
    ra = rb = 0.0
    total = 0.0
    for i, item in enumerate(loads):
        if not isinstance(item, dict) or "position_mm" not in item or "force_N" not in item:
            raise JigError("invalid_input", f"loads[{i}] needs position_mm and force_N")
        x = number(f"loads[{i}].position_mm", item["position_mm"])
        f = number(f"loads[{i}].force_N", item["force_N"])
        if f == 0:
            raise JigError("zero_load", f"loads[{i}].force_N is zero")
        rb += f * x / L
        ra += f * (L - x) / L
        total += abs(f)
    r = Result(formula="statics: R_B = sum(F x)/L, R_A = sum(F (L - x))/L")
    worst = max(abs(ra), abs(rb))
    r.values = {"reaction_A_N": ra, "reaction_B_N": rb, "max_reaction_N": worst}
    r.assumptions += [
        "shaft rigid and simply supported at the bearing centres; loads in one plane",
        "static check against C0r (ISO 76); no life (L10) calculation: FTC duty is short",
    ]
    rating = None
    src = ""
    if static_rating_N is not None:
        rating = positive("static_rating_N", static_rating_N)
        src = "given by the caller"
    elif bearing is not None:
        bdb = data("bearings")["bearings"]
        if bearing not in bdb:
            raise JigError(
                "unknown_name", f"bearing {bearing!r} not in the data", options=sorted(bdb)
            )
        rating = bdb[bearing].get("static_C0r_N")
        src = bdb[bearing]["source"]
        r.values["bearing"] = bearing
        if rating is None:
            r.unknowns.append(f"static load rating of {bearing} not sourced")
    if safety_factor is not None:
        req = required_sf(safety_factor)
        if rating is None and bearing is None:
            raise JigError(
                "missing_input",
                "a bearing check needs bearing or static_rating_N",
                missing_one_of=["bearing", "static_rating_N"],
            )
        r.checks.append(Check("bearing_radial_load", "N", worst, rating, req, src))
        r.assumptions.append(
            "the printed seat round the bearing is not checked here (use bolt_bearing_printed)"
        )
    return r
