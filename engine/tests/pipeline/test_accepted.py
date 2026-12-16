"""An accepted risk (spec section 7, principle 7): a clash the user decided to build with is
reported as accepted while it is still present, and fails again when it gets worse."""

from __future__ import annotations

import json

import pytest

from jig.core import JigError
from jig.pipeline.brief import validate_data
from pipeline.defects import BY_NAME, EXAMPLES


def _record(**kw):
    rec = {"id": "A1", "requirement": "R2", "parts": ["fin"], "numbers": {"overlap_depth_mm": 6.0},
           "accepted_by": "user", "accepted_on": "2026-12-16", "reason": "the bumper is foam on the robot", "source": "S1"}
    rec.update(kw)
    return rec


def _problems(tmp_path, rec):
    raw = json.loads((EXAMPLES / "transfer-fin" / "brief.json").read_text(encoding="utf-8"))
    raw["accepted"] = [rec]
    try:
        validate_data(raw)
    except JigError as e:
        return [x["where"] for x in e.data["problems"]]
    return []


def test_accepted_risk_validation(tmp_path):
    assert _problems(tmp_path, _record()) == []
    assert _problems(tmp_path, _record(requirement="R1")) == ["accepted[0] (A1).requirement"]
    assert _problems(tmp_path, _record(numbers={})) == ["accepted[0] (A1).numbers"]
    assert _problems(tmp_path, _record(numbers={"depth": 1.0})) == ["accepted[0] (A1).numbers"]
    assert _problems(tmp_path, _record(parts=["nope"])) == ["accepted[0] (A1).parts"]
    assert _problems(tmp_path, _record(accepted_on="yesterday")) == ["accepted[0] (A1).accepted_on"]
    assert _problems(tmp_path, _record(source="S99"))[0].startswith("accepted[0] (A1).source")


@pytest.mark.slow
def test_accepted_clash_is_reported_and_reraised_when_worse(make_case):
    case = make_case("transfer-fin", BY_NAME["two_joint_clash"], name="accepted")
    carriage = case.snap.find("Lift Carriage")[0]
    s = case.run(stop_on_fail=False)
    assert case.result("R2")["status"] == "fail"
    depth = max(f["numbers"]["overlap_depth_mm"] for f in case.result("R2")["measured"]["findings"] if "overlap_depth_mm" in f["numbers"])

    # the user accepts it with the numbers it has now: still present, reported as accepted
    case.edit_brief(lambda raw: raw.setdefault("accepted", []).append(
        _record(parts=["bumper", carriage], numbers={"overlap_depth_mm": round(depth, 2)})))
    case.freeze(note="bumper clash accepted")
    s = case.run(stop_on_fail=False)
    r2 = case.result("R2")
    assert r2["status"] == "accepted" and r2["accepted"] == ["A1"], r2.get("message")
    assert r2["message"].startswith("R2: accepted, still present (A1, by user on 2026-12-16")
    assert s["stages"]["fit"]["status"] == "pass" and s["stages"]["fit"]["counts"]["accepted"] == 1
    assert [a["id"] for a in s["accepted"]] == ["R2"] and "R2" in s["rerun"]
    assert "R2" not in s.get("loops", {})  # an accepted risk is not a failed loop
    assert any(x["id"] == "R2" for x in case.short("fit")["not_passed"])

    # recorded as smaller than it is: worse than accepted, so it fails again with both numbers
    case.edit_brief(lambda raw: raw["accepted"][0]["numbers"].update(overlap_depth_mm=round(depth - 1.0, 2)))
    case.freeze(note="accepted record tightened")
    case.run(stop_on_fail=False)
    r2 = case.result("R2")
    assert r2["status"] == "fail" and "worse than the accepted risk A1" in r2["message"]
    assert f"{depth - 1.0:.2f}"[:3] in r2["message"]
