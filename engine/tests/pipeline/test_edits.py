"""G7, edits through the real audit: lengthen a fin, move a hole, change a material.

For each edit the run restates what changed in the brief, gives each rerun check's deciding number
before and after, reruns only the checks the edit reaches (counted: the run's own list, the plan's
reach and the number of audit calls), and the presentation has a before-and-after picture."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from jig.pipeline.brief import load
from jig.pipeline.impact import diff_briefs, plan_checks

pytestmark = pytest.mark.slow


@pytest.fixture
def audit_calls(monkeypatch):
    import jig.audit

    calls: list = []
    real = jig.audit.run
    monkeypatch.setattr(jig.audit, "run", lambda *a, **kw: calls.append(kw.get("focus")) or real(*a, **kw))
    return calls


def _reach(case, old_raw, changed_files=()):
    """The checks an edit reaches: those whose brief contract changed, plus every check that reads a
    part file that changed."""
    new_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    expected = set(diff_briefs(old_raw, new_raw)["rerun"])
    for c in plan_checks(load(case.brief)):
        if set(c.geometry_of) & set(changed_files):
            expected.add(c.id)
    return expected


def _cons(s, cid):
    return next(c for c in s["consequences"] if c["id"] == cid)


def _restated(s):
    return {r["where"]: (r["old"], r["new"]) for r in s["restated"]}


def _before_after_picture(case, pid):
    from jig.pipeline.present import present

    doc = present(case.run_dir, case.brief, snapshot=case.snap)
    (pic,) = [p for p in doc["pictures"] if p["kind"] == "before_after" and p["part"] == pid]
    assert pic["files"] and all(Path(f).is_file() and Path(f).stat().st_size > 1000 for f in pic["files"])
    return pic


def _edit_part_file(case, name, old, new):
    f = case.parts / name
    text = f.read_text(encoding="utf-8")
    assert text.count(old) >= 1
    f.write_text(text.replace(old, new), encoding="utf-8")


def test_lengthen_the_fin(make_case, audit_calls):
    case = make_case("transfer-fin")
    first = case.run(stop_on_fail=False)
    assert first["status"] == "pass"
    old_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    n0 = len(audit_calls)

    def longer(raw):
        next(p for p in raw["parts"] if p["id"] == "fin")["params"]["fin_len"] = 38.5
        by = {r["id"]: r for r in raw["requirements"]}
        by["R1"]["size_mm"] = [6, 3, 38.5]
        by["R3"]["length_mm"] = 38

    case.edit_brief(longer)
    case.freeze(note="fins 2 mm longer")
    expected = _reach(case, old_raw)
    s = case.run(stop_on_fail=False)

    # restated
    r = _restated(s)
    assert r["parts[fin].params.fin_len"] == (36.5, 38.5)
    assert r["requirements[R1].size_mm"] == ([6, 3, 36.5], [6, 3, 38.5])
    assert r["requirements[R3].length_mm"] == (36, 38)
    # only what it reaches, counted
    assert set(s["rerun"]) == expected
    assert set(s["reused"]) == {c.id for c in plan_checks(load(case.brief))} - expected
    assert {"R6", "R7", "R8", "R9", "style:drive-hub"} <= set(s["reused"])
    assert s["rebuilt"] == ["fin"]
    assert len(audit_calls) == n0 + 1  # R2, once
    # consequences in numbers: the deck under shaft A is 50 mm from its axis; the fin's tip corner
    # turns on a radius of sqrt((7.5 + L)^2 + 1.5^2)
    deck = 50 - math.hypot(7.5 + 38.5, 1.5)
    r2 = _cons(s, "R2")
    assert r2["before"]["status"] == "pass" and r2["after"]["status"] == "pass"
    assert r2["after"]["value"] == pytest.approx(deck, abs=0.01) and r2["after"]["limit"] == 3
    assert r2["after"]["value"] < r2["before"]["value"]
    r3 = _cons(s, "R3")
    assert r3["after"]["unit"] == "safety factor"
    # a longer lever, same section: the root stress grows with the length, the safety factor falls
    assert r3["after"]["value"] == pytest.approx(r3["before"]["value"] * 36 / 38, rel=0.02)
    _before_after_picture(case, "fin")

    # 3 mm more takes the tip within 3 mm of the deck: the same edit path reports the failure
    old_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    n1 = len(audit_calls)
    case.edit_brief(lambda raw: (next(p for p in raw["parts"] if p["id"] == "fin")["params"].update(fin_len=41.5),
                                 next(r for r in raw["requirements"] if r["id"] == "R1").update(size_mm=[6, 3, 41.5])))
    case.freeze(note="fins 3 mm longer again")
    s2 = case.run(stop_on_fail=False)
    assert set(s2["rerun"]) == _reach(case, old_raw) and len(audit_calls) == n1 + 1
    r2 = _cons(s2, "R2")
    assert r2["after"]["status"] == "fail"
    assert r2["after"]["value"] == pytest.approx(50 - math.hypot(7.5 + 41.5, 1.5), abs=0.01)
    assert "Deck" in r2["after"]["message"]


def test_move_a_hole(make_case, audit_calls):
    case = make_case("rail-sensor-mount")
    first = case.run(stop_on_fail=False)
    assert first["status"] == "pass"
    old_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    n0 = len(audit_calls)

    # the strip's two holes move one grid pitch inward, 112 -> 104 mm from its centre
    _edit_part_file(case, "rail-cover-strip.yaml", "14 * grid", "13 * grid")

    def moved(raw):
        r16 = next(r for r in raw["requirements"] if r["id"] == "R16")
        for h in r16["holes"]:
            sign = 1 if h["part_point_mm"][1] > 0 else -1
            h["part_point_mm"][1] = sign * 104
            h["robot_point_mm"][1] = sign * 104

    case.edit_brief(moved)
    case.freeze(note="strip holes one pitch inward")
    expected = _reach(case, old_raw, changed_files=["rail-cover-strip"])
    s = case.run(stop_on_fail=False)

    r = _restated(s)
    assert r["requirements[R16].holes[0].part_point_mm"] == ([-8, -112, 1.5], [-8, -104, 1.5])
    assert r["requirements[R16].holes[1].robot_point_mm"][1][1] == 104
    assert set(s["rerun"]) == expected
    assert {"R14", "R15", "R16", "R17", "style:rail-cover-strip"} <= expected
    # the bracket's and plate's own checks are untouched
    assert {"R1", "R2", "R3", "R4", "R6", "R7", "R8", "R12", "R13", "R18"} <= set(s["reused"])
    assert set(s["reused"]) == {c.id for c in plan_checks(load(case.brief))} - expected
    assert s["rebuilt"] == ["rail-cover-strip"]
    # one audit call per fit check that reads the placed parts and asks the audit (R11 only)
    assert len(audit_calls) == n0 + 1
    r16 = _cons(s, "R16")
    assert r16["before"]["status"] == r16["after"]["status"] == "pass"
    assert r16["after"]["what"] == "largest hole offset" and r16["after"]["value"] <= 0.2
    assert s["status"] == "pass"
    _before_after_picture(case, "rail-cover-strip")


def test_change_the_material(make_case, audit_calls):
    case = make_case("transfer-fin")
    first = case.run(stop_on_fail=False)
    assert first["status"] == "pass"
    old_raw = json.loads(case.brief.read_text(encoding="utf-8"))
    n0 = len(audit_calls)

    _edit_part_file(case, "fin.yaml", "material: bambu_petg_basic", "material: bambu_tpu_95a_hf")

    def tpu(raw):
        fin = next(p for p in raw["parts"] if p["id"] == "fin")
        fin["material"] = "bambu_tpu_95a_hf"
        fin.pop("density_g_cm3")  # from the maker's sheet now
        next(r for r in raw["requirements"] if r["id"] == "R5")["material"] = "bambu_tpu_95a_hf"

    case.edit_brief(tpu)
    case.freeze(note="fin in TPU")
    s = case.run(stop_on_fail=False)

    r = _restated(s)
    assert r["parts[fin].material"] == ("bambu_petg_basic", "bambu_tpu_95a_hf")
    assert r["parts[fin].density_g_cm3"] == (1.27, None)
    assert r["requirements[R5].material"] == ("bambu_petg_basic", "bambu_tpu_95a_hf")
    # the shape did not change, so the clearance check is not rerun: no audit call
    assert s["rebuilt"] == ["fin"]
    assert "R2" in s["reused_same_shape"] and "R2" in s["reused"]
    assert len(audit_calls) == n0
    assert set(s["rerun"]) == _reach(case, old_raw, changed_files=["fin"]) - set(s["reused_same_shape"])
    assert {"R6", "R7", "R8", "R9", "style:drive-hub"} <= set(s["reused"])
    # the beam is now TPU: far weaker, and a breaking stress, not a working limit
    r3 = _cons(s, "R3")
    assert r3["before"]["status"] == "pass" and r3["after"]["status"] != "pass"
    assert r3["after"]["value"] < 0.6 * r3["before"]["value"]  # 13.65 MPa across the layers against PETG's 23.46
    # still above 2 on paper, but sent for review: TPU's sheet value is where it breaks
    assert r3["after"]["status"] in ("borderline", "unknown")
    assert "breaking stress" in json.dumps(case.result("R3"))
    _before_after_picture(case, "fin")
