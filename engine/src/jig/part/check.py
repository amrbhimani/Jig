"""Checks on a loaded part that pydantic cannot do: names, references, units, parameter values."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from jig.core import JigError
from jig.part import expr as ex
from jig.part.schema import Expr, PartFile, parse_entity

# Which kind of quantity each expression field holds.
_LENGTH = {"distance", "offset", "d", "r", "radius", "depth", "thickness", "spacing", "spacing2", "width"}
_ANGLE = {"angle"}
_COUNT = {"count", "count2"}

PATTERNABLE = {"extrude", "cut", "revolve", "hole", "pattern", "circular_pattern", "mirror"}


def field_kind(field: str) -> str:
    if field in _ANGLE:
        return "angle"
    if field in _COUNT:
        return "number"
    return "length"


def param_env(part: PartFile, overrides: dict[str, float | str] | None = None) -> tuple[dict, dict]:
    """(values, units) for every parameter, in order, with --set overrides applied."""
    overrides = dict(overrides or {})
    names = [p.name for p in part.params]
    for k in overrides:
        if k not in names:
            raise JigError("unknown_param", f"--set {k}: no parameter called {k!r}; parameters: {', '.join(names)}",
                           param=k)
    env: dict[str, float] = {}
    units: dict[str, str] = {}
    for p in part.params:
        units[p.name] = p.unit
        node = p.value.node
        if p.name in overrides:
            try:
                node = ex.parse(overrides[p.name])
            except ValueError as err:
                raise JigError("bad_param", f"--set {p.name}: {err}", param=p.name) from None
        kind = {"mm": "length", "deg": "angle", "": "number"}[p.unit]
        try:
            env[p.name] = ex.evaluate(node, env, units, kind)
        except ValueError as err:
            raise JigError("bad_param", f"parameter {p.name!r}: value {err}", param=p.name) from None
    return env, units


def _walk_exprs(obj: Any, path: str = ""):
    """Yield (field path, last field name, Expr) for every expression inside a model or entity."""
    if isinstance(obj, Expr):
        yield path, path.split(".")[-1].split("[")[0], obj
        return
    if isinstance(obj, tuple) and obj and all(isinstance(v, Expr) for v in obj):
        for i, v in enumerate(obj):
            yield f"{path}[{i}]", "coord", v
        return
    if isinstance(obj, BaseModel):
        for k in type(obj).model_fields:
            v = getattr(obj, k)
            if v is None:
                continue
            key = "from" if k == "from_" else k
            yield from _walk_exprs(v, f"{path}.{key}" if path else key)
        return
    if isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_exprs(v, f"{path}[{i}]")


def check_part(part: PartFile) -> None:
    seen = set()
    for p in part.params:
        ex.check_name(p.name)
        if p.name in seen:
            raise JigError("duplicate_param", f"parameter {p.name!r} is defined twice", param=p.name)
        seen.add(p.name)
        unknown = ex.names(p.value.node) - seen
        if unknown:
            raise JigError("unknown_param", f"parameter {p.name!r} uses {sorted(unknown)} before they are defined",
                           param=p.name)
    env, units = param_env(part)

    kinds: dict[str, str] = {}
    for f in part.features:
        if f.name in kinds:
            raise JigError("duplicate_feature", f"two features are called {f.name!r}; names must be unique",
                           feature=f.name)
        where = f"feature {f.name!r} ({f.kind})"
        bad = sorted(set(f.name) & set(".,()=:"))
        if bad:
            raise JigError("bad_feature_name", f"{where}: names may not contain {' '.join(bad)} (rules use them)",
                           feature=f.name)

        def ref(name: str, want: tuple[str, ...], field: str, where=where, f=f):
            if name not in kinds:
                raise JigError("unknown_feature", f"{where}: '{field}' names {name!r}, which is not an earlier feature",
                               feature=f.name, field=field, ref=name)
            if kinds[name] not in want:
                raise JigError("wrong_feature_kind",
                               f"{where}: '{field}' names {name!r}, a {kinds[name]}; expected {' or '.join(want)}",
                               feature=f.name, field=field, ref=name)

        if f.kind == "sketch":
            if (f.plane is None) == (f.on is None):
                raise JigError("bad_field", f"{where}: give exactly one of 'plane' (XY, XZ, YZ or a plane feature) "
                               "or 'on' (a face rule such as Plate.top)", feature=f.name, field="plane")
            if f.plane is not None and f.plane not in ("XY", "XZ", "YZ"):
                ref(f.plane, ("plane",), "plane")
            if not f.entities:
                raise JigError("bad_field", f"{where}: 'entities' is empty", feature=f.name, field="entities")
            f._parsed = [parse_entity(f.name, i, e) for i, e in enumerate(f.entities)]
            for i, ent in enumerate(f._parsed):
                k = next(iter(type(ent).model_fields))
                body = getattr(ent, k)
                if k == "circle" and (body.d is None) == (body.r is None):
                    raise JigError("bad_entity", f"sketch {f.name!r}: circle {i + 1} needs exactly one of d or r",
                                   feature=f.name, entity=i + 1)
                if k == "rect" and (body.center is None) == (body.corner is None):
                    raise JigError("bad_entity", f"sketch {f.name!r}: rect {i + 1} needs exactly one of center or "
                                   "corner", feature=f.name, entity=i + 1)
                if k == "polygon" and (body.across_flats is None) == (body.d is None):
                    raise JigError("bad_entity", f"sketch {f.name!r}: polygon {i + 1} needs exactly one of "
                                   "across_flats or d", feature=f.name, entity=i + 1)
                for path, field, e in _walk_exprs(ent):
                    _check_expr(f"sketch {f.name!r} entity {i + 1} {path}", e, env, units, "length", f.name, path)
        else:
            for path, field, e in _walk_exprs(f):
                _check_expr(where + f" field '{path}'", e, env, units, field_kind(field), f.name, path)

        if f.kind in ("extrude", "cut", "revolve", "hole"):
            ref(f.sketch, ("sketch",), "sketch")
        if f.kind == "loft":
            for s in f.sketches:
                ref(s, ("sketch",), "sketches")
        if f.kind == "cut" and (f.distance is None) == (not f.through_all):
            raise JigError("bad_field", f"{where}: give either 'distance' or 'through_all: true'",
                           feature=f.name, field="distance")
        if f.kind == "hole":
            if (f.depth is None) == (not f.through_all):
                raise JigError("bad_field", f"{where}: give either 'depth' or 'through_all: true'",
                               feature=f.name, field="depth")
            if f.counterbore is not None and f.countersink is not None:
                raise JigError("bad_field", f"{where}: a hole has a counterbore or a countersink, not both",
                               feature=f.name, field="counterbore")
        if f.kind in ("pattern", "circular_pattern", "mirror"):
            if (f.features is None) == (f.bodies is None):
                raise JigError("bad_field", f"{where}: give exactly one of 'features' or 'bodies'",
                               feature=f.name, field="features")
            for n in f.features or []:
                ref(n, tuple(sorted(PATTERNABLE)), "features")
        if f.kind == "pattern":
            second = [f.direction2 is not None, f.count2 is not None, f.spacing2 is not None]
            if any(second) and not all(second):
                raise JigError("bad_field", f"{where}: a second direction needs direction2, count2 and spacing2",
                               feature=f.name, field="direction2")
        kinds[f.name] = f.kind


def _check_expr(where: str, e: Expr, env: dict, units: dict, kind: str, feature: str, field: str) -> None:
    unknown = ex.names(e.node) - set(env)
    if unknown:
        raise JigError("unknown_param", f"{where}: {e.raw!r} uses unknown parameter(s) {sorted(unknown)}",
                       feature=feature, field=field, params=sorted(unknown))
    try:
        ex.evaluate(e.node, env, units, kind)
    except ValueError as err:
        raise JigError("bad_units", f"{where}: {e.raw!r} {err}", feature=feature, field=field) from None
