"""Every slow test must run in exactly one job of CI's `slow` matrix.

Reads the pytest commands of that job from .github/workflows/ci.yml, asks pytest which tests each one
collects, and compares them with all the slow tests under engine/tests. Runs no test.

    cd engine && uv run --with pyyaml python ../scripts/check_slow_groups.py
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MARK = "slow and not fusion"


def commands(workflow: str) -> list[tuple[str, list[str]]]:
    """(group name, arguments of pytest) for every pytest step the slow job runs."""
    job = yaml.safe_load(workflow)["jobs"]["slow"]
    out = []
    for group in job["strategy"]["matrix"]["group"]:
        for step in job["steps"]:
            run = step.get("run", "")
            if "pytest" not in run:
                continue
            cond = step.get("if")
            if cond == "${{ matrix.group.conformance }}":
                if not group.get("conformance"):
                    continue
            elif cond is not None:
                raise SystemExit(f"step {step.get('name')!r} has a condition this script does not know: {cond}")
            args = shlex.split(run.replace("${{ matrix.group.paths }}", group["paths"]))
            out.append((group["name"], args[args.index("pytest") + 1 :]))
    return out


def collect(args: list[str]) -> list[str]:
    """The ids of the tests pytest would run with these arguments."""
    # The job's own -v would change the listing; with one -q it is one id per line.
    args = [a for a in args if a not in ("-v", "-q", "-s")]
    cmd = [sys.executable, "-m", "pytest", *args, "--collect-only", "-q", "-p", "no:cacheprovider"]
    p = subprocess.run(cmd, cwd=ROOT / "engine", capture_output=True, text=True, check=False)
    if p.returncode != 0:  # 5: nothing collected, a job that would fail
        raise SystemExit(f"pytest could not collect ({p.returncode}): {shlex.join(cmd[2:])}\n{p.stdout[-2000:]}{p.stderr[-2000:]}")
    return [line for line in p.stdout.splitlines() if line.startswith("tests/") and "::" in line]


def problems(every: list[str], groups: list[tuple[str, list[str]]]) -> list[str]:
    where = defaultdict(list)
    for name, ids in groups:
        for i in ids:
            where[i].append(name)
    out = [f"in no job: {i}" for i in every if i not in where]
    out += [f"in {len(names)} jobs ({'; '.join(names)}): {i}" for i, names in where.items() if len(names) > 1]
    return out + [f"not a slow test: {i}" for i in where if i not in set(every)]


def main() -> int:
    cmds = commands((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(2) as pool:
        every, *found = pool.map(collect, [["-m", MARK, "tests"], *[args for _, args in cmds]])
    groups = [(name, ids) for (name, _), ids in zip(cmds, found)]
    for name, ids in groups:
        print(f"{len(ids):4d}  {name}")
    bad = problems(every, groups)
    print("\n".join(bad) if bad else f"OK: {len(every)} slow tests, each in exactly one job")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
