"""`jig check --stage all` when a stage fails, in every shape: the reply is a normal result with the
failed stage's findings, the later stages are not_run with the reason (or run, with --keep-going),
summary.json and state.json are written, the loop is counted and the run lock is free again.
One quick case of each kind is in the default suite; the rest are slow tests."""

from __future__ import annotations

import json
import shutil

import pytest

from jig.cli import main
from jig.pipeline.brief import freeze
from pipeline.defects import BY_NAME, make_case

ORDER = ("part", "fit", "physics")
BY_STAGE = {"part": BY_NAME["param_not_driving"], "fit": BY_NAME["hole_off_grid"], "physics": BY_NAME["fin_too_thin"]}


@pytest.fixture
def failing(tmp_path, style_profile):
    """A frozen brief whose first failing stage is the one named, ready to check with the CLI."""
    def _make(stage: str, defect=None):
        bp = make_case((defect or BY_STAGE[stage]).example, tmp_path / "case", defect or BY_STAGE[stage])
        freeze(bp, approved_by="user", approved_on="2026-12-20")
        run_dir = tmp_path / "run"
        run_dir.mkdir()
        (run_dir / "style-profile.json").write_text(json.dumps(style_profile), encoding="utf-8")
        return bp, run_dir
    return _make


def _check(capsys, bp, run_dir, snapshot_dir, *more) -> dict:
    with pytest.raises(SystemExit) as e:  # a failing result: its JSON printed, exit status 1
        main(["check", str(bp), "--parts", str(bp.parent / "parts"), "--snapshot", str(snapshot_dir), "--run-dir", str(run_dir), *more])
    assert e.value.code == 1
    return json.loads(capsys.readouterr().out)


def _read(run_dir, name) -> dict:
    return json.loads((run_dir / name).read_text(encoding="utf-8"))


def _lock_is_free(run_dir) -> bool:
    with open(run_dir / ".lock", "a+b") as f:
        try:
            import fcntl
        except ImportError:  # Windows
            import msvcrt

            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)  # OSError when held
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # BlockingIOError when held
    return True


def _verify(doc, run_dir, stage, *, ran, loop=1, sfx=""):
    """doc: the reply. ran: the stages that ran; the others of the call are not_run."""
    summary, state = _read(run_dir, f"summary{sfx}.json"), _read(run_dir, "state.json")
    assert doc["ok"] is False and doc["status"] == summary["status"] == "fail"
    assert doc["stages"] == summary["stages"]
    assert doc["stages"][stage]["status"] == "fail" and doc["stages"][stage]["counts"]["fail"] >= 1
    failed = [f["id"] for f in doc["failures"] if f["stage"] == stage]
    assert failed and doc["next_failure"] == doc["failures"][0]["message"] and doc["failures"][0]["stage"] == stage
    for s in doc["stages"]:
        short, detail = _read(run_dir, f"stage-{s}{sfx}.json"), _read(run_dir, f"stage-{s}{sfx}.detail.json")
        assert short["status"] == detail["status"] == doc["stages"][s]["status"]
        if s in ran:
            assert detail["checks"] and "reason" not in doc["stages"][s]
        else:
            assert doc["stages"][s] == {"status": "not_run", "reason": f"the {stage} stage failed"}
            assert short["reason"] == doc["stages"][s]["reason"] and detail["checks"] == []
    assert ("to_reviewer" in doc) == ("physics" in ran)  # nothing to say about physics that did not run
    # the loop is counted, once, against the checks that failed
    assert state["loop"] == loop == len(state["history"]) and state["history"][-1]["status"] == "fail"
    assert set(failed) <= set(state["history"][-1]["failed"])
    assert all(state["checks"][cid]["failed_loops"] == 1 for cid in failed)
    assert _lock_is_free(run_dir)


@pytest.mark.parametrize("keep_going", [False, pytest.param(True, marks=pytest.mark.slow)], ids=["stop", "keep_going"])
@pytest.mark.parametrize("stage", ORDER)
def test_a_failed_stage_is_a_normal_result(failing, snapshot_dir, capsys, stage, keep_going):
    bp, run_dir = failing(stage)
    ran = ORDER if keep_going else ORDER[: ORDER.index(stage) + 1]
    doc = _check(capsys, bp, run_dir, snapshot_dir, *(["--keep-going"] if keep_going else []))
    assert tuple(sorted(doc["stages"], key=ORDER.index)) == ORDER
    _verify(doc, run_dir, stage, ran=ran)
    if stage == "part" and not keep_going:
        # the same failure again: the second loop is counted too, so the run stops for the planner
        doc = _check(capsys, bp, run_dir, snapshot_dir)
        assert doc["status"] == "stopped" and doc["back_to_planner"] == ["R4"] and doc["stages"]["fit"]["status"] == "not_run"
        assert _read(run_dir, "state.json")["checks"]["R4"]["failed_loops"] == 2


