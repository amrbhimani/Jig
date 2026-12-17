"""`jig check --stage part --part ID`: one builder checks its own part while another part's file is
still being written."""

from __future__ import annotations

import json
import threading

import pytest

from jig.core import JigError
from jig.pipeline.brief import freeze, load
from jig.pipeline.impact import plan_checks
from jig.pipeline.runner import run
from pipeline.defects import make_case as copy_example


@pytest.fixture
def case(tmp_path):
    b = copy_example("transfer-fin", tmp_path / "case")
    freeze(b, approved_by="user", approved_on="2026-12-17")
    return b


def _part_checks(brief_path, pid):
    return sorted(c.id for c in plan_checks(load(brief_path)) if c.stage == "part" and c.parts == [pid])


def test_one_part_ignores_the_other_parts_half_written_file(case):
    hub = case.parent / "parts" / "drive-hub.yaml"
    hub.write_text("jig_part: 0\nname: Drive hub\nfeatures:\n  - sketch: Hub prof", encoding="utf-8")  # mid-write
    run_dir = case.parent / "run"
    s = run(case, case.parent / "parts", run_dir=run_dir, stages=("part",), part="fin")
    assert s["status"] == "pass" and s["part"] == "fin" and s["rebuilt"] == ["fin"]
    assert sorted(s["rerun"]) == _part_checks(case, "fin")
    detail = json.loads((run_dir / "stage-part.fin.detail.json").read_text())
    assert {c["id"] for c in detail["checks"]} == set(_part_checks(case, "fin"))
    assert (run_dir / "summary.fin.json").is_file()
    assert not (run_dir / "summary.json").exists() and not (run_dir / "stage-part.json").exists()
    assert not (run_dir / "built" / "drive-hub.brep").exists()
    # the half-written part fails only when its own builder checks it
    s2 = run(case, case.parent / "parts", run_dir=run_dir, stages=("part",), part="drive-hub", stop_on_fail=False)
    assert s2["status"] == "fail" and all("did not build" in f["message"] for f in s2["failures"])


def test_each_call_is_counted(case):
    run_dir = case.parent / "run"
    for pid in ("fin", "drive-hub", "fin"):
        run(case, case.parent / "parts", run_dir=run_dir, stages=("part",), part=pid)
    state = json.loads((run_dir / "state.json").read_text())
    assert state["loop"] == 3 and [h["part"] for h in state["history"]] == ["fin", "drive-hub", "fin"]
    assert state["history"][-1]["reused"] == len(_part_checks(case, "fin")) and state["history"][-1]["rerun"] == 0


def test_parallel_builders_take_turns(case):
    run_dir = case.parent / "run"
    out, errors = {}, []

    def one(pid):
        try:
            out[pid] = run(case, case.parent / "parts", run_dir=run_dir, stages=("part",), part=pid, workers=1)
        except Exception as e:  # noqa: BLE001 - reported below
            errors.append(e)

    threads = [threading.Thread(target=one, args=(pid,)) for pid in ("fin", "drive-hub")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and {out[p]["status"] for p in out} == {"pass"}
    state = json.loads((run_dir / "state.json").read_text())
    assert state["loop"] == 2 and sorted(h["part"] for h in state["history"]) == ["drive-hub", "fin"]


@pytest.mark.parametrize("kw, code", [({"stages": ("fit",), "part": "fin"}, "bad_option"),
                                      ({"stages": ("part",), "part": "nope"}, "unknown_part")])
def test_refusals(case, kw, code):
    with pytest.raises(JigError) as e:
        run(case, case.parent / "parts", run_dir=case.parent / "run", **kw)
    assert e.value.code == code and e.value.data["fix"]


def test_cli(case, capsys):
    from jig.cli import main

    code = main(["check", str(case), "--parts", str(case.parent / "parts"), "--stage", "part", "--part", "fin"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and out["ok"] and out["part"] == "fin" and out["summary"].endswith("summary.fin.json")
    assert out["stages"]["part"]["counts"]["pass"] == len(_part_checks(case, "fin"))


@pytest.mark.slow
def test_summary_after_one_part_checks_and_a_whole_fit_call(make_case):
    """Two builders check their own parts in parallel, then the planner runs the fit stage:
    summary.json shows the part stage (marked as met by one-part calls) and fit. A part file
    changed since drops the part stage until that part is checked again; then its newer result,
    not an older whole-stage file, is what the summary shows."""
    case = make_case("transfer-fin")
    loops = {}

    def one(pid):
        loops[pid] = case.run(stages=("part",), part=pid, workers=1)["loop"]

    threads = [threading.Thread(target=one, args=(pid,)) for pid in ("fin", "drive-hub")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    s = case.run(stages=("fit",))
    assert s["status"] == "pass" and set(s["stages"]) == {"part", "fit"}
    assert s["stages"]["part"]["from_parts"] == loops and s["stages"]["part"]["from_loop"] == max(loops.values())
    assert "from_loop" not in s["stages"]["fit"]
    assert json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8"))["stages"] == s["stages"]

    # a whole part-stage call, then the fin changes and only its builder rechecks it
    case.run(stages=("part",))
    f = case.parts / "fin.yaml"
    f.write_text(f.read_text(encoding="utf-8").replace("{name: fin_w, value: 6,", "{name: fin_w, value: 7,"), encoding="utf-8")
    s = case.run(stages=("fit",), stop_on_fail=False)
    assert "part" not in s["stages"]  # the fin's part checks are out of date
    fin_loop = case.run(stages=("part",), part="fin", stop_on_fail=False)["loop"]
    s = case.run(stages=("fit",), stop_on_fail=False)
    assert s["stages"]["part"]["from_parts"] == {"fin": fin_loop}  # drive-hub's from the whole call
    assert s["stages"]["part"]["status"] == "fail"  # R1's box is now 7 wide: the newer result, not the old pass
    assert any(f["id"] == "R1" for f in s["failures"])
