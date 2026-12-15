"""Shared pieces of the physics module: the result type, input checks, the calc registry
and the data-file loader. Standard library only, so the module imports instantly."""

from __future__ import annotations

import functools
import inspect
import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib import resources
from typing import Any

from jig.core import JigError

#: A margin within this fraction above the required safety factor is "borderline" (spec 6.4).
BORDERLINE_BAND = 0.20

#: Standard acceleration of gravity, m/s² (CGPM 1901 conventional value).
G = 9.80665

_STATUS_RANK = {"pass": 0, "info": 0, "borderline": 1, "unknown": 2, "fail": 3}


# --------------------------------------------------------------------------- results


@dataclass
class Check:
    """One comparison of a computed demand with a capacity.

    value is the demand (stress, force, torque, current...) and limit the capacity it is
    compared with, in the same unit. The safety factor is limit / value. A limit of None
    means the capacity could not be sourced: the check is "unknown", never a pass.
    """

    name: str
    unit: str
    value: float
    limit: float | None
    required_safety_factor: float
    limit_source: str = ""
    unknown_reason: str = ""

    @property
    def safety_factor(self) -> float | None:
        if self.limit is None:
            return None
        if self.value <= 0:
            return math.inf
        return self.limit / self.value

    @property
    def status(self) -> str:
        sf = self.safety_factor
        if sf is None:
            return "unknown"
        if sf < self.required_safety_factor:
            return "fail"
        if sf < self.required_safety_factor * (1.0 + BORDERLINE_BAND):
            return "borderline"
        return "pass"

    def to_dict(self) -> dict[str, Any]:
        sf = self.safety_factor
        out: dict[str, Any] = {
            "name": self.name,
            "status": self.status,
            f"value_{self.unit}": self.value,
            f"limit_{self.unit}": self.limit,
            "safety_factor": None if sf is None or math.isinf(sf) else sf,
            "required_safety_factor": self.required_safety_factor,
        }
        if self.limit_source:
            out["limit_source"] = self.limit_source
        if self.unknown_reason:
            out["unknown_reason"] = self.unknown_reason
        return out


@dataclass
class Result:
    """What every calculation returns.

    formula: the formula's name and where it comes from.
    values: every computed number, keyed with a unit suffix.
    checks: the comparisons against limits (empty for pure computations such as a ratio).
    assumptions: plain-word statements the numbers rest on.
    warnings: things that do not change the numbers but must reach the reviewer
        (creep, heat); any warning turns a pass into borderline.
    unknowns: what could not be computed or sourced, with the reason.
    """

    formula: str
    values: dict[str, Any] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    calc: str = ""
    inputs: dict[str, Any] = field(default_factory=dict)

    @property
    def governing(self) -> Check | None:
        """The check closest to failing: unknown first, then the lowest SF / required."""
        if not self.checks:
            return None

        def key(c: Check) -> tuple[int, float]:
            sf = c.safety_factor
            if sf is None:
                return (0, 0.0)
            return (1, sf / c.required_safety_factor)

        return min(self.checks, key=key)

    @property
    def status(self) -> str:
        if not self.checks:
            return "info"
        worst = max((c.status for c in self.checks), key=lambda s: _STATUS_RANK[s])
        if worst == "pass" and self.warnings:
            return "borderline"
        return worst

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"ok": True, "calc": self.calc, "status": self.status}
        gov = self.governing
        if gov is not None:
            sf = gov.safety_factor
            out["governing"] = gov.name
            out["unit"] = gov.unit
            out["value"] = gov.value
            out["limit"] = gov.limit
            out["safety_factor"] = None if sf is None or math.isinf(sf) else sf
            out["required_safety_factor"] = gov.required_safety_factor
        out["formula"] = self.formula
        out["values"] = self.values
        if self.checks:
            out["checks"] = [c.to_dict() for c in self.checks]
        out["assumptions"] = self.assumptions
        if self.warnings:
            out["warnings"] = self.warnings
        if self.unknowns:
            out["unknowns"] = self.unknowns
        out["inputs"] = self.inputs
        return out


def to_json_dict(result: Result) -> dict[str, Any]:
    """The compact JSON dict for a result (floats are rounded later by jig.core.emit)."""
    return result.to_dict()


# --------------------------------------------------------------------------- input checks


