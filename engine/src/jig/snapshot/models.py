"""Pydantic models for the robot snapshot format. The written reference is FORMAT.md."""

from __future__ import annotations

import math
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from jig.snapshot.partnumbers import PartNumber

FORMAT_NAME = "jig-robot-snapshot"
FORMAT_VERSION = "1.1"  # 1.1: exact (conservative) part boxes, team.json (differs, named poses)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")

Vec3 = tuple[float, float, float]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- manifest


class SourceDocument(_Model):
    """One Fusion document the robot was read from (the root assembly or a linked one)."""

    key: str  # short id used elsewhere in the snapshot
    name: str
    version: int | None = None  # Fusion version number ("v42")
    saved_at: str | None = None  # ISO 8601 save date as Fusion reports it
    fusion_id: str | None = None  # Fusion data file id / URN, if known
    is_root: bool = False


class ImportIssue(_Model):
    """Something the import could not read or convert. Listed by `jig snapshot info` as unknown."""

    code: str
    message: str
    component: str | None = None
    occurrence: str | None = None
    joint: str | None = None


class Units(_Model):
    length: Literal["mm"] = "mm"
    angle: Literal["deg"] = "deg"
    mass: Literal["g"] = "g"


class Manifest(_Model):
    format: Literal["jig-robot-snapshot"] = FORMAT_NAME
    format_version: str = FORMAT_VERSION
    # raw: STEP + JSON only; ready: BREP cache, meshes, links; incomplete: prepared, but no part
    # that has bodies has geometry (an import whose parts were not exported), not loadable
    stage: Literal["raw", "incomplete", "ready"] = "raw"
    robot_name: str
    units: Units = Units()
    up_axis: Literal["+x", "-x", "+y", "-y", "+z", "-z"] = "+z"
    source_application: str  # "Autodesk Fusion" or "jig.testrobot"
    documents: list[SourceDocument]
    imported_at: str  # passed in by the caller (no clock reads, so output stays deterministic)
    importer: str  # name and version of the program that wrote the snapshot
    default_material: str | None = None  # the material Fusion gives new bodies in this design
    issues: list[ImportIssue] = []
    mesh_tolerance_mm: float | None = None
    mesh_angular_tolerance_deg: float | None = None
    source_up_axis: Literal["+x", "-x", "+y", "-y", "+z", "-z"] | None = None  # up in the source CAD's own frame
    source_to_robot: list[float] | None = None  # 16 floats: the rotation applied to the source frame to make z up

    @model_validator(mode="after")
    def _one_root(self) -> Manifest:
        roots = [d for d in self.documents if d.is_root]
        if len(roots) != 1:
            raise ValueError(f"exactly one document must have is_root=true, found {len(roots)}")
        keys = [d.key for d in self.documents]
        if len(set(keys)) != len(keys):
            raise ValueError("document keys must be unique")
        return self


# ---------------------------------------------------------------- structure


class Body(_Model):
    """One solid body of a component. Order matches the order of solids in the geometry files."""

    name: str
    material: str | None = None  # None: no material recorded
    density_g_per_cm3: float | None = None
    mass_g: float | None = None  # as the source CAD reports it
    volume_mm3: float | None = None  # as the source CAD reports it
    com_mm: tuple[float, float, float] | None = None  # centre of mass, part frame, as the source CAD reports it
    hidden: bool = False  # body light bulb off in the saved view (still present)


class SourceCheck(_Model):
    """The source CAD's own numbers for a unique part, used to check the import (spec 6.1)."""

    volume_mm3: float
    bbox_min_mm: Vec3
    bbox_max_mm: Vec3
    face_count: int
    com_mm: Vec3  # centre of mass in the part frame (mass-weighted over bodies)
    mass_g: float | None = None
    area_mm2: float | None = None


class MeshRef(_Model):
    """Where a component's coarse mesh sits in meshes/vertices.npy and meshes/triangles.npy."""

    vertex_start: int
    vertex_count: int
    triangle_start: int
    triangle_count: int
    bbox_min_mm: Vec3
    bbox_max_mm: Vec3