@pytest.mark.parametrize("stage", ["part", pytest.param("fit", marks=pytest.mark.slow), pytest.param("physics", marks=pytest.mark.slow)])
def test_pictures_of_a_failed_run(failing, snapshot_dir, capsys, stage):
    bp, run_dir = failing(stage)
    doc = _check(capsys, bp, run_dir, snapshot_dir, "--pictures")
    _verify(doc, run_dir, stage, ran=ORDER[: ORDER.index(stage) + 1])
    pres = _read(run_dir, "presentation.json")
    assert doc["pictures"] and pres["status"] == "fail" and [f["id"] for f in pres["failures"]] == [f["id"] for f in doc["failures"]]
    assert (pres["lowest_margin"] is None) == (stage != "physics")


@pytest.mark.parametrize("keep_going", [False, True], ids=["stop", "keep_going"])
def test_a_part_that_does_not_build(failing, snapshot_dir, capsys, keep_going):
    """One part of three has no file: its checks fail in every stage that needs it, the others run."""
    bp, run_dir = failing("part")
    (bp.parent / "parts" / "sensor-plate.yaml").unlink()
    doc = _check(capsys, bp, run_dir, snapshot_dir, "--pictures", *(["--keep-going"] if keep_going else []))
    _verify(doc, run_dir, "part", ran=ORDER if keep_going else ORDER[:1])
    assert any("did not build (part_file_missing)" in f["message"] for f in doc["failures"])
    assert {"part": "sensor-plate", "built": False} in _read(run_dir, "presentation.json")["parts"]


@pytest.mark.slow
def test_a_stage_that_passed_before_is_not_run_after_a_new_failure(failing, snapshot_dir, capsys):
    """The later stages' files of an earlier loop never stand in for the ones this loop skipped;
    once the part is fixed, the next loop runs or reuses all three and passes."""
    bp, run_dir = failing("part")
    f = bp.parent / "parts" / "sensor-bracket.yaml"
    bad = f.read_text(encoding="utf-8")
    good = bad.replace("    d: 4.4\n", "    d: hole_d\n")
    argv = ["check", str(bp), "--parts", str(bp.parent / "parts"), "--snapshot", str(snapshot_dir), "--run-dir", str(run_dir)]

    def passes():
        assert main(argv) == 0
        doc = json.loads(capsys.readouterr().out)
        assert doc["status"] == "pass" and {s["status"] for s in doc["stages"].values()} == {"pass"}

    f.write_text(good, encoding="utf-8")
    passes()
    f.write_text(bad, encoding="utf-8")
    _verify(_check(capsys, bp, run_dir, snapshot_dir), run_dir, "part", ran=("part",), loop=2)
    f.write_text(good, encoding="utf-8")
    passes()


def test_the_mcp_tool_and_a_one_part_call(failing, snapshot_dir, tmp_path):
    from jig.mcp.engine import Engine
    from jig.mcp.tools import discover_tools

    spec = next(t for t in discover_tools() if t.name == "check")
    bp, run_dir = failing("fit")
    args = {"brief": str(bp), "parts": str(bp.parent / "parts"), "snapshot": str(snapshot_dir), "run_dir": str(run_dir)}
    eng = Engine()
    doc, is_error = eng.call(spec, args)
    assert not is_error and eng.failed_calls == 0
    _verify(doc, run_dir, "fit", ran=("part", "fit"))

    # one part of a folder whose part stage fails: only its own stage, in its own files
    shutil.rmtree(bp.parent)
    shutil.rmtree(run_dir)
    bp, run_dir = failing("part")
    doc, is_error = eng.call(spec, {**args, "stage": "part", "part": "sensor-bracket"})
    assert not is_error and eng.failed_calls == 0 and set(doc["stages"]) == {"part"}
    _verify(doc, run_dir, "part", ran=("part",), sfx=".sensor-bracket")
    assert not (run_dir / "summary.json").exists()
