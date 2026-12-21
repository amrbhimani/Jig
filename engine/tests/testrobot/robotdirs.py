"""Shared by this folder's conftest and tests (its own name: `from conftest import` can find another
folder's conftest)."""

from pathlib import Path

import pytest


def robot_dir(factory: pytest.TempPathFactory, name: str, **kwargs) -> Path:
    """Generate (or reuse, within this session) a test robot; return its output folder."""
    from jig.testrobot.write import make_snapshot

    out = factory.getbasetemp() / "robots" / name
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, **kwargs)
    return out
