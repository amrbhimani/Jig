"""STAND-IN for jig.audit.run, for the pipeline tests only. Remove when jig.audit is merged.

Follows the contract in docs/ARCHITECTURE.md ("Contract between the audit and the pipeline"):
run(snap, checks=None, focus=None, poses=None, floor_mm=3.0, pictures_dir=None) -> report with
findings, unknowns and checked. Exact distances and overlap volumes from OpenCascade over the
given poses. Only what the fit stage needs: interference (any overlap) and the clearance floor
for pairs that move relative to each other. It also returns checked["closest"], the extension
the pipeline asks jig.audit for (closest moving clearance per focus pair).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

OVERLAP_MIN_MM3 = 1e-3
SEARCH_EXTRA_MM = 10.0  # closest clearances are reported up to floor + this
CALLS: list[dict] = []  # every call, so tests can count them


@dataclass
class Report:
    findings: list = field(default_factory=list)
    unknowns: list = field(default_factory=list)
    checked: dict = field(default_factory=dict)


def _overlap(a, b):
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    op.Build()
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(op.Shape(), p)
    from build123d import Shape

    common = Shape.cast(op.Shape())
    return p.Mass(), common


def _distance(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    d.Perform()
    p, q = d.PointOnShape1(1), d.PointOnShape2(1)
    return d.Value(), [p.X(), p.Y(), p.Z()], [q.X(), q.Y(), q.Z()]


def run(snap, checks=None, focus=None, poses=None, floor_mm=3.0, pictures_dir=None):
    CALLS.append({"focus": list(focus or []), "poses": len(poses or []), "floor_mm": floor_mm})
    poses = poses or [{}]
    skip = {o.id for o in snap.structure.occurrences if "reference" in o.tags}
    focus = list(focus) if focus else [o.id for o in snap.structure.occurrences if o.id not in skip]
    rep = Report()
    findings: dict[tuple, dict] = {}
    closest: dict[tuple, dict] = {}
    pairs = 0
    rel_cache: dict[tuple, bool] = {}

    def moving(f, o):
        key = (f, o)
        if key not in rel_cache:
            r0 = np.linalg.inv(snap.placement(f)) @ snap.placement(o)
            rel_cache[key] = any(not np.allclose(np.linalg.inv(snap.placement(f, p)) @ snap.placement(o, p), r0, atol=1e-6) for p in poses)
        return rel_cache[key]

    for pose in poses:
        for f in focus:
            fs = snap.shape(f, pose)
            for o in snap.near_occurrence(f, floor_mm + SEARCH_EXTRA_MM, pose):
                if o in skip:
                    continue
                pairs += 1
                os_ = snap.shape(o, pose)
                d, pa, pb = _distance(fs, os_)
                mv = moving(f, o)
                key = (f, o)
                if d < 1e-6:
                    v, common = _overlap(fs, os_)
                    if v > OVERLAP_MIN_MM3:
                        bb = common.bounding_box()
                        depth = min(bb.size.X, bb.size.Y, bb.size.Z)
                        prev = findings.get(key)
                        if prev is None or v > prev["numbers"]["overlap_volume_mm3"]:
                            findings[key] = {
                                "id": f"standin-{len(findings) + 1:04d}", "check": "motion" if pose else "interference",
                                "severity": "blocker", "confidence": "measured", "parts": [f, o],
                                "names": [snap.occurrences[f].name, snap.occurrences[o].name], "pose": dict(pose),
                                "numbers": {"overlap_volume_mm3": v, "overlap_depth_mm": depth}, "limit": {"clearance_mm": floor_mm},
                                "hidden_involved": snap.occurrences[o].hidden, "picture": None,
                                "summary": "stand-in overlap",
                            }
                        continue
                if not mv:
                    continue
                c = closest.get(key)
                if c is None or d < c["clearance_mm"]:
                    closest[key] = {"parts": [f, o], "clearance_mm": d, "pose": dict(pose), "points_mm": [pa, pb]}
                if d < floor_mm and key not in findings:
                    findings[key] = {
                        "id": f"standin-{len(findings) + 1:04d}", "check": "clearance", "severity": "blocker", "confidence": "measured",
                        "parts": [f, o], "names": [snap.occurrences[f].name, snap.occurrences[o].name], "pose": dict(pose),
                        "numbers": {"clearance_mm": d}, "limit": {"clearance_mm": floor_mm}, "hidden_involved": snap.occurrences[o].hidden,
                        "picture": None, "summary": "stand-in clearance",
                    }
    rep.findings = sorted(findings.values(), key=lambda f: -f["numbers"].get("overlap_volume_mm3", 0.0))
    rep.checked = {"poses_sampled": len(poses), "pairs_tested": pairs, "closest_search_mm": floor_mm + SEARCH_EXTRA_MM, "closest": sorted(closest.values(), key=lambda c: c["clearance_mm"])}
    return rep