class Geometry(_Model):
    step: str | None = None  # relative path, STEP as it arrived
    # A mesh-only part: one STL per solid body, as it arrived (a hidden part Fusion's STEP export
    # leaves out). prepare sews each into a closed polyhedral solid for the BREP cache.
    stl: list[str] = []
    mesh_only: bool = False
    mesh_deviation_mm: float | None = None  # how far the triangles may lie from the true surface
    brep: str | None = None  # relative path, OpenCascade BREP cache
    mesh: MeshRef | None = None
    # faces the kernel could not mesh, so missing from `mesh` (the audit covers them itself). None: not
    # recorded (prepared before this field, or a mesh-only part).
    faces_not_meshed: int | None = None
    # 1.1: the exact geometry's box in the part frame, enlarged by BOX_MARGIN_MM so it contains
    # every point (a mesh box falls short of curved faces by up to the mesh tolerance). None in
    # snapshots prepared before 1.1: the loader then grows the mesh box by the mesh tolerance.
    box_min_mm: Vec3 | None = None
    box_max_mm: Vec3 | None = None


BOX_MARGIN_MM = 1e-6


class Component(_Model):
    """A unique part or sub-assembly. Geometry is stored once per component, in its part frame."""

    id: str
    name: str
    part_number: PartNumber | None = None
    document: str | None = None  # key of the SourceDocument this component lives in
    linked: bool = False  # true if it is linked from another document (not editable here)
    bodies: list[Body] = []
    geometry: Geometry | None = None  # None for a component with no bodies (pure sub-assembly)
    source: SourceCheck | None = None
    description: str | None = None
    source_id: str | None = None  # the source CAD's persistent component id (matches parts across re-imports)
    fingerprint: str | None = None  # hash of the source's own numbers; changes when the part's geometry does

    @field_validator("id")
    @classmethod
    def _id_ok(cls, v: str) -> str:
        if not ID_RE.match(v):
            raise ValueError(f"component id {v!r} must match {ID_RE.pattern}")
        return v


class Occurrence(_Model):
    """One instance of a component in the assembly tree."""

    id: str  # full path, Fusion style: "Transfer:1+Shaft B:1"
    name: str  # "Shaft B:1"
    component: str
    parent: str | None = None  # id of the parent occurrence, None at the root
    placement: list[float]  # 16 floats, row-major 4x4, part frame -> robot frame, mm, saved pose
    hidden: bool = False  # not visible in the saved view (own light bulb or a parent's); still present
    grounded: bool = False
    tags: list[str] = []  # "field": not part of the robot (tiles); "reference": spare/reference geometry

    @field_validator("placement")
    @classmethod
    def _placement_ok(cls, v: list[float]) -> list[float]:
        if len(v) != 16:
            raise ValueError(f"placement needs 16 floats, got {len(v)}")
        if any(not math.isfinite(x) for x in v):
            raise ValueError("placement has a non-finite value")
        if any(abs(a - b) > 1e-9 for a, b in zip(v[12:], (0.0, 0.0, 0.0, 1.0))):
            raise ValueError("placement last row must be 0 0 0 1")
        return v


class Structure(_Model):
    components: list[Component]
    occurrences: list[Occurrence]  # parents listed before their children

    @model_validator(mode="after")
    def _refs(self) -> Structure:
        comp_ids = set()
        for c in self.components:
            if c.id in comp_ids:
                raise ValueError(f"duplicate component id {c.id!r}")
            comp_ids.add(c.id)
        seen: set[str] = set()
        for o in self.occurrences:
            if o.id in seen:
                raise ValueError(f"duplicate occurrence id {o.id!r}")
            if o.component not in comp_ids:
                raise ValueError(f"occurrence {o.id!r} names unknown component {o.component!r}")
            if o.parent is not None and o.parent not in seen:
                raise ValueError(f"occurrence {o.id!r}: parent {o.parent!r} must be listed before it")
            seen.add(o.id)
        return self


