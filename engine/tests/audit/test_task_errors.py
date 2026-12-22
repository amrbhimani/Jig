"""An error inside one task costs that task: an unknown that names the error, counted apart, with every
other result as it would have been; the same error in much of a stage is said at the top of the reply."""

from __future__ import annotations

import json

import pytest

from jig import audit
from jig.audit import contact, parallel


@pytest.fixture
def ctx(bench_dir):
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    return Ctx(load(bench_dir / "snapshot"), Options(workers=2))


@pytest.mark.parametrize("workers", [1, 2])
def test_an_error_costs_only_its_task(ctx, workers):
    ctx.opt.workers = workers
    out = parallel.run_capped(ctx, "jig.audit.parallel.fail_task", [1, "value", 3, "memory", 5], cap_s=30.0)
    assert [out[i] for i in (0, 2, 4)] == [1, 3, 5]
    assert isinstance(out[1], parallel.TaskError) and isinstance(out[1], parallel.TimedOut)
    assert out[1].error == "ValueError" and out[1].at.startswith("parallel.py:") and "asked to fail" in out[1].trace
    assert out[3].error == "MemoryError" and "internal error in Jig (MemoryError at parallel.py:" in out[3].why
    ((stage, n, errors),) = ctx.task_errors
    assert (stage, n, len(errors)) == ("fail", 5, 2)


@pytest.mark.parametrize("workers", [1, 2])
def test_jig_debug_raises(ctx, workers, monkeypatch):
    monkeypatch.setenv("JIG_DEBUG", "1")
    ctx.opt.workers = workers
    with pytest.raises((ValueError, RuntimeError), match="asked to fail"):
        parallel.run_capped(ctx, "jig.audit.parallel.fail_task", [1, "value", 3], cap_s=30.0)


def _broken(monkeypatch, bad) -> None:
    real = contact.contact_task

    def contact_task(ctx, pair):
        if bad(tuple(pair)):
            raise ZeroDivisionError("planted")
        return real(ctx, pair)

    monkeypatch.setattr(contact, "contact_task", contact_task)


def test_one_failing_pair_leaves_the_rest_of_the_report_as_it_was(bench_dir, monkeypatch):
    whole = audit.run(bench_dir / "snapshot", checks=["interference", "rules"], workers=1)
    pair = whole.checked["interference"]["contacts"][0]["parts"]
    _broken(monkeypatch, lambda p: p == tuple(pair))
    rep = audit.run(bench_dir / "snapshot", checks=["interference", "rules"], workers=1)
    (u,) = [u for u in rep.unknowns if u["kind"] == "contact_not_measured"]
    assert u["parts"] == sorted(pair) and "internal error in Jig (ZeroDivisionError at " in u["summary"] and "limit" not in u["reason"]
    assert [c for c in whole.checked["interference"]["contacts"] if c["parts"] != pair] == rep.checked["interference"]["contacts"]
    assert [f["summary"] for f in whole.findings if set(f["parts"]) != set(pair)] == [f["summary"] for f in rep.findings]
    e = rep.checked["task_errors"]
    assert e["count"] == 1 and e["errors"][0]["stage"] == "contact" and "planted" in e["errors"][0]["traceback"]
    assert "task_errors" not in whole.checked


def test_an_error_in_much_of_a_stage_is_said_first(bench_dir, monkeypatch, capsys, tmp_path):
    from jig.cli import main

    _broken(monkeypatch, lambda p: True)
    assert main(["audit", str(bench_dir / "snapshot"), "--checks", "interference", "--workers", "1", "--out", str(tmp_path / "r.json")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert list(out)[:3] == ["ok", "internal_error", "task_errors"] and out["task_errors"] > 1
    assert "A bug in Jig stopped a large part of this audit: ZeroDivisionError at" in out["internal_error"]
    n = out["task_errors"]
    assert f"in {n} of {n} contact checks" in out["internal_error"]
