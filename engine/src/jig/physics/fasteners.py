"""Bolts, threads in printed plastic, bearing on printed holes and bolt groups.

Bolt strength: ISO 898-1 (carbon steel) and ISO 3506-1 (stainless) property values; bolt shear
capacity alpha_v x f_ub x A as in EN 1993-1-8 Table 3.4 (without its partial factor; the
required safety factor plays that role). Threads in plastic: measured CNC Kitchen tests only,
no formula, because no published thread-stripping model has been checked against printed
plastic. Bolt groups: the elastic (vector) method, e.g. Shigley, Mechanical Engineering
Design, section 8-12 (shear joints with eccentric loading).
"""

from __future__ import annotations

import math
from typing import Any

from jig.core import JigError
from jig.physics._base import (
    Check,
    G,
    Result,
    calc,
    choice,
    data,
    load,
    number,
    positive,
    required_sf,
)
from jig.physics.materials import strength


def _size_d(size: str) -> float:
    if not isinstance(size, str) or not size.upper().startswith("M"):
        raise JigError("invalid_input", "size must look like 'M3' or 'M4'", value=size)
    try:
        return float(size[1:])
    except ValueError as err:
        raise JigError("invalid_input", "size must look like 'M3' or 'M4'", value=size) from err


def _bolt_data(size: str, property_class: str) -> tuple[dict[str, Any], dict[str, Any]]:
    db = data("fasteners")
    areas = db["stress_area_mm2"]
    classes = db["property_classes"]
    if size not in areas or size.startswith("_"):
        raise JigError(
            "unknown_name",
            f"no tensile stress area for {size}",
            value=size,
            options=sorted(k for k in areas if not k.startswith("_")),
        )
    if property_class not in classes or property_class.startswith("_"):
        raise JigError(
            "unknown_name",
            f"property class {property_class!r} not in the data",
            value=property_class,
            options=sorted(k for k in classes if not k.startswith("_")),
        )
    return areas[size], classes[property_class]


_BOLT_ASSUMPTIONS = [
    (
        "bolt of the stated property class; goBILDA and REV do not state the class of their screws, "
        "so confirm it from the head marking"
    ),
    "static load; no fatigue, no prying, no bending of the bolt",
]


@calc("bolt_tension", "fasteners")
def bolt_tension(*, size: str, property_class: str, load_N: float, safety_factor: float) -> Result:
    """Tensile stress in a bolt's threaded section against its proof stress.

    Inputs:
    size: metric size, e.g. M3, M4
    property_class: e.g. 8.8, 10.9, 12.9, A2-70
    load_N: tension in the bolt (include preload if the joint is tightened)
    safety_factor: required safety factor
    """
    F = load("load_N", load_N)
    req = required_sf(safety_factor)
    area, cls = _bolt_data(size, property_class)
    sigma = F / area["value"]
    r = Result(formula="sigma = F / As against proof stress Sp (ISO 898-1 / ISO 3506-1)")
    r.values = {
        "stress_MPa": sigma,
        "stress_area_mm2": area["value"],
        "proof_load_N": None if cls.get("proof_MPa") is None else cls["proof_MPa"] * area["value"],
    }
    limit = cls.get("proof_MPa")
    src = cls["source"]
    if limit is None and cls.get("yield_MPa") is not None:
        limit = cls["yield_MPa"]
        r.assumptions.append("no proof stress in the data; 0.2% proof (yield) stress used")
    r.checks.append(Check("bolt_tension_stress", "MPa", sigma, limit, req, src))
    r.assumptions += _BOLT_ASSUMPTIONS
    r.assumptions.append(
        "the printed part round the bolt, not the bolt, is usually what fails: check the "
        "insert or bearing too"
    )
    return r


@calc("bolt_shear", "fasteners")
def bolt_shear(
    *,
    size: str,
    property_class: str,
    load_N: float,
    safety_factor: float,
    shear_planes: int = 1,
    threads_in_shear_plane: bool = True,
) -> Result:
    """Shear capacity of a bolt (alpha_v x f_ub x A per shear plane).

    Inputs:
    size: metric size, e.g. M4
    property_class: e.g. 8.8
    load_N: shear force on the bolt
    safety_factor: required safety factor
    shear_planes: number of shear planes the bolt crosses (1 or 2)
    threads_in_shear_plane: true (default, cautious) uses the stress area; false the shank area
    """
    F = load("load_N", load_N)
    req = required_sf(safety_factor)
    n = int(positive("shear_planes", shear_planes))
    area, cls = _bolt_data(size, property_class)
    d = _size_d(size)
    a = area["value"] if threads_in_shear_plane else math.pi * d**2 / 4
    r = Result(formula="Fv = alpha_v x f_ub x A per shear plane (EN 1993-1-8 Table 3.4)")
    alpha = cls.get("shear_alpha_v")
    rm = cls.get("tensile_MPa")
    cap = None
    if alpha is None or rm is None:
        r.unknowns.append(f"no sourced shear factor for class {property_class}")
    else:
        cap = alpha * rm * a * n
    r.values = {"area_mm2": a, "shear_capacity_N": cap, "alpha_v": alpha}
    r.checks.append(Check("bolt_shear_force", "N", F, cap, req, cls["source"]))
    r.assumptions += _BOLT_ASSUMPTIONS
    r.assumptions.append(
        "threads in the shear plane (stress area)"
        if threads_in_shear_plane
        else "plain shank in the shear plane"
    )
    r.assumptions.append("load shared equally by the shear planes; no clamp friction counted")
    return r


