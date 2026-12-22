"""A pose the brief names is checked at exactly its values, and a joint with no limits is reported
as unknown by the audit and by the pipeline in the same words, but for how far each looked: the audit of
a whole robot only as far as the joint turns freely, a check of new parts through a full turn (decision 015)."""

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


FREE, FULL = "it is checked only as far as it turns freely.", "the sweeps cover a full turn."


def test_joint_without_limits_is_unknown_in_the_same_words(make_case, no_limits_robot):
    from jig import audit

    words = [u["summary"] for u in audit.run(no_limits_robot, checks=["unknowns"]).unknowns
             if u["kind"] == "joint_no_limits"]
    assert len(words) == 1 and "Turret" in words[0] and "no limits" in words[0]
    assert words[0].endswith(f"its real range is unknown, so {FREE}")
    words = [words[0].replace(FREE, FULL)]  # the new part is in focus, so its pairs are swept a full turn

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


def test_two_joint_near_miss_under_the_floor(make_case):
    """The bumper shortened to reach 98.5 mm: it never touches the lift carriage, but with the
    turret near 180 deg and the lift in its band it comes 100 - sqrt(98.5^2 + 2^2) = 1.48 mm from
    it, under R2's 3 mm floor. Neither joint alone brings it closer than 6.5 mm (the turret motor)."""
    import math

    case = make_case("transfer-fin", BY_NAME["two_joint_clash"], name="near-miss")
    f = case.parts / "turret-bumper.yaml"
    f.write_text(f.read_text(encoding="utf-8").replace("value: 106,", "value: 98.5,"), encoding="utf-8")
    case.run(stop_on_fail=False)
    r2 = case.result("R2")
    assert r2["status"] == "fail"
    (c,) = [x for x in r2["measured"]["findings"] if x["check"] == "combined"]
    assert "overlap_depth_mm" not in c["numbers"]
    assert c["numbers"]["clearance_mm"] == pytest.approx(100 - math.hypot(98.5, 2), abs=0.02)
    # the corner 2 mm off the axis is nearest when it points at the carriage: 180 - atan(2 / 98.5) deg
    assert abs(c["pose"]["Turret"]) == pytest.approx(180 - math.degrees(math.atan2(2, 98.5)), abs=0.2)
    assert 51 <= c["pose"]["Lift"] <= 99
    assert "each joint alone keeps it clear" in c["summary"] and "under the 3 mm floor" in c["summary"]
    assert "1.4" in r2["message"]
