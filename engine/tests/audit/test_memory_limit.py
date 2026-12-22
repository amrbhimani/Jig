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
    """Pages a process has written for itself count in full, and go when it frees them."""
    import sys

    before = _own_mb()
    if sys.platform == "win32":  # from the heap, as arrays and the geometry kernel are: a large block goes back at once
        import numpy as np

        block = np.ones(200 * 2**20, dtype=np.uint8)
    else:  # a private mapping: macOS keeps large heap blocks for reuse, so freeing one would not show
        import mmap

        block = mmap.mmap(-1, 200 * 2**20, flags=mmap.MAP_PRIVATE | mmap.MAP_ANON)
        for at in range(0, len(block), 4096):
            block[at] = 1
    assert 190 <= _own_mb() - before <= 230
    if sys.platform != "win32":
        block.close()
    del block
    assert _own_mb() - before < 40


def test_the_kernel_takes_its_memory_from_the_heap():
    """Windows counts private bytes, which leave out memory mapped as shared. The geometry kernel can be built to
    map its memory that way; this build must not, or the limit would not see it."""
    from OCP.Standard import Standard

    assert Standard.GetAllocatorType_s() == Standard.AllocatorType_e.NATIVE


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


STATUS = """Name:\tpython3
VmPeak:\t  900000 kB
VmRSS:\t  400000 kB
RssAnon:\t  102400 kB
RssFile:\t  297600 kB
RssShmem:\t       0 kB
VmSwap:\t  204800 kB
Threads:\t4
"""


def test_linux_counts_a_process_s_own_pages_and_swap():
    from jig.audit import parallel

    assert parallel._held_linux(STATUS) == pytest.approx(100.0 + 200.0)  # not the 290 MB of library files
    old = "\n".join(x for x in STATUS.splitlines() if not x.startswith("Rss"))  # a kernel that does not tell them apart
    assert parallel._held_linux(old) == pytest.approx(400000 / 1024 + 200.0)
    assert parallel._held_linux("Name:\tzombie\nState:\tZ (zombie)\n") is None


def test_falling_back_to_the_resident_size_is_said(monkeypatch, caplog, bench_dir):
    import sys

    import psutil

    from jig import audit
    from jig.audit import parallel

    if sys.platform == "win32":
        pytest.skip("private bytes always there")
    monkeypatch.setattr(parallel, "MEMORY_COUNT", {"how": "footprint"})
    for f in ("_footprint_mac", "_footprint_linux"):
        monkeypatch.setattr(parallel, f, lambda pid: None)
    me = psutil.Process()
    with caplog.at_level("WARNING", logger="jig.audit"):
        assert parallel.footprint_mb(me) > 10 and parallel.footprint_mb(me) > 10
    assert len([r for r in caplog.records if "compressed or swapped out is not counted" in r.getMessage()]) == 1
    run = audit.run(bench_dir / "snapshot", checks=["rules"], workers=1).checked["run"]
    assert run["memory"]["how"] == "resident size" and "not counted" in run["memory"]["why"]


def test_what_became_of_the_workers_is_counted(ctx, monkeypatch, capsys):
    """And what a fresh worker holds, printed: on Windows private bytes can include memory never touched."""
    import psutil

    from jig.audit import parallel

    seen, held = [], parallel.footprint_mb

    def watched(proc):
        mb = held(proc)
        if proc.pid != psutil.Process().pid:
            try:
                seen.append((mb, proc.memory_info().rss / 2**20))
            except psutil.Error:
                pass
        return mb

    monkeypatch.setattr(parallel, "footprint_mb", watched)
    parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [1.0, 1.0], cap_s=30.0)
    assert ctx.worker_events == {"started": 2}
    with capsys.disabled():
        print(f"\nMEMORY a fresh worker holds {max(seen)[0]:.0f} MB, {max(seen)[1]:.0f} MB resident")
    assert 0 < max(seen)[0] < parallel.WORKER_FLOOR_MB
    monkeypatch.setattr(parallel, "MEMORY_CEILING_MB", _own_mb() + 500.0)
    monkeypatch.setattr(parallel, "WORKER_FLOOR_MB", 100.0)
    ctx.worker_events.clear()
    parallel.run_capped(ctx, "jig.audit.parallel.climb_task", [900, 10], cap_s=60.0)
    e = ctx.worker_events
    assert e["stopped_for_memory"] == 2 and e["run_again_alone"] == 1 and e["over_memory"] == 1
