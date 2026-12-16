"""team.json: what the team says about the robot that the CAD does not hold (format 1.1).

- Named poses: the starting configuration, deployed positions. The audit measures the starting
  size in the starting pose and checks every named pose for clashes and clearance; a pose the CAD
  cannot reach (an unknown joint, a value outside a joint's limits, a locked joint) is reported as
  an unknown, never as passed.
- Parts that differ from the real robot, with the team's reason. The audit reports each as an
  unknown: findings about that part may not hold.

The file sits in the snapshot folder beside the files the import writes, so re-importing does not
touch it; `jig.fusion`'s re-import should copy it from the previous import.
"""

from __future__ import annotations

from pathlib import Path

from jig.core import JigError
from jig.snapshot import store
from jig.snapshot.models import Differs, NamedPose, Team


def _check_occurrence(root: Path, occurrence: str) -> None:
    structure = store.read_structure(root)
    ids = {o.id for o in structure.occurrences}
    if occurrence not in ids:
        near = sorted(i for i in ids if occurrence.lower() in i.lower())[:10]
        raise JigError("unknown_occurrence", f"no occurrence {occurrence!r}", occurrence=occurrence, similar=near,
                       fix="use an occurrence id from the snapshot (`jig snapshot info` lists them); ids look like 'Parent:1+Child:1'")


def _write(root: Path, team: Team) -> dict:
    team = Team.model_validate(team.model_dump())  # re-check uniqueness rules
    store.write_json(Path(root) / store.TEAM, team)
    return {"poses": [p.name for p in team.poses], "differs": [d.occurrence for d in team.differs]}


def set_pose(root, name: str, values: dict, *, kind: str = "other", description: str | None = None, source: str | None = "team") -> dict:
    """Add or replace a named pose. Values are checked against the joints and their limits."""
    from jig.snapshot.loader import load

    root = Path(root)
    snap = load(root)
    snap.placements(values)  # unknown joints, values out of limits: a JigError with a fix
    team = store.read_team(root)
    poses = [p for p in team.poses if p.name != name]
    if kind == "starting":
        other = [p.name for p in poses if p.kind == "starting"]
        if other:
            raise JigError("starting_pose_exists", f"{other[0]!r} is already the starting pose", pose=other[0],
                           fix=f"remove it first (`jig snapshot poses {root} remove '{other[0]}'`) or give this pose another kind")
    poses.append(NamedPose(name=name, kind=kind, values=values, description=description, source=source))
    team.poses = poses
    return _write(root, team)


def remove_pose(root, name: str) -> dict:
    root = Path(root)
    team = store.read_team(root)
    if name not in {p.name for p in team.poses}:
        raise JigError("unknown_pose", f"no pose named {name!r}", pose=name, poses=[p.name for p in team.poses],
                       fix="use a name from poses")
    team.poses = [p for p in team.poses if p.name != name]
    return _write(root, team)


def set_differs(root, occurrence: str, reason: str, *, noted_by: str | None = None, noted_at: str | None = None) -> dict:
    """Mark an occurrence as differing from the real robot, with the team's reason."""
    root = Path(root)
    if not reason.strip():
        raise JigError("reason_missing", "say how the real part differs", fix="give --reason 'what is different on the robot'")
    _check_occurrence(root, occurrence)
    team = store.read_team(root)
    team.differs = [d for d in team.differs if d.occurrence != occurrence] + [
        Differs(occurrence=occurrence, reason=reason.strip(), noted_by=noted_by, noted_at=noted_at)]
    return _write(root, team)


def clear_differs(root, occurrence: str) -> dict:
    root = Path(root)
    team = store.read_team(root)
    if occurrence not in {d.occurrence for d in team.differs}:
        raise JigError("not_marked", f"{occurrence!r} is not marked as differing", occurrence=occurrence,
                       marked=[d.occurrence for d in team.differs], fix="use an occurrence from marked")
    team.differs = [d for d in team.differs if d.occurrence != occurrence]
    return _write(root, team)
