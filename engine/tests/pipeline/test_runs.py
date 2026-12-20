"""End-to-end runs on the test robot: controls pass every stage, each planted defect is caught by
the intended stage (and by no earlier one) with the right number, edits rerun only what they
reach, loops stop after two failures, the token budget stops a run, parts build in parallel."""

from __future__ import annotations

import json
import threading
import time

import pytest

from jig.core import JigError
from jig.pipeline.impact import diff_briefs
from pipeline.defects import BY_NAME, DEFECTS

ORDER = ("part", "fit", "physics")


def _failing(case, stage):
    return {c["id"] for c in case.stage(stage)["checks"] if c["status"] == "fail"}


@pytest.mark.slow
@pytest.mark.parametrize("example", ["rail-sensor-mount", "transfer-fin"])
def test_control_passes_every_stage(make_case, example):
    case = make_case(example)
    s = case.run(stop_on_fail=False)
    assert s["status"] == "pass", s.get("failures")
    assert {k: v["status"] for k, v in s["stages"].items()} == dict.fromkeys(ORDER, "pass")
    assert s["reused"] == [] and s["to_reviewer"] == []
    # the clearance check really measured something: the audit's closest pair, or "at least"
    clr = next(c for c in case.stage("fit")["checks"] if c["kind"] == "clearance")
    assert clr["measured"]["closest"] is not None or clr["measured"].get("clearance_at_least_mm")


@pytest.mark.slow
@pytest.mark.parametrize("defect", DEFECTS, ids=[d.name for d in DEFECTS])
def test_planted_defect_caught_by_intended_stage(make_case, defect):
    case = make_case(defect.example, defect)
    s = case.run(stop_on_fail=False)
    assert s["status"] == "fail"
    for earlier in ORDER[: ORDER.index(defect.stage)]:
        assert _failing(case, earlier) == set(), f"{defect.name} was caught early, by {earlier}"
    failing = _failing(case, defect.stage)
    assert set(defect.fails) <= failing, failing
    msg = case.result(defect.fails[0])["message"]
    assert defect.number in msg, msg
    # the short result an agent reads carries the same message
    short = case.short(defect.stage)
    assert any(f["id"] == defect.fails[0] and f["message"] == msg for f in short["not_passed"])
    if defect.audit_only:
        _closed_form(defect.name, case.result(defect.fails[0]))
    if defect.name == "fin_too_thin":
        # measured on the built fin, not typed: 4 N at the tip of 36.5 mm, 6 x 2 section,
        # sigma = F L (t/2) / (w t^3 / 12) = 36.5 MPa against PETG's 51
        res = case.result("R11")
        assert res["measured"] == pytest.approx({"length_mm": 36.5, "section.width_mm": 6.0, "section.height_mm": 2.0}, abs=1e-3)
        assert res["margin"]["safety_factor"] == pytest.approx(51 / 36.5, abs=0.01)


def _closed_form(name, res):
    """The two defects only the real audit catches, against their numbers worked out by hand."""
    import math

    found = res["measured"]["findings"]
    if name == "two_joint_clash":
        # bumper corners (+-2, -106) turned to y = 100: 106 cos(p) + 2 sin(p) = 100
        p = math.degrees(math.acos(100 / math.hypot(106, 2)) + math.atan2(2, 106))
        (f,) = [f for f in found if f["check"] == "combined"]
        n = f["numbers"]
        assert n["overlap_depth_mm"] == pytest.approx(6.0, abs=0.02)
        assert (n["lift_clash_from_mm"], n["lift_clash_to_mm"]) == pytest.approx((51.0, 99.0), abs=0.05)
        assert (n["turret_clash_from_deg"], n["turret_clash_to_deg"]) == pytest.approx((180 - p, 180 + p), abs=0.05)
        # each joint alone is clear: no motion finding, and the given (named) poses found nothing
        assert not [f for f in found if f["check"] in ("motion", "interference")]
    elif name == "near_belt_run":
        (f,) = [f for f in found if f["check"] == "clearance"]
        assert f["numbers"]["clearance_mm"] == pytest.approx(85.8 + 2.0 - 85.8, abs=1e-6) and "upper run" in f["summary"]
        assert f["pose"] == {}


