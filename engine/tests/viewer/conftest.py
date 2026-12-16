"""The hand-built bench arm (tests/audit/assembly2.py), generated once per session."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "audit"))


@pytest.fixture(scope="session")
def bench(tmp_path_factory):
    from assembly2 import write_assembly

    from jig.snapshot.loader import load

    out = tmp_path_factory.getbasetemp() / "robots" / "bench-arm"
    if not (out / "ground-truth.json").is_file():
        write_assembly(out)
    return load(out / "snapshot")
