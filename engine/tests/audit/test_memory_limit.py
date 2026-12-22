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

    from jig.audit import parallel

    return parallel.footprint_mb(psutil.Process())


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


def test_the_footprint_counts_what_a_process_holds():
    """Pages a process has written count in full, and go when it frees them."""
    import mmap

    before = _own_mb()
    block = mmap.mmap(-1, 200 * 2**20)  # a mapping of its own: closing it gives the pages back at once
    for at in range(0, len(block), 4096):
        block[at] = 1
    assert 190 <= _own_mb() - before <= 230
    block.close()
    assert _own_mb() - before < 40


def test_memory_that_is_not_resident_counts_too(ctx, monkeypatch):
    """macOS compresses what a worker has not touched for a while: its resident size falls to a few MB
    and the memory is still held. Every process reads 20 MB resident here, as then; the task that
    fills 900 MB is stopped all the same, and soon after it passes the limit."""
    import os

    import psutil

    from jig.audit import parallel

    real = psutil.Process.memory_info
    monkeypatch.setattr(psutil.Process, "memory_info", lambda self: real(self)._replace(rss=20 * 2**20))
    monkeypatch.setattr(parallel, "WORKER_FLOOR_MB", 100.0)
    limit = _own_mb() + 500.0
    monkeypatch.setattr(parallel, "MEMORY_CEILING_MB", limit)
    seen, held = [], parallel.footprint_mb

    def watched(proc):
        mb = held(proc)
        if proc.pid != os.getpid():  # the workers' (this process has what the tests before it left)
            seen.append(mb)
        return mb

    monkeypatch.setattr(parallel, "footprint_mb", watched)
    out = parallel.run_capped(ctx, "jig.audit.parallel.climb_task", [900, 10], cap_s=60.0)
    assert out[1] == 10 and isinstance(out[0], parallel.OverMemory)
    assert max(seen) < 800, "stopped long after it passed the limit"
