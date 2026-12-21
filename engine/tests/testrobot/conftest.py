"""Test robots for the snapshot tests, generated once per test session into a temporary folder
(never committed). tests/testrobot/conftest.py shares the same folder."""

from __future__ import annotations

from pathlib import Path

import pytest


def robot_dir(factory: pytest.TempPathFactory, name: str, **kwargs) -> Path:
    """Generate (or reuse, within this session) a test robot; return its output folder."""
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
def fusion_built_dir(tmp_path_factory) -> Path:
    """Revision 2 with every fault: the robot as built in the sandbox Fusion (2026-12-16), which
    the recorded Fusion import tests/fusion/recorded/testrobot-import/scan-rev2.json was made from."""
    return robot_dir(tmp_path_factory, "faulty-r2", revision=2)