@calc("bolt_bearing_printed", "fasteners")
def bolt_bearing_printed(
    *,
    load_N: float,
    bolt_diameter_mm: float,
    thickness_mm: float,
    safety_factor: float,
    material: str | None = None,
    allowable_MPa: float | None = None,
    direction: str = "across",
    infill_percent: float | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
) -> Result:
    """Bearing stress of a bolt pressing sideways on a printed hole (F / (d t)).

    Inputs:
    load_N: sideways force of the bolt on the hole
    bolt_diameter_mm: bolt diameter
    thickness_mm: printed material the bolt bears on
    safety_factor: required safety factor
    material: printed material name (or give allowable_MPa)
    allowable_MPa: allowable bearing stress, e.g. from a coupon test
    direction: across (default) or along the layers
    infill_percent: slicer infill near the hole
    sustained_load: true if held for a long time
    temperature_C: hottest temperature under load
    """
    F = load("load_N", load_N)
    d = positive("bolt_diameter_mm", bolt_diameter_mm)
    t = positive("thickness_mm", thickness_mm)
    req = required_sf(safety_factor)
    s = strength(
        material=material,
        allowable_MPa=allowable_MPa,
        direction=direction,
        infill_percent=infill_percent,
        sustained_load=sustained_load,
        temperature_C=temperature_C,
        calc_name="bolt_bearing_printed",
    )
    sigma = F / (d * t)
    r = Result(formula="bearing stress = F / (d t), projected area")
    r.values = {"bearing_stress_MPa": sigma, "projected_area_mm2": d * t}
    r.checks.append(Check("bearing_stress", "MPa", sigma, s.allowable_MPa, req, s.source))
    r.assumptions += [
        "uniform pressure on the projected area d x t; the real peak is higher",
        (
            "no published bearing test of printed plastic was found: the limit is the "
            "material's tensile allowable, a stand-in"
        ),
        "hole far enough from the edge that tear-out does not govern (not checked)",
    ]
    s.apply_to(r)
    return r


def _insert_test(size: str, method: str, material: str) -> tuple[str, dict[str, Any] | None, str]:
    db = data("inserts")
    choice("method", method, db["methods"])
    family = material
    pm = data("printed_materials")["materials"]
    if material in pm:
        family = pm[material]["family"]
    key = f"{size}/{method}/{family}"
    return key, db["tests"].get(key), family


def _insert_common(r: Result, infill_percent: float | None) -> bool:
    """Add the shared assumptions. Returns False if the tests do not cover the infill."""
    r.assumptions += [
        "limit is the mean of a few CNC Kitchen test samples, not a minimum",
        "insert or thread installed as in the test (correct hole, full depth, square)",
    ]
    if infill_percent is None:
        r.assumptions.append(
            "the tests were solid (100% infill): assumes a solid boss round the thread"
        )
        return True
    if number("infill_percent", infill_percent) < 100:
        r.unknowns.append(
            "the tests were solid; no published pull-out data for this infill in PLA or PETG "
            "(infill had the largest effect in Kastner 2023): use a solid boss or test it"
        )
        return False
    return True


@calc("insert_pullout", "fasteners")
def insert_pullout(
    *,
    size: str,
    method: str,
    material: str,
    load_N: float,
    safety_factor: float,
    infill_percent: float | None = None,
) -> Result:
    """Pull-out of a heat-set insert, plain thread, helicoil or captured nut in printed plastic.

    Inputs:
    size: thread size, e.g. M3
    method: heat_set_insert, screw_into_plastic, helicoil, nut_side_pocket or nut_far_pocket
    material: printed material name or family (PLA, PETG)
    load_N: axial force pulling the thread out (include preload if tightened)
    safety_factor: required safety factor
    infill_percent: infill round the thread; below 100 the tests do not apply
    """
    F = load("load_N", load_N)
    req = required_sf(safety_factor)
    key, test, _family = _insert_test(size, method, material)
    r = Result(formula="measured pull-out force (CNC Kitchen tests), no formula")
    covered = _insert_common(r, infill_percent)
    limit = None
    src = ""
    if test is None or test.get("pullout_kg") is None:
        r.unknowns.append(f"no published pull-out test for {key}")
    else:
        src = test["source"]
        r.values["test_setup"] = test["setup"]
        if covered:
            limit = test["pullout_kg"] * G
    r.values["pullout_limit_N"] = limit
    r.checks.append(Check("pullout_force", "N", F, limit, req, src))
    r.assumptions.append(
        "an M3 bolt tightened to 1 N·m gives over 1500 N of preload; count it in load_N"
    )
    return r


