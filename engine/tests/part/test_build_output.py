"""`jig build --step/--brep` writes the file or says why not: a missing folder, a folder given as
the file, or a writer that fails is an error with a fix, never ok with nothing written."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from jig.cli import main

PART = Path(__file__).resolve().parents[2] / "examples" / "parts" / "spacer.yaml"


def _run(capsys, *argv):
    code = main([str(a) for a in argv])
    return code, json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("flag, name", [("--brep", "p.brep"), ("--step", "p.step")])
def test_writes_the_file(tmp_path, capsys, flag, name):
    out = tmp_path / name
    code, r = _run(capsys, "build", PART, flag, out)
    assert code == 0 and r["ok"] and out.stat().st_size > 0


@pytest.mark.parametrize("flag", ["--brep", "--step"])
def test_missing_folder_or_a_folder(tmp_path, capsys, flag):
    code, r = _run(capsys, "build", PART, flag, tmp_path / "nope" / "p.x")
    assert code == 1 and r["error"]["code"] == "folder_not_found" and r["error"]["fix"]
    code, r = _run(capsys, "build", PART, flag, tmp_path)
    assert code == 1 and r["error"]["code"] == "is_a_folder" and r["error"]["fix"]


def test_a_writer_that_fails_quietly(tmp_path, capsys, monkeypatch):
    import build123d

    monkeypatch.setattr(build123d, "export_brep", lambda shape, path: False)
    code, r = _run(capsys, "build", PART, "--brep", tmp_path / "p.brep")
    assert code == 1 and r["error"]["code"] == "brep_write_failed" and r["error"]["fix"]
