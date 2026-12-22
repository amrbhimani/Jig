"""The whole audit's deadline (`jig audit --deadline-s`): what is not measured by then is a counted
unknown by stage, never a pass; the quick checks a team needs most are still there; and the report
is written whatever was cut off."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from jig import audit


def _checks_unknown(rep, kind: str) -> list[dict]:
    return [u for u in rep.unknowns if u["kind"] == kind]


@pytest.fixture(scope="module")
def cut(faulty, tmp_path_factory):
    """The faulty test robot with a deadline nothing can meet, pictures and all."""
    out = tmp_path_factory.mktemp("cut") / "pictures"
    t = time.perf_counter()
    rep = audit.run(faulty / "snapshot", workers=2, deadline_s=1e-6, pictures_dir=out)
    return rep, time.perf_counter() - t


@pytest.fixture(scope="module")
def faulty(faulty_dir):
    return faulty_dir


def test_everything_not_measured_is_a_counted_unknown(cut):
    rep, _took = cut
    c = rep.checked
    d = c["deadline"]
    assert d["cut_off"] and d["deadline_s"] == 1e-6 and "cut off by its" in d["summary"]
    (pairs,) = _checks_unknown(rep, "pairs_not_measured")
    assert pairs["numbers"]["pairs"] == c["interference"]["pairs_tested"] == c["interference"]["not_measured"] == d["not_measured"]["pairs in the saved pose"] > 50
    assert pairs["reason"] == "not measured: deadline" and c["interference"]["contacts"] == []
    swept = {k: v for k, v in c["motion"]["joints"].items() if v.get("pairs")}
    late = _checks_unknown(rep, "sweeps_not_run")
    assert swept and {u["joints"][0] for u in late} == {v["joint"] for v in swept.values()}
    assert sum(u["numbers"]["pairs"] for u in late) == sum(v["pairs"] for v in swept.values()) == d["not_measured"]["motion sweeps"]
    assert all(u["reason"] == "not measured: deadline" for u in late)
    assert c["clearance"]["moving_pairs_swept"] == 0 and c["clearance"]["turning_parts_pairs_measured"] == 0
    (comb,) = _checks_unknown(rep, "combined_searches_not_run")
    assert comb["numbers"]["pairs"] == c["combined"]["part_pairs"] == d["not_measured"]["combined searches"]
    assert _checks_unknown(rep, "clearances_not_measured")


def test_nothing_is_claimed_from_what_was_not_measured(cut, faulty):
    """No clash, float, swept clearance or driven-pulley finding can come out of a run that measured
    none (a belt's own clearance is measured all the same: it is quick)."""
    rep, _took = cut
    assert not [f for f in rep.findings if f["check"] in ("interference", "motion", "combined")]
    assert not [f for f in rep.findings if f["check"] == "clearance" and f["confidence"] != "measured"]
    assert not [f for f in rep.findings if "driven" in f["summary"]]
    # the planted floating motor has no other part's box near it, so that it floats is known without
    # any exact check (how far is not); no other part is called floating
    truth = json.loads((faulty / "ground-truth.json").read_text(encoding="utf-8"))
    (motor,) = [f["occurrences"][0] for f in truth["faults"] if "gap_mm" in f["expected"] and "nearest" in f["expected"]]
    floating = [f for f in rep.findings if "touches nothing" in f["summary"] or "touch only each other" in f["summary"]]
    assert [f["parts"] for f in floating] == [[motor]] and "was not measured" in floating[0]["summary"]
    assert all(any("Belt" in p for p in c["parts"]) for c in rep.checked["closest"])  # no approach from a sweep or pose


def test_the_quick_checks_are_there_in_full(cut, faulty):
    """Rules, mass and default materials do not wait for the long searches: the same results as
    without a deadline."""
    rep, _took = cut
    full = audit.run(faulty / "snapshot", checks=["rules", "mass"], workers=1, deadline_s=None)

    def rows(r):
        return sorted((f["check"], f["severity"], f["summary"]) for f in r.findings if f["check"] in ("rules", "mass"))

    assert rows(rep) == rows(full) and rows(full)
    assert rep.checked["mass"] == full.checked["mass"] and full.checked["deadline"] == {"deadline_s": None, "cut_off": False, "not_measured": {}}
    assert list(rep.checked["run"]["time_by_check_s"])[:2] == ["rules", "mass"]


def test_the_report_and_its_timings_are_whole(cut, tmp_path):
    rep, took = cut
    c = rep.checked
    assert set(audit.CHECKS) <= set(c["run"]["time_by_check_s"]) and c["run"]["time_s"] <= took
    assert c["pictures"]["not_drawn"] == len(rep.findings) == c["deadline"]["not_measured"]["pictures"]
    back = json.loads(Path(rep.write(tmp_path / "r.json")).read_text(encoding="utf-8"))
    assert back["checked"]["deadline"]["cut_off"] is True


def test_each_stage_has_its_share():
    """The ends of the shares rise to the whole deadline; the pairs' share goes to the first check
    that needs them; one check alone has all of it."""
    ends = audit._stage_ends([*audit.RUN_ORDER, "poses", "pictures"])
    assert sorted(audit.RUN_ORDER) == sorted(audit.CHECKS)
    v = list(ends.values())
    assert v == sorted(v) and v[-1] == pytest.approx(1.0)
    assert ends["interference"] - ends["mass"] == pytest.approx(0.5, abs=0.01)
    alone = audit._stage_ends(["motion", "poses"])
    assert alone["motion"] > 0.95


def test_the_shares_of_motion_and_combined():
    """Motion ran out of its share on a real robot while 500 s of the deadline were left over. The combined searches still
    have several times what they need there (30 s), and all that motion leaves."""
    ends = audit._stage_ends([*audit.RUN_ORDER, "poses"])
    assert (ends["combined"] - ends["clearance"]) * audit.DEADLINE_S > 150
    assert ends["motion"] * audit.DEADLINE_S > 2900


@pytest.mark.parametrize("given, workers, deadline_s, left", [
    ({}, 2, 3300.0, None), ({}, 2, None, None),  # not given: no budget where workers can be used, with a deadline or without
    ({}, 1, 3300.0, 600.0), ({}, 1, None, 600.0),  # in one process nothing else ends the sweeps
    ({"motion_budget_s": 600.0}, 2, 3300.0, 1200.0), ({"motion_budget_s": 600.0}, 2, None, 1200.0),  # a number holds always, this one too
    ({"motion_budget_s": 0}, 1, 3300.0, None), ({"motion_budget_s": None}, 1, None, None)])  # no limit, when that is asked for
def test_the_budget_of_the_motion_check(faulty, monkeypatch, tmp_path, given, workers, deadline_s, left):
    """What a check finds in ctx; also from the command line, where a number the user gives must not be taken for the
    default."""
    from jig.audit import parallel
    from jig.audit.checks import mass
    from jig.cli import main

    seen = []
    monkeypatch.setattr(mass, "run", lambda ctx, *_: seen.append(parallel.sweep_budget(ctx)))
    audit.run(faulty / "snapshot", checks=["mass"], workers=workers, deadline_s=deadline_s, **given)
    assert seen == [left]
    if given.get("motion_budget_s", 1) is None:  # 0 on the command line
        return
    words = [w for k, v in given.items() for w in ("--" + k.replace("_", "-"), f"{v:g}")]
    assert main(["audit", str(faulty / "snapshot"), "--checks", "mass", "--workers", str(workers), "--deadline-s", f"{deadline_s or 0:g}",
                 "--out", str(tmp_path / "r.json"), *words]) == 0
    assert seen == [left, left]


def test_a_budget_that_is_spent_and_a_deadline_are_told_apart(faulty):
    from jig.audit import firsthit, parallel
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    def run(left, seconds, **opt):
        ctx = Ctx(load(faulty / "snapshot"), Options(workers=2, **opt))
        ctx.stop_at = time.perf_counter() + 4.0
        s = firsthit.Spend(ctx, lambda what: None)
        s.left = left
        (r,) = s.run("jig.audit.parallel.spin_task", [seconds], "sweeps")
        assert isinstance(r, parallel.NotRun)
        return r.deadline

    assert run(-0.1, 0.0, motion_budget_s=0.05) is False and run(None, 1e6) is True


def test_the_combined_searches_are_done_when_time_is_short(faulty):
    """The faulty robot with a few minutes (it needs under one here, more on a slow machine): nothing is cut off."""
    rep = audit.run(faulty / "snapshot", checks=["interference", "motion", "combined"], workers=2, deadline_s=300.0)
    assert not rep.checked["deadline"]["cut_off"], rep.checked["deadline"]
    assert [f for f in rep.findings if f["check"] == "combined"] and not [u for u in rep.unknowns if u["kind"] == "combined_searches_not_run"]


def test_the_joint_with_the_fewest_pairs_has_its_free_range_first(monkeypatch):
    """Two joints of a real robot had none, because the one with 4,237 pairs came first."""
    from jig.audit import firsthit
    from jig.audit.checks import motion

    class Seen(Exception):
        pass

    def search(ctx, spend, d, pairs, *_):
        raise Seen(d)

    monkeypatch.setattr(firsthit, "look", lambda *_: {})
    monkeypatch.setattr(firsthit, "search", search)
    free = {"A": ("A", [("a", str(k), 1.0) for k in range(9)], []), "B": ("B", [("b", "c", 1.0)], []), "C": ("C", [("d", str(k), 1.0) for k in range(3)], [])}
    ctx = type("C", (), {"opt": type("O", (), {"sweep_step_mm": 1.0}), "sweeps": {}})
    with pytest.raises(Seen, match="B"):
        motion._free_ranges(ctx, None, {k: {"range": (0.0, 360.0)} for k in free}, free, 5.0)


def test_running_workers_are_stopped_at_the_deadline(faulty):
    """A task that would run for a minute is stopped at the deadline, not at its own limit; with no
    limit of its own too."""
    from jig.audit import parallel
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    for cap in (100.0, None):
        ctx = Ctx(load(faulty / "snapshot"), Options(workers=2))
        t = time.perf_counter()
        ctx.stop_at = t + 6.0
        out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.01, 60.0, 60.0, 60.0], cap)
        assert time.perf_counter() - t < 6.0 + 4.0
        assert out[0] in (0.01,) or isinstance(out[0], parallel.NotRun)  # done if the workers were up in time
        assert all(isinstance(r, parallel.NotRun) and r.deadline for r in out[1:])


