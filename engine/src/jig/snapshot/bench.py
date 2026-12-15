"""Measure a snapshot against the spec section 10 targets: load time, size on disk, peak memory
with every exact shape loaded, and read times of STEP versus BREP (text and binary).

Each measurement runs in a fresh Python process so its peak memory (ru_maxrss) is its own.
Used by `jig snapshot bench` and docs/decisions/004-snapshot-geometry.md."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from jig.core import JigError
from jig.snapshot import store

TARGET_LOAD_S = 10.0  # spec section 10, "Snapshot load"
TARGET_WHOLE_ROBOT_BYTES = 2 * 1024**3  # spec 6.1 G9, "the whole robot in under 2 GB"
TARGET_PROCESS_PEAK_BYTES = 4 * 1024**3  # spec section 10, whole process


def _peak_rss_bytes() -> int:
    import resource

    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(r if sys.platform == "darwin" else r * 1024)  # bytes on macOS, KiB on Linux


def _child(mode: str, root: str, extra: str | None) -> dict:
    """One measurement, run in its own process."""
    t0 = time.perf_counter()
    if mode == "baseline":
        import build123d

        return {"import_s": time.perf_counter() - t0, "peak_rss_bytes": _peak_rss_bytes()}
    if mode == "load":
        from jig.snapshot.loader import load

        snap = load(root)
        t_load = time.perf_counter() - t0
        t1 = time.perf_counter()
        n = sum(1 for _ in snap.iter_occurrences())
        snap.bvh()
        t_bvh = time.perf_counter() - t1
        t2 = time.perf_counter()
        pairs = snap.candidate_pairs(0.0)
        t_pairs = time.perf_counter() - t2
        return {
            "load_s": t_load,
            "occurrences": n,
            "bvh_s": t_bvh,
            "candidate_pairs": len(pairs),
            "candidate_pairs_s": t_pairs,
            "peak_rss_bytes": _peak_rss_bytes(),
        }
    if mode == "whole":
        from jig.snapshot.loader import load

        snap = load(root, cache_shapes=1_000_000, cache_bytes=1 << 62, exact_source=extra or "brep")
        t_load = time.perf_counter() - t0
        import build123d  # noqa: F401

        t_import = time.perf_counter() - t0 - t_load
        t1 = time.perf_counter()
        comps = [c.id for c in snap.structure.components if c.geometry is not None]
        for c in comps:
            snap.local_shape(c)
        t_shapes = time.perf_counter() - t1
        t2 = time.perf_counter()
        placed = [snap.shape(p.id) for p in snap.iter_occurrences(geometry_only=True)]
        t_placed = time.perf_counter() - t2
        verts = 0
        for p in snap.iter_occurrences(geometry_only=True):
            verts += len(snap.mesh(p.id)[0])
        return {
            "source": extra or "brep",
            "load_s": t_load,
            "kernel_import_s": t_import,
            "unique_shapes": len(comps),
            "read_all_shapes_s": t_shapes,
            "placed_shapes": len(placed),
            "place_all_shapes_s": t_placed,
            "mesh_vertices_placed": verts,
            "peak_rss_bytes": _peak_rss_bytes(),
        }
    if mode == "formats":
        return _formats(Path(root))
    raise JigError("bad_option", f"unknown bench mode {mode!r}")


def _formats(root: Path) -> dict:
    """Read every unique part as STEP, text BREP and binary BREP; total times and sizes."""
    from jig.snapshot import geometry as geo

    structure = store.read_structure(root)
    comps = [c for c in structure.components if c.geometry is not None and c.geometry.step]
    out: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        shapes = {c.id: geo.read_brep(root / c.geometry.brep) for c in comps}
        t = time.perf_counter()
        for cid, s in shapes.items():
            geo.write_brep(s, tmpd / f"{cid}.bbrep")
        binary_write = time.perf_counter() - t
        t = time.perf_counter()
        for cid, s in shapes.items():
            geo.write_brep(s, tmpd / f"{cid}.brep")
        text_write = time.perf_counter() - t
        t = time.perf_counter()
        for cid, s in shapes.items():
            geo.write_step(s, tmpd / f"{cid}.step")
        step_write = time.perf_counter() - t
        files = {
            "step": [root / c.geometry.step for c in comps],
            "brep_text": [root / c.geometry.brep for c in comps],
            "brep_binary": [tmpd / f"{c.id}.bbrep" for c in comps],
        }
        for kind, paths in files.items():
            reader = geo.read_step if kind == "step" else geo.read_brep
            t = time.perf_counter()
            for p in paths:
                reader(p)
            out[kind] = {
                "read_s": time.perf_counter() - t,
                "bytes": sum(p.stat().st_size for p in paths),
            }
        out["step"]["write_s"] = step_write
        out["brep_text"]["write_s"] = text_write
        out["brep_binary"]["write_s"] = binary_write
    return {"parts": len(comps), "formats": out, "peak_rss_bytes": _peak_rss_bytes()}


def _run_child(mode: str, root: Path, extra: str | None = None) -> dict:
    cmd = [sys.executable, "-m", "jig.snapshot.bench", mode, str(root)]
    if extra:
        cmd.append(extra)
    t = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    wall = time.perf_counter() - t
    if p.returncode != 0:
        raise JigError("bench_failed", f"bench step {mode} failed", stderr=p.stderr[-2000:])
    out = json.loads(p.stdout.strip().splitlines()[-1])
    out["process_wall_s"] = wall
    return out


def bench(root: str | Path, *, formats: bool = True) -> dict:
    """Run every measurement in its own process and compare with the targets."""
    root = Path(root)
    manifest = store.read_manifest(root)
    if manifest.stage != "ready":
        raise JigError("snapshot_not_prepared", "bench needs a prepared snapshot", path=str(root))
    sizes = store.folder_sizes(root)
    baseline = _run_child("baseline", root)
    load = _run_child("load", root)
    whole = _run_child("whole", root, "brep")
    whole_step = _run_child("whole", root, "step")
    result = {
        "ok": True,
        "snapshot": str(root),
        "machine": _machine(),
        "sizes_bytes": sizes,
        "kernel_baseline": baseline,
        "load": load,
        "whole_robot_brep": whole,
        "whole_robot_step": whole_step,
    }
    if formats:
        result["formats"] = _run_child("formats", root)
    whole_extra = whole["peak_rss_bytes"] - baseline["peak_rss_bytes"]
    result["targets"] = {
        "load_under_10_s": {"measured_s": load["load_s"], "ok": load["load_s"] < TARGET_LOAD_S},
        "whole_robot_under_2_gb": {
            "measured_peak_rss_bytes": whole["peak_rss_bytes"],
            "above_kernel_baseline_bytes": whole_extra,
            "ok": whole["peak_rss_bytes"] < TARGET_WHOLE_ROBOT_BYTES,
        },
        "process_peak_under_4_gb": {
            "measured_peak_rss_bytes": max(whole["peak_rss_bytes"], whole_step["peak_rss_bytes"]),
            "ok": max(whole["peak_rss_bytes"], whole_step["peak_rss_bytes"]) < TARGET_PROCESS_PEAK_BYTES,
        },
    }
    result["ok"] = all(t["ok"] for t in result["targets"].values())
    return result


def _machine() -> dict:
    import os
    import platform

    info = {"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()}
    try:
        if sys.platform == "darwin":
            mem = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, check=False).stdout
            info["ram_bytes"] = int(mem.strip())
        else:
            info["ram_bytes"] = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError):
        pass
    return info


if __name__ == "__main__":
    mode, root = sys.argv[1], sys.argv[2]
    extra = sys.argv[3] if len(sys.argv) > 3 else None
    print(json.dumps(_child(mode, root, extra)))
