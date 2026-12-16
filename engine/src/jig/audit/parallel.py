"""Run independent exact-geometry tasks in worker processes.

Each worker loads the snapshot once (lazily, from its folder) and keeps its own shape cache. Tasks
and results are plain data. With workers=1, or a snapshot that is not a folder on disk (an
overlay), everything runs in this process."""

from __future__ import annotations

import multiprocessing as mp
import os

_WORKER_CTX = None


def _init(root: str, opt_dict: dict) -> None:
    global _WORKER_CTX
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    opt = Options(**opt_dict)
    opt.workers = 1
    _WORKER_CTX = Ctx(load(root), opt)


def _call(job):
    fn_path, task = job
    mod, name = fn_path.rsplit(".", 1)
    import importlib

    fn = getattr(importlib.import_module(mod), name)
    return fn(_WORKER_CTX, task)


def can_fork(ctx) -> bool:
    from jig.snapshot.loader import Snapshot

    return ctx.opt.workers > 1 and type(ctx.snap) is Snapshot


def run(ctx, fn_path: str, tasks: list, *, min_tasks: int = 8) -> list:
    """[fn(ctx, task) for task in tasks], in order, spread over ctx.opt.workers processes."""
    if not tasks:
        return []
    if not can_fork(ctx) or len(tasks) < min_tasks:
        mod, name = fn_path.rsplit(".", 1)
        import importlib

        fn = getattr(importlib.import_module(mod), name)
        return [fn(ctx, t) for t in tasks]
    import dataclasses

    opt = dataclasses.asdict(ctx.opt)
    n = min(ctx.opt.workers, len(tasks))
    pool = _pool(str(ctx.snap.root), opt, n)
    chunk = max(1, len(tasks) // (n * 4))
    return list(pool.imap(_call, [(fn_path, t) for t in tasks], chunksize=chunk))


_POOLS: dict = {}


def _pool(root: str, opt: dict, n: int):
    key = (root, repr(sorted(opt.items())), n)
    p = _POOLS.get(key)
    if p is None:
        for old in list(_POOLS.values()):
            old.terminate()
        _POOLS.clear()
        p = mp.get_context("spawn").Pool(n, initializer=_init, initargs=(root, opt))
        _POOLS[key] = p
    return p


def shutdown() -> None:
    for p in _POOLS.values():
        p.close()
        p.join()
    _POOLS.clear()


def default_workers() -> int:
    """Processes to use: the machine's cores, at most 6, and fewer on machines with little memory
    (each worker holds its own copy of the kernel and a shape cache, about 0.4 GB)."""
    n = os.cpu_count() or 1
    try:
        mem_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (ValueError, OSError, AttributeError):
        mem_gb = 8.0
    by_mem = max(1, int((min(mem_gb, 8.0) / 2 - 1.0) / 0.4))  # stay within half of an 8 GB machine
    return max(1, min(n, 6, by_mem))


# ---------------------------------------------------------------- task functions


def pair_task(ctx, task) -> dict:
    from jig.audit import geom

    a, b = task
    sa, sb = ctx.shape(a), ctx.shape(b)
    d = geom.distance(sa, sb)
    vol = 0.0
    if d.distance_mm <= 1e-7:
        vol, _ = geom.common(sa, sb)
    return {"distance_mm": d.distance_mm, "point_a": d.point_a.tolist(), "point_b": d.point_b.tolist(), "overlap_mm3": vol}


def map_pairs(ctx, pairs: list) -> list:
    return run(ctx, "jig.audit.parallel.pair_task", pairs)
