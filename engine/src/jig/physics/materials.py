"""Allowable stress and stiffness of printed plastics and metals, with the reasons.

Printed parts default to strength across the layers (spec section 14). The across-layer
allowable is the lower of the maker's Z value and the hobby-printer ratio times the maker's
XY value; partial infill applies the one published knock-down; sustained loads and heat add
warnings. A material with no sourced value gives None, and the calling check reports unknown.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

from jig.core import JigError
from jig.physics._base import Check, Result, calc, choice, data, load, number, positive, required_sf

DIRECTIONS = ("across", "along")


@dataclass
class Strength:
    """An allowable stress with everything that has to be said next to it."""

    allowable_MPa: float | None
    source: str
    modulus_MPa: float | None = None
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    kind: str = "printed"

    def apply_to(self, result: Result) -> None:
        for name in ("assumptions", "warnings", "unknowns"):
            target = getattr(result, name)
            for item in getattr(self, name):
                if item not in target:
                    target.append(item)


def _printed_names() -> list[str]:
    return sorted(data("printed_materials")["materials"])


def _metal_names() -> list[str]:
    return sorted(k for k in data("metals")["materials"] if not k.startswith("_"))


def _tpu_names() -> list[str]:
    return sorted(data("tpu")["grades"])


def material_names() -> dict[str, list[str]]:
    return {"printed": _printed_names() + _tpu_names(), "metal": _metal_names()}


def _printed_entry(material: str) -> dict | None:
    """A rigid filament from printed_materials.json, or a TPU grade from tpu.json in the same
    shape (family TPU; the sheets give no heat deflection temperature)."""
    pm = data("printed_materials")["materials"]
    if material in pm:
        return pm[material]
    g = data("tpu")["grades"].get(material)
    if g is None:
        return None
    return {"name": g["name"], "family": "TPU", "tensile_xy_MPa": g.get("tensile_xy_MPa"), "tensile_z_MPa": g.get("tensile_z_MPa"),
            "modulus_xy_MPa": g.get("modulus_MPa"), "modulus_z_MPa": g.get("modulus_z_MPa"), "hdt_045_C": None, "hdt_18_C": None,
            "note": g.get("note"), "source": g["source"]}


def density(material: str) -> dict:
    """The sheet's density of a printed material: {density_g_cm3, source} or {density_g_cm3: None,
    reason}. Never a typical value: a material the data has no sheet density for is unknown."""
    pm = data("printed_materials")["materials"]
    entry = pm.get(material) or data("tpu")["grades"].get(material)
    if entry is None:
        return {"density_g_cm3": None, "reason": f"{material!r} is not a printed material in the data"}
    if entry.get("density_g_cm3") is None:
        return {"density_g_cm3": None, "reason": entry.get("density_note", "density not on the sheet")}
    return {"density_g_cm3": entry["density_g_cm3"], "method": entry.get("density_method"),
            "source": entry.get("density_source", entry["source"])}


def _infill_ratio(infill_percent: float) -> float | None:
    pts = data("printed_materials")["infill_knockdown"]["points_percent_ratio"]
    if infill_percent >= 100:
        return 1.0
    if infill_percent < pts[0][0]:
        return None
    for (x0, y0), (x1, y1) in itertools.pairwise(pts):
        if x0 <= infill_percent <= x1:
            return y0 + (y1 - y0) * (infill_percent - x0) / (x1 - x0)
    return None


def printed_strength(
    material: str,
    direction: str = "across",
    infill_percent: float | None = None,
    wall_count: int | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
) -> Strength:
    db = data("printed_materials")
    m = _printed_entry(material)
    if m is None:
        raise JigError(
            "unknown_material",
            f"{material!r} is not a printed material in the data; use one of the options or give allowable_MPa",
            value=material,
            options=_printed_names() + _tpu_names(),
        )
    choice("direction", direction, DIRECTIONS)
    s = Strength(allowable_MPa=None, source=m["source"], kind="printed")
    xy = m["tensile_xy_MPa"]
    s.assumptions.append(
        f"{m['name']} datasheet values: solid test bars, short-term load, room temperature"
    )
    if m.get("note"):
        s.assumptions.append(m["note"])

    if direction == "along":
        base = xy
        s.modulus_MPa = m["modulus_xy_MPa"]
        s.assumptions.append(
            "load runs along the layers (stated by the caller); across layers is the default"
        )
    else:
        ratios = db["hobby_across_ratio"]
        r = ratios.get(m["family"], ratios["default"])
        candidates = []
        if xy is not None:
            candidates.append(r["ratio"] * xy)
        if m["tensile_z_MPa"] is not None:
            candidates.append(m["tensile_z_MPa"])
        base = min(candidates) if candidates else None
        s.assumptions.append(
            f"load across the layers: allowable = min(datasheet Z, {r['ratio']} x datasheet XY), "
            f"the {r['ratio']} ratio from hobby-printer tests ({r['source'].split(',')[0]})"
        )
        if m["modulus_z_MPa"] is not None:
            s.modulus_MPa = m["modulus_z_MPa"]
        else:
            s.modulus_MPa = m["modulus_xy_MPa"]
            if s.modulus_MPa is not None:
                s.assumptions.append(
                    "no across-layer modulus on the sheet; the XY modulus is used for stiffness"
                )
    if base is None:
        s.unknowns.append(f"{m['name']}: no tensile strength for direction '{direction}'")
        return s

    if infill_percent is None:
        s.assumptions.append(
            "infill not given: strength of solid material; a part with partial infill is weaker"
        )
        allowable = base
    else:
        infill = number("infill_percent", infill_percent)
        if not 0 < infill <= 100:
            raise JigError("invalid_input", "infill_percent must be in (0, 100]", value=infill)
        k = _infill_ratio(infill)
        if k is None:
            s.unknowns.append(f"no published strength data below 20% infill (given {infill:g}%)")
            return s
        allowable = base * k
        if infill < 100:
            s.assumptions.append(
                f"infill knock-down {k:.3f} at {infill:g}% from ABS bars "
                "(Fernandez-Vicente 2016); applying it to other plastics is an assumption"
            )
    if wall_count is not None:
        s.assumptions.append(
            f"{wall_count} walls noted; no published source gives a wall-count knock-down, so "
            "none is applied (more walls help: orientation-and-loads.md section 3)"
        )
    if m["family"] == "TPU":
        s.warnings.append(
            f"{m['name']} stretches a long way before it breaks: the sheet's tensile strength is a breaking "
            "stress, not a working limit, so check how far the part stretches or bends under the load"
        )
    if m["family"] in ("PA", "PA-CF") and "wet" not in material:
        s.warnings.append(
            "nylon values are dry; wet nylon can lose about half its strength (materials.md 6)"
        )
    if sustained_load:
        if m["family"] == "PLA":
            s.warnings.append(
                "PLA under a sustained load creeps most of the common plastics; keep held "
                "loads off PLA (Dogan 2022, orientation-and-loads.md section 4)"
            )
        else:
            s.warnings.append(
                "sustained load: no maker gives creep data, so the short-term strength above "
                "overstates what the part holds for days; recheck preloads during the season"
            )
    if temperature_C is not None:
        t = number("temperature_C", temperature_C)
        hdts = [h for h in (m["hdt_045_C"], m["hdt_18_C"]) if h is not None]
        if hdts:
            hdt = min(hdts)
            band = db["heat"]["warn_within_C"]
            if t >= hdt:
                s.warnings.append(
                    f"{t:g} °C is at or above the heat deflection temperature ({hdt:g} °C): "
                    "the part will sag under load"
                )
                s.unknowns.append("strength above the heat deflection temperature")
                return s
            if t >= hdt - band:
                s.warnings.append(
                    f"{t:g} °C is within {band} °C of the heat deflection temperature "
                    f"({hdt:g} °C); strength falls with heat and the datasheet is at room temperature"
                )
        else:
            s.unknowns.append(f"{m['name']}: no heat deflection temperature on the sheet")
    s.allowable_MPa = allowable
    return s


def metal_strength(material: str) -> Strength:
    db = data("metals")["materials"]
    if material not in db:
        raise JigError(
            "unknown_material",
            f"{material!r} is not a printed material or metal in the data; use one of the options or give allowable_MPa",
            value=material,
            options=_printed_names() + _tpu_names() + _metal_names(),
        )
    m = db[material]
    s = Strength(
        allowable_MPa=m.get("yield_MPa"),
        source=m["source"],
        modulus_MPa=m.get("modulus_MPa"),
        kind="metal",
    )
    s.assumptions.append(f"{m['name']}: allowable is the yield strength ({m.get('basis', '')})")
    if m.get("note"):
        s.assumptions.append(m["note"])
    if s.allowable_MPa is None:
        s.unknowns.append(f"{m['name']}: yield strength not sourced")
    if s.modulus_MPa is None:
        s.unknowns.append(f"{m['name']}: modulus not sourced")
    return s


def strength(
    *,
    material: str | None,
    allowable_MPa: float | None,
    direction: str = "across",
    infill_percent: float | None = None,
    wall_count: int | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
    calc_name: str = "",
) -> Strength:
    """The one entry point used by every stress check: a named material or a user value."""
    if allowable_MPa is not None:
        s = Strength(
            allowable_MPa=positive("allowable_MPa", allowable_MPa),
            source="given by the caller",
        )
        s.assumptions.append(
            "allowable stress given by the caller (e.g. from the team's coupon test)"
        )
        return s
    if material is None:
        raise JigError(
            "missing_input",
            f"{calc_name} needs material or allowable_MPa",
            missing_one_of=["material", "allowable_MPa"],
        )
    if _printed_entry(material) is not None:
        return printed_strength(
            material, direction, infill_percent, wall_count, sustained_load, temperature_C
        )
    return metal_strength(material)


def shear_allowable(s: Strength) -> tuple[float | None, str]:
    """Shear allowable from a tensile allowable. Metals: von Mises 0.577; printed plastics:
    Tresca 0.5, the more cautious of the two, because no shear test of printed parts is sourced."""
    if s.allowable_MPa is None:
        return None, ""
    if s.kind == "metal":
        return 0.577 * s.allowable_MPa, "shear yield = 0.577 x tensile yield (von Mises)"
    return 0.5 * s.allowable_MPa, "shear allowable = 0.5 x tensile allowable (Tresca, cautious)"


def describe_material(name: str) -> dict[str, Any]:
    pm = data("printed_materials")["materials"]
    if name in pm:
        return {"kind": "printed", **pm[name]}
    tg = data("tpu")["grades"]
    if name in tg:
        return {"kind": "printed", "family": "TPU", **tg[name]}
    mm = data("metals")["materials"]
    if name in mm:
        return {"kind": "metal", **mm[name]}
    raise JigError("unknown_material", f"{name!r} is not in the data; `jig physics describe` lists the materials", value=name)


# --------------------------------------------------------------------------- calcs


@calc("printed_allowable", "printed")
def printed_allowable(
    *,
    material: str,
    direction: str = "across",
    infill_percent: float | None = None,
    wall_count: int | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
) -> Result:
    """Allowable stress of a printed plastic, across the layers unless stated otherwise.

    Inputs:
    material: printed material name from the data (jig physics describe printed_allowable lists them)
    direction: across (default, layers pulled apart) or along
    infill_percent: slicer infill; omitted means solid material is assumed and said so
    wall_count: slicer walls; noted, no sourced knock-down exists
    sustained_load: true if the load is held for a long time (preload, spring, held lift)
    temperature_C: hottest temperature the part sees under load
    """
    s = printed_strength(
        material, direction, infill_percent, wall_count, sustained_load, temperature_C
    )
    r = Result(formula="printed allowable: min(Z, ratio x XY) x infill knock-down")
    r.values = {"allowable_MPa": s.allowable_MPa, "modulus_MPa": s.modulus_MPa}
    r.values["source"] = s.source
    s.apply_to(r)
    return r


@calc("printed_stress_check", "printed")
def printed_stress_check(
    *,
    stress_MPa: float,
    safety_factor: float,
    material: str | None = None,
    allowable_MPa: float | None = None,
    direction: str = "across",
    infill_percent: float | None = None,
    wall_count: int | None = None,
    sustained_load: bool = False,
    temperature_C: float | None = None,
) -> Result:
    """Compare a stress computed elsewhere with a printed (or metal) material's allowable.

    Inputs:
    stress_MPa: the peak tensile or bending stress
    safety_factor: required safety factor
    material: material name (or give allowable_MPa)
    allowable_MPa: the allowable stress, e.g. from a coupon test
    direction: across (default) or along the layers
    infill_percent: slicer infill
    wall_count: slicer walls
    sustained_load: true if the load is held for a long time
    temperature_C: hottest temperature under load
    """
    stress = load("stress_MPa", stress_MPa)
    req = required_sf(safety_factor)
    s = strength(
        material=material,
        allowable_MPa=allowable_MPa,
        direction=direction,
        infill_percent=infill_percent,
        wall_count=wall_count,
        sustained_load=sustained_load,
        temperature_C=temperature_C,
        calc_name="printed_stress_check",
    )
    r = Result(formula="stress <= allowable / safety factor")
    r.checks.append(Check("stress", "MPa", stress, s.allowable_MPa, req, s.source))
    s.apply_to(r)
    return r
