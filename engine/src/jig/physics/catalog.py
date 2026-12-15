"""Loads every calculation module so the registry is complete, and answers list, describe
and run. Pure Python: imports in milliseconds."""

from __future__ import annotations

import inspect
from typing import Any

from jig.core import JigError
from jig.physics import (  # noqa: F401  (imported for their @calc registrations)
    beams,
    contact,
    drives,
    fasteners,
    materials,
    motion,
    motors,
    shafts,
)
from jig.physics._base import CALCS, Result, data, unit_of


def list_calcs() -> list[dict[str, str]]:
    return [
        {"name": s.name, "group": s.group, "summary": s.summary}
        for s in sorted(CALCS.values(), key=lambda s: (s.group, s.name))
    ]


def _options_for(name: str) -> dict[str, list[str]]:
    """Names that a calc's string inputs accept, so describe shows them."""
    out: dict[str, list[str]] = {}
    params = CALCS[name].params
    if "material" in params or "hub_material" in params or "key_material" in params:
        out["material"] = (
            materials.material_names()["printed"] + materials.material_names()["metal"]
        )
    if "tpu_grade" in params:
        t = data("tpu")
        out["tpu_grade"] = sorted(t["grades"]) + sorted(t["groups"])
    if "motor" in params:
        out["motor"] = sorted(data("motors")["motors"])
    if "servo" in params:
        out["servo"] = sorted(data("motors")["servos"])
    if "profile" in params:
        out["profile"] = sorted(data("belts")["profiles"])
    if "property_class" in params:
        out["property_class"] = sorted(
            k for k in data("fasteners")["property_classes"] if not k.startswith("_")
        )
        out["size"] = sorted(
            k for k in data("fasteners")["stress_area_mm2"] if not k.startswith("_")
        )
    if "bearing" in params:
        out["bearing"] = sorted(data("bearings")["bearings"])
    if "method" in params:
        out["method"] = data("inserts")["methods"]
    return out


def describe(name: str) -> dict[str, Any]:
    if name not in CALCS:
        raise JigError("unknown_calc", f"no calculation named {name!r}", options=sorted(CALCS))
    spec = CALCS[name]
    inputs = []
    for pname, p in spec.params.items():
        item: dict[str, Any] = {"name": pname, "required": p.default is inspect.Parameter.empty}
        unit = unit_of(pname)
        if unit:
            item["unit"] = unit
        if not item["required"] and p.default is not None:
            item["default"] = p.default
        if pname in spec.param_help:
            item["help"] = spec.param_help[pname]
        inputs.append(item)
    out = {"name": name, "group": spec.group, "summary": spec.summary, "inputs": inputs}
    opts = _options_for(name)
    if opts:
        out["options"] = opts
    return out


def run(name: str, inputs: dict[str, Any]) -> Result:
    if name not in CALCS:
        raise JigError("unknown_calc", f"no calculation named {name!r}", options=sorted(CALCS))
    if not isinstance(inputs, dict):
        raise JigError("invalid_input", "inputs must be a JSON object")
    return CALCS[name].func(**inputs)
