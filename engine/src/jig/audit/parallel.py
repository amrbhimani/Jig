"""Run independent exact-geometry tasks in worker processes.

Each worker loads the snapshot once (lazily, from its folder) and keeps its own shape cache. Tasks
and results are plain data. With workers=1, or a snapshot that is not a folder on disk (an
overlay), everything runs in this process."""

from __future__ import annotations

import ctypes
import importlib
import logging
import multiprocessing as mp
import os
import sys
import time
import traceback
from collections import deque
from multiprocessing.connection import wait

_WORKER_CTX = None
log = logging.getLogger("jig.audit")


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
    return _safe(getattr(importlib.import_module(mod), name), _WORKER_CTX, task)


def _safe(fn, ctx, task):
    """fn(ctx, task), or a TaskError if it raises: an error in one task costs that task. JIG_DEBUG=1 raises."""
    from jig.errors import debug

    t0 = time.perf_counter()
    try:
        return fn(ctx, task)
    except Exception as err:
        if debug():
            raise
        r = TaskError(time.perf_counter() - t0, err)
    if r.error == "MemoryError":
        drop_caches(ctx)
    return r


def can_fork(ctx) -> bool:
    from jig.snapshot.loader import Snapshot

    return ctx.opt.workers > 1 and type(ctx.snap) is Snapshot