@calc("insert_torque_out", "fasteners")
def insert_torque_out(
    *,
    size: str,
    method: str,
    material: str,
    torque_Nm: float,
    safety_factor: float,
    infill_percent: float | None = None,
) -> Result:
    """Tightening torque against the torque that spun or stripped the thread in tests.

    Inputs:
    size: thread size, e.g. M3
    method: heat_set_insert, screw_into_plastic, helicoil, nut_side_pocket or nut_far_pocket
    material: printed material name or family (PLA, PETG)
    torque_Nm: tightening torque
    safety_factor: required safety factor
    infill_percent: infill round the thread; below 100 the tests do not apply
    """
    T = load("torque_Nm", torque_Nm)
    req = required_sf(safety_factor)
    key, test, _family = _insert_test(size, method, material)
    r = Result(formula="measured torque-out (CNC Kitchen tests), no formula")
    covered = _insert_common(r, infill_percent)
    limit = None
    src = ""
    if test is None or test.get("torque_out_Nm") is None:
        r.unknowns.append(f"no published torque-out test for {key}")
    else:
        src = test["source"]
        r.values["test_note"] = test["torque_note"]
        if covered:
            limit = float(test["torque_out_Nm"])
    r.values["torque_out_limit_Nm"] = limit
    r.checks.append(Check("tightening_torque", "Nm", T, limit, req, src))
    return r


def _xy(name: str, v: Any) -> tuple[float, float]:
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise JigError("invalid_input", f"{name} must be [x_mm, y_mm]", value=v)
    return number(f"{name}[0]", v[0]), number(f"{name}[1]", v[1])


@calc("bolt_group", "fasteners")
def bolt_group(
    *,
    bolts_mm: list,
    force_N: float,
    force_point_mm: list,
    force_direction_deg: float,
    safety_factor: float | None = None,
    bolt_capacity_N: float | None = None,
    size: str | None = None,
    property_class: str | None = None,
) -> Result:
    """Shear load on each bolt of a group from an in-plane force that may be offset.

    Inputs:
    bolts_mm: bolt centres [[x, y], ...] in the joint plane, at least 2
    force_N: magnitude of the in-plane force
    force_point_mm: [x, y] of a point on the force's line of action
    force_direction_deg: direction of the force in the plane, degrees from +x
    safety_factor: required safety factor (needed for a check)
    bolt_capacity_N: shear capacity of one bolt (or give size and property_class)
    size: bolt size for the capacity, e.g. M4
    property_class: bolt class for the capacity, e.g. 8.8
    """
    if not isinstance(bolts_mm, list) or len(bolts_mm) < 2:
        raise JigError("invalid_input", "bolts_mm needs at least 2 bolt centres")
    pts = [_xy(f"bolts_mm[{i}]", b) for i, b in enumerate(bolts_mm)]
    F = load("force_N", force_N)
    px, py = _xy("force_point_mm", force_point_mm)
    ang = math.radians(number("force_direction_deg", force_direction_deg))
    fx, fy = F * math.cos(ang), F * math.sin(ang)
    n = len(pts)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    # Moment of the force about the group centroid (N·mm, counter-clockwise positive).
    m = (px - cx) * fy - (py - cy) * fx
    r2 = sum((x - cx) ** 2 + (y - cy) ** 2 for x, y in pts)
    if r2 == 0:
        raise JigError("invalid_input", "bolt centres must not all coincide")
    forces = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        # Direct share plus the torsional share, perpendicular to the radius.
        bx = fx / n - m * dy / r2
        by = fy / n + m * dx / r2
        forces.append(math.hypot(bx, by))
    fmax = max(forces)
    r = Result(formula="elastic bolt-group method: F/n + M r_i / sum(r^2) (Shigley 8-12)")
    r.values = {
        "centroid_mm": [cx, cy],
        "moment_Nmm": m,
        "bolt_forces_N": forces,
        "max_bolt_force_N": fmax,
        "max_bolt_index": forces.index(fmax),
    }
    r.assumptions += [
        "all bolts the same size; plate rigid; load shared elastically about the centroid",
        "bolts in clearance holes all bearing (no clamp friction carried)",
        "force in the joint plane only; out-of-plane loads and prying not included",
    ]
    cap = None
    src = ""
    if bolt_capacity_N is not None:
        cap = positive("bolt_capacity_N", bolt_capacity_N)
        src = "given by the caller"
    elif size is not None and property_class is not None:
        sub = bolt_shear(size=size, property_class=property_class, load_N=fmax, safety_factor=1.0)
        cap = sub.values["shear_capacity_N"]
        src = sub.checks[0].limit_source
        r.assumptions += [a for a in sub.assumptions if a not in r.assumptions]
    if safety_factor is not None:
        req = required_sf(safety_factor)
        if cap is None:
            raise JigError(
                "missing_input",
                "bolt_group needs bolt_capacity_N, or size and property_class, for a check",
                missing_one_of=["bolt_capacity_N", "size+property_class"],
            )
        r.checks.append(Check("max_bolt_shear_force", "N", fmax, cap, req, src))
    return r