# ---------------------------------------------------------------- motion

LimitState = Literal["both", "min_only", "max_only", "none"]


def _limit_state(lo: float | None, hi: float | None) -> LimitState:
    if lo is not None and hi is not None:
        return "both"
    if lo is not None:
        return "min_only"
    if hi is not None:
        return "max_only"
    return "none"


def _unit(v: Vec3, what: str) -> Vec3:
    n = math.sqrt(sum(x * x for x in v))
    if n < 1e-9:
        raise ValueError(f"{what} has zero length")
    if abs(n - 1.0) > 1e-6:
        raise ValueError(f"{what} must be a unit vector (length {n:.6f})")
    return v


class RotateDof(_Model):
    """A rotation about a line in the robot frame (saved pose). Positive is right-handed about axis."""

    kind: Literal["rotate"] = "rotate"
    name: str = "rotation"
    axis: Vec3
    origin_mm: Vec3
    value_deg: float  # value in the saved pose
    min_deg: float | None = None
    max_deg: float | None = None
    limits: LimitState  # explicit, so "no limits" is never implied by a missing field

    @field_validator("axis")
    @classmethod
    def _axis(cls, v: Vec3) -> Vec3:
        return _unit(v, "axis")

    @model_validator(mode="after")
    def _check(self) -> RotateDof:
        if self.limits != _limit_state(self.min_deg, self.max_deg):
            raise ValueError(f"limits={self.limits!r} does not match min_deg/max_deg")
        if self.min_deg is not None and self.max_deg is not None and self.min_deg > self.max_deg:
            raise ValueError("min_deg > max_deg")
        return self


class SlideDof(_Model):
    """A translation along a direction in the robot frame (saved pose)."""

    kind: Literal["slide"] = "slide"
    name: str = "slide"
    axis: Vec3
    value_mm: float
    min_mm: float | None = None
    max_mm: float | None = None
    limits: LimitState

    @field_validator("axis")
    @classmethod
    def _axis(cls, v: Vec3) -> Vec3:
        return _unit(v, "axis")

    @model_validator(mode="after")
    def _check(self) -> SlideDof:
        if self.limits != _limit_state(self.min_mm, self.max_mm):
            raise ValueError(f"limits={self.limits!r} does not match min_mm/max_mm")
        if self.min_mm is not None and self.max_mm is not None and self.min_mm > self.max_mm:
            raise ValueError("min_mm > max_mm")
        return self


Dof = Annotated[RotateDof | SlideDof, Field(discriminator="kind")]

JointType = Literal["rigid", "revolute", "slider", "cylindrical", "pin_slot", "planar", "ball"]

_DOF_PATTERN: dict[str, tuple[str, ...]] = {
    "rigid": (),
    "revolute": ("rotate",),
    "slider": ("slide",),
    "cylindrical": ("rotate", "slide"),
    "pin_slot": ("rotate", "slide"),
    "planar": ("slide", "slide", "rotate"),
    "ball": ("rotate", "rotate", "rotate"),
}


class Joint(_Model):
    """A Fusion joint (or as-built joint). occurrence_one moves relative to occurrence_two when
    neither side is grounded (Fusion's convention); otherwise the grounded side stays put."""

    name: str
    type: JointType
    occurrence_one: str
    occurrence_two: str
    dofs: list[Dof] = []
    suppressed: bool = False
    as_built: bool = False
    moves: list[str] = []  # occurrences that move when this joint moves (written at prepare time)

    @model_validator(mode="after")
    def _pattern(self) -> Joint:
        kinds = tuple(d.kind for d in self.dofs)
        want = _DOF_PATTERN[self.type]
        if sorted(kinds) != sorted(want):
            raise ValueError(f"joint {self.name!r}: type {self.type} needs dofs {want}, got {kinds}")
        names = [d.name for d in self.dofs]
        if len(set(names)) != len(names):
            raise ValueError(f"joint {self.name!r}: dof names must be unique")
        return self

    @property
    def no_limits(self) -> bool:
        """True if any degree of freedom lacks a limit at either end."""
        return any(d.limits != "both" for d in self.dofs)


