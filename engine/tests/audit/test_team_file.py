"""What the team says about the robot (snapshot format 1.1, team.json) in the audit: every named
pose the CAD can reach is checked and named in its findings; a pose it cannot reach, a part
marked as differing from the real robot, and a missing starting pose are unknowns, never passes."""

from __future__ import annotations

import json
import shutil

import pytest

from jig import audit
from jig.snapshot.loader import load


@pytest.fixture()
def bench_copy(bench_dir, tmp_path):
    from assembly2 import arm_clash_range_deg

    root = tmp_path / "snapshot"
    shutil.copytree(bench_dir / "snapshot", root)
    lo, hi = arm_clash_range_deg()
    (root / "team.json").write_text(json.dumps({
        "poses": [
            {"name": "Start", "kind": "starting", "values": {"Swing": 0.0}},
            {"name": "Into pillar", "kind": "deployed", "values": {"Swing": (lo + hi) / 2}},
            {"name": "Too far", "kind": "deployed", "values": {"Swing": 200.0}},
            {"name": "Ghost", "kind": "other", "values": {"No Such Joint": 1.0}},
        ],
        "differs": [
            {"occurrence": "Swing Arm:1", "reason": "real arm is 2 mm thicker", "noted_by": "build team"},
            {"occurrence": "Gone:1", "reason": "removed"},
        ],
    }), encoding="utf-8")
    return root


def test_named_poses_and_differs_in_the_audit(bench_copy):
    snap = load(bench_copy)
    r = audit.run(snap, checks=["interference", "unknowns", "rules"], workers=1)
    kinds = {}
    for u in r.unknowns:
        kinds.setdefault(u["kind"], []).append(u)
    assert len(kinds["named_pose_not_modelled"]) == 2 and all(any(f"'{n}'" in u["summary"] for u in kinds["named_pose_not_modelled"]) for n in ("Too far", "Ghost"))
    (d,) = [u for u in kinds["differs_from_robot"]]
    assert d["parts"] == ["Swing Arm:1"] and "real arm is 2 mm thicker" in d["summary"] and "build team" in d["summary"]
    assert len(kinds["differs_unknown_occurrence"]) == 1 and "Gone:1" in kinds["differs_unknown_occurrence"][0]["summary"]
    assert "starting_pose_not_named" not in kinds
    assert r.checked["unknowns"]["named_poses"] == {"checked": ["Start", "Into pillar"], "not_modelled": ["Too far", "Ghost"]}
    hit = [f for f in r.findings if f["check"] == "interference" and "'Into pillar'" in f["summary"]]
    assert hit and set(hit[0]["parts"]) == {"Stop Pillar:1", "Swing Arm:1"}
    assert "Start" in r.checked["rules"]["starting"]["pose"] and r.checked["rules"]["starting"]["pose_values"] == {"Swing": 0.0}


def test_no_starting_pose_is_an_unknown(bench_copy):
    (bench_copy / "team.json").unlink()
    r = audit.run(load(bench_copy), checks=["rules"], workers=1)
    assert [u["kind"] for u in r.unknowns] == ["starting_pose_not_named"]
