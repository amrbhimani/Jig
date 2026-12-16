"""Snapshots for the audit tests, generated once per test session into a temporary folder (never
committed): the test robot (faulty, clean, one fault at a time) and the hand-built bench arm."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))


def robot_dir(factory: pytest.TempPathFactory, name: str, **kwargs) -> Path:
    from jig.testrobot.write import make_snapshot

    out = factory.getbasetemp() / "robots" / name
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, **kwargs)
    return out


@pytest.fixture(scope="session")
def faulty_dir(tmp_path_factory) -> Path:
    return robot_dir(tmp_path_factory, "faulty")


@pytest.fixture(scope="session")
def clean_dir(tmp_path_factory) -> Path:
    return robot_dir(tmp_path_factory, "clean", faults=set())


@pytest.fixture(scope="session")
def bench_dir(tmp_path_factory) -> Path:
    from assembly2 import write_assembly

    out = tmp_path_factory.getbasetemp() / "robots" / "bench-arm"
    if not (out / "ground-truth.json").is_file():
        write_assembly(out)
    return out


@pytest.fixture(scope="session")
def bench(bench_dir):
    from jig.snapshot.loader import load

    return load(bench_dir / "snapshot")


@pytest.fixture(scope="session")
def bench_report(bench):
    """The full audit of the bench arm, run in this process."""
    from jig import audit

    return audit.run(bench, workers=1)
