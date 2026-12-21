"""Shared fixtures for the pipeline tests: one clean test robot per session (the same folder the
snapshot tests use, so a full run makes it once), loaded once, and its style profile once."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pipeline import defects


@pytest.fixture(scope="session")
def robot_root(tmp_path_factory) -> Path:
    from jig.testrobot.write import make_snapshot

    # revision 2: the example briefs name its occurrence ids (revision 3 renamed parts)
    out = tmp_path_factory.getbasetemp() / "robots" / "clean-r2"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set(), revision=2)
    return out


@pytest.fixture(scope="session")
def snapshot_dir(robot_root) -> Path:
    return robot_root / "snapshot"


@pytest.fixture(scope="session")
def snap(snapshot_dir):
    from jig.snapshot.loader import load

    return load(snapshot_dir)


@pytest.fixture(scope="session")
def style_profile(snap, snapshot_dir) -> dict:
    from jig.pipeline.runner import snapshot_id
    from jig.pipeline.style import extract

    return {"profile": extract(snap), "snapshot_id": snapshot_id(snapshot_dir)}


class Case:
    """An example (optionally with a planted defect) copied to a temp folder, frozen, and run
    against the shared robot with the real audit."""

    def __init__(self, root: Path, example: str, defect=None, *, snap, style_profile):
        self.brief = defects.make_case(example, root, defect)
        self.parts = root / "parts"
        self.run_dir = root / "run"
        self.snap = snap
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "style-profile.json").write_text(json.dumps(style_profile), encoding="utf-8")
        self.freeze()

    def freeze(self, note=None):
        from jig.pipeline.brief import freeze

        return freeze(self.brief, approved_by="user", approved_on="2026-12-15", note=note)

    def run(self, **kw):
        from jig.pipeline.runner import run

        kw.setdefault("snapshot", self.snap)
        return run(self.brief, self.parts, run_dir=self.run_dir, **kw)

    def stage(self, name: str) -> dict:
        """The full stage result (every check); stage-<name>.json is the short one agents read."""
        return json.loads((self.run_dir / f"stage-{name}.detail.json").read_text(encoding="utf-8"))

    def short(self, name: str) -> dict:
        return json.loads((self.run_dir / f"stage-{name}.json").read_text(encoding="utf-8"))

    def result(self, check_id: str) -> dict:
        for s in ("part", "fit", "physics"):
            p = self.run_dir / f"stage-{s}.detail.json"
            if p.is_file():
                for c in json.loads(p.read_text(encoding="utf-8"))["checks"]:
                    if c["id"] == check_id:
                        return c
        raise KeyError(check_id)

    def edit_brief(self, fn):
        raw = json.loads(self.brief.read_text(encoding="utf-8"))
        fn(raw)
        self.brief.write_text(json.dumps(raw, indent=1), encoding="utf-8")


@pytest.fixture
def make_case(tmp_path, snap, style_profile):
    def _make(example: str, defect=None, name: str | None = None) -> Case:
        root = tmp_path / (name or (defect.name if defect else example))
        if root.exists():
            shutil.rmtree(root)
        return Case(root, example, defect, snap=snap, style_profile=style_profile)

    return _make
