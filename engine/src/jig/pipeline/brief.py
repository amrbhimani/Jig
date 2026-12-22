"""The brief: the machine-checkable contract (`brief.json`) written by the planner on "go".

The format is documented for planners in docs/brief-format.md. This module holds the pydantic
models, validation with errors a planner can act on, the content hash, freezing (approval
records and kept versions) and the stage each requirement belongs to.

Frames: part-frame values are in the part file's own frame; robot-frame values in the
snapshot's robot frame (mm, the snapshot's up axis). Every number carries its unit in its name.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from jig.core import JigError

FORMAT_VERSION = 0
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

Vec3 = tuple[float, float, float]
STAGES = ("part", "fit", "physics")


def _unit(v: Vec3, what: str) -> Vec3:
    n = math.sqrt(sum(x * x for x in v))
    if n < 1e-9:
        raise ValueError(f"{what} has zero length; give a direction such as [0, 0, 1]")
    if abs(n - 1.0) > 1e-6:
        raise ValueError(f"{what} must have length 1 (it has {n:.6f}); divide each number by {n:.6f}")
    return v


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- shared pieces

SourceKind = Literal["snapshot", "vendor", "fit_test", "user", "team_config", "derived"]


class Source(_M):
    """Where a number came from. Every requirement, placement and orientation names one."""

    id: str
    kind: SourceKind
    ref: str  # what was measured or read: "rail inner face, face position", "goBILDA 1120 drawing"
    note: str | None = None


class Printer(_M):
    name: str
    bed_mm: Vec3  # usable build volume x, y, z
    source: str


class PrintSettings(_M):
    infill_percent: float | None = None
    wall_count: int | None = None
    layer_height_mm: float | None = None
    source: str | None = None


class Team(_M):
    printer: Printer | None = None
    print_settings: PrintSettings = PrintSettings()


class PrintOrientation(_M):
    """How the part sits on the bed, in the part frame."""

    bed_normal: Vec3  # part-frame direction that points down into the bed
    bed_x: Vec3 | None = None  # part-frame direction along the bed's x axis (needed when the layout is fixed)
    source: str

    @field_validator("bed_normal", "bed_x")
    @classmethod
    def _dir(cls, v, info):
        return None if v is None else _unit(v, info.field_name)

    @model_validator(mode="after")
    def _perp(self) -> PrintOrientation:
        if self.bed_x is not None and abs(sum(a * b for a, b in zip(self.bed_normal, self.bed_x))) > 1e-6:
            raise ValueError("bed_x must be at right angles to bed_normal")
        return self


class Placement(_M):
    """Where the part sits in the robot (saved pose) and what it is fixed to."""

    matrix: list[float]  # 16 floats, row-major 4x4, part frame -> robot frame, mm
    attach_to: str | None = None  # existing occurrence id it is fixed to; moves with that occurrence's joints
    source: str

    @field_validator("matrix")
    @classmethod
    def _m(cls, v: list[float]) -> list[float]:
        if len(v) != 16:
            raise ValueError(f"matrix needs 16 numbers (row-major 4x4), got {len(v)}")
        if any(abs(a - b) > 1e-9 for a, b in zip(v[12:], (0.0, 0.0, 0.0, 1.0))):
            raise ValueError("matrix last row must be 0 0 0 1")
        r = [v[0:3], v[4:7], v[8:11]]
        for i in range(3):
            for j in range(3):
                d = sum(r[k][i] * r[k][j] for k in range(3))
                if abs(d - (1.0 if i == j else 0.0)) > 1e-6:
                    raise ValueError("matrix rotation part is not a rotation (columns must be unit length and at right angles)")
        return v


class PartSpec(_M):
    id: str  # lowercase slug: pulley-a
    name: str
    file: str | None = None  # part file name in the parts folder; default <id>.yaml
    material: str  # jig.physics material name (bambu_petg_basic) or a plain name for metal parts
    density_g_cm3: float | None = None
    params: dict[str, float] = {}  # parameter values the brief fixes; the builder may not change them
    print_orientation: PrintOrientation | None = None
    placement: Placement | None = None
    replaces: list[str] = []  # robot occurrence ids this part takes the place of: left out of the fit checks
    note: str | None = None

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not SLUG_RE.match(v):
            raise ValueError(f"part id {v!r} must be a lowercase slug such as 'pulley-a'")
        return v

    @property
    def filename(self) -> str:
        return self.file or f"{self.id}.yaml"

    def density(self) -> tuple[float | None, str]:
        """(g/cm3, where it came from): the brief's value, else the material sheet's density in
        jig.physics data, else (None, why not)."""
        if self.density_g_cm3 is not None:
            return self.density_g_cm3, "the brief"
        from jig.physics.materials import density

        d = density(self.material)
        if d["density_g_cm3"] is None:
            return None, d["reason"]
        return d["density_g_cm3"], d["source"]


class MotionRange(_M):
    start: float
    stop: float
    step: float

    @model_validator(mode="after")
    def _ok(self) -> MotionRange:
        if self.step <= 0:
            raise ValueError("step must be above 0")
        if self.stop < self.start:
            raise ValueError("stop must not be below start")
        if (self.stop - self.start) / self.step > 720:
            raise ValueError("more than 720 samples; use a larger step")
        return self


class Motion(_M):
    """A named motion: one joint moved through values (deg or mm), others at `base`."""

    name: str
    joint: str
    values: list[float] | None = None
    range: MotionRange | None = None
    base: dict[str, float] = {}  # other joints held at these values
    source: str

    @model_validator(mode="after")
    def _one(self) -> Motion:
        if (self.values is None) == (self.range is None):
            raise ValueError("give exactly one of values or range")
        return self

    def joint_values(self) -> list[float]:
        if self.values is not None:
            return list(self.values)
        r = self.range
        n = math.floor((r.stop - r.start) / r.step + 1e-9)
        vals = [r.start + i * r.step for i in range(n + 1)]
        if abs(vals[-1] - r.stop) > 1e-9:
            vals.append(r.stop)
        return vals

    def poses(self) -> list[dict[str, float]]:
        return [{**self.base, self.joint: v} for v in self.joint_values()]


class KeepoutCylinder(_M):
    """A cylinder on the mounting axis that no part may fill: from_mm..to_mm along the axis."""

    radius_mm: float
    from_mm: float
    to_mm: float

    @model_validator(mode="after")
    def _ok(self) -> KeepoutCylinder:
        if self.radius_mm <= 0 or self.to_mm <= self.from_mm:
            raise ValueError("keepout needs radius_mm > 0 and to_mm > from_mm")
        return self


class MountPoint(_M):
    name: str
    position_mm: Vec3  # robot frame, on the mating plane
    axis: Vec3  # unit, the screw direction (head to tip)
    hole_diameter_mm: dict[str, float]  # part id -> hole diameter that part must have here
    keepout: KeepoutCylinder | None = None

    @field_validator("axis")
    @classmethod
    def _ax(cls, v):
        return _unit(v, "axis")


class SharedInterface(_M):
    """Mounting points two or more new parts must agree on; owned by none of them."""

    id: str
    name: str
    parts: list[str]
    points: list[MountPoint]
    position_tolerance_mm: float = 0.2
    angle_tolerance_deg: float = 1.0
    diameter_tolerance_mm: float = 0.1
    source: str


class AcceptedDifference(_M):
    item: str  # style item: hole_grid, fasteners, wall, material, fillets, chamfers
    part: str | None = None
    reason: str


ACCEPT_NUMBERS = ("overlap_depth_mm", "overlap_volume_mm3", "clearance_mm")


class AcceptedRisk(_M):
    """A clash or clearance the user decided to build with (spec section 7, principle 7): the fit
    stage reports it as accepted while it is still present, and fails again if it gets worse than
    the numbers recorded here."""

    id: str
    requirement: str  # the clearance requirement whose finding this is
    parts: list[str]  # the parts involved: brief part ids or robot occurrence ids
    numbers: dict[str, float]  # at acceptance: overlap_depth_mm, overlap_volume_mm3 and/or clearance_mm
    accepted_by: str  # who decided (a role or handle, e.g. "user")
    accepted_on: str  # YYYY-MM-DD
    reason: str  # why it is acceptable
    source: str


class Style(_M):
    accepted: list[AcceptedDifference] = []
    grid_tolerance_mm: float = 0.1


# ---------------------------------------------------------------- requirements


class _Req(_M):
    id: str
    text: str | None = None  # the requirement in plain words, for brief.md and reports
    source: str  # id of an entry in `sources`

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_RE.match(v):
            raise ValueError(f"requirement id {v!r}: use letters, digits, '.', '-' or '_' (R1, R12)")
        return v


class BoundingBox(_Req):
    kind: Literal["bounding_box"]
    part: str
    size_mm: Vec3
    tolerance_mm: float = 0.1
    min_mm: Vec3 | None = None  # optional: where the box starts in the part frame


class VolumeRange(_Req):
    kind: Literal["volume_range"]
    part: str
    min_mm3: float
    max_mm3: float

    @model_validator(mode="after")
    def _ok(self):
        if self.max_mm3 < self.min_mm3:
            raise ValueError("max_mm3 is below min_mm3")
        return self


class HoleSpec(_M):
    name: str | None = None
    point_mm: Vec3  # a point on the hole axis, part frame
    axis: Vec3  # either direction
    diameter_mm: float
    through: bool | None = None

    @field_validator("axis")
    @classmethod
    def _ax(cls, v):
        return _unit(v, "axis")


class Holes(_Req):
    kind: Literal["holes"]
    part: str
    holes: list[HoleSpec] = []
    count: int | None = None  # exact number of round holes in the part
    diameter_mm: float | None = None  # every round hole has this diameter
    position_tolerance_mm: float = 0.1
    diameter_tolerance_mm: float = 0.05
    angle_tolerance_deg: float = 0.5

    @model_validator(mode="after")
    def _some(self):
        if not self.holes and self.count is None and self.diameter_mm is None:
            raise ValueError("give holes, count or diameter_mm")
        return self


class FaceSpec(_M):
    name: str
    point_mm: Vec3  # a point on the face, part frame
    normal: Vec3  # outward normal

    @field_validator("normal")
    @classmethod
    def _n(cls, v):
        return _unit(v, "normal")


class Faces(_Req):
    kind: Literal["faces"]
    part: str
    faces: list[FaceSpec]
    angle_tolerance_deg: float = 0.5
    point_tolerance_mm: float = 0.05


class PointSpec(_M):
    name: str | None = None
    point_mm: Vec3
    where: Literal["inside", "outside"]


class Points(_Req):
    kind: Literal["points"]
    part: str
    points: list[PointSpec]


class Box(_M):
    min_mm: Vec3
    max_mm: Vec3

    @model_validator(mode="after")
    def _ok(self):
        if any(b <= a for a, b in zip(self.min_mm, self.max_mm)):
            raise ValueError("box max_mm must be above min_mm on every axis")
        return self


class KeepOut(_Req):
    kind: Literal["keep_out"]
    part: str
    frame: Literal["part", "robot"]
    box: Box
    motions: list[str] = []  # robot frame only: also check at these motions' poses
    min_mm: float = 0.0  # the part must also stay this far outside the box (0: only not inside)

    @field_validator("min_mm")
    @classmethod
    def _min(cls, v: float) -> float:
        if v < 0:
            raise ValueError("min_mm must be 0 or more")
        return v


class IntendedContact(_M):
    """A new part meant to touch a part that moves against it (a bearing, a slide, a brush seal): the
    fit stage then does not ask whether it is a rub."""

    part: str  # the new part's id
    occurrence: str  # what it touches: a robot occurrence id (a subassembly stands for its parts) or another new part's id
    reason: str
    source: str


class Clearance(_Req):
    kind: Literal["clearance"]
    parts: list[str] = []  # empty: every placed new part
    min_mm: float
    motions: list[str]
    include_nearby_joints: bool = True  # also sweep joints whose parts reach the area
    intended_contacts: list[IntendedContact] = []


class InterfaceHole(_M):
    name: str | None = None
    part_point_mm: Vec3  # on the new part's hole axis, part frame
    robot_point_mm: Vec3  # on the existing hole's axis, robot frame
    diameter_min_mm: float | None = None  # new part's hole
    diameter_max_mm: float | None = None
    # the existing hole's largest diameter; default: the new hole's diameter plus
    # fit.EXISTING_HOLE_MARGIN_MM (a fastener for the new hole must be held by the existing one)
    existing_diameter_max_mm: float | None = None


class Interface(_Req):
    kind: Literal["interface"]
    part: str
    occurrence: str  # existing robot occurrence the holes line up with
    holes: list[InterfaceHole]
    position_tolerance_mm: float = 0.2
    angle_tolerance_deg: float = 1.0


class Screw(_M):
    name: str
    frame: Literal["part", "robot"] = "part"
    part: str | None = None  # required when frame is part
    head_point_mm: Vec3  # top of the screw head
    axis: Vec3  # direction the driver comes from (pointing away from the head)
    driver_diameter_mm: float
    driver_length_mm: float

    @field_validator("axis")
    @classmethod
    def _ax(cls, v):
        return _unit(v, "axis")


class ToolAccess(_Req):
    kind: Literal["tool_access"]
    screws: list[Screw]


class BedFit(_Req):
    kind: Literal["bed_fit"]
    part: str
    bed_mm: Vec3 | None = None  # default: team printer
    margin_mm: float = 0.0
    allow_rotation: bool = True  # False when the plate layout is fixed (needs bed_x)


class ParameterDrives(_Req):
    kind: Literal["parameter_drives"]
    part: str
    param: str
    test_value: float
    feature: str
    expect_hole_diameter_mm: float | None = None


class MassLimit(_Req):
    kind: Literal["mass_limit"]
    part: str
    max_g: float


class Material(_Req):
    kind: Literal["material"]
    part: str
    material: str  # what the part file's `material` must say: the part's engine material (bambu_petg_basic); a family (PETG) only for a part named by family


class PrintOrientationReq(_Req):
    kind: Literal["print_orientation"]
    part: str
    min_contact_area_mm2: float


class MinWall(_Req):
    kind: Literal["min_wall"]
    part: str
    min_mm: float


class _Load(_Req):
    part: str
    safety_factor: float
    sustained_load: bool = False
    temperature_C: float | None = None

    @field_validator("safety_factor")
    @classmethod
    def _sf(cls, v):
        if v < 1.0:
            raise ValueError("safety_factor must be at least 1")
        return v


class LoadHexBore(_Load):
    kind: Literal["load_hex_bore"]
    axis_point_mm: Vec3  # on the bore axis, part frame
    axis: Vec3
    across_flats_mm: float
    torque_Nm: float

    @field_validator("axis")
    @classmethod
    def _ax(cls, v):
        return _unit(v, "axis")


class LoadBeam(_Load):
    kind: Literal["load_beam"]
    root_point_mm: Vec3  # a point on the root section, part frame
    beam_axis: Vec3  # from the root toward the load
    load_direction: Vec3  # direction of the force at the load point
    length_mm: float  # root to load point
    load_N: float
    support: Literal["cantilever"] = "cantilever"
    max_deflection_mm: float | None = None

    @field_validator("beam_axis", "load_direction")
    @classmethod
    def _ax(cls, v, info):
        return _unit(v, info.field_name)


class LoadBoltBearing(_Load):
    kind: Literal["load_bolt_bearing"]
    hole_point_mm: Vec3  # on the hole axis, part frame
    bolt_diameter_mm: float
    load_N: float


class LoadInsert(_Load):
    kind: Literal["load_insert_pullout"]
    size: str
    method: str
    load_N: float


class Measure(_M):
    """A size for a load_calc measured on the built part (part frame), not typed in, so an
    edit that changes the part (a counterbore that shortens a bore) changes the number.
    hex_engagement: grip length of a hex bore (point_mm on its axis, axis, across_flats_mm);
    hole_depth, hole_diameter: of the round hole whose axis passes nearest point_mm;
    feature_size: how far the material a named feature of the part file made reaches along
    `direction` (a fin's thickness, width or length). With free (the default) only the part of
    it that no other feature's material covers counts, so a fin's length is its free length
    from the hub face to the tip."""

    what: Literal["hex_engagement", "hole_depth", "hole_diameter", "feature_size"]
    point_mm: Vec3 | None = None
    axis: Vec3 | None = None
    across_flats_mm: float | None = None
    feature: str | None = None
    direction: Vec3 | None = None
    free: bool = True

    @field_validator("axis", "direction")
    @classmethod
    def _dir(cls, v, info):
        return None if v is None else _unit(v, info.field_name)

    @model_validator(mode="after")
    def _needs(self) -> Measure:
        if self.what == "feature_size":
            if not self.feature or self.direction is None:
                raise ValueError("feature_size needs feature (a feature name in the part file) and direction")
            return self
        if self.point_mm is None:
            raise ValueError(f"{self.what} needs point_mm")
        if self.what == "hex_engagement" and (self.axis is None or self.across_flats_mm is None):
            raise ValueError("hex_engagement needs axis and across_flats_mm")
        return self


class LoadCalc(_Load):
    """Any jig.physics calculation; every load and size is given here, nothing is filled in
    except the part's material, the print direction and the team's print settings. A size
    named in `measure` is measured on the built part instead. A size (an input in mm) typed
    into `inputs` is looked for on the built part among its features' sizes; one that is not
    there makes a pass unknown, unless sizes_from_brief_ok says the sizes are not the part's."""

    kind: Literal["load_calc"]
    calc: str
    inputs: dict[str, Any]
    measure: dict[str, Measure] = {}  # input name (a dotted path into a nested input: section.height_mm) -> where to measure it
    sizes_from_brief_ok: bool = False  # the typed sizes are not on the part (a mating part's), so they need no measuring


Requirement = Annotated[
    BoundingBox | VolumeRange | Holes | Faces | Points | KeepOut | Clearance | Interface | ToolAccess | BedFit
    | ParameterDrives | MassLimit | Material | PrintOrientationReq | MinWall | LoadHexBore | LoadBeam
    | LoadBoltBearing | LoadInsert | LoadCalc,
    Field(discriminator="kind"),
]

KIND_STAGE = {
    "bounding_box": "part",
    "volume_range": "part",
    "holes": "part",
    "faces": "part",
    "points": "part",
    "bed_fit": "part",
    "parameter_drives": "part",
    "mass_limit": "part",
    "material": "part",
    "print_orientation": "part",
    "min_wall": "part",
    "clearance": "fit",
    "interface": "fit",
    "tool_access": "fit",
    "load_hex_bore": "physics",
    "load_beam": "physics",
    "load_bolt_bearing": "physics",
    "load_insert_pullout": "physics",
    "load_calc": "physics",
}


KINDS = frozenset(KIND_STAGE) | {"keep_out"}  # keep_out's stage depends on its frame


def stage_of(req) -> str:
    if req.kind == "keep_out":
        return "part" if req.frame == "part" else "fit"
    return KIND_STAGE[req.kind]


class Removed(_M):
    """A robot occurrence that will not be on the robot with the new parts (taken off, not
    replaced by one of them): left out of the fit checks, with its children."""

    occurrence: str
    reason: str
    source: str


class Brief(_M):
    jig_brief: int = FORMAT_VERSION
    name: str
    purpose: str
    frame: str  # the robot frame in words: origin, axes, which way is up
    snapshot: str | None = None  # path of the snapshot it was planned on (informational)
    team: Team = Team()
    sources: list[Source]
    parts: list[PartSpec]
    motions: list[Motion] = []
    interfaces: list[SharedInterface] = []
    remove: list[Removed] = []
    style: Style = Style()
    requirements: list[Requirement]
    accepted: list[AcceptedRisk] = []

    def removed(self) -> dict[str, str]:
        """Robot occurrences left out of the fit checks: {occurrence id: why}."""
        out = {x.occurrence: x.reason for x in self.remove}
        for q in self.parts:
            for o in q.replaces:
                out[o] = f"replaced by the new part {q.name!r}"
        return out

    def part(self, pid: str) -> PartSpec:
        for p in self.parts:
            if p.id == pid:
                return p
        raise KeyError(pid)

    def motion(self, name: str) -> Motion:
        for m in self.motions:
            if m.name == name:
                return m
        raise KeyError(name)

    def requirement(self, rid: str):
        for r in self.requirements:
            if r.id == rid:
                return r
        raise KeyError(rid)


# ---------------------------------------------------------------- validation

_FIX_HINTS = {
    "missing": "add this field",
    "extra_forbidden": "remove this field or check its spelling against docs/brief-format.md",
    "union_tag_invalid": "kind must be one of the requirement kinds in docs/brief-format.md",
    "union_tag_not_found": "every requirement needs a kind",
    "float_parsing": "give a number",
    "float_type": "give a number",
    "int_type": "give a whole number",
    "literal_error": "use one of the allowed words",
    "tuple_type": "give a list of three numbers [x, y, z]",
    "too_short": "give three numbers [x, y, z]",
    "too_long": "give three numbers [x, y, z]",
}


def _where(raw: dict, loc: tuple) -> str:
    """Readable path: requirements[3] (R4, holes).holes[0].diameter_mm"""
    out = ""
    node: Any = raw
    for i, key in enumerate(loc):
        if isinstance(key, int):
            out += f"[{key}]"
            if isinstance(node, list) and key < len(node):
                node = node[key]
                if isinstance(node, dict) and ("id" in node or "name" in node):
                    label = node.get("id") or node.get("name")
                    extra = f", {node['kind']}" if "kind" in node else ""
                    out += f" ({label}{extra})"
            else:
                node = None
        else:
            if isinstance(node, dict) and i > 0 and isinstance(loc[i - 1], int) and (key == node.get("kind") or (key not in node and key in KIND_STAGE)):
                continue  # pydantic puts the union member (the kind) in the path; skip it
            out += ("." if out else "") + str(key)
            node = node.get(key) if isinstance(node, dict) else None
    return out or "(top level)"


def _problems_from(err: ValidationError, raw: dict) -> list[dict]:
    out = []
    for e in err.errors():
        msg = e["msg"]
        msg = msg.removeprefix("Value error, ")
        item = {"where": _where(raw, tuple(e["loc"])), "problem": msg}
        hint = _FIX_HINTS.get(e["type"])
        if hint:
            item["fix"] = hint
        out.append(item)
    return out


def _semantic_problems(b: Brief) -> list[dict]:
    p: list[dict] = []

    def add(where: str, problem: str, fix: str) -> None:
        p.append({"where": where, "problem": problem, "fix": fix})

    def dupes(items, what):
        seen = set()
        for x in items:
            if x in seen:
                add(what, f"{what} {x!r} is used twice", f"give each {what} a different id")
            seen.add(x)

    src_ids = [s.id for s in b.sources]
    dupes(src_ids, "source")
    part_ids = [q.id for q in b.parts]
    dupes(part_ids, "part")
    dupes([m.name for m in b.motions], "motion")
    dupes([r.id for r in b.requirements] + [i.id for i in b.interfaces], "requirement or interface id")
    sources = set(src_ids)
    parts = set(part_ids)
    motions = {m.name for m in b.motions}
    files = [q.filename for q in b.parts]
    dupes(files, "part file")

    def src(where: str, sid: str | None) -> None:
        if sid is not None and sid not in sources:
            add(where, f"source {sid!r} is not in sources", f"add a source with id {sid!r} (kind: snapshot, vendor, fit_test, user, team_config or derived) or use one of {sorted(sources)}")

    def part(where: str, pid: str | None) -> PartSpec | None:
        if pid is None:
            return None
        if pid not in parts:
            add(where, f"part {pid!r} is not in parts", f"use one of {sorted(parts)}")
            return None
        return b.part(pid)

    if b.team.printer:
        src("team.printer.source", b.team.printer.source)
    if b.team.print_settings.source:
        src("team.print_settings.source", b.team.print_settings.source)
    for i, q in enumerate(b.parts):
        w = f"parts[{i}] ({q.id})"
        if q.print_orientation:
            src(f"{w}.print_orientation.source", q.print_orientation.source)
        if q.placement:
            src(f"{w}.placement.source", q.placement.source)
    for i, m in enumerate(b.motions):
        src(f"motions[{i}] ({m.name}).source", m.source)
    gone = [x.occurrence for x in b.remove] + [o for q in b.parts for o in q.replaces]
    dupes(gone, "removed or replaced occurrence")
    for i, x in enumerate(b.remove):
        src(f"remove[{i}] ({x.occurrence}).source", x.source)
    for i, q in enumerate(b.parts):
        if q.replaces and q.placement is None:
            add(f"parts[{i}] ({q.id}).replaces", "a part that replaces robot parts needs a placement", f"give parts[{q.id}].placement")
        if q.placement is not None and q.placement.attach_to in gone:
            add(f"parts[{i}] ({q.id}).placement.attach_to", f"{q.placement.attach_to!r} is removed or replaced",
                "attach the part to an occurrence that stays on the robot")
    for i, itf in enumerate(b.interfaces):
        w = f"interfaces[{i}] ({itf.id})"
        src(f"{w}.source", itf.source)
        if len(set(itf.parts)) < 2:
            add(w, "a shared interface joins at least two parts", "list both parts in parts")
        for pid in itf.parts:
            q = part(f"{w}.parts", pid)
            if q is not None and q.placement is None:
                add(f"{w}.parts", f"part {pid!r} has no placement, so the interface cannot be checked in place", f"give parts[{pid}].placement")
        for k, pt in enumerate(itf.points):
            missing = sorted(set(itf.parts) - set(pt.hole_diameter_mm))
            if missing:
                add(f"{w}.points[{k}] ({pt.name}).hole_diameter_mm", f"no hole diameter for {missing}", "give the hole diameter each part must have at this point")
            extra = sorted(set(pt.hole_diameter_mm) - set(itf.parts))
            if extra:
                add(f"{w}.points[{k}] ({pt.name}).hole_diameter_mm", f"{extra} are not parts of this interface", f"use only {itf.parts}")
    for a in b.style.accepted:
        if a.part is not None:
            part("style.accepted", a.part)
    for i, r in enumerate(b.requirements):
        for k, c in enumerate(getattr(r, "intended_contacts", [])):
            w = f"requirements[{i}] ({r.id}).intended_contacts[{k}]"
            src(f"{w}.source", c.source)
            part(f"{w}.part", c.part)
            if ":" not in c.occurrence:
                part(f"{w}.occurrence", c.occurrence)
    reqs = {r.id: r for r in b.requirements}
    dupes([a.id for a in b.accepted], "accepted risk id")
    for i, a in enumerate(b.accepted):
        w = f"accepted[{i}] ({a.id})"
        src(f"{w}.source", a.source)
        r = reqs.get(a.requirement)
        if r is None or r.kind != "clearance":
            add(f"{w}.requirement", f"{a.requirement!r} is not a clearance requirement",
                f"name the clearance requirement the finding belongs to: one of {sorted(k for k, v in reqs.items() if v.kind == 'clearance')}")
        if not a.parts:
            add(f"{w}.parts", "no parts", "list the parts of the finding (brief part ids or robot occurrence ids)")
        for pid in a.parts:
            if ":" not in pid:
                part(f"{w}.parts", pid)
        bad = sorted(set(a.numbers) - set(ACCEPT_NUMBERS))
        if not a.numbers or bad:
            add(f"{w}.numbers", f"unknown or no numbers {bad}" if bad else "no numbers recorded",
                f"record the finding's numbers at acceptance, from {list(ACCEPT_NUMBERS)}")
        try:
            _dt.date.fromisoformat(a.accepted_on)
        except ValueError:
            add(f"{w}.accepted_on", f"{a.accepted_on!r} is not a date", "give YYYY-MM-DD")

    from jig.pipeline import physics_map  # light: no kernel

    for i, r in enumerate(b.requirements):
        w = f"requirements[{i}] ({r.id}, {r.kind})"
        src(f"{w}.source", r.source)
        q = part(f"{w}.part", getattr(r, "part", None))
        if r.kind == "clearance":
            for pid in r.parts:
                qq = part(f"{w}.parts", pid)
                if qq is not None and qq.placement is None:
                    add(f"{w}.parts", f"part {pid!r} has no placement", "give it a placement or leave it out")
            if not r.parts and not any(x.placement for x in b.parts):
                add(w, "no part has a placement, so there is nothing to place in the robot", "give the parts placements")
        if r.kind in ("clearance", "keep_out"):
            for name in r.motions:
                if name not in motions:
                    add(f"{w}.motions", f"motion {name!r} is not in motions", f"add it to motions or use one of {sorted(motions)}")
        if r.kind == "keep_out" and r.frame == "part" and r.motions:
            add(f"{w}.motions", "motions only apply to robot-frame keep-out zones", "remove motions or set frame: robot")
        if r.kind in ("interface", "keep_out") and q is not None and (r.kind == "interface" or r.frame == "robot") and q.placement is None:
            add(f"{w}.part", f"part {q.id!r} has no placement", f"give parts[{q.id}].placement")
        if r.kind == "tool_access":
            for k, s in enumerate(r.screws):
                if s.frame == "part":
                    if s.part is None:
                        add(f"{w}.screws[{k}] ({s.name})", "a part-frame screw needs part", "give part, or frame: robot")
                    else:
                        qq = part(f"{w}.screws[{k}].part", s.part)
                        if qq is not None and qq.placement is None:
                            add(f"{w}.screws[{k}] ({s.name})", f"part {s.part!r} has no placement", "give it a placement")
        if r.kind == "bed_fit":
            if r.bed_mm is None and b.team.printer is None:
                add(w, "no bed size: neither bed_mm nor team.printer is given", "give team.printer.bed_mm (the team's printer) or bed_mm")
            if q is not None and not r.allow_rotation and q.print_orientation is not None and q.print_orientation.bed_x is None:
                add(w, "allow_rotation is false but the part's print_orientation has no bed_x", "give print_orientation.bed_x, or allow rotation on the bed")
        if r.kind == "material" and q is not None:
            from jig.pipeline.partcheck import material_family

            _, want_key = material_family(r.material)
            _, got_key = material_family(q.material)
            if got_key is not None and want_key is None:
                add(f"{w}.material", f"names the family {r.material!r}, but part {q.id!r} is the specific material {q.material!r}; "
                    "the part file must name the engine material, and a family here lets any material of that family pass",
                    f"set it to {q.material!r}, as parts[{q.id}].material says")
            elif got_key is not None and want_key is not None and want_key != got_key:
                add(f"{w}.material", f"says {r.material!r}, but parts[{q.id}].material is {q.material!r}",
                    "make the two name the same material")
        if r.kind == "mass_limit" and q is not None and q.density()[0] is None:
            add(w, f"part {q.id!r} has no density_g_cm3 and the material data has none for {q.material!r} ({q.density()[1]}), so its mass cannot be computed",
                f"give parts[{q.id}].density_g_cm3 from the filament's datasheet, or a material name from `jig physics describe`")
        if r.kind.startswith("load_"):
            for prob in physics_map.validate_load(r, q):
                add(w, prob["problem"], prob["fix"])
    return p


def validate_data(raw: Any) -> Brief:
    """Validate a parsed brief.json. Raises JigError("brief_invalid") listing every problem."""
    if not isinstance(raw, dict):
        raise JigError("brief_invalid", "brief.json must hold one JSON object", problems=[{"where": "(top level)", "problem": "not an object", "fix": "start the file with {"}],
                       fix="make brief.json one JSON object (see examples/briefs)")
    try:
        b = Brief.model_validate(raw)
    except ValidationError as err:
        probs = _problems_from(err, raw)
        raise JigError("brief_invalid", f"{len(probs)} problem(s) in the brief", problems=probs,
                       fix="fix each problem as its fix says, then run `jig brief validate` again") from None
    probs = _semantic_problems(b)
    if probs:
        raise JigError("brief_invalid", f"{len(probs)} problem(s) in the brief", problems=probs,
                       fix="fix each problem as its fix says, then run `jig brief validate` again")
    return b


def read_raw(path: str | Path) -> dict:
    p = Path(path)
    if not p.is_file():
        raise JigError("file_not_found", f"no brief at {str(p)!r}", path=str(p), fix="check the path; the brief is a brief.json file")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise JigError("brief_invalid", f"brief.json is not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}",
                       problems=[{"where": f"line {e.lineno}", "problem": e.msg, "fix": "fix the JSON syntax"}],
                       fix=f"fix the JSON at line {e.lineno}, column {e.colno}") from None


def load(path: str | Path) -> Brief:
    return validate_data(read_raw(path))


# ---------------------------------------------------------------- hash, freeze, versions


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(raw: dict) -> str:
    """sha256 of the brief's canonical JSON (key order and whitespace do not matter)."""
    return hashlib.sha256(canonical(raw).encode("utf-8")).hexdigest()


def lock_path(brief_path: Path) -> Path:
    return brief_path.with_name(brief_path.stem + ".lock.json")


def read_lock(brief_path: str | Path) -> dict | None:
    lp = lock_path(Path(brief_path))
    if not lp.is_file():
        return None
    return json.loads(lp.read_text(encoding="utf-8"))


def freeze(brief_path: str | Path, *, approved_by: str, approved_on: str, note: str | None = None) -> dict:
    """Record an approval: validate, hash, keep a copy as versions/<stem>-v<n>.json and append
    to <stem>.lock.json. Approving an unchanged brief again changes nothing."""
    bp = Path(brief_path)
    raw = read_raw(bp)
    validate_data(raw)
    h = content_hash(raw)
    lock = read_lock(bp) or {"brief": bp.name, "versions": []}
    if lock["versions"] and lock["versions"][-1]["sha256"] == h:
        return {"brief": str(bp), "version": lock["versions"][-1]["version"], "sha256": h, "changed": False}
    n = len(lock["versions"]) + 1
    vdir = bp.parent / "versions"
    vdir.mkdir(exist_ok=True)
    vfile = vdir / f"{bp.stem}-v{n}.json"
    shutil.copyfile(bp, vfile)
    lock["versions"].append({"version": n, "sha256": h, "approved_by": approved_by, "approved_on": approved_on,
                             "note": note, "file": f"versions/{vfile.name}"})
    lock_path(bp).write_text(json.dumps(lock, indent=1) + "\n", encoding="utf-8")
    return {"brief": str(bp), "version": n, "sha256": h, "changed": True}


def require_frozen(brief_path: str | Path) -> tuple[Brief, dict, dict]:
    """The brief, its raw JSON and its latest approval record. Refuses a brief that was never
    approved or whose content changed since its last approval."""
    bp = Path(brief_path)
    raw = read_raw(bp)
    brief = validate_data(raw)
    lock = read_lock(bp)
    if not lock or not lock.get("versions"):
        raise JigError("brief_not_approved", "the brief has no approval record; the user must approve it (jig brief freeze) before it is built or checked", brief=str(bp),
                       fix=f"show the brief to the user; on their approval run `jig brief freeze {bp} --by user`")
    last = lock["versions"][-1]
    h = content_hash(raw)
    if h != last["sha256"]:
        changed: dict = {}
        old = bp.parent / last["file"]
        if old.is_file():
            from jig.pipeline.impact import diff_briefs

            changed = diff_briefs(json.loads(old.read_text(encoding="utf-8")), raw)["changes"]
        raise JigError(
            "brief_changed_without_approval",
            f"brief.json changed since approval v{last['version']}; an edit is a change to the brief and needs a new approval (jig brief freeze)",
            approved_sha256=last["sha256"], current_sha256=h, approved_version=last["version"], changes=changed,
            fix=f"show the change (`jig brief diff {bp}`) to the user; on their approval run `jig brief freeze {bp} --by user`, or undo the edit",
        )
    return brief, raw, last


__all__ = [
    "KIND_STAGE",
    "STAGES",
    "Brief",
    "content_hash",
    "freeze",
    "load",
    "read_lock",
    "read_raw",
    "require_frozen",
    "stage_of",
    "validate_data",
]
