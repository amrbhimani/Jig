"""The audit's memory limit holds while tasks run, not only between them."""

from __future__ import annotations

import pytest


@pytest.fixture
def ctx(bench_dir):
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    return Ctx(load(bench_dir / "snapshot"), Options(workers=2))


def _own_mb() -> float:
    import psutil

    return psutil.Process().memory_info().rss / 2**20


def test_tasks_that_pass_the_limit_together_run_again_alone(ctx, monkeypatch):
    """Two tasks of 500 MB do not fit in 1,000 MB beside each other (each worker needs some itself):
    one is stopped and run again alone. One of 2,000 MB does not fit even so: cut off, never a result."""
    from jig.audit import parallel

    monkeypatch.setattr(parallel, "WORKER_FLOOR_MB", 100.0)
    monkeypatch.setattr(parallel, "MEMORY_CEILING_MB", _own_mb() + 1000.0)
    monkeypatch.setattr(parallel, "POLL_S", 0.05)
    out = parallel.run_capped(ctx, "jig.audit.parallel.fill_task", [500, 500, 2000, 10], cap_s=60.0)
    assert out[:2] == [500, 500] and out[3] == 10
    assert isinstance(out[2], parallel.OverMemory) and isinstance(out[2], parallel.TimedOut) and "memory" in out[2].why


def test_this_process_drops_its_geometry_before_workers_start(ctx, monkeypatch):
    from jig.audit import parallel

    ctx.shape(ctx.geom_ids[0])
    monkeypatch.setattr(parallel, "MEMORY_BUDGET_MB", 100 * _own_mb())
    parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.0, 0.0], cap_s=30.0)
    assert ctx._local  # little in use: kept
    monkeypatch.setattr(parallel, "MEMORY_BUDGET_MB", _own_mb())
    parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.0, 0.0], cap_s=30.0)
    assert not ctx._local
