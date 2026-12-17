"""Part format v0: pydantic models for the YAML part file, and the loader.

A part file:

    jig_part: 0
    name: Motor bracket
    params:
      - {name: plate_w, value: 48, unit: mm, comment: Plate width}
    features:
      - sketch: Plate profile
        plane: XY
        entities:
          - rect: {center: [0, 0], size: [plate_w, plate_h]}
      - extrude: Plate
        sketch: Plate profile
        distance: plate_t

Each feature is a mapping whose first key is its kind and whose value is its name; the rest are
its fields. Every feature becomes exactly one item in the Fusion timeline, in the same order.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    field_validator,
    model_validator,
)

from jig.core import JigError
from jig.part import expr as ex

FORMAT_VERSION = 0


# ---------- expressions as a field type ----------

class Expr:
    """A dimension: a number or an expression of parameters, kept with its source text."""

    __slots__ = ("node", "raw")

    def __init__(self, raw: Any):
        self.raw = raw
        self.node = ex.parse(raw)

    def __repr__(self) -> str:
        return f"Expr({self.raw!r})"

    @property
    def text(self) -> str:
        return ex.to_text(self.node)


def _to_expr(v: Any) -> Expr:
    if isinstance(v, Expr):
        return v
    try:
        return Expr(v)
    except (ValueError, TypeError) as err:
        raise ValueError(str(err)) from None


E = Annotated[Any, BeforeValidator(_to_expr)]


def _to_point(v: Any) -> tuple:
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        raise ValueError(f"expected a point [x, y], got {v!r}")
    return (_to_expr(v[0]), _to_expr(v[1]))


P2 = Annotated[Any, BeforeValidator(_to_point)]

Axis = Literal["X", "Y", "Z"]
SignedAxis = Literal["X", "Y", "Z", "+X", "+Y", "+Z", "-X", "-Y", "-Z"]
BasePlane = Literal["XY", "XZ", "YZ"]
Op = Literal["new", "join", "cut", "intersect"]
Selector = str | list[str]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)


# ---------- params ----------

class Param(_M):
    name: str
    value: E
    unit: Literal["mm", "deg", ""] = "mm"
    comment: str = ""


# ---------- sketch entities ----------

class PointE(_M):
    point: P2


class _Line(_M):
    from_: P2 = Field(alias="from")
    to: P2


class LineE(_M):
    line: _Line


class _Arc(_M):
    from_: P2 = Field(alias="from")
    to: P2
    center: P2


class ArcE(_M):
    arc: _Arc


class _Circle(_M):
    center: P2
    d: E | None = None
    r: E | None = None


class CircleE(_M):
    circle: _Circle


class _Rect(_M):
    center: P2 | None = None
    corner: P2 | None = None
    size: P2


class RectE(_M):
    rect: _Rect


class _Slot(_M):
    from_: P2 = Field(alias="from")
    to: P2
    width: E


class SlotE(_M):
    slot: _Slot


class _Polygon(_M):
    center: P2
    sides: int = Field(ge=3, le=64)
    across_flats: E | None = None
    d: E | None = None  # circumscribed (corner to corner) diameter
    angle: float = 0.0  # rotation in degrees of the first corner (or flat); a plain number


class PolygonE(_M):
    polygon: _Polygon


Entity = PointE | LineE | ArcE | CircleE | RectE | SlotE | PolygonE
ENTITY_KINDS = ("point", "line", "arc", "circle", "rect", "slot", "polygon")


# ---------- features ----------

class _F(_M):
    name: str


class PlaneF(_F):
    kind: Literal["plane"]
    base: BasePlane
    offset: E


class SketchF(_F):
    kind: Literal["sketch"]
    plane: str | None = None  # XY, XZ, YZ or the name of a plane feature
    on: str | None = None  # a face rule matching exactly one flat face, e.g. Plate.top
    entities: list[dict[str, Any]]
    _parsed: list = PrivateAttr(default_factory=list)


class ExtrudeF(_F):
    kind: Literal["extrude"]
    sketch: str
    distance: E
    direction: Literal["normal", "reverse", "symmetric"] = "normal"
    op: Op | None = None
    body: str | None = None


class CutF(_F):
    kind: Literal["cut"]
    sketch: str
    distance: E | None = None
    through_all: bool = False
    direction: Literal["normal", "reverse", "symmetric"] | None = None
    body: str | None = None


class RevolveF(_F):
    kind: Literal["revolve"]
    sketch: str
    axis: Axis
    angle: E = None
    op: Op | None = None
    body: str | None = None


class _Counterbore(_M):
    d: E
    depth: E


class _Countersink(_M):
    d: E
    angle: E = None


class HoleF(_F):
    kind: Literal["hole"]
    sketch: str
    d: E
    depth: E | None = None
    through_all: bool = False
    counterbore: _Counterbore | None = None
    countersink: _Countersink | None = None
    body: str | None = None


class FilletF(_F):
    kind: Literal["fillet"]
    edges: Selector
    count: int = Field(ge=1)
    radius: E
    body: str | None = None


class ChamferF(_F):
    kind: Literal["chamfer"]
    edges: Selector
    count: int = Field(ge=1)
    distance: E
    body: str | None = None


class ShellF(_F):
    kind: Literal["shell"]
    faces: Selector
    count: int = Field(ge=1)
    thickness: E
    body: str | None = None


class PatternF(_F):
    kind: Literal["pattern"]
    features: list[str] | None = None
    bodies: list[str] | None = None
    direction: SignedAxis
    count: E
    spacing: E
    direction2: SignedAxis | None = None
    count2: E | None = None
    spacing2: E | None = None


class CircularPatternF(_F):
    kind: Literal["circular_pattern"]
    features: list[str] | None = None
    bodies: list[str] | None = None
    axis: Axis
    count: E
    angle: E = None


class MirrorF(_F):
    kind: Literal["mirror"]
    features: list[str] | None = None
    bodies: list[str] | None = None
    plane: BasePlane
    join: bool = False


class CombineF(_F):
    kind: Literal["combine"]
    target: str
    tools: list[str]
    op: Literal["join", "cut", "intersect"] = "join"
    keep_tools: bool = False


class LoftF(_F):
    """Native only in version 1 (spec 8): Fusion gets a STEP body from this feature on."""

    kind: Literal["loft"]
    sketches: list[str] = Field(min_length=2)
    op: Op | None = None
    body: str | None = None


Feature = Annotated[
    PlaneF | SketchF | ExtrudeF | CutF | RevolveF | HoleF | FilletF | ChamferF | ShellF
    | PatternF | CircularPatternF | MirrorF | CombineF | LoftF,
    Field(discriminator="kind"),
]
FEATURE_KINDS = (
    "plane", "sketch", "extrude", "cut", "revolve", "hole", "fillet", "chamfer", "shell",
    "pattern", "circular_pattern", "mirror", "combine", "loft",
)


class PrintOrientation(_M):
    """How the part sits on the printer bed, in the part frame: `bed_normal` points down into
    the bed; `bed_x` (optional, at right angles to it) fixes the part's direction along the
    bed's x axis, for a part whose layer lines must run one way. Directions need not be unit
    length; they are normalised when read. The same convention as a brief's print_orientation
    and jig.export's plate."""

    bed_normal: tuple[float, float, float]
    bed_x: tuple[float, float, float] | None = None
    reason: str = ""

    @field_validator("bed_normal", "bed_x")
    @classmethod
    def _unit(cls, v, info):
        if v is None:
            return None
        n = sum(c * c for c in v) ** 0.5
        if n < 1e-9:
            raise ValueError(f"{info.field_name} must not be the zero vector")
        return tuple(float(c) / n for c in v)

    @model_validator(mode="after")
    def _square(self):
        if self.bed_x is not None and abs(sum(a * b for a, b in zip(self.bed_normal, self.bed_x))) > 1e-6:
            raise ValueError("bed_x must be at right angles to bed_normal")
        return self