@pytest.mark.parametrize("stopped_by", ["its limit", "the deadline"])
def test_one_task_that_never_ends_is_stopped_too(faulty, stopped_by):
    """However few tasks there are, they get a worker where one can be had: one sweep of a real robot took 14 minutes in
    the audit's own process, where neither its limit nor the deadline can stop it. As the motion check calls it."""
    from jig.audit import firsthit, parallel
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    ctx = Ctx(load(faulty / "snapshot"), Options(workers=2, exact_cap_s=0.2 if stopped_by == "its limit" else 20.0))  # a sweep has ten times that
    t = time.perf_counter()
    if stopped_by == "the deadline":
        ctx.stop_at = t + 4.0
    spend = firsthit.Spend(ctx, lambda what: None)
    (r,) = spend.run("jig.audit.parallel.spin_task", [1e6], "first parts hit")
    assert time.perf_counter() - t < 12.0
    if stopped_by == "the deadline":
        assert isinstance(r, parallel.NotRun) and r.deadline
    else:
        assert isinstance(r, parallel.TimedOut) and 2.0 <= r.seconds < 5.0 and ctx.worker_events["stopped_at_limit"] == 1


def test_in_this_process_the_run_ends_at_the_next_task(faulty):
    from jig.audit import parallel
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    ctx = Ctx(load(faulty / "snapshot"), Options(workers=1))
    ctx.stop_at = time.perf_counter() + 0.3
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.5, 0.5, 0.5], 20.0)
    assert out[0] == 0.5 and [getattr(r, "deadline", None) for r in out[1:]] == [True, True]