class RigidGroup(_Model):
    name: str
    occurrences: list[str]


class Link(_Model):
    """A set of occurrences that always move together (rigid joints, rigid groups)."""

    id: str
    occurrences: list[str]
    grounded: bool = False


class Motion(_Model):
    joints: list[Joint] = []
    rigid_groups: list[RigidGroup] = []
    links: list[Link] = []  # derived at prepare time; only links with more than one occurrence or a joint

    @model_validator(mode="after")
    def _unique(self) -> Motion:
        names = [j.name for j in self.joints]
        dup = {n for n in names if names.count(n) > 1}
        if dup:
            raise ValueError(f"duplicate joint names: {sorted(dup)}")
        return self


# ---------------------------------------------------------------- notes


class Claim(_Model):
    """A number stated in a team note, in machine-readable form when someone extracted it.

    The note may be stale: the audit compares a claim with the CAD and reports any disagreement.
    """

    id: str
    text: str  # the sentence in the note
    quantity: str  # plain words: "width", "motor count", "mass"
    value_mm: float | None = None
    value_deg: float | None = None
    value_g: float | None = None
    count: int | None = None
    refers_to: list[str] = []  # occurrence ids the claim is about, if known
    how_to_measure: str | None = None  # plain words, e.g. "x distance between inner faces"


class Note(_Model):
    id: str
    file: str  # relative path under notes/
    title: str
    author: str | None = None
    written_at: str | None = None
    claims: list[Claim] = []


class Notes(_Model):
    notes: list[Note] = []


# ---------------------------------------------------------------- team.json (1.1)


class Differs(_Model):
    """The team says this occurrence is not as built on the real robot (a part bent, swapped,
    trimmed or not yet made). Findings about it may not hold; the audit lists it as an unknown."""

    occurrence: str
    reason: str  # free text, the team's own words
    noted_by: str | None = None
    noted_at: str | None = None  # ISO 8601 date, passed in (no clock reads)


PoseKind = Literal["starting", "deployed", "other"]
PoseValue = float | dict[str, float]


class NamedPose(_Model):
    """A pose the team names: the starting configuration, a deployed position, a scoring position.
    Joints left out stay at their saved value. The audit measures the starting size in the pose of
    kind "starting" and checks every named pose for clashes and clearance."""

    name: str
    kind: PoseKind = "other"
    values: dict[str, PoseValue] = {}  # joint name -> value (deg or mm), or {dof: value}
    description: str | None = None
    source: str | None = None  # where the values come from ("Fusion position snapshot", "team", ...)


class FieldMark(_Model):
    """An occurrence that is part of the field (floor tiles, field elements), not the robot. Its
    children are field too. The audit leaves field parts out of the robot's size, mass and rules."""

    occurrence: str
    rule: str  # why: "by hand", or the proposal rule that fired (name says field or tile; far larger than the size limit)
    marked_by: str | None = None  # "user", or "proposed" when prepare marked it and nobody has confirmed


class Team(_Model):
    """What the team says about the robot that the CAD does not hold. Kept in team.json beside the
    snapshot's own files so a re-import can carry it over."""

    differs: list[Differs] = []
    poses: list[NamedPose] = []
    field: list[FieldMark] = []
    not_field: list[str] = []  # occurrences the team says are robot, though tagged or proposed as field

    @model_validator(mode="after")
    def _unique(self) -> Team:
        names = [p.name for p in self.poses]
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            raise ValueError(f"pose names must be unique: {dup}")
        starting = [p.name for p in self.poses if p.kind == "starting"]
        if len(starting) > 1:
            raise ValueError(f"only one pose may be the starting pose, found {starting}")
        occs = [d.occurrence for d in self.differs]
        dup = sorted({o for o in occs if occs.count(o) > 1})
        if dup:
            raise ValueError(f"an occurrence is marked as differing more than once: {dup}")
        return self
