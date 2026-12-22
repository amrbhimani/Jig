"""A worker process that is killed or crashes costs the task it had, with its own reason, and never the
audit: the other tasks still have their results, and what was lost is an unknown."""

from __future__ import annotations

import sys
import threading
import time

import pytest


@pytest.fixture
def ctx(bench_dir):
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    return Ctx(load(bench_dir / "snapshot"), Options(workers=2))


@pytest.mark.skipif(sys.platform == "win32", reason="signals")
def test_a_worker_that_ends_loses_only_its_task(ctx):
    from jig.audit import parallel

    out = parallel.run_capped(ctx, "jig.audit.parallel.end_task", [0, -9, 0, 3, 0], cap_s=30.0)
    assert out[0] == out[2] == out[4] == 0
    assert all(isinstance(out[i], parallel.WorkerLost) and isinstance(out[i], parallel.TimedOut) for i in (1, 3))
    assert "signal 9" in out[1].why and "exit code 3" in out[3].why
    assert not any("limit" in out[i].why for i in (1, 3))


def test_a_worker_killed_from_outside(ctx):
    """As the system does when memory runs out: whichever worker has the long task."""
    import psutil

    from jig.audit import parallel

    def kill_the_busy_one():
        for _ in range(600):
            time.sleep(0.05)
            for p in psutil.Process().children(recursive=True):
                try:
                    if p.pid in busy and p.cpu_times().user > busy[p.pid] + 1.5:
                        return p.kill()
                    busy.setdefault(p.pid, p.cpu_times().user) if p.pid in ready else ready.add(p.pid)
                except psutil.Error:
                    pass

    busy, ready = {}, set()
    threading.Thread(target=kill_the_busy_one, daemon=True).start()
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [20.0, 0.01, 0.01], cap_s=60.0)
    assert isinstance(out[0], parallel.WorkerLost), out
    assert out[1:] == [0.01, 0.01]


def test_workers_that_cannot_start_end_the_stage(ctx, monkeypatch, tmp_path):
    from jig.audit import parallel

    monkeypatch.setattr(ctx.snap, "root", tmp_path / "gone")
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.01] * 5, cap_s=30.0)
    assert len(out) == 5 and all(isinstance(r, parallel.WorkerLost) for r in out)


def test_what_was_lost_is_an_unknown_with_its_reason(bench_dir, monkeypatch):
    from jig import audit
    from jig.audit import parallel

    real = parallel.run_capped

    def run_capped(ctx, fn_path, tasks, cap_s, **kw):
        lost = fn_path.endswith("contact_task")
        return [parallel.WorkerLost(1.0, -9) for _ in tasks] if lost else real(ctx, fn_path, tasks, cap_s, **kw)

    monkeypatch.setattr(parallel, "run_capped", run_capped)
    rep = audit.run(bench_dir / "snapshot", checks=["interference"], workers=1)
    u = [x for x in rep.unknowns if x["kind"] == "contact_not_measured"]
    assert u and all("signal 9" in x["summary"] and "ran past" not in x["summary"] for x in u)
    assert sum(x["numbers"]["pairs"] for x in u) == rep.checked["interference"]["pairs_tested"]