def number(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise JigError("invalid_input", f"{name} must be a number", input=name, value=value)
    if not math.isfinite(value):
        raise JigError("invalid_input", f"{name} must be finite", input=name, value=str(value))
    return float(value)


def positive(name: str, value: Any) -> float:
    v = number(name, value)
    if v <= 0:
        raise JigError("invalid_input", f"{name} must be greater than zero", input=name, value=v)
    return v


def non_negative(name: str, value: Any) -> float:
    v = number(name, value)
    if v < 0:
        raise JigError("invalid_input", f"{name} must not be negative", input=name, value=v)
    return v


def load(name: str, value: Any) -> float:
    """A load magnitude: must be above zero. A check at zero load proves nothing, and a
    negative value usually means a sign convention mix-up; give the magnitude."""
    v = number(name, value)
    if v < 0:
        raise JigError(
            "negative_load",
            f"{name} is negative; give the magnitude (direction is set by the case)",
            input=name,
            value=v,
        )
    if v == 0:
        raise JigError(
            "zero_load", f"{name} is zero; a check at zero load proves nothing", input=name
        )
    return v


def required_sf(value: Any, name: str = "safety_factor") -> float:
    v = number(name, value)
    if v < 1.0:
        raise JigError("invalid_input", f"{name} must be at least 1", input=name, value=v)
    return v


def fraction(name: str, value: Any) -> float:
    v = number(name, value)
    if not 0 < v <= 1:
        raise JigError("invalid_input", f"{name} must be in (0, 1]", input=name, value=v)
    return v


def choice(name: str, value: Any, options: list[str] | tuple[str, ...]) -> str:
    if value not in options:
        raise JigError(
            "invalid_input",
            f"{name} must be one of: {', '.join(options)}",
            input=name,
            value=value,
            options=list(options),
        )
    return value


def need_one(names_values: dict[str, Any], calc: str) -> None:
    """Raise unless at least one of the given optional inputs is set."""
    if all(v is None for v in names_values.values()):
        names = list(names_values)
        raise JigError(
            "missing_input",
            f"{calc} needs one of: {', '.join(names)}",
            missing_one_of=names,
        )


# --------------------------------------------------------------------------- registry

_UNIT_SUFFIXES = [
    "N_per_mm",
    "kgm2",
    "m_s2",
    "mm_s",
    "rad_s",
    "mm4",
    "mm3",
    "mm2",
    "mm",
    "deg",
    "MPa",
    "Nm",
    "N",
    "g",
    "s",
    "rpm",
    "V",
    "A",
    "W",
    "C",
    "ratio",
    "percent",
]


def unit_of(name: str) -> str:
    for suffix in _UNIT_SUFFIXES:
        if name.endswith("_" + suffix):
            return suffix
    return ""


@dataclass
class CalcSpec:
    name: str
    group: str
    summary: str
    func: Callable[..., Result]
    params: dict[str, inspect.Parameter]
    param_help: dict[str, str]


CALCS: dict[str, CalcSpec] = {}


def _param_help(doc: str) -> dict[str, str]:
    """Read 'name: text' lines from the 'Inputs:' block of a docstring."""
    out: dict[str, str] = {}
    in_block = False
    current = None
    for raw in doc.splitlines():
        line = raw.strip()
        if line == "Inputs:":
            in_block = True
            continue
        if not in_block:
            continue
        if not line:
            current = None
            continue
        head, sep, tail = line.partition(":")
        if sep and head.isidentifier() and " " not in head:
            current = head
            out[head] = tail.strip()
        elif current:
            out[current] += " " + line
    return out


def calc(name: str, group: str) -> Callable[[Callable[..., Result]], Callable[..., Result]]:
    """Register a calculation. The function takes keyword-only inputs and returns a Result.

    The wrapper rejects unknown inputs, names missing ones in a JigError, and fills in
    Result.calc and Result.inputs (the inputs echoed as given)."""

    def deco(fn: Callable[..., Result]) -> Callable[..., Result]:
        sig = inspect.signature(fn)
        params = dict(sig.parameters)
        doc = inspect.getdoc(fn) or ""
        summary = doc.splitlines()[0] if doc else name

        @functools.wraps(fn)
        def wrapper(**kwargs: Any) -> Result:
            unknown = sorted(set(kwargs) - set(params))
            if unknown:
                raise JigError(
                    "unknown_input",
                    f"{name} does not take: {', '.join(unknown)}",
                    unknown=unknown,
                    accepted=list(params),
                )
            missing = [
                p for p, spec in params.items() if spec.default is spec.empty and p not in kwargs
            ]
            if missing:
                raise JigError(
                    "missing_input",
                    f"{name} is missing: {', '.join(missing)}",
                    missing=missing,
                )
            result = fn(**kwargs)
            result.calc = name
            result.inputs = dict(kwargs)
            return result

        CALCS[name] = CalcSpec(name, group, summary, wrapper, params, _param_help(doc))
        return wrapper

    return deco


# --------------------------------------------------------------------------- data files


@functools.cache
def data(name: str) -> dict[str, Any]:
    """Load one JSON data file from jig/physics/data/."""
    text = resources.files("jig.physics").joinpath("data", f"{name}.json").read_text("utf-8")
    return json.loads(text)


def lookup(table: str, key: str, section: str | None = None) -> dict[str, Any]:
    d = data(table)
    entries = d[section] if section else d
    if key not in entries or key.startswith("_"):
        options = sorted(k for k in entries if not k.startswith("_"))
        raise JigError(
            "unknown_name",
            f"{key!r} is not in the {table} data",
            value=key,
            options=options,
        )
    return entries[key]
