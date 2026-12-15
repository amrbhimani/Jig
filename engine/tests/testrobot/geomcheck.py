"""Stand-in geometry checks for the test-robot tests (the real audit is jig.audit, not built yet).

Exact overlap volumes and distances with OpenCascade, on top of the snapshot loader."""

from __future__ import annotations

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

OVERLAP_MIN_MM3 = 1e-3


def volume(shape) -> float:
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(getattr(shape, "wrapped", shape), p)
    return p.Mass()


def overlap(a, b) -> float:
    op = BRepAlgoAPI_Common(getattr(a, "wrapped", a), getattr(b, "wrapped", b))
    op.Build()
    return volume(op.Shape())


def distance(a, b) -> float:
    d = BRepExtrema_DistShapeShape(getattr(a, "wrapped", a), getattr(b, "wrapped", b))
    d.Perform()
    return d.Value()


def static_overlaps(snap, pose=None, exclude_tags=()) -> dict[tuple[str, str], float]:
    """Pairs of occurrences whose exact solids overlap by more than OVERLAP_MIN_MM3."""
    out = {}
    tagged = {o.id for o in snap.structure.occurrences if set(o.tags) & set(exclude_tags)}
    for a, b in snap.candidate_pairs(0.0, pose):
        if a in tagged or b in tagged:
            continue
        v = overlap(snap.shape(a, pose), snap.shape(b, pose))
        if v > OVERLAP_MIN_MM3:
            out[(a, b)] = v
    return out


def pair_overlap(snap, a, b, pose=None) -> float:
    return overlap(snap.shape(a, pose), snap.shape(b, pose))


def pair_distance(snap, a, b, pose=None) -> float:
    return distance(snap.shape(a, pose), snap.shape(b, pose))
