"""A pose the brief names is checked at exactly its values, and a joint with no limits is reported
as unknown by the audit and by the pipeline in the same words."""

from __future__ import annotations

import json

import pytest

from pipeline.defects import BY_NAME

pytestmark = pytest.mark.slow

PARKED = {"Turret": 173.21, "Lift": 62.37}  # inside the bumper's two-joint clash, off any sample grid


def test_named_pose_is_checked_exactly(make_case):
    case = make_case("transfer-fin", BY_NAME["two_joint_clash"], name="named-pose")

    def park(raw):
        raw["motions"].append({"name": "Turret parked", "joint": "Turret", "values": [PARKED["Turret"]],
                               "base": {"Lift": PARKED["Lift"]}, "source": "S1"})
        next(r for r in raw["requirements"] if r["id"] == "R2")["motions"].append("Turret parked")

    case.edit_brief(park)
    case.freeze(note="parked pose")
    case.run(stop_on_fail=False)
    r2 = case.result("R2")
    assert r2["status"] == "fail"
    # the given pose's finding: an interference at exactly the named values, not a nearby sample
    (f,) = [f for f in r2["measured"]["findings"] if f["check"] == "interference" and f["pose"] == PARKED]
    assert f["summary"].startswith("In the pose Lift 62.37, Turret 173.21,")
    assert "Lift Carriage" in f["summary"] and "Turret bumper" in f["summary"]
    assert f["numbers"]["overlap_depth_mm"] > 0


@pytest.fixture(scope="module")
def no_limits_robot(tmp_path_factory):
    """The test robot with only its turret joint's limits removed (the same folder the audit's
    one-fault-at-a-time test uses, so a full run makes it once)."""
    from jig.snapshot.loader import load
    from jig.testrobot.write import make_snapshot

    d = tmp_path_factory.getbasetemp() / "robots" / "single-joint_no_limits"
    if not (d / "ground-truth.json").is_file():
        make_snapshot(d, faults={"joint_no_limits"})
    return load(d / "snapshot")


def test_joint_without_limits_is_unknown_in_the_same_words(make_case, no_limits_robot):
    from jig import audit

    words = [u["summary"] for u in audit.run(no_limits_robot, checks=["unknowns"]).unknowns
             if u["kind"] == "joint_no_limits"]
    assert len(words) == 1 and "Turret" in words[0] and "no limits" in words[0]

    # a part on the turret, clear of everything: the pipeline's fit check carries the audit's unknown
    case = make_case("transfer-fin", BY_NAME["two_joint_clash"], name="no-limits")
    case.snap = no_limits_robot
    case.edit_brief(lambda raw: next(p for p in raw["parts"] if p["id"] == "bumper").update(params={"reach": 90}))
    case.freeze(note="bumper short of the lift")
    s = case.run(stop_on_fail=False)
    r2 = case.result("R2")
    assert [u["summary"] for u in r2["unknowns"] if u["kind"] == "joint_no_limits"] == words
    assert words[0] in case.short("fit")["unknowns"]
    assert words[0] in s["unknowns"]
    assert words[0] in json.dumps(json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8")))