@pytest.mark.slow
def test_edit_reruns_only_what_it_reaches(make_case, monkeypatch):
    """G7: "make the fins longer" is a brief change; only the fin's checks rerun."""
    import jig.audit

    calls = []
    real = jig.audit.run
    monkeypatch.setattr(jig.audit, "run", lambda *a, **kw: calls.append(kw.get("focus")) or real(*a, **kw))
    case = make_case("transfer-fin")
    first = case.run()
    assert first["status"] == "pass"
    old_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    calls_before = len(calls)

    case.edit_brief(BY_NAME["fin_hits_deck"].brief_edit)
    with pytest.raises(JigError) as e:  # an edit needs a new approval
        case.run()
    assert e.value.code == "brief_changed_without_approval"
    case.freeze(note="fins longer")
    new_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    expected = diff_briefs(old_raw, new_raw)

    s = case.run(stop_on_fail=False)
    assert s["rerun"] == expected["rerun"]
    assert set(s["reused"]) == set(expected["reuse"])
    assert {"R6", "R7", "R8", "R9", "style:drive-hub"} <= set(s["reused"])
    assert s["rebuilt"] == ["fin"]
    assert len(calls) == calls_before + 1  # one clearance check, once
    assert _failing(case, "fit") == {"R2"}

    # a requirement-only edit reruns that one check and builds nothing
    case.edit_brief(lambda raw: next(r for r in raw["requirements"] if r["id"] == "R8").update(torque_Nm=1.5))
    case.freeze(note="lower torque")
    s2 = case.run(stop_on_fail=False)
    assert s2["rerun"] == ["R8"] and s2["rebuilt"] == []

    # pictures: parts, in place, close-ups, before/after of the fin from the edit
    from jig.pipeline.present import present

    case.edit_brief(lambda raw: next(p for p in raw["parts"] if p["id"] == "fin")["params"].update(fin_len=40))
    case.edit_brief(lambda raw: next(r for r in raw["requirements"] if r["id"] == "R1").update(size_mm=[6, 3, 40]))
    case.freeze(note="fins a bit shorter")
    s3 = case.run(stop_on_fail=False)
    assert s3["rebuilt"] == ["fin"]
    doc = present(case.run_dir, case.brief, snapshot=case.snap)
    kinds = {p["kind"] for p in doc["pictures"]}
    assert {"part", "in_place", "closeup_clearance", "closeup_margin", "before_after"} <= kinds
    for p in doc["pictures"]:
        for f in p["files"]:
            assert (case.run_dir / "pictures").exists() and f and __import__("pathlib").Path(f).is_file()
    assert doc["lowest_margin"]["check"] in ("R3", "R8", "R11")
    assert doc["tightest_clearance"]["clearance_mm"] > 0
    assert (case.run_dir / "presentation.json").is_file()


def test_unapproved_brief_is_refused(tmp_path):
    from jig.pipeline.runner import run
    from pipeline.defects import make_case

    bp = make_case("transfer-fin", tmp_path / "c")
    with pytest.raises(JigError) as e:
        run(bp, bp.parent / "parts", run_dir=tmp_path / "run")
    assert e.value.code == "brief_not_approved"


def test_two_failed_loops_stop_and_go_back_to_planner(make_case):
    case = make_case("rail-sensor-mount", BY_NAME["param_not_driving"])
    s1 = case.run(stages=("part",))
    assert s1["status"] == "fail" and s1["loops"] == {"R4": 1}
    assert "hole_d" in s1["next_failure"]
    s2 = case.run(stages=("part",))  # the builder changed nothing that fixes it
    assert s2["status"] == "stopped" and s2["back_to_planner"] == ["R4"]
    # one specific failure, with its numbers, for the planner to take to the user
    (why,) = s2["stopped_on"]
    assert why["id"] == "R4" and why["message"] == s2["failures"][0]["message"]
    assert "from 4.4 to 5" in why["message"] and "diameters [3.4, 4.4]" in why["message"]
    assert "R4 failed in 2 loops" in s2["message"]
    s3 = case.run(stages=("part",))  # nothing more runs until the brief or plan changes
    assert s3["status"] == "stopped" and "rerun" not in s3 and s3["stopped_on"] == s2["stopped_on"]
    assert json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8"))["stopped_on"] == s2["stopped_on"]
    # a new contract for R4 (brief edit + approval) starts its loops again
    case.edit_brief(lambda raw: next(r for r in raw["requirements"] if r["id"] == "R4").update(test_value=5.2))
    case.freeze()
    s4 = case.run(stages=("part",))
    assert s4["status"] == "fail" and s4["loops"] == {"R4": 1} and s4["rerun"] == ["R4"]


def test_token_budget_stops_the_run(make_case):
    case = make_case("transfer-fin")
    s = case.run(stages=("part",), tokens_used=40_000, token_budget=100_000)
    assert s["status"] == "pass" and s["tokens_used"] == 40_000
    s = case.run(stages=("part",), tokens_used=70_000)
    assert s["status"] == "over_budget" and s["tokens_used"] == 110_000 and "100000" in s["message"]
    assert s["message"] == "110000 tokens used against a budget of 100000; stopped before loop 2."
    # it stopped: nothing was checked, and the stage results on disk are the first loop's
    assert "rerun" not in s and "stages" not in s
    assert json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8"))["status"] == "over_budget"
    # and it stays stopped until the budget is raised
    assert case.run(stages=("part",))["status"] == "over_budget"
    assert case.run(stages=("part",), token_budget=200_000)["status"] == "pass"