class PartFile(_M):
    jig_part: int = FORMAT_VERSION
    name: str
    description: str = ""
    material: str | None = None
    print_orientation: PrintOrientation | None = None
    params: list[Param] = []
    features: list[Feature]


# ---------- loading ----------

class _Loader(yaml.SafeLoader):
    """YAML 1.2 booleans: only true/false. YAML 1.1 would read `on:` and `yes` as booleans."""


_Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:bool"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
for _ch in "tTfF":
    _Loader.yaml_implicit_resolvers.setdefault(_ch, []).append(
        ("tag:yaml.org,2002:bool", __import__("re").compile(r"^(?:true|True|TRUE|false|False|FALSE)$"))
    )


def read_yaml(text: str):
    return yaml.load(text, Loader=_Loader)

def _loc_text(loc: tuple) -> str:
    out = []
    for p in loc:
        if isinstance(p, int):
            out.append(f"[{p}]")
        else:
            out.append(("." if out else "") + str(p))
    return "".join(out).replace("from_", "from")


def _friendly(err: dict) -> str:
    t = err.get("type", "")
    msg = err.get("msg", "")
    if t == "missing":
        return "is missing"
    if t == "extra_forbidden":
        return "is not a field of this feature (check the spelling)"
    if t == "literal_error":
        return msg.replace("Input should be", "should be")
    msg = msg.removeprefix("Value error, ")
    return msg


