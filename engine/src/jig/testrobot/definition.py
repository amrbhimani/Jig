"""Neutral robot definition: parts (as solid recipes), occurrences with placements, joints,
materials and notes. Plain data, so one definition can be written as a Jig snapshot here and as
a Fusion script later. Also the ground-truth model for the planted faults."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from jig.snapshot.models import Claim, Joint, NamedPose, RigidGroup, SourceDocument
from jig.testrobot.recipes import Recipe


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MaterialDef(_M):
    name: str
    density_g_per_cm3: float


class BodyDef(_M):
    name: str
    material: str
    solid: Recipe
    hidden: bool = False


class PartDef(_M):
    """A unique component. No bodies: a sub-assembly (container)."""

    id: str
    name: str
    bodies: list[BodyDef] = []
    document: str = "root"
    linked: bool = False
    description: str | None = None


class OccurrenceDef(_M):
    id: str  # full path, "Transfer:1+Shaft:1"
    name: str  # "Shaft:1"
    part: str
    parent: str | None = None
    placement: list[float]  # 16 floats row-major, part frame -> robot frame
    hidden: bool = False
    grounded: bool = False
    tags: list[str] = []


class NoteDef(_M):
    id: str
    file: str  # file name under notes/
    title: str
    author: str | None = None
    written_at: str | None = None
    text: str
    claims: list[Claim] = []


class RobotDef(_M):
    name: str
    documents: list[SourceDocument]
    default_material: str
    materials: list[MaterialDef]
    parts: list[PartDef]
    occurrences: list[OccurrenceDef]
    joints: list[Joint] = []
    rigid_groups: list[RigidGroup] = []
    notes: list[NoteDef] = []
    poses: list[NamedPose] = []  # written to the snapshot's team.json (format 1.1)

    def material(self, name: str) -> MaterialDef:
        for m in self.materials:
            if m.name == name:
                return m
        raise KeyError(name)


# ---------------------------------------------------------------- ground truth


class FaultTruth(_M):
    """One planted fault and what a correct audit must report about it."""

    id: str
    check: str  # which audit check should find it (spec 6.2 names)
    title: str
    occurrences: list[str] = []
    joints: list[str] = []
    expected: dict[str, Any]  # exact numbers, unit-suffixed keys
    finding: str  # what the finding says, in plain words


class ContactRule(_M):
    """A kind of intended contact that the audit must not report as a clash."""

    kind: str
    description: str
    examples: list[list[str]] = []  # occurrence id pairs


class GroundTruth(_M):
    robot: str
    revision: int = 1  # the robot's geometry revision (robot.REVISION); files written before revisions existed are 1
    variant: str  # "faulty", "clean", or "custom"
    faults_enabled: list[str]
    faults: list[FaultTruth]
    rules: dict[str, Any]
    intended_contacts: list[ContactRule]
    clean_claims: dict[str, Any]  # what holds when no fault is planted (the control)
    notes: list[str] = []
