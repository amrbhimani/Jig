"""Measure the size of an installed Jig environment and fail when it passes the budget.

Spec section 10: install size under 1 GB including the geometry kernel. This counts the
environment's own files (site-packages, scripts) and, separately, the Python interpreter it
runs on (`sys.base_prefix`), because a student with no Python gets that from uv too.

    python scripts/install_size.py --python engine/.venv            # report
    python scripts/install_size.py --python engine/.venv --limit-mb 1000 --json size.json

Standard library only. The ten largest packages are printed so a growing install can be traced.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

MB = 1_000_000  # decimal megabytes, as disk sizes are usually given


def _dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            p = Path(root) / f
            try:
                if not p.is_symlink():
                    total += p.stat().st_size
            except OSError:
                pass
    return total


def _env_info(python: str) -> dict:
    """Ask the environment's own interpreter where things are."""
    code = (
        "import json, sys, sysconfig; print(json.dumps({'prefix': sys.prefix, "
        "'base_prefix': sys.base_prefix, 'purelib': sysconfig.get_paths()['purelib'], "
        "'platlib': sysconfig.get_paths()['platlib'], 'version': sys.version.split()[0]}))"
    )
    out = subprocess.run([python, "-I", "-c", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _interpreter(path: str) -> str:
    p = Path(path)
    if p.is_dir():  # an environment folder
        for cand in (p / "bin" / "python", p / "Scripts" / "python.exe"):
            if cand.exists():
                return str(cand)
        raise SystemExit(f"no python found in {p}")
    return str(p)


def by_package(site: Path) -> list[tuple[str, int]]:
    """Bytes per installed distribution, from each dist-info RECORD; the rest as '(other)'."""
    counted: set[Path] = set()
    sizes: dict[str, int] = {}
    for info in sorted(site.glob("*.dist-info")):
        name = info.name[: -len(".dist-info")].rsplit("-", 1)[0]
        record = info / "RECORD"
        total = 0
        if record.exists():
            for line in record.read_text(encoding="utf-8", errors="replace").splitlines():
                rel = line.split(",", 1)[0]
                if not rel:
                    continue
                p = (site / rel).resolve()
                if p in counted or not p.is_file():
                    continue
                counted.add(p)
                total += p.stat().st_size
        sizes[name] = sizes.get(name, 0) + total
    other = 0
    for root, _dirs, files in os.walk(site):
        for f in files:
            p = (Path(root) / f).resolve()
            if p not in counted and p.is_file():
                other += p.stat().st_size
    if other:
        sizes["(not in any RECORD: caches, .pyc)"] = other
    return sorted(sizes.items(), key=lambda kv: -kv[1])


def measure(python: str) -> dict:
    info = _env_info(python)
    prefix = Path(info["prefix"])
    base = Path(info["base_prefix"])
    site = Path(info["purelib"])
    env_bytes = _dir_size(prefix)
    interp_bytes = _dir_size(base) if base != prefix else 0
    packages = by_package(site)
    return {
        "python_version": info["version"],
        "environment": str(prefix),
        "environment_MB": round(env_bytes / MB, 1),
        "interpreter": str(base),
        "interpreter_MB": round(interp_bytes / MB, 1),
        "total_MB": round((env_bytes + interp_bytes) / MB, 1),
        "packages_MB": [[n, round(b / MB, 1)] for n, b in packages],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--python", default=sys.executable,
                    help="the environment's python, or the environment folder")
    ap.add_argument("--limit-mb", type=float, default=1000.0,
                    help="fail above this many MB (environment plus interpreter); default 1000")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--json", help="also write the result here")
    args = ap.parse_args(argv)

    r = measure(_interpreter(args.python))
    r["limit_MB"] = args.limit_mb
    r["ok"] = r["total_MB"] <= args.limit_mb
    print(f"Python {r['python_version']}")
    print(f"environment  {r['environment_MB']:8.1f} MB")
    print(f"interpreter  {r['interpreter_MB']:8.1f} MB  ({'shared' if r['interpreter_MB'] else 'inside the environment'})")
    print(f"total        {r['total_MB']:8.1f} MB  (limit {args.limit_mb:.0f} MB)")
    print(f"largest {args.top} packages:")
    for name, mb in r["packages_MB"][: args.top]:
        print(f"  {mb:8.1f} MB  {name}")
    if args.json:
        Path(args.json).write_text(json.dumps(r, indent=1), encoding="utf-8")
    if not r["ok"]:
        print(f"FAIL: install is {r['total_MB']} MB, over the {args.limit_mb:.0f} MB budget "
              "(spec section 10). See docs/guide/limits.md for what could be dropped.")
        return 1
    print("OK: within the install-size budget")
    return 0


if __name__ == "__main__":
    sys.exit(main())