def _split_feature(i: int, raw: Any) -> dict:
    if not isinstance(raw, dict):
        raise JigError("bad_feature", f"feature {i + 1} must be a mapping like '- extrude: Plate'", index=i + 1)
    kind = next(iter(raw), None)
    if kind not in FEATURE_KINDS:
        raise JigError(
            "bad_feature",
            f"feature {i + 1} must start with its kind and name, like '- extrude: Plate'; it starts with "
            f"{kind!r}. Kinds: {', '.join(FEATURE_KINDS)}",
            index=i + 1,
            first_key=kind,
        )
    name = raw[kind]
    if not isinstance(name, str) or not name.strip():
        raise JigError("bad_feature", f"feature {i + 1} ({kind}) needs a plain name, like '- {kind}: Plate'",
                       index=i + 1, kind=kind)
    rest = {k: v for k, v in raw.items() if k != kind}
    if "kind" in rest or "name" in rest:
        raise JigError("bad_feature", f"feature {name!r}: 'kind' and 'name' are set by '- {kind}: {name}'",
                       feature=name)
    return {"kind": kind, "name": name.strip(), **rest}


def load_part(source: str | Path | dict) -> PartFile:
    """Read and validate a part file (path, YAML text or an already-parsed dict)."""
    if isinstance(source, dict):
        data = source
        where = "<dict>"
    else:
        p = Path(source)
        if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source and p.suffix in (".yaml", ".yml")):
            if not p.is_file():
                raise JigError("file_not_found", f"no part file at {str(p)!r}", path=str(p))
            text = p.read_text(encoding="utf-8")
            where = str(p)
        else:
            text = str(source)
            where = "<text>"
        try:
            data = read_yaml(text)
        except yaml.YAMLError as err:
            raise JigError("bad_yaml", f"{where}: not valid YAML: {err}", path=where) from None
    if not isinstance(data, dict):
        raise JigError("bad_part", f"{where}: a part file is a mapping with name, params and features", path=where)
    if data.get("jig_part", FORMAT_VERSION) != FORMAT_VERSION:
        raise JigError("bad_version", f"{where}: jig_part must be {FORMAT_VERSION}", path=where)
    feats = data.get("features")
    if not isinstance(feats, list) or not feats:
        raise JigError("bad_part", f"{where}: 'features' must be a non-empty list", path=where)
    data = {**data, "features": [_split_feature(i, f) for i, f in enumerate(feats)]}
    try:
        part = PartFile.model_validate(data)
    except ValidationError as err:
        e = err.errors()[0]
        loc = tuple(e["loc"])
        if loc and loc[0] == "features" and len(loc) > 1:
            f = data["features"][loc[1]]
            # drop the discriminator tag pydantic puts in the path
            rest = tuple(x for x in loc[2:] if x != f["kind"])
            field = _loc_text(rest) or "(feature)"
            raise JigError(
                "bad_field",
                f"feature {f['name']!r} ({f['kind']}): field '{field}' {_friendly(e)}",
                feature=f["name"], kind=f["kind"], field=field, path=where,
            ) from None
        if loc and loc[0] == "params" and len(loc) > 1:
            pr = data["params"][loc[1]] if isinstance(data.get("params"), list) else {}
            pname = pr.get("name", f"#{loc[1] + 1}") if isinstance(pr, dict) else f"#{loc[1] + 1}"
            field = _loc_text(loc[2:]) or "(param)"
            raise JigError("bad_param", f"parameter {pname!r}: field '{field}' {_friendly(e)}",
                           param=pname, field=field, path=where) from None
        raise JigError("bad_part", f"{where}: '{_loc_text(loc)}' {_friendly(e)}", path=where) from None
    from jig.part.check import check_part  # semantic checks: names, references, units

    check_part(part)
    return part


def parse_entity(feature: str, i: int, raw: Any):
    """Validate one sketch entity mapping into its model."""
    if not isinstance(raw, dict) or len(raw) != 1 or next(iter(raw)) not in ENTITY_KINDS:
        raise JigError(
            "bad_entity",
            f"sketch {feature!r}: entity {i + 1} must be one of {', '.join(ENTITY_KINDS)}, "
            f"like '- circle: {{center: [0, 0], d: 4.4}}'",
            feature=feature, entity=i + 1,
        )
    kind = next(iter(raw))
    model = {"point": PointE, "line": LineE, "arc": ArcE, "circle": CircleE, "rect": RectE,
             "slot": SlotE, "polygon": PolygonE}[kind]
    try:
        return model.model_validate(raw)
    except ValidationError as err:
        e = err.errors()[0]
        field = _loc_text(tuple(e["loc"]))
        raise JigError("bad_entity", f"sketch {feature!r}: entity {i + 1} ({kind}): '{field}' {_friendly(e)}",
                       feature=feature, entity=i + 1, field=field) from None
