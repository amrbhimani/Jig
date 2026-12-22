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


@pytest.mark.parametrize("rest", ["all measured", "a sweep cut off"])
def test_an_accepted_overlap_on_a_moving_part_stays_accepted_and_says_what_was_not_checked(tmp_path, monkeypatch, rest):
    """A pad drawn 1 mm into the rail its carriage slides on, accepted: parts that already overlap are not swept, so
    whether it grows is not known. That is said beside the status, which stays accepted; it is unknown only when
    something else was not measured either."""
    from types import SimpleNamespace as NS

    import numpy as np

    from jig.audit import parallel
    from jig.pipeline import fit, moving
    from jig.pipeline.results import stage_summary
    from jig.snapshot import transforms as tf
    from jig.snapshot.loader import load
    from jig.snapshot.models import Joint, SlideDof, SourceDocument
    from jig.snapshot.overlay import NewPart, Overlay
    from jig.testrobot.definition import (
        BodyDef,
        MaterialDef,
        OccurrenceDef,
        PartDef,
        RobotDef,
    )
    from jig.testrobot.recipes import box, build
    from jig.testrobot.write import write_robot

    alu, eye = "Aluminium 5052", np.eye(4)
    solids = {"rail": box((0, 0, 0), (100, 20, 5)), "car": box((25, 5, 5.5), (30, 10, 12)), "post": box((60, 0, 0), (62, 20, 30))}
    robot = RobotDef(name="r", documents=[SourceDocument(key="root", name="r", version=1, saved_at="2026-12-21T09:00:00Z", is_root=True)],
                     default_material=alu, materials=[MaterialDef(name=alu, density_g_per_cm3=2.68)],
                     parts=[PartDef(id=k, name=k.title(), bodies=[BodyDef(name="Body1", material=alu, solid=s)]) for k, s in solids.items()],
                     occurrences=[OccurrenceDef(id=f"{k.title()}:1", name=f"{k.title()}:1", part=k, placement=tf.to_flat(eye), grounded=k != "car") for k in solids],
                     joints=[Joint(name="Slide", type="slider", occurrence_one="Car:1", occurrence_two="Rail:1",
                                   dofs=[SlideDof(axis=(1.0, 0.0, 0.0), value_mm=0.0, min_mm=0.0, max_mm=8.0, limits="both")])])
    write_robot(robot, tmp_path / "snapshot", imported_at="2026-12-21T00:00:00Z")
    ov = Overlay(load(tmp_path / "snapshot"), [NewPart("pad", "Pad", build(box((26, 11, 4.0), (29, 15, 8.0))), eye, attach_to="Car:1", material=alu, density_g_per_cm3=2.68)])
    if rest == "a sweep cut off":
        real = parallel.run_capped
        monkeypatch.setattr(parallel, "run_capped", lambda ctx, fn, tasks, cap, **kw: [parallel.TimedOut(200.0) for _ in tasks] if fn.endswith("sweep_task") else real(ctx, fn, tasks, cap, **kw))
    acc = NS(id="A1", requirement="R1", parts=["pad", "Rail:1"], numbers={"overlap_depth_mm": 1.0, "overlap_volume_mm3": 12.0},
             accepted_by="user", accepted_on="2026-12-16", reason="foam")
    brief = NS(parts=[NS(id="pad", placement=NS(matrix=eye))], accepted=[acc], requirements=[], interfaces=[])
    req = NS(id="R1", kind="clearance", parts=[], motions=[], min_mm=30.0 if rest == "a sweep cut off" else 3.0, include_nearby_joints=True, intended_contacts=[])
    r = fit.check_clearance(req, fit.FitContext(brief, ov, {}))
    if rest == "all measured":
        assert r["status"] == "accepted" and r["accepted"] == ["A1"], r["message"]
        (row,) = r["accepted_not_swept"]
        assert row["joints"] == ["Slide"] and row["text"] == ("The accepted overlap of Pad:1 and Rail:1 was measured in the saved and the named poses. "
                                                              "Whether it grows while Slide moves was not checked.")
        short = stage_summary("fit", [r], status="pass", counts={"accepted": 1}, rerun=[], time_s=0.0)
        assert [x["text"] for x in short["accepted_not_swept"]] == [row["text"]] and "accepted_not_swept" in moving.KEYS
    else:
        assert r["status"] == "unknown" and "Not known beyond that" in r["message"] and "already overlap" not in r["message"], r["message"]
