"""Run `jig` commands in this process, with the kernel loaded once and bounded warm caches.

Every command runs through the same argparse parser and handler the command line uses. Calls
run one at a time (OpenCascade is not safe to call from two threads at once); the server keeps
answering pings, listings and progress while a call runs, and later calls queue.

Warm state kept between calls, with its limits:
- part builds: one `jig.part.Cache` shared by every command that builds a part file
  (`build`, `measure`, `fusion-*`, and any later command that calls `jig.part.build`),
  at most `max_features` feature results (default 256). Each result holds the part's bodies
  after that feature, so this bounds memory by feature count, not bytes.
- robot snapshots: the last `max_snapshots` snapshots loaded through `jig.snapshot.loader.load`
  (default 2), reloaded when a file in the snapshot folder changes, and dropped and closed before
  `prepare` rewrites the folder (`loader.release`: Windows cannot replace a memory-mapped file). Each keeps its own exact-shape
  cache, bounded by the loader (256 shapes and 512 MB of geometry files read by default).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import threading
import time
import traceback
from collections import OrderedDict
from pathlib import Path
from typing import Any

from jig.core import JigError, round_floats
from jig.mcp.tools import ToolSpec

DEFAULT_MAX_FEATURES = 256
DEFAULT_MAX_SNAPSHOTS = 2


class _ArgparseExit(Exception):
    pass


class Engine:
    def __init__(self, parser: argparse.ArgumentParser | None = None, *,
                 max_features: int = DEFAULT_MAX_FEATURES, max_snapshots: int = DEFAULT_MAX_SNAPSHOTS):
        if parser is None:
            from jig.cli import _build_parser

            parser = _build_parser()
        self.parser = parser
        self.max_features = max_features
        self.max_snapshots = max_snapshots
        self.lock = threading.Lock()
        self.part_cache = None
        self.snapshots: OrderedDict[tuple, Any] = OrderedDict()
        self.snapshot_hits = 0
        self.snapshot_loads = 0
        self.calls = 0
        self.failed_calls = 0
        self.warm_s: float | None = None
        self._installed = False

    # ---------- warm state ----------

    def warm_up(self) -> float:
        """Load the kernel and do one tiny build, so OpenCascade's first-use cost is paid now."""
        with self.lock:
            t0 = time.perf_counter()
            self._install()
            from build123d import Box, fillet

            b = Box(10, 10, 10)
            fillet(b.edges(), 1).volume  # noqa: B018
            self.warm_s = time.perf_counter() - t0
            return self.warm_s

    def _install(self) -> None:
        """Give part builds a shared cache and snapshot loads an LRU, by wrapping the module calls."""
        if self._installed:
            return
        self._installed = True
        from jig import part
        from jig.part import builder

        self.part_cache = part.Cache(size=self.max_features)
        original_build = builder.build
        shared = self.part_cache

        def build(source, overrides=None, cache=None):
            return original_build(source, overrides, cache if cache is not None else shared)

        build.__doc__ = original_build.__doc__
        build.__wrapped__ = original_build
        part.build = build
        builder.build = build

        try:
            from jig.snapshot import loader
        except ImportError:  # snapshot module absent: nothing to keep warm
            return
        original_load = loader.load
        engine = self

        def load(path, **kw):
            p = Path(path).resolve()
            key = (str(p), tuple(sorted(kw.items())), _folder_stamp(p))
            snap = engine.snapshots.get(key)
            if snap is not None and getattr(snap, "closed", False):  # closed since (a writer released it)
                del engine.snapshots[key]
                snap = None
            if snap is not None:
                engine.snapshots.move_to_end(key)
                engine.snapshot_hits += 1
                return snap
            snap = original_load(path, **kw)
            engine.snapshot_loads += 1
            for k in [k for k in engine.snapshots if k[0] == key[0]]:
                del engine.snapshots[k]  # an older version of the same folder
            engine.snapshots[key] = snap
            while len(engine.snapshots) > engine.max_snapshots:
                engine.snapshots.popitem(last=False)
            return snap

        load.__doc__ = original_load.__doc__
        load.__wrapped__ = original_load
        loader.load = load

        def drop(folder: str) -> None:  # a writer (prepare) is about to replace this folder's files
            for k in [k for k in engine.snapshots if k[0] == folder]:
                del engine.snapshots[k]

        loader.on_release(drop)

    def status(self) -> dict:
        c = self.part_cache
        return {
            "ok": True,
            "cwd": os.getcwd(),
            "warm_up_s": self.warm_s,
            "calls": self.calls,
            "failed_calls": self.failed_calls,
            "part_cache": {"feature_results": len(c.data) if c else 0, "limit": self.max_features,
                           "hits": c.hits if c else 0, "misses": c.misses if c else 0},
            "snapshots": {"loaded": [k[0] for k in self.snapshots], "limit": self.max_snapshots,
                          "hits": self.snapshot_hits, "loads": self.snapshot_loads},
            "peak_memory_mb": _peak_rss_mb(),
        }

    # ---------- calls ----------

    def call(self, spec: ToolSpec, arguments: dict | None) -> tuple[dict, bool]:
        """Run one command. Returns (rounded result dict, is_error). Never raises."""
        with self.lock:
            self.calls += 1
            self._install()
            try:
                argv = spec.argv(arguments)
                args = self._parse(argv)
                func = getattr(args, "func", None)
                if func is None:
                    raise JigError("bad_arguments", f"'{spec.command}' needs a sub-command")
                # stdout carries the MCP protocol: nothing a command prints may reach it
                with contextlib.redirect_stdout(io.StringIO()):
                    result = func(args)
                if result is None:
                    result = {"ok": True}
                elif not isinstance(result, dict):
                    result = {"ok": True, "result": result}
                return round_floats(result), False
            except JigError as err:
                self.failed_calls += 1
                return round_floats(err.to_dict()), True
            except SystemExit as err:
                if isinstance(getattr(err, "result", None), dict):  # ran, and the result is a failure (`jig check`)
                    return round_floats(err.result), False
                self.failed_calls += 1
                return {"ok": False, "error": {"code": "internal_error", "message": f"exit {err.code}", "command": spec.command}}, True
            except Exception as err:  # noqa: BLE001  one failed call never takes the server down
                self.failed_calls += 1
                tb = traceback.extract_tb(err.__traceback__)
                where = f"{Path(tb[-1].filename).name}:{tb[-1].lineno}" if tb else None
                return {"ok": False, "error": {
                    "code": "internal_error",
                    "message": f"{type(err).__name__}: {err}".strip(),
                    "command": spec.command, "where": where}}, True

    def _parse(self, argv: list[str]) -> argparse.Namespace:
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                return self.parser.parse_args(argv)
        except SystemExit:
            lines = [ln for ln in err.getvalue().strip().splitlines() if ln.strip()]
            msg = lines[-1] if lines else "could not read the arguments"
            msg = msg.split("error: ", 1)[-1]
            raise JigError("bad_arguments", msg, argv=argv) from None


def _folder_stamp(p: Path) -> tuple:
    """Changes when a file directly inside the folder is added, removed or rewritten."""
    try:
        return tuple(sorted((e.name, e.stat().st_mtime_ns, e.stat().st_size)
                            for e in os.scandir(p) if e.is_file()))
    except OSError:
        return ()


def _peak_rss_mb() -> float | None:
    try:
        import resource
        import sys

        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return r / 1e6 if sys.platform == "darwin" else r / 1e3
    except ImportError:  # Windows has no resource module
        return None