def test_the_command_says_it_was_cut_off(faulty, tmp_path, capsys):
    from jig.cli import main

    args = ["audit", str(faulty / "snapshot"), "--checks", "interference,rules", "--workers", "1"]
    assert main([*args, "--deadline-s", "0.000001", "--out", str(tmp_path / "cut.json")]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert "cut off by its" in reply["cut_off"] and "unknowns, not passes" in reply["cut_off"]
    assert (tmp_path / "cut.json").is_file() and "time_by_check" in reply
    # an audit cut off is no base for `--since`: it runs in full, and says why
    assert main([*args, "--since", str(tmp_path / "cut.json"), "--out", str(tmp_path / "next.json")]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["incremental"]["full"] is True and "deadline" in reply["incremental"]["reason"] and "cut_off" not in reply


def test_the_default_leaves_time_to_end_within_the_hour():
    assert audit.DEADLINE_S == 3300.0


def _cut(monkeypatch, name: str) -> None:
    """Every task of one function comes back as if its budget or limit had cut it off."""
    from jig.audit import parallel

    real = parallel.run_capped

    def run_capped(ctx, fn_path, jobs, cap_s, **kw):
        if fn_path.endswith(name):
            return [parallel.NotRun() for _ in jobs]
        return real(ctx, fn_path, jobs, cap_s, **kw)

    monkeypatch.setattr(parallel, "run_capped", run_capped)


def test_a_clash_without_its_depth_is_still_a_blocker(bench_dir, monkeypatch):
    snap = bench_dir / "snapshot"
    full = [f for f in audit.run(snap, checks=["interference"], workers=1).findings if f["check"] == "interference"]
    _cut(monkeypatch, "depth_task")
    rep = audit.run(snap, checks=["interference"], workers=1)
    cut = [f for f in rep.findings if f["check"] == "interference"]
    assert full and sorted(f["parts"] for f in cut) == sorted(f["parts"] for f in full)
    for f in cut:
        assert "overlap_depth_mm" not in f["numbers"] and f["numbers"]["overlap_volume_mm3"] > 0 and "depth was not measured" in f["summary"]
    assert rep.checked["interference"]["clash_depths_not_measured"] == len(cut)
    assert rep.checked["deadline"]["cut_off"] is False  # a budget, not the deadline


def test_bodies_not_compared_are_an_unknown(faulty, monkeypatch):
    """The planted duplicate body is found; with its comparison cut off it is an unknown instead."""
    def dup(rep):
        return [f for f in rep.findings if "identical bodies" in f["summary"]]

    full = audit.run(faulty / "snapshot", checks=["modelling"], workers=1)
    assert dup(full) and not _checks_unknown(full, "bodies_not_compared")
    _cut(monkeypatch, "bodies_task")
    rep = audit.run(faulty / "snapshot", checks=["modelling"], workers=1)
    (u,) = _checks_unknown(rep, "bodies_not_compared")
    assert not dup(rep) and set(dup(full)[0]["parts"]) <= set(u["parts"])