def run(ctx, fn_path: str, tasks: list, *, min_tasks: int = 8) -> list:
    """[fn(ctx, task) for task in tasks], in order, spread over ctx.opt.workers processes."""
    if not tasks:
        return []
    if not can_fork(ctx) or len(tasks) < min_tasks:
        mod, name = fn_path.rsplit(".", 1)
        fn = getattr(importlib.import_module(mod), name)
        return _noted(ctx, fn_path, tasks, [_safe(fn, ctx, t) for t in tasks])
    import dataclasses

    opt = dataclasses.asdict(ctx.opt)
    n = min(ctx.opt.workers, len(tasks))
    pool = _pool(str(ctx.snap.root), opt, n)
    chunk = max(1, len(tasks) // (n * 4))
    return _noted(ctx, fn_path, tasks, list(pool.imap(_call, [(fn_path, t) for t in tasks], chunksize=chunk)))


def _noted(ctx, fn_path: str, tasks: list, results: list) -> list:
    """The results, with the errors among them kept in ctx.task_errors for the report."""
    errors = [(t, r) for t, r in zip(tasks, results) if isinstance(r, TaskError)]
    if errors:
        ctx.task_errors.append((fn_path.rsplit(".", 1)[1].removesuffix("_task"), len(tasks), errors))
    return results


class NotRun:
    """The result of a task never started because the run's CPU budget was spent, or not finished
    when the audit's deadline came (deadline=True)."""

    def __init__(self, deadline: bool = False) -> None:
        self.deadline = deadline

    def __repr__(self) -> str:
        return "NotRun(deadline)" if self.deadline else "NotRun()"


class TimedOut:
    """The result of a task that ran past its time cap (its worker was stopped)."""

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds

    @property
    def why(self) -> str:
        return f"ran past its {self.seconds:.0f} s limit"

    def __repr__(self) -> str:
        return f"TimedOut({self.seconds:.0f} s)"


class OverMemory(TimedOut):
    """The result of a task that needed more than the memory budget even running alone."""

    @property
    def why(self) -> str:
        return f"needed more than the audit's {MEMORY_CEILING_MB / 1000:g} GB of memory, even run alone"

    def __repr__(self) -> str:
        return f"OverMemory(after {self.seconds:.0f} s)"


class WorkerLost(TimedOut):
    """The result of a task whose worker process ended before it did: killed from outside (by the system
    for memory, or by the user) or crashed. Not measured, like a task cut off, but for its own reason."""

    def __init__(self, seconds: float, code: int | None) -> None:
        super().__init__(seconds)
        self.code = code  # the process's exit code; -9 when signal 9 killed it

    @property
    def why(self) -> str:
        how = "" if self.code is None else f" (signal {-self.code})" if self.code < 0 else f" (exit code {self.code})"
        return f"did not finish: its worker process ended unexpectedly{how}"

    def __repr__(self) -> str:
        return f"WorkerLost(code {self.code}, after {self.seconds:.0f} s)"


class TaskError(TimedOut):
    """The result of a task that raised an error: a bug in Jig, or a kernel failure nobody caught. Not
    measured, like a task cut off; counted apart in the report (jig.audit.task_errors)."""

    def __init__(self, seconds: float, err: BaseException) -> None:
        super().__init__(seconds)
        self.error = type(err).__name__
        self.message = " ".join(str(err).split())[:200]
        self.trace = "".join(traceback.format_exception(err))[-4000:]
        frames = traceback.extract_tb(err.__traceback__)
        ours = [f for f in frames if "jig" in os.path.normpath(f.filename).split(os.sep)[-4:-1]] or frames
        self.at = f"{os.path.basename(ours[-1].filename)}:{ours[-1].lineno}" if ours else "?"

    @property
    def why(self) -> str:
        return f"was stopped by an internal error in Jig ({self.error} at {self.at})"

    def __repr__(self) -> str:
        return f"TaskError({self.error} at {self.at})"


_PENDING = object()  # a task without a result yet (None can be a result)
SWEEP_CAP_FACTOR = 10.0  # a motion sweep or combined search may use this many times exact_cap_s of CPU


def sweep_cap(ctx) -> float | None:
    """CPU limit of one motion sweep or combined search (None: no limit)."""
    c = ctx.opt.exact_cap_s
    return None if c is None else SWEEP_CAP_FACTOR * c


def sweep_budget(ctx) -> float | None:
    """CPU all motion sweeps (or all combined searches) may use between them. With a deadline and workers the default
    is no limit: it ended the motion check of a real robot with 500 s of the deadline to go."""
    from jig.audit.context import Options

    b = ctx.opt.motion_budget_s
    if b is None or (b == Options.motion_budget_s and getattr(ctx, "stop_at", None) is not None and can_fork(ctx)):
        return None
    return b * max(1, ctx.opt.workers)


WALL_BACKSTOP = 10.0  # a task is stopped after this many times its cap in wall time, whatever its CPU time
MEMORY_BUDGET_MB = 3500.0  # all capped workers and this process together (spec: under 4 GB)
MEMORY_CEILING_MB = 3500.0  # the same total while tasks run: past it the largest worker is stopped
WORKER_FLOOR_MB = 500.0  # each worker's share is at least this; fewer workers if the budget is short
POLL_S = 0.5
FAILED_STARTS = 3  # this many workers in a row that end before they are ready: no more are started
CPU_TICK_S = 0.02  # another process's CPU time is only known to about this (Linux counts in 10 ms ticks)
MEMORY_POLL_S = 0.1  # while tasks run, their memory is looked at this often: one can grow by over 1 GB a second


def _cpu_s(proc) -> float:
    t = proc.cpu_times()
    return t.user + t.system


class _RusageV2(ctypes.Structure):
    """macOS struct rusage_info_v2 (sys/resource.h); ri_phys_footprint is what Activity Monitor shows."""

    _fields_ = [("ri_uuid", ctypes.c_uint8 * 16)] + [(n, ctypes.c_uint64) for n in (
        "ri_user_time", "ri_system_time", "ri_pkg_idle_wkups", "ri_interrupt_wkups", "ri_pageins", "ri_wired_size",
        "ri_resident_size", "ri_phys_footprint", "ri_proc_start_abstime", "ri_proc_exit_abstime", "ri_child_user_time",
        "ri_child_system_time", "ri_child_pkg_idle_wkups", "ri_child_interrupt_wkups", "ri_child_pageins",
        "ri_child_elapsed_abstime", "ri_diskio_bytesread", "ri_diskio_byteswritten")]


_LIBPROC = None


def _footprint_mac(pid: int) -> float | None:
    global _LIBPROC
    try:
        if _LIBPROC is None:
            _LIBPROC = ctypes.CDLL("/usr/lib/libproc.dylib")
        r = _RusageV2()
        return r.ri_phys_footprint / 2**20 if _LIBPROC.proc_pid_rusage(pid, 2, ctypes.byref(r)) == 0 else None
    except (OSError, AttributeError):
        return None


def _held_linux(status: str) -> float | None:
    """MB a process holds, from the text of its /proc/PID/status: its own pages in RAM and what is swapped
    out. Not the files it maps (libraries, shared by every worker), unless the kernel does not tell them apart."""
    kb = {}
    for ln in status.splitlines():
        k, _, v = ln.partition(":")
        if k in ("VmRSS", "RssAnon", "RssShmem", "VmSwap") and v.split() and v.split()[0].isdigit():
            kb[k] = int(v.split()[0])
    if "RssAnon" in kb:
        return (kb["RssAnon"] + kb.get("RssShmem", 0) + kb.get("VmSwap", 0)) / 1024
    return (kb["VmRSS"] + kb.get("VmSwap", 0)) / 1024 if "VmRSS" in kb else None


def _footprint_linux(pid: int) -> float | None:
    try:
        with open(f"/proc/{pid}/status", encoding="ascii", errors="replace") as f:
            return _held_linux(f.read())
    except OSError:
        return None


MEMORY_COUNT = {"how": "footprint"}  # what footprint_mb goes by in this process; "why" when it had to fall back


def footprint_mb(proc) -> float:
    """The memory a process (psutil.Process) holds, wherever the system keeps it: in RAM, compressed or
    swapped out. Its resident size leaves the last two out: on a real robot a worker held 13 GB of which
    19 MB was resident, so a limit on that never saw it. 0 for a process that has ended. Where the system
    does not say, the resident size, with a warning once and in the report (checked.run.memory)."""
    import psutil

    if sys.platform != "win32":
        held = _footprint_mac(proc.pid) if sys.platform == "darwin" else _footprint_linux(proc.pid)
        if held is not None:
            return held
    try:
        m = proc.memory_info()
    except psutil.Error:
        return 0.0
    private = getattr(m, "private", None)  # Windows: private bytes, in RAM or not
    if private is None:
        try:
            gone = proc.status() == psutil.STATUS_ZOMBIE
        except psutil.Error:
            gone = True
        if not gone and "why" not in MEMORY_COUNT:
            MEMORY_COUNT.update(how="resident size", why="the system did not give the process's footprint: memory that is compressed or swapped out is not counted")
            log.warning("memory limit: %s", MEMORY_COUNT["why"])
    return (m.rss if private is None else private) / 2**20


EVENTS = ("started", "retired_for_memory", "stopped_for_memory", "run_again_alone", "over_memory", "stopped_at_limit", "lost")


def why_not(r) -> str | None:
    """Why a task has no result, to put after "it" ("was stopped by ..."), or None when it has one."""
    if isinstance(r, TimedOut):
        return r.why
    if isinstance(r, NotRun):
        return "was not started before the deadline" if r.deadline else "was not started: the time budget was spent"
    return None


def _count(ctx, what: str, n: int = 1) -> None:
    ctx.worker_events[what] = ctx.worker_events.get(what, 0) + n


def run_capped(ctx, fn_path: str, tasks: list, cap_s: float | None, *, min_tasks: int = 2, progress=None,
               budget_cpu_s: float | None = None) -> list:
    """Like run(), but a task that has used cap_s seconds of CPU is stopped: its worker process is
    killed and replaced, and its result is TimedOut. A worker past its share of MEMORY_BUDGET_MB
    after a task drops its caches, and is replaced if that does not bring it under. If the workers
    and this process pass MEMORY_CEILING_MB while tasks run, the largest worker is stopped and its task
    runs again at the end with nothing beside it; one that does not fit even so is OverMemory (a
    TimedOut). A worker that ends unexpectedly costs the task it had (WorkerLost, a TimedOut) and is
    replaced; if workers cannot start at all, every task left is WorkerLost. A task that raises is a
    TaskError (a TimedOut) and the others go on (JIG_DEBUG=1 raises instead). CPU time, not wall time, so that a busy or
    swapping machine does not stop tasks that would finish (a task is stopped after
    WALL_BACKSTOP x cap_s of wall time all the same). OpenCascade cannot be interrupted from Python,
    so the cap needs worker processes: in this process (workers=1 or an overlay snapshot) every
    task runs to its end. A result counts only if its task stayed within cap_s of CPU, however fast
    it finished: one past it is TimedOut even if it ended before the next check. However few tasks there are, they
    get a worker: a single boolean can take longer than all the rest of an audit. Only without a cap and without
    a deadline do fewer than min_tasks tasks run here.
    The CPU of a task that ended is measured by its worker, around the task alone: not its start-up
    or imports, and not in the clock ticks other processes' times come in.
    So whether a result is cut off depends on the work, not on how soon this process looked.
    progress(done, total) is called as tasks end. Once the tasks have used budget_cpu_s of CPU
    between them, no further task is started: the rest are NotRun (tasks in order; put the cheap ones first).
    At ctx.stop_at (the end of this stage's share of the audit's deadline) no further task is started
    and the ones running in workers are stopped: all NotRun(deadline=True). A task running in this
    process cannot be stopped, so there the run ends at the next task."""
    if not tasks:
        return []
    stop_at = getattr(ctx, "stop_at", None)
    if stop_at is not None:
        if time.perf_counter() >= stop_at:
            return [NotRun(deadline=True) for _ in tasks]
        if cap_s is None and can_fork(ctx):
            cap_s = float("inf")  # workers all the same: only they can be stopped at the deadline
    if cap_s is None or not can_fork(ctx):
        if budget_cpu_s is None and stop_at is None:
            return run(ctx, fn_path, tasks, min_tasks=min_tasks if cap_s is None else len(tasks) + 1)
        mod, name = fn_path.rsplit(".", 1)
        fn = getattr(importlib.import_module(mod), name)
        out, t0 = [], time.process_time()
        for t in tasks:
            if stop_at is not None and time.perf_counter() >= stop_at:
                out.append(NotRun(deadline=True))
                continue
            if out and budget_cpu_s is not None and time.process_time() - t0 >= budget_cpu_s:
                out.append(NotRun())
                continue
            out.append(_safe(fn, ctx, t))
        return _noted(ctx, fn_path, tasks, out)
    import dataclasses

    import psutil

    _close_pools()  # their workers would hold memory alongside these
    opt = dataclasses.asdict(ctx.opt)
    root = str(ctx.snap.root)
    me = psutil.Process()
    own_mb = footprint_mb(me)
    if own_mb > MEMORY_BUDGET_MB / 4:  # what this process keeps is not at hand for the workers
        drop_caches(ctx)
        own_mb = footprint_mb(me)
    n = max(1, min(ctx.opt.workers, len(tasks), int((MEMORY_BUDGET_MB - own_mb) // WORKER_FLOOR_MB)))
    limit_mb = max(WORKER_FLOOR_MB, (MEMORY_BUDGET_MB - own_mb) / n)
    if len(tasks) >= 20:
        log.info("%s: %d tasks for %d workers (this process holds %.0f MB)", fn_path.rsplit(".", 1)[1], len(tasks), n, own_mb)
    mpc = mp.get_context("spawn")
    results: list = [_PENDING] * len(tasks)
    todo = deque(range(len(tasks)))
    alone: deque = deque()  # tasks stopped for memory: run one at a time once the others are done
    solo = False
    workers: list[dict] = []

    def start():
        here, there = mpc.Pipe()
        p = mpc.Process(target=_serve, args=(there, root, opt, limit_mb), daemon=True)
        p.start()
        there.close()
        w = {"proc": p, "ps": psutil.Process(p.pid), "conn": here, "task": None, "since": 0.0, "cpu0": 0.0, "ready": False}
        workers.append(w)
        _count(ctx, "started")
        return w

    def stop(w):
        w["proc"].kill()
        w["proc"].join()
        w["conn"].close()

    def ended(w) -> bool:
        """Whether a worker was killed or crashed (exit code 0: it retired, its result is on the way)."""
        if w["proc"].exitcode is None:
            try:
                w["ps"].cpu_times()
            except psutil.Error:  # on its way out: its exit code comes in a moment
                w["proc"].join(timeout=2)
        return bool(w["proc"].exitcode)

    def lose(w):
        """Take out a worker whose process has ended by itself; its task is lost, the others go on."""
        nonlocal left, failed_starts
        w["proc"].join(timeout=2)
        _count(ctx, "lost")
        code = w["proc"].exitcode
        workers.remove(w)
        w["conn"].close()
        if not w["ready"]:
            failed_starts += 1
        if w["task"] is not None:
            results[w["task"]] = WorkerLost(time.perf_counter() - w["since"], code)
            left -= 1
            if progress:
                progress(len(tasks) - left, len(tasks))
        log.warning("an audit worker ended unexpectedly (exit code %s)%s", code, "; its task was not measured" if w["task"] is not None else "")
        if failed_starts < FAILED_STARTS:
            if todo:
                start()
        elif not workers:
            while todo or alone:
                results[(todo or alone).popleft()] = WorkerLost(0.0, code)
                left -= 1

    import signal
    import threading

    old_term = None
    if threading.current_thread() is threading.main_thread():
        def on_term(signum, frame):
            raise SystemExit(128 + signum)  # so that the workers below are stopped too

        old_term = signal.signal(signal.SIGTERM, on_term)
    for _ in range(n):
        start()
    left = len(tasks)
    spent = 0.0  # CPU of the tasks ended so far
    finished = False
    failed_starts = 0
    try:
        while left:
            if stop_at is not None and time.perf_counter() >= stop_at:
                results = [NotRun(deadline=True) if r is _PENDING else r for r in results]
                break  # not finished: the workers are stopped below, whatever they are doing
            if budget_cpu_s is not None and spent >= budget_cpu_s:
                while todo or alone:
                    results[(todo or alone).popleft()] = NotRun()
                    left -= 1
                if not left:
                    break
            if alone and not todo and all(w["task"] is None for w in workers):
                solo = True
                for w in workers:  # a fresh worker for each
                    stop(w)
                workers.clear()
                start()
                _count(ctx, "run_again_alone")
                todo.append(alone.popleft())
            for w in workers[:]:
                if w["ready"] and w["task"] is None and todo:
                    i = todo.popleft()
                    try:
                        w["since"], w["cpu0"] = time.perf_counter(), _cpu_s(w["ps"])
                        w["conn"].send((fn_path, tasks[i]))
                    except (psutil.Error, OSError):  # it ended while it had nothing to do
                        todo.appendleft(i)
                        lose(w)
                        continue
                    w["task"] = i
            busy = any(w["task"] is not None for w in workers)
            ready = wait([w["conn"] for w in workers], timeout=min(POLL_S, MEMORY_POLL_S) if busy else POLL_S if stop_at is not None else None)
            for conn in ready:
                w = next(x for x in workers if x["conn"] is conn)
                try:
                    kind, value, used = conn.recv()  # used: the task's own CPU, measured by the worker
                except (EOFError, OSError):
                    lose(w)
                    continue
                if kind == "ready":
                    w["ready"] = True
                    failed_starts = 0
                elif kind == "error":
                    raise RuntimeError(f"audit worker task failed:\n{value}")
                else:
                    spent += used
                    # past the cap but ended before the check below saw it: cut off all the same
                    results[w["task"]] = TimedOut(used) if used >= cap_s and not isinstance(value, TaskError) else value
                    w["task"] = None
                    left -= 1
                    if progress:
                        progress(len(tasks) - left, len(tasks))
                    if kind == "done_retire":  # past its memory share even with its caches dropped
                        _count(ctx, "retired_for_memory")
                        stop(w)  # its result is here: no waiting for it to end by itself, the others are watched meanwhile
                        workers.remove(w)
                        if todo:
                            start()
            for w in workers[:]:
                if w["task"] is not None and not w["conn"].poll() and ended(w):  # a waiting result is read first
                    lose(w)
            now = time.perf_counter()
            for w in list(workers):
                if w["task"] is None or w["conn"].poll():  # its result is waiting: judged by that
                    continue
                try:
                    used = _cpu_s(w["ps"]) - w["cpu0"]
                except psutil.Error:  # the worker is gone: the next pass reads its result or its end
                    continue
                if used >= cap_s + CPU_TICK_S or now - w["since"] >= WALL_BACKSTOP * cap_s:
                    if ended(w):  # not past its limit: it died while it was looked at
                        lose(w)
                        continue
                    results[w["task"]] = TimedOut(used)
                    _count(ctx, "stopped_at_limit")
                    spent += used
                    left -= 1
                    if progress:
                        progress(len(tasks) - left, len(tasks))
                    w["proc"].kill()
                    w["proc"].join()
                    w["conn"].close()
                    workers.remove(w)
                    if todo:
                        start()
            total = footprint_mb(me) + sum(footprint_mb(w["ps"]) for w in workers)
            if total > max(MEMORY_CEILING_MB, own_mb + WORKER_FLOOR_MB):
                w = max(workers, key=lambda w: (w["task"] is not None, footprint_mb(w["ps"])), default=None)
                if w is not None and w["task"] is not None:
                    try:
                        used = _cpu_s(w["ps"]) - w["cpu0"]
                    except psutil.Error:
                        used = 0.0
                    spent += used
                    log.info("%.0f MB in use, over the %.0f MB limit: stopped a task at %.0f MB%s", total, MEMORY_CEILING_MB,
                             footprint_mb(w["ps"]), "" if solo else ", to run again alone")
                    if solo:
                        results[w["task"]] = OverMemory(used)
                        _count(ctx, "over_memory")
                        left -= 1
                        if progress:
                            progress(len(tasks) - left, len(tasks))
                    else:
                        alone.append(w["task"])
                    _count(ctx, "stopped_for_memory")
                    stop(w)
                    workers.remove(w)
                    if todo:
                        start()
        finished = all(w["task"] is None for w in workers)  # false when the deadline came: they are stopped at once
    finally:
        if old_term is not None:
            signal.signal(signal.SIGTERM, old_term)
        for w in workers:
            if not finished:
                w["proc"].kill()
                continue
            try:
                w["conn"].send(None)
            except (BrokenPipeError, OSError):
                pass
        for w in workers:
            w["proc"].join(timeout=5)
            if w["proc"].is_alive():
                w["proc"].kill()
    return _noted(ctx, fn_path, tasks, results)


def _serve(conn, root: str, opt_dict: dict, limit_mb: float | None = None) -> None:
    _init(root, opt_dict)
    from jig.audit import contact, geom, sweep, trimesh  # noqa: F401 - loaded before any task is timed

    conn.send(("ready", None, 0.0))
    me = None
    if limit_mb:
        import psutil

        me = psutil.Process()
        start_mb = footprint_mb(me)  # a fresh worker: never retire below 1.25 x this
    while True:
        job = conn.recv()
        if job is None:
            return
        try:
            importlib.import_module(job[0].rsplit(".", 1)[0])
            t0 = time.process_time()
            result = _call(job)
            used = time.process_time() - t0
        except Exception:  # noqa: BLE001 - only with JIG_DEBUG=1: reported to the parent, which raises it
            conn.send(("error", traceback.format_exc(), 0.0))
            continue
        retire = False
        if me is not None and footprint_mb(me) > limit_mb:
            drop_caches(_WORKER_CTX)
            retire = footprint_mb(me) > max(limit_mb, 1.25 * start_mb)  # the kernel kept it
        conn.send(("done_retire" if retire else "done", result, used))
        if retire:
            return


def drop_caches(ctx) -> None:
    """Free the geometry a worker keeps between tasks (shapes, meshes in chunks, faces, fine
    meshes); later tasks load what they need again."""
    import gc

    from jig.audit import contact

    ctx._local.clear()
    ctx._last_overlap = (None, None)
    contact.clear_caches()
    cache = getattr(ctx.snap, "cache", None)
    if cache is not None and hasattr(cache, "clear"):
        cache.clear()
    gc.collect()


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


def _close_pools() -> None:
    for p in _POOLS.values():
        p.terminate()
    _POOLS.clear()


def shutdown() -> None:
    for p in _POOLS.values():
        p.close()
        p.join()
    _POOLS.clear()


def default_workers() -> int:
    """Processes to use: the machine's cores, at most 6, and fewer on machines with little memory
    (each worker holds its own copy of the kernel and a shape cache, about 0.4 GB). The environment
    variable JIG_WORKERS, if set to a whole number, caps it (for a shared machine)."""
    n = os.cpu_count() or 1
    cap = os.environ.get("JIG_WORKERS", "").strip()
    if cap.isdigit() and int(cap) >= 1:
        n = min(n, int(cap))
    try:
        mem_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (ValueError, OSError, AttributeError):
        mem_gb = 8.0
    by_mem = max(1, int((min(mem_gb, 8.0) / 2 - 1.0) / 0.4))  # stay within half of an 8 GB machine
    return max(1, min(n, 6, by_mem))


# ---------------------------------------------------------------- task functions


def pair_task(ctx, task) -> dict:
    from jig.audit import geom, shared

    a, b = task
    d = geom.distance(ctx.shape(a), ctx.shape(b))
    vol = shared.overlap(ctx, a, b).volume_mm3 if d.distance_mm <= 1e-7 else 0.0
    return {"distance_mm": d.distance_mm, "point_a": d.point_a.tolist(), "point_b": d.point_b.tolist(), "overlap_mm3": vol}


_HELD: list = []


def hold_task(ctx, mb) -> int:
    """Keep mb megabytes for the rest of the worker's life, as a cache that cannot be dropped would
    (for tests of the memory budget)."""
    _HELD.append(bytearray(int(mb) * 2**20))
    _HELD[-1][:: 4096] = b"x" * len(_HELD[-1][:: 4096])  # touch every page
    return int(mb)


def fill_task(ctx, mb) -> int:
    """Hold mb megabytes for two seconds, then let them go (for tests of the memory limit)."""
    block = bytearray(int(mb) * 2**20)
    block[:: 4096] = b"x" * len(block[:: 4096])
    time.sleep(2.0)
    return int(mb)


def fail_task(ctx, what) -> int:
    """Raise the kind of error named, or return the number given (for tests of errors in a task)."""
    if isinstance(what, str):
        raise {"value": ValueError, "memory": MemoryError, "zero": ZeroDivisionError}[what]("asked to fail")
    return what


def end_task(ctx, code) -> int:
    """End this process with an exit code, or by a signal (code below 0); 0: return (for tests of lost workers)."""
    if code < 0:
        os.kill(os.getpid(), -code)
        time.sleep(30)
    if code > 0:
        os._exit(code)
    return code


def climb_task(ctx, mb) -> int:
    """Take mb megabytes of compressible data 50 at a time, about 500 a second (for tests of the memory limit)."""
    held = []
    for _ in range(int(mb) // 50):
        held.append(bytearray(50 * 2**20))
        held[-1][:: 4096] = b"x" * len(held[-1][:: 4096])
        time.sleep(0.1)
    return int(mb)


def spin_task(ctx, seconds) -> float:
    """Keep a CPU busy for this long and return the seconds (for tests of run_capped)."""
    end = time.process_time() + seconds
    while time.process_time() < end:
        pass
    return seconds


def map_pairs(ctx, pairs: list) -> list:
    return run(ctx, "jig.audit.parallel.pair_task", pairs)