def test_independent_parts_build_in_parallel(make_case, monkeypatch):
    from jig.pipeline import partcheck

    real = partcheck.build_part
    seen: set[int] = set()

    def slow(*a, **kw):
        seen.add(threading.get_ident())
        time.sleep(0.3)
        return real(*a, **kw)

    monkeypatch.setattr(partcheck, "build_part", slow)
    case = make_case("rail-sensor-mount", name="parallel")
    t = time.perf_counter()
    s = case.run(stages=("part",), workers=3)
    assert s["status"] == "pass" and len(s["rebuilt"]) == 3
    assert len(seen) >= 2
    assert time.perf_counter() - t < 20


@pytest.mark.slow
def test_summary_keeps_every_stage_run_on_the_frozen_brief(make_case):
    """One `check` call per stage: summary.json holds all three while their inputs are unchanged,
    and drops a stage whose inputs changed since it ran. With nothing within the audit's search,
    the clearance check names the nearest moving part and its pose, and the close-up shows it."""
    case = make_case("rail-sensor-mount")
    case.run(stages=["part"])
    s = case.run(stages=["fit"])
    assert set(s["stages"]) == {"part", "fit"} and s["stages"]["part"]["from_loop"] == 1
    assert "from_loop" not in s["stages"]["fit"]
    s = case.run(stages=["physics"])
    assert {k: v["status"] for k, v in s["stages"].items()} == dict.fromkeys(ORDER, "pass")
    assert s["status"] == "pass" and s["stages"]["fit"]["from_loop"] == 2
    assert json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8"))["stages"] == s["stages"]

    clr = next(c for c in case.stage("fit")["checks"] if c["kind"] == "clearance")
    m = clr["measured"]
    assert m["closest"] is None and m["clearance_at_least_mm"] == 5.0
    near = m["nearest"]
    assert near is not None and 5.0 <= near["clearance_mm"] <= m["nearest_reach_mm"]
    assert near["names"][1] in clr["note"] and f"{near['clearance_mm']:.2f} mm" in clr["note"]
    assert "Sensor" in near["names"][0] or "cover" in near["names"][0].lower()

    from jig.pipeline.present import present

    doc = present(case.run_dir, case.brief, snapshot=case.snap)
    assert doc["tightest_clearance"]["clearance_mm"] == pytest.approx(near["clearance_mm"])
    assert doc["tightest_clearance"]["beyond_search_mm"] == 5.0
    assert "closeup_clearance" in {p["kind"] for p in doc["pictures"]}

    # a part file change: the part and fit stages are out of date until they run again
    f = case.parts / "sensor-plate.yaml"
    f.write_text(f.read_text(encoding="utf-8").replace("{name: plate_t, value: 3,", "{name: plate_t, value: 4,"), encoding="utf-8")
    s = case.run(stages=["physics"], stop_on_fail=False)
    assert "part" not in s["stages"] and "fit" not in s["stages"]


@pytest.mark.slow
def test_reported_clash_depth_does_not_depend_on_what_ran_before(make_case, monkeypatch):
    """The fin's clash after the control has run in the same process (CI's order: the control's
    shorter fin has the same component id, and the audit's per-process caches once kept its meshes,
    so the saved-pose clash was missed and the sweep reported 2.02 mm). Then again with every pair
    on the mesh path (the sweep's samples fall elsewhere, as on a machine whose tessellation
    differs), one worker, and a memory budget so small that workers drop their caches after every
    task. The reported numbers come from the exact stage, so the message is the same each time."""
    from jig.audit import contact, parallel

    defect = BY_NAME["fin_hits_deck"]
    make_case(defect.example, name="control_first").run(stop_on_fail=False)
    first = make_case(defect.example, defect)
    first.run(stop_on_fail=False)
    msg = first.result(defect.fails[0])["message"]
    assert defect.number in msg and "in the saved pose" in msg, msg
    monkeypatch.setattr(contact, "LIGHT_FACE_PAIRS", -1)
    monkeypatch.setattr(parallel, "MEMORY_BUDGET_MB", 1.0)
    monkeypatch.setattr(parallel, "default_workers", lambda: 1)
    again = make_case(defect.example, defect, name="fin_again")
    again.run(stop_on_fail=False)
    assert again.result(defect.fails[0])["message"] == msg
